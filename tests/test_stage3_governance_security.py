"""七表约束、提审规则、安全边界和财务联动回归。"""

import csv
import io
import re
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from src.extensions import db
from src.services.seed_service import init_sqlite_database, SEED_SQL_PATH


def test_seed_scene_ranges_cover_shooting_days_in_order(client):
    for drama in client.get("/api/dramas").json["data"]:
        end = 0
        for item in client.get(f"/api/dramas/{drama['id']}").json["data"]["schedules"]:
            first, last = map(int, re.fullmatch(r"(\d+)-(\d+)场", item["scene_range"]).groups())
            assert end + 1 == first <= last <= drama["episodes"], drama["drama_code"]
            end = last
        if drama["stage"] not in ("开机拍摄", "筹备立项"):
            assert end == drama["episodes"]


def test_seven_tables_and_history_seed(tmp_path):
    counts = init_sqlite_database(tmp_path / "演示.db")
    assert counts == dict(studios=10, dramas=28, shoot_schedules=102, budget_entries=156,
                          compliance_audits=28, revenue_entries=66, audit_logs=28)
    assert sum(counts.values()) == 418
    assert not any(init_sqlite_database(tmp_path / "空库.db", load_seed=False).values())


def test_orm_and_sql_share_indexes_constraints_and_seed(app):
    with app.app_context():
        def indexes():
            inspector = inspect(db.engine)
            return {(t, i["name"], tuple(i["column_names"])) for t in inspector.get_table_names()
                    for i in inspector.get_indexes(t)}

        def verify():
            with db.engine.begin() as conn:
                sql = conn.exec_driver_sql
                assert sql("PRAGMA foreign_key_check").all() == []
                assert sql("SELECT COUNT(*) FROM audit_logs").scalar() == 28
                for table, mutation in [
                    ("studios", "tier='C'"), ("dramas", "genre='无效'"), ("dramas", "episodes=9"),
                    ("dramas", "min_episode_seconds=14"), ("dramas", "min_episode_seconds=601"),
                    ("dramas", "has_ai_content=2"), ("shoot_schedules", "shoot_day=61"),
                    ("budget_entries", "actual_amount=-1"), ("revenue_entries", "amount=0.123"),
                    ("compliance_audits", "ai_proof_ref=printf('%081d',1)"),
                    ("audit_logs", "action='无效'"), ("audit_logs", "entity_type='无效'"),
                    *[("compliance_audits", f"ai_proof_{k}=-1") for k in ("console", "assets", "prompts", "clips")],
                ]:
                    with pytest.raises(IntegrityError):
                        sql(f"UPDATE {table} SET {mutation} WHERE id=1")
                assert sql("SELECT min_episode_seconds, has_ai_content FROM dramas WHERE id=1").one() == (75, 0)
                sql("DELETE FROM dramas WHERE id=9")
                assert sql("SELECT drama_id,drama_code FROM audit_logs WHERE action='tier_escalated'").one() == (
                    None, "HG-2026-09")

        def schema():
            with db.engine.connect() as conn:
                return {table: [conn.exec_driver_sql(f"PRAGMA {kind}({table})").all()
                                for kind in ("table_info", "foreign_key_list")]
                        for table in inspect(conn).get_table_names()}

        expected_schema = schema()
        expected = indexes()
        assert len(expected) == 13
        verify()
        db.drop_all()
        db.create_all()
        assert indexes() == expected
        assert schema() == expected_schema
        with db.engine.begin() as conn:
            conn.connection.driver_connection.executescript(SEED_SQL_PATH.read_text(encoding="utf-8"))
        verify()


def test_studio_order_and_next_number_after_gap(client):
    studios = client.get("/api/studios").json["data"]
    assert [s["tier"] for s in studios] == ["S"] * 3 + ["A"] * 5 + ["B"] * 2
    assert [s["id"] for s in studios] == list(range(1, 11))
    assert client.delete("/api/dramas/12").status_code == 200
    assert 'value="HG-2026-29"' in client.get("/dramas/new").text


def test_partial_update_preserves_fields_and_estimates_cost(client):
    before = client.get("/api/dramas/1").json["data"]
    assert client.put("/api/dramas/1", json={"title": "更名"}).status_code == 400
    result = client.patch("/api/dramas/1", json={"title": "更名", "revenue_actual": 99999})
    assert result.status_code == 200
    after = result.json["data"]
    assert after["title"] == "更名"
    for key in ("episodes", "studio_id", "logline", "release_date", "revenue_actual", "cover_palette"):
        assert after[key] == before[key]
    project = client.post("/api/dramas", json={
        "drama_code": "HG-2026-102", "title": "预估收益", "genre": "职场现实", "channel": "全龄",
        "episodes": 60, "stage": "投流测试", "start_date": "2026-12-10", "budget_planned": 80,
        "studio_id": 1, "revenue_actual": 100,
    }).json["data"]
    assert project["is_estimated_cost"] and project["cost_basis"] == 80
    assert project["net_profit"] == 20 and project["net_roi"] == 1.25
    assert 'value="HG-2026-103"' in client.get("/dramas/new").text


@pytest.mark.parametrize("seconds,code,ready", [(14, 400, None), (15, 200, False), (59, 200, False),
                                                (60, 200, True), (600, 200, True), (601, 400, None)])
def test_duration_boundaries_and_correction(client, seconds, code, ready):
    url = "/api/dramas/23"
    result = client.patch(url, json={"min_episode_seconds": seconds})
    assert result.status_code == code
    row = client.get(url).json["data"]
    if code == 400:
        assert row["min_episode_seconds"] == 48
    else:
        assert row["submission_ready"] is row["compliance"]["submission_ready"] is ready
        if not ready:
            assert row["submission_blockers"] == [f"单集最短时长 {seconds} 秒，低于 12 月 1 日平台 60 秒提审红线"]
            assert client.patch(url, json={"min_episode_seconds": 60}).json["data"]["submission_ready"]


def test_ai_proofs_and_other_blockers_are_independent(client):
    url = "/api/compliance/20"
    row = client.get("/api/dramas/20").json["data"]
    assert row["has_ai_content"] and not row["submission_ready"]
    blocker, = row["submission_blockers"]
    assert "尚缺 2 项" in blocker and "提示词" in blocker and "分镜片段播放证明" in blocker
    assert client.put(url, json={"ai_proof_ref": "字" * 81}).status_code == 400
    assert client.put(url, json={"ai_proof_assets": 2}).status_code == 400
    assert client.put(url, json={"ai_proof_prompts": True, "ai_proof_ref": "补录-20"}).json["data"]["submission_ready"] is False
    assert client.put(url, json={"ai_proof_clips": 1}).json["data"]["submission_ready"]
    assert client.patch("/api/dramas/1", json={"has_ai_content": True}).json["data"]["submission_ready"] is False
    assert client.patch("/api/dramas/1", json={"has_ai_content": False}).json["data"]["submission_ready"]
    assert "复审" in client.get("/api/dramas/9").json["data"]["submission_blockers"][0]
    assert client.put("/api/compliance/9", json={"audit_status": "审定通过"}).json["data"]["submission_ready"]
    assert not client.put(url, json={"check_minor_safe": 0}).json["data"]["submission_ready"]
    row = client.put(url, json={"check_minor_safe": 1, "audit_status": "需整改"}).json["data"]
    assert not row["submission_ready"] and "需整改" in row["submission_blockers"][0]


def test_missing_audit_remains_visible_and_can_be_repaired(app, client):
    with app.app_context(), db.engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM compliance_audits WHERE drama_id=1")
    assert client.get("/dramas/1").status_code == 200
    chart = client.get("/api/analytics/overview").json["data"]["compliance_distribution"]
    assert sum(chart["status_counts"].values()) == 28
    row, = client.get("/api/compliance?q=HG-2026-01").json["data"]
    assert not row["submission_ready"] and row["audit_status"] == "待自检"
    assert client.put("/api/compliance/1", json={"reviewer": "许知秋"}).json["data"]["id"]


@pytest.mark.parametrize("params,key,value", [
    ({"tier": "一类-重点提级"}, "current_tier", "一类-重点提级"),
    ({"over_budget": 1}, "is_over_budget", True),
    ({"escalated": 1}, "is_tier_escalated", True),
    ({"blocked": 1}, "submission_ready", False),
    ({"ai_only": 1}, "has_ai_content", True),
])
def test_catalog_filters_agree_with_details(client, params, key, value):
    catalog = client.get("/api/dramas").json["data"]
    expected = [r["id"] for r in catalog if r[key] == value]
    rows = client.get("/api/dramas", query_string=params).json
    assert 0 < len(expected) < len(catalog)
    assert rows["total"] == len(expected)
    assert [r["id"] for r in rows["data"]] == expected


def test_combined_filter_and_pagination_follow_updates(client):
    query = "/api/dramas?blocked=1&ai_only=1&sort=code_asc&per_page=1"
    page = client.get(query + "&page=99").json
    assert page["total"] == page["pages"] == page["page"] == 2
    assert page["data"][0]["id"] == 21
    client.put("/api/compliance/20", json={"ai_proof_prompts": True, "ai_proof_clips": True})
    assert client.get(query).json["total"] == 1
    assert "江南烟雨录" in client.get("/dramas?blocked=1&ai_only=1").text
    assert "破局者" not in client.get("/dramas?blocked=1&ai_only=1").text
    assert client.get("/api/dramas?escalated=1&tier=二类-省局审核").json["total"] == 1
    assert client.get("/api/dramas?blocked=1&tier=三类-平台自审&escalated=1").json["total"] == 0


@pytest.mark.parametrize("sort,field", [("roi_desc", "net_roi"), ("overrun_desc", "overrun_rate"),
                                         ("budget_desc", "budget_planned"), ("date_desc", "start_date")])
def test_sorted_pages_keep_all_projects(client, sort, field):
    rows = []
    for page in range(1, 5):
        rows.extend(client.get(f"/api/dramas?sort={sort}&page={page}&per_page=8").json["data"])
    assert len({r["id"] for r in rows}) == 28
    assert [r[field] for r in rows] == sorted((r[field] for r in rows), reverse=True)



@pytest.mark.parametrize("target", ["http://example.org", "https://example.org", "//example.org",
                                    "///example.org", "/\\example.org", "/%5Cexample.org",
                                    "/%252fexample.org", "/\n/example.org", "javascript:void(0)"])
def test_schedule_redirect_stays_local(client, target):
    change = client.post("/schedules/1/status", data={"next": target, "status": "延期"})
    assert change.location == "/schedules"
    assert client.post("/schedules/1/delete", data={"next": target}).location == "/dramas/1"
    assert client.post("/schedules/1/delete", data={"next": target}).location == "/schedules"
    local = "/schedules?drama_id=1#list"
    assert client.post("/schedules/2/status", data={"next": local, "status": "延期"}).location == local


def test_session_csrf_rejects_forgery_and_accepts_token(app, client):
    app.config["CSRF_ENABLED"] = True
    token = re.search(r'name="csrf_token" value="([^"]+)"', client.get("/compliance").text)[1]
    url = "/compliance/20/update"
    form = {"filing_code": "补件-020", "audit_status": "平台初审", "reviewer": "陆珊",
            "ai_proof_ref": "复核-020", "ai_proof_assets": "1", "ai_proof_clips": "1"}
    for wrong in ("", "伪造", "abc"):
        assert client.post(url, data={**form, "csrf_token": wrong}).status_code == 400
    assert client.post(url, data=form).status_code == 400
    assert app.test_client().post(url, data={**form, "csrf_token": token}).status_code == 400
    assert client.get("/api/dramas/20").json["data"]["compliance"]["filing_code"] != "补件-020"
    assert client.post(url, data={**form, "csrf_token": token}).status_code == 302
    row = client.get("/api/dramas/20").json["data"]["compliance"]
    assert row["filing_code"] == "补件-020" and row["ai_proof_ref"] == "复核-020"
    assert row["ai_proof_clips"] and not row["ai_proof_console"]
    assert client.patch("/api/dramas/20", json={"min_episode_seconds": 65}).status_code == 200


@pytest.mark.parametrize("path", ["/", "/analytics", "/dramas", "/dramas/new", "/dramas/1/edit", "/dramas/1", "/studios",
                                  "/compliance", "/schedules", "/revenues"])
def test_all_write_forms_have_one_token(app, client, path):
    app.config["CSRF_ENABLED"] = True
    forms = re.findall(r'<form\b[^>]*method="post".*?</form>', client.get(path).text, re.S)
    if path not in {"/", "/analytics", "/dramas"}:
        assert forms
    for form in forms:
        assert form.count('name="csrf_token"') == 1
        assert re.search(r'<input type="hidden" name="csrf_token" value="[^"]+"', form)
        if '/delete"' in form or '/delete?' in form:
            assert "confirm('确认" in form



@pytest.mark.parametrize("method,path,payload,code", [
    ("GET", "/api/unknown", None, 404), ("POST", "/api/health", {}, 405),
    ("GET", "/api/dramas/not-a-number", None, 404), ("POST", "/api/schedules", {"drama_id": "abc"}, 400),
    ("POST", "/api/schedules", {"drama_id": 1.5}, 400), ("POST", "/api/studios", ["坏数据"], 400),
    ("PATCH", "/api/dramas/1", {"title": 7}, 400), ("GET", "/api/dramas?per_page=abc", None, 400),
    ("GET", "/api/dramas?studio_id=abc", None, 400), ("GET", "/api/schedules?drama_id=abc", None, 400),
    ("GET", "/api/dramas/9999999999999999999999999", None, 400),
    ("GET", "/api/dramas?blocked=maybe", None, 400), ("GET", "/api/dramas?tier=未知", None, 400),
])
def test_api_errors_are_json(client, method, path, payload, code):
    response = client.open(path, method=method, json=payload)
    assert response.status_code == code and response.is_json
    assert response.json["ok"] is False and response.json["error"]


def test_api_invalid_json_and_internal_error_do_not_expose_details(app, client):
    bad = client.post("/api/schedules", data="{", content_type="application/json")
    assert bad.status_code == 400 and bad.json["ok"] is False
    with app.app_context(), db.engine.begin() as conn:
        conn.exec_driver_sql("CREATE TRIGGER reject_write BEFORE UPDATE ON dramas "
                             "BEGIN SELECT RAISE(ABORT, '内部详情'); END")
    failure = client.patch("/api/dramas/1", json={"title": "事务失败"})
    assert failure.status_code == 500 and failure.json["ok"] is False
    assert "内部详情" not in failure.text
    assert "凤诏无声" in client.get("/api/dramas/1").json["data"]["title"]


def test_audit_history_survives_drama_deletion(client):
    assert client.get("/api/audit-logs").json["total"] == 28
    payload = {"drama_code": "HG-AUDIT-66", "title": "借来的光", "genre": "甜宠", "channel": "女频",
               "episodes": 72, "stage": "筹备立项", "start_date": "2026-12-23", "budget_planned": 98,
               "studio_id": 1}
    did = client.post("/api/dramas", json=payload).json["data"]["id"]
    url = f"/api/dramas/{did}"
    client.patch(url, json={"title": "冬日暖阳"})
    client.put(f"/api/compliance/{did}", json={"reviewer": "何审片", "ai_proof_console": 1})
    logs = client.get(f"/api/audit-logs?drama_id={did}").json["data"]
    assert [(e["entity_type"], e["action"]) for e in logs] == [
        ("compliance", "update"), ("drama", "update"), ("drama", "create")]
    assert logs[0]["actor"] == "何审片" and "操作台" in logs[0]["summary"]
    assert "借来的光 → 冬日暖阳" in logs[1]["summary"]
    assert client.delete(url).status_code == 200
    rows = client.get("/api/audit-logs?q=HG-AUDIT-66").json["data"]
    assert len(rows) == 4 and rows[0]["action"] == "delete"
    assert all(r["drama_id"] is None for r in rows)
    assert rows[0]["drama_title"] == "冬日暖阳" and rows[-1]["drama_title"] == "借来的光"


def test_budget_crossing_only_logs_new_escalations(client):
    url = "/api/dramas/1/budget-entries"
    data = {"category": "主演片酬", "actual_amount": 6.04, "spent_date": "2026-12-22", "handler": "黄财务"}
    first = client.post(url, json=data).json["data"]
    second = client.post(url, json=data).json["data"]
    audit = "/api/audit-logs?drama_id=1"
    event, = client.get(audit + "&action=tier_escalated").json["data"]
    assert "100.00" in event["summary"] and "高优先级" in event["summary"]
    for item in (first, second):
        assert client.delete(f"/api/budget-entries/{item['id']}").status_code == 200
    changes = client.get(audit + "&entity_type=budget").json["data"]
    assert [e["action"] for e in changes] == ["delete", "delete", "create", "create"]
    assert "93.96" in changes[0]["summary"]


def test_rejected_audit_rolls_back_business_and_aggregate(app, client):
    with app.app_context(), db.engine.begin() as conn:
        conn.exec_driver_sql("CREATE TRIGGER reject_log BEFORE INSERT ON audit_logs "
                             "BEGIN SELECT RAISE(ABORT, '禁止写入审计'); END")
    before = client.get("/api/dramas/1").json
    assert client.delete("/api/revenue-entries/1").status_code == 500
    assert client.delete("/api/dramas/1").status_code == 500
    assert client.get("/api/dramas/1").json == before


def test_studio_and_schedule_audits(client):
    studio = {"name": "一片云", "producer": "张洋", "lead_director": "刘宇", "city": "杭州", "contact": "制片组"}
    sid = client.post("/api/studios", json=studio).json["data"]["id"]
    assert client.put(f"/api/studios/{sid}", json={**studio, "tier": "S"}).status_code == 200
    assert client.delete(f"/api/studios/{sid}").status_code == 200
    rows = client.get("/api/audit-logs?entity_type=studio").json["data"]
    assert [e["action"] for e in rows] == ["delete", "update", "create"]
    assert "A → S" in rows[1]["summary"]
    item = client.post("/api/schedules", json={"drama_id": 28, "shoot_day": 5, "shoot_date": "2027-01-09",
                       "scene_range": "41-55场", "location": "棚内", "lead_crew": "孙统筹"}).json["data"]
    url = f"/api/schedules/{item['id']}"
    client.patch(url, json={"status": "延期"})
    client.delete(url)
    rows = client.get("/api/audit-logs?entity_type=schedule&drama_id=28").json["data"]
    assert [e["action"] for e in rows] == ["delete", "status_change", "create"]
    assert "待拍摄 → 延期" in rows[1]["summary"]


def test_seventh_chart_tracks_receipts_and_filtered_cumulative_rate(client):
    def chart():
        return client.get("/api/analytics/overview?stage=筹备立项").json["data"]["revenue_cashflow"]

    def payment(month, amount, status):
        return client.post("/api/dramas/28/revenue-entries", json={
            "settlement_month": month, "channel_type": "阶梯激励", "amount": amount,
            "settled_date": "2027-02-10", "handler": "白会计", "status": status,
        }).json["data"]["id"]

    before = chart()
    assert before["months"] == []
    later = payment("2027-02", 75, "对账中")
    earlier = payment("2027-01", 25, "已到账")
    data = chart()
    assert data["months"] == ["2027-01", "2027-02"]
    assert data["channels"]["阶梯激励"] == [25, 75]
    assert data["channels"]["保底买断"] == [0, 0]
    assert data["received"] == [25, 0] and data["reconciling"] == [0, 75]
    assert data["cumulative_collection_rate"] == [100, 25]
    assert client.patch(f"/api/revenue-entries/{later}", json={"status": "已到账"}).status_code == 200
    assert chart()["cumulative_collection_rate"] == [100, 100]
    for eid in (later, earlier):
        assert client.delete(f"/api/revenue-entries/{eid}").status_code == 200
    assert chart() == before
    logs = client.get("/api/audit-logs?drama_id=28&entity_type=revenue").json["data"]
    assert [r["action"] for r in logs] == ["delete", "delete", "status_change", "create", "create"]
    assert "对账中 → 已到账" in logs[2]["summary"]


def test_readiness_summary_and_reconciled_cashflow(client):
    data = client.get("/api/analytics/overview").json["data"]
    summary = data["readiness_summary"]
    assert summary["duration_compliant"] == 26
    assert summary["ai_count"] == 4 and summary["ai_proof_complete"] == 2
    assert summary["ready_count"] == 23 and summary["ready_rate"] == 82.1
    chart = data["revenue_cashflow"]
    assert set(chart["channels"]) == {"IAA广告分账", "保底买断", "阶梯激励", "版权二轮"}
    assert round(sum(map(sum, chart["channels"].values())), 2) == 4528.70
    assert round(sum(chart["received"]), 2) == 4161.25
    assert round(sum(chart["reconciling"]), 2) == 367.45
    assert chart["cumulative_collection_rate"][-1] == round(4161.25 / 4528.70 * 100, 2)
    narrowed = client.get("/api/analytics/overview?stage=后期剪辑").json["data"]
    assert narrowed["readiness_summary"]["ready_rate"] == 0
    assert narrowed["revenue_cashflow"]["months"] == []
    assert client.patch("/api/dramas/23", json={"min_episode_seconds": 60}).status_code == 200
    assert client.get("/api/analytics/overview?stage=后期剪辑").json["data"]["readiness_summary"]["ready_rate"] == 50



def csv_rows(client, path):
    result = client.get("/api/" + path)
    assert result.status_code == 200 and result.mimetype == "text/csv"
    assert result.data.startswith(b"\xef\xbb\xbf")
    return list(csv.DictReader(io.StringIO(result.data.decode("utf-8-sig"))))


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", "\t", "\r"])
def test_export_formula_escaping_for_all_three_tables(client, app, prefix):
    value = prefix + '公式,"原文"'
    with app.app_context(), db.engine.begin() as conn:
        conn.exec_driver_sql("UPDATE dramas SET title=? WHERE id=1", (value,))
        conn.exec_driver_sql("UPDATE compliance_audits SET review_notes=? WHERE drama_id=1", (value,))
        conn.exec_driver_sql("UPDATE revenue_entries SET voucher_note=? WHERE drama_id=1", (value,))
    drama, = csv_rows(client, "dramas/export.csv?q=HG-2026-01")
    audit, = csv_rows(client, "compliance/export.csv?q=HG-2026-01")
    revenues = csv_rows(client, "revenues/export.csv?drama_id=1")
    assert drama["短剧名称"] == audit["审查意见"] == "'" + value
    assert len(revenues) == 4 and all(r["凭证备注"] == "'" + value for r in revenues)


def test_exports_include_readiness_and_match_filters(client):
    rows = csv_rows(client, "dramas/export.csv?ai_only=1&blocked=1&sort=code_asc&page=2&per_page=1")
    assert [r["剧目编号"] for r in rows] == ["HG-2026-20", "HG-2026-21"]
    assert rows[0]["单集最短时长(秒)"] == "75" and rows[0]["AI内容"] == "是"
    assert rows[0]["提审就绪"] == "否" and rows[0]["审核状态"] == "平台初审"
    assert rows[0]["已到账(万)"] == "27.07" and rows[0]["对账中(万)"] == "31.13"
    assert rows[0]["回款率(%)"] == "46.51"
    assert rows[0]["当前监管层级"] == "三类-平台自审" and rows[0]["越线提级"] == "否"
    audit, = csv_rows(client, "compliance/export.csv?warning=1")
    assert audit["剧目编号"] == "HG-2026-09" and "复审" in audit["提审阻断原因"]
    revenue, = csv_rows(client, "revenues/export.csv?drama_id=19&status=对账中")
    assert revenue["剧目编号"] == "HG-2026-19" and revenue["金额(万)"] == "124.88"
    assert len(csv_rows(client, "revenues/export.csv")) == 66
    assert len(csv_rows(client, "compliance/export.csv")) == 28



def test_new_escalation_requires_a_new_review_of_approved_drama(client):
    source = client.get("/api/dramas/1").json["data"]
    assert source["submission_ready"] and source["compliance"]["audit_status"] == "审定通过"
    budget = {"category": "宣发投流素材", "actual_amount": 6.04, "spent_date": "2026-12-23", "handler": "张会计"}
    cost_url = "/api/dramas/1/budget-entries"
    created = client.post(cost_url, json=budget).json
    assert created["drama_metrics"]["current_tier"] == "二类-省局审核"
    assert not created["drama_metrics"]["submission_ready"]
    query = "/api/dramas?q=HG-2026-01&blocked=1"
    assert client.get(query).json["total"] == 1
    assert not client.put("/api/compliance/1", json={"reviewer": "李编审"}).json["data"]["submission_ready"]
    assert client.put("/api/compliance/1", json={"audit_status": "审定通过"}).json["data"]["submission_ready"]
    assert client.get(query).json["total"] == 0
    higher = client.post(cost_url, json={**budget, "actual_amount": 200}).json
    assert not higher["drama_metrics"]["submission_ready"]
    assert higher["drama_metrics"]["current_tier"] == "一类-重点提级"


def test_missing_compliance_cannot_be_approved_by_a_title_edit(app, client):
    with app.app_context(), db.engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM compliance_audits WHERE drama_id=1")
    result = client.patch("/api/dramas/1", json={"title": "修订片名"}).json["data"]
    assert not result["submission_ready"]
    assert client.get("/api/dramas?q=HG-2026-01&blocked=1").json["total"] == 1



def test_each_drama_matches_original_financial_ledger(client):
    """升级前逐剧核对的基线，依次为编号、核定预算、分账、实支、已到账、对账中（万元）。"""
    rows = client.get("/api/dramas?sort=code_asc").json["data"]
    assert [(r["id"], r["budget_planned"], r["revenue_actual"], r["actual_cost"],
             r["revenue_received"], r["revenue_reconciling"]) for r in rows] == [
        (1, 88.00, 368.50, 93.96, 368.50, 0.00),
        (2, 54.00, 274.00, 50.21, 274.00, 0.00),
        (3, 46.00, 196.40, 43.41, 196.40, 0.00),
        (4, 62.00, 241.80, 60.67, 241.80, 0.00),
        (5, 74.00, 305.20, 83.63, 305.20, 0.00),
        (6, 52.00, 118.60, 52.66, 118.60, 0.00),
        (7, 58.00, 342.00, 55.09, 342.00, 0.00),
        (8, 68.00, 61.50, 81.63, 61.50, 0.00),
        (9, 95.00, 412.60, 101.69, 412.60, 0.00),
        (10, 48.00, 218.50, 43.68, 218.50, 0.00),
        (11, 72.00, 206.40, 79.15, 206.40, 0.00),
        (12, 45.00, 44.20, 50.87, 44.20, 0.00),
        (13, 82.00, 298.00, 82.50, 298.00, 0.00),
        (14, 49.00, 224.60, 46.07, 177.92, 46.68),
        (15, 60.00, 212.00, 57.13, 212.00, 0.00),
        (16, 76.00, 246.80, 84.34, 187.62, 59.18),
        (17, 46.00, 189.40, 42.32, 102.26, 87.14),
        (18, 55.00, 168.00, 53.54, 168.00, 0.00),
        (19, 64.00, 238.50, 62.08, 113.62, 124.88),
        (20, 66.00, 58.20, 65.25, 27.07, 31.13),
        (21, 79.00, 64.00, 90.16, 64.00, 0.00),
        (22, 42.00, 39.50, 39.90, 21.06, 18.44),
        (23, 70.00, 0.00, 62.85, 0.00, 0.00),
        (24, 56.00, 0.00, 46.15, 0.00, 0.00),
        (25, 92.00, 0.00, 64.81, 0.00, 0.00),
        (26, 50.00, 0.00, 31.00, 0.00, 0.00),
        (27, 58.00, 0.00, 32.87, 0.00, 0.00),
        (28, 44.00, 0.00, 10.56, 0.00, 0.00),
    ]
    assert round(sum(d["actual_cost"] for d in rows), 2) == 1668.18
    assert round(sum(d["budget_planned"] for d in rows), 2) == 1751.00



def test_income_multiple_uses_the_displayed_precision_to_break_ties(client):
    # 两个回报倍数在 Python 保留两位后都是 2.12，按分账额降序打破平局。
    for suffix, budget, revenue in [("01", 20, 42.50), ("02", 50, 106.20)]:
        response = client.post("/api/dramas", json={
            "drama_code": f"HG-ROUND-{suffix}", "title": "回报排序", "genre": "年代轻喜", "channel": "全龄",
            "episodes": 80, "stage": "投流测试", "start_date": "2026-11-22", "studio_id": 2,
            "budget_planned": budget, "revenue_actual": revenue,
        })
        assert response.json["data"]["net_roi"] == 2.12
    rows = client.get("/api/dramas?q=HG-ROUND-&sort=roi_desc").json["data"]
    assert [r["revenue_actual"] for r in rows] == [106.20, 42.50]


def test_database_rebuild_failure_keeps_previous_data(tmp_path):
    import sqlite3
    from contextlib import closing

    path = tmp_path / "保留原数据.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("CREATE TABLE dramas (title TEXT); INSERT INTO dramas VALUES ('原片单'); "
                           "CREATE VIEW studios AS SELECT 1;")
        with pytest.raises(sqlite3.OperationalError):
            init_sqlite_database(path)
        assert conn.execute("SELECT title FROM dramas").fetchone() == ("原片单",)



@pytest.mark.parametrize("query,count", [("blocked=1", 5), ("ai_only=1", 4), ("blocked=1&ai_only=1", 2)])
def test_compliance_readiness_filters_and_global_summary(client, query, count):
    payload = client.get("/api/compliance?" + query).json
    assert payload["total"] == len(payload["data"]) == count
    assert {"blocked": 5, "ready": 23, "ready_rate": 82.1, "duration_failed": 2,
            "ai_count": 4, "ai_missing_proof": 2}.items() <= payload["summary"].items()
    assert len(payload["blocked_alerts"]) == 5
    assert all(not row["submission_ready"] for row in payload["blocked_alerts"])
    if "blocked" in query:
        assert all(not row["submission_ready"] for row in payload["data"])
    if "ai_only" in query:
        assert all(row["has_ai_content"] for row in payload["data"])
    html = client.get("/compliance?" + query).text
    # 全库提级预警也有独立审核入口，筛选只作用于台账。
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    assert body.count("data-update-url=") == count
    assert all(f'/compliance/{row["drama_id"]}/update' in body for row in payload["data"])
    assert {r["剧目编号"] for r in csv_rows(client, "compliance/export.csv?" + query)} == {
        r["drama_code"] for r in payload["data"]
    }


def test_compliance_dialog_preserves_allowed_filters_after_submit(client):
    response = client.post("/compliance/20/update?ai_only=1&blocked=1&q=破局者&unsafe=1", data={
        "filing_code": "补件-020", "reviewer": "许复核", "audit_status": "平台初审",
        "ai_proof_ref": "复核-020", "ai_proof_clips": "1",
    })
    assert response.status_code == 302
    target = urlsplit(response.location)
    assert target.path == "/compliance"
    assert parse_qs(target.query) == {"ai_only": ["1"], "blocked": ["1"], "q": ["破局者"]}
    assert "许复核" in client.get(response.location).text
    assert client.get("/api/compliance?q=破局者").json["data"][0]["ai_proof_ref"] == "复核-020"


def test_compliance_chart_drills_down_to_matching_studio(client):
    studios = client.get("/api/analytics/overview").json["data"]["compliance_distribution"]["studios"]
    assert len(studios) == 10
    for studio in studios:
        result = client.get("/api/dramas", query_string={"studio_id": studio["studio_id"]}).json
        assert result["total"] == studio["count"]
        assert all(r["studio_name"] == studio["name"] for r in result["data"])


def test_compliance_dialog_clears_ai_block_without_changing_other_checks(client):
    target = "/compliance/20/update?blocked=1&ai_only=1"
    row, = client.get("/api/compliance?q=HG-2026-20").json["data"]
    assert not row["submission_ready"]
    data = {key: value for key, value in row.items() if key in ("audit_status", "filing_code", "reviewer")}
    data.update({key: "1" for key, value in row.items() if key.startswith("check_") and value})
    data.update(ai_proof_console="1", ai_proof_assets="1", ai_proof_prompts="1",
                ai_proof_clips="1", ai_proof_ref="制片归档-020")
    response = client.post(target, data=data, follow_redirects=True)
    assert response.status_code == 200
    assert '/compliance/20/update' not in response.text and '/compliance/21/update' in response.text
    summary = client.get("/api/compliance").json["summary"]
    assert (summary["ready"], summary["blocked"], summary["ai_missing_proof"]) == (24, 4, 1)
    assert "制片归档-020" in client.get("/dramas/20").text
    assert client.get("/api/analytics/overview").json["data"]["readiness_summary"]["ready_count"] == 24

