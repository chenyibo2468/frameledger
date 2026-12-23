"""RESTful JSON API CRUD、外键保护、级联清理与 CSV 导出测试。"""

from __future__ import annotations


def test_api_health_and_initial_seed_counts(client):
    """TC-13：健康检查与预置 28 部剧 / 10 家厂牌 / 102 条通告准确加载。"""
    assert client.get("/api/health").status_code == 200
    dramas_resp = client.get("/api/dramas?per_page=100").get_json()
    studios_resp = client.get("/api/studios").get_json()
    schedules_resp = client.get("/api/schedules").get_json()

    assert dramas_resp["total"] == 28
    assert len(studios_resp["data"]) == 10
    assert len(schedules_resp["data"]) == 102


def test_api_drama_crud_and_cascade_delete(client):
    """TC-14：剧目 API 完整 CRUD，删除剧目时自动级联清理下属通告与成本流水。"""
    # Create
    create_resp = client.post(
        "/api/dramas",
        json={
            "drama_code": "HG-2026-88",
            "title": "API测试剧：雾都密码",
            "genre": "悬疑反转",
            "channel": "全龄",
            "episodes": 66,
            "stage": "开机拍摄",
            "start_date": "2026-12-20",
            "budget_planned": 60.0,
            "studio_id": 2,
            "logline": "用于自动化接口闭环验证。",
        },
    )
    assert create_resp.status_code == 201
    drama_id = create_resp.get_json()["data"]["id"]

    # 为其挂载 1 条通告与 1 笔流水
    sch_resp = client.post(
        "/api/schedules",
        json={
            "drama_id": drama_id,
            "shoot_day": 1,
            "shoot_date": "2026-12-21",
            "scene_range": "01-12场",
            "location": "测试棚A",
            "lead_crew": "李统筹",
            "status": "拍摄中",
        },
    )
    assert sch_resp.status_code == 201
    sch_id = sch_resp.get_json()["data"]["id"]

    bud_resp = client.post(
        f"/api/dramas/{drama_id}/budget-entries",
        json={
            "category": "主演片酬",
            "planned_amount": 18.0,
            "actual_amount": 20.0,
            "spent_date": "2026-12-21",
            "handler": "赵财务",
        },
    )
    assert bud_resp.status_code == 201
    assert bud_resp.get_json()["drama_metrics"]["actual_cost"] == 20.0

    # Update 剧目与通告状态
    upd_resp = client.put(
        f"/api/dramas/{drama_id}",
        json={
            "drama_code": "HG-2026-88",
            "title": "API测试剧：雾都密码（修订版）",
            "genre": "悬疑反转",
            "channel": "全龄",
            "episodes": 70,
            "stage": "红果热播",
            "start_date": "2026-12-20",
            "release_date": "2027-01-02",
            "budget_planned": 60.0,
            "hongguo_heat": 5200,
            "favorites_count": 190,
            "revenue_actual": 150.0,
            "studio_id": 2,
        },
    )
    assert upd_resp.status_code == 200
    assert upd_resp.get_json()["data"]["net_roi"] == 7.5

    patch_sch = client.patch(f"/api/schedules/{sch_id}", json={"status": "已杀青"})
    assert patch_sch.status_code == 200
    assert patch_sch.get_json()["data"]["status"] == "已杀青"

    # Delete 剧目并验证级联清理
    del_resp = client.delete(f"/api/dramas/{drama_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/dramas/{drama_id}").status_code == 404
    remaining_sch = client.get(f"/api/schedules?drama_id={drama_id}").get_json()["data"]
    assert remaining_sch == []


def test_api_studio_crud_and_foreign_key_protection(client):
    """TC-15：承制厂牌 CRUD 及关联剧目时的 409 外键删除保护。"""
    # 删除已有剧目的 1 号厂牌应返回 409 保护错误而非崩溃
    protected = client.delete("/api/studios/1")
    assert protected.status_code == 409
    assert "关联短剧" in protected.get_json()["error"]

    # 新建空厂牌 -> 修改 -> 成功删除
    created = client.post(
        "/api/studios",
        json={
            "name": "北影新锐短剧厂牌",
            "producer": "陈思远",
            "lead_director": "林青峰",
            "city": "北京·海淀",
            "tier": "A",
            "contact": "demo@beijing-studio.cn",
            "notes": "测试厂牌",
        },
    )
    assert created.status_code == 201
    sid = created.get_json()["data"]["id"]

    updated = client.put(
        f"/api/studios/{sid}",
        json={
            "name": "北影新锐短剧厂牌（升级S级）",
            "producer": "陈思远",
            "lead_director": "林青峰",
            "city": "北京·海淀",
            "tier": "S",
            "contact": "demo@beijing-studio.cn",
            "notes": "已升档",
        },
    )
    assert updated.status_code == 200
    assert updated.get_json()["data"]["tier"] == "S"

    deleted = client.delete(f"/api/studios/{sid}")
    assert deleted.status_code == 200


def test_api_csv_export_contains_bom_and_headers(client):
    """TC-16：CSV 导出包含 UTF-8 BOM、完整中文列头与精确筛选行数。"""
    resp = client.get("/api/dramas/export.csv?genre=年代轻喜")
    assert resp.status_code == 200
    assert "text/csv" in resp.content_type
    raw = resp.get_data(as_text=True)
    assert raw.startswith("\ufeff剧目编号,短剧名称,题材赛道")
    lines = [ln for ln in raw.strip().splitlines() if ln.strip()]
    # 表头 1 行 + 4 部年代轻喜短剧
    assert len(lines) == 5


def test_api_validation_errors(client):
    """TC-17：接口层对上线早于开机、集数越界等异常参数返回 400。"""
    bad_date = client.post(
        "/api/dramas",
        json={
            "drama_code": "HG-BAD-01",
            "title": "时间倒置测试",
            "genre": "甜宠",
            "channel": "女频",
            "episodes": 80,
            "stage": "红果热播",
            "start_date": "2026-12-20",
            "release_date": "2026-12-01",
            "budget_planned": 50.0,
            "studio_id": 1,
        },
    )
    assert bad_date.status_code == 400
    assert "早于开机日期" in bad_date.get_json()["error"]

    bad_ep = client.post(
        "/api/dramas",
        json={
            "drama_code": "HG-BAD-02",
            "title": "集数超界测试",
            "genre": "甜宠",
            "channel": "女频",
            "episodes": 500,
            "stage": "筹备立项",
            "start_date": "2026-12-20",
            "budget_planned": 50.0,
            "studio_id": 1,
        },
    )
    assert bad_ep.status_code == 400
