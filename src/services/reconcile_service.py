"""推演流水一键核销转实盘服务：将模型推演的成本/回款明细平滑替换为实盘凭证，并联动重算全站指标与越线审计。"""

from __future__ import annotations

import re
from datetime import date
from sqlalchemy import func

from src.extensions import db
from src.models import (
    BUDGET_CATEGORY_CHOICES,
    REVENUE_CHANNELS,
    REVENUE_STATUSES,
    BudgetEntry,
    RevenueEntry,
    compute_regulatory_tier,
)
from src.services.audit_service import record_change, record_escalation
from src.services.drama_service import ServiceValidationError, _parse_date, _parse_float, _text

ESTIMATED_MARKER = "[模型推演·待核销]"
VERIFIED_MARKER = "[实盘已核销]"


def _clean_verified_note(raw_note: str, fallback: str) -> str:
    cleaned = raw_note.replace(ESTIMATED_MARKER, "").replace(VERIFIED_MARKER, "").strip()
    body = cleaned or fallback
    return f"{VERIFIED_MARKER} {body}"[:300]


def reconcile_budget_entry(entry_id: int, data: dict) -> BudgetEntry:
    """将单笔制作成本流水核销为实盘凭证，重算累计实支并检测 100/300 万越线提级。"""
    entry = db.session.get(BudgetEntry, entry_id)
    if entry is None:
        raise ServiceValidationError("未找到待核销的成本流水记录", status_code=404)
    if not isinstance(data, dict):
        raise ServiceValidationError("请提交有效的核销参数")

    drama = entry.drama
    before_total = drama.actual_cost
    old_tier = drama.current_tier

    category = _text(data, "category", entry.category)
    if category not in BUDGET_CATEGORY_CHOICES:
        raise ServiceValidationError("费用科目无效", field="category")
    actual_amount = _parse_float(data.get("actual_amount", entry.actual_amount), "实盘支出金额（万元）", 0.01, 5000.0)
    spent_date = _parse_date(data.get("spent_date", entry.spent_date.isoformat()), "实付入账日期", required=True)
    handler = _text(data, "handler", entry.handler)
    if not handler or len(handler) > 60:
        raise ServiceValidationError("请填写 1~60 字的核销经办人", field="handler")
    voucher_note = _clean_verified_note(_text(data, "voucher_note", entry.voucher_note), f"{category}实盘付款单")

    old_amount = entry.actual_amount
    entry.category = category
    entry.actual_amount = actual_amount
    entry.spent_date = spent_date
    entry.handler = handler
    entry.voucher_note = voucher_note

    db.session.flush()
    after_total = round(
        db.session.query(func.sum(BudgetEntry.actual_amount)).filter_by(drama_id=drama.id).scalar() or 0.0, 2
    )
    new_tier = compute_regulatory_tier(max(drama.budget_planned, after_total), drama.is_special)

    summary = (
        f"核销转实盘「{category}」{old_amount:.2f} → {actual_amount:.2f} 万元，"
        f"全剧实支 {before_total:.2f} → {after_total:.2f} 万元（{voucher_note}）"
    )
    if old_tier != new_tier:
        summary += f"，{old_tier} → {new_tier}"
    record_change("budget", "update", handler, summary, drama)
    if old_tier != new_tier and after_total > before_total:
        record_escalation(drama, handler, old_tier, new_tier, after_total)

    db.session.commit()
    return entry


def reconcile_revenue_entry(entry_id: int, data: dict) -> RevenueEntry:
    """将单笔红果分账回款核销为实盘对账凭证，原子重算全剧分账总额、分账收入倍数与净投资回报率。"""
    entry = db.session.get(RevenueEntry, entry_id)
    if entry is None:
        raise ServiceValidationError("未找到待核销的分账回款记录", status_code=404)
    if not isinstance(data, dict):
        raise ServiceValidationError("请提交有效的核销参数")

    drama = entry.drama
    before_total = drama.revenue_actual
    old_amount = entry.amount

    month = str(data.get("settlement_month", entry.settlement_month)).strip()
    if not re.fullmatch(r"(?!0000)[0-9]{4}-(0[1-9]|1[0-2])", month):
        raise ServiceValidationError("结算账期请按 YYYY-MM 填写", field="settlement_month")
    channel_type = _text(data, "channel_type", entry.channel_type)
    if channel_type not in REVENUE_CHANNELS:
        raise ServiceValidationError("分账渠道无效", field="channel_type")
    status = _text(data, "status", "已到账")
    if status not in REVENUE_STATUSES:
        raise ServiceValidationError("回款状态无效", field="status")
    amount = _parse_float(data.get("amount", entry.amount), "实盘分账金额（万元）", 0.01, 50000.0)
    settled_date = _parse_date(data.get("settled_date", entry.settled_date.isoformat()), "银行到账/对账日期", required=True)
    handler = _text(data, "handler", entry.handler)
    if not handler or len(handler) > 60:
        raise ServiceValidationError("请填写 1~60 字的核销经办人", field="handler")
    voucher_note = _clean_verified_note(_text(data, "voucher_note", entry.voucher_note), f"{month} 银行回单")

    entry.settlement_month = month
    entry.channel_type = channel_type
    entry.status = status
    entry.amount = amount
    entry.settled_date = settled_date
    entry.handler = handler
    entry.voucher_note = voucher_note

    db.session.flush()
    after_total = round(
        db.session.query(func.sum(RevenueEntry.amount)).filter_by(drama_id=drama.id).scalar() or 0.0, 2
    )
    drama.revenue_actual = after_total
    record_change(
        "revenue",
        "update",
        handler,
        (
            f"核销转实盘 {month} {channel_type} {old_amount:.2f} → {amount:.2f} 万元（{status}），"
            f"全剧累计分账 {before_total:.2f} → {after_total:.2f} 万元（{voucher_note}）"
        ),
        drama,
    )
    db.session.commit()
    return entry
