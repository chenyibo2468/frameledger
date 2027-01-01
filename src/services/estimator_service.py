"""红果微短剧全周期制片成本、分账回款与合规精算引擎 + 7 表事务一键导入。

设计纪律：
- 诚实区分「红果公开元数据」与「Python 行业口径推演流水」；
- 动态读取当前 SQLite 库内同题材历史样本统计基准（非写死假数）；
- 所有汇总金额与子流水严格平账（round(..., 2)，逐项差额恒为 0.00）；
- 一键导入在单个数据库事务中写入全部 7 张关联表并同步触发审计与越线判断。
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import selectinload
from src.extensions import db
from src.models import (
    BUDGET_CATEGORY_CHOICES,
    CHANNEL_CHOICES,
    GENRE_CHOICES,
    REGULATORY_TIERS,
    STAGE_CHOICES,
    BudgetEntry,
    ComplianceAudit,
    Drama,
    RevenueEntry,
    ShootSchedule,
    Studio,
    compute_regulatory_tier,
    aggregate_returns,
    revenue_multiple,
    true_roi_pct,
)
from src.services.audit_service import record_change, record_escalation
from src.services.cover_service import cover_public_url, normalize_cover_path, resolve_cover_file
from src.services.drama_service import (
    ServiceValidationError,
    _parse_date,
    _parse_float,
    _parse_int,
    next_drama_code,
    parse_flag,
    validate_stage_gate,
)

# 行业先验基准（仅在 SQLite 同题材样本为空时兜底）
PRIOR_CATEGORY_SHARES: dict[str, float] = {
    "剧本版权": 0.13,
    "主演片酬": 0.28,
    "服化道置景": 0.19,
    "摄影灯光器材": 0.14,
    "后期剪辑特效": 0.15,
    "宣发投流素材": 0.11,
}

GENRE_BASE_BUDGET: dict[str, float] = {
    "古装权谋": 82.0,
    "悬疑反转": 70.0,
    "都市逆袭": 62.0,
    "职场现实": 54.0,
    "甜宠": 50.0,
    "年代轻喜": 52.0,
}

GENRE_LOCATIONS: dict[str, list[str]] = {
    "古装权谋": ["横店秦王宫实景棚", "江南古镇夜戏外景", "御书房古建内景", "清明上河图主街道"],
    "年代轻喜": ["怀旧红砖家属院", "老供销社复原棚", "国营大礼堂实景", "城郊年代商业街"],
    "甜宠": ["精品老洋房咖啡馆", "都市轻奢公寓样板间", "海滨玻璃书屋", "城市艺术中心露台"],
    "都市逆袭": ["CBD 甲级写字楼顶层", "现代科创产业园中庭", "五星酒店宴会厅", "滨海游艇会所外景"],
    "悬疑反转": ["复古档案室与审讯棚", "江南老宅雨景棚", "城郊工业仓库夜戏", "老式火车站月台"],
    "职场现实": ["金融街律所会议室", "科技园开放办公区", "精品酒店大堂实景", "传媒演播中心外景"],
}

TIER_SPEC_MULTIPLIERS: dict[str, tuple[str, float, float]] = {
    "light": ("轻体量快拍", 0.72, 0.88),
    "standard": ("标准精品规格", 1.00, 1.00),
    "flagship": ("S 级头部大制作", 1.65, 1.24),
}

REVENUE_SPLIT_MODEL = (
    ("IAA广告分账", 0.48, "已到账", "首月端内爆发期 IAA 广告分账"),
    ("IAA广告分账", 0.30, "已到账", "次月长尾推荐期 IAA 广告分账"),
    ("阶梯激励", 0.15, "已到账", "红果热播阶梯激励结算"),
    ("版权二轮", 0.07, "对账中", "二轮分发与长尾复看结算（对账中）"),
)


def _add_months(ym_year: int, ym_month: int, delta: int) -> tuple[int, int]:
    total = ym_year * 12 + (ym_month - 1) + delta
    return total // 12, (total % 12) + 1


def _month_end(year: int, month: int) -> date:
    ny, nm = _add_months(year, month, 1)
    return date(ny, nm, 1) - timedelta(days=1)


def _split_exact_total(total: float, weights: list[float]) -> list[float]:
    """将总金额（万元）按权重拆分为两位小数明细，尾差归入最大项确保逐项合计差额严格为 0.00。"""
    total_cents = round(max(0.0, total) * 100)
    if not weights or total_cents <= 0:
        return [0.0 for _ in weights]
    w_sum = sum(max(0.0, w) for w in weights) or 1.0
    cents = [int(round(total_cents * max(0.0, w) / w_sum)) for w in weights]
    # 确保非零权重项至少 0.01 万（当总额足够时）
    if total_cents >= len(weights):
        cents = [max(1, c) for c in cents]
    diff = total_cents - sum(cents)
    if diff != 0:
        max_idx = max(range(len(weights)), key=lambda i: weights[i])
        cents[max_idx] = max(1, cents[max_idx] + diff)
    return [round(c / 100.0, 2) for c in cents]


def _query_genre_benchmark(genre: str) -> dict[str, Any]:
    """动态从 SQLite 读取同题材（或全库）历史真实统计基准。"""
    dramas = (
        Drama.query.options(selectinload(Drama.budget_entries), selectinload(Drama.studio))
        .filter_by(genre=genre)
        .all()
    )
    scope = f"库内「{genre}」历史样本"
    if not dramas:
        dramas = Drama.query.options(selectinload(Drama.budget_entries), selectinload(Drama.studio)).all()
        scope = "全库历史样本"

    if not dramas:
        return {
            "scope": "行业先验基线",
            "sample_count": 0,
            "avg_budget": GENRE_BASE_BUDGET.get(genre, 58.0),
            "avg_cost_per_ep": round(GENRE_BASE_BUDGET.get(genre, 58.0) / 80.0, 3),
            "rev_per_100w_heat": 4.15,
            "returns": aggregate_returns([]),
            "category_shares": dict(PRIOR_CATEGORY_SHARES),
            "suggested_studio": None,
        }

    avg_budget = round(sum(d.budget_planned for d in dramas) / len(dramas), 2)
    ep_costs = [d.budget_planned / max(1, d.episodes) for d in dramas]
    avg_cost_per_ep = round(sum(ep_costs) / len(ep_costs), 3)

    monetized = [d for d in dramas if d.revenue_actual > 0 and d.hongguo_heat > 0]
    if monetized:
        ratios = [d.revenue_actual / (d.hongguo_heat / 100.0) for d in monetized]
        rev_per_100w = round(sum(ratios) / len(ratios), 3)
    else:
        rev_per_100w = 4.15

    cat_sums = {c: 0.0 for c in BUDGET_CATEGORY_CHOICES}
    for d in dramas:
        for b in d.budget_entries:
            if b.category in cat_sums:
                cat_sums[b.category] += b.actual_amount
    total_cat = sum(cat_sums.values())
    if total_cat > 0:
        shares = {c: round(cat_sums[c] / total_cat, 4) for c in BUDGET_CATEGORY_CHOICES}
    else:
        shares = dict(PRIOR_CATEGORY_SHARES)

    # 推荐库内该题材分账收入倍数最高的厂牌作为默认承制参考
    best_drama = max(dramas, key=lambda d: (d.revenue_multiple, d.hongguo_heat), default=dramas[0])
    suggested_studio = (
        {"id": best_drama.studio.id, "name": best_drama.studio.name, "tier": best_drama.studio.tier}
        if best_drama and best_drama.studio
        else None
    )

    return {
        "scope": scope,
        "sample_count": len(dramas),
        "avg_budget": avg_budget,
        "avg_cost_per_ep": avg_cost_per_ep,
        "rev_per_100w_heat": rev_per_100w,
        "returns": aggregate_returns(dramas),
        "category_shares": shares,
        "suggested_studio": suggested_studio,
    }


def _build_scene_schedules(episodes: int, start_dt: date, genre: str, stage: str) -> list[dict[str, Any]]:
    """按集数切分 4 段工业化拍摄通告，保证场次从 01 连续覆盖至总集数。"""
    days = (1, 4, 7, 9)
    cuts = [
        max(1, round(episodes * 0.26)),
        max(2, round(episodes * 0.56)),
        max(3, round(episodes * 0.82)),
        episodes,
    ]
    # 保证严格单调递增
    for i in range(1, 4):
        if cuts[i] <= cuts[i - 1]:
            cuts[i] = min(episodes, cuts[i - 1] + 1)
    cuts[-1] = episodes

    locations = GENRE_LOCATIONS.get(genre, GENRE_LOCATIONS["甜宠"])
    crews = ("周统筹", "许执导", "陈制片", "唐副导")
    done_status = "已杀青" if stage in ("红果热播", "已收官", "投流测试", "后期剪辑") else "待拍摄"
    notes_tpl = (
        "黄金前三集核心钩子重点精拍",
        "中段主线高密反转场次连拍",
        "情绪爆发与关键转折戏验收",
        "收官双版本杀青交付后期",
    )

    schedules = []
    prev = 0
    for idx, end_ep in enumerate(cuts):
        start_ep = prev + 1
        if start_ep > episodes:
            break
        schedules.append({
            "shoot_day": days[idx],
            "shoot_date": (start_dt + timedelta(days=days[idx] - 1)).isoformat(),
            "scene_range": f"{start_ep:02d}-{end_ep:02d}场",
            "location": locations[idx % len(locations)],
            "lead_crew": crews[idx % len(crews)],
            "status": done_status,
            "notes": f"{notes_tpl[idx]}（模型推演排期）",
        })
        prev = end_ep
    return schedules


def estimate_drama_ledger(payload: dict[str, Any]) -> dict[str, Any]:
    """根据红果公开元数据与可调假设，动态推演单剧全周期制片与分账流水。"""
    if not isinstance(payload, dict):
        raise ServiceValidationError("请提供有效的短剧推演参数")

    title = str(payload.get("title") or "").strip()[:120]
    if not title:
        raise ServiceValidationError("请填写需要推演的短剧名称", field="title")

    genre = str(payload.get("genre") or "甜宠").strip()
    if genre not in GENRE_CHOICES:
        genre = "甜宠"
    channel = str(payload.get("channel") or "女频").strip()
    if channel not in CHANNEL_CHOICES:
        channel = "女频"
    stage = str(payload.get("stage") or "红果热播").strip()
    if stage not in STAGE_CHOICES:
        stage = "红果热播"

    episodes = _parse_int(payload.get("episodes", 80), "总集数", 10, 200, default=80, field="episodes")
    min_ep_sec = _parse_int(
        payload.get("min_episode_seconds", 75), "单集最短时长（秒）", 15, 600, default=75, field="min_episode_seconds"
    )
    has_ai = parse_flag(payload.get("has_ai_content", False), "has_ai_content")
    is_special = parse_flag(payload.get("is_special", False), "is_special")

    tier_spec = str(payload.get("production_tier") or "standard").strip().lower()
    if tier_spec not in TIER_SPEC_MULTIPLIERS:
        tier_spec = "standard"
    spec_label, budget_mult, rev_mult = TIER_SPEC_MULTIPLIERS[tier_spec]

    benchmark = _query_genre_benchmark(genre)

    # 日期锚点：有上线日则反推开机日（短剧平均制作周期 35 天），否则以近期日期推算
    release_dt = _parse_date(payload.get("release_date"), "红果上线日期", required=False)
    today = date.today()
    if release_dt is None and stage in ("红果热播", "已收官", "投流测试"):
        release_dt = date(today.year, max(1, today.month - 2), 12)
    start_dt = _parse_date(payload.get("start_date"), "开机日期", required=False)
    if start_dt is None:
        start_dt = (release_dt - timedelta(days=35)) if release_dt else today
    if release_dt and release_dt < start_dt:
        start_dt = release_dt - timedelta(days=35)

    # 热度与收藏
    raw_heat = payload.get("custom_heat") if payload.get("custom_heat") not in (None, "") else payload.get("hongguo_heat", 5800)
    hongguo_heat = _parse_int(raw_heat, "红果峰值热度（万）", 0, 100000, default=5800, field="hongguo_heat")
    raw_fav = payload.get("favorites_count")
    if raw_fav in (None, "") or payload.get("custom_heat") not in (None, ""):
        favorites_count = max(0, round(hongguo_heat * 0.042))
    else:
        favorites_count = _parse_int(raw_fav, "追剧收藏数（万）", 0, 50000, default=round(hongguo_heat * 0.042))

    # 预算测算：同题材单集均价 × 集数 × 制作规格系数（若用户手动覆盖则取覆盖值）
    if payload.get("custom_budget") not in (None, ""):
        budget_planned = _parse_float(payload.get("custom_budget"), "核定预算（万元）", 1.0, 5000.0)
    else:
        ep_factor = max(0.75, min(1.55, episodes / 80.0))
        base_b = benchmark["avg_budget"] * ep_factor * budget_mult
        if has_ai:
            base_b *= 0.86  # AI 辅助制作常规可压缩部分实景置景成本
        budget_planned = round(max(18.0, min(480.0, base_b)), 2)

    # 实际支出相对预算微幅波动（头部/古装略偏超支，其余接近核定预算）
    exec_factor = 1.045 if (tier_spec == "flagship" or genre == "古装权谋") else 0.985
    actual_cost_total = round(budget_planned * exec_factor, 2)

    # 6 大制作成本科目权重（含 AI 时后期剪辑特效权重提高，服化道略降）
    shares = dict(benchmark["category_shares"])
    if has_ai:
        shares["后期剪辑特效"] = shares.get("后期剪辑特效", 0.15) + 0.08
        shares["服化道置景"] = max(0.06, shares.get("服化道置景", 0.19) - 0.05)
        shares["摄影灯光器材"] = max(0.06, shares.get("摄影灯光器材", 0.14) - 0.03)
    weights = [shares.get(cat, PRIOR_CATEGORY_SHARES[cat]) for cat in BUDGET_CATEGORY_CHOICES]
    planned_parts = _split_exact_total(budget_planned, weights)
    actual_parts = _split_exact_total(actual_cost_total, weights)

    handlers = ("刘制片", "赵统筹", "孙会计", "周经理", "林助理", "王财务")
    budget_entries = []
    for idx, cat in enumerate(BUDGET_CATEGORY_CHOICES):
        spent_d = start_dt + timedelta(days=idx * 4 - 2)
        budget_entries.append({
            "category": cat,
            "planned_amount": planned_parts[idx],
            "actual_amount": actual_parts[idx],
            "share_pct": round(actual_parts[idx] / actual_cost_total * 100, 1) if actual_cost_total else 0.0,
            "spent_date": spent_d.isoformat(),
            "handler": handlers[idx % len(handlers)],
            "voucher_note": f"[模型推演·待核销] {cat}行业口径测算",
        })

    # 红果分账回款流水测算
    rev_per_100w = benchmark["rev_per_100w_heat"] * rev_mult
    if stage in ("筹备立项", "开机拍摄", "后期剪辑") or hongguo_heat <= 0:
        revenue_total = 0.0
        revenue_entries: list[dict[str, Any]] = []
    else:
        stage_factor = 0.28 if stage == "投流测试" else (0.86 if stage == "红果热播" else 1.0)
        revenue_total = round(max(6.0, (hongguo_heat / 100.0) * rev_per_100w * stage_factor), 2)
        rev_weights = [m[1] for m in REVENUE_SPLIT_MODEL]
        rev_parts = _split_exact_total(revenue_total, rev_weights)
        anchor = release_dt or start_dt
        revenue_entries = []
        for idx, (ch_type, _w, status_lbl, note_txt) in enumerate(REVENUE_SPLIT_MODEL):
            y, m = _add_months(anchor.year, anchor.month, idx)
            # 投流测试阶段仅生成首月对账中，其余生成 4 账期衰减曲线
            if stage == "投流测试" and idx > 0:
                continue
            eff_status = "对账中" if stage == "投流测试" else status_lbl
            eff_amount = revenue_total if stage == "投流测试" else rev_parts[idx]
            revenue_entries.append({
                "settlement_month": f"{y:04d}-{m:02d}",
                "channel_type": ch_type,
                "amount": eff_amount,
                "status": eff_status,
                "settled_date": _month_end(y, m).isoformat(),
                "handler": "财务核算组",
                "voucher_note": f"[模型推演·待核销] {note_txt}",
            })
        revenue_total = round(sum(e["amount"] for e in revenue_entries), 2)

    received_total = round(sum(e["amount"] for e in revenue_entries if e["status"] == "已到账"), 2)
    reconciling_total = round(sum(e["amount"] for e in revenue_entries if e["status"] == "对账中"), 2)
    collection_rate = round(received_total / revenue_total * 100, 1) if revenue_total > 0 else 0.0

    net_profit = round(revenue_total - actual_cost_total, 2)
    multiple = revenue_multiple(revenue_total, actual_cost_total)
    overrun_rate = round((actual_cost_total - budget_planned) / budget_planned * 100, 1) if budget_planned > 0 else 0.0
    breakeven_heat = round((actual_cost_total / max(0.5, rev_per_100w)) * 100)

    # 合规与 12 月 1 日提审预检
    planned_tier = compute_regulatory_tier(budget_planned, is_special)
    current_tier = compute_regulatory_tier(max(budget_planned, actual_cost_total), is_special)
    is_escalated = current_tier != planned_tier
    blockers: list[str] = []
    if min_ep_sec < 60:
        blockers.append(f"单集最短时长 {min_ep_sec} 秒，低于 12 月 1 日平台 60 秒提审红线")
    if has_ai:
        blockers.append("含 AI 生成内容，入库后须补齐 4 项制作证明材料方能提审")
    if is_escalated:
        blockers.append(f"推演实支 {actual_cost_total:.2f} 万元已越过分级门槛，须提级至{current_tier}复审")

    # 拍摄通告草案
    schedules = _build_scene_schedules(episodes, start_dt, genre, stage)

    cover_path = normalize_cover_path(payload.get("cover_path", ""))
    if cover_path and not resolve_cover_file(cover_path):
        cover_path = ""

    return {
        "meta": {
            "series_id": str(payload.get("series_id") or ""),
            "title": title,
            "genre": genre,
            "channel": channel,
            "stage": stage,
            "episodes": episodes,
            "min_episode_seconds": min_ep_sec,
            "has_ai_content": has_ai,
            "is_special": is_special,
            "start_date": start_dt.isoformat(),
            "release_date": release_dt.isoformat() if release_dt else "",
            "hongguo_heat": hongguo_heat,
            "favorites_count": favorites_count,
            "logline": str(payload.get("logline") or "").strip()[:500],
            "producer_hint": str(payload.get("producer_hint") or "").strip()[:60],
            "director": str(payload.get("director") or "").strip()[:60],
            "cast": str(payload.get("cast") or "").strip()[:120],
            "rating": float(payload.get("rating") or 8.8),
            "source_platform": str(payload.get("source_platform") or "红果公开档案"),
            "cover_path": cover_path,
            "cover_url": cover_public_url(cover_path),
            "cover_palette": str(payload.get("cover_palette") or "cinnabar"),
            "production_tier": tier_spec,
            "production_tier_label": spec_label,
        },
        "summary": {
            "budget_planned": budget_planned,
            "actual_cost": actual_cost_total,
            "overrun_rate": overrun_rate,
            "is_over_budget": actual_cost_total > budget_planned,
            "revenue_actual": revenue_total,
            "revenue_received": received_total,
            "revenue_reconciling": reconciling_total,
            "collection_rate": collection_rate,
            "net_profit": net_profit,
            "net_roi": multiple, "revenue_multiple": multiple,
            "true_roi_pct": true_roi_pct(revenue_total, actual_cost_total),
            "cost_per_episode": round(actual_cost_total / episodes, 2),
            "revenue_per_episode": round(revenue_total / episodes, 2),
            "breakeven_heat": breakeven_heat,
            "rev_per_100w_heat": round(rev_per_100w, 2),
        },
        "regulatory": {
            "planned_tier": planned_tier,
            "current_tier": current_tier,
            "is_tier_escalated": is_escalated,
            "submission_ready": not blockers,
            "submission_blockers": blockers,
            "audit_status": "省局复审" if is_escalated else ("平台初审" if blockers else "审定通过"),
        },
        "benchmark": {
            "scope": benchmark["scope"],
            "sample_count": benchmark["sample_count"],
            "avg_budget": benchmark["avg_budget"],
            **benchmark["returns"],
            "suggested_studio": benchmark["suggested_studio"],
        },
        "budget_entries": budget_entries,
        "revenue_entries": revenue_entries,
        "schedules": schedules,
        "methodology_note": (
            f"剧名、海报、集数与简介取自公开档案；制作成本与月度分账流水基于{benchmark['scope']}"
            f"（{benchmark['sample_count']} 部）与红果 IAA 衰减口径动态推演，入库后可随时替换为实盘凭证。"
        ),
    }


def _resolve_studio_for_import(payload: dict[str, Any], estimate: dict[str, Any]) -> Studio:
    raw_studio_id = payload.get("studio_id")
    if raw_studio_id not in (None, "", "auto"):
        sid = _parse_int(raw_studio_id, "承制厂牌", 1, 2**63 - 1, field="studio_id")
        studio = db.session.get(Studio, sid)
        if not studio:
            raise ServiceValidationError("所选承制厂牌不存在", field="studio_id")
        return studio

    # 若用户希望根据公开出品方自动创建真实厂牌
    create_new = parse_flag(payload.get("create_studio_from_hint", False), "create_studio_from_hint")
    hint_name = (estimate["meta"].get("producer_hint") or "").strip()[:90]
    if create_new and hint_name and hint_name not in ("红果官方直采厂牌", "红果 AI 精品厂牌", "红果头部合作厂牌", "红果官网剧场实采厂牌"):
        existing = Studio.query.filter_by(name=hint_name).first()
        if existing:
            return existing
        director = estimate["meta"].get("director") or "待核定导演"
        studio = Studio(
            name=hint_name,
            producer="公开档案主创团队",
            lead_director=director[:50],
            city="红果生态合作方",
            tier="A",
            contact="public-archive@frameledger.local",
            notes=f"随《{estimate['meta']['title']}》公开档案自动建档",
        )
        db.session.add(studio)
        db.session.flush()
        record_change("studio", "create", "红果直通", f"随检索剧目自动建档厂牌「{studio.name}」")
        return studio

    suggested = (estimate.get("benchmark") or {}).get("suggested_studio")
    if suggested:
        studio = db.session.get(Studio, suggested["id"])
        if studio:
            return studio
    fallback = Studio.query.order_by(Studio.id.asc()).first()
    if not fallback:
        raise ServiceValidationError("系统尚无承制厂牌，请先登记至少一家厂牌", field="studio_id")
    return fallback


def import_estimated_drama(payload: dict[str, Any]) -> Drama:
    """将红果检索与精算结果在单个 SQLite 事务中原子写入全部 7 张业务表。"""
    estimate = estimate_drama_ledger(payload)
    meta = estimate["meta"]
    summary = estimate["summary"]
    reg = estimate["regulatory"]

    # 校验是否重复导入同名剧目（除非显式允许作为新版本建档）
    allow_dup = parse_flag(payload.get("allow_duplicate_title", False), "allow_duplicate_title")
    existing_same = Drama.query.filter_by(title=meta["title"]).first()
    if existing_same and not allow_dup:
        raise ServiceValidationError(
            f"本地台账已存在《{meta['title']}》（{existing_same.drama_code}），请直接查看原档案",
            field="title",
            status_code=409,
        )

    studio = _resolve_studio_for_import(payload, estimate)
    drama_code = str(payload.get("drama_code") or "").strip().upper() or next_drama_code()
    if Drama.query.filter_by(drama_code=drama_code).first():
        drama_code = next_drama_code()

    cover_path = meta["cover_path"]
    cover_source = "real_poster" if cover_path else "svg_slate"

    drama = Drama(
        drama_code=drama_code,
        title=meta["title"],
        genre=meta["genre"],
        channel=meta["channel"],
        episodes=meta["episodes"],
        min_episode_seconds=meta["min_episode_seconds"],
        has_ai_content=meta["has_ai_content"],
        stage=meta["stage"],
        start_date=date.fromisoformat(meta["start_date"]),
        release_date=date.fromisoformat(meta["release_date"]) if meta["release_date"] else None,
        budget_planned=summary["budget_planned"],
        is_special=meta["is_special"],
        hongguo_heat=meta["hongguo_heat"],
        favorites_count=meta["favorites_count"],
        revenue_actual=summary["revenue_actual"],
        studio_id=studio.id,
        logline=meta["logline"],
        cover_palette=meta["cover_palette"],
        cover_path=cover_path,
        cover_source=cover_source,
        data_origin="hongguo_import",
    )
    db.session.add(drama)
    db.session.flush()

    # 完善由 before_flush 创建的合规备案档案
    if drama.compliance is None:
        drama.compliance = ComplianceAudit(planned_tier=reg["planned_tier"])
    drama.compliance.filing_code = f"HG-IMP-{drama.drama_code.split('-')[-1]}"
    drama.compliance.audit_status = reg["audit_status"]
    drama.compliance.reviewer = "红果直通预检"
    drama.compliance.review_notes = estimate["methodology_note"]

    for sch in estimate["schedules"]:
        db.session.add(
            ShootSchedule(
                drama_id=drama.id,
                shoot_day=sch["shoot_day"],
                shoot_date=date.fromisoformat(sch["shoot_date"]),
                scene_range=sch["scene_range"],
                location=sch["location"],
                lead_crew=sch["lead_crew"],
                status=sch["status"],
                notes=sch["notes"],
            )
        )

    for b in estimate["budget_entries"]:
        db.session.add(
            BudgetEntry(
                drama_id=drama.id,
                category=b["category"],
                planned_amount=b["planned_amount"],
                actual_amount=b["actual_amount"],
                spent_date=date.fromisoformat(b["spent_date"]),
                handler=b["handler"],
                voucher_note=b["voucher_note"],
            )
        )

    for r in estimate["revenue_entries"]:
        db.session.add(
            RevenueEntry(
                drama_id=drama.id,
                settlement_month=r["settlement_month"],
                channel_type=r["channel_type"],
                amount=r["amount"],
                status=r["status"],
                settled_date=date.fromisoformat(r["settled_date"]),
                handler=r["handler"],
                voucher_note=r["voucher_note"],
            )
        )

    # 使用导入后的备案与六科目实支核验，失败时连同新厂牌、流水和审计一起撤销。
    db.session.flush()
    validate_stage_gate(drama)
    record_change(
        "drama",
        "create",
        "红果直通",
        (
            f"从「{meta['source_platform']}」导入《{drama.title}》（{meta['production_tier_label']}），"
            f"核定预算 {summary['budget_planned']:.2f} 万元、推演实支 {summary['actual_cost']:.2f} 万元、"
            f"推演分账 {summary['revenue_actual']:.2f} 万元（{len(estimate['budget_entries'])} 笔成本 / "
            f"{len(estimate['revenue_entries'])} 笔回款 / {len(estimate['schedules'])} 条通告）"
        ),
        drama,
    )
    if reg["is_tier_escalated"]:
        record_escalation(drama, "红果直通", reg["planned_tier"], reg["current_tier"], summary["actual_cost"])

    db.session.commit()
    return drama
