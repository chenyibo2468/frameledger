"""财务 CSV 批量预检（Dry-Run）与单事务原子导入服务。

支持：
- budget：制作成本支出流水批量导入（含跨行累计 100/300 万越线提级事前预警）
- revenue：红果分账回款流水批量导入（含自动回写 drama.revenue_actual）
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import date
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from src.extensions import db
from src.models import (
    BUDGET_CATEGORY_CHOICES,
    REVENUE_CHANNELS,
    REVENUE_STATUSES,
    BudgetEntry,
    Drama,
    RevenueEntry,
    compute_regulatory_tier,
)
from src.services.audit_service import record_change, record_escalation
from src.services.drama_service import ServiceValidationError, _parse_date, _parse_float, csv_text

MAX_CSV_BYTES = 1 * 1024 * 1024
MAX_CSV_ROWS = 200

BUDGET_TEMPLATE_HEADERS = ("drama_code", "category", "planned_amount", "actual_amount", "spent_date", "handler", "voucher_note")
REVENUE_TEMPLATE_HEADERS = ("drama_code", "settlement_month", "channel_type", "amount", "status", "settled_date", "handler", "voucher_note")


def build_template_csv(kind: str) -> str:
    """生成带 UTF-8 BOM 的标准批量导入模板及 2 行可运行示范数据。"""
    if kind == "budget":
        rows = [
            ("HG-2026-20", "后期剪辑特效", "6.00", "5.50", date.today().isoformat(), "孙会计", "批量示范-调色精剪尾款#01"),
            ("HG-2026-25", "服化道置景", "8.00", "7.80", date.today().isoformat(), "周经理", "批量示范-除夕灯会置景#02"),
        ]
        return csv_text(BUDGET_TEMPLATE_HEADERS, rows)
    if kind == "revenue":
        ym = date.today().strftime("%Y-%m")
        rows = [
            ("HG-2026-20", ym, "IAA广告分账", "18.50", "已到账", date.today().isoformat(), "唐晓宁", "批量示范-红果当月分账回单"),
            ("HG-2026-21", ym, "阶梯激励", "12.00", "对账中", date.today().isoformat(), "陈雨", "批量示范-阶梯激励结算单"),
        ]
        return csv_text(REVENUE_TEMPLATE_HEADERS, rows)
    raise ServiceValidationError("导入类型仅支持 budget（成本流水）或 revenue（分账回款）", field="kind")


def _decode_csv_bytes(raw: bytes) -> str:
    if not raw:
        raise ServiceValidationError("上传的 CSV 文件为空", field="file")
    if len(raw) > MAX_CSV_BYTES:
        raise ServiceValidationError("CSV 文件大小不能超过 1 MB", field="file")
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ServiceValidationError("无法识别 CSV 字符编码，请另存为 UTF-8 格式后重试", field="file")


def _parse_csv_rows(csv_content: str, expected_headers: tuple[str, ...]) -> list[tuple[int, dict[str, str]]]:
    reader = csv.DictReader(io.StringIO(csv_content.strip()))
    if not reader.fieldnames:
        raise ServiceValidationError("CSV 缺少表头行，请先下载标准模板", field="file")
    headers = [h.strip() for h in reader.fieldnames if h is not None]
    missing = [h for h in expected_headers if h not in headers]
    if missing:
        raise ServiceValidationError(f"CSV 表头缺少必要列：{', '.join(missing)}", field="file")
    rows: list[tuple[int, dict[str, str]]] = []
    for idx, raw_row in enumerate(reader, start=2):
        cleaned = {k.strip(): (v or "").strip() for k, v in raw_row.items() if k is not None}
        if not any(cleaned.values()):
            continue
        rows.append((idx, cleaned))
        if len(rows) > MAX_CSV_ROWS:
            raise ServiceValidationError(f"单次批量导入最多支持 {MAX_CSV_ROWS} 行记录", field="file")
    if not rows:
        raise ServiceValidationError("CSV 中未包含任何有效数据行", field="file")
    return rows


def preview_csv_import(kind: str, raw_text_or_bytes: str | bytes) -> dict[str, Any]:
    """Dry-Run 逐行体检，不写库，返回逐行状态、报错定位与 100/300 万越线预警清单。"""
    if kind not in ("budget", "revenue"):
        raise ServiceValidationError("导入类型仅支持 budget 或 revenue", field="kind")
    text = _decode_csv_bytes(raw_text_or_bytes) if isinstance(raw_text_or_bytes, (bytes, bytearray)) else str(raw_text_or_bytes or "")
    if not text.strip():
        raise ServiceValidationError("请上传非空 CSV 文件或粘贴 CSV 文本", field="file")

    expected = BUDGET_TEMPLATE_HEADERS if kind == "budget" else REVENUE_TEMPLATE_HEADERS
    parsed_rows = _parse_csv_rows(text, expected)

    dramas = Drama.query.options(selectinload(Drama.budget_entries)).all()
    by_code = {d.drama_code.upper(): d for d in dramas}

    row_results: list[dict[str, Any]] = []
    valid_records: list[dict[str, Any]] = []
    added_budget_by_drama: dict[int, float] = defaultdict(float)

    for line_no, row in parsed_rows:
        errors: list[str] = []
        code = row.get("drama_code", "").upper()
        drama = by_code.get(code)
        if not drama:
            errors.append(f"剧目编号「{code or '空'}」在本地台账不存在")

        cleaned: dict[str, Any] = {"line_no": line_no, "drama_code": code, "drama_id": drama.id if drama else None, "drama_title": drama.title if drama else ""}

        if kind == "budget":
            cat = row.get("category", "")
            if cat not in BUDGET_CATEGORY_CHOICES:
                errors.append(f"费用科目「{cat}」无效")
            try:
                planned = _parse_float(row.get("planned_amount", "0"), "科目预算", 0.0, 5000.0, default=0.0)
            except ServiceValidationError as err:
                planned = 0.0
                errors.append(err.message)
            try:
                actual = _parse_float(row.get("actual_amount"), "实支金额", 0.01, 5000.0)
            except ServiceValidationError as err:
                actual = 0.0
                errors.append(err.message)
            try:
                spent_dt = _parse_date(row.get("spent_date"), "入账日期", required=True)
            except ServiceValidationError as err:
                spent_dt = None
                errors.append(err.message)
            handler = row.get("handler", "")
            if not 1 <= len(handler) <= 60:
                errors.append("经办人须为 1~60 字")
            voucher = row.get("voucher_note", "")[:300]
            cleaned.update({
                "category": cat,
                "planned_amount": planned,
                "actual_amount": actual,
                "spent_date": spent_dt.isoformat() if spent_dt else row.get("spent_date", ""),
                "handler": handler,
                "voucher_note": voucher,
            })
            if not errors and drama:
                added_budget_by_drama[drama.id] += actual
        else:
            month = row.get("settlement_month", "")
            if not re.fullmatch(r"(?!0000)[0-9]{4}-(0[1-9]|1[0-2])", month):
                errors.append("结算账期格式须为 YYYY-MM")
            ch = row.get("channel_type", "")
            if ch not in REVENUE_CHANNELS:
                errors.append(f"分账渠道「{ch}」无效")
            st = row.get("status", "已到账") or "已到账"
            if st not in REVENUE_STATUSES:
                errors.append(f"回款状态「{st}」无效")
            try:
                amt = _parse_float(row.get("amount"), "分账金额", 0.01, 50000.0)
            except ServiceValidationError as err:
                amt = 0.0
                errors.append(err.message)
            try:
                settled_dt = _parse_date(row.get("settled_date"), "入账日期", required=True)
            except ServiceValidationError as err:
                settled_dt = None
                errors.append(err.message)
            handler = row.get("handler", "")
            if not 1 <= len(handler) <= 60:
                errors.append("经办人须为 1~60 字")
            voucher = row.get("voucher_note", "")[:300]
            cleaned.update({
                "settlement_month": month,
                "channel_type": ch,
                "amount": amt,
                "status": st,
                "settled_date": settled_dt.isoformat() if settled_dt else row.get("settled_date", ""),
                "handler": handler,
                "voucher_note": voucher,
            })

        ok = not errors
        row_results.append({**cleaned, "ok": ok, "errors": errors})
        if ok:
            valid_records.append(cleaned)

    # 事前越线提级预警（针对成本流水批量导入）
    escalation_warnings: list[dict[str, Any]] = []
    if kind == "budget":
        by_id = {d.id: d for d in dramas}
        for did, delta in added_budget_by_drama.items():
            d = by_id[did]
            before = d.actual_cost
            after = round(before + delta, 2)
            old_t = d.current_tier
            new_t = compute_regulatory_tier(max(d.budget_planned, after), d.is_special)
            if new_t != old_t:
                escalation_warnings.append({
                    "drama_id": d.id,
                    "drama_code": d.drama_code,
                    "drama_title": d.title,
                    "before_cost": before,
                    "after_cost": after,
                    "old_tier": old_t,
                    "new_tier": new_t,
                    "message": f"《{d.title}》批量入账后累计实支将由 {before:.2f} 万增至 {after:.2f} 万，触发「{old_t} → {new_t}」越线复审！",
                })

    total_amount = round(
        sum(r["actual_amount"] if kind == "budget" else r["amount"] for r in valid_records), 2
    )
    return {
        "kind": kind,
        "total_rows": len(row_results),
        "valid_count": len(valid_records),
        "error_count": len(row_results) - len(valid_records),
        "can_commit": len(valid_records) > 0 and len(valid_records) == len(row_results),
        "total_amount": total_amount,
        "escalation_warnings": escalation_warnings,
        "rows": row_results,
    }


def commit_csv_import(kind: str, raw_text_or_bytes: str | bytes) -> dict[str, Any]:
    """全量校验无误后在单个 SQLite 事务中原子落库，并同步更新汇总金额与审计留痕。"""
    preview = preview_csv_import(kind, raw_text_or_bytes)
    if preview["error_count"] > 0 or preview["valid_count"] == 0:
        raise ServiceValidationError(
            f"批量导入预检未通过：共 {preview['error_count']} 行存在错误，请先修正后重新上传",
            field="file",
        )

    dramas_map = {
        d.id: d
        for d in Drama.query.options(selectinload(Drama.budget_entries)).filter(
            Drama.id.in_({r["drama_id"] for r in preview["rows"]})
        ).all()
    }

    before_costs = {did: d.actual_cost for did, d in dramas_map.items()}
    before_tiers = {did: d.current_tier for did, d in dramas_map.items()}
    affected_dramas: set[int] = set()

    for r in preview["rows"]:
        did = r["drama_id"]
        drama = dramas_map[did]
        affected_dramas.add(did)
        if kind == "budget":
            db.session.add(
                BudgetEntry(
                    drama_id=did,
                    category=r["category"],
                    planned_amount=r["planned_amount"],
                    actual_amount=r["actual_amount"],
                    spent_date=date.fromisoformat(r["spent_date"]),
                    handler=r["handler"],
                    voucher_note=r["voucher_note"] or "CSV批量导入成本单",
                )
            )
        else:
            db.session.add(
                RevenueEntry(
                    drama_id=did,
                    settlement_month=r["settlement_month"],
                    channel_type=r["channel_type"],
                    amount=r["amount"],
                    status=r["status"],
                    settled_date=date.fromisoformat(r["settled_date"]),
                    handler=r["handler"],
                    voucher_note=r["voucher_note"] or "CSV批量导入回款单",
                )
            )

    db.session.flush()

    escalated_count = 0
    for did in sorted(affected_dramas):
        drama = dramas_map[did]
        drama_rows = [r for r in preview["rows"] if r["drama_id"] == did]
        actor = drama_rows[0]["handler"]
        if kind == "budget":
            after_cost = round(
                db.session.query(func.sum(BudgetEntry.actual_amount)).filter_by(drama_id=did).scalar() or 0.0, 2
            )
            old_t = before_tiers[did]
            new_t = compute_regulatory_tier(max(drama.budget_planned, after_cost), drama.is_special)
            delta_sum = round(sum(r["actual_amount"] for r in drama_rows), 2)
            record_change(
                "budget",
                "create",
                actor,
                f"CSV 批量导入 {len(drama_rows)} 笔成本共 {delta_sum:.2f} 万元，累计实支 {before_costs[did]:.2f} → {after_cost:.2f} 万元",
                drama,
            )
            if new_t != old_t:
                escalated_count += 1
                record_escalation(drama, actor, old_t, new_t, after_cost)
        else:
            before_rev = drama.revenue_actual
            after_rev = round(
                db.session.query(func.sum(RevenueEntry.amount)).filter_by(drama_id=did).scalar() or 0.0, 2
            )
            drama.revenue_actual = after_rev
            delta_sum = round(sum(r["amount"] for r in drama_rows), 2)
            record_change(
                "revenue",
                "create",
                actor,
                f"CSV 批量导入 {len(drama_rows)} 笔分账共 {delta_sum:.2f} 万元，全剧累计分账 {before_rev:.2f} → {after_rev:.2f} 万元",
                drama,
            )

    db.session.commit()
    return {
        "kind": kind,
        "imported_count": preview["valid_count"],
        "affected_dramas": len(affected_dramas),
        "total_amount": preview["total_amount"],
        "escalated_count": escalated_count,
    }
