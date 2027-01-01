"""剧目、厂牌、通告、成本与回款流水、合规备案与变更审计的 ORM 模型。"""

from __future__ import annotations

from datetime import datetime, date, timezone
from math import fsum
from sqlalchemy import event
from sqlalchemy.orm import Session, column_property, query_expression
from sqlalchemy.ext.compiler import compiles
from src.extensions import db


def _utc_now() -> datetime:
    """兼容 Python 3.12+，返回无时区标记的 UTC 时间以匹配 SQLite DATETIME。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Flag(db.Boolean):
    """在 SQLite 中使用带 0、1 约束的整数列，读取时仍返回布尔值。"""


@compiles(Flag, "sqlite")
def _sqlite_flag(_type, _compiler, **_kwargs):
    return "INTEGER"


GENRE_CHOICES = ("甜宠", "都市逆袭", "古装权谋", "悬疑反转", "年代轻喜", "职场现实")
CHANNEL_CHOICES = ("女频", "男频", "全龄")
STAGE_CHOICES = ("筹备立项", "开机拍摄", "后期剪辑", "投流测试", "红果热播", "已收官")
TIER_CHOICES = ("S", "A", "B")
SCHEDULE_STATUS_CHOICES = ("待拍摄", "拍摄中", "已杀青", "延期")
REVENUE_CHANNELS = ("IAA广告分账", "保底买断", "阶梯激励", "版权二轮")
REVENUE_STATUSES = ("已到账", "对账中")
BUDGET_CATEGORY_CHOICES = (
    "剧本版权",
    "主演片酬",
    "服化道置景",
    "摄影灯光器材",
    "后期剪辑特效",
    "宣发投流素材",
)
PALETTE_CHOICES = ("cinnabar", "ink", "amber", "jade", "ochre", "slate")
COVER_SOURCE_CHOICES = ("svg_slate", "real_poster", "uploaded")
DATA_ORIGIN_CHOICES = ("studio_ledger", "hongguo_import")
REGULATORY_TIERS = ("三类-平台自审", "二类-省局审核", "一类-重点提级")
AUDIT_STATUSES = ("待自检", "平台初审", "省局复审", "审定通过", "需整改")
AUDIT_ENTITIES = ("drama", "studio", "schedule", "budget", "compliance", "revenue")
AUDIT_ACTIONS = ("create", "update", "delete", "status_change", "tier_escalated")
AI_PROOFS = {
    "ai_proof_console": "AI 软件操作台截图或录屏",
    "ai_proof_assets": "资产与剧集列表",
    "ai_proof_prompts": "不同集与分镜提示词",
    "ai_proof_clips": "分镜片段播放证明",
}
AUDIT_CHECKS = {
    "check_anti_vulgar": "反低俗霸总与拜金炫富",
    "check_elder_friendly": "中老年正向价值",
    "check_minor_safe": "未成年人保护",
    "check_no_addiction": "无诱导沉迷营销",
}


def review_required(audit, escalated):
    """原层级的结论不能代替越线后新一轮的复审。"""
    if audit is None:
        return escalated
    return escalated & ((audit.audit_status != "审定通过") | (audit.last_review_event == "tier_escalated"))


def submission_failures(drama, audit, escalated) -> dict:
    """字段可取实例值或 SQL 列，详情说明与数据库筛选使用相同的判定条件。"""
    return {
        "duration": drama.min_episode_seconds < 60,
        **{k: (drama.has_ai_content == 1) & (getattr(audit, k) == 0) for k in AI_PROOFS},
        "review": review_required(audit, escalated),
        **{k: getattr(audit, k) == 0 for k in AUDIT_CHECKS},
        "rectify": audit.audit_status == "需整改",
    }


def compute_regulatory_tier(amount_wan: float, is_special: bool = False) -> str:
    """按真人微短剧投资额（万元）及题材属性分级。"""
    if is_special or amount_wan >= 300:
        return REGULATORY_TIERS[2]
    return REGULATORY_TIERS[1] if amount_wan >= 100 else REGULATORY_TIERS[0]


def revenue_multiple(revenue: float, cost: float) -> float:
    return round(revenue / cost, 2) if cost > 0 and revenue > 0 else 0.0


def true_roi_pct(revenue: float, cost: float) -> float | None:
    """无成本基数时百分比未定义。有实支、无分账时亏损 100%。"""
    return round((revenue - cost) / cost * 100.0, 1) if cost > 0 else None


def format_roi_pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}%"


def aggregate_returns(dramas: list[Drama]) -> dict:
    """已变现单剧指标等权平均。全盘分母涵盖所有实支，不计预算估值。"""
    monetized = [d for d in dramas if d.revenue_actual > 0 and d.cost_basis > 0]
    count = len(monetized)
    avg = round(fsum(d.revenue_multiple for d in monetized) / count, 2) if count else 0.0
    avg_pct = round(fsum(d.true_roi_pct for d in monetized) / count, 1) if count else None
    revenue = round(fsum(d.revenue_actual for d in dramas), 2)
    actual = round(fsum(d.actual_cost for d in dramas), 2)
    multiple = revenue_multiple(revenue, actual)
    return {
        "monetized_count": count,
        "avg_revenue_multiple": avg, "avg_roi": avg, "avg_true_roi_pct": avg_pct,
        "portfolio_revenue_multiple": multiple, "portfolio_roi": multiple,
        "portfolio_true_roi_pct": true_roi_pct(revenue, actual),
    }


class Studio(db.Model):
    """承制厂牌与主创团队表。"""

    __tablename__ = "studios"
    __table_args__ = (
        db.CheckConstraint(db.column("tier").in_(TIER_CHOICES)),
        {"sqlite_autoincrement": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    producer = db.Column(db.String(60), nullable=False)
    lead_director = db.Column(db.String(60), nullable=False)
    city = db.Column(db.String(50), nullable=False)
    tier = db.Column(db.String(10), nullable=False, default="A")
    contact = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text, nullable=False, default="", server_default="")
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now, server_default=db.func.current_timestamp())

    dramas = db.relationship("Drama", back_populates="studio", lazy="select")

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
    def avg_revenue_multiple(self) -> float:
        return aggregate_returns(self.dramas)["avg_revenue_multiple"]

    @property
    def avg_true_roi_pct(self) -> float | None:
        return aggregate_returns(self.dramas)["avg_true_roi_pct"]

    @property
    def avg_roi(self) -> float:
        """兼容旧版已变现样本平均分账收入倍数。"""
        return self.avg_revenue_multiple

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
            **aggregate_returns(self.dramas),
        }


class Drama(db.Model):
    """红果微短剧项目主表。"""

    __tablename__ = "dramas"
    __table_args__ = (
        db.CheckConstraint(db.column("genre").in_(GENRE_CHOICES)),
        db.CheckConstraint(db.column("channel").in_(CHANNEL_CHOICES)),
        db.CheckConstraint(db.column("stage").in_(STAGE_CHOICES)),
        db.CheckConstraint("episodes >= 10 AND episodes <= 200"),
        db.CheckConstraint("min_episode_seconds >= 15 AND min_episode_seconds <= 600"),
        db.CheckConstraint("budget_planned > 0"),
        db.CheckConstraint("hongguo_heat >= 0"),
        db.CheckConstraint("favorites_count >= 0"),
        db.CheckConstraint("revenue_actual >= 0"),
        db.CheckConstraint(db.column("cover_source").in_(COVER_SOURCE_CHOICES)),
        db.CheckConstraint(db.column("data_origin").in_(DATA_ORIGIN_CHOICES)),
        db.Index("idx_dramas_studio_id", "studio_id"),
        db.Index("idx_dramas_genre_stage", "genre", "stage"),
        db.Index("idx_dramas_release_date", "release_date"),
        db.Index("idx_dramas_ai_duration", "has_ai_content", "min_episode_seconds"),
        {"sqlite_autoincrement": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    drama_code = db.Column(db.String(32), nullable=False, unique=True)
    title = db.Column(db.String(120), nullable=False)
    genre = db.Column(db.String(30), nullable=False)
    channel = db.Column(db.String(20), nullable=False)
    episodes = db.Column(db.Integer, nullable=False)
    min_episode_seconds = db.Column(db.Integer, nullable=False, default=75, server_default=db.text("75"))
    has_ai_content = db.Column(Flag(create_constraint=True), nullable=False, default=False, server_default=db.text("0"))
    stage = db.Column(db.String(30), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    release_date = db.Column(db.Date, nullable=True)
    budget_planned = db.Column(db.REAL, nullable=False)
    is_special = db.Column(Flag(create_constraint=True), nullable=False, default=False, server_default=db.text("0"))
    hongguo_heat = db.Column(db.Integer, nullable=False, default=0, server_default=db.text("0"))
    favorites_count = db.Column(db.Integer, nullable=False, default=0, server_default=db.text("0"))
    revenue_actual = db.Column(db.REAL, nullable=False, default=0.0, server_default=db.text("0"))
    studio_id = db.Column(
        db.Integer,
        db.ForeignKey("studios.id", ondelete="RESTRICT"),
        nullable=False,
    )
    logline = db.Column(db.Text, nullable=False, default="", server_default="")
    cover_palette = db.Column(db.String(30), nullable=False, default="cinnabar", server_default="cinnabar")
    cover_path = db.Column(db.String(255), nullable=False, default="", server_default="")
    cover_source = db.Column(db.String(20), nullable=False, default="svg_slate", server_default="svg_slate")
    data_origin = db.Column(db.String(20), nullable=False, default="studio_ledger", server_default="studio_ledger")
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now, server_default=db.func.current_timestamp())
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=_utc_now,
        server_default=db.func.current_timestamp(),
        onupdate=_utc_now,
    )

    # 片单查询直接使用数据库聚合值，其余场景按需读取明细。
    aggregated_cost = query_expression()
    studio = db.relationship("Studio", back_populates="dramas")
    compliance = db.relationship(
        "ComplianceAudit", back_populates="drama", uselist=False,
        cascade="all, delete-orphan",
    )
    schedules = db.relationship(
        "ShootSchedule",
        back_populates="drama",
        cascade="all, delete-orphan",
        order_by="ShootSchedule.shoot_day.asc()",
        lazy="select",
    )
    budget_entries = db.relationship(
        "BudgetEntry",
        back_populates="drama",
        cascade="all, delete-orphan",
        order_by="BudgetEntry.spent_date.desc()",
        lazy="select",
    )

    revenue_entries = db.relationship(
        "RevenueEntry", back_populates="drama", cascade="all, delete-orphan",
        order_by="(RevenueEntry.settlement_month.desc(), RevenueEntry.settled_date.desc(), RevenueEntry.id.desc())",
        lazy="select",
    )

    @property
    def revenue_received(self) -> float:
        return round(sum(e.amount for e in self.revenue_entries if e.status == "已到账"), 2)

    @property
    def revenue_reconciling(self) -> float:
        return round(sum(e.amount for e in self.revenue_entries if e.status == "对账中"), 2)

    @property
    def revenue_collection_rate(self) -> float:
        return round(self.revenue_received / self.revenue_actual * 100, 2) if self.revenue_actual else 0.0

    def revenue_metrics(self) -> dict:
        return {
            "revenue_actual": round(self.revenue_actual, 2),
            "revenue_received": self.revenue_received,
            "revenue_reconciling": self.revenue_reconciling,
            "revenue_collection_rate": self.revenue_collection_rate,
            "net_profit": self.net_profit,
            "net_roi": self.net_roi,
        }

    @property
    def actual_cost(self) -> float:
        """从成本流水表动态汇总实际制作支出（万元）。"""
        if self.aggregated_cost is not None and "budget_entries" not in self.__dict__:
            return self.aggregated_cost
        return round(sum(entry.actual_amount for entry in self.budget_entries), 2)

    @property
    def planned_tier(self) -> str:
        return compute_regulatory_tier(self.budget_planned, self.is_special)

    @property
    def current_tier(self) -> str:
        # 尚未付清的项目不能因实支偏低而降级。
        return compute_regulatory_tier(max(self.budget_planned, self.actual_cost), self.is_special)

    @property
    def is_tier_escalated(self) -> bool:
        return self.current_tier != self.planned_tier

    @property
    def tier_escalation_message(self) -> str:
        if not self.is_tier_escalated:
            return ""
        threshold = 300 if self.current_tier == REGULATORY_TIERS[2] else 100
        return (f"实际支出 {self.actual_cost:.2f} 万元，已达到 {threshold} 万元门槛。"
                f"须由{self.planned_tier}提级至{self.current_tier}，并同步顺延排期。")

    @property
    def submission_blockers(self) -> list[str]:
        audit = self.compliance
        if audit is None:
            # 缺档不能默认为核验通过，读取不写库，留待审核人员补建。
            audit = ComplianceAudit(audit_status="待自检", **dict.fromkeys((*AI_PROOFS, *AUDIT_CHECKS), False))
        failed = submission_failures(self, audit, self.is_tier_escalated)
        blockers = []
        if failed["duration"]:
            blockers.append(f"单集最短时长 {self.min_episode_seconds} 秒，低于 12 月 1 日平台 60 秒提审红线")
        proofs = [label for k, label in AI_PROOFS.items() if failed[k]]
        if proofs:
            blockers.append(f"含 AI 生成内容，尚缺 {len(proofs)} 项制作证明材料（{'、'.join(proofs)}）")
        if failed["review"]:
            blockers.append(f"越线提级至{self.current_tier}，尚未复审通过")
        checks = [label for k, label in AUDIT_CHECKS.items() if failed[k]]
        if self.compliance is None:
            blockers.append("合规备案缺失，请补建档案并完成专项核验")
        elif checks:
            blockers.append(f"专项整治核验未通过（{'、'.join(checks)}）")
        if failed["rectify"]:
            blockers.append("审核状态为需整改，请完成整改后再提审")
        return blockers

    @property
    def submission_ready(self) -> bool:
        return not self.submission_blockers

    def regulatory_metrics(self) -> dict:
        blockers = self.submission_blockers
        return {
            "min_episode_seconds": self.min_episode_seconds,
            "has_ai_content": self.has_ai_content,
            "submission_blockers": blockers,
            "review_required": review_required(self.compliance, self.is_tier_escalated),
            "submission_ready": not blockers,
            "is_tier_escalated": self.is_tier_escalated,
            "is_special": self.is_special,
            "planned_tier": self.planned_tier,
            "actual_tier": compute_regulatory_tier(self.actual_cost, self.is_special),
            "current_tier": self.current_tier,
            "tier_escalation_warning": self.is_tier_escalated,
            "tier_escalation_message": self.tier_escalation_message,
        }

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
    def is_estimated_cost(self) -> bool:
        return self.actual_cost <= 0 and self.revenue_actual > 0

    @property
    def cost_basis(self) -> float:
        """已产生收入但缺实支时以预算估算，未产生收支时仍按零计。"""
        return self.budget_planned if self.is_estimated_cost else self.actual_cost

    @property
    def revenue_multiple(self) -> float:
        return revenue_multiple(self.revenue_actual, self.cost_basis)

    @property
    def true_roi_pct(self) -> float | None:
        return true_roi_pct(self.revenue_actual, self.cost_basis)

    @property
    def net_roi(self) -> float:
        """兼容字段，表示分账收入倍数（x）。"""
        return self.revenue_multiple

    def return_metrics(self) -> dict:
        return {"revenue_multiple": self.revenue_multiple, "true_roi_pct": self.true_roi_pct}

    @property
    def net_profit(self) -> float:
        """净收益（万元）。"""
        return round(self.revenue_actual - self.cost_basis, 2)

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
    def has_poster_image(self) -> bool:
        return bool(self.cover_path and self.cover_source in ("real_poster", "uploaded"))

    @property
    def cover_url(self) -> str:
        if not self.has_poster_image:
            return ""
        return f"/media/covers/{self.cover_path.lstrip('/')}"

    @property
    def is_hongguo_import(self) -> bool:
        return self.data_origin == "hongguo_import"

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
            "cost_basis": self.cost_basis,
            "is_estimated_cost": self.is_estimated_cost,
            "budget_utilization": self.budget_utilization,
            "overrun_rate": self.overrun_rate,
            "is_over_budget": self.is_over_budget,
            "hongguo_heat": self.hongguo_heat,
            "favorites_count": self.favorites_count,
            **self.revenue_metrics(),
            **self.return_metrics(),
            "studio_id": self.studio_id,
            "studio_name": self.studio.name if self.studio else "",
            "logline": self.logline,
            "cover_palette": self.cover_palette,
            "cover_path": self.cover_path,
            "cover_source": self.cover_source,
            "cover_url": self.cover_url,
            "data_origin": self.data_origin,
            "schedule_total": self.schedule_total,
            "schedule_completed": self.schedule_completed,
            "schedule_delayed": self.schedule_delayed,
            "schedule_progress": self.schedule_progress,
            **self.regulatory_metrics(),
        }
        if include_children:
            payload["compliance"] = self.compliance.to_dict() if self.compliance else None
            payload["schedules"] = [s.to_dict() for s in self.schedules]
            payload["budget_entries"] = [b.to_dict() for b in self.budget_entries]
            payload["revenue_entries"] = [e.to_dict() for e in self.revenue_entries]
        return payload


class RevenueEntry(db.Model):
    """分账的确认金额同时包含已到账款与对账中款。"""

    __tablename__ = "revenue_entries"
    __table_args__ = (
        db.CheckConstraint(db.column("channel_type").in_(REVENUE_CHANNELS)),
        db.CheckConstraint(db.column("status").in_(REVENUE_STATUSES)),
        db.CheckConstraint("amount > 0 AND amount <= 50000 AND amount = round(amount, 2)"),
        db.CheckConstraint("length(trim(handler)) BETWEEN 1 AND 60"),
        db.CheckConstraint(
            "settlement_month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]' "
            "AND substr(settlement_month, 1, 4) <> '0000' AND substr(settlement_month, 6) BETWEEN '01' AND '12'"
        ),
        db.Index("idx_revenue_drama_month", "drama_id", "settlement_month"),
        db.Index("idx_revenue_status", "status"),
        {"sqlite_autoincrement": True},
    )
    id = db.Column(db.Integer, primary_key=True)
    drama_id = db.Column(db.Integer, db.ForeignKey("dramas.id", ondelete="CASCADE"), nullable=False)
    settlement_month = db.Column(db.String(7), nullable=False)
    channel_type = db.Column(db.String(30), nullable=False)
    amount = db.Column(db.REAL, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="已到账", server_default="已到账")
    settled_date = db.Column(db.Date, nullable=False)
    handler = db.Column(db.String(60), nullable=False)
    voucher_note = db.Column(db.Text, nullable=False, default="", server_default="")
    drama = db.relationship("Drama", back_populates="revenue_entries")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "drama_id": self.drama_id, "drama_code": self.drama.drama_code,
            "drama_title": self.drama.title, "settlement_month": self.settlement_month,
            "channel_type": self.channel_type, "amount": self.amount, "status": self.status,
            "settled_date": self.settled_date.isoformat(), "handler": self.handler,
            "voucher_note": self.voucher_note,
        }


class AuditLog(db.Model):
    """不可因删剧丢失的历史记录，剧目名称与编号保存变更当时的值。"""

    __tablename__ = "audit_logs"
    __table_args__ = (
        db.CheckConstraint(db.column("entity_type").in_(AUDIT_ENTITIES)),
        db.CheckConstraint(db.column("action").in_(AUDIT_ACTIONS)),
        db.Index("idx_audit_logs_created_at", "created_at"),
        db.Index("idx_audit_logs_drama_id", "drama_id"),
        {"sqlite_autoincrement": True},
    )
    id = db.Column(db.Integer, primary_key=True)
    drama_id = db.Column(db.Integer, db.ForeignKey("dramas.id", ondelete="SET NULL"))
    drama_code = db.Column(db.String(32), nullable=False, default="", server_default="")
    drama_title = db.Column(db.String(120), nullable=False, default="", server_default="")
    entity_type = db.Column(db.String(20), nullable=False)
    action = db.Column(db.String(20), nullable=False)
    actor = db.Column(db.String(60), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now, server_default=db.func.current_timestamp())

    def to_dict(self) -> dict:
        return {
            "id": self.id, "drama_id": self.drama_id, "drama_code": self.drama_code,
            "drama_title": self.drama_title, "entity_type": self.entity_type, "action": self.action,
            "actor": self.actor, "summary": self.summary, "created_at": self.created_at.isoformat(),
        }


class ComplianceAudit(db.Model):
    """审核结论人工维护，投资分级和越线提示由剧目决定。"""

    __tablename__ = "compliance_audits"
    __table_args__ = (
        db.CheckConstraint(db.column("planned_tier").in_(REGULATORY_TIERS)),
        db.CheckConstraint(db.column("audit_status").in_(AUDIT_STATUSES)),
        db.CheckConstraint("length(ai_proof_ref) <= 80"),
        db.Index("idx_compliance_status", "audit_status"),
        {"sqlite_autoincrement": True},
    )
    id = db.Column(db.Integer, primary_key=True)
    drama_id = db.Column(db.Integer, db.ForeignKey("dramas.id", ondelete="CASCADE"),
                         nullable=False, unique=True)
    filing_code = db.Column(db.String(48), nullable=False, default="待申领", server_default="待申领")
    planned_tier = db.Column(db.String(30), nullable=False)
    audit_status = db.Column(db.String(20), nullable=False, default="待自检", server_default="待自检")
    check_anti_vulgar = db.Column(Flag(create_constraint=True), nullable=False, default=True, server_default=db.text("1"))
    check_elder_friendly = db.Column(Flag(create_constraint=True), nullable=False, default=True, server_default=db.text("1"))
    check_minor_safe = db.Column(Flag(create_constraint=True), nullable=False, default=True, server_default=db.text("1"))
    check_no_addiction = db.Column(Flag(create_constraint=True), nullable=False, default=True, server_default=db.text("1"))
    ai_proof_console = db.Column(Flag(create_constraint=True), nullable=False, default=False, server_default=db.text("0"))
    ai_proof_assets = db.Column(Flag(create_constraint=True), nullable=False, default=False, server_default=db.text("0"))
    ai_proof_prompts = db.Column(Flag(create_constraint=True), nullable=False, default=False, server_default=db.text("0"))
    ai_proof_clips = db.Column(Flag(create_constraint=True), nullable=False, default=False, server_default=db.text("0"))
    ai_proof_ref = db.Column(db.String(80), nullable=False, default="", server_default="")
    reviewer = db.Column(db.String(60), nullable=False, default="待指派", server_default="待指派")
    review_notes = db.Column(db.Text, nullable=False, default="", server_default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=_utc_now, server_default=db.func.current_timestamp(), onupdate=_utc_now)
    drama = db.relationship("Drama", back_populates="compliance")

    # 提级前的审定不能替代新层级复审。使用台账事件顺序，避免覆盖原人工结论。
    last_review_event = column_property(
        db.select(AuditLog.action).where(
            AuditLog.drama_id == drama_id, AuditLog.entity_type == "compliance",
            AuditLog.action.in_(("tier_escalated", "status_change")),
        ).order_by(AuditLog.id.desc()).limit(1).scalar_subquery()
    )

    @property
    def submission_ready(self) -> bool:
        return self.drama.submission_ready

    @property
    def submission_blockers(self) -> list[str]:
        return self.drama.submission_blockers

    @property
    def ai_proof_complete(self) -> bool:
        return all(getattr(self, k) for k in AI_PROOFS)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "drama_id": self.drama_id, "drama_title": self.drama.title,
            "drama_code": self.drama.drama_code, "budget_planned": self.drama.budget_planned,
            "actual_cost": self.drama.actual_cost, **self.drama.regulatory_metrics(),
            "filing_code": self.filing_code, "audit_status": self.audit_status,
            **{key: getattr(self, key) for key in (*AUDIT_CHECKS, *AI_PROOFS)},
            "ai_proof_ref": self.ai_proof_ref, "ai_proof_complete": self.ai_proof_complete,
            "reviewer": self.reviewer, "review_notes": self.review_notes,
            "updated_at": self.updated_at.isoformat(),
        }


@event.listens_for(Session, "before_flush")
def _sync_planned_tier(session, _flush_context, _instances):
    """立项和改预算与主档案在同一事务写入，保留手工填写的审核信息。"""
    for drama in session.new.union(session.dirty):
        if isinstance(drama, Drama) and drama not in session.deleted:
            if drama.compliance is None:
                if drama not in session.new:
                    # 历史缺档由合规工作台补建，普通改剧与回款不能自动勾选专项核验。
                    continue
                drama.compliance = ComplianceAudit()
            drama.compliance.planned_tier = drama.planned_tier


class ShootSchedule(db.Model):
    """分日拍摄通告与节点排期表。"""

    __tablename__ = "shoot_schedules"
    __table_args__ = (
        db.CheckConstraint("shoot_day >= 1 AND shoot_day <= 60"),
        db.CheckConstraint(db.column("status").in_(SCHEDULE_STATUS_CHOICES)),
        db.Index("idx_schedules_drama_status", "drama_id", "status"),
        db.Index("idx_schedules_date", "shoot_date"),
        {"sqlite_autoincrement": True},
    )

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
    notes = db.Column(db.Text, nullable=False, default="", server_default="")

    drama = db.relationship("Drama", back_populates="schedules")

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
    __table_args__ = (
        db.CheckConstraint(db.column("category").in_(BUDGET_CATEGORY_CHOICES)),
        db.CheckConstraint("planned_amount >= 0"),
        db.CheckConstraint("actual_amount >= 0"),
        db.Index("idx_budget_drama_category", "drama_id", "category"),
        db.Index("idx_budget_spent_date", "spent_date"),
        {"sqlite_autoincrement": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    drama_id = db.Column(
        db.Integer,
        db.ForeignKey("dramas.id", ondelete="CASCADE"),
        nullable=False,
    )
    category = db.Column(db.String(30), nullable=False)
    planned_amount = db.Column(db.REAL, nullable=False, default=0.0)
    actual_amount = db.Column(db.REAL, nullable=False, default=0.0)
    spent_date = db.Column(db.Date, nullable=False)
    handler = db.Column(db.String(60), nullable=False)
    voucher_note = db.Column(db.Text, nullable=False, default="", server_default="")

    drama = db.relationship("Drama", back_populates="budget_entries")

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
