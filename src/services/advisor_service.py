"""双模 AI 制片参谋（离线 SQLite 量化问数零依赖兜底 + 可选 LLM 增强）、OpenAPI 自省清单与安全演示复位引擎。"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from flask import Flask
from sqlalchemy.orm import joinedload, selectinload

from src.extensions import db
from src.models import GENRE_CHOICES, Drama, RevenueEntry, Studio, aggregate_returns, format_roi_pct
from src.services.analytics_service import get_dashboard_analytics
from src.services.compliance_service import list_compliance
from src.services.drama_service import ServiceValidationError
from src.services.intelligence_service import compute_drama_efc, compute_portfolio_efc_alerts
from src.services.schedule_intel_service import build_schedule_gantt_and_conflicts
from src.services.seed_service import init_sqlite_database


GENRE_ALIASES = {
    "古装": "古装权谋", "都市": "都市逆袭", "悬疑": "悬疑反转",
    "年代": "年代轻喜", "职场": "职场现实", "甜宠": "甜宠",
}


def _call_optional_llm(question: str, local_fact_sheet: str) -> str | None:
    """仅当显式配置环境变量 FRAMELEDGER_LLM_API_KEY 时尝试调用兼容 OpenAI 的接口，任何异常均静默回退本地量化结果。"""
    api_key = os.getenv("FRAMELEDGER_LLM_API_KEY", "").strip()
    base_url = os.getenv("FRAMELEDGER_LLM_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("FRAMELEDGER_LLM_MODEL", "").strip() or "gpt-4o-mini"
    if not api_key or not base_url or not base_url.startswith("https://"):
        return None
    endpoint = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    body = json.dumps({
        "model": model,
        "temperature": 0.2,
        "max_tokens": 500,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是帧序 FrameLedger 红果微短剧制片财务参谋。严格依据提供的实时 SQLite 事实清单回答，禁止编造数字。"
                    "请用简洁中文分点给出量化结论与可执行建议。"
                ),
            },
            {"role": "user", "content": f"【实时台账事实】\n{local_fact_sheet}\n\n【用户提问】\n{question}"},
        ],
    }).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "FrameLedger-Advisor/5.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
            choices = payload.get("choices") or []
            if choices and choices[0].get("message", {}).get("content"):
                return str(choices[0]["message"]["content"]).strip()
    except Exception:
        return None
    return None


def ask_production_advisor(question: str) -> dict[str, Any]:
    """双模制片财务参谋：离线默认基于 SQLite 实时统计与算法模型精确问数，配置 LLM Key 时自动增强。"""
    q = (question or "").strip()
    if not q:
        raise ServiceValidationError("请输入您想诊断的制片、财务或合规问题", field="question")
    if len(q) > 200:
        raise ServiceValidationError("问题长度不能超过 200 个字符", field="question")

    dramas = Drama.query.options(
        joinedload(Drama.studio),
        joinedload(Drama.compliance),
        selectinload(Drama.budget_entries),
        selectinload(Drama.revenue_entries),
        selectinload(Drama.schedules),
    ).all()

    q_low = q.lower()
    cards: list[dict[str, Any]] = []
    bullets: list[str] = []
    headline = ""
    intent = "overview"
    metrics = {}
    picked_genre = next((g for g in GENRE_CHOICES if g in q), "")
    if not picked_genre:
        picked_genre = next((g for alias, g in GENRE_ALIASES.items() if alias in q), "")

    # 1. 精准命中单部剧目名称或剧目编号
    matched_drama = next(
        (d for d in dramas if d.title in q or d.drama_code.lower() in q_low),
        None,
    )
    if matched_drama is not None:
        intent = "single_drama"
        metrics = dict(matched_drama.return_metrics(), scope=matched_drama.title)
        efc = compute_drama_efc(matched_drama)
        headline = f"《{matched_drama.title}》（{matched_drama.drama_code}）实时制片与财务诊断"
        bullets = [
            f"当前阶段「{matched_drama.stage}」，题材 {matched_drama.genre}/{matched_drama.channel}（{matched_drama.episodes} 集），承制厂牌「{matched_drama.studio.name if matched_drama.studio else '--'}」。",
            f"预算执行：核定 {matched_drama.budget_planned:.2f} 万，累计实支 {matched_drama.actual_cost:.2f} 万（偏差 {matched_drama.overrun_rate:+.1f}%）；{efc['summary']}",
            f"分账回报：累计分账 {matched_drama.revenue_actual:.2f} 万，净利 {matched_drama.net_profit:+.2f} 万，分账收入倍数 {matched_drama.revenue_multiple:.2f}x，净投资回报率 ROI {format_roi_pct(matched_drama.true_roi_pct)}（峰值热度 {matched_drama.hongguo_heat}W）。",
            (
                "合规状态：12 月 1 日提审新规已就绪（" + matched_drama.current_tier + "）。"
                if matched_drama.submission_ready
                else "合规阻断预警：" + "；".join(matched_drama.submission_blockers) + "。"
            ),
        ]
        cards.append({
            "title": f"《{matched_drama.title}》单剧深度档案与盈亏沙盘",
            "meta": f"{matched_drama.drama_code} · EFC {efc['efc']:.1f}万 · 分账收入倍数 {matched_drama.revenue_multiple:.2f}x",
            "url": f"/dramas/{matched_drama.id}",
        })

    # 2. 合规 / 阻断 / 60秒 / AI证明
    elif any(k in q_low for k in ("合规", "阻断", "60秒", "提审", "ai", "审核", "整改", "备案")):
        intent = "compliance"
        comp = list_compliance({})
        s = comp["summary"]
        blocked = [row for row in comp["items"] if not row["submission_ready"]]
        headline = f"全库合规与 12 月 1 日新规诊断：就绪率 {s['ready_rate']:.1f}%（阻断 {s['blocked']} 部）"
        bullets = [
            f"在库 {s['total']} 部剧目中，审定通过 {s['approved']} 部（通过率 {s['pass_rate']:.1f}%），提审就绪 {s['ready']} 部。",
            f"12 月 1 日新规缺口：单集不足 60 秒 {s['duration_failed']} 部，含 AI 内容缺证明 {s['ai_missing_proof']} 部，100 万越线提级 {s['escalated_100']} 部。",
        ]
        for row in blocked[:4]:
            reasons = "；".join(row["submission_blockers"])
            bullets.append(f"阻断剧目《{row['drama_title']}》（{row['drama_code']}）：{reasons}。")
            cards.append({
                "title": f"处理《{row['drama_title']}》合规阻断",
                "meta": f"{row['current_tier']} · {row['audit_status']}",
                "url": f"/compliance?q={row['drama_code']}",
            })

    # 3. 排期 / 撞档 / 延期 / 通告
    elif any(k in q_low for k in ("排期", "撞档", "冲突", "延期", "通告", "片场", "甘特")):
        intent = "schedule"
        gantt = build_schedule_gantt_and_conflicts()
        delayed = [s for d in dramas for s in d.schedules if s.status == "延期"]
        headline = f"片场排期统筹诊断：共 {gantt['total_schedules']} 条通告，撞档冲突 {gantt['conflict_count']} 处，延期 {len(delayed)} 条"
        if gantt["conflicts"]:
            for c in gantt["conflicts"][:4]:
                bullets.append(f"【{c['kind']}】{c['advice']}")
        else:
            bullets.append("当前全库排期无同日同取景地或同现场统筹跨剧组撞档。")
        if delayed:
            bullets.append(
                "延期通告集中在：" + "、".join(f"《{s.drama.title}》Day {s.shoot_day}" for s in delayed[:4] if s.drama) + "。"
            )
        cards.append({"title": "打开多剧片场甘特时间线", "meta": f"冲突 {gantt['conflict_count']} 处 · 支持 A4 通告单打印", "url": "/schedules"})

    # 4. EFC / 超支 / 100万 / 越线 / 异常凭证
    elif any(k in q_low for k in ("100万", "300万", "越线", "提级", "超支", "efc", "完工", "异常", "失血", "z-score", "风险")):
        intent = "risk_efc"
        analytics = get_dashboard_analytics()
        intel = analytics["intelligence"]
        efc_alerts = intel.get("efc_alerts") or compute_portfolio_efc_alerts(dramas)
        over_dramas = sorted([d for d in dramas if d.is_over_budget], key=lambda x: -x.overrun_rate)
        headline = f"成本失血与越级风险诊断：已超支 {len(over_dramas)} 部，在拍 EFC 预警 {len(efc_alerts)} 部"
        if efc_alerts:
            for e in efc_alerts[:3]:
                bullets.append(f"【EFC {e['risk_level']}】《{e['drama_title']}》：{e['summary']}")
                cards.append({
                    "title": f"《{e['drama_title']}》完工成本预警",
                    "meta": f"进度 {e['progress_pct']:.0f}% · 预测 EFC {e['efc']:.1f}万 · {e['projected_tier']}",
                    "url": f"/dramas/{e['drama_id']}",
                })
        if intel["anomalies"]:
            top_a = intel["anomalies"][0]
            bullets.append(
                f"Z-Score 异常峰值：《{top_a['drama_title']}》「{top_a['category']}」实支 {top_a['actual_amount']:.2f} 万（均值 {top_a['peer_mean']:.2f} 万，Z = +{top_a['z_score']:.2f}）。"
            )
        if not bullets:
            bullets.append("当前在库剧目成本整体可控，暂无高危失血或新增越级项目。")

    # 5. 厂牌 / 导演 / 团队推荐
    elif any(k in q_low for k in ("厂牌", "导演", "制片", "团队", "合作", "哪家")):
        intent = "studio"
        studios = Studio.query.options(selectinload(Studio.dramas)).all()
        ranked = sorted(studios, key=lambda s: (-s.avg_roi, -s.total_revenue))
        headline = f"合作承制厂牌产投效率排行（共 {len(studios)} 家）"
        for st in ranked[:4]:
            bullets.append(
                f"「{st.name}」（{st.tier} 级 · {st.city}）：承制 {st.drama_count} 部，累计分账 {st.total_revenue:.1f} 万，已变现样本平均分账收入倍数 {st.avg_revenue_multiple:.2f}x，平均净投资回报率 ROI {format_roi_pct(st.avg_true_roi_pct)}（总制片 {st.producer}）。"
            )
            cards.append({
                "title": f"{st.name}（{st.tier} 级）",
                "meta": f"平均分账收入倍数 {st.avg_revenue_multiple:.2f}x · 累计分账 {st.total_revenue:.1f}万",
                "url": f"/dramas?studio_id={st.id}",
            })

    # 6. 回款 / 分账 / 对账 / 现金流
    elif not picked_genre and any(k in q_low for k in ("回款", "分账", "对账", "到账", "现金流", "账期", "核销")):
        intent = "revenue"
        metrics = dict(aggregate_returns(dramas), matched_count=len(dramas))
        entries = RevenueEntry.query.options(joinedload(RevenueEntry.drama)).all()
        received = round(sum(e.amount for e in entries if e.status == "已到账"), 2)
        pending = round(sum(e.amount for e in entries if e.status == "对账中"), 2)
        est_count = sum(1 for e in entries if e.status == "对账中" and "[模型推演·待核销]" in (e.voucher_note or ""))
        headline = f"分账现金流诊断：已到账 {received:.2f} 万，对账中 {pending:.2f} 万"
        rate = round(received * 100.0 / (received + pending), 1) if (received + pending) > 0 else 0.0
        bullets = [
            f"全库已登记 {len(entries)} 笔分账回款，实收落袋率 {rate:.1f}%。",
            f"当前仍有 {pending:.2f} 万元处于「对账中」状态，其中模型推演待核销凭证 {est_count} 笔。",
        ]
        cards.append({"title": "核销与对账中回款台账", "meta": f"对账中 {pending:.2f} 万元", "url": "/revenues?status=对账中"})
        cards.append({"title": "查看全盘资金流向桑基图", "meta": "六科目投入 → 题材 → 四渠道分账", "url": "/analytics#sankeyFlowPanel"})

    # 7. ROI / 爆款 / 题材甜点 / 推荐（含指定具体题材）
    elif any(k in q_low for k in ("roi", "回报", "甜点", "爆款", "最高", "排行", "题材", "立项", "推荐")) or picked_genre:
        intent = "roi_sweetspot"
        analytics = get_dashboard_analytics(genre=picked_genre)
        intel = analytics["intelligence"]
        metrics = dict(analytics["summary"], scope=picked_genre or "全库")
        if picked_genre and intel["sweet_spots"]:
            metrics["top_half_count"] = intel["sweet_spots"][0]["top_half_count"]
        pool = [d for d in dramas if (not picked_genre or d.genre == picked_genre) and d.revenue_actual > 0]
        top_dramas = sorted(pool, key=lambda d: (-d.revenue_multiple, -d.hongguo_heat, d.id))[:3]
        scope_label = f"「{picked_genre}」赛道" if picked_genre else "全库"
        headline = f"{scope_label}分账收入倍数与历史预算参考区间"
        for sp in intel["sweet_spots"][:3]:
            bullets.append(
                f"「{sp['genre']}」基于库内 {sp['sample_count']} 部已变现样本中分账收入倍数前 50% 组"
                f"（{sp['top_half_count']} 部，奇数向上取整）的成本分布区间为 {sp['sweet_spot_range']}。"
                f"该题材已变现样本的平均分账收入倍数为 {sp['avg_revenue_multiple']:.2f}x，"
                f"平均净投资回报率 ROI {format_roi_pct(sp['avg_true_roi_pct'])}。{sp['advice']}。"
            )
        if not bullets:
            bullets.append(f"{scope_label}暂无已变现样本，无法给出历史成本区间。")
        for d in top_dramas:
            cards.append({
                "title": f"《{d.title}》· 分账收入倍数 {d.revenue_multiple:.2f}x",
                "meta": f"{d.genre} · 净投资回报率 ROI {format_roi_pct(d.true_roi_pct)} · 成本基数 {d.cost_basis:.2f}万 → 分账 {d.revenue_actual:.1f}万 · 热度 {d.hongguo_heat}W",
                "url": f"/dramas/{d.id}",
            })

    # 8. 默认全局制片经营总览简报
    else:
        analytics = get_dashboard_analytics()
        s = analytics["summary"]
        metrics = s
        intel = analytics["intelligence"]
        headline = f"帧序全盘制片健康简报（健康分 {intel['health_score']:.1f} / 100）"
        bullets = [
            f"在库 {s['matched_count']} 部微短剧，核定总预算 {s['total_planned']:.1f} 万，实支 {s['total_actual']:.1f} 万，累计分账 {s['total_revenue']:.1f} 万。",
            f"已变现 {s['monetized_count']} 部的平均分账收入倍数 {s['avg_revenue_multiple']:.2f}x，平均净投资回报率 ROI {format_roi_pct(s['avg_true_roi_pct'])}。",
            f"全盘分账收入倍数（总分账 ÷ 总实支）{s['portfolio_revenue_multiple']:.2f}x，全盘净投资回报率 ROI {format_roi_pct(s['portfolio_true_roi_pct'])}。",
            *intel["headlines"][:3],
        ]
        cards.extend([
            {"title": "进入七图与桑基数据洞察", "meta": f"财务健康指数 {intel['health_score']:.1f} / 100", "url": "/analytics"},
            {"title": "打开六阶段制片流水线看板", "meta": "支持合规门禁拖拽流转", "url": "/dramas?view=board"},
        ])

    fact_sheet = headline + "\n" + "\n".join(f"- {b}" for b in bullets)
    llm_reply = _call_optional_llm(q, fact_sheet)
    answer_text = llm_reply or fact_sheet

    return {
        "question": q,
        "intent": intent,
        "metrics": metrics,
        "engine": "llm_enhanced" if llm_reply else "local_quant",
        "engine_label": "本地 SQLite 事实 + LLM 增强研报" if llm_reply else "离线纯 Python 量化引擎（SQLite 实时直查）",
        "headline": headline,
        "bullets": bullets,
        "answer": answer_text,
        "cards": cards[:4],
        "follow_ups": [
            "哪些在拍剧有 EFC 完工越级风险？",
            "古装权谋赛道的历史预算参考区间是多少？",
            "排查当前提审阻断与 60 秒红线剧目",
            "检查片场排期撞档与延期通告",
        ],
    }


def build_openapi_catalog(app: Flask) -> dict[str, Any]:
    """自省扫描 Flask 全部 /api/* 路由，输出离线可浏览、可试调的标准 OpenAPI 3.0 风格接口清单。"""
    groups_map = [
        ("dramas", "短剧台账、看板与速览", ("/api/dramas",)),
        ("analytics", "多维统计、沙盘、蒙特卡洛与桑基图", ("/api/analytics", "/api/compare", "/api/quick-search")),
        ("hongguo", "红果全网搜剧、精算与增量同步", ("/api/hongguo",)),
        ("finance", "制作成本、分账回款、核销与批量导入", ("/api/budget", "/api/revenue", "/api/batch-import", "/api/export")),
        ("production", "承制厂牌星图与片场排期甘特", ("/api/studios", "/api/schedules")),
        ("governance", "合规审核、审计留痕、RBAC 与 AI 参谋", ("/api/compliance", "/api/audit", "/api/advisor", "/api/auth", "/api/demo", "/api/health", "/api/openapi")),
    ]

    endpoints: list[dict[str, Any]] = []
    paths_spec: dict[str, Any] = {}

    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        if not rule.rule.startswith("/api/") or rule.rule == "/api/docs":
            continue
        methods = sorted(m for m in rule.methods if m not in ("HEAD", "OPTIONS"))
        view_fn = app.view_functions.get(rule.endpoint)
        doc = (view_fn.__doc__ or "").strip().splitlines()[0] if view_fn and view_fn.__doc__ else rule.endpoint
        group_key, group_title = "governance", "治理与平台接口"
        for gk, gt, prefixes in groups_map:
            if any(rule.rule.startswith(p) for p in prefixes):
                group_key, group_title = gk, gt
                break
        is_tryable = ("GET" in methods) and ("<" not in rule.rule) and (not rule.rule.endswith((".csv", ".xlsx", ".zip", ".md")))
        endpoints.append({
            "path": rule.rule,
            "methods": methods,
            "endpoint": rule.endpoint,
            "summary": doc,
            "group": group_key,
            "group_title": group_title,
            "tryable": is_tryable,
        })
        for m in methods:
            paths_spec.setdefault(rule.rule, {})[m.lower()] = {"summary": doc, "tags": [group_title]}

    return {
        "openapi": "3.0.3",
        "info": {
            "title": "帧序 · FrameLedger REST API",
            "version": "5.0.0",
            "description": "红果微短剧全周期制片排期、财务量化建模、合规监管与分账洞察平台开放接口契约。",
        },
        "total_endpoints": len(endpoints),
        "total_paths": len(paths_spec),
        "total_operations": sum(len(methods) for methods in paths_spec.values()),
        "endpoints": endpoints,
        "paths": paths_spec,
    }


def reset_demo_database_safely(actor: str = "总制片") -> dict[str, Any]:
    """清空演示变更。使用应用实际连接，确保种子与复位审计一起提交或回滚。"""
    if db.engine.dialect.name != "sqlite":
        raise ServiceValidationError("仅 SQLite 演示库支持复位")
    db.session.remove()
    raw = db.engine.raw_connection()
    try:
        counts = init_sqlite_database(connection=raw.driver_connection, reset_actor=actor)
    finally:
        raw.close()
    total = sum(counts.values())
    return {
        "reset": True,
        "drama_count": counts["dramas"],
        "seed_row_count": total - 1,
        "audit_row_added": 1,
        "total_row_count": total,
        "message": f"已清空当前演示变更，重建 {total - 1} 条种子基线并写入 1 条复位审计记录（当前库合计 {total} 条）",
    }
