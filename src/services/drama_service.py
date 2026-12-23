"""核心业务服务层：负责 4 张关联表的 CRUD、输入校验、检索筛选、外键保护与 CSV 导出。"""

from __future__ import annotations

import csv
import io
import math
from datetime import date, datetime, timezone
from sqlalchemy import or_

from src.extensions import db
from src.models import (
    BUDGET_CATEGORY_CHOICES,
    CHANNEL_CHOICES,
    GENRE_CHOICES,
    PALETTE_CHOICES,
    SCHEDULE_STATUS_CHOICES,
    STAGE_CHOICES,
    TIER_CHOICES,
    BudgetEntry,
    Drama,
    ShootSchedule,
    Studio,
)


class ServiceValidationError(ValueError):
    """业务输入校验异常，携带面向用户的清晰中文提示与定位字段。"""

    def __init__(self, message: str, field: str | None = None, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.field = field
        self.status_code = status_code


def _parse_date(raw: str | date | None, field_name: str, required: bool = True) -> date | None:
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    text = (raw or "").strip()
    if not text:
        if required:
            raise ServiceValidationError(f"请填写{field_name}（格式 YYYY-MM-DD）", field=field_name)
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ServiceValidationError(f"{field_name}日期格式无效，请使用 YYYY-MM-DD", field=field_name) from exc


def _parse_int(raw, field_name: str, min_val: int, max_val: int, default: int | None = None) -> int:
    if (raw is None or str(raw).strip() == "") and default is not None:
        return default
    try:
        val = int(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise ServiceValidationError(f"{field_name}必须为整数", field=field_name) from exc
    if val < min_val or val > max_val:
        raise ServiceValidationError(f"{field_name}须介于 {min_val} 至 {max_val} 之间", field=field_name)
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

def list_dramas(
    keyword: str = "",
    genre: str = "",
    channel: str = "",
    stage: str = "",
    studio_id: int | None = None,
    sort_by: str = "heat_desc",
    page: int = 1,
    per_page: int | None = 9,
) -> dict:
    """多条件组合检索剧目，支持排序与分页。"""
    query = Drama.query.join(Studio, Drama.studio_id == Studio.id)

    kw = (keyword or "").strip()
    if kw:
        like_expr = f"%{kw}%"
        query = query.filter(
            or_(
                Drama.title.ilike(like_expr),
                Drama.drama_code.ilike(like_expr),
                Drama.logline.ilike(like_expr),
                Studio.name.ilike(like_expr),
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

    items = query.all()

    sort_key_map = {
        "heat_desc": (lambda d: (d.hongguo_heat, d.revenue_actual), True),
        "roi_desc": (lambda d: (d.net_roi, d.revenue_actual), True),
        "budget_desc": (lambda d: (d.budget_planned, d.actual_cost), True),
        "overrun_desc": (lambda d: (d.overrun_rate, d.actual_cost), True),
        "date_desc": (lambda d: (d.start_date, d.id), True),
        "code_asc": (lambda d: d.drama_code, False),
    }
    key_fn, reverse = sort_key_map.get(sort_by, sort_key_map["heat_desc"])
    items.sort(key=key_fn, reverse=reverse)

    total = len(items)
    if per_page is None or per_page <= 0:
        return {
            "items": items,
            "total": total,
            "page": 1,
            "pages": 1,
            "per_page": total or 1,
        }

    pages = max(1, math.ceil(total / per_page))
    safe_page = max(1, min(page, pages))
    start = (safe_page - 1) * per_page
    return {
        "items": items[start : start + per_page],
        "total": total,
        "page": safe_page,
        "pages": pages,
        "per_page": per_page,
    }


def get_drama_or_404(drama_id: int) -> Drama:
    drama = db.session.get(Drama, drama_id)
    if not drama:
        raise ServiceValidationError(f"未找到 ID 为 {drama_id} 的短剧档案", status_code=404)
    return drama


def _validate_drama_payload(data: dict, editing_id: int | None = None) -> dict:
    drama_code = (data.get("drama_code") or "").strip().upper()
    if not drama_code or len(drama_code) < 3 or len(drama_code) > 32:
        raise ServiceValidationError("剧目编号长度须为 3~32 位（示例：HG-2026-29）", field="drama_code")

    existing = Drama.query.filter(Drama.drama_code == drama_code).first()
    if existing and existing.id != editing_id:
        raise ServiceValidationError(f"剧目编号「{drama_code}」已存在，请更换唯一编号", field="drama_code")

    title = (data.get("title") or "").strip()
    if not title or len(title) > 120:
        raise ServiceValidationError("请填写 1~120 字以内的短剧名称", field="title")

    genre = (data.get("genre") or "").strip()
    if genre not in GENRE_CHOICES:
        raise ServiceValidationError(f"题材赛道无效，可选：{', '.join(GENRE_CHOICES)}", field="genre")

    channel = (data.get("channel") or "").strip()
    if channel not in CHANNEL_CHOICES:
        raise ServiceValidationError(f"受众频向无效，可选：{', '.join(CHANNEL_CHOICES)}", field="channel")

    stage = (data.get("stage") or "").strip()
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

    studio_id = _parse_int(data.get("studio_id"), "承制厂牌", 1, 999999)
    studio = db.session.get(Studio, studio_id)
    if not studio:
        raise ServiceValidationError("所选承制厂牌不存在，请重新选择", field="studio_id")

    palette = (data.get("cover_palette") or "cinnabar").strip()
    if palette not in PALETTE_CHOICES:
        palette = "cinnabar"

    logline = (data.get("logline") or "").strip()
    if len(logline) > 500:
        raise ServiceValidationError("剧情看点简介不能超过 500 字", field="logline")

    return {
        "drama_code": drama_code,
        "title": title,
        "genre": genre,
        "channel": channel,
        "episodes": episodes,
        "stage": stage,
        "start_date": start_date,
        "release_date": release_date,
        "budget_planned": budget_planned,
        "hongguo_heat": hongguo_heat,
        "favorites_count": favorites_count,
        "revenue_actual": revenue_actual,
        "studio_id": studio_id,
        "logline": logline,
        "cover_palette": palette,
    }


def create_drama(data: dict) -> Drama:
    cleaned = _validate_drama_payload(data)
    drama = Drama(**cleaned)
    db.session.add(drama)
    db.session.commit()
    return drama


def update_drama(drama_id: int, data: dict) -> Drama:
    drama = get_drama_or_404(drama_id)
    cleaned = _validate_drama_payload(data, editing_id=drama.id)
    for k, v in cleaned.items():
        setattr(drama, k, v)
    drama.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.commit()
    return drama


def delete_drama(drama_id: int) -> str:
    drama = get_drama_or_404(drama_id)
    title = drama.title
    db.session.delete(drama)
    db.session.commit()
    return title


# ---------------------------------------------------------------------------
# 2. 承制厂牌（Studio）CRUD 与外键保护
# ---------------------------------------------------------------------------

def list_studios() -> list[Studio]:
    return Studio.query.order_by(Studio.tier.desc(), Studio.id.asc()).all()


def _validate_studio_payload(data: dict, editing_id: int | None = None) -> dict:
    name = (data.get("name") or "").strip()
    if not name or len(name) > 100:
        raise ServiceValidationError("请填写 1~100 字以内的厂牌名称", field="name")

    existing = Studio.query.filter(Studio.name == name).first()
    if existing and existing.id != editing_id:
        raise ServiceValidationError(f"承制厂牌「{name}」已存在", field="name")

    producer = (data.get("producer") or "").strip()
    lead_director = (data.get("lead_director") or "").strip()
    city = (data.get("city") or "").strip()
    contact = (data.get("contact") or "").strip()
    if not producer or not lead_director or not city or not contact:
        raise ServiceValidationError("总制片人、核心导演、制作驻地与联络方式均为必填项", field="producer")

    tier = (data.get("tier") or "A").strip().upper()
    if tier not in TIER_CHOICES:
        raise ServiceValidationError("厂牌等级仅支持 S / A / B", field="tier")

    notes = (data.get("notes") or "").strip()[:300]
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
    db.session.commit()
    return studio


def update_studio(studio_id: int, data: dict) -> Studio:
    studio = db.session.get(Studio, studio_id)
    if not studio:
        raise ServiceValidationError("未找到对应承制厂牌", status_code=404)
    cleaned = _validate_studio_payload(data, editing_id=studio.id)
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
    db.session.delete(studio)
    db.session.commit()
    return name


# ---------------------------------------------------------------------------
# 3. 拍摄通告（ShootSchedule）CRUD
# ---------------------------------------------------------------------------

def list_schedules(status: str = "", drama_id: int | None = None) -> list[ShootSchedule]:
    query = ShootSchedule.query.join(Drama, ShootSchedule.drama_id == Drama.id)
    if status and status in SCHEDULE_STATUS_CHOICES:
        query = query.filter(ShootSchedule.status == status)
    if drama_id:
        query = query.filter(ShootSchedule.drama_id == drama_id)
    return query.order_by(ShootSchedule.shoot_date.desc(), ShootSchedule.id.desc()).all()


def create_schedule(drama_id: int, data: dict) -> ShootSchedule:
    get_drama_or_404(drama_id)
    shoot_day = _parse_int(data.get("shoot_day"), "拍摄日序", 1, 60)
    shoot_date = _parse_date(data.get("shoot_date"), "拍摄日期", required=True)
    scene_range = (data.get("scene_range") or "").strip()
    location = (data.get("location") or "").strip()
    lead_crew = (data.get("lead_crew") or "").strip()
    if not scene_range or not location or not lead_crew:
        raise ServiceValidationError("场次范围、主要取景地与现场统筹均为必填项", field="scene_range")
    status = (data.get("status") or "待拍摄").strip()
    if status not in SCHEDULE_STATUS_CHOICES:
        raise ServiceValidationError("通告状态无效", field="status")
    notes = (data.get("notes") or "").strip()[:300]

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
    db.session.commit()
    return schedule


def update_schedule_status(schedule_id: int, status: str) -> ShootSchedule:
    schedule = db.session.get(ShootSchedule, schedule_id)
    if not schedule:
        raise ServiceValidationError("未找到对应拍摄通告", status_code=404)
    if status not in SCHEDULE_STATUS_CHOICES:
        raise ServiceValidationError("通告状态无效", field="status")
    schedule.status = status
    db.session.commit()
    return schedule


def delete_schedule(schedule_id: int) -> int:
    schedule = db.session.get(ShootSchedule, schedule_id)
    if not schedule:
        raise ServiceValidationError("未找到对应拍摄通告", status_code=404)
    drama_id = schedule.drama_id
    db.session.delete(schedule)
    db.session.commit()
    return drama_id


# ---------------------------------------------------------------------------
# 4. 成本核算流水（BudgetEntry）CRUD
# ---------------------------------------------------------------------------

def create_budget_entry(drama_id: int, data: dict) -> BudgetEntry:
    get_drama_or_404(drama_id)
    category = (data.get("category") or "").strip()
    if category not in BUDGET_CATEGORY_CHOICES:
        raise ServiceValidationError("费用科目无效", field="category")
    planned_amount = _parse_float(data.get("planned_amount"), "科目预算（万元）", 0.0, 5000.0, default=0.0)
    actual_amount = _parse_float(data.get("actual_amount"), "实际支出（万元）", 0.01, 5000.0)
    spent_date = _parse_date(data.get("spent_date"), "入账日期", required=True)
    handler = (data.get("handler") or "").strip()
    if not handler:
        raise ServiceValidationError("请填写经办人姓名", field="handler")
    voucher_note = (data.get("voucher_note") or "").strip()[:300]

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
    db.session.commit()
    return entry


def delete_budget_entry(entry_id: int) -> int:
    entry = db.session.get(BudgetEntry, entry_id)
    if not entry:
        raise ServiceValidationError("未找到对应成本流水记录", status_code=404)
    drama_id = entry.drama_id
    db.session.delete(entry)
    db.session.commit()
    return drama_id


# ---------------------------------------------------------------------------
# 5. CSV 导出与确定性 9:16 艺术打板封面生成参数
# ---------------------------------------------------------------------------

def export_dramas_csv(dramas: list[Drama]) -> str:
    """将筛选后的短剧片单导出为兼容 Excel 的 UTF-8 BOM CSV 字符串。"""
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        [
            "剧目编号",
            "短剧名称",
            "题材赛道",
            "频向",
            "总集数",
            "制片阶段",
            "承制厂牌",
            "开机日期",
            "红果上线日期",
            "核定预算(万)",
            "实际支出(万)",
            "超支率(%)",
            "红果峰值热度(万)",
            "追剧收藏(万)",
            "累计分账(万)",
            "净ROI(倍)",
        ]
    )
    for d in dramas:
        writer.writerow(
            [
                d.drama_code,
                d.title,
                d.genre,
                d.channel,
                d.episodes,
                d.stage,
                d.studio.name if d.studio else "",
                d.start_date.isoformat() if d.start_date else "",
                d.release_date.isoformat() if d.release_date else "",
                f"{d.budget_planned:.2f}",
                f"{d.actual_cost:.2f}",
                f"{d.overrun_rate:.1f}",
                d.hongguo_heat,
                d.favorites_count,
                f"{d.revenue_actual:.2f}",
                f"{d.net_roi:.2f}",
            ]
        )
    return buf.getvalue()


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
