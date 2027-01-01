"""T2 阶段一：按实际入口检验业务结果、审计记录和导出数据。"""

from io import BytesIO
from zipfile import ZipFile

import pytest


def project(**changes):
    return dict({
        "drama_code": "HG-T2", "title": "复核短剧", "genre": "甜宠", "channel": "女频",
        "episodes": 60, "stage": "后期剪辑", "start_date": "2026-12-01",
        "min_episode_seconds": 59, "budget_planned": 100, "studio_id": 1,
    }, **changes)


@pytest.mark.parametrize("stage", ["投流测试", "红果热播", "已收官"])
def test_stage_gate_across_writes(client, stage):
    payload = project(stage=stage)
    rejected = client.post("/api/dramas", json=payload)
    assert rejected.status_code == 400 and rejected.json["field"] == "stage"
    assert client.post("/dramas/new", data=payload).status_code == 400
    assert client.get("/api/dramas?q=HG-T2").json["total"] == 0
    created = client.post("/api/dramas", json=project()).json["data"]
    path = f"/dramas/{created['id']}"
    url = "/api" + path
    for res in (
        client.patch(url, json={"title": "不可保存", "stage": stage}),
        client.put(url, json=payload),
        client.patch(url + "/stage", json={"stage": stage}),
        client.post(path + "/edit", data=payload),
    ):
        assert res.status_code == 400
        if res.is_json:
            assert res.json["field"] == "stage"
    assert client.get(url).json["data"] == created
    assert client.get("/api/audit-logs?q=HG-T2").json["total"] == 1
    ready = client.patch(url, json={"stage": stage, "min_episode_seconds": 60})
    assert ready.status_code == 200 and ready.json["data"]["submission_ready"]


@pytest.mark.parametrize("fields", [
    {"min_episode_seconds": 59}, {"has_ai_content": True},
    {"genre": "古装权谋", "custom_budget": 98},
])
def test_blocked_import_rolls_back_studio_and_audit(client, fields):
    payload = dict(title="直通复核", stage="红果热播", producer_hint="补录专用厂牌",
                   create_studio_from_hint=True, **fields)
    result = client.post("/api/hongguo/import", json=payload)
    assert result.status_code == 400 and result.json["field"] == "stage"
    assert client.get("/api/audit-logs").json["total"] == 28
    assert len(client.get("/api/studios").json["data"]) == 10
    assert client.get("/api/dramas").json["total"] == 28
    payload["stage"] = "后期剪辑"
    assert client.post("/api/hongguo/import", json=payload).status_code == 201


def test_historical_backfill_and_legacy_edits(client):
    path = "/api/dramas/historical-backfill"
    reason = "迁移旧平台存量记录"
    for value in ("", "   ", "不 满 六 字", None):
        res = client.post(path, json=project(stage="投流测试", backfill_reason=value))
        assert res.status_code == 400 and res.json["field"] == "backfill_reason"
    payload = project(stage="投流测试", backfill_reason=reason, actor="冒名")
    assert client.post("/api/dramas", json=payload).status_code == 400
    created = client.post(path, json=payload)
    assert created.status_code == 201
    drama = created.json["data"]
    assert drama["stage"] == "投流测试" and not drama["submission_ready"]
    url = f"/api/dramas/{drama['id']}"
    assert client.patch(url, json={"title": "原阶段订正"}).status_code == 200
    assert client.patch(url, json={"stage": "红果热播"}).status_code == 400
    update = {"stage": "已收官", "backfill_reason": reason}
    assert client.post(url + "/historical-backfill", json=update).status_code == 200
    logs = client.get("/api/audit-logs?q=" + reason).json["data"]
    assert len(logs) == 2
    assert all(r["actor"] == "总制片" and "历史补录" in r["summary"] for r in logs)
    assert "投流测试 → 已收官" in logs[0]["summary"]
    assert client.patch("/api/dramas/9", json={"title": "历史阻断样本"}).status_code == 200


@pytest.mark.parametrize("role", ["finance", "viewer", "compliance"])
def test_backfill_forbidden_is_audited(client, role):
    client.post("/api/auth/role", json={"role": role})
    for prefix in ("/api", ""):
        for target in ("/dramas", "/dramas/1"):
            res = client.post(prefix + target + "/historical-backfill", json={})
            assert res.status_code == 403
    assert client.get("/api/audit-logs?q=historical-backfill").json["total"] == 4


def test_return_metrics_distinguish_single_mean_and_portfolio(client):
    d = client.get("/api/dramas/1").json["data"]
    assert d["net_roi"] == d["revenue_multiple"] == 3.92
    assert d["true_roi_pct"] == 292.2
    data = client.get("/api/analytics/overview").json["data"]
    for summary in (data["summary"], data["intelligence"], client.get("/api/revenues").json["global_summary"]):
        assert summary["monetized_count"] == 22
        assert summary["avg_roi"] == summary["avg_revenue_multiple"] == 3.29
        assert summary["avg_true_roi_pct"] == 229.3
        assert summary["portfolio_roi"] == summary["portfolio_revenue_multiple"] == 2.71
        assert summary["portfolio_true_roi_pct"] == 171.5
    empty = client.post("/api/dramas", json=project()).json["data"]
    assert empty["revenue_multiple"] == 0 and empty["true_roi_pct"] is None
    url = f"/api/dramas/{empty['id']}"
    cost = client.post(url + "/budget-entries", json={
        "category": "主演片酬", "actual_amount": 20, "spent_date": "2026-12-01", "handler": "复核",
    }).json["drama_metrics"]
    assert cost["true_roi_pct"] == -100 and cost["revenue_multiple"] == 0
    paid = client.patch(url, json={"revenue_actual": 42.5}).json["data"]
    assert paid["revenue_multiple"] == 2.12 and paid["true_roi_pct"] == 112.5


def test_estimate_and_exports_use_two_units(client):
    estimate = client.post("/api/hongguo/estimate", json={"title": "估算样本", "stage": "开机拍摄"}).json["data"]
    assert estimate["summary"]["true_roi_pct"] == -100.0
    assert estimate["summary"]["revenue_multiple"] == estimate["summary"]["net_roi"] == 0
    assert estimate["benchmark"]["avg_true_roi_pct"] is not None
    csv = client.get("/api/dramas/export.csv").data.decode("utf-8-sig")
    md = client.get("/api/analytics/report.md").get_data(as_text=True)
    with ZipFile(BytesIO(client.get("/api/export/workbook.xlsx").data)) as wb:
        overview = wb.read("xl/worksheets/sheet1.xml").decode()
        ledger = wb.read("xl/worksheets/sheet2.xml").decode()
    for report in (csv, md, overview, ledger):
        assert "分账收入倍数" in report and "净投资回报率" in report
        assert "净 ROI" not in report and "净ROI" not in report
    for summary in (overview, md):
        assert "171.5" in summary and "229.3" in summary


def financial_flow(client, did):
    flow = client.get(f"/api/analytics/drama/{did}/financial-flow").json["data"]["flow"]
    d = client.get(f"/api/dramas/{did}").json["data"]
    assert flow["net_profit"] == d["net_profit"]
    links = flow["sankey"]["links"]
    for node in flow["sankey"]["nodes"]:
        incoming = sum(e["value"] for e in links if e["target"] == node["name"])
        outgoing = sum(e["value"] for e in links if e["source"] == node["name"])
        if incoming and outgoing:
            assert round(incoming, 2) == round(outgoing, 2)
    wf = flow["waterfall"]
    if flow["has_cashflow"]:
        assert wf["ends"][-1] == wf["ends"][-2] == wf["values"][-1] == d["net_profit"]
        assert wf["starts"] == wf["bases"]
    return flow


def test_flow_empty_estimate_actual_and_signed_intervals(client):
    did = client.post("/api/dramas", json=project()).json["data"]["id"]
    url = f"/api/dramas/{did}"
    empty = financial_flow(client, did)
    assert empty["total_cost"] == empty["total_revenue"] == empty["net_profit"] == 0.0
    assert empty["planned_budget"] == 100 and empty["cost_basis_mode"] == "empty"
    assert not empty["has_cashflow"] and not any(empty["waterfall"].values())
    assert empty["sankey"] == {"nodes": [], "links": []}
    client.patch(url, json={"revenue_actual": 115})
    est = financial_flow(client, did)
    assert est["cost_basis_mode"] == "estimated_budget" and est["net_profit"] == 15
    assert est["received_revenue"] == est["reconciling_revenue"] == 0
    assert [n["name"] for n in est["sankey"]["nodes"] if n["kind"] == "cost"] == [
        "核定预算（估算成本，待补实支凭证）"]
    client.patch(url, json={"revenue_actual": 0})
    for cat in ("主演片酬", "服化道置景"):
        client.post(url + "/budget-entries", json={
            "category": cat, "actual_amount": 30, "spent_date": "2026-12-01", "handler": "复核"})
    spent = financial_flow(client, did)
    assert spent["cost_basis_mode"] == "actual" and spent["net_profit"] == -60
    for status in ("对账中", "已到账"):
        client.post(url + "/revenue-entries", json={
            "settlement_month": "2026-12", "channel_type": "保底买断", "amount": 20,
            "settled_date": "2026-12-29", "handler": "复核", "status": status})
    loss = financial_flow(client, did)
    assert loss["net_profit"] == -20 and loss["received_revenue"] == loss["reconciling_revenue"] == 20
    assert "对账中" in str(loss["sankey"])
    first = financial_flow(client, 1)["waterfall"]
    assert first["starts"] == [0, -93.96, -24.26, 172.4, 236.92, 0]
    assert first["ends"] == [-93.96, -24.26, 172.4, 236.92, 274.54, 274.54]


def test_sandbox_low_conversion_keeps_linear_and_monte_carlo_aligned(client):
    payload = dict(base_heat=5000, base_revenue=5, base_cost=30, base_budget=30, target_heat=10000)
    sandbox = client.post("/api/analytics/sandbox", json=payload).json["data"]
    m = sandbox["metrics"]
    assert m["breakeven_heat"] == 30000 and m["sim_profit"] == -20
    assert m["breakeven_exceeds_slider"] and m["slider_max_heat"] == 15000
    assert "保本热度 30,000W 超出当前滑块上限 15,000W" in sandbox["advice"]
    assert "尚差 0W" not in sandbox["advice"]
    assert m["sim_revenue_multiple"] == m["sim_roi"] == 0.33 and m["sim_true_roi_pct"] == -66.7
    assert 0.28 < sandbox["monte_carlo"]["mean_roi"] < 0.38
    assert sandbox["monte_carlo"]["loss_prob_pct"] > 95
    for model in ("mg_split", "paid_ads"):
        payload.update(base_revenue=0.01, business_model=model)
        result = client.post("/api/analytics/sandbox", json=payload).json["data"]
        line = result["metrics"]["breakeven_heat"]
        assert line > 40000
        i = result["series"]["heat_axis"].index(line)
        assert result["series"]["profit_curve"][i] == 0


@pytest.mark.parametrize("alias,genre", [
    ("古装", "古装权谋"), ("都市", "都市逆袭"), ("年代", "年代轻喜"),
    ("职场", "职场现实"), ("悬疑", "悬疑反转"), ("甜宠", "甜宠"),
])
def test_advisor_scoped_sample(client, alias, genre):
    def ask(q):
        return client.post("/api/advisor/ask", json={"question": q}).json["data"]

    ans = ask(alias + "赛道最优预算甜点带是多少？")
    assert genre in ans["headline"] and "最优" not in ans["headline"]
    assert ans["bullets"] == ask(genre + "赛道")["bullets"]
    assert all(genre in card["meta"] for card in ans["cards"])
    assert "分账收入倍数前 50%" in ans["answer"] and "净投资回报率" in ans["answer"]
    if genre == "古装权谋":
        assert "4 部已变现样本" in ans["answer"] and "93.96–101.69" in ans["answer"]
        assert ans["metrics"]["monetized_count"] == 4
        assert "古装权谋" in ask("都市与古装权谋赛道预算")["headline"]


def test_openapi_both_views_match_registered_methods(client, app):
    spec = client.get("/api/openapi.json").json
    actual = {(rule.rule, m.lower()) for rule in app.url_map.iter_rules()
              if rule.endpoint.startswith("api.") for m in rule.methods - {"HEAD", "OPTIONS"}}
    catalog = [(r["path"], m.lower()) for r in spec["endpoints"] for m in r["methods"]]
    assert actual == set(catalog) == {(p, m) for p, ops in spec["paths"].items() for m in ops}
    assert len(catalog) == len(actual) == spec["total_operations"]
    assert "/api/docs" not in spec["paths"]


@pytest.mark.parametrize("memory", [False, True])
def test_reset_atomic_even_if_final_audit_fails(client, memory, tmp_path, monkeypatch):
    from src.app import create_app
    from src.config import TestingConfig
    from src.services import seed_service

    if memory:
        client = create_app(TestingConfig).test_client()
        assert client.post("/api/demo/reset", json={"confirm": "RESET"}).status_code == 200
    created = client.post("/api/dramas", json=project()).json["data"]
    url = f"/api/dramas/{created['id']}"
    bad = tmp_path / "fault.sql"
    seed = seed_service.SEED_SQL_PATH.read_text("utf-8")
    for fault in (
        "INSERT INTO missing_table VALUES (1);",
        "CREATE TRIGGER fail_reset BEFORE INSERT ON audit_logs BEGIN SELECT RAISE(ABORT, 'fail'); END;",
    ):
        bad.write_text(seed + "\n" + fault, "utf-8")
        with monkeypatch.context() as patch:
            patch.setattr(seed_service, "SEED_SQL_PATH", bad)
            res = client.post("/api/demo/reset", json={"confirm": "RESET"})
        assert res.status_code == 500
        assert client.get(url).json["data"] == created
        assert client.get("/api/audit-logs?q=HG-T2").json["total"] == 1
    reset = client.post("/api/demo/reset", json={"confirm": "RESET"}).json["data"]
    assert (reset["seed_row_count"], reset["audit_row_added"], reset["total_row_count"]) == (418, 1, 419)
    assert "无损" not in reset["message"] and "已清空" in reset["message"]
    assert client.get(url).status_code == 404
    assert client.get("/api/audit-logs").json["total"] == 29


def test_board_and_archive_are_complete_beyond_old_limits(client, app):
    import json
    from datetime import date
    from src.extensions import db
    from src.models import AuditLog, Drama

    with app.app_context():
        db.session.add_all(Drama(**project(drama_code=f"HG-LARGE-{i}", start_date=date(2026, 12, 1)))
                           for i in range(73))
        db.session.add_all(AuditLog(drama_id=1, entity_type="drama", action="update",
                                   actor="测试", summary=f"记录 {i}") for i in range(273))
        db.session.commit()
    board = client.get("/dramas?view=board").text
    assert board.count('class="kanban-card"') == 101 and "HG-LARGE-72" in board
    for query in ("", "?genre=古装权谋"):
        with ZipFile(BytesIO(client.get("/api/export/audit-pack.zip" + query).data)) as z:
            data = json.loads(z.read(next(n for n in z.namelist() if n.endswith(".json"))))
            manifest = z.read("00_MANIFEST_校验清单.txt").decode()
        assert data["total_count"] == data["exported_count"] == data["count"] == len(data["items"])
        assert data["truncated"] is False and str(data["count"]) in manifest
        if query:
            assert {r["drama_id"] for r in data["items"]} == {1, 9, 13, 21, 25}
        else:
            assert data["count"] == 301 and len({r["id"] for r in data["items"]}) == 301


def test_launcher_checks_custom_port_and_preserves_existing_database(tmp_path):
    import os
    import shutil
    import socket
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    shutil.copytree(root / "src", tmp_path / "src", ignore=shutil.ignore_patterns("static", "__pycache__"))
    (tmp_path / "data").mkdir()
    for name in ("seed_data.sql", "schema.sql"):
        shutil.copyfile(root / "data" / name, tmp_path / "data" / name)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "HOST", "PORT")}
    (tmp_path / ".env").write_text(f"HOST=127.0.0.1\nPORT={port}\n", "utf-8")

    def launch():
        return subprocess.run([sys.executable, "-X", "utf8", "-B", "-m", "src.launcher", "--check"],
                              cwd=tmp_path, env=env, capture_output=True, timeout=20, encoding="utf-8")

    first = launch()
    assert first.returncode == 0, first.stderr
    assert f"http://127.0.0.1:{port}" in first.stdout
    database = tmp_path / "data/frameledger.db"
    original = database.read_bytes()
    (tmp_path / "data/seed_data.sql").write_text("INVALID SQL;", "utf-8")
    assert launch().returncode == 0 and database.read_bytes() == original
    (tmp_path / ".env").write_text("PORT=65536\n", "utf-8")
    assert launch().returncode != 0


def test_pages_display_percentage_or_dash_without_relabeling_multiples(client):
    created = client.post("/api/dramas", json=project()).json["data"]
    url = f"/dramas/{created['id']}"
    assert "净投资回报率 ROI —" in client.get(url).text
    client.post("/api" + url + "/budget-entries", json={
        "category": "剧本版权", "actual_amount": 20, "spent_date": "2026-12-01", "handler": "复核"})
    assert "净投资回报率 ROI -100.0%" in client.get(url).text
    for path in ("/", "/dramas", "/dramas/1", "/analytics", "/revenues", "/studios",
                 "/compare?ids=1,7", "/discover"):
        body = client.get(path).text
        assert "分账收入倍数" in body and "净 ROI" not in body


def test_gate_checks_new_fields_audit_and_same_request_escalation(client):
    created = client.post("/api/dramas", json=project(min_episode_seconds=60, budget_planned=120)).json["data"]
    did = created["id"]
    url = f"/api/dramas/{did}"
    compliance = f"/api/compliance/{did}"
    stage = {"stage": "投流测试"}
    for change in ({"min_episode_seconds": 59}, {"has_ai_content": True}):
        assert client.patch(url, json={**stage, **change}).status_code == 400
        assert client.get(url).json["data"] == created
    for change in ({"check_minor_safe": False}, {"check_minor_safe": True, "audit_status": "需整改"}):
        assert client.put(compliance, json=change).status_code == 200
        assert client.patch(url, json=stage).status_code == 400
    client.put(compliance, json={"audit_status": "审定通过"})
    client.post(url + "/budget-entries", json={
        "category": "主演片酬", "actual_amount": 110, "spent_date": "2026-12-01", "handler": "复核"})
    before = client.get("/api/audit-logs").json["total"]
    assert client.patch(url, json={**stage, "budget_planned": 99}).status_code == 400
    assert client.get(url).json["data"]["budget_planned"] == 120
    assert client.get("/api/audit-logs").json["total"] == before
    assert client.patch(url, json={"budget_planned": 99}).status_code == 200
    assert client.patch(url + "/stage", json=stage).status_code == 400
    assert client.put(compliance, json={"audit_status": "审定通过"}).status_code == 200
    assert client.patch(url + "/stage", json=stage).status_code == 200


def test_producer_backfill_form_requires_csrf(client, app):
    app.config["CSRF_ENABLED"] = True
    payload = project(stage="投流测试", backfill_reason="纸质排期迁移复核")
    path = "/dramas/historical-backfill"
    assert client.post(path, data=payload).status_code == 400
    client.get("/dramas/new")
    with client.session_transaction() as session:
        token = session["csrf_token"]
    created = client.post(path, data={**payload, "csrf_token": token})
    assert created.status_code == 302
    res = client.post(created.location + "/historical-backfill", data={
        "csrf_token": token, "stage": "红果热播", "backfill_reason": "纸质档案校正阶段"})
    assert res.status_code == 302
    assert client.get("/api" + created.location).json["data"]["stage"] == "红果热播"
