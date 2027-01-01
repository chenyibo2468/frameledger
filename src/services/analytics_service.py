"""多维统计分析引擎：为首页策展看板与 7 种 ECharts 动态可视化图表提供实时数据库聚合。"""

from __future__ import annotations

from collections import defaultdict
from sqlalchemy import case, func
from sqlalchemy.orm import joinedload, selectinload
from src.extensions import db
from src.services.compliance_service import compliance_distribution
from src.services.intelligence_service import (
    build_portfolio_financial_sankey,
    compute_portfolio_efc_alerts,
    compute_regression_and_diagnostics,
)

from src.models import (
    aggregate_returns,
    BUDGET_CATEGORY_CHOICES,
    CHANNEL_CHOICES,
    GENRE_CHOICES,
    STAGE_CHOICES,
    Drama,
    RevenueEntry,
    ShootSchedule,
    REVENUE_CHANNELS,
)


def _filter_dramas(filters):
    return Drama.query.filter_by(**{key: value for key, value in filters.items() if value})


def _revenue_cashflow(projects) -> dict:
    """按结算账期汇总四个渠道，使用百分之一万元的整数累计，手填收入无账期不参与。"""
    month = RevenueEntry.settlement_month
    amount = func.round(RevenueEntry.amount * 100).cast(db.Integer)

    def subtotal(condition):
        return func.sum(case((condition, amount), else_=0))

    rows = (
        db.session.query(
            month, subtotal(RevenueEntry.status == "已到账"), subtotal(RevenueEntry.status == "对账中"),
            *(subtotal(RevenueEntry.channel_type == name) for name in REVENUE_CHANNELS),
        )
        .filter(RevenueEntry.drama_id.in_(projects.with_entities(Drama.id).statement))
        .group_by(month).order_by(month)
    )
    result = {
        "months": [], "channels": {k: [] for k in REVENUE_CHANNELS},
        "received": [], "reconciling": [], "cumulative_collection_rate": [],
    }
    collected = total = 0
    for period, received, pending, *channels in rows:
        result["months"].append(period)
        for name, value in zip(REVENUE_CHANNELS, channels, strict=True):
            result["channels"][name].append(value / 100)
        result["received"].append(received / 100)
        result["reconciling"].append(pending / 100)
        collected += received
        total += received + pending
        result["cumulative_collection_rate"].append(round(100 * collected / total, 2))
    return result


def _readiness_summary(dramas) -> dict:
    ai = [d for d in dramas if d.has_ai_content]
    ready = sum(d.submission_ready for d in dramas)
    return {
        "total": len(dramas),
        "duration_compliant": sum(d.min_episode_seconds >= 60 for d in dramas),
        "ai_count": len(ai),
        "ai_proof_complete": sum(1 for d in ai if d.compliance and d.compliance.ai_proof_complete),
        "ready_count": ready, "blocked_count": len(dramas) - ready,
        "ready_rate": round(ready * 100 / len(dramas), 1) if dramas else 0.0,
    }


def get_home_summary() -> dict:
    """首页策展总览所需的核心实时指标、头牌热剧、跟手分账收入倍数 柱条与精选片单。"""
    all_dramas = Drama.query.options(
        joinedload(Drama.studio),
        joinedload(Drama.compliance),
        selectinload(Drama.budget_entries),
        selectinload(Drama.schedules),
    ).all()
    pending = db.session.query(func.sum(RevenueEntry.amount)).filter_by(status="对账中").scalar()
    total_dramas = len(all_dramas)
    active_stages = {"筹备立项", "开机拍摄", "后期剪辑", "投流测试", "红果热播"}
    active_count = sum(1 for d in all_dramas if d.stage in active_stages)
    shooting_count = sum(1 for d in all_dramas if d.stage == "开机拍摄")

    total_planned = round(sum(d.budget_planned for d in all_dramas), 2)
    total_actual = round(sum(d.actual_cost for d in all_dramas), 2)
    over_budget_count = sum(1 for d in all_dramas if d.is_over_budget)
    exec_rate = round((total_actual / total_planned) * 100, 1) if total_planned > 0 else 0.0

    released = [d for d in all_dramas if d.hongguo_heat > 0]
    peak_heat = max((d.hongguo_heat for d in released), default=0)
    avg_heat = round(sum(d.hongguo_heat for d in released) / len(released)) if released else 0

    monetized = [d for d in all_dramas if d.revenue_actual > 0]
    total_revenue = round(sum(d.revenue_actual for d in monetized), 2)

    # 头牌热剧：按热播/收官中热度与分账收入倍数 综合最高精选
    featured_candidates = [d for d in all_dramas if d.stage in ("红果热播", "已收官")] or all_dramas
    featured_drama = max(
        featured_candidates,
        key=lambda d: (d.hongguo_heat * 0.65 + d.revenue_multiple * 900, d.revenue_actual),
        default=None,
    )

    # 跟手读数微条阵列：按热度选取已有分账的前 14 部
    scrub_dramas = sorted(monetized, key=lambda d: d.hongguo_heat, reverse=True)[:14]
    scrub_series = [
        {
            "id": d.id,
            "code": d.drama_code,
            "title": d.title,
            "genre": d.genre,
            "stage": d.stage,
            "heat": d.hongguo_heat,
            "roi": d.revenue_multiple, **d.return_metrics(),
            "budget": round(d.budget_planned, 2),
            "actual": d.actual_cost,
            "revenue": round(d.revenue_actual, 2),
        }
        for d in scrub_dramas
    ]

    # 精选展示 6 部剧目（覆盖热播、开机、投流、收官，展示全周期状态）
    spotlight_order = {"开机拍摄": 1, "红果热播": 2, "投流测试": 3, "后期剪辑": 4, "已收官": 5, "筹备立项": 6}
    spotlight = sorted(
        all_dramas,
        key=lambda d: (spotlight_order.get(d.stage, 9), -d.hongguo_heat, -d.id),
    )[:6]

    efc_alerts = compute_portfolio_efc_alerts(all_dramas, limit=4)

    return {
        "kpis": {
            "total_dramas": total_dramas,
            "blocked_count": _readiness_summary(all_dramas)["blocked_count"],
            "escalated_count": sum(d.is_tier_escalated for d in all_dramas),
            "efc_alert_count": len(efc_alerts),
            "reconciling_amount": round(pending or 0.0, 2),
            "delayed_schedule_count": ShootSchedule.query.filter_by(status="延期").count(),
            "active_count": active_count,
            "shooting_count": shooting_count,
            "total_planned": total_planned,
            "total_actual": total_actual,
            "exec_rate": exec_rate,
            "over_budget_count": over_budget_count,
            "peak_heat": peak_heat,
            "avg_heat": avg_heat,
            "total_revenue": total_revenue,
            **aggregate_returns(all_dramas),
        },
        "featured_drama": featured_drama,
        "scrub_series": scrub_series,
        "spotlight": spotlight,
        "efc_alerts": efc_alerts,
    }


def get_dashboard_analytics(genre: str = "", channel: str = "", stage: str = "") -> dict:
    """为 /analytics 看板 7 种 ECharts 图表实时聚合 SQLite 数据库数据。"""
    filters = {
        "genre": genre if genre in GENRE_CHOICES else "",
        "channel": channel if channel in CHANNEL_CHOICES else "",
        "stage": stage if stage in STAGE_CHOICES else "",
    }
    projects = _filter_dramas(filters)
    dramas = projects.options(
        joinedload(Drama.studio), joinedload(Drama.compliance),
        selectinload(Drama.budget_entries), selectinload(Drama.revenue_entries), selectinload(Drama.schedules),
    ).order_by(Drama.start_date.asc(), Drama.id.asc()).all()

    total_planned = round(sum(d.budget_planned for d in dramas), 2)
    total_actual = round(sum(d.actual_cost for d in dramas), 2)
    total_revenue = round(sum(d.revenue_actual for d in dramas), 2)
    over_budget_count = sum(1 for d in dramas if d.is_over_budget)
    heated = [d for d in dramas if d.hongguo_heat > 0]
    avg_heat = round(sum(d.hongguo_heat for d in heated) / len(heated)) if heated else 0

    # 1. 分组对比柱状图：按实支最高取前 10 部剧（核定预算 vs 实际支出）
    top_cost_dramas = sorted(dramas, key=lambda d: (d.actual_cost, d.budget_planned), reverse=True)[:10]
    budget_vs_actual = {
        "titles": [d.title if len(d.title) <= 8 else d.title[:8] + "…" for d in top_cost_dramas],
        "returns": [d.return_metrics() for d in top_cost_dramas],
        "full_titles": [d.title for d in top_cost_dramas],
        "ids": [d.id for d in top_cost_dramas],
        "planned": [round(d.budget_planned, 2) for d in top_cost_dramas],
        "actual": [d.actual_cost for d in top_cost_dramas],
        "overrun_rates": [d.overrun_rate for d in top_cost_dramas],
        "is_over": [d.is_over_budget for d in top_cost_dramas],
    }

    # 3. 双轴面积折线图：按上线月份汇总红果平均热度与累计分账收入
    month_bucket: dict[str, list[Drama]] = defaultdict(list)
    for d in dramas:
        if d.release_date:
            month_key = d.release_date.strftime("%Y-%m")
            month_bucket[month_key].append(d)
    sorted_months = sorted(month_bucket.keys())
    monthly_trend = {
        "months": sorted_months,
        "avg_heat": [
            round(sum(x.hongguo_heat for x in month_bucket[m]) / len(month_bucket[m]))
            for m in sorted_months
        ],
        "total_revenue": [
            round(sum(x.revenue_actual for x in month_bucket[m]), 2)
            for m in sorted_months
        ],
        "release_count": [len(month_bucket[m]) for m in sorted_months],
    }

    # 2. 环形构成图：六大制作费用科目实支汇总
    cat_totals = {cat: 0.0 for cat in BUDGET_CATEGORY_CHOICES}
    for d in dramas:
        for entry in d.budget_entries:
            if entry.category in cat_totals:
                cat_totals[entry.category] += entry.actual_amount
    cost_structure = [
        {"name": cat, "value": round(cat_totals[cat], 2)}
        for cat in BUDGET_CATEGORY_CHOICES
        if cat_totals[cat] > 0
    ]

    # 4. 多维散点气泡图：实际投入(万) × 红果热度(万) × 分账收入倍数(x)
    roi_scatter = []
    for d in dramas:
        if d.hongguo_heat > 0:
            roi_scatter.append(
                {
                    "id": d.id,
                    "code": d.drama_code,
                    "title": d.title,
                    "genre": d.genre,
                    "stage": d.stage,
                    "actual_cost": d.actual_cost, "cost_basis": d.cost_basis,
                    "is_estimated_cost": d.is_estimated_cost,
                    "heat": d.hongguo_heat,
                    "roi": d.revenue_multiple, **d.return_metrics(),
                    "revenue": round(d.revenue_actual, 2),
                }
            )

    # 5. 多维雷达图：按题材对比 5 维标准化得分（0~100）
    genre_groups: dict[str, list[Drama]] = defaultdict(list)
    for d in dramas:
        genre_groups[d.genre].append(d)

    radar_series = []
    for g in GENRE_CHOICES:
        items = genre_groups.get(g, [])
        if not items:
            continue
        g_heated = [x for x in items if x.hongguo_heat > 0]
        returns = aggregate_returns(items)
        avg_g_heat = sum(x.hongguo_heat for x in g_heated) / len(g_heated) if g_heated else 0.0
        avg_g_roi = returns["avg_revenue_multiple"]
        avg_g_fav = sum(x.favorites_count for x in g_heated) / len(g_heated) if g_heated else 0.0

        # 成本控管分：未超支记满分，超支越多扣分越多
        ctrl_scores = [max(35.0, min(100.0, 100.0 - max(0.0, x.overrun_rate) * 2.4)) for x in items]
        avg_ctrl = sum(ctrl_scores) / len(ctrl_scores)

        # 通告准点率分
        total_sch = sum(x.schedule_total for x in items)
        delayed_sch = sum(x.schedule_delayed for x in items)
        ontime_score = round(((total_sch - delayed_sch) / total_sch) * 100, 1) if total_sch > 0 else 0.0

        radar_series.append(
            {
                "name": g,
                "count": len(items),
                "raw_metrics": {
                    "avg_heat": round(avg_g_heat, 2), **returns,
                    "avg_ctrl": round(avg_ctrl, 2), "ontime_rate": ontime_score,
                    "schedule_total": total_sch, "avg_fav": round(avg_g_fav, 2),
                    "heated_count": len(g_heated),
                },
                "value": [
                    round(min(100.0, (avg_g_heat / 8000.0) * 100.0), 1),
                    round(min(100.0, (avg_g_roi / 5.0) * 100.0), 1),
                    round(avg_ctrl, 1),
                    ontime_score,
                    round(min(100.0, (avg_g_fav / 360.0) * 100.0), 1),
                ],
            }
        )

    return {
        "filters": filters,
        "summary": {
            "matched_count": len(dramas),
            "total_planned": total_planned,
            "total_actual": total_actual,
            "total_revenue": total_revenue,
            "over_budget_count": over_budget_count,
            "avg_heat": avg_heat,
            **aggregate_returns(dramas),
        },
        "budget_vs_actual": budget_vs_actual,
        "monthly_trend": monthly_trend,
        "cost_structure": cost_structure,
        "roi_scatter": roi_scatter,
        "compliance_distribution": compliance_distribution(dramas),
        "revenue_cashflow": _revenue_cashflow(projects),
        "readiness_summary": _readiness_summary(dramas),
        "intelligence": compute_regression_and_diagnostics(dramas),
        "financial_sankey": build_portfolio_financial_sankey(dramas),
        "genre_radar": {
            "indicators": [
                {"name": "红果热度", "max": 100},
                {"name": "分账收入倍数", "max": 100},
                {"name": "成本控管", "max": 100},
                {"name": "通告准点", "max": 100},
                {"name": "追剧转化", "max": 100},
            ],
            "series": radar_series,
        },
    }


def get_drama_cost_breakdown(drama: Drama) -> dict:
    """为单剧详情页内嵌成本迷你图提供六科目预算 vs 实支数据。"""
    planned_map = {cat: 0.0 for cat in BUDGET_CATEGORY_CHOICES}
    actual_map = {cat: 0.0 for cat in BUDGET_CATEGORY_CHOICES}
    for entry in drama.budget_entries:
        if entry.category in planned_map:
            planned_map[entry.category] += entry.planned_amount
            actual_map[entry.category] += entry.actual_amount
    return {
        "categories": list(BUDGET_CATEGORY_CHOICES),
        "planned": [round(planned_map[c], 2) for c in BUDGET_CATEGORY_CHOICES],
        "actual": [round(actual_map[c], 2) for c in BUDGET_CATEGORY_CHOICES],
    }
