"""动态数据可视化强联动测试：验证 7 大图表 JSON 严格源自 SQLite 且随 CRUD 实时变化。"""

from __future__ import annotations


def test_analytics_overview_contains_all_seven_chart_datasets(client):
    """TC-18：/api/analytics/overview 返回全部 7 种图表非空聚合数据集。"""
    resp = client.get("/api/analytics/overview")
    assert resp.status_code == 200
    data = resp.get_json()["data"]

    assert data["summary"]["matched_count"] == 28
    assert len(data["budget_vs_actual"]["titles"]) == 10
    assert len(data["monthly_trend"]["months"]) >= 8
    assert len(data["cost_structure"]) == 6
    assert len(data["roi_scatter"]) >= 20
    assert len(data["genre_radar"]["series"]) == 6
    assert len(data["compliance_distribution"]["studios"]) == 10
    assert len(data["revenue_cashflow"]["channels"]) == 4
    assert data["revenue_cashflow"]["months"]


def test_analytics_filter_by_genre_and_stage(client):
    """TC-19：按题材与制作阶段筛选看板接口时，汇总数与图数据同步收缩。"""
    resp = client.get("/api/analytics/overview?genre=古装权谋")
    assert resp.status_code == 200
    data = resp.get_json()["data"]

    assert data["summary"]["matched_count"] == 5
    assert len(data["genre_radar"]["series"]) == 1
    assert data["genre_radar"]["series"][0]["name"] == "古装权谋"


def test_analytics_realtime_sync_after_budget_crud(client):
    """TC-20：写库-可视化强联动断言——入账 50 万流水后看板总实支与科目精确 +50 万，撤销后还原。"""
    before = client.get("/api/analytics/overview").get_json()["data"]
    before_total = before["summary"]["total_actual"]
    before_vfx = next(
        c["value"] for c in before["cost_structure"] if c["name"] == "后期剪辑特效"
    )

    # 通过 API 新增一笔 50.00 万元「后期剪辑特效」流水
    add_resp = client.post(
        "/api/dramas/1/budget-entries",
        json={
            "category": "后期剪辑特效",
            "planned_amount": 10.0,
            "actual_amount": 50.0,
            "spent_date": "2026-12-23",
            "handler": "测试核算员",
            "voucher_note": "实时联动校验测试",
        },
    )
    assert add_resp.status_code == 201
    entry_id = add_resp.get_json()["data"]["id"]

    after = client.get("/api/analytics/overview").get_json()["data"]
    after_total = after["summary"]["total_actual"]
    after_vfx = next(
        c["value"] for c in after["cost_structure"] if c["name"] == "后期剪辑特效"
    )

    assert round(after_total - before_total, 2) == 50.00
    assert round(after_vfx - before_vfx, 2) == 50.00

    # 撤销该流水后精确复原
    del_resp = client.delete(f"/api/budget-entries/{entry_id}")
    assert del_resp.status_code == 200
    restored = client.get("/api/analytics/overview").get_json()["data"]
    assert round(restored["summary"]["total_actual"] - before_total, 2) == 0.00


def test_single_drama_cost_breakdown_api(client):
    """TC-21：单剧详情页六科目成本分解 JSON 接口精确返回 6 项数据。"""
    resp = client.get("/api/analytics/drama/1")
    assert resp.status_code == 200
    bd = resp.get_json()["data"]["breakdown"]
    assert len(bd["categories"]) == 6
    assert sum(bd["actual"]) > 0
