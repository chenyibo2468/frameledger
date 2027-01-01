"""核心业务服务层：负责核心业务表的 CRUD、输入校验、检索筛选、外键保护与 CSV 导出。"""

from __future__ import annotations

import csv
import io
import math
from datetime import date, datetime
from sqlalchemy import case, func, or_
from sqlalchemy.orm import contains_eager, selectinload, with_expression

from src.extensions import db
from src.services.audit_service import describe_changes, record_change, record_escalation
from src.models import (
    BUDGET_CATEGORY_CHOICES,
    CHANNEL_CHOICES,
    COVER_SOURCE_CHOICES,
    DATA_ORIGIN_CHOICES,
    GENRE_CHOICES,
    PALETTE_CHOICES,
    SCHEDULE_STATUS_CHOICES,
    STAGE_CHOICES,
    TIER_CHOICES,
    REGULATORY_TIERS,
    BudgetEntry,
    ComplianceAudit,
    compute_regulatory_tier,
    review_required,
    submission_failures,
    Drama,
    ShootSchedule,
    Studio,
    _utc_now,
)


class ServiceValidationError(ValueError):
    """业务输入校验异常，携带面向用户的清晰中文提示与定位字段。"""

    def __init__(self, message: str, field: str | None = None, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.field = field
        self.status_code = status_code


def parse_flag(value, field: str) -> bool:
    if isinstance(value, (bool, int)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.lower() in ("0", "1", "true", "false", "on", "off"):
        return value.lower() in ("1", "true", "on")
    raise ServiceValidationError("开关值须为 0、1 或布尔值", field=field)


def _text(data, field, default=""):
    raw = data.get(field)
    if raw is None or raw == "":
        return default
    if not isinstance(raw, str):
        raise ServiceValidationError("请填写有效的文本", field)
    return raw.strip()


def _parse_date(raw: str | date | None, field_name: str, required: bool = True) -> date | None:
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if raw is not None and not isinstance(raw, str):
        raise ServiceValidationError(f"{field_name}日期格式无效，请使用 YYYY-MM-DD", field_name)
    text = (raw or "").strip()
    if not text:
        if required:
            raise ServiceValidationError(f"请填写{field_name}（格式 YYYY-MM-DD）", field=field_name)
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ServiceValidationError(f"{field_name}日期格式无效，请使用 YYYY-MM-DD", field=field_name) from exc


def _parse_int(raw, field_name: str, min_val: int, max_val: int, default: int | None = None,
               *, field: str | None = None) -> int:
    if (raw is None or str(raw).strip() == "") and default is not None:
        return default
    try:
        text = str(raw).strip()
        if not text.isdecimal():
            raise ValueError
        val = int(text)
    except (TypeError, ValueError) as exc:
        raise ServiceValidationError(f"{field_name}必须为整数", field=field or field_name) from exc
    if val < min_val or val > max_val:
        raise ServiceValidationError(f"{field_name}须介于 {min_val} 至 {max_val} 之间", field=field or field_name)
    return val


def _parse_float(raw, field_name: str, min_val: float, max_val: float = 100000.0, default: float | None = None) -> float:
    if (raw is None or str(raw).strip() == "") and default is not None:
        return default
    try:
        val = float(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise ServiceValidationError(f"{field_name}必须为有效数字", field=field_name) from exc
    if math.isnan(val) or math.isinf(val) or val < min_val or val > max_val:
        raise ServiceValidationError(f"{field_name}须介于 {min_val} 至 {max_val} 之间", field=field_name)
    return round(val, 2)


# ---------------------------------------------------------------------------
# 1. 红果微短剧（Drama）检索与 CRUD
# ---------------------------------------------------------------------------

def catalog_filters(args) -> dict:
    """片单页面、接口和导出共用筛选参数。"""
    tier = args.get("tier", "")
    if tier and tier not in REGULATORY_TIERS:
        raise ServiceValidationError("监管层级无效", "tier")
    return {
        "tier": tier,
        **{k: parse_flag(args.get(k, "0"), k) for k in ("over_budget", "escalated", "blocked", "ai_only")},
    }


def _tier_expression(amount):
    return case(
        (or_(Drama.is_special == 1, amount >= 300), REGULATORY_TIERS[2]),
        (amount >= 100, REGULATORY_TIERS[1]),
        else_=REGULATORY_TIERS[0],
    )


def list_dramas(
    keyword: str = "",
    genre: str = "",
    channel: str = "",
    stage: str = "",
    studio_id: int | None = None,
    sort_by: str = "heat_desc",
    page: int = 1,
    per_page: int | None = 9,
    *,
    tier: str = "",
    over_budget: bool = False,
    escalated: bool = False,
    blocked: bool = False,
    ai_only: bool = False,
    include_schedules: bool = True,
    include_revenues: bool = True,
) -> dict:
    """多条件组合检索剧目，支持排序与分页。"""
    query = Drama.query.join(Studio, Drama.studio_id == Studio.id)

    kw = (keyword or "").strip()
    if kw:
        literal = kw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like_expr = f"%{literal}%"
        query = query.filter(
            or_(
                Drama.title.ilike(like_expr, escape="\\"),
                Drama.drama_code.ilike(like_expr, escape="\\"),
                Drama.logline.ilike(like_expr, escape="\\"),
                Studio.name.ilike(like_expr, escape="\\"),
            )
        )

    if genre and genre in GENRE_CHOICES:
        query = query.filter(Drama.genre == genre)
    if channel and channel in CHANNEL_CHOICES:
        query = query.filter(Drama.channel == channel)
    if stage and stage in STAGE_CHOICES:
        query = query.filter(Drama.stage == stage)
    if studio_id:
        query = query.filter(Drama.studio_id == studio_id)

    if ai_only:
        query = query.filter(Drama.has_ai_content == 1)
    # 无成本或合规条件时，分页计数不必重复聚合成本流水。
    count_query = query
    costs = (
        db.session.query(BudgetEntry.drama_id, func.round(func.sum(BudgetEntry.actual_amount), 2).label("actual"))
        .group_by(BudgetEntry.drama_id).subquery()
    )
    actual = func.coalesce(costs.c.actual, 0.0)
    basis = case((actual > 0, actual), else_=Drama.budget_planned)
    current = _tier_expression(func.max(Drama.budget_planned, actual))
    raised = current != _tier_expression(Drama.budget_planned)
    query = query.outerjoin(costs, costs.c.drama_id == Drama.id).outerjoin(Drama.compliance)
    if tier:
        query = query.filter(current == tier)
    if over_budget:
        query = query.filter(actual > Drama.budget_planned)
    if escalated:
        query = query.filter(raised)
    if blocked:
        conditions = submission_failures(Drama, ComplianceAudit, raised)
        query = query.filter(or_(ComplianceAudit.id.is_(None), *conditions.values()))

    sort_keys = {
        "heat_desc": (Drama.hongguo_heat.desc(), Drama.revenue_actual.desc()),
        "roi_desc": (func.metric_round(Drama.revenue_actual / basis, 2).desc(), Drama.revenue_actual.desc()),
        "budget_desc": (Drama.budget_planned.desc(), actual.desc()),
        "overrun_desc": (func.metric_round((actual - Drama.budget_planned) / Drama.budget_planned * 100, 1).desc(),
                         actual.desc()),
        "date_desc": (Drama.start_date.desc(), Drama.id.desc()),
        "code_asc": (Drama.drama_code.asc(),),
    }
    if tier or over_budget or escalated or blocked:
        count_query = query
    total = count_query.with_entities(func.count(Drama.id)).scalar()
    query = query.options(
        contains_eager(Drama.studio), contains_eager(Drama.compliance),
        with_expression(Drama.aggregated_cost, actual),
    ).order_by(*sort_keys.get(sort_by, sort_keys["heat_desc"]), Drama.id)
    if include_schedules:
        query = query.options(selectinload(Drama.schedules))
    if include_revenues:
        query = query.options(selectinload(Drama.revenue_entries))

    if per_page is None or per_page <= 0:
        per_page = total or 1
    pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, pages))
    items = query.offset((page - 1) * per_page).limit(per_page).all()
    return {"items": items, "total": total, "page": page, "pages": pages, "per_page": per_page}


def get_drama_or_404(drama_id: int) -> Drama:
    drama = db.session.get(Drama, drama_id)
    if not drama:
        raise ServiceValidationError(f"未找到 ID 为 {drama_id} 的短剧档案", status_code=404)
    return drama


def _validate_drama_payload(data: dict, editing_id: int | None = None) -> dict:
    drama_code = _text(data, "drama_code").upper()
    if not drama_code or len(drama_code) < 3 or len(drama_code) > 32:
        raise ServiceValidationError("剧目编号长度须为 3~32 位（示例：HG-2026-29）", field="drama_code")

    existing = Drama.query.filter(Drama.drama_code == drama_code).first()
    if existing and existing.id != editing_id:
        raise ServiceValidationError(f"剧目编号「{drama_code}」已存在，请更换唯一编号", field="drama_code")

    title = _text(data, "title")
    if not title or len(title) > 120:
        raise ServiceValidationError("请填写 1~120 字以内的短剧名称", field="title")

    genre = _text(data, "genre")
    if genre not in GENRE_CHOICES:
        raise ServiceValidationError(f"题材赛道无效，可选：{', '.join(GENRE_CHOICES)}", field="genre")

    channel = _text(data, "channel")
    if channel not in CHANNEL_CHOICES:
        raise ServiceValidationError(f"受众频向无效，可选：{', '.join(CHANNEL_CHOICES)}", field="channel")

    stage = _text(data, "stage")
    if stage not in STAGE_CHOICES:
        raise ServiceValidationError(f"制片阶段无效，可选：{', '.join(STAGE_CHOICES)}", field="stage")

    episodes = _parse_int(data.get("episodes"), "总集数", 10, 200)
    start_date = _parse_date(data.get("start_date"), "开机日期", required=True)
    release_date = _parse_date(data.get("release_date"), "红果上线日期", required=False)
    if release_date and start_date and release_date < start_date:
        raise ServiceValidationError("红果上线日期不能早于开机日期", field="release_date")

    budget_planned = _parse_float(data.get("budget_planned"), "核定预算（万元）", 1.0, 5000.0)
    hongguo_heat = _parse_int(data.get("hongguo_heat"), "红果峰值热度（万）", 0, 100000, default=0)
    favorites_count = _parse_int(data.get("favorites_count"), "追剧收藏数（万）", 0, 50000, default=0)
    revenue_actual = _parse_float(data.get("revenue_actual"), "累计分账收入（万元）", 0.0, 50000.0, default=0.0)

    studio_id = _parse_int(data.get("studio_id"), "承制厂牌", 1, 2**63 - 1)
    studio = db.session.get(Studio, studio_id)
    if not studio:
        raise ServiceValidationError("所选承制厂牌不存在，请重新选择", field="studio_id")

    palette = _text(data, "cover_palette", "cinnabar")
    if palette not in PALETTE_CHOICES:
        palette = "cinnabar"

    logline = _text(data, "logline")
    if len(logline) > 500:
        raise ServiceValidationError("剧情看点简介不能超过 500 字", field="logline")

    optional = {}
    if "min_episode_seconds" in data:
        optional["min_episode_seconds"] = _parse_int(
            data["min_episode_seconds"], "单集最短时长（秒）", 15, 600, field="min_episode_seconds",
        )
    if "cover_path" in data:
        raw_cp = _text(data, "cover_path")
        if len(raw_cp) > 255:
            raise ServiceValidationError("封面路径长度不能超过 255 字符", field="cover_path")
        optional["cover_path"] = raw_cp
    if "cover_source" in data:
        cs = _text(data, "cover_source", "svg_slate")
        if cs not in COVER_SOURCE_CHOICES:
            raise ServiceValidationError("封面模式无效", field="cover_source")
        optional["cover_source"] = cs
    if "data_origin" in data:
        do = _text(data, "data_origin", "studio_ledger")
        if do not in DATA_ORIGIN_CHOICES:
            raise ServiceValidationError("档案来源标记无效", field="data_origin")
        optional["data_origin"] = do
    return {
        "drama_code": drama_code,
        "title": title,
        "genre": genre,
        "channel": channel,
        "episodes": episodes,
        **optional,
        **({"has_ai_content": parse_flag(data["has_ai_content"], "has_ai_content")} if "has_ai_content" in data else {}),
        "stage": stage,
        "start_date": start_date,
        "release_date": release_date,
        "budget_planned": budget_planned,
        **({"is_special": parse_flag(data["is_special"], "is_special")} if "is_special" in data else {}),
        "hongguo_heat": hongguo_heat,
        "favorites_count": favorites_count,
        "revenue_actual": revenue_actual,
        "studio_id": studio_id,
        "logline": logline,
        "cover_palette": palette,
    }


def validate_stage_gate(drama: Drama, previous_stage: str | None = None, *, new_escalation=False) -> None:
    """核验已合并的剧目和备案。原阶段不变时允许修补历史档案。"""
    if drama.stage == previous_stage or drama.stage not in {"投流测试", "红果热播", "已收官"}:
        return
    # 同一次编辑可能刚刚触发提级，旧层级的审核结论不能用于放行。
    blockers = drama.submission_blockers
    if new_escalation and not review_required(drama.compliance, True):
        blockers.append(f"越线提级至{drama.current_tier}，尚未复审通过")
    if blockers:
        message = (f"合规门禁拦截：《{drama.title}》尚未通过提审就绪核验，无法推进至「{drama.stage}」"
                   f"——{'；'.join(blockers)}")
        db.session.rollback()
        raise ServiceValidationError(message, field="stage")


def create_drama(data: dict) -> Drama:
    cleaned = _validate_drama_payload(data)
    drama = Drama(**cleaned)
    db.session.add(drama)
    db.session.flush()
    validate_stage_gate(drama)
    record_change("drama", "create", "制片组",
                  f"立项《{drama.title}》，核定预算 {drama.budget_planned:.2f} 万元，{drama.planned_tier}", drama)
    db.session.commit()
    return drama


def backfill_historical_drama(data: dict, drama_id: int | None = None) -> Drama:
    """总制片独立补录。既有档案仅允许订正历史阶段，保留真实的提审状态。"""
    from src.security import get_current_role_info

    role = get_current_role_info()
    if role["key"] != "producer":
        raise ServiceValidationError("仅总制片可补录历史档案", status_code=403)
    reason = _text(data, "backfill_reason")
    if len("".join(reason.split())) < 6:
        raise ServiceValidationError("请用至少 6 个非空白字符说明补录原因", "backfill_reason")
    if drama_id is None:
        drama = Drama(**_validate_drama_payload(data))
        db.session.add(drama)
        db.session.flush()
        previous, action, label = "未建档", "create", "历史建档"
    else:
        drama = get_drama_or_404(drama_id)
        stage = _text(data, "stage")
        if stage not in STAGE_CHOICES or stage == drama.stage:
            raise ServiceValidationError("请选择与原阶段不同的有效历史阶段", "stage")
        previous, action, label = drama.stage, "status_change", "历史阶段订正"
        drama.stage = stage
    record_change("drama", action, role["label"],
                  f"【历史补录】{label}《{drama.title}》阶段 {previous} → {drama.stage}，补录原因：{reason}", drama)
    db.session.commit()
    return drama


def update_drama(drama_id: int, data: dict, *, partial: bool = False) -> Drama:
    drama = get_drama_or_404(drama_id)
    if partial:
        editable = (
            "drama_code", "title", "genre", "channel", "episodes", "stage", "start_date",
            "min_episode_seconds", "has_ai_content", "release_date", "budget_planned",
            "is_special", "hongguo_heat", "favorites_count",
            "revenue_actual", "studio_id", "logline", "cover_palette",
            "cover_path", "cover_source",
        )
        if not data or data.keys() - set(editable):
            raise ServiceValidationError("请提交可修改的剧目字段")
        data = {**{k: getattr(drama, k) for k in editable}, **data}
    # 有流水时忽略客户端传入的总额，累计值也可能超过单笔金额上限。
    if drama.revenue_entries:
        data = {k: v for k, v in data.items() if k != "revenue_actual"}
    cleaned = _validate_drama_payload(data, editing_id=drama.id)
    if "revenue_actual" not in data:
        cleaned.pop("revenue_actual")
    changes = describe_changes(drama, cleaned)
    previous_stage = drama.stage
    old_tier, was_escalated = drama.current_tier, drama.is_tier_escalated
    for k, v in cleaned.items():
        setattr(drama, k, v)
    new_escalation = drama.is_tier_escalated and (not was_escalated or old_tier != drama.current_tier)
    validate_stage_gate(drama, previous_stage, new_escalation=new_escalation)
    record_change("drama", "update", "制片组", changes, drama)
    if new_escalation:
        record_escalation(drama, "制片组", drama.planned_tier, drama.current_tier, drama.actual_cost)
    drama.updated_at = _utc_now()
    db.session.commit()
    return drama


def delete_drama(drama_id: int) -> str:
    drama = get_drama_or_404(drama_id)
    title = drama.title
    record_change("drama", "delete", "制片组", f"删除《{title}》及关联通告、成本、回款与备案", drama)
    db.session.flush()
    db.session.delete(drama)
    db.session.commit()
    return title


def transition_drama_stage(drama_id: int, target_stage: str, actor: str = "制片看板") -> Drama:
    """制片流水线看板拖拽流转阶段，强制执行 12 月 1 日合规提审门禁。"""
    stage = (target_stage or "").strip()
    if stage not in STAGE_CHOICES:
        raise ServiceValidationError("目标制片阶段无效", field="stage")

    drama = get_drama_or_404(drama_id)
    if drama.stage == stage:
        return drama

    prev = drama.stage
    drama.stage = stage
    validate_stage_gate(drama, prev)
    drama.updated_at = _utc_now()
    record_change(
        "drama",
        "update",
        actor,
        f"制片看板流转《{drama.title}》阶段：{prev} → {stage}",
        drama,
    )
    db.session.commit()
    return drama


# ---------------------------------------------------------------------------
# 2. 承制厂牌（Studio）CRUD 与外键保护
# ---------------------------------------------------------------------------

def list_studios(*, with_metrics: bool = False) -> list[Studio]:
    weight = case({"S": 0, "A": 1, "B": 2}, value=Studio.tier, else_=3)
    query = Studio.query.order_by(weight, Studio.id.asc())
    if with_metrics:
        query = query.options(selectinload(Studio.dramas).selectinload(Drama.budget_entries))
    return query.all()


def next_drama_code() -> str:
    """只扫描本年度同前缀编号，忽略测试编号等非数字后缀。"""
    prefix = "HG-2026-"
    codes = Drama.query.with_entities(Drama.drama_code).filter(Drama.drama_code.startswith(prefix))
    suffixes = (code[len(prefix):] for code, in codes)
    latest = max((int(s) for s in suffixes if s.isascii() and s.isdecimal()), default=0)
    return f"{prefix}{latest + 1:02d}"


def _validate_studio_payload(data: dict, editing_id: int | None = None) -> dict:
    name = _text(data, "name")
    if not name or len(name) > 100:
        raise ServiceValidationError("请填写 1~100 字以内的厂牌名称", field="name")

    existing = Studio.query.filter(Studio.name == name).first()
    if existing and existing.id != editing_id:
        raise ServiceValidationError(f"承制厂牌「{name}」已存在", field="name")

    producer = _text(data, "producer")
    lead_director = _text(data, "lead_director")
    city = _text(data, "city")
    contact = _text(data, "contact")
    if not producer or not lead_director or not city or not contact:
        raise ServiceValidationError("总制片人、核心导演、制作驻地与联络方式均为必填项", field="producer")

    tier = _text(data, "tier", "A").upper()
    if tier not in TIER_CHOICES:
        raise ServiceValidationError("厂牌等级仅支持 S / A / B", field="tier")

    notes = _text(data, "notes")[:300]
    return {
        "name": name,
        "producer": producer,
        "lead_director": lead_director,
        "city": city,
        "tier": tier,
        "contact": contact,
        "notes": notes,
    }


def create_studio(data: dict) -> Studio:
    cleaned = _validate_studio_payload(data)
    studio = Studio(**cleaned)
    db.session.add(studio)
    record_change("studio", "create", studio.producer, f"登记厂牌「{studio.name}」，等级 {studio.tier}")
    db.session.commit()
    return studio


def update_studio(studio_id: int, data: dict) -> Studio:
    studio = db.session.get(Studio, studio_id)
    if not studio:
        raise ServiceValidationError("未找到对应承制厂牌", status_code=404)
    cleaned = _validate_studio_payload(data, editing_id=studio.id)
    record_change("studio", "update", cleaned["producer"], f"厂牌「{studio.name}」{describe_changes(studio, cleaned)}")
    for k, v in cleaned.items():
        setattr(studio, k, v)
    db.session.commit()
    return studio


def delete_studio(studio_id: int) -> str:
    studio = db.session.get(Studio, studio_id)
    if not studio:
        raise ServiceValidationError("未找到对应承制厂牌", status_code=404)
    if studio.drama_count > 0:
        raise ServiceValidationError(
            f"厂牌「{studio.name}」名下仍有 {studio.drama_count} 部关联短剧，请先转移或删除相关剧目后再移除该厂牌",
            status_code=409,
        )
    name = studio.name
    record_change("studio", "delete", studio.producer, f"移除厂牌「{name}」")
    db.session.delete(studio)
    db.session.commit()
    return name


# ---------------------------------------------------------------------------
# 3. 拍摄通告（ShootSchedule）CRUD
# ---------------------------------------------------------------------------

def list_schedules(status: str = "", drama_id: int | None = None) -> list[ShootSchedule]:
    query = ShootSchedule.query.join(ShootSchedule.drama).options(contains_eager(ShootSchedule.drama))
    if status and status in SCHEDULE_STATUS_CHOICES:
        query = query.filter(ShootSchedule.status == status)
    if drama_id:
        query = query.filter(ShootSchedule.drama_id == drama_id)
    return query.order_by(ShootSchedule.shoot_date.desc(), ShootSchedule.id.desc()).all()


def schedule_status_counts() -> dict:
    counts = dict.fromkeys(SCHEDULE_STATUS_CHOICES, 0)
    counts.update(db.session.query(ShootSchedule.status, func.count()).group_by(ShootSchedule.status).all())
    return counts


def create_schedule(drama_id: int, data: dict) -> ShootSchedule:
    drama = get_drama_or_404(drama_id)
    shoot_day = _parse_int(data.get("shoot_day"), "拍摄日序", 1, 60)
    shoot_date = _parse_date(data.get("shoot_date"), "拍摄日期", required=True)
    scene_range = _text(data, "scene_range")
    location = _text(data, "location")
    lead_crew = _text(data, "lead_crew")
    if not scene_range or not location or not lead_crew:
        raise ServiceValidationError("场次范围、主要取景地与现场统筹均为必填项", field="scene_range")
    status = _text(data, "status", "待拍摄")
    if status not in SCHEDULE_STATUS_CHOICES:
        raise ServiceValidationError("通告状态无效", field="status")
    notes = _text(data, "notes")[:300]

    schedule = ShootSchedule(
        drama_id=drama_id,
        shoot_day=shoot_day,
        shoot_date=shoot_date,
        scene_range=scene_range,
        location=location,
        lead_crew=lead_crew,
        status=status,
        notes=notes,
    )
    db.session.add(schedule)
    record_change("schedule", "create", lead_crew, f"新增第 {shoot_day} 日通告 {scene_range}，{location}，{status}", drama)
    db.session.commit()
    return schedule


def update_schedule_status(schedule_id: int, status: str) -> ShootSchedule:
    schedule = db.session.get(ShootSchedule, schedule_id)
    if not schedule:
        raise ServiceValidationError("未找到对应拍摄通告", status_code=404)
    if status not in SCHEDULE_STATUS_CHOICES:
        raise ServiceValidationError("通告状态无效", field="status")
    record_change("schedule", "status_change", schedule.lead_crew,
                  f"第 {schedule.shoot_day} 日通告 {schedule.scene_range}，{schedule.status} → {status}", schedule.drama)
    schedule.status = status
    db.session.commit()
    return schedule


def delete_schedule(schedule_id: int) -> int:
    schedule = db.session.get(ShootSchedule, schedule_id)
    if not schedule:
        raise ServiceValidationError("未找到对应拍摄通告", status_code=404)
    drama_id = schedule.drama_id
    record_change("schedule", "delete", schedule.lead_crew,
                  f"删除第 {schedule.shoot_day} 日通告 {schedule.scene_range}，原状态为{schedule.status}", schedule.drama)
    db.session.delete(schedule)
    db.session.commit()
    return drama_id


# ---------------------------------------------------------------------------
# 4. 成本核算流水（BudgetEntry）CRUD
# ---------------------------------------------------------------------------

def _record_budget_change(drama, entry, action):
    # 先落明细，再在同一写事务中查询总额，避免使用缓存的旧流水集合。
    db.session.flush()
    total = db.session.query(func.sum(BudgetEntry.actual_amount)).filter_by(drama_id=drama.id).scalar()
    after = round(total or 0.0, 2)
    adding = action == "create"
    before = round(after - entry.actual_amount if adding else after + entry.actual_amount, 2)
    old = compute_regulatory_tier(max(drama.budget_planned, before), drama.is_special)
    new = compute_regulatory_tier(max(drama.budget_planned, after), drama.is_special)
    summary = (f"{'入账' if adding else '撤销'}{entry.category} {entry.actual_amount:.2f} 万元，"
               f"累计实支 {before:.2f} → {after:.2f} 万元")
    if old != new:
        summary += f"，{old} → {new}"
    record_change("budget", action, entry.handler, summary, drama)
    if adding and old != new:
        record_escalation(drama, entry.handler, old, new, after)


def create_budget_entry(drama_id: int, data: dict) -> BudgetEntry:
    drama = get_drama_or_404(drama_id)
    category = _text(data, "category")
    if category not in BUDGET_CATEGORY_CHOICES:
        raise ServiceValidationError("费用科目无效", field="category")
    planned_amount = _parse_float(data.get("planned_amount"), "科目预算（万元）", 0.0, 5000.0, default=0.0)
    actual_amount = _parse_float(data.get("actual_amount"), "实际支出（万元）", 0.01, 5000.0)
    spent_date = _parse_date(data.get("spent_date"), "入账日期", required=True)
    handler = _text(data, "handler")
    if not handler:
        raise ServiceValidationError("请填写经办人姓名", field="handler")
    voucher_note = _text(data, "voucher_note")[:300]

    entry = BudgetEntry(
        drama_id=drama_id,
        category=category,
        planned_amount=planned_amount,
        actual_amount=actual_amount,
        spent_date=spent_date,
        handler=handler,
        voucher_note=voucher_note,
    )
    db.session.add(entry)
    _record_budget_change(drama, entry, "create")
    db.session.commit()
    return entry


def delete_budget_entry(entry_id: int) -> int:
    entry = db.session.get(BudgetEntry, entry_id)
    if not entry:
        raise ServiceValidationError("未找到对应成本流水记录", status_code=404)
    drama_id = entry.drama_id
    drama = entry.drama
    db.session.delete(entry)
    _record_budget_change(drama, entry, "delete")
    db.session.commit()
    return drama_id


# ---------------------------------------------------------------------------
# 5. CSV 导出与确定性 9:16 艺术打板封面生成参数
# ---------------------------------------------------------------------------

def _csv_safe_cell(value):
    """防止表格软件将用户文本解释为公式，保留负数等数值单元格。"""
    if isinstance(value, str) and value.lstrip(" ").startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return "'" + value
    return value


def csv_text(headers, rows) -> str:
    """所有台账统一输出带字节序标记的 UTF-8 文件。"""
    buf = io.StringIO(newline="")
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(_csv_safe_cell(value) for value in row)
    return buf.getvalue()


def yes_no(value):
    return "是" if value else "否"


def export_dramas_csv(dramas: list[Drama]) -> str:
    headers = (
        "剧目编号", "短剧名称", "题材赛道", "频向", "总集数", "制片阶段", "承制厂牌", "开机日期",
        "红果上线日期", "核定预算(万)", "实际支出(万)", "超支率(%)", "红果峰值热度(万)", "追剧收藏(万)",
        "累计分账(万)", "分账收入倍数(x)", "单集最短时长(秒)", "AI内容", "当前监管层级", "越线提级",
        "提审就绪", "审核状态", "已到账(万)", "对账中(万)", "回款率(%)",
        "净投资回报率 ROI(%)", "成本基数(万)", "按预算估算",
    )
    return csv_text(headers, (
        (
            d.drama_code, d.title, d.genre, d.channel, d.episodes, d.stage, d.studio.name if d.studio else "",
            d.start_date, d.release_date, f"{d.budget_planned:.2f}", f"{d.actual_cost:.2f}", d.overrun_rate,
            d.hongguo_heat, d.favorites_count, f"{d.revenue_actual:.2f}", f"{d.revenue_multiple:.2f}",
            d.min_episode_seconds, yes_no(d.has_ai_content), d.current_tier, yes_no(d.is_tier_escalated),
            yes_no(d.submission_ready), d.compliance.audit_status if d.compliance else "待自检",
            f"{d.revenue_received:.2f}", f"{d.revenue_reconciling:.2f}", f"{d.revenue_collection_rate:.2f}",
            d.true_roi_pct if d.true_roi_pct is not None else "—", d.cost_basis, yes_no(d.is_estimated_cost),
        )
        for d in dramas
    ))


COVER_PALETTES = {
    "cinnabar": {"bg": "#241312", "accent": "#C83226", "sub": "#E6B8A2", "grid": "rgba(244,241,234,0.10)"},
    "ink": {"bg": "#14171D", "accent": "#4F6D8C", "sub": "#CBD5E1", "grid": "rgba(244,241,234,0.09)"},
    "amber": {"bg": "#231B12", "accent": "#C47A2C", "sub": "#EDD8B8", "grid": "rgba(244,241,234,0.10)"},
    "jade": {"bg": "#121E1B", "accent": "#2E7D67", "sub": "#B9DFD3", "grid": "rgba(244,241,234,0.09)"},
    "ochre": {"bg": "#221914", "accent": "#A65E38", "sub": "#E6CDBB", "grid": "rgba(244,241,234,0.10)"},
    "slate": {"bg": "#191A1F", "accent": "#767268", "sub": "#D6D2C9", "grid": "rgba(244,241,234,0.09)"},
}


def get_cover_palette(palette_name: str | None) -> dict[str, str]:
    return COVER_PALETTES.get((palette_name or "cinnabar").strip(), COVER_PALETTES["cinnabar"])
