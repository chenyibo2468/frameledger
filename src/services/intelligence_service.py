"""Python 统计建模、财务异常侦测、盈亏平衡沙盘、多剧竞品对比与全站极速检索引擎。

全部算法采用纯 Python 标准数学实现，零重型第三方科学计算依赖，确保毫秒级实时响应与 100% 离线可复现。
"""

from __future__ import annotations

import hashlib
import math
import random
from collections import defaultdict
from datetime import date
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import joinedload, selectinload

from src.models import (
    aggregate_returns,
    format_roi_pct,
    true_roi_pct,
    BUDGET_CATEGORY_CHOICES,
    GENRE_CHOICES,
    REVENUE_CHANNELS,
    BudgetEntry,
    Drama,
    ShootSchedule,
    Studio,
    compute_regulatory_tier,
)
from src.services.drama_service import ServiceValidationError, _parse_float, _parse_int, parse_flag
from src.services.hongguo_service import load_offline_catalog

SLIDER_MAX_HEAT = 15000

BUSINESS_MODEL_CHOICES: dict[str, str] = {
    "iaa_free": "红果免费广告分账（IAA）",
    "mg_split": "保底版权 + 超额阶梯分成",
    "paid_ads": "小程序付费投流买量模式",
}

_STAGE_BASE_PROGRESS: dict[str, float] = {
    "筹备立项": 0.22,
    "开机拍摄": 0.55,
    "后期剪辑": 0.84,
    "投流测试": 0.94,
    "红果热播": 1.0,
    "已收官": 1.0,
}


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std_sample(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    mu = _mean(values)
    var = sum((x - mu) ** 2 for x in values) / (n - 1)
    return math.sqrt(max(0.0, var))


def _ols_regression(xs: list[float], ys: list[float]) -> dict[str, Any]:
    """最小二乘法线性回归与皮尔逊相关系数 r / R^2。"""
    n = len(xs)
    if n < 3:
        return {
            "sample_count": n,
            "slope": 0.0,
            "intercept": 0.0,
            "pearson_r": 0.0,
            "r_squared": 0.0,
            "line_points": [],
            "strength_label": "样本不足",
            "interpretation": "当前筛选口径有效上线样本不足 3 部，暂不拟合投入—热度线性回归线。",
        }
    mx = _mean(xs)
    my = _mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx <= 1e-9 or syy <= 1e-9:
        return {
            "sample_count": n,
            "slope": 0.0,
            "intercept": round(my, 1),
            "pearson_r": 0.0,
            "r_squared": 0.0,
            "line_points": [],
            "strength_label": "无显著线性变动",
            "interpretation": "样本投入或热度方差过小，投入与热度未呈现线性变化趋势。",
        }
    slope = sxy / sxx
    intercept = my - slope * mx
    r = sxy / math.sqrt(sxx * syy)
    r2 = r * r
    x_min, x_max = min(xs), max(xs)
    y_min = max(0.0, slope * x_min + intercept)
    y_max = max(0.0, slope * x_max + intercept)

    abs_r = abs(r)
    if abs_r >= 0.7:
        strength = "强正相关" if r > 0 else "强负相关"
    elif abs_r >= 0.4:
        strength = "中等正相关" if r > 0 else "中等负相关"
    else:
        strength = "弱相关"

    direction = f"每增投 10 万元平均带动约 {slope * 10:+.0f} 万热度" if abs_r >= 0.25 else "高预算并不必然换来高热度，选题与前 3 集节奏权重更高"
    return {
        "sample_count": n,
        "slope": round(slope, 2),
        "intercept": round(intercept, 1),
        "pearson_r": round(r, 3),
        "r_squared": round(r2, 3),
        "line_points": [
            [round(x_min, 2), round(y_min, 1)],
            [round(x_max, 2), round(y_max, 1)],
        ],
        "strength_label": strength,
        "interpretation": (
            f"在 {n} 部已上线剧目中，实际投入与红果峰值热度呈「{strength}」（r = {r:.3f}，R² = {r2:.3f}）；{direction}。"
        ),
    }


def _detect_cost_anomalies(dramas: list[Drama], limit: int = 8) -> list[dict[str, Any]]:
    """基于 Z-Score（按同题材同科目标准分 + 科目超支率）侦测失血成本凭证。"""
    entries_with_drama: list[tuple[Drama, BudgetEntry]] = [
        (d, b) for d in dramas for b in d.budget_entries if b.actual_amount > 0
    ]
    if len(entries_with_drama) < 6:
        return []

    by_genre_cat: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_cat: dict[str, list[float]] = defaultdict(list)
    for d, b in entries_with_drama:
        by_genre_cat[(d.genre, b.category)].append(b.actual_amount)
        by_cat[b.category].append(b.actual_amount)

    anomalies: list[dict[str, Any]] = []
    for d, b in entries_with_drama:
        peers = by_genre_cat[(d.genre, b.category)]
        scope_label = f"{d.genre}·{b.category}"
        if len(peers) < 3:
            peers = by_cat[b.category]
            scope_label = f"全库·{b.category}"
        mu = _mean(peers)
        sigma = _std_sample(peers)
        z = (b.actual_amount - mu) / sigma if sigma > 1e-6 else 0.0
        over_pct = ((b.actual_amount - b.planned_amount) / b.planned_amount * 100.0) if b.planned_amount > 0 else 0.0

        if z >= 1.45 or (over_pct >= 18.0 and z >= 0.85):
            severity = "高危失血" if (z >= 2.0 or over_pct >= 25.0) else "偏高预警"
            anomalies.append({
                "entry_id": b.id,
                "drama_id": d.id,
                "drama_code": d.drama_code,
                "drama_title": d.title,
                "genre": d.genre,
                "category": b.category,
                "planned_amount": round(b.planned_amount, 2),
                "actual_amount": round(b.actual_amount, 2),
                "peer_mean": round(mu, 2),
                "z_score": round(z, 2),
                "over_pct": round(over_pct, 1),
                "scope_label": scope_label,
                "severity": severity,
                "spent_date": b.spent_date.isoformat(),
                "handler": b.handler,
                "voucher_note": b.voucher_note or "常规制作核算单",
            })

    anomalies.sort(key=lambda x: (-x["z_score"], -x["over_pct"], -x["actual_amount"]))
    return anomalies[:limit]


def _genre_sweet_spots(dramas: list[Drama]) -> list[dict[str, Any]]:
    """按题材取分账收入倍数排名前半组的历史成本区间，奇数样本向上取整。"""
    groups: dict[str, list[Drama]] = defaultdict(list)
    for d in dramas:
        if d.revenue_actual > 0:
            groups[d.genre].append(d)

    spots: list[dict[str, Any]] = []
    for genre in GENRE_CHOICES:
        items = groups.get(genre, [])
        if not items:
            continue
        ranked = sorted(items, key=lambda d: (-d.revenue_multiple, -d.hongguo_heat, d.id))
        top_n = ranked[: (len(ranked) + 1) // 2]
        low_b = min(d.cost_basis for d in top_n)
        high_b = max(d.cost_basis for d in top_n)
        top = aggregate_returns(top_n)
        avg_heat = round(_mean([float(d.hongguo_heat) for d in items if d.hongguo_heat > 0]))
        near_cliff = sum(1 for d in items if d.cost_basis >= 85.0)
        advice = "区间仅描述历史样本，立项前请复核成本和审核层级"
        spots.append({
            "genre": genre,
            "sample_count": len(items),
            "sweet_spot_range": f"{low_b:.2f}–{high_b:.2f} 万",
            **aggregate_returns(items),
            "top_half_count": len(top_n),
            "top_half_roi": top["avg_revenue_multiple"],
            "top_half_revenue_multiple": top["avg_revenue_multiple"],
            "top_half_true_roi_pct": top["avg_true_roi_pct"],
            "avg_heat": avg_heat,
            "best_drama_id": ranked[0].id,
            "best_drama_title": ranked[0].title,
            "near_cliff_count": near_cliff,
            "advice": advice,
        })
    spots.sort(key=lambda x: (-x["avg_roi"], -x["sample_count"]))
    return spots


def compute_drama_efc(drama: Drama) -> dict[str, Any]:
    """影视级 EFC（Estimated Final Cost 完工总成本预测）与 CPI 成本绩效引擎。

    融合拍摄通告进度（schedules）与当前累计实支（budget_entries），预测在拍剧的最终杀青成本，
    并提前识别尚未越线但按当前燃尽速率即将击穿 100 万/300 万监管悬崖的高危项目。
    """
    is_finished = drama.stage in ("红果热播", "已收官")
    total_sch = drama.schedule_total
    if is_finished:
        progress = 1.0
        progress_basis = "已上线/收官，按 100% 完工实支核算"
    elif total_sch > 0:
        done = sum(1 for s in drama.schedules if s.status == "已杀青")
        shooting = sum(1 for s in drama.schedules if s.status == "拍摄中")
        sch_ratio = (done + 0.5 * shooting) / total_sch
        stage_floor = _STAGE_BASE_PROGRESS.get(drama.stage, 0.35)
        # 在拍摄阶段以排期杀青进度为主，同时防止 0% 时除零
        progress = round(max(0.20, min(0.98, 0.72 * sch_ratio + 0.28 * stage_floor)), 3)
        progress_basis = f"通告进度 {done}/{total_sch}（{drama.stage}）"
    else:
        progress = _STAGE_BASE_PROGRESS.get(drama.stage, 0.45)
        progress_basis = f"按制片阶段「{drama.stage}」基准完工权重折算"

    planned = round(float(drama.budget_planned or 0.0), 2)
    actual = round(float(drama.actual_cost or 0.0), 2)

    if is_finished or actual <= 0:
        efc = actual if actual > 0 else planned
        cpi = round(planned / actual, 2) if actual > 0 else 1.0
    else:
        earned_value = planned * progress
        cpi = round(earned_value / actual, 2) if actual > 0 else 1.0
        # 经典挣值混合公式（65% 绩效推演 + 35% 剩余预算线性收敛），避免早期过度振荡
        raw_eac = actual / max(0.25, progress)
        linear_eac = actual + max(0.0, planned * (1.0 - progress))
        efc = round(max(actual, 0.65 * raw_eac + 0.35 * linear_eac), 2)

    projected_overrun = round(efc - planned, 2)
    projected_overrun_pct = round((projected_overrun / planned) * 100.0, 1) if planned > 0 else 0.0
    projected_tier = compute_regulatory_tier(max(planned, efc), drama.is_special)
    will_escalate_future = (not is_finished) and (projected_tier != drama.current_tier)

    next_cliff = 100.0 if actual < 100.0 else (300.0 if actual < 300.0 else 0.0)
    remaining_days = max(1, sum(1 for s in drama.schedules if s.status != "已杀青"))
    daily_burn = round((efc - actual) / remaining_days, 2) if (not is_finished and efc > actual) else 0.0
    days_to_cliff = None
    if next_cliff and daily_burn > 0.1 and efc >= next_cliff:
        days_to_cliff = max(1, int(math.ceil((next_cliff - actual) / daily_burn)))

    if will_escalate_future:
        risk_level = "高危越级"
    elif (not is_finished) and (projected_overrun_pct >= 12.0 or cpi < 0.85):
        risk_level = "超支预警"
    elif is_finished and drama.is_over_budget:
        risk_level = "已超支收口"
    else:
        risk_level = "受控健康"

    if will_escalate_future:
        summary = (
            f"当前进度 {progress * 100:.0f}% 已支 {actual:.2f} 万（CPI={cpi:.2f}），"
            f"预计杀青完工成本 EFC 将达 {efc:.2f} 万，预计约 {days_to_cliff or remaining_days} 个拍摄日内触发「{projected_tier}」监管提级！"
        )
    elif risk_level == "超支预警":
        summary = (
            f"燃尽偏快（CPI={cpi:.2f}），按当前速度预计完工成本 EFC 达 {efc:.2f} 万"
            f"（核定预算 {planned:.2f} 万，预计偏差 {projected_overrun:+.2f} 万 / {projected_overrun_pct:+.1f}%）。"
        )
    elif is_finished:
        summary = f"项目已收口上线，最终核算实支 {actual:.2f} 万（成本绩效 CPI={cpi:.2f}）。"
    else:
        summary = f"成本燃尽节奏稳健（进度 {progress * 100:.0f}%，CPI={cpi:.2f}），预计完工 EFC {efc:.2f} 万可控。"

    return {
        "drama_id": drama.id,
        "drama_code": drama.drama_code,
        "drama_title": drama.title,
        "stage": drama.stage,
        "genre": drama.genre,
        "progress_pct": round(progress * 100.0, 1),
        "progress_basis": progress_basis,
        "planned_budget": planned,
        "actual_cost": actual,
        "efc": efc,
        "etc": round(max(0.0, efc - actual), 2),
        "cpi": cpi,
        "projected_overrun": projected_overrun,
        "projected_overrun_pct": projected_overrun_pct,
        "current_tier": drama.current_tier,
        "projected_tier": projected_tier,
        "will_escalate_future": will_escalate_future,
        "days_to_cliff": days_to_cliff,
        "risk_level": risk_level,
        "summary": summary,
    }


def compute_portfolio_efc_alerts(dramas: list[Drama], limit: int = 8) -> list[dict[str, Any]]:
    """扫描所有在制剧目，按越级风险与预计超支幅度降序输出 EFC 完工预警列表。"""
    alerts = []
    for d in dramas:
        if d.stage in ("红果热播", "已收官"):
            continue
        efc = compute_drama_efc(d)
        if efc["will_escalate_future"] or efc["projected_overrun_pct"] >= 8.0 or efc["cpi"] < 0.9:
            alerts.append(efc)
    alerts.sort(
        key=lambda x: (
            0 if x["will_escalate_future"] else 1,
            -x["projected_overrun_pct"],
            x["cpi"],
        )
    )
    return alerts[:limit]


def build_drama_financial_flow(drama: Drama) -> dict[str, Any]:
    """按档案成本基数核算净利。桑基图分到账状态，瀑布图分渠道。"""
    cost = float(drama.cost_basis)
    revenue = round(drama.revenue_actual, 2)
    profit = drama.net_profit
    has_cashflow = cost > 0 or revenue > 0
    empty_message = "" if has_cashflow else "暂无收支流水（核定预算尚未产生实际支出与分账）"
    if not has_cashflow:
        mode, note = "empty", empty_message
        costs = {}
    elif drama.is_estimated_cost:
        mode = "estimated_budget"
        note = "已有分账，尚无实支凭证。暂按核定预算估算成本和净利。"
        costs = {"核定预算（估算成本，待补实支凭证）": cost}
    else:
        mode, note = "actual", "按成本流水的实际支出分科目汇总。"
        costs = dict.fromkeys(BUDGET_CATEGORY_CHOICES, 0.0)
        for entry in drama.budget_entries:
            costs[entry.category] += entry.actual_amount

    # 仅手填累计分账的历史档案没有渠道或到账凭证。
    by_status = defaultdict(float)
    channels = dict.fromkeys(REVENUE_CHANNELS, 0.0)
    for entry in drama.revenue_entries:
        by_status[entry.channel_type, entry.status] += entry.amount
        channels[entry.channel_type] += entry.amount
    manual = round(revenue - drama.revenue_received - drama.revenue_reconciling, 2)
    if manual > 0:
        by_status["手填分账", "到账状态未登记"] = manual
        channels["手填分账"] = manual

    nodes = {}
    links = []

    def link(source, source_kind, target, target_kind, value):
        amount = round(value, 2)
        if amount > 0:
            nodes[source] = source_kind
            nodes[target] = target_kind
            links.append({"source": source, "target": target, "value": amount})

    # 同一核算池满足 分账 + 亏空 = 成本 + 盈利，未到账部分只参与损益核算。
    hub = "制片总核算池"
    for (channel, status), amount in by_status.items():
        link(channel, "channel", status, "revenue", amount)
    link("已到账", "revenue", hub, "hub", drama.revenue_received)
    link("对账中", "revenue", hub, "hub", drama.revenue_reconciling)
    link("到账状态未登记", "revenue", hub, "hub", manual)
    link("待回收缺口", "deficit", hub, "hub", -profit)
    for category, amount in costs.items():
        link(hub, "hub", category, "cost", amount)
    link(hub, "hub", "账面净利", "profit", profit)

    waterfall = {k: [] for k in ("labels", "starts", "ends", "values", "kinds")}

    def step(label, start, end, kind):
        waterfall["labels"].append(label)
        waterfall["starts"].append(start)
        waterfall["ends"].append(end)
        waterfall["values"].append(round(end - start, 2))
        waterfall["kinds"].append(kind)

    if has_cashflow:
        step("估算成本" if drama.is_estimated_cost else "制片总投入", 0.0, -cost, "cost")
        running = -cost
        for channel, amount in channels.items():
            if amount > 0:
                end = round(running + round(amount, 2), 2)
                step(channel, running, end, "revenue")
                running = end
        step("最终净利/亏空", 0.0, profit, "profit" if profit >= 0 else "deficit")
    waterfall["bases"] = waterfall["starts"]

    return {
        "drama_id": drama.id, "drama_title": drama.title,
        "planned_budget": drama.budget_planned, "has_cashflow": has_cashflow,
        "empty_message": empty_message, "cost_basis_mode": mode, "cost_basis_note": note,
        "total_cost": cost, "total_revenue": revenue, "net_profit": profit,
        "received_revenue": drama.revenue_received, "reconciling_revenue": drama.revenue_reconciling,
        "manual_revenue": manual,
        "revenue_note": "分账计入账面净利。对账中及未登记到账状态的分账均不计入已到账金额。",
        **drama.return_metrics(),
        "sankey": {"nodes": [{"name": name, "kind": kind} for name, kind in nodes.items()], "links": links},
        "waterfall": waterfall,
    }


def build_portfolio_financial_sankey(dramas: list[Drama]) -> dict[str, Any]:
    """为 /analytics 大屏构建全盘筛选口径下的「六科目投入 → 六大题材 → 四渠道分账/在制资产」桑基流向图。"""
    cat_to_genre: dict[tuple[str, str], float] = defaultdict(float)
    genre_to_channel: dict[tuple[str, str], float] = defaultdict(float)
    genre_wip: dict[str, float] = defaultdict(float)

    for d in dramas:
        cost_sum = 0.0
        for b in d.budget_entries:
            if b.actual_amount > 0:
                cat_to_genre[(b.category, d.genre)] += float(b.actual_amount)
                cost_sum += float(b.actual_amount)
        rev_sum = 0.0
        for r in d.revenue_entries:
            if r.amount > 0:
                genre_to_channel[(d.genre, r.channel_type)] += float(r.amount)
                rev_sum += float(r.amount)
        if rev_sum <= 0 and d.revenue_actual > 0:
            genre_to_channel[(d.genre, "手填平台分账")] += float(d.revenue_actual)
        elif rev_sum <= 0 and cost_sum > 0:
            genre_wip[d.genre] += cost_sum

    node_kinds: dict[str, str] = {}
    order: list[str] = []

    def _reg(name: str, kind: str) -> None:
        if name not in node_kinds:
            order.append(name)
            node_kinds[name] = kind

    links: list[dict[str, Any]] = []
    for (cat, genre), val in sorted(cat_to_genre.items()):
        v = round(val, 2)
        if v <= 0:
            continue
        _reg(cat, "cost")
        _reg(f"{genre}赛道", "genre")
        links.append({"source": cat, "target": f"{genre}赛道", "value": v})

    for (genre, ch), val in sorted(genre_to_channel.items()):
        v = round(val, 2)
        if v <= 0:
            continue
        _reg(f"{genre}赛道", "genre")
        _reg(ch, "channel")
        links.append({"source": f"{genre}赛道", "target": ch, "value": v})

    for genre, val in sorted(genre_wip.items()):
        v = round(val, 2)
        if v <= 0:
            continue
        _reg(f"{genre}赛道", "genre")
        _reg("在制待回款资产", "wip")
        links.append({"source": f"{genre}赛道", "target": "在制待回款资产", "value": v})

    return {
        "nodes": [{"name": n, "kind": node_kinds[n]} for n in order],
        "links": links,
    }


def compute_regression_and_diagnostics(dramas: list[Drama]) -> dict[str, Any]:
    """为看板与诊断简报生成完整的 Python 统计建模、EFC 预测与财务异常分析结果。"""
    heated = [d for d in dramas if d.hongguo_heat > 0]
    xs = [float(d.actual_cost) for d in heated]
    ys = [float(d.hongguo_heat) for d in heated]

    regression = _ols_regression(xs, ys)
    anomalies = _detect_cost_anomalies(dramas)
    sweet_spots = _genre_sweet_spots(dramas)
    efc_alerts = compute_portfolio_efc_alerts(dramas)

    over_count = sum(1 for d in dramas if d.is_over_budget)
    escalated_count = sum(1 for d in dramas if d.is_tier_escalated)
    blocked_count = sum(1 for d in dramas if not d.submission_ready)

    # 综合健康度评分（0~100）
    n = max(1, len(dramas))
    health_score = round(
        max(
            35.0,
            min(
                100.0,
                100.0
                - (over_count / n) * 22.0
                - (blocked_count / n) * 26.0
                - (escalated_count / n) * 18.0
                - min(12.0, len(anomalies) * 1.5),
            ),
        ),
        1,
    )

    headlines = [regression["interpretation"]]
    if sweet_spots:
        best = sweet_spots[0]
        headlines.append(
            f"「{best['genre']}」已变现样本的平均分账收入倍数为 {best['avg_revenue_multiple']:.2f}x，"
            f"平均净投资回报率 ROI {format_roi_pct(best['avg_true_roi_pct'])}，倍数前半组成本区间为 {best['sweet_spot_range']}。"
        )
    if efc_alerts:
        top_e = efc_alerts[0]
        headlines.append(
            f"EFC 完工成本预警：在制剧《{top_e['drama_title']}》按当前进度 {top_e['progress_pct']:.0f}% 推演，预计完工成本将达 {top_e['efc']:.2f} 万（{top_e['risk_level']}）。"
        )
    if anomalies:
        top_a = anomalies[0]
        headlines.append(
            f"Z-Score 侦测出 {len(anomalies)} 笔显著偏离均值成本凭证，最高异常为《{top_a['drama_title']}》「{top_a['category']}」（{top_a['actual_amount']:.2f} 万，Z = +{top_a['z_score']:.2f}）。"
        )
    else:
        headlines.append("当前筛选口径内各制作科目支出分布平稳，未检测到显著 Z-Score 失血凭证。")

    return {
        "health_score": health_score,
        **aggregate_returns(dramas),
        "regression": regression,
        "anomalies": anomalies,
        "sweet_spots": sweet_spots,
        "efc_alerts": efc_alerts,
        "headlines": headlines,
    }


def render_diagnostics_markdown(analytics_data: dict[str, Any]) -> str:
    """将实时统计建模与异常侦测结果导出为标准中文 Markdown 制片复盘简报。"""
    s = analytics_data["summary"]
    intel = analytics_data["intelligence"]
    reg = intel["regression"]
    filters = analytics_data["filters"]
    scope = " / ".join(v for v in filters.values() if v) or "全库全题材口径"

    lines = [
        "# 帧序 · FrameLedger 制片财务健康与统计建模复盘简报",
        "",
        f"- **生成日期**：{date.today().isoformat()}",
        f"- **分析口径**：{scope}（匹配 {s['matched_count']} 部微短剧）",
        f"- **财务健康指数**：**{intel['health_score']} / 100**",
        f"- **盘面汇总**：核定预算 {s['total_planned']:.2f} 万 · 累计实支 {s['total_actual']:.2f} 万 · 累计分账 {s['total_revenue']:.2f} 万",
        "- 单剧分账收入倍数 = 分账 ÷ 成本基数，净投资回报率 ROI（%）=（分账 − 成本基数）÷ 成本基数 × 100%。有分账无实支时按预算估算。无成本基数时百分比记为 —。",
        f"- 已变现 {s['monetized_count']} 部的算术平均分账收入倍数 {s['avg_revenue_multiple']:.2f}x，平均净投资回报率 ROI {format_roi_pct(s['avg_true_roi_pct'])}。",
        f"- 全盘分账收入倍数（总分账 ÷ 总实支）{s['portfolio_revenue_multiple']:.2f}x，全盘净投资回报率 ROI {format_roi_pct(s['portfolio_true_roi_pct'])}。",
        "",
        "## 一、核心诊断结论",
        "",
    ]
    for idx, h in enumerate(intel["headlines"], 1):
        lines.append(f"{idx}. {h}")

    lines.extend([
        "",
        "## 二、投入与红果热度线性回归分析（OLS）",
        "",
        f"- 有效样本数：`{reg['sample_count']}` 部",
        f"- 皮尔逊相关系数 `r`：`{reg['pearson_r']}`（{reg['strength_label']}）",
        f"- 决定系数 `R²`：`{reg['r_squared']}`",
        f"- 回归方程：`预测热度(万) = {reg['slope']} × 实际投入(万) + {reg['intercept']}`",
        "",
        "## 三、题材历史成本参考区间（Sweet Spot）",
        "",
        "| 题材赛道 | 样本数 | 倍数前 50% 成本区间 | 平均分账收入倍数 | 平均净投资回报率 ROI（%） | 前半组平均倍数 | 标杆剧目 | 制片配资建议 |",
        "| --- | ---: | :---: | ---: | ---: | ---: | --- | --- |",
    ])
    for sp in intel["sweet_spots"]:
        lines.append(
            f"| {sp['genre']} | {sp['sample_count']} | {sp['sweet_spot_range']} | {sp['avg_revenue_multiple']:.2f}x | {format_roi_pct(sp['avg_true_roi_pct'])} | {sp['top_half_roi']:.2f}x | 《{sp['best_drama_title']}》 | {sp['advice']} |"
        )

    lines.extend([
        "",
        "## 四、Z-Score 成本异常凭证侦测清单",
        "",
    ])
    if intel["anomalies"]:
        lines.extend([
            "| 风险级别 | 剧目 | 费用科目 | 实支(万) | 同类均值(万) | Z-Score | 超预算幅度 | 凭证备注 |",
            "| :---: | --- | --- | ---: | ---: | ---: | ---: | --- |",
        ])
        for a in intel["anomalies"]:
            lines.append(
                f"| {a['severity']} | {a['drama_code']} 《{a['drama_title']}》 | {a['category']} | {a['actual_amount']:.2f} | {a['peer_mean']:.2f} | +{a['z_score']:.2f} | {a['over_pct']:+.1f}% | {a['voucher_note']} |"
            )
    else:
        lines.append("当前筛选口径内未检测到显著超常支出凭证。")

    efc_alerts = intel.get("efc_alerts") or []
    lines.extend([
        "",
        "## 五、在拍剧 EFC（完工总成本预测）与未来越级前置预警",
        "",
    ])
    if efc_alerts:
        lines.extend([
            "| 预警级别 | 剧目 | 进度 | 预算(万) | 实支(万) | 预测完工 EFC(万) | CPI | 预测分级 |",
            "| :---: | --- | ---: | ---: | ---: | ---: | ---: | --- |",
        ])
        for e in efc_alerts:
            lines.append(
                f"| {e['risk_level']} | {e['drama_code']} 《{e['drama_title']}》 | {e['progress_pct']:.0f}% | {e['planned_budget']:.2f} | {e['actual_cost']:.2f} | {e['efc']:.2f} | {e['cpi']:.2f} | {e['projected_tier']} |"
            )
    else:
        lines.append("当前在拍剧目完工成本燃尽速率整体受控，暂无新增越级预警。")

    return "\n".join(lines) + "\n"


def _compute_revenue_by_model(heat: float, effective_rate: float, sim_cost: float, business_model: str) -> float:
    """按三种短剧主流商业模式折算片方最终净到手分账（万元）。"""
    gross = (heat / 100.0) * effective_rate
    if business_model == "mg_split":
        # 保底 + 超额阶梯分成：锁定 72% 成本保底费，超过成本部分按 55% 阶梯分成
        mg_floor = sim_cost * 0.72
        excess = max(0.0, gross - sim_cost)
        return round(mg_floor + excess * 0.55, 2)
    if business_model == "paid_ads":
        # 付费投流买量：冷门买量磨损重，爆款（>5500W）放大弹性更强
        if heat < 3200:
            return round(gross * 0.68, 2)
        if heat > 6000:
            return round(gross * 1.24 - sim_cost * 0.14, 2)
        return round(gross * 0.96, 2)
    return round(gross, 2)


def _run_monte_carlo_simulation(
    sim_cost: float,
    target_heat: int,
    effective_rate: float,
    business_model: str,
    seed_key: str,
    iterations: int = 1000,
) -> dict[str, Any]:
    """纯 Python 1,000 次蒙特卡洛风险仿真：模拟热度波动、广告 eCPM 漂移与制作成本不确定性。"""
    seed_int = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:12], 16)
    rng = random.Random(seed_int)

    # 不同商业模式具有差异化的市场波动率
    heat_cv = 0.34 if business_model == "paid_ads" else (0.24 if business_model == "iaa_free" else 0.22)
    ecpm_cv = 0.16 if business_model == "paid_ads" else 0.13
    cost_cv = 0.08

    rois: list[float] = []
    profits: list[float] = []
    for _ in range(iterations):
        # 热度呈轻右偏正态截断分布（爆款长尾）
        z_h = rng.gauss(0.0, heat_cv)
        h_sim = target_heat * math.exp(z_h - 0.5 * heat_cv ** 2)
        rate_sim = effective_rate * max(0.45, rng.gauss(1.0, ecpm_cv))
        cost_sim = sim_cost * max(0.75, rng.gauss(1.0, cost_cv))
        rev_sim = _compute_revenue_by_model(h_sim, rate_sim, cost_sim, business_model)
        profit_sim = rev_sim - cost_sim
        roi_sim = rev_sim / cost_sim
        profits.append(profit_sim)
        rois.append(roi_sim)

    rois.sort()
    profits.sort()

    def _pct(arr: list[float], p: float) -> float:
        idx = min(len(arr) - 1, max(0, int(round((len(arr) - 1) * p))))
        return round(arr[idx], 2)

    loss_count = sum(1 for r in rois if r < 1.0)
    hit_2x_count = sum(1 for r in rois if r >= 2.0)

    # 生成 12 桶分账收入倍数概率直方图供 ECharts 渲染
    lo = 0.0
    hi = max(3.6, min(9.0, round(_pct(rois, 0.96) + 0.4, 1)))
    bucket_count = 12
    step = (hi - lo) / bucket_count
    counts = [0] * bucket_count
    labels: list[str] = []
    breakeven_bin = 0
    for i in range(bucket_count):
        b_start = lo + i * step
        b_end = b_start + step
        labels.append(f"{b_start:.1f}–{b_end:.1f}x")
        if b_start <= 1.0 < b_end:
            breakeven_bin = i
    for r in rois:
        idx = min(bucket_count - 1, max(0, int((r - lo) / max(1e-6, step))))
        counts[idx] += 1

    p50_roi = _pct(rois, 0.50)
    # 短剧回本周期折算（天）：免费/保底约 14–45 天，投流买量 3–21 天
    if p50_roi < 1.0:
        payback_days = None
    elif business_model == "paid_ads":
        payback_days = max(2, int(round(12.0 / max(1.0, p50_roi))))
    elif business_model == "mg_split":
        payback_days = max(5, int(round(26.0 / max(1.0, p50_roi))))
    else:
        payback_days = max(4, int(round(22.0 / max(1.0, p50_roi))))

    return {
        "iterations": iterations,
        "loss_prob_pct": round(loss_count * 100.0 / iterations, 1),
        "profit_prob_pct": round((iterations - loss_count) * 100.0 / iterations, 1),
        "hit_2x_prob_pct": round(hit_2x_count * 100.0 / iterations, 1),
        "mean_roi": round(_mean(rois), 2),
        "mean_revenue_multiple": round(_mean(rois), 2),
        "mean_true_roi_pct": round((_mean(rois) - 1) * 100, 1),
        "p10_revenue_multiple": _pct(rois, 0.10),
        "p50_revenue_multiple": p50_roi,
        "p90_revenue_multiple": _pct(rois, 0.90),
        "p10_roi": _pct(rois, 0.10),
        "p50_roi": p50_roi,
        "p90_roi": _pct(rois, 0.90),
        "p10_profit": _pct(profits, 0.10),
        "p50_profit": _pct(profits, 0.50),
        "p90_profit": _pct(profits, 0.90),
        "payback_days_p50": payback_days,
        "histogram": {
            "bins": labels,
            "counts": counts,
            "breakeven_bin": breakeven_bin,
        },
    }


def compute_breakeven_sandbox(payload: dict[str, Any]) -> dict[str, Any]:
    """交互式盈亏平衡、短剧三模式拆账与蒙特卡洛 1,000 次仿真沙盘。"""
    if not isinstance(payload, dict):
        raise ServiceValidationError("请提供有效的沙盘推演参数")

    drama_id = payload.get("drama_id")
    drama = None
    if drama_id not in (None, ""):
        did = _parse_int(drama_id, "剧目编号", 1, 2**63 - 1, field="drama_id")
        drama = Drama.query.options(selectinload(Drama.budget_entries)).filter_by(id=did).first()
        if drama is None:
            raise ServiceValidationError("未找到目标剧目", status_code=404)

    genre = str(payload.get("genre") or (drama.genre if drama else "甜宠")).strip()
    if genre not in GENRE_CHOICES:
        genre = "甜宠"
    is_special = parse_flag(payload.get("is_special", drama.is_special if drama else False), "is_special")
    business_model = str(payload.get("business_model") or "iaa_free").strip()
    if business_model not in BUSINESS_MODEL_CHOICES:
        business_model = "iaa_free"

    base_budget = _parse_float(
        payload.get("base_budget", drama.budget_planned if drama else 60.0),
        "基准预算（万元）", 1.0, 5000.0,
    )
    base_cost = _parse_float(
        payload.get("base_cost", (drama.cost_basis if drama and drama.cost_basis > 0 else base_budget)),
        "基准实支（万元）", 1.0, 5000.0,
    )
    base_heat = _parse_int(
        payload.get("base_heat", drama.hongguo_heat if drama and drama.hongguo_heat > 0 else 5800),
        "基准热度（万）", 100, 100000, default=5800,
    )
    base_rev = _parse_float(
        payload.get("base_revenue", drama.revenue_actual if drama else 0.0),
        "基准分账（万元）", 0.0, 50000.0, default=0.0,
    )

    budget_delta_pct = _parse_float(payload.get("budget_delta_pct", 0.0), "预算变动幅度（%）", -40.0, 80.0, default=0.0)
    target_heat = _parse_int(payload.get("target_heat", base_heat), "预期峰值热度（万）", 500, SLIDER_MAX_HEAT, default=base_heat)
    ecpm_factor = _parse_float(payload.get("ecpm_factor", 1.0), "广告变现景气系数", 0.6, 1.5, default=1.0)

    # 动态确定每 100 万热度对应的分账系数（优先使用该剧自身实盘转化，否则取同题材历史均值）
    if base_rev > 0 and base_heat > 0:
        unit_rev_per_100w = base_rev / (base_heat / 100.0)
        rate_basis = "本剧实盘热度转化系数"
    else:
        peers = Drama.query.filter(Drama.genre == genre, Drama.revenue_actual > 0, Drama.hongguo_heat > 0).all()
        if peers:
            unit_rev_per_100w = _mean([d.revenue_actual / (d.hongguo_heat / 100.0) for d in peers])
            rate_basis = f"库内「{genre}」{len(peers)} 部历史均系数"
        else:
            unit_rev_per_100w = 4.10
            rate_basis = "红果 IAA 行业基准系数"

    # 保留小系数，不能在计算前把有效的低转化率舍入成零。
    effective_rate = max(1e-6, unit_rev_per_100w * ecpm_factor)
    sim_cost = round(max(1.0, base_cost * (1.0 + budget_delta_pct / 100.0)), 2)
    sim_rev = _compute_revenue_by_model(target_heat, effective_rate, sim_cost, business_model)
    sim_profit = round(sim_rev - sim_cost, 2)
    sim_roi = round(sim_rev / sim_cost, 2)
    sim_true_roi_pct = true_roi_pct(sim_rev, sim_cost)

    # 数值二分求解不同商业模式下的精确保本热度线
    if business_model == "iaa_free":
        breakeven_heat = math.ceil(round(sim_cost * 100 / effective_rate, 9))
    else:
        # 先夹住回本点，再求最小能覆盖成本的整数热度。
        lo_h, hi_h = 0, SLIDER_MAX_HEAT
        while _compute_revenue_by_model(hi_h, effective_rate, sim_cost, business_model) < sim_cost:
            hi_h *= 2
        while lo_h + 1 < hi_h:
            mid = (lo_h + hi_h) // 2
            if _compute_revenue_by_model(mid, effective_rate, sim_cost, business_model) >= sim_cost:
                hi_h = mid
            else:
                lo_h = mid
        breakeven_heat = hi_h

    safety_margin_pct = round((target_heat - breakeven_heat) / max(1, breakeven_heat) * 100.0, 1)

    planned_tier = compute_regulatory_tier(base_budget, is_special)
    sim_tier = compute_regulatory_tier(max(base_budget, sim_cost), is_special)
    triggers_escalation = sim_tier != planned_tier

    next_cliff = 100.0 if sim_cost < 100.0 else (300.0 if sim_cost < 300.0 else 0.0)
    headroom_to_cliff = round(next_cliff - sim_cost, 2) if next_cliff else 0.0

    # 生成平滑热度采样点供 ECharts 绘制盈亏平衡双线图
    max_axis_heat = max(10000, int(math.ceil(max(target_heat, breakeven_heat) * 1.25 / 1000.0) * 1000))
    step = max(500, int(round(max_axis_heat / 10 / 100.0) * 100))
    heat_axis = list(range(1000, max_axis_heat + 1, step))
    if target_heat not in heat_axis:
        heat_axis.append(target_heat)
    if 500 <= breakeven_heat <= max_axis_heat and breakeven_heat not in heat_axis:
        heat_axis.append(breakeven_heat)
    heat_axis = sorted(set(heat_axis))

    revenue_curve = [_compute_revenue_by_model(h, effective_rate, sim_cost, business_model) for h in heat_axis]
    cost_curve = [sim_cost for _ in heat_axis]
    profit_curve = [round(r - sim_cost, 2) for r in revenue_curve]

    # 1,000 次蒙特卡洛风险仿真
    mc_seed = f"{drama_id or genre}:{business_model}:{sim_cost}:{target_heat}:{effective_rate}"
    monte_carlo = _run_monte_carlo_simulation(
        sim_cost=sim_cost,
        target_heat=target_heat,
        effective_rate=effective_rate,
        business_model=business_model,
        seed_key=mc_seed,
        iterations=1000,
    )

    # 三模式同参数横向快比（帮助制片人一键挑选最抗风险合同）
    model_compare = []
    for mk, mlabel in BUSINESS_MODEL_CHOICES.items():
        m_rev = _compute_revenue_by_model(target_heat, effective_rate, sim_cost, mk)
        m_mc = monte_carlo if mk == business_model else _run_monte_carlo_simulation(
            sim_cost, target_heat, effective_rate, mk, f"cmp:{mk}:{mc_seed}", 400
        )
        model_compare.append({
            "key": mk,
            "label": mlabel,
            "sim_revenue": m_rev,
            "sim_roi": round(m_rev / sim_cost, 2),
            "sim_revenue_multiple": round(m_rev / sim_cost, 2),
            "sim_true_roi_pct": true_roi_pct(m_rev, sim_cost),
            "loss_prob_pct": m_mc["loss_prob_pct"],
            "p50_profit": m_mc["p50_profit"],
        })

    # 生成人话制片决策诊断
    advices: list[str] = []
    model_name = BUSINESS_MODEL_CHOICES[business_model]
    if sim_profit >= 0:
        advices.append(
            f"在「{model_name}」下（模拟投入 {sim_cost:.2f} 万），峰值热度突破 {breakeven_heat:,}W 即可回本；"
            f"目标热度 {target_heat:,}W 预计净利 +{sim_profit:.2f} 万，1,000 次蒙特卡洛仿真亏损概率 {monte_carlo['loss_prob_pct']:.1f}%。"
        )
    else:
        gap = max(0, breakeven_heat - target_heat)
        advices.append(
            f"亏损预警（{model_name}）：目标热度 {target_heat:,}W 低于保本线 {breakeven_heat:,}W（尚差 {gap:,}W），"
            f"1,000 次蒙特卡洛仿真亏损概率达 {monte_carlo['loss_prob_pct']:.1f}%，建议压缩预算或切换保底+阶梯分成锁住下行底线。"
        )
    advices.append(f"分账收入倍数 {sim_roi:.2f}x，净投资回报率 ROI {format_roi_pct(sim_true_roi_pct)}。")
    if breakeven_heat > SLIDER_MAX_HEAT:
        advices.append(f"保本热度 {breakeven_heat:,}W 超出当前滑块上限 {SLIDER_MAX_HEAT:,}W。")
    if triggers_escalation:
        advices.append(
            f"监管悬崖警告：实支模拟升至 {sim_cost:.2f} 万，将由「{planned_tier}」触发越线提级至「{sim_tier}」，须预留 10–15 个工作日省局复审档期！"
        )
    elif next_cliff == 100.0 and headroom_to_cliff <= 12.0:
        advices.append(f"贴线提示：距 100 万二类省局复审红线仅余 {headroom_to_cliff:.2f} 万缓冲空间，切忌现场超期追加置景费。")

    return {
        "inputs": {
            "base_budget": base_budget,
            "base_cost": base_cost,
            "budget_delta_pct": budget_delta_pct,
            "target_heat": target_heat,
            "ecpm_factor": ecpm_factor,
            "business_model": business_model,
            "business_model_label": model_name,
            "rate_basis": rate_basis,
            "effective_rev_per_100w": effective_rate,
        },
        "metrics": {
            "sim_cost": sim_cost,
            "sim_revenue": sim_rev,
            "sim_profit": sim_profit,
            "sim_roi": sim_roi,
            "sim_revenue_multiple": sim_roi,
            "sim_true_roi_pct": sim_true_roi_pct,
            "breakeven_heat": breakeven_heat,
            "slider_max_heat": SLIDER_MAX_HEAT,
            "breakeven_exceeds_slider": breakeven_heat > SLIDER_MAX_HEAT,
            "safety_margin_pct": safety_margin_pct,
            "planned_tier": planned_tier,
            "sim_tier": sim_tier,
            "triggers_escalation": triggers_escalation,
            "next_cliff": next_cliff,
            "headroom_to_cliff": headroom_to_cliff,
        },
        "series": {
            "heat_axis": heat_axis,
            "revenue_curve": revenue_curve,
            "cost_curve": cost_curve,
            "profit_curve": profit_curve,
        },
        "monte_carlo": monte_carlo,
        "model_compare": model_compare,
        "advice": " ".join(advices),
    }


def _single_drama_radar(drama: Drama) -> dict[str, Any]:
    ctrl_score = round(max(35.0, min(100.0, 100.0 - max(0.0, drama.overrun_rate) * 2.4)), 1)
    ontime = (
        round(((drama.schedule_total - drama.schedule_delayed) / drama.schedule_total) * 100.0, 1)
        if drama.schedule_total > 0
        else 0.0
    )
    return {
        "values": [
            round(min(100.0, (drama.hongguo_heat / 8000.0) * 100.0), 1),
            round(min(100.0, (drama.revenue_multiple / 5.0) * 100.0), 1),
            ctrl_score,
            ontime,
            round(min(100.0, (drama.favorites_count / 360.0) * 100.0), 1),
        ],
        "ctrl_score": ctrl_score,
        "ontime_rate": ontime,
    }


def build_drama_comparison(drama_ids: list[int]) -> dict[str, Any]:
    """2~3 部剧目全维度横向竞品对比（海报、单集产投、六科目成本、五维雷达与差距归因）。"""
    unique_ids: list[int] = []
    for did in drama_ids:
        if did not in unique_ids:
            unique_ids.append(did)
    if len(unique_ids) < 2 or len(unique_ids) > 3:
        raise ServiceValidationError("请选择 2 至 3 部剧目进行横向竞品对比", field="ids")

    found = (
        Drama.query.options(
            joinedload(Drama.studio),
            joinedload(Drama.compliance),
            selectinload(Drama.budget_entries),
            selectinload(Drama.revenue_entries),
            selectinload(Drama.schedules),
        )
        .filter(Drama.id.in_(unique_ids))
        .all()
    )
    by_id = {d.id: d for d in found}
    ordered = [by_id[i] for i in unique_ids if i in by_id]
    if len(ordered) < 2:
        raise ServiceValidationError("所选剧目中有效档案不足 2 部，请重新选择", status_code=404)

    items = []
    radar_series = []
    cost_series = []
    for d in ordered:
        cat_map = {c: 0.0 for c in BUDGET_CATEGORY_CHOICES}
        for b in d.budget_entries:
            if b.category in cat_map:
                cat_map[b.category] += b.actual_amount
        radar = _single_drama_radar(d)
        ep = max(1, d.episodes)
        cost_per_ep = round(d.cost_basis / ep, 2)
        rev_per_ep = round(d.revenue_actual / ep, 2)
        rev_per_100w = round(d.revenue_actual / (d.hongguo_heat / 100.0), 2) if d.hongguo_heat > 0 else 0.0

        info = d.to_dict()
        info.update({
            "cost_per_episode": cost_per_ep,
            "revenue_per_episode": rev_per_ep,
            "rev_per_100w_heat": rev_per_100w,
            "ctrl_score": radar["ctrl_score"],
            "ontime_rate": radar["ontime_rate"],
            "category_costs": {c: round(cat_map[c], 2) for c in BUDGET_CATEGORY_CHOICES},
            "audit_status": d.compliance.audit_status if d.compliance else "待自检",
        })
        items.append(info)
        radar_series.append({"name": d.title, "value": radar["values"]})
        cost_series.append({
            "name": d.title,
            "data": [round(cat_map[c], 2) for c in BUDGET_CATEGORY_CHOICES],
        })

    # 自动量化归因洞察
    insights: list[str] = []
    best_roi = max(items, key=lambda x: x["net_roi"])
    worst_roi = min(items, key=lambda x: x["net_roi"])
    if best_roi["id"] != worst_roi["id"] and best_roi["net_roi"] > 0:
        diff_roi = round(best_roi["net_roi"] - worst_roi["net_roi"], 2)
        insights.append(
            f"回报差距：《{best_roi['title']}》分账收入倍数为 {best_roi['revenue_multiple']:.2f}x（净投资回报率 ROI {format_roi_pct(best_roi['true_roi_pct'])}），领先《{worst_roi['title']}》+{diff_roi:.2f}x；"
            f"单集分账效率分别为 {best_roi['revenue_per_episode']:.2f} 万/集 vs {worst_roi['revenue_per_episode']:.2f} 万/集。"
        )
    best_ctrl = min(items, key=lambda x: x["overrun_rate"])
    worst_ctrl = max(items, key=lambda x: x["overrun_rate"])
    if best_ctrl["id"] != worst_ctrl["id"]:
        insights.append(
            f"成本控管：《{best_ctrl['title']}》偏差率 {best_ctrl['overrun_rate']:+.1f}% 表现最稳健；"
            f"《{worst_ctrl['title']}》偏差 {worst_ctrl['overrun_rate']:+.1f}%，单集实支 {worst_ctrl['cost_per_episode']:.2f} 万。"
        )
    # 找出差异最大的费用科目
    max_gap_cat = max(
        BUDGET_CATEGORY_CHOICES,
        key=lambda c: max(x["category_costs"][c] for x in items) - min(x["category_costs"][c] for x in items),
    )
    high_c = max(items, key=lambda x: x["category_costs"][max_gap_cat])
    low_c = min(items, key=lambda x: x["category_costs"][max_gap_cat])
    gap_val = round(high_c["category_costs"][max_gap_cat] - low_c["category_costs"][max_gap_cat], 2)
    if gap_val > 0:
        insights.append(
            f"核心科目分化：最大支出差集中在「{max_gap_cat}」，《{high_c['title']}》（{high_c['category_costs'][max_gap_cat]:.2f} 万）"
            f"较《{low_c['title']}》（{low_c['category_costs'][max_gap_cat]:.2f} 万）高出 {gap_val:.2f} 万元。"
        )
    blocked = [x for x in items if not x["submission_ready"]]
    if blocked:
        insights.append(
            f"合规风险差异：对比组中有 {len(blocked)} 部处于提审阻断状态（{'、'.join('《' + b['title'] + '》' for b in blocked)}），建议优先扫清 60 秒时长或 AI 证明缺口。"
        )

    return {
        "items": items,
        "categories": list(BUDGET_CATEGORY_CHOICES),
        "cost_series": cost_series,
        "radar": {
            "indicators": [
                {"name": "红果热度", "max": 100},
                {"name": "分账收入倍数", "max": 100},
                {"name": "成本控管", "max": 100},
                {"name": "通告准点", "max": 100},
                {"name": "追剧转化", "max": 100},
            ],
            "series": radar_series,
        },
        "insights": insights,
    }


def quick_search_workspace(keyword: str) -> dict[str, Any]:
    """全站 Ctrl+K 极速跨实体命令检索（短剧 / 厂牌 / 通告 / 红果片库快照 / 快捷导航）。"""
    kw = (keyword or "").strip()
    shortcuts = [
        {"label": "红果全网搜剧与流水精算", "hint": "输入任意红果剧名拉取真实海报并推演流水", "url": "/discover", "tag": "直通"},
        {"label": "制片流水线六阶段看板（合规门禁拖拽）", "hint": "拖拽剧目跨阶段流转，不合规自动阻断", "url": "/dramas?view=board", "tag": "看板"},
        {"label": "片场多剧甘特排期与撞档侦测", "hint": "甘特时间线与 A4 每日片场通告单打印", "url": "/schedules", "tag": "排期"},
        {"label": "多剧横向竞品对比台", "hint": "并排对比 2–3 部剧的成本结构、雷达与单集效率", "url": "/compare", "tag": "对比"},
        {"label": "八图数据洞察、桑基流与诊断简报", "hint": "OLS 回归、Z-Score、EFC 预警与 Excel/ZIP 导出", "url": "/analytics", "tag": "洞察"},
        {"label": "离线 OpenAPI 3.0 接口试验台", "hint": "浏览全站 REST API 并页内试调 GET 接口", "url": "/api/docs", "tag": "API"},
        {"label": "财务 CSV 批量预检导入", "hint": "上传成本/回款表试跑体检并原子入库", "url": "/batch-import", "tag": "导入"},
        {"label": "合规审核与 12 月 1 日阻断清单", "hint": "排查提审阻断与 100 万越线复审", "url": "/compliance?blocked=1", "tag": "合规"},
    ]
    if not kw:
        top_dramas = Drama.query.options(joinedload(Drama.studio)).order_by(Drama.hongguo_heat.desc()).limit(5).all()
        return {
            "query": "",
            "dramas": [
                {
                    "id": d.id,
                    "code": d.drama_code,
                    "title": d.title,
                    "meta": f"{d.genre} · {d.stage} · {d.hongguo_heat}W",
                    "cover_url": d.cover_url,
                    "url": f"/dramas/{d.id}",
                }
                for d in top_dramas
            ],
            "studios": [],
            "schedules": [],
            "hongguo_hits": [],
            "shortcuts": shortcuts,
        }

    literal = kw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    like = f"%{literal}%"
    dramas = (
        Drama.query.join(Studio)
        .options(joinedload(Drama.studio))
        .filter(
            or_(
                Drama.title.ilike(like, escape="\\"),
                Drama.drama_code.ilike(like, escape="\\"),
                Drama.genre.ilike(like, escape="\\"),
                Studio.name.ilike(like, escape="\\"),
            )
        )
        .order_by(Drama.hongguo_heat.desc())
        .limit(6)
        .all()
    )
    studios = (
        Studio.query.filter(
            or_(
                Studio.name.ilike(like, escape="\\"),
                Studio.producer.ilike(like, escape="\\"),
                Studio.lead_director.ilike(like, escape="\\"),
                Studio.city.ilike(like, escape="\\"),
            )
        )
        .limit(4)
        .all()
    )
    schedules = (
        ShootSchedule.query.join(Drama)
        .options(joinedload(ShootSchedule.drama))
        .filter(
            or_(
                ShootSchedule.location.ilike(like, escape="\\"),
                ShootSchedule.lead_crew.ilike(like, escape="\\"),
                ShootSchedule.scene_range.ilike(like, escape="\\"),
            )
        )
        .order_by(ShootSchedule.shoot_date.desc())
        .limit(4)
        .all()
    )

    # 离线红果 300+ 快照毫秒级顺带联想（支持按剧名/主演/出品厂牌联想）
    kw_low = kw.lower()
    hg_hits = []
    for row in load_offline_catalog():
        blob = f"{row['title']} {row.get('cast', '')} {row.get('producer_hint', '')} {row.get('director', '')}".lower()
        if kw_low in blob:
            hg_hits.append({
                "title": row["title"],
                "meta": f"{row['genre']} · {row['episodes']}集 · {row['hongguo_heat']}W"
                        + (f" · {row['producer_hint']}" if row.get("producer_hint") else ""),
                "url": f"/discover?q={row['title']}",
            })
            if len(hg_hits) >= 4:
                break

    matched_shortcuts = [s for s in shortcuts if kw_low in (s["label"] + s["hint"]).lower()]
    return {
        "query": kw,
        "dramas": [
            {
                "id": d.id,
                "code": d.drama_code,
                "title": d.title,
                "meta": f"{d.genre} · {d.stage} · {d.studio.name if d.studio else ''}",
                "cover_url": d.cover_url,
                "url": f"/dramas/{d.id}",
            }
            for d in dramas
        ],
        "studios": [
            {"id": s.id, "name": s.name, "meta": f"{s.tier}级 · {s.city} · 总制片 {s.producer}", "url": f"/dramas?studio_id={s.id}"}
            for s in studios
        ],
        "schedules": [
            {
                "id": sc.id,
                "title": f"{sc.drama.title if sc.drama else ''} · Day {sc.shoot_day} ({sc.scene_range})",
                "meta": f"{sc.shoot_date} · {sc.location} · {sc.status}",
                "url": f"/dramas/{sc.drama_id}#schedules-panel",
            }
            for sc in schedules
        ],
        "hongguo_hits": hg_hits,
        "shortcuts": matched_shortcuts,
    }
