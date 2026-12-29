"""分账回款登记、对账与台账汇总。金额单位为万元。"""

from __future__ import annotations

import re
from datetime import date
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from src.extensions import db
from src.services.audit_service import record_change
from src.models import Drama, RevenueEntry, REVENUE_CHANNELS, REVENUE_STATUSES
from src.services.drama_service import ServiceValidationError, _parse_int, csv_text, get_drama_or_404


def _choice(value, choices, field, label):
    if value not in choices:
        raise ServiceValidationError(f"{label}请选择{'、'.join(choices)}", field)
    return value


def _payload(data):
    if not isinstance(data, dict):
        raise ServiceValidationError("请提交包含回款字段的 JSON 对象")
    return data


def _validate(data):
    month = _payload(data).get("settlement_month")
    if not re.fullmatch(r"(?!0000)[0-9]{4}-(0[1-9]|1[0-2])", str(month)):
        raise ServiceValidationError("结算账期请按 YYYY-MM 填写，如 2026-08", "settlement_month")
    amount = str(data.get("amount")).strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", amount) or not 0.01 <= float(amount) <= 50000:
        raise ServiceValidationError("分账金额须为 0.01~50000 万元，最多保留两位小数", "amount")
    try:
        raw = data.get("settled_date")
        settled = date.fromisoformat(raw)
        if settled.isoformat() != raw:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ServiceValidationError("入账或对账日期请填写有效的 YYYY-MM-DD", "settled_date") from exc
    handler = data.get("handler")
    if not isinstance(handler, str) or not 1 <= len(handler.strip()) <= 60:
        raise ServiceValidationError("请填写 1~60 字的经办人姓名", "handler")
    note = data.get("voucher_note", "")
    if not isinstance(note, str):
        raise ServiceValidationError("凭证号或备注请填写文本", "voucher_note")
    return RevenueEntry(
        settlement_month=month, settled_date=settled, amount=float(amount),
        channel_type=_choice(data.get("channel_type"), REVENUE_CHANNELS, "channel_type", "分账类型"),
        status=_choice(data.get("status", "已到账"), REVENUE_STATUSES, "status", "回款状态"),
        handler=handler.strip(), voucher_note=note.strip(),
    )


def _entry(entry_id):
    entry = db.session.get(RevenueEntry, entry_id)
    if entry is None:
        raise ServiceValidationError("该笔回款不存在，请刷新台账", status_code=404)
    return entry


def _commit_total(drama, entry, action):
    # 先写入明细再查询库内合计，避免使用增删前已加载的关系集合。
    db.session.flush()
    total = db.session.query(func.sum(RevenueEntry.amount)).filter_by(drama_id=drama.id).scalar()
    before = drama.revenue_actual
    drama.revenue_actual = round(total or 0.0, 2)
    record_change("revenue", action, entry.handler,
                  f"{'登记' if action == 'create' else '撤销'}{entry.settlement_month} {entry.channel_type} "
                  f"{entry.amount:.2f} 万元（{entry.status}），累计分账 {before:.2f} → {drama.revenue_actual:.2f} 万元",
                  drama)
    db.session.commit()


def create_revenue_entry(drama_id: int, data: dict) -> RevenueEntry:
    drama = get_drama_or_404(drama_id)
    entry = _validate(data)
    entry.drama_id = drama.id
    db.session.add(entry)
    _commit_total(drama, entry, "create")
    return entry


def update_revenue_status(entry_id: int, data: dict) -> RevenueEntry:
    entry = _entry(entry_id)
    status = _choice(_payload(data).get("status"), REVENUE_STATUSES, "status", "回款状态")
    record_change("revenue", "status_change", entry.handler,
                  f"{entry.settlement_month} {entry.channel_type} {entry.amount:.2f} 万元，"
                  f"{entry.status} → {status}", entry.drama)
    entry.status = status
    db.session.commit()
    return entry


def delete_revenue_entry(entry_id: int) -> Drama:
    entry = _entry(entry_id)
    drama = entry.drama
    db.session.delete(entry)
    _commit_total(drama, entry, "delete")
    return drama


def _summary(entries):
    return {
        "count": len(entries),
        "total_revenue": round(sum(e.amount for e in entries), 2),
        "revenue_received": round(sum(e.amount for e in entries if e.status == "已到账"), 2),
        "revenue_reconciling": round(sum(e.amount for e in entries if e.status == "对账中"), 2),
    }


def list_revenues(args) -> dict:
    status = args.get("status")
    channel = args.get("channel_type")
    if status:
        _choice(status, REVENUE_STATUSES, "status", "回款状态")
    if channel:
        _choice(channel, REVENUE_CHANNELS, "channel_type", "分账类型")
    drama_id = args.get("drama_id")
    if drama_id:
        _parse_int(drama_id, "所属剧目", 1, 2**63 - 1, field="drama_id")
    if drama_id and not re.fullmatch(r"[1-9][0-9]*", drama_id):
        raise ServiceValidationError("所属剧目请选择有效的剧目编号", "drama_id")
    keyword = args.get("q", "").strip().casefold()

    dramas = Drama.query.options(
        selectinload(Drama.revenue_entries), selectinload(Drama.budget_entries),
    ).order_by(Drama.drama_code).all()
    entries = [e for d in dramas for e in d.revenue_entries]
    items = [
        e for e in entries
        if (not drama_id or str(e.drama_id) == drama_id)
        and (not status or e.status == status)
        and (not channel or e.channel_type == channel)
        and (not keyword or any(keyword in v.casefold() for v in
                                (e.drama.title, e.drama.drama_code, e.handler, e.voucher_note)))
    ]
    items.sort(key=lambda e: (e.settlement_month, e.settled_date, e.id), reverse=True)
    # 手填历史收入仅计入全库分账，不虚构到账状态或笔数。
    totals = _summary(entries)
    manual = round(sum(d.revenue_actual for d in dramas if not d.revenue_entries), 2)
    totals["manual_revenue"] = manual
    totals["total_revenue"] = round(totals["total_revenue"] + manual, 2)
    rois = [d.net_roi for d in dramas if d.revenue_actual > 0]
    totals["net_roi"] = round(sum(rois) / len(rois), 2) if rois else 0.0
    return {"items": items, "dramas": dramas, "summary": _summary(items), "global_summary": totals}


def export_revenues_csv(entries) -> str:
    headers = ("剧目编号", "短剧名称", "结算账期", "分账类型", "金额(万)", "回款状态", "入账或对账日期", "经办人", "凭证备注")
    return csv_text(headers, (
        (e.drama.drama_code, e.drama.title, e.settlement_month, e.channel_type, f"{e.amount:.2f}",
         e.status, e.settled_date, e.handler, e.voucher_note)
        for e in entries
    ))
