"""片场排期甘特时间线、资源撞档自动侦测、每日通告单（Call Sheet）、厂牌收益关系星图与上下文速览抽屉引擎。"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import joinedload, selectinload

from src.models import (
    aggregate_returns,
    Drama,
    ShootSchedule,
    Studio,
)
from src.services.compliance_service import compliance_row
from src.services.drama_service import ServiceValidationError, get_drama_or_404, list_schedules
from src.services.intelligence_service import compute_drama_efc


def build_schedule_gantt_and_conflicts(status: str = "", drama_id: int | None = None) -> dict[str, Any]:
    """生成多剧片场甘特时间线（StudioBinder Stripboard 风格）并自动侦测资源撞档冲突。

    冲突判定规则：
    1. 同拍摄日期 + 同主要取景地（跨不同剧目） -> 「取景地撞档」
    2. 同拍摄日期 + 同现场统筹（跨不同剧目） -> 「统筹档期冲突」
    """
    schedules = list_schedules(status=status, drama_id=drama_id)

    by_date_loc: dict[tuple[date, str], list[ShootSchedule]] = defaultdict(list)
    by_date_crew: dict[tuple[date, str], list[ShootSchedule]] = defaultdict(list)

    for s in schedules:
        loc_key = (s.location or "").strip()
        crew_key = (s.lead_crew or "").strip()
        if loc_key:
            by_date_loc[(s.shoot_date, loc_key)].append(s)
        if crew_key:
            by_date_crew[(s.shoot_date, crew_key)].append(s)

    conflicts: list[dict[str, Any]] = []
    conflict_schedule_ids: set[int] = set()

    for (dt, loc), rows in sorted(by_date_loc.items()):
        unique_dramas = {r.drama_id for r in rows}
        if len(unique_dramas) >= 2:
            for r in rows:
                conflict_schedule_ids.add(r.id)
            conflicts.append({
                "kind": "取景地撞档",
                "date": dt.isoformat(),
                "resource": loc,
                "count": len(rows),
                "dramas": [
                    {
                        "drama_id": r.drama_id,
                        "drama_title": r.drama.title if r.drama else "",
                        "schedule_id": r.id,
                        "shoot_day": r.shoot_day,
                        "scene_range": r.scene_range,
                        "status": r.status,
                    }
                    for r in rows
                ],
                "advice": f"{dt.isoformat()}「{loc}」同时安排了 {len(unique_dramas)} 个剧组，建议错峰置景或启用备用摄影棚。",
            })

    for (dt, crew), rows in sorted(by_date_crew.items()):
        unique_dramas = {r.drama_id for r in rows}
        if len(unique_dramas) >= 2:
            for r in rows:
                conflict_schedule_ids.add(r.id)
            conflicts.append({
                "kind": "统筹撞档",
                "date": dt.isoformat(),
                "resource": crew,
                "count": len(rows),
                "dramas": [
                    {
                        "drama_id": r.drama_id,
                        "drama_title": r.drama.title if r.drama else "",
                        "schedule_id": r.id,
                        "shoot_day": r.shoot_day,
                        "scene_range": r.scene_range,
                        "status": r.status,
                    }
                    for r in rows
                ],
                "advice": f"{dt.isoformat()}现场统筹「{crew}」跨 {len(unique_dramas)} 组连轴排班，建议指派副统筹分担。",
            })

    # 按剧目聚合甘特轨道（按时间最近优先，限制最多展示 24 条轨道以保证画布清晰可读）
    by_drama: dict[int, list[ShootSchedule]] = defaultdict(list)
    for s in schedules:
        by_drama[s.drama_id].append(s)

    drama_order = sorted(
        by_drama.keys(),
        key=lambda did: min(x.shoot_date for x in by_drama[did]),
    )[:24]

    tracks: list[dict[str, Any]] = []
    bars: list[dict[str, Any]] = []
    all_dates: list[date] = []

    for row_idx, did in enumerate(drama_order):
        d_rows = sorted(by_drama[did], key=lambda x: (x.shoot_date, x.shoot_day))
        first_drama = d_rows[0].drama
        label = first_drama.title if first_drama else f"剧目 #{did}"
        code = first_drama.drama_code if first_drama else ""
        tracks.append({
            "row_index": row_idx,
            "drama_id": did,
            "drama_code": code,
            "drama_title": label,
            "short_label": label if len(label) <= 9 else label[:9] + "…",
            "count": len(d_rows),
        })
        for s in d_rows:
            all_dates.append(s.shoot_date)
            end_dt = s.shoot_date + timedelta(days=1)
            bars.append({
                "schedule_id": s.id,
                "row_index": row_idx,
                "drama_id": did,
                "drama_code": code,
                "drama_title": label,
                "shoot_day": s.shoot_day,
                "start_date": s.shoot_date.isoformat(),
                "end_date": end_dt.isoformat(),
                "scene_range": s.scene_range,
                "location": s.location,
                "lead_crew": s.lead_crew,
                "status": s.status,
                "has_conflict": s.id in conflict_schedule_ids,
            })

    date_min = min(all_dates).isoformat() if all_dates else date.today().isoformat()
    date_max = (max(all_dates) + timedelta(days=1)).isoformat() if all_dates else (date.today() + timedelta(days=1)).isoformat()

    return {
        "total_schedules": len(schedules),
        "conflict_count": len(conflicts),
        "conflict_schedule_ids": sorted(conflict_schedule_ids),
        "conflicts": conflicts,
        "date_range": {"min": date_min, "max": date_max},
        "tracks": tracks,
        "bars": bars,
    }


def build_call_sheet_data(schedule_id: int) -> dict[str, Any]:
    """为单条拍摄通告生成电影制片标准 A4 每日通告单（Call Sheet）打印数据。"""
    sch = (
        ShootSchedule.query.options(
            joinedload(ShootSchedule.drama).joinedload(Drama.studio),
            joinedload(ShootSchedule.drama).joinedload(Drama.compliance),
            joinedload(ShootSchedule.drama).selectinload(Drama.schedules),
            joinedload(ShootSchedule.drama).selectinload(Drama.budget_entries),
        )
        .filter_by(id=schedule_id)
        .first()
    )
    if sch is None or sch.drama is None:
        raise ServiceValidationError("未找到目标拍摄通告", status_code=404)

    drama = sch.drama
    efc = compute_drama_efc(drama)
    total_days = max(1, drama.schedule_total)
    daily_budget_cap = round(drama.budget_planned / total_days, 2)

    # 同日期同场地/同统筹潜在冲突核验
    same_day_others = (
        ShootSchedule.query.options(joinedload(ShootSchedule.drama))
        .filter(
            ShootSchedule.shoot_date == sch.shoot_date,
            ShootSchedule.drama_id != drama.id,
        )
        .all()
    )
    day_conflicts = []
    for o in same_day_others:
        if o.location == sch.location:
            day_conflicts.append(f"同取景地撞档：《{o.drama.title}》（{o.scene_range}）")
        if o.lead_crew == sch.lead_crew:
            day_conflicts.append(f"同现场统筹撞档：《{o.drama.title}》（{o.lead_crew}）")

    # 相邻排期参考（前后 2 天）
    siblings = sorted(drama.schedules, key=lambda x: (x.shoot_day, x.shoot_date))
    return {
        "schedule": sch,
        "drama": drama,
        "studio": drama.studio,
        "efc": efc,
        "daily_budget_cap": daily_budget_cap,
        "day_conflicts": day_conflicts,
        "siblings": siblings,
        "compliance": compliance_row(drama),
        "generated_date": date.today().isoformat(),
    }


def build_studio_network_graph() -> dict[str, Any]:
    """构建「承制厂牌 — 题材赛道 — 重点剧目」收益关系力导向星图（供 /studios ECharts Graph 渲染）。"""
    studios = Studio.query.options(
        selectinload(Studio.dramas).selectinload(Drama.budget_entries),
        selectinload(Studio.dramas).selectinload(Drama.revenue_entries),
    ).all()

    nodes: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    seen_genres: set[str] = set()

    # 聚合每题材分账与剧数
    genre_rev: dict[str, float] = defaultdict(float)
    genre_count: dict[str, int] = defaultdict(int)

    for st in studios:
        st_id = f"studio:{st.id}"
        rev = round(st.total_revenue, 2)
        nodes.append({
            "id": st_id,
            "name": st.name,
            "category": 0,
            "symbolSize": max(24, min(52, 20 + st.drama_count * 4.5)),
            "value": rev,
            "meta": {
                "kind": "承制厂牌",
                "tier": st.tier,
                "city": st.city,
                "producer": st.producer,
                "director": st.lead_director,
                "drama_count": st.drama_count,
                "total_revenue": rev,
                **aggregate_returns(st.dramas),
                "url": f"/dramas?studio_id={st.id}",
            },
        })

        st_genre_count: dict[str, int] = defaultdict(int)
        for d in st.dramas:
            st_genre_count[d.genre] += 1
            genre_rev[d.genre] += d.revenue_actual
            genre_count[d.genre] += 1

        for g, cnt in st_genre_count.items():
            g_id = f"genre:{g}"
            seen_genres.add(g)
            links.append({
                "source": st_id,
                "target": g_id,
                "value": cnt,
                "lineStyle": {"width": max(1.2, min(4.2, 1.0 + cnt * 0.8))},
            })

        # 每家厂牌挂载最多 3 部代表作（按分账/热度最高），避免画布变成毛线球
        top_dramas = sorted(st.dramas, key=lambda x: (x.revenue_actual, x.hongguo_heat), reverse=True)[:3]
        for d in top_dramas:
            d_id = f"drama:{d.id}"
            nodes.append({
                "id": d_id,
                "name": d.title if len(d.title) <= 10 else d.title[:10] + "…",
                "full_name": d.title,
                "category": 2,
                "symbolSize": max(14, min(30, 13 + d.revenue_multiple * 3.4)),
                "value": round(d.revenue_actual, 2),
                "meta": {
                    "kind": "代表短剧",
                    "code": d.drama_code,
                    "title": d.title,
                    "genre": d.genre,
                    "stage": d.stage,
                    "heat": d.hongguo_heat,
                    "revenue": round(d.revenue_actual, 2),
                    "roi": d.revenue_multiple, **d.return_metrics(),
                    "url": f"/dramas/{d.id}",
                },
            })
            links.append({
                "source": st_id,
                "target": d_id,
                "value": round(d.revenue_actual or d.budget_planned, 2),
                "lineStyle": {"width": 1.3, "type": "solid"},
            })

    for g in sorted(seen_genres):
        nodes.append({
            "id": f"genre:{g}",
            "name": f"{g}赛道",
            "category": 1,
            "symbolSize": max(20, min(40, 18 + genre_count[g] * 2.8)),
            "value": round(genre_rev[g], 2),
            "meta": {
                "kind": "题材赛道",
                "drama_count": genre_count[g],
                "total_revenue": round(genre_rev[g], 2),
                "url": f"/dramas?genre={g}",
            },
        })

    return {
        "categories": [
            {"name": "承制厂牌"},
            {"name": "题材赛道"},
            {"name": "代表热剧"},
        ],
        "nodes": nodes,
        "links": links,
        "summary": {
            "studio_count": len(studios),
            "genre_count": len(seen_genres),
            "node_count": len(nodes),
            "link_count": len(links),
        },
    }


def build_drama_quick_peek(drama_id: int) -> dict[str, Any]:
    """为右侧上下文速览抽屉（Stripe Context Drawer）提供单剧高频摘要，无需跳页即可完成巡检。"""
    drama = get_drama_or_404(drama_id)
    efc = compute_drama_efc(drama)
    audit = compliance_row(drama)

    recent_budgets = [
        {
            "id": b.id,
            "category": b.category,
            "planned_amount": round(b.planned_amount, 2),
            "actual_amount": round(b.actual_amount, 2),
            "spent_date": b.spent_date.isoformat(),
            "handler": b.handler,
            "voucher_note": b.voucher_note or "",
            "is_estimated": "[模型推演·待核销]" in (b.voucher_note or ""),
        }
        for b in sorted(drama.budget_entries, key=lambda x: (x.spent_date, x.id), reverse=True)[:4]
    ]
    recent_revenues = [
        {
            "id": r.id,
            "settlement_month": r.settlement_month,
            "channel_type": r.channel_type,
            "amount": round(r.amount, 2),
            "status": r.status,
            "settled_date": r.settled_date.isoformat(),
            "is_estimated": "[模型推演·待核销]" in (r.voucher_note or ""),
        }
        for r in sorted(drama.revenue_entries, key=lambda x: (x.settled_date, x.id), reverse=True)[:4]
    ]
    next_schedules = [
        {
            "id": s.id,
            "shoot_day": s.shoot_day,
            "shoot_date": s.shoot_date.isoformat(),
            "scene_range": s.scene_range,
            "location": s.location,
            "lead_crew": s.lead_crew,
            "status": s.status,
            "call_sheet_url": f"/schedules/{s.id}/call-sheet",
        }
        for s in sorted(drama.schedules, key=lambda x: (x.shoot_date, x.shoot_day))[:3]
    ]

    return {
        "drama": drama.to_dict(),
        "efc": efc,
        "audit": {
            "filing_code": audit["filing_code"],
            "audit_status": audit["audit_status"],
            "current_tier": audit["current_tier"],
            "submission_ready": audit["submission_ready"],
            "submission_blockers": audit["submission_blockers"],
            "tier_escalation_warning": audit["tier_escalation_warning"],
            "reviewer": audit["reviewer"],
        },
        "recent_budgets": recent_budgets,
        "recent_revenues": recent_revenues,
        "next_schedules": next_schedules,
        "links": {
            "detail": f"/dramas/{drama.id}",
            "edit": f"/dramas/{drama.id}/edit",
            "compare": f"/compare?ids={drama.id},{1 if drama.id != 1 else 2}",
            "compliance": f"/compliance?q={drama.drama_code}",
        },
    }
