"""合规工作台与数据看板共用的备案、核验及动态分级统计。"""

from collections import defaultdict
from sqlalchemy.orm import joinedload, selectinload

from src.extensions import db
from src.services.audit_service import describe_changes, record_change
from src.models import (
    AI_PROOFS, AUDIT_CHECKS, AUDIT_STATUSES, REGULATORY_TIERS, ComplianceAudit, Drama,
    compute_regulatory_tier as compute_regulatory_tier,
)
from src.services.drama_service import (
    ServiceValidationError, csv_text, get_drama_or_404, parse_flag, yes_no,
)


def compliance_row(drama: Drama) -> dict:
    """历史缺档仍可从工作台补办，保留统计分母。"""
    if drama.compliance:
        return drama.compliance.to_dict()
    return {
        "id": None, "drama_id": drama.id, "drama_code": drama.drama_code, "drama_title": drama.title,
        "budget_planned": drama.budget_planned, "actual_cost": drama.actual_cost, **drama.regulatory_metrics(),
        "filing_code": "待申领", "audit_status": "待自检", "reviewer": "待指派",
        "review_notes": "", "updated_at": None, "ai_proof_ref": "", "ai_proof_complete": False,
        **dict.fromkeys((*AUDIT_CHECKS, *AI_PROOFS), False),
    }


def update_compliance(drama_id: int, data: dict) -> ComplianceAudit:
    """只更新提交的字段，档案缺失时补建，全部校验通过后一次提交。"""
    drama = get_drama_or_404(drama_id)
    if not isinstance(data, dict) or not data:
        raise ServiceValidationError("请提交审核档案字段")
    cleaned = {}
    for field, value in data.items():
        if field in AUDIT_CHECKS or field in AI_PROOFS:
            cleaned[field] = parse_flag(value, field)
        elif field == "audit_status":
            if value not in AUDIT_STATUSES:
                raise ServiceValidationError("审核状态无效", field)
            cleaned[field] = value
        elif field in ("filing_code", "reviewer", "review_notes", "ai_proof_ref"):
            if not isinstance(value, str):
                raise ServiceValidationError("请填写文本", field)
            value = value.strip()
            if field == "ai_proof_ref" and len(value) > 80:
                raise ServiceValidationError("AI 证明材料归档编号或说明不能超过 80 字", field)
            if field == "filing_code" and not 1 <= len(value) <= 48:
                raise ServiceValidationError("备案号须为 1 至 48 个字符，未备案请填待申领", field)
            if field == "reviewer" and not 1 <= len(value) <= 60:
                raise ServiceValidationError("审核责任人须为 1 至 60 个字符", field)
            cleaned[field] = value
        else:
            raise ServiceValidationError("不支持修改该审核字段", field)
    creating = drama.compliance is None
    if creating:
        drama.compliance = ComplianceAudit(planned_tier=drama.planned_tier, **dict.fromkeys(AUDIT_CHECKS, False))
    audit = drama.compliance
    changes = describe_changes(audit, cleaned)
    for field, value in cleaned.items():
        setattr(audit, field, value)
    action = "create" if creating else "update"
    if cleaned.get("audit_status") == "审定通过" and drama.is_tier_escalated:
        action = "status_change"
        changes = f"{drama.current_tier}复审通过，{changes}"
    record_change("compliance", action, audit.reviewer or "审核组", changes, drama)
    db.session.commit()
    return audit


def list_compliance(args) -> dict:
    """筛选仅作用于台账，顶部指标与预警仍覆盖全库。"""
    status = args.get("status") or args.get("audit_status", "")
    tier = args.get("tier") or args.get("current_tier", "")
    if status and status not in AUDIT_STATUSES:
        raise ServiceValidationError("审核状态无效", "status")
    if tier and tier not in REGULATORY_TIERS:
        raise ServiceValidationError("监管层级无效", "tier")
    keyword = args.get("q", "").strip().casefold()
    warning = parse_flag(args.get("warning", args.get("escalated", "0")), "warning")
    rectify = parse_flag(args.get("rectify", "0"), "rectify")

    blocked = parse_flag(args.get("blocked", "0"), "blocked")
    ai_only = parse_flag(args.get("ai_only", "0"), "ai_only")
    projects = Drama.query.options(joinedload(Drama.compliance), selectinload(Drama.budget_entries))
    rows = [compliance_row(d) for d in projects.order_by(Drama.id)]
    alerts = [r for r in rows if r["tier_escalation_warning"]]
    passed = sum(r["audit_status"] == "审定通过" for r in rows)
    fixes = sum(r["audit_status"] == "需整改" for r in rows)
    checked = sum(all(r[key] for key in AUDIT_CHECKS) for r in rows)
    total = len(rows)
    blocked_alerts = [r for r in rows if not r["submission_ready"]]
    ready = total - len(blocked_alerts)
    summary = {
        "blocked": len(blocked_alerts), "ready": ready,
        "ready_rate": round(100 * ready / total, 1) if total else 0,
        "duration_failed": sum(r["min_episode_seconds"] < 60 for r in rows),
        "ai_count": sum(r["has_ai_content"] for r in rows),
        "ai_missing_proof": sum(r["has_ai_content"] and not r["ai_proof_complete"] for r in rows),
        "total": total, "approved": passed, "pending": total - passed, "rectify": fixes,
        "pass_rate": round(100 * passed / total, 1) if total else 0,
        "escalated": len(alerts),
        "escalated_100": sum(r["planned_tier"] == REGULATORY_TIERS[0] for r in alerts),
        "all_checked": checked,
        "all_checked_rate": round(100 * checked / total, 1) if total else 0,
    }
    items = [
        row for row in rows
        if (not status or row["audit_status"] == status)
        and (not tier or row["current_tier"] == tier)
        and (not blocked or not row["submission_ready"])
        and (not ai_only or row["has_ai_content"])
        and (not warning or row["tier_escalation_warning"])
        and (not rectify or row["audit_status"] == "需整改")
        and (not keyword or any(keyword in row[k].casefold()
                                for k in ("drama_title", "drama_code", "filing_code", "reviewer")))
    ]
    items.sort(key=lambda r: (not r["tier_escalation_warning"], r["audit_status"] != "需整改"))
    return {"items": items, "summary": summary, "alerts": alerts, "blocked_alerts": blocked_alerts}


def compliance_distribution(dramas: list[Drama]) -> dict:
    """监管层级按当前要求统计，堆叠条将越线剧单列，避免重复计数。"""
    status_counts = dict.fromkeys(AUDIT_STATUSES, 0)
    tier_counts = dict.fromkeys(REGULATORY_TIERS, 0)
    tier_labels = dict(zip(REGULATORY_TIERS, ("三类自审", "二类省局", "一类重点"), strict=True))
    buckets = dict.fromkeys((*tier_labels.values(), "越线提级"), 0)
    groups = defaultdict(list)
    for drama in dramas:
        status_counts[drama.compliance.audit_status if drama.compliance else "待自检"] += 1
        tier_counts[drama.current_tier] += 1
        groups[drama.studio.name].append(drama)

    studios = []
    for name, projects in groups.items():
        counts = dict.fromkeys(buckets, 0)
        for drama in projects:
            label = "越线提级" if drama.is_tier_escalated else tier_labels[drama.current_tier]
            counts[label] += 1
            buckets[label] += 1
        rois = [d.net_roi for d in projects if d.revenue_actual > 0]
        studios.append({
            "studio_id": projects[0].studio_id, "name": name, "count": len(projects), "monetized_count": len(rois),
            "avg_roi": round(sum(rois) / len(rois), 2) if rois else 0.0,
            "distribution": counts,
        })
    studios.sort(key=lambda s: (-s["avg_roi"], -s["count"], s["name"]))
    return {"status_counts": status_counts, "tier_counts": tier_counts,
            "distribution": buckets, "studios": studios}


def export_compliance_csv(rows) -> str:
    headers = (
        "剧目编号", "短剧名称", "备案号", "审核责任人", "立项监管层级", "当前监管层级", "越线提级",
        "核定预算(万)", "实际支出(万)", "单集最短时长(秒)", "AI内容", *AUDIT_CHECKS.values(),
        *AI_PROOFS.values(), "AI证明归档编号", "审核状态", "提审就绪", "提审阻断原因", "审查意见",
    )
    return csv_text(headers, (
        (
            r["drama_code"], r["drama_title"], r["filing_code"], r["reviewer"], r["planned_tier"],
            r["current_tier"], yes_no(r["tier_escalation_warning"]), f"{r['budget_planned']:.2f}",
            f"{r['actual_cost']:.2f}", r["min_episode_seconds"], yes_no(r["has_ai_content"]),
            *(yes_no(r[k]) for k in (*AUDIT_CHECKS, *AI_PROOFS)), r["ai_proof_ref"], r["audit_status"],
            yes_no(r["submission_ready"]), "；".join(r["submission_blockers"]), r["review_notes"],
        )
        for r in rows
    ))
