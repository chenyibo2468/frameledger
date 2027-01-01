"""纯 Python 标准库零依赖多 Sheet Excel (.xlsx) 与结项审计归档包 (.zip) 生成引擎。

严格遵循 ECMA-376 SpreadsheetML (OOXML) 规范，无需安装 openpyxl/pandas 即可被 Excel / WPS / LibreOffice 原生打开；
全部文本单元格内置 CSV/Excel 公式注入防御（前缀危险字符自动转义为纯文本）。
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import date, datetime, timezone
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from sqlalchemy.orm import joinedload, selectinload

from src.models import AuditLog, Drama
from src.services.analytics_service import get_dashboard_analytics
from src.services.intelligence_service import compute_drama_efc, render_diagnostics_markdown

_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_text(value: Any) -> str:
    text = "" if value is None else str(value)
    cleaned = "".join(ch for ch in text if ch == "\n" or ord(ch) >= 32)
    if cleaned and cleaned[0] in _DANGEROUS_PREFIXES:
        cleaned = "'" + cleaned
    return cleaned


def _col_letter(idx_1: int) -> str:
    letters = []
    n = idx_1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def _estimate_width(val: Any) -> float:
    s = str(val or "")
    width = 0.0
    for ch in s:
        width += 2.05 if ord(ch) > 127 else 1.05
    return min(44.0, max(10.0, width + 3.0))


def _build_sheet_xml(rows: list[list[Any]], col_widths: list[float] | None = None) -> str:
    widths = col_widths[:] if col_widths else []
    if not widths and rows:
        ncols = max(len(r) for r in rows)
        widths = [12.0] * ncols
        for r in rows[:80]:
            for idx, cell in enumerate(r):
                w = _estimate_width(cell)
                if w > widths[idx]:
                    widths[idx] = w

    cols_xml = ""
    if widths:
        col_items = [
            f'<col min="{i}" max="{i}" width="{w:.1f}" customWidth="1"/>'
            for i, w in enumerate(widths, start=1)
        ]
        cols_xml = "<cols>" + "".join(col_items) + "</cols>"

    row_parts: list[str] = []
    for r_idx, row in enumerate(rows, start=1):
        style_default = 1 if r_idx == 1 else 0
        cells_xml: list[str] = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, bool):
                s_val = "是" if val else "否"
                cells_xml.append(
                    f'<c r="{ref}" t="inlineStr" s="{style_default}"><is><t>{xml_escape(s_val)}</t></is></c>'
                )
            elif isinstance(val, (int, float)) and r_idx > 1:
                num_style = 2 if isinstance(val, float) else 3
                cells_xml.append(f'<c r="{ref}" s="{num_style}"><v>{val}</v></c>')
            else:
                s_val = _safe_text(val)
                cells_xml.append(
                    f'<c r="{ref}" t="inlineStr" s="{style_default}"><is><t>{xml_escape(s_val)}</t></is></c>'
                )
        row_parts.append(f'<row r="{r_idx}">{"".join(cells_xml)}</row>')

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"{cols_xml}"
        "<sheetData>"
        f'{"".join(row_parts)}'
        "</sheetData>"
        "</worksheet>"
    )


def _pack_xlsx(sheets: list[tuple[str, list[list[Any]]]]) -> bytes:
    """将 [(sheet_name, rows), ...] 打包为符合 ECMA-376 的 .xlsx 字节流。"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        content_types_overrides = [
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
        ]
        wb_sheets = []
        wb_rels = [
            '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        ]

        for idx, (title, rows) in enumerate(sheets, start=1):
            safe_title = xml_escape(title[:31])
            part = f"worksheets/sheet{idx}.xml"
            zf.writestr(f"xl/{part}", _build_sheet_xml(rows).encode("utf-8"))
            content_types_overrides.append(
                f'<Override PartName="/xl/{part}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
            wb_sheets.append(f'<sheet name="{safe_title}" sheetId="{idx}" r:id="rId{idx}"/>')
            wb_rels.append(
                f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="{part}"/>'
            )

        content_types_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(content_types_overrides)
            + "</Types>"
        )
        root_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            "<sheets>" + "".join(wb_sheets) + "</sheets></workbook>"
        )
        wb_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(wb_rels)
            + "</Relationships>"
        )
        # style 0: 正文; style 1: 深炭表头白字粗体; style 2: 两位小数数值; style 3: 整数千分位
        styles_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<numFmts count="2">'
            '<numFmt numFmtId="164" formatCode="#,##0.00"/>'
            '<numFmt numFmtId="165" formatCode="#,##0"/>'
            '</numFmts>'
            '<fonts count="2">'
            '<font><sz val="10"/><name val="Microsoft YaHei"/></font>'
            '<font><b/><sz val="10"/><color rgb="FFFFFDF9"/><name val="Microsoft YaHei"/></font>'
            '</fonts>'
            '<fills count="3">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF181A1F"/><bgColor indexed="64"/></patternFill></fill>'
            '</fills>'
            '<borders count="2">'
            '<border><left/><right/><top/><bottom/><diagonal/></border>'
            '<border><left style="thin"><color rgb="FFDAD6CE"/></left><right style="thin"><color rgb="FFDAD6CE"/></right>'
            '<top style="thin"><color rgb="FFDAD6CE"/></top><bottom style="thin"><color rgb="FFDAD6CE"/></bottom><diagonal/></border>'
            '</borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="4">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/>'
            '<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
            '<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
            '</cellXfs>'
            '</styleSheet>'
        )

        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml.encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))

    return buf.getvalue()


def build_financial_workbook_xlsx(genre: str = "", channel: str = "", stage: str = "") -> bytes:
    """导出 5 Sheet 制片与分账财务总账工作簿 (.xlsx)。"""
    analytics = get_dashboard_analytics(genre=genre, channel=channel, stage=stage)
    query = Drama.query.options(
        joinedload(Drama.studio),
        joinedload(Drama.compliance),
        selectinload(Drama.budget_entries),
        selectinload(Drama.revenue_entries),
        selectinload(Drama.schedules),
    )
    if analytics["filters"]["genre"]:
        query = query.filter(Drama.genre == analytics["filters"]["genre"])
    if analytics["filters"]["channel"]:
        query = query.filter(Drama.channel == analytics["filters"]["channel"])
    if analytics["filters"]["stage"]:
        query = query.filter(Drama.stage == analytics["filters"]["stage"])
    dramas = query.order_by(Drama.id.asc()).all()

    s = analytics["summary"]
    intel = analytics["intelligence"]
    reg = intel["regression"]

    # Sheet 1: 经营总览
    overview_rows: list[list[Any]] = [
        ["指标名称", "当前读数", "单位 / 口径说明"],
        ["导出日期", date.today().isoformat(), "帧序 FrameLedger v5.0 财务归档"],
        ["筛选口径", " / ".join(v for v in analytics["filters"].values() if v) or "全库全题材口径", "动态实时 SQLite 聚合"],
        ["在库匹配剧目数", int(s["matched_count"]), "部"],
        ["核定总预算", float(s["total_planned"]), "万元"],
        ["累计实际支出", float(s["total_actual"]), "万元"],
        ["红果累计分账", float(s["total_revenue"]), "万元"],
        ["已变现样本数", s["monetized_count"], "部（分账大于零）"],
        ["平均分账收入倍数", s["avg_revenue_multiple"], "x，已变现样本单剧倍数的算术平均"],
        ["平均净投资回报率 ROI（%）", s["avg_true_roi_pct"] if s["monetized_count"] else "—", "已变现样本单剧百分比的算术平均"],
        ["全盘分账收入倍数", s["portfolio_revenue_multiple"], "x，总分账 ÷ 总实支"],
        ["全盘净投资回报率 ROI（%）", s["portfolio_true_roi_pct"] if s["total_actual"] else "—", "（总分账 − 总实支）÷ 总实支 × 100%"],
        ["超支剧目数", int(s["over_budget_count"]), "部"],
        ["财务健康综合指数", float(intel["health_score"]), "满分 100 分"],
        ["OLS 相关系数 r", float(reg["pearson_r"]), f"决定系数 R² = {reg['r_squared']}（{reg['strength_label']}）"],
        ["在拍剧 EFC 高风险预警数", len(intel.get("efc_alerts", [])), "部（预计完工超支或触发越线提级）"],
    ]

    # Sheet 2: 短剧总台账（含 EFC 完工预测）
    drama_rows: list[list[Any]] = [[
        "剧目编号", "短剧名称", "题材", "频向", "阶段", "承制厂牌", "集数",
        "核定预算(万)", "累计实支(万)", "预测完工EFC(万)", "偏差率(%)",
        "累计分账(万)", "净利(万)", "分账收入倍数(x)", "红果热度(万)", "当前监管分级", "提审就绪", "来源口径",
        "净投资回报率 ROI（%）", "成本基数(万)", "按预算估算",
    ]]
    for d in dramas:
        efc = compute_drama_efc(d)
        drama_rows.append([
            d.drama_code, d.title, d.genre, d.channel, d.stage,
            d.studio.name if d.studio else "", int(d.episodes),
            round(float(d.budget_planned), 2), round(float(d.actual_cost), 2), float(efc["efc"]),
            round(float(d.overrun_rate), 1), round(float(d.revenue_actual), 2),
            round(float(d.net_profit), 2), d.revenue_multiple, int(d.hongguo_heat),
            d.current_tier, "就绪" if d.submission_ready else "阻断",
            "红果直采精算" if d.is_hongguo_import else "自研账本",
            d.true_roi_pct if d.true_roi_pct is not None else "—", d.cost_basis, d.is_estimated_cost,
        ])

    # Sheet 3: 制作成本明细
    budget_rows: list[list[Any]] = [[
        "剧目编号", "短剧名称", "费用科目", "预算(万)", "实支(万)", "发生日期", "经办人", "凭证备注",
    ]]
    for d in dramas:
        for b in d.budget_entries:
            budget_rows.append([
                d.drama_code, d.title, b.category,
                round(float(b.planned_amount), 2), round(float(b.actual_amount), 2),
                b.spent_date.isoformat(), b.handler, b.voucher_note or "",
            ])

    # Sheet 4: 分账回款流水
    rev_rows: list[list[Any]] = [[
        "剧目编号", "短剧名称", "结算账期", "分账渠道", "金额(万)", "到账状态", "结算日期", "经办人", "结算单号/备注",
    ]]
    for d in dramas:
        for r in d.revenue_entries:
            rev_rows.append([
                d.drama_code, d.title, r.settlement_month, r.channel_type,
                round(float(r.amount), 2), r.status, r.settled_date.isoformat(),
                r.handler, r.voucher_note or "",
            ])

    # Sheet 5: 合规审核台账
    comp_rows: list[list[Any]] = [[
        "剧目编号", "短剧名称", "备案号", "立项分级", "当前分级", "越线提级",
        "最短单集(秒)", "含AI内容", "审核状态", "提审就绪", "责任人", "审查意见",
    ]]
    for d in dramas:
        c = d.compliance
        comp_rows.append([
            d.drama_code, d.title, c.filing_code if c else "待申领",
            d.planned_tier, d.current_tier, "是" if d.is_tier_escalated else "否",
            int(d.min_episode_seconds), "是" if d.has_ai_content else "否",
            c.audit_status if c else "待自检", "就绪" if d.submission_ready else "阻断",
            c.reviewer if c else "", c.review_notes if c else "",
        ])

    return _pack_xlsx([
        ("01_经营总览", overview_rows),
        ("02_短剧总台账", drama_rows),
        ("03_制作成本明细", budget_rows),
        ("04_分账回款流水", rev_rows),
        ("05_合规审核台账", comp_rows),
    ])


def build_audit_archive_zip(genre: str = "", channel: str = "", stage: str = "") -> bytes:
    """一键打包完整制片结项审计归档包（.zip：多 Sheet Excel + 诊断简报 + 审计日志 + SHA-256 校验清单）。"""
    analytics = get_dashboard_analytics(genre=genre, channel=channel, stage=stage)
    xlsx_bytes = build_financial_workbook_xlsx(genre=genre, channel=channel, stage=stage)
    md_bytes = render_diagnostics_markdown(analytics).encode("utf-8")

    filters = {k: v for k, v in analytics["filters"].items() if v}
    scope = "筛选剧目" if filters else "全库"
    query = AuditLog.query
    if filters:
        matches = Drama.query.filter_by(**filters).with_entities(Drama.id)
        query = query.filter(AuditLog.drama_id.in_(matches.statement))
    logs = [log.to_dict() for log in query.order_by(AuditLog.id.desc()).yield_per(200)]
    logs_bytes = json.dumps(
        {
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "count": len(logs),
            "scope": scope,
            "filters": filters,
            "total_count": len(logs),
            "exported_count": len(logs),
            "truncated": False,
            "items": logs,
        },
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    files: list[tuple[str, bytes]] = [
        ("01_FrameLedger_财务总账.xlsx", xlsx_bytes),
        ("02_制片财务诊断简报.md", md_bytes),
        (f"03_{scope}变更审计日志.json", logs_bytes),
    ]
    manifest_lines = [
        "帧序 · FrameLedger v5.0 制片结项审计归档包",
        f"生成时间 (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"匹配剧目数: {analytics['summary']['matched_count']}",
        f"{scope}审计日志共 {len(logs)} 条，已导出 {len(logs)} 条，未截断。",
        "",
        "文件 SHA-256 完整性校验指纹：",
    ]
    for fname, data in files:
        digest = hashlib.sha256(data).hexdigest()
        manifest_lines.append(f"  {digest}  {fname} ({len(data):,} bytes)")
    manifest_bytes = ("\n".join(manifest_lines) + "\n").encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname, data in files:
            zf.writestr(fname, data)
        zf.writestr("00_MANIFEST_校验清单.txt", manifest_bytes)
    return buf.getvalue()
