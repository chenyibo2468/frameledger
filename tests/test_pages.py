"""页面视图与表单交互测试：覆盖全部 9 个独立页面、筛选、表单 CRUD 与异常拦截。"""

from __future__ import annotations

import json
import re
from html import unescape
from urllib.parse import parse_qs, urlsplit

import pytest
from flask import abort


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
        ("/compliance", "合规审核"),
        ("/revenues", "分账回款"),
        ("/schedules", "全局片场通告与排期调度"),
    ],
)
def test_all_nine_pages_render_ok(client, path, expected_text):
    """全部 9 个独立业务页面（含编辑态）均返回 HTTP 200 且内容完整。"""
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


@pytest.mark.parametrize("code,heading", [
    (400, "请求内容有误"), (403, "无权访问此页面"),
    (404, "未能找到目标页面或档案"), (500, "服务器处理请求时发生错误"),
])
def test_http_error_uses_specific_chinese_heading(app, client, code, heading):
    app.add_url_rule("/test-error", view_func=lambda: abort(code))
    response = client.get("/test-error")
    assert response.status_code == code
    assert f"<title>{code} {heading}" in response.text
    assert re.search(rf"<h1[^>]*>{heading}</h1>", response.text)
    assert "返回片场总览" in response.text


@pytest.mark.parametrize("path,values,expected", [
    ("/studios", {"name": "留档影业", "producer": "田制片", "tier": "B", "contact": ""},
     ['value="留档影业"', 'value="田制片"', 'value="B" selected']),
    ("/schedules", {"drama_id": "20", "shoot_day": "61", "shoot_date": "2027-01-12",
                    "scene_range": "13-16场", "location": "东区二号棚", "lead_crew": "王统筹", "status": "延期"},
     ['value="20" selected', 'value="61"', 'value="2027-01-12"', 'value="东区二号棚"', 'value="王统筹"']),
    ("/revenues", {"drama_id": "20", "amount": "-3", "settlement_month": "2027-03",
                   "channel_type": "版权二轮", "handler": "郑财务", "voucher_note": "登记单-013",
                   "settled_date": "2027-04-05", "status": "对账中"},
     ['value="20" selected', 'value="-3"', 'value="2027-03"', 'value="郑财务"', 'value="登记单-013"',
      'value="2027-04-05"', 'selected>版权二轮', 'selected>对账中', "data-retry"]),
])
def test_invalid_global_form_keeps_user_input(client, path, values, expected):
    result = client.post(path, data=values)
    assert result.status_code == 200
    assert all(token in result.text for token in expected)


def test_detail_review_history_and_print_sheet(client):
    assert client.patch("/api/dramas/20", json={"min_episode_seconds": 58}).status_code == 200
    html = client.get("/dramas/20").text
    for text in ("12 月 1 日提审新规", "单集最短 58 秒", "低于 60 秒红线", "AI 制作证明", "归档编号",
                 "提审阻断原因清单", "台账变更留痕", 'class="audit-timeline"', "75 → 58",
                 "/api/audit-logs", "打印 / 导出 A4 决算单", "window.print()"):
        assert text in html
    sheet = html.split('class="settlement-sheet"')[1]
    assert all(s in sheet for s in ("收支决算", "拍摄通告", "制作成本流水", "分账回款明细", "提审阻断"))
    assert "<form" not in sheet


def test_dashboard_seven_chart_containers_and_readiness(client):
    page = client.get("/analytics?genre=古装权谋").text
    assert len(re.findall(r'<div id="chart\w+" class="chart-box', page)) == 7
    assert 'id="chartRevenueCashflow"' in page and 'id="readinessSummary"' in page
    assert "/compliance?blocked=1" in page


@pytest.mark.parametrize("page,filters", [
    ("dramas", {"tier": "三类-平台自审", "blocked": "1", "ai_only": "1"}),
    ("compliance", {"blocked": "1", "ai_only": "1"}),
    ("revenues", {"q": "破局者", "status": "对账中", "channel_type": "IAA广告分账", "drama_id": "20"}),
])
def test_filtered_page_and_csv_link_share_query(client, page, filters):
    html = client.get("/" + page, query_string=filters).text
    urls = [urlsplit(unescape(link)) for link in re.findall(r'href="([^"]+)"', html)]
    export, = [u for u in urls if u.path == f"/api/{page}/export.csv"]
    assert parse_qs(export.query) == {k: [v] for k, v in filters.items()}
    assert "破局者" in client.get(export.geturl()).data.decode("utf-8-sig")
    if page == "dramas":
        assert "江南烟雨录" in html and "提审阻断" in html
        table, = [u for u in urls if u.path == "/dramas" and "view=table" in u.query]
        assert parse_qs(table.query) == dict(parse_qs(export.query), view=["table"])
        assert "提审阻断" in client.get(table.geturl()).text



def test_invalid_studio_edit_restores_dialog_only(client):
    result = client.post("/studios/1/edit", data={
        "name": "调整中的厂牌", "lead_director": "何导演", "tier": "A",
        "contact": "", "notes": "<补录>", "csrf_token": "invalid-example",
    })
    assert result.status_code == 200
    before, dialog = result.text.split('<dialog class="modal-dialog audit-dialog"')
    assert 'value="调整中的厂牌"' not in before and 'data-id="1"' in dialog
    restored = json.loads(re.search(r"data-restore='([^']+)'", dialog)[1])
    assert restored["name"] == "调整中的厂牌" and restored["notes"] == "<补录>"
    assert "csrf_token" not in restored and 'role="alert"' in dialog


def test_drama_duration_defaults_and_error_highlight(client):
    page = client.get("/dramas/new").text
    assert 'data-cover="rules"' in page and "75s / 无 AI" in page
    values = {"drama_code": "HG-2026-98", "title": "补录时长", "genre": "甜宠", "channel": "女频",
              "episodes": "80", "stage": "筹备立项", "start_date": "2026-12-25", "studio_id": "1",
              "budget_planned": "32", "min_episode_seconds": "14", "has_ai_content": "1"}
    result = client.post("/dramas/new", data=values)
    assert re.search(r'<input [^>]*is-invalid[^>]*id="min_episode_seconds"[^>]*value="14"', result.text)
    assert "14s / AI" in result.text


def test_detail_history_shows_latest_twenty_only(client):
    for n in range(21):
        assert client.patch("/api/dramas/20", json={"min_episode_seconds": 90+n}).status_code == 200
    timeline = client.get("/dramas/20").text.split('class="audit-timeline">')[1].split("</ol>")[0]
    assert timeline.count("<time ") == 20
    assert timeline.index("109 → 110") < timeline.index("90 → 91")
    assert "75 → 90" not in timeline


def test_catalog_pagination_retains_tier_and_view(client):
    params = {"tier": "三类-平台自审", "view": "table", "sort": "code_asc", "blocked": "0", "ai_only": "0"}
    html = client.get("/dramas", query_string=params).text
    pagination = html.split('class="pagination"')[1].split("</nav>")[0]
    queries = [parse_qs(urlsplit(unescape(href)).query) for href in re.findall(r'href="([^"]+)"', pagination)]
    assert len(queries) >= 2
    assert all(all(query[key] == [value] for key, value in params.items()) for query in queries)


@pytest.mark.parametrize("path,filters,values,bad_field", [
    ("/schedules", {"drama_id": "20", "status": "延期"},
     {"shoot_day": "9", "shoot_date": "2027-01-12", "scene_range": "13-16场",
      "location": "东区二号棚", "lead_crew": "何统筹", "status": "待拍摄"}, "shoot_day"),
    ("/revenues", {"q": "破局者", "drama_id": "20", "status": "对账中", "channel_type": "IAA广告分账"},
     {"settlement_month": "2027-02", "settled_date": "2027-03-05", "status": "已到账",
      "channel_type": "版权二轮", "handler": "何财务", "amount": "10.25"}, "amount"),
])
def test_register_retry_keeps_filter_separate_from_input(client, path, filters, values, bad_field):
    def registration(html):
        form = re.search(r'<form\b[^>]*method="post".*?</form>', html, re.S)[0]
        target = urlsplit(unescape(re.search(r'action="([^"]+)"', form)[1]))
        assert target.path == path
        assert parse_qs(target.query) == {k: [v] for k, v in filters.items()}
        return target.geturl(), form

    initial = client.get(path, query_string={**filters, "unrelated": "omit"})
    action, form = registration(initial.text)
    assert 'value="20" selected' in form
    data = dict(values, drama_id="28")
    retry = client.post(action, data={**data, bad_field: "-1"})
    assert retry.status_code == 200
    action, form = registration(retry.text)
    assert 'value="28" selected' in form and 'value="-1"' in form
    saved = client.post(action, data=data)
    assert saved.status_code == 302
    assert saved.location == action


def test_cover_preserves_full_code_in_form_and_fits_wide_glyphs(client):
    code = "长江电影制片厂测试编号甲乙丙丁"
    values = {"drama_code": code, "title": "归途", "genre": "甜宠", "channel": "女频",
              "episodes": "0085", "stage": "筹备立项", "start_date": "2026-12-25", "studio_id": "1",
              "budget_planned": "32", "min_episode_seconds": "0059", "has_ai_content": "1"}
    created = client.post("/dramas/new", data=values)
    assert created.status_code == 302
    editor = client.get(created.location + "/edit").text
    assert f'value="{code}"' in editor
    for page in [editor, client.get(created.location).text]:
        svg = page.split('class="slate-poster-svg"')[1].split("</svg>")[0]
        assert code[:9] + "…" in svg and code not in svg
        assert "9:16 / 85 集" in svg and "59s / AI" in svg

