"""ORM 数据模型层：对应 studios / dramas / shoot_schedules / budget_entries 四张关联表。"""

from __future__ import annotations

from datetime import datetime, date, timezone
from src.extensions import db


def _utc_now() -> datetime:
    """兼容 Python 3.12+，返回无时区标记的 UTC 时间以匹配 SQLite DATETIME。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)

GENRE_CHOICES = ("甜宠", "都市逆袭", "古装权谋", "悬疑反转", "年代轻喜", "职场现实")
CHANNEL_CHOICES = ("女频", "男频", "全龄")
STAGE_CHOICES = ("筹备立项", "开机拍摄", "后期剪辑", "投流测试", "红果热播", "已收官")
TIER_CHOICES = ("S", "A", "B")
SCHEDULE_STATUS_CHOICES = ("待拍摄", "拍摄中", "已杀青", "延期")
BUDGET_CATEGORY_CHOICES = (
    "剧本版权",
    "主演片酬",
    "服化道置景",
    "摄影灯光器材",
    "后期剪辑特效",
    "宣发投流素材",
)
PALETTE_CHOICES = ("cinnabar", "ink", "amber", "jade", "ochre", "slate")


class Studio(db.Model):
    """承制厂牌与主创团队表。"""

    __tablename__ = "studios"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    producer = db.Column(db.String(60), nullable=False)
    lead_director = db.Column(db.String(60), nullable=False)
    city = db.Column(db.String(50), nullable=False)
    tier = db.Column(db.String(10), nullable=False, default="A")
    contact = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)

    dramas = db.relationship("Drama", back_populates="studio", lazy="selectin")

    @property
    def drama_count(self) -> int:
        return len(self.dramas)

    @property
    def total_planned_budget(self) -> float:
        return round(sum(d.budget_planned for d in self.dramas), 2)

    @property
    def total_revenue(self) -> float:
        return round(sum(d.revenue_actual for d in self.dramas), 2)

    @property
    def avg_roi(self) -> float:
        released = [d for d in self.dramas if d.revenue_actual > 0]
        if not released:
            return 0.0
        return round(sum(d.net_roi for d in released) / len(released), 2)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "producer": self.producer,
            "lead_director": self.lead_director,
            "city": self.city,
            "tier": self.tier,
            "contact": self.contact,
            "notes": self.notes,
            "drama_count": self.drama_count,
            "total_planned_budget": self.total_planned_budget,
            "total_revenue": self.total_revenue,
            "avg_roi": self.avg_roi,
        }


class Drama(db.Model):
    """红果微短剧项目主表。"""

    __tablename__ = "dramas"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    drama_code = db.Column(db.String(32), nullable=False, unique=True)
    title = db.Column(db.String(120), nullable=False)
    genre = db.Column(db.String(30), nullable=False)
    channel = db.Column(db.String(20), nullable=False)
    episodes = db.Column(db.Integer, nullable=False)
    stage = db.Column(db.String(30), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    release_date = db.Column(db.Date, nullable=True)
    budget_planned = db.Column(db.Float, nullable=False)
    hongguo_heat = db.Column(db.Integer, nullable=False, default=0)
    favorites_count = db.Column(db.Integer, nullable=False, default=0)
    revenue_actual = db.Column(db.Float, nullable=False, default=0.0)
    studio_id = db.Column(
        db.Integer,
        db.ForeignKey("studios.id", ondelete="RESTRICT"),
        nullable=False,
    )
    logline = db.Column(db.Text, nullable=False, default="")
    cover_palette = db.Column(db.String(30), nullable=False, default="cinnabar")
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    studio = db.relationship("Studio", back_populates="dramas", lazy="joined")
    schedules = db.relationship(
        "ShootSchedule",
        back_populates="drama",
        cascade="all, delete-orphan",
        order_by="ShootSchedule.shoot_day.asc()",
        lazy="selectin",
    )
    budget_entries = db.relationship(
        "BudgetEntry",
        back_populates="drama",
        cascade="all, delete-orphan",
        order_by="BudgetEntry.spent_date.desc()",
        lazy="selectin",
    )

    @property
    def actual_cost(self) -> float:
        """从成本流水表动态汇总实际制作支出（万元）。"""
        return round(sum(entry.actual_amount for entry in self.budget_entries), 2)

    @property
    def budget_variance(self) -> float:
        """实际支出与核定预算差额（正数为超支，负数为结余）。"""
        return round(self.actual_cost - self.budget_planned, 2)

    @property
    def budget_utilization(self) -> float:
        """预算执行率（%）。"""
        if self.budget_planned <= 0:
            return 0.0
        return round((self.actual_cost / self.budget_planned) * 100.0, 1)

    @property
    def overrun_rate(self) -> float:
        """超支率（%），正值代表超支幅度，负值代表结余比例。"""
        if self.budget_planned <= 0:
            return 0.0
        return round(((self.actual_cost - self.budget_planned) / self.budget_planned) * 100.0, 1)

    @property
    def is_over_budget(self) -> bool:
        return self.actual_cost > self.budget_planned

    @property
    def net_roi(self) -> float:
        """净投资回报倍数（分账收入 / 实际投入；无流水时按核定预算估算）。"""
        basis = self.actual_cost if self.actual_cost > 0 else self.budget_planned
        if basis <= 0 or self.revenue_actual <= 0:
            return 0.0
        return round(self.revenue_actual / basis, 2)

    @property
    def net_profit(self) -> float:
        """净收益（万元）。"""
        return round(self.revenue_actual - self.actual_cost, 2)

    @property
    def schedule_total(self) -> int:
        return len(self.schedules)

    @property
    def schedule_completed(self) -> int:
        return sum(1 for s in self.schedules if s.status == "已杀青")

    @property
    def schedule_delayed(self) -> int:
        return sum(1 for s in self.schedules if s.status == "延期")

    @property
    def schedule_progress(self) -> float:
        if not self.schedules:
            return 0.0
        return round((self.schedule_completed / len(self.schedules)) * 100.0, 1)

    def to_dict(self, include_children: bool = False) -> dict:
        payload = {
            "id": self.id,
            "drama_code": self.drama_code,
            "title": self.title,
            "genre": self.genre,
            "channel": self.channel,
            "episodes": self.episodes,
            "stage": self.stage,
            "start_date": self.start_date.isoformat() if isinstance(self.start_date, date) else str(self.start_date),
            "release_date": self.release_date.isoformat() if isinstance(self.release_date, date) else None,
            "budget_planned": round(self.budget_planned, 2),
            "actual_cost": self.actual_cost,
            "budget_utilization": self.budget_utilization,
            "overrun_rate": self.overrun_rate,
            "is_over_budget": self.is_over_budget,
            "hongguo_heat": self.hongguo_heat,
            "favorites_count": self.favorites_count,
            "revenue_actual": round(self.revenue_actual, 2),
            "net_roi": self.net_roi,
            "net_profit": self.net_profit,
            "studio_id": self.studio_id,
            "studio_name": self.studio.name if self.studio else "",
            "logline": self.logline,
            "cover_palette": self.cover_palette,
            "schedule_total": self.schedule_total,
            "schedule_completed": self.schedule_completed,
            "schedule_delayed": self.schedule_delayed,
            "schedule_progress": self.schedule_progress,
        }
        if include_children:
            payload["schedules"] = [s.to_dict() for s in self.schedules]
            payload["budget_entries"] = [b.to_dict() for b in self.budget_entries]
        return payload


class ShootSchedule(db.Model):
    """分日拍摄通告与节点排期表。"""

    __tablename__ = "shoot_schedules"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    drama_id = db.Column(
        db.Integer,
        db.ForeignKey("dramas.id", ondelete="CASCADE"),
        nullable=False,
    )
    shoot_day = db.Column(db.Integer, nullable=False)
    shoot_date = db.Column(db.Date, nullable=False)
    scene_range = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    lead_crew = db.Column(db.String(60), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="待拍摄")
    notes = db.Column(db.Text, nullable=False, default="")

    drama = db.relationship("Drama", back_populates="schedules", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "drama_id": self.drama_id,
            "drama_title": self.drama.title if self.drama else "",
            "drama_code": self.drama.drama_code if self.drama else "",
            "shoot_day": self.shoot_day,
            "shoot_date": self.shoot_date.isoformat() if isinstance(self.shoot_date, date) else str(self.shoot_date),
            "scene_range": self.scene_range,
            "location": self.location,
            "lead_crew": self.lead_crew,
            "status": self.status,
            "notes": self.notes,
        }


class BudgetEntry(db.Model):
    """分项制作成本与支出流水表。"""

    __tablename__ = "budget_entries"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    drama_id = db.Column(
        db.Integer,
        db.ForeignKey("dramas.id", ondelete="CASCADE"),
        nullable=False,
    )
    category = db.Column(db.String(30), nullable=False)
    planned_amount = db.Column(db.Float, nullable=False, default=0.0)
    actual_amount = db.Column(db.Float, nullable=False, default=0.0)
    spent_date = db.Column(db.Date, nullable=False)
    handler = db.Column(db.String(60), nullable=False)
    voucher_note = db.Column(db.Text, nullable=False, default="")

    drama = db.relationship("Drama", back_populates="budget_entries", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "drama_id": self.drama_id,
            "drama_title": self.drama.title if self.drama else "",
            "category": self.category,
            "planned_amount": round(self.planned_amount, 2),
            "actual_amount": round(self.actual_amount, 2),
            "variance": round(self.actual_amount - self.planned_amount, 2),
            "spent_date": self.spent_date.isoformat() if isinstance(self.spent_date, date) else str(self.spent_date),
            "handler": self.handler,
            "voucher_note": self.voucher_note,
        }
