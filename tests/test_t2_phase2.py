"""阶段二，验证页面可见状态与携带页面令牌的实际表单提交。"""
import json
import re
from html import escape, unescape
from pathlib import Path

import pytest


def project(**changes):
    return dict({
        "drama_code": "HG-P2", "title": "档案迁移", "genre": "甜宠", "channel": "女频",
        "episodes": 60, "stage": "红果热播", "start_date": "2026-12-01",
        "min_episode_seconds": 59, "budget_planned": 100, "studio_id": 1,
    }, **changes)


def test_board_and_catalog(client):
    title = '跨城追逐与久别重逢的漫长故事 "归途" & 尾声'
    for i in range(73):
        data = project(title=title + str(i), drama_code=f"HG-P2-{i}", stage="后期剪辑")
        assert client.post("/api/dramas", json=data).status_code == 201
    board = client.get("/dramas?view=board").text
    assert "三视图切换" in board and "共展示 101 部剧目" in board
    assert board.count('class="kanban-card"') == 101
    counts = re.findall(r'class="kanban-count mono">(\d+)', board)
    assert len(counts) == 6 and sum(map(int, counts)) == 101
    assert board.count("历史阻断待补证") == 3
    for page in (board, client.get("/dramas?view=table&q=HG-P2-72").text):
        assert f' title="{escape(title)}72"' in page.replace("&#34;", "&quot;")


def test_mobile_units_and_view_copy():
    src = Path(__file__).resolve().parents[1] / "src"
    css = (src / "static/css/components.css").read_text(encoding="utf8")
    assert re.search(r'catalog-table td:nth-child\(10\)::before\s*{\s*content: "倍数 / ROI"', css)
    for pattern in ("*.css", "*.js", "*.html"):
        for path in src.rglob(pattern):
            assert not re.search(r"净\s*ROI|双视图", path.read_text(encoding="utf8")), path


def historical_form(page, target):
    form = next(body for attrs, body in re.findall(r"<form\b([^>]*)>(.*?)</form>", page, re.S)
                if f'action="{target}"' in attrs and 'method="post"' in attrs)
    reason = re.search(r'<textarea[^>]+name="backfill_reason"[^>]*>', form)[0]
    assert 'minlength="6"' in reason and "required" in reason
    return re.search(r'name="csrf_token" value="([^"]+)"', form)[1]


def test_editor_preview_and_independent_creation(client):
    create = client.get("/dramas/new").text
    assert 'id="stagePreflight"' in create and 'data-original-stage=""' in create
    assert historical_form(create, "/dramas/historical-backfill")
    assert "backfill_reason" not in create.split('id="dramaEditorForm"')[1].split("</form>")[0]
    edit = client.get("/dramas/9/edit").text
    drama = client.get("/api/dramas/9").json["data"]
    assert f'data-original-stage="{drama["stage"]}"' in edit
    assert json.loads(unescape(re.search(r"data-blockers='([^']+)'", edit)[1])) == drama["submission_blockers"]
    assert "backfill_reason" not in edit


def test_historical_workflow_and_audit(client, app):
    app.config["CSRF_ENABLED"] = True
    create = "/dramas/historical-backfill"
    token = historical_form(client.get("/dramas/new").text, create)
    data = project(csrf_token=token)
    assert client.post(create, data=data).status_code == 400
    created = client.post(create, data=dict(data, backfill_reason="迁移纸质排播记录"))
    assert created.status_code == 302
    page = client.get(created.location).text
    assert '<dialog' in page and 'id="historicalBackfill"' in page
    assert "补录不会自动解除合规阻断" in page
    path = created.location + "/historical-backfill"
    token = historical_form(page, path)
    data = dict(stage="已收官", csrf_token=token)
    for reason in ("", "少 于 六 字"):
        assert client.post(path, data=dict(data, backfill_reason=reason)).status_code == 400
    assert client.get("/api" + created.location).json["data"]["stage"] == "红果热播"
    assert client.post(path, data=dict(data, backfill_reason="按照收官档案更正")).status_code == 302
    result = client.get("/api" + created.location).json["data"]
    assert result["stage"] == "已收官" and not result["submission_ready"]
    assert "仅看历史补录" in client.get("/audit-logs").text
    for url in ("/audit-logs?q=历史补录", created.location):
        html = client.get(url).text
        assert "迁移纸质排播记录" in html and "按照收官档案更正" in html
        assert html.count('data-history="recorded"') == 2


@pytest.mark.parametrize("role", ["viewer", "finance", "compliance"])
def test_backfill_denials_searchable_with_page_token(client, app, role):
    app.config["CSRF_ENABLED"] = True
    token = historical_form(client.get("/dramas/new").text, "/dramas/historical-backfill")
    assert client.post("/auth/role", data=dict(role=role, csrf_token=token)).status_code == 302
    for url, page in (("/dramas", "/dramas/new"), ("/dramas/9", "/dramas/9")):
        html = client.get(page).text
        assert "仅总制片可执行" in html and 'name="backfill_reason"' not in html
        payload = project(csrf_token=token, backfill_reason="旧项目档案更正")
        assert client.post(url + "/historical-backfill", data=payload).status_code == 403
    logs = client.get("/audit-logs?q=历史补录").text
    assert logs.count('data-history="denied"') == 2 and "RBAC 越权拦截" in logs


def test_drama_lab_and_flow_units(client):
    detail = client.get("/dramas/1").text
    assert "分账收入倍数" in detail and "净投资回报率 ROI 292.2%" in detail
    assert 'max="15000"' in re.search(r'<input id="sbTargetHeat"[^>]+>', detail)[0]
    for key in ("sbKpiRoi", "sbKpiTrueRoi", "sbLimit", "financialFlowCharts", "flowBasis",
                "dramaWaterfallChart", "dramaSankeyChart", "received_revenue",
                "reconciling_revenue", "manual_revenue"):
        assert f'id="{key}"' in detail


def test_financial_bases_and_filters(client):
    html = client.get("/analytics").text
    for text in ("分账收入倍数 = 分账 ÷ 成本基数", "净投资回报率 ROI = (分账 − 成本基数) ÷ 成本基数 × 100%",
                 "已变现 22 部", "算术平均", "3.29x", "229.3%", "全盘加权", "总分账 ÷ 总实支", "2.71x", "171.5%"):
        assert text in html
    filtered = client.get("/api/analytics/overview?genre=古装权谋").json["data"]
    assert filtered["summary"]["monetized_count"] == 4
    assert len(filtered["budget_vs_actual"]["returns"]) == len(filtered["budget_vs_actual"]["ids"])
    for did, returns in zip(filtered["budget_vs_actual"]["ids"], filtered["budget_vs_actual"]["returns"]):
        drama = client.get(f"/api/dramas/{did}").json["data"]
        assert returns["revenue_multiple"] == drama["revenue_multiple"]
        assert returns["true_roi_pct"] == drama["true_roi_pct"]


def test_advisor_scope_and_import_recovery(client):
    data = client.post("/api/advisor/ask", json={"question": "古装权谋赛道的历史预算参考区间是多少？"}).json["data"]
    metrics = data["metrics"]
    assert metrics["scope"] == "古装权谋" and metrics["monetized_count"] == 4
    assert metrics["top_half_count"] == 2
    assert metrics["avg_revenue_multiple"] and metrics["avg_true_roi_pct"] is not None
    page = client.get("/discover").text
    assert "改为「后期剪辑」并重新导入" in page
    rejected = client.post("/api/hongguo/import", json={"title": "独立导入", "stage": "投流测试", "has_ai_content": True})
    assert rejected.status_code == 400 and rejected.json["field"] == "stage"
