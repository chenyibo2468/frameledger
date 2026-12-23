"""多维统计分析引擎：为首页策展看板与 5 种 ECharts 动态可视化图表提供实时数据库聚合。"""

from __future__ import annotations

from collections import defaultdict

from src.models import (
    BUDGET_CATEGORY_CHOICES,
    CHANNEL_CHOICES,
    GENRE_CHOICES,
    STAGE_CHOICES,
    Drama,
)


def _filter_dramas(genre: str = "", channel: str = "", stage: str = "") -> list[Drama]:
    query = Drama.query
    if genre and genre in GENRE_CHOICES:
        query = query.filter(Drama.genre == genre)
    if channel and channel in CHANNEL_CHOICES:
        query = query.filter(Drama.channel == channel)
    if stage and stage in STAGE_CHOICES:
        query = query.filter(Drama.stage == stage)
    return query.order_by(Drama.start_date.asc(), Drama.id.asc()).all()


def get_home_summary() -> dict:
    """首页策展总览所需的核心实时指标、头牌热剧、跟手 ROI 柱条与精选片单。"""
    all_dramas = Drama.query.all()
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
    avg_roi = round(sum(d.net_roi for d in monetized) / len(monetized), 2) if monetized else 0.0

    # 头牌热剧：按热播/收官中热度与 ROI 综合最高精选
    featured_candidates = [d for d in all_dramas if d.stage in ("红果热播", "已收官")] or all_dramas
    featured_drama = max(
        featured_candidates,
        key=lambda d: (d.hongguo_heat * 0.65 + d.net_roi * 900, d.revenue_actual),
        default=None,
    )

    # 跟手读数微条阵列：精选已上线 14 部按分账收入/ROI 排序展示
    scrub_dramas = sorted(monetized, key=lambda d: d.hongguo_heat, reverse=True)[:14]
    scrub_series = [
        {
            "id": d.id,
            "code": d.drama_code,
            "title": d.title,
            "genre": d.genre,
            "stage": d.stage,
            "heat": d.hongguo_heat,
            "roi": d.net_roi,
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

    return {
        "kpis": {
            "total_dramas": total_dramas,
            "active_count": active_count,
            "shooting_count": shooting_count,
            "total_planned": total_planned,
            "total_actual": total_actual,
            "exec_rate": exec_rate,
            "over_budget_count": over_budget_count,
            "peak_heat": peak_heat,
            "avg_heat": avg_heat,
            "total_revenue": total_revenue,
            "avg_roi": avg_roi,
        },
        "featured_drama": featured_drama,
        "scrub_series": scrub_series,
        "spotlight": spotlight,
    }


def get_dashboard_analytics(genre: str = "", channel: str = "", stage: str = "") -> dict:
    """为 /analytics 看板 5 种 ECharts 图表实时聚合 SQLite 数据库数据。"""
    dramas = _filter_dramas(genre=genre, channel=channel, stage=stage)

    total_planned = round(sum(d.budget_planned for d in dramas), 2)
    total_actual = round(sum(d.actual_cost for d in dramas), 2)
    total_revenue = round(sum(d.revenue_actual for d in dramas), 2)
    over_budget_count = sum(1 for d in dramas if d.is_over_budget)
    heated = [d for d in dramas if d.hongguo_heat > 0]
    monetized = [d for d in dramas if d.revenue_actual > 0]
    avg_heat = round(sum(d.hongguo_heat for d in heated) / len(heated)) if heated else 0
    avg_roi = round(sum(d.net_roi for d in monetized) / len(monetized), 2) if monetized else 0.0

    # 1. 分组对比柱状图：按实支最高取前 10 部剧（核定预算 vs 实际支出）
    top_cost_dramas = sorted(dramas, key=lambda d: (d.actual_cost, d.budget_planned), reverse=True)[:10]
    budget_vs_actual = {
        "titles": [d.title if len(d.title) <= 8 else d.title[:8] + "…" for d in top_cost_dramas],
        "full_titles": [d.title for d in top_cost_dramas],
        "ids": [d.id for d in top_cost_dramas],
        "planned": [round(d.budget_planned, 2) for d in top_cost_dramas],
        "actual": [d.actual_cost for d in top_cost_dramas],
        "overrun_rates": [d.overrun_rate for d in top_cost_dramas],
        "is_over": [d.is_over_budget for d in top_cost_dramas],
    }

    # 2. 双轴面积折线图：按上线月份汇总红果平均热度与累计分账收入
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

    # 3. 环形构成图：六大制作费用科目实支汇总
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

    # 4. 多维散点气泡图：实际投入(万) × 红果热度(万) × 净ROI(倍)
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
                    "actual_cost": d.actual_cost if d.actual_cost > 0 else round(d.budget_planned, 2),
                    "heat": d.hongguo_heat,
                    "roi": d.net_roi,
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
        g_monetized = [x for x in items if x.revenue_actual > 0]
        avg_g_heat = sum(x.hongguo_heat for x in g_heated) / len(g_heated) if g_heated else 0.0
        avg_g_roi = sum(x.net_roi for x in g_monetized) / len(g_monetized) if g_monetized else 0.0
        avg_g_fav = sum(x.favorites_count for x in g_heated) / len(g_heated) if g_heated else 0.0

        # 成本控管分：未超支记满分，超支越多扣分越多
        ctrl_scores = [max(35.0, min(100.0, 100.0 - max(0.0, x.overrun_rate) * 2.4)) for x in items]
        avg_ctrl = sum(ctrl_scores) / len(ctrl_scores)

        # 通告准点率分
        total_sch = sum(x.schedule_total for x in items)
        delayed_sch = sum(x.schedule_delayed for x in items)
        ontime_score = round(((total_sch - delayed_sch) / total_sch) * 100, 1) if total_sch > 0 else 85.0

        radar_series.append(
            {
                "name": g,
                "count": len(items),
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
        "filters": {"genre": genre, "channel": channel, "stage": stage},
        "summary": {
            "matched_count": len(dramas),
            "total_planned": total_planned,
            "total_actual": total_actual,
            "total_revenue": total_revenue,
            "over_budget_count": over_budget_count,
            "avg_heat": avg_heat,
            "avg_roi": avg_roi,
        },
        "budget_vs_actual": budget_vs_actual,
        "monthly_trend": monthly_trend,
        "cost_structure": cost_structure,
        "roi_scatter": roi_scatter,
        "genre_radar": {
            "indicators": [
                {"name": "红果热度", "max": 100},
                {"name": "分账 ROI", "max": 100},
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
