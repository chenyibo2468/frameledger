"""页面边界、防护头、统计口径与变更审计中心的回归验收。"""

import csv
from html import unescape
from io import StringIO
import re
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import event

from src.extensions import db
from src.models import AuditLog, BudgetEntry, Drama, ShootSchedule, Studio
from src.services.analytics_service import get_home_summary

TOO_BIG = "9999999999999999999999999"
MAX_ID = 2**63 - 1


@pytest.mark.parametrize("url", [
    f"/dramas/{TOO_BIG}", f"/dramas/{TOO_BIG}/edit", "/dramas/0",
    f"/dramas/{MAX_ID + 1}", "/dramas/" + "7" * 5000,
], ids=["detail", "edit", "zero", "upper-bound", "long-path"])
def test_path_id_rejected_before_query(client, url):
    page = client.get(url)
    assert page.status_code == 404 and "未能找到目标页面或档案" in page.text


@pytest.mark.parametrize("url", [
    f"/dramas?studio_id={TOO_BIG}", f"/schedules?drama_id={TOO_BIG}",
    f"/revenues?drama_id={TOO_BIG}", f"/dramas?page={TOO_BIG}",
    "/audit-logs?page=0", "/dramas?studio_id=1_2",
])
def test_invalid_query_falls_back_with_message(client, url):
    page = client.get(url, follow_redirects=True)
    assert page.status_code == 200 and ("须介于" in page.text or "必须为整数" in page.text)


@pytest.mark.parametrize("path", ["/schedules", "/revenues", "/revenue-entries/1/status"])
def test_invalid_form_id_never_writes(client, path):
    page = client.post(path, data={"drama_id": TOO_BIG, "status": "已到账"}, follow_redirects=True)
    assert page.status_code == 200 and "须介于" in page.text
    assert client.get("/api/audit-logs").json["total"] == 28


def test_maximum_studio_id_is_usable(app, client):
    with app.app_context():
        db.session.add(Studio(id=MAX_ID, name="上限试验", producer="制片", lead_director="导演",
                              city="上海", tier="A", contact="制片组"))
        db.session.commit()
    assert client.patch("/api/dramas/1", json={"studio_id": MAX_ID}).status_code == 200
    assert client.get(f"/api/dramas?studio_id={MAX_ID}").json["total"] == 1
    assert client.get(f"/dramas?studio_id={MAX_ID}").status_code == 200


def test_wrong_method_preserves_allowed_methods(client):
    page = client.get("/dramas/1/delete")
    assert page.status_code == 405 and "请求方式不受支持" in page.text
    assert "POST" in page.headers["Allow"]


@pytest.mark.parametrize("url", ["/dramas/new", "/api/dramas"])
def test_body_limit_before_csrf_and_json(app, client, url):
    app.config["CSRF_ENABLED"] = True
    assert app.config["MAX_CONTENT_LENGTH"] == 2 * 1024 * 1024
    response = client.post(url, data=b"x" * (2**21 + 1), content_type="application/json")
    assert response.status_code == 413
    assert response.is_json == url.startswith("/api/")
    assert "提交内容超出大小限制" in (response.json["error"] if response.is_json else response.text)


@pytest.mark.parametrize("q", ["%", "_", "\\"])
def test_literal_wildcards(client, q):
    assert client.get("/api/dramas", query_string={"q": q}).json["total"] == 0
    assert client.get("/api/dramas?q=hg-2026-09").json["total"] == 1


@pytest.mark.parametrize("resource", ["dramas", "audit-logs"])
@pytest.mark.parametrize("key", ["per_page", "limit"])
def test_page_size_limit(client, resource, key):
    base = f"/api/{resource}?{key}="
    assert client.get(base + "200").json["total"] == 28
    assert len(client.get(base + "1").json["data"]) == 1
    bad = client.get(base + "201")
    assert bad.status_code == 400 and bad.json["ok"] is False
    assert client.get(f"/api/{resource}?per_page=1&limit=201").status_code == 400


def test_response_policy_and_session_cookie(app, client):
    assert app.config["SESSION_COOKIE_HTTPONLY"] and app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    cookie = client.get("/dramas/new").headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    for path in ("/", "/static/js/nav.js", "/api/health", "/missing", "/api/audit-logs/export.csv"):
        headers = client.get(path).headers
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
        assert headers["Content-Security-Policy"] == (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )


def test_report_only_applied_filters(client):
    api = "/api/analytics/overview"
    data = client.get(api + "?genre=无效&channel=未知&stage=不存在").json["data"]
    assert data["filters"] == dict(genre="", channel="", stage="")
    assert data["summary"] == client.get(api).json["data"]["summary"]
    assert client.get(api + "?genre=甜宠&stage=无效").json["data"]["filters"]["genre"] == "甜宠"


def test_radar_missing_schedules_and_raw_metrics(app, client):
    with app.app_context():
        ShootSchedule.query.filter(ShootSchedule.drama_id.in_(db.select(Drama.id).filter_by(genre="甜宠"))).delete()
        db.session.commit()
    series = client.get("/api/analytics/overview?genre=甜宠").json["data"]["genre_radar"]["series"]
    assert len(series) == 1
    raw = series[0]["raw_metrics"]
    assert raw["schedule_total"] == 0 and raw["ontime_rate"] == series[0]["value"][3] == 0.0
    assert {"avg_heat", "avg_roi", "avg_ctrl", "avg_fav"} <= raw.keys()


def test_home_tasks_use_bounded_queries(app, client):
    with app.app_context():
        sql = []

        def track(_conn, _cursor, query, *_args):
            sql.append(query)

        event.listen(db.engine, "before_cursor_execute", track)
        try:
            k = get_home_summary()["kpis"]
        finally:
            event.remove(db.engine, "before_cursor_execute", track)
        assert len(sql) <= 5
        assert (k["blocked_count"], k["escalated_count"], k["reconciling_amount"],
                k["delayed_schedule_count"]) == (5, 1, 367.45, 6)
    page = client.get("/").text
    assert "制片待办速览" in page and 'id="scrubLink"' in page
    assert "/compliance?blocked=1" in page and "/compliance?warning=1" in page
    assert "/revenues?status=" in page and "/schedules?status=" in page


def test_audit_entry_points_and_pagination(client):
    for url in ("/", "/dramas/1", "/compliance"):
        assert 'href="/audit-logs"' in client.get(url).text
    first = client.get("/audit-logs").text
    assert "全库事件 28 条" in first and "查看审计 JSON" in first and "导出审计 CSV" in first
    assert first.count("<time ") == 20 and "page=2" in first
    assert client.get("/audit-logs?page=2").text.count("<time ") == 8
    assert client.get("/audit-logs?q=不存在的剧号").text.count("<time ") == 0


def test_combined_audit_filters_and_export(client):
    query = dict(entity_type="compliance", action="tier_escalated", q="HG-2026-09")
    html = client.get("/audit-logs", query_string=query).text
    assert html.count("<time ") == 1 and "【高优先级】越线提级" in html
    assert 'href="/dramas/9"' in html
    href = unescape(re.search(r'href="(/api/audit-logs/export.csv[^"]*)"', html)[1])
    assert parse_qs(urlsplit(href).query) == {k: [v] for k, v in query.items()}
    download = client.get(href)
    assert download.data.startswith(b"\xef\xbb\xbf") and download.mimetype == "text/csv"
    rows = list(csv.reader(StringIO(download.data.decode("utf-8-sig"))))
    assert len(rows) == 2 and rows[1][2:5] == ["合规", "越线提级", "HG-2026-09"]
    assert client.get("/api/audit-logs/export.csv?action=invalid").status_code == 400


def test_audit_after_delete_excludes_studio_events(app, client):
    with app.app_context():
        db.session.add(AuditLog(entity_type="studio", action="update", actor="制片", summary="厂牌复核"))
        db.session.commit()
    assert client.delete("/api/dramas/9").status_code == 200
    html = client.get("/audit-logs?q=HG-2026-09").text
    assert html.count("剧目已删 · 快照留存") == html.count("<time ") >= 3
    assert 'href="/dramas/9"' not in html
    assert "剧目已删 · 快照留存" not in client.get("/audit-logs?entity_type=studio").text
    assert "剧目已删 · 快照留存" in client.get("/api/audit-logs/export.csv?q=HG-2026-09").text


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", "\t", "\r"], ids=["equals", "plus", "minus", "at", "tab", "cr"])
def test_audit_export_protects_text(app, client, prefix):
    value = prefix + "演示"
    with app.app_context():
        db.session.add(AuditLog(entity_type="studio", action="create", actor=value, summary=value))
        db.session.commit()
    data = client.get("/api/audit-logs/export.csv?entity_type=studio").data
    row = list(csv.reader(StringIO(data.decode("utf-8-sig"), newline="")))[1]
    assert row[6:8] == ["'" + value] * 2


def test_voucher_and_printed_totals(client, app):
    data = dict(category="摄影灯光器材", actual_amount="4.80", planned_amount="5.00",
                spent_date="2026-12-12", handler="制片组", voucher_note="凭证-A902")
    page = client.post("/dramas/1/budget-entries", data=data, follow_redirects=True).text
    assert 'name="voucher_note"' in page and 'id="costPreview"' in page
    sheet = page.split('class="settlement-sheet"')[1].split("</article>")[0]
    assert page.count("凭证-A902") >= 2 and "凭证-A902" in sheet
    footers = re.findall(r"<tfoot>(.*?)</tfoot>", sheet, re.S)
    assert len(footers) == 2
    with app.app_context():
        assert BudgetEntry.query.filter_by(voucher_note="凭证-A902").one().actual_amount == 4.8
        drama = db.session.get(Drama, 1)
        assert f"{sum(b.planned_amount for b in drama.budget_entries):.2f}" in footers[0]
        assert f"{drama.actual_cost:.2f}" in footers[0]
        assert f"{sum(e.amount for e in drama.revenue_entries):.2f}" in footers[1]


def test_seven_chart_export_targets_and_tier_hints(client):
    html = client.get("/analytics").text
    ids = re.findall(r'data-export-chart="([^"]+)"', html)
    assert len(ids) == len(set(ids)) == 7
    assert all(f'id="{target}"' in html for target in ids)
    for path in ("/dramas/new", "/dramas/1/edit"):
        assert 'role="status" id="tierPreview"' in client.get(path).text
