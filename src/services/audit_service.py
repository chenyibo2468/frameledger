"""全站变更追踪。只向当前会话追加记录，提交和回滚均由业务操作负责。"""

from sqlalchemy import func, or_

from src.extensions import db
from src.models import AI_PROOFS, AUDIT_ACTIONS, AUDIT_CHECKS, AUDIT_ENTITIES, AuditLog, Drama

ENTITY_LABELS = dict(zip(AUDIT_ENTITIES, ("剧目", "厂牌", "通告", "成本", "合规", "回款"), strict=True))
ACTION_LABELS = dict(zip(AUDIT_ACTIONS, ("新增", "更新", "移除", "状态变更", "越线提级"), strict=True))

LABELS = {
    "drama_code": "剧目编号", "title": "剧名", "genre": "题材", "channel": "频向", "episodes": "集数",
    "stage": "制片阶段", "start_date": "开机日期", "release_date": "上线日期", "studio_id": "厂牌编号",
    "budget_planned": "预算（万元）", "is_special": "特殊题材", "revenue_actual": "分账（万元）",
    "min_episode_seconds": "单集最短时长（秒）", "has_ai_content": "含 AI 生成内容",
    "hongguo_heat": "峰值热度", "favorites_count": "追剧收藏", "logline": "剧情简介",
    "cover_palette": "封面配色", "cover_path": "封面海报", "cover_source": "封面模式", "data_origin": "档案来源",
    "name": "厂牌名", "producer": "总制片人", "lead_director": "核心导演",
    "city": "驻地", "tier": "厂牌等级", "contact": "联络方式", "notes": "备注",
    "filing_code": "备案号", "audit_status": "审核状态", "reviewer": "审核责任人",
    "review_notes": "审查意见", "ai_proof_ref": "AI 证明归档编号", **AUDIT_CHECKS, **AI_PROOFS,
}


def _display(value):
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, float):
        return f"{value:.2f}"
    return "未填" if value is None or value == "" else str(value)


def describe_changes(record, fields: dict) -> str:
    parts = []
    for key, new in fields.items():
        old = getattr(record, key)
        if old != new:
            parts.append(f"{LABELS[key]} {_display(old)} → {_display(new)}")
    return "，".join(parts) or "复核保存，字段无变化"


def record_change(entity_type: str, action: str, actor: str, summary: str, drama: Drama | None = None):
    db.session.add(AuditLog(
        drama_id=drama.id if drama else None,
        drama_code=drama.drama_code if drama else "",
        drama_title=drama.title if drama else "",
        entity_type=entity_type, action=action, actor=actor, summary=summary,
    ))


def record_escalation(drama, actor, old_tier, new_tier, amount):
    record_change("compliance", "tier_escalated", actor,
                  f"【高优先级】实支 {amount:.2f} 万元，越线提级，{old_tier} → {new_tier}，请安排复审", drama)


def audit_filters(args):
    return {key: args[key].strip() for key in ("entity_type", "action", "q") if args.get(key, "").strip()}


def audit_summary():
    """全库计数不受分页、筛选影响。厂牌事件本来就没有剧号。"""
    return db.session.query(
        func.count(AuditLog.id).label("total"),
        func.count().filter(AuditLog.action == "tier_escalated").label("priority"),
        func.count().filter(AuditLog.drama_id.is_(None), AuditLog.drama_code != "").label("deleted"),
        func.count(func.distinct(AuditLog.entity_type)).label("entities"),
    ).one()


def list_audit_logs(*, drama_id=None, entity_type="", action="", q="", page=1, per_page=50) -> dict:
    """按时间倒序，时间相同时按编号倒序。删剧后仍可按编号搜索快照。"""
    query = AuditLog.query
    if drama_id is not None:
        query = query.filter_by(drama_id=drama_id)
    if entity_type:
        if entity_type not in AUDIT_ENTITIES:
            raise ValueError("审计对象类型无效")
        query = query.filter_by(entity_type=entity_type)
    if action:
        if action not in AUDIT_ACTIONS:
            raise ValueError("审计动作无效")
        query = query.filter_by(action=action)
    if q.strip():
        matches = [col.contains(q.strip(), autoescape=True) for col in
                   (AuditLog.drama_code, AuditLog.drama_title, AuditLog.actor, AuditLog.summary)]
        if q.strip() == "历史补录":
            matches.append(AuditLog.summary.contains("历史剧目补录"))  # 兼容旧版越权审计
        query = query.filter(or_(*matches))
    query = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if per_page is None:
        return {"data": (item.to_dict() for item in query.yield_per(200))}
    total = query.order_by(None).count()
    pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, pages)
    items = query.offset((page - 1) * per_page).limit(per_page)
    return {"total": total, "page": page, "pages": pages, "data": [item.to_dict() for item in items]}
