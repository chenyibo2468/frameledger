"""页面视图与表单交互测试：覆盖全部 7 个独立页面、筛选、表单 CRUD 与异常拦截。"""

from __future__ import annotations


import pytest


@pytest.mark.parametrize(
    "path,expected_text",
    [
        ("/", "红果微短剧"),
        ("/dramas", "红果短剧片单库"),
        ("/dramas/1", "凤诏无声"),
        ("/dramas/new", "立项新建红果微短剧"),
        ("/dramas/1/edit", "编辑短剧档案"),
        ("/analytics", "红果制片与分账数据洞察"),
        ("/studios", "承制厂牌与主创团队"),
        ("/schedules", "全局片场通告与排期调度"),
    ],
)
def test_all_seven_pages_render_ok(client, path, expected_text):
    """TC-01 ~ TC-08：全部 7 个独立业务页面（含编辑态）均返回 HTTP 200 且内容完整。"""
    resp = client.get(path)
    assert resp.status_code == 200, f"路由 {path} 返回异常状态码 {resp.status_code}"
    html = resp.get_data(as_text=True)
    assert expected_text in html, f"路由 {path} 缺少预期文本：{expected_text}"


def test_not_found_page_renders_gracefully(client):
    """TC-08：访问不存在的剧目与路径返回友好 404 页面。"""
    resp = client.get("/dramas/99999")
    assert resp.status_code == 404
    assert "未找到该短剧档案" in resp.get_data(as_text=True)

    resp2 = client.get("/no-such-route")
    assert resp2.status_code == 404
    assert "未能找到目标页面或档案" in resp2.get_data(as_text=True)


def test_dramas_search_filter_and_table_view(client):
    """TC-09：片单多条件筛选、关键词检索及台账表视图正常切换。"""
    resp = client.get("/dramas?genre=古装权谋&stage=已收官&view=table")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "凤诏无声" in html
    assert "长夜未央" in html
    assert "ledger-table" in html


def test_web_form_drama_create_edit_delete_flow(client):
    """TC-10：通过 Web 表单完成短剧立项新建 -> 档案编辑 -> 删除全闭环。"""
    # 1. 新建
    resp = client.post(
        "/dramas/new",
        data={
            "drama_code": "HG-2026-99",
            "title": "片场风云：导演逆袭日记",
            "genre": "职场现实",
            "channel": "全龄",
            "episodes": "72",
            "stage": "筹备立项",
            "start_date": "2026-12-25",
            "release_date": "",
            "budget_planned": "52.5",
            "hongguo_heat": "0",
            "favorites_count": "0",
            "revenue_actual": "0",
            "studio_id": "1",
            "logline": "新人副导演七天救场杀青的燃情故事。",
            "cover_palette": "cinnabar",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "已保存立项" in html
    assert "片场风云：导演逆袭日记" in html

    # 获取新建剧目 ID
    list_json = client.get("/api/dramas?q=HG-2026-99").get_json()
    assert list_json["total"] == 1
    new_id = list_json["data"][0]["id"]

    # 2. 编辑更新
    resp_edit = client.post(
        f"/dramas/{new_id}/edit",
        data={
            "drama_code": "HG-2026-99",
            "title": "片场风云：金牌制片逆袭记",
            "genre": "职场现实",
            "channel": "全龄",
            "episodes": "76",
            "stage": "红果热播",
            "start_date": "2026-12-25",
            "release_date": "2027-01-10",
            "budget_planned": "58.0",
            "hongguo_heat": "4820",
            "favorites_count": "165",
            "revenue_actual": "148.0",
            "studio_id": "1",
            "logline": "升级更新为热播档期。",
            "cover_palette": "amber",
        },
        follow_redirects=True,
    )
    assert resp_edit.status_code == 200
    assert "已更新档案" in resp_edit.get_data(as_text=True)
    assert "片场风云：金牌制片逆袭记" in resp_edit.get_data(as_text=True)

    # 3. 删除
    resp_del = client.post(f"/dramas/{new_id}/delete", follow_redirects=True)
    assert resp_del.status_code == 200
    assert "已删除短剧" in resp_del.get_data(as_text=True)
    assert client.get(f"/dramas/{new_id}").status_code == 404


def test_web_form_validation_rejects_invalid_budget_and_duplicate_code(client):
    """TC-11：非法预算与重复剧目编号被后端正确拦截并回显友好中文提示。"""
    resp_dup = client.post(
        "/dramas/new",
        data={
            "drama_code": "HG-2026-01",
            "title": "重复编号测试剧",
            "genre": "甜宠",
            "channel": "女频",
            "episodes": "80",
            "stage": "筹备立项",
            "start_date": "2026-12-25",
            "budget_planned": "40.0",
            "studio_id": "1",
        },
    )
    assert resp_dup.status_code == 200
    assert "已存在" in resp_dup.get_data(as_text=True)

    resp_neg = client.post(
        "/dramas/new",
        data={
            "drama_code": "HG-2026-98",
            "title": "负预算测试剧",
            "genre": "甜宠",
            "channel": "女频",
            "episodes": "80",
            "stage": "筹备立项",
            "start_date": "2026-12-25",
            "budget_planned": "-12.5",
            "studio_id": "1",
        },
    )
    assert resp_neg.status_code == 200
    assert "须介于" in resp_neg.get_data(as_text=True)


def test_detail_page_inline_schedule_and_budget_forms(client):
    """TC-12：在单剧详情页新增拍摄通告与成本流水，数据实时落库并重算总额。"""
    before = client.get("/api/dramas/28").get_json()["data"]
    old_cost = before["actual_cost"]

    resp_s = client.post(
        "/dramas/28/schedules",
        data={
            "shoot_day": "6",
            "shoot_date": "2027-01-12",
            "scene_range": "41-58场",
            "location": "北京语音直播间实景棚",
            "lead_crew": "陈统筹",
            "status": "待拍摄",
        },
        follow_redirects=True,
    )
    assert resp_s.status_code == 200
    assert "已登记 Day 6 拍摄通告" in resp_s.get_data(as_text=True)

    resp_b = client.post(
        "/dramas/28/budget-entries",
        data={
            "category": "服化道置景",
            "planned_amount": "8.0",
            "actual_amount": "9.5",
            "spent_date": "2026-12-23",
            "handler": "王财务",
            "voucher_note": "直播间搭建尾款",
        },
        follow_redirects=True,
    )
    assert resp_b.status_code == 200
    assert "已入账" in resp_b.get_data(as_text=True)

    after = client.get("/api/dramas/28").get_json()["data"]
    assert round(after["actual_cost"] - old_cost, 2) == 9.50
