"""合规备案、动态监管层级和厂牌统计的联动回归测试。"""

import pytest
from sqlalchemy.exc import IntegrityError

from src.extensions import db
from src.models import AUDIT_CHECKS, AUDIT_STATUSES, ComplianceAudit, Drama, STAGE_CHOICES
from src.services.compliance_service import compute_regulatory_tier


PLATFORM = "三类-平台自审"
PROVINCE = "二类-省局审核"
PRIORITY = "一类-重点提级"


def project(**kwargs):
    return {
        "drama_code": "HG-AUDIT-01", "title": "镜头背后", "genre": "职场现实",
        "channel": "全龄", "episodes": 60, "stage": "筹备立项", "start_date": "2026-12-25",
        "budget_planned": 99.99, "studio_id": 1, **kwargs,
    }


def add_cost(client, drama_id, amount):
    resp = client.post(f"/api/dramas/{drama_id}/budget-entries", json={
        "category": "后期剪辑特效", "actual_amount": amount,
        "spent_date": "2026-12-25", "handler": "林会计",
    })
    assert resp.status_code == 201
    return resp.get_json()


def test_compliance_workbench_and_detail(client):
    page = client.get("/compliance")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "越线提级预警 · 1 部" in html
    assert "长夜未央：东宫密档 · 101.69 万" in html
    assert "64.3%" in html and "92.9%" in html
    detail = client.get("/dramas/9").get_data(as_text=True)
    assert all(stage in detail for stage in STAGE_CHOICES)
    assert 'aria-current="step">已收官' in detail
    assert "HG-FIL-2026-009" in detail and "同步顺延排期" in detail


def test_compliance_filters_and_update(client):
    initial = client.get("/api/compliance").get_json()
    assert initial["total"] == len({r["drama_id"] for r in initial["data"]}) == 28
    assert {r["audit_status"] for r in initial["data"]} == set(AUDIT_STATUSES)
    assert initial["summary"]["rectify"] == 2
    data = client.get("/api/compliance?warning=1&tier=二类-省局审核&status=省局复审").get_json()
    assert [row["drama_id"] for row in data["data"]] == [9]
    changes = {
        "filing_code": "HG-REV-009", "reviewer": "李审片", "audit_status": "需整改",
        "review_notes": "补齐投放素材", "check_anti_vulgar": 0, "check_elder_friendly": True,
        "check_minor_safe": 1, "check_no_addiction": False,
    }
    response = client.put("/api/compliance/9", json=changes)
    assert response.status_code == 200
    row = response.get_json()["data"]
    assert all(row[key] == value for key, value in changes.items())
    assert row["tier_escalation_warning"] is True
    result = client.get("/api/compliance?rectify=1&q=HG-REV-009").get_json()
    assert result["data"] == [row]
    assert result["summary"]["rectify"] == 3
    assert result["summary"]["all_checked"] == 25


def test_validation_rejects_bad_fields_atomically(client):
    url = "/api/compliance/1"
    before = client.get("/api/dramas/1").get_json()["data"]["compliance"]
    for field, value in [
        ("audit_status", "通过"), ("filing_code", " "), ("filing_code", "a" * 49),
        ("reviewer", "李" * 61), ("review_notes", []), ("check_minor_safe", 2),
        ("check_anti_vulgar", "maybe"), ("check_no_addiction", None), ("planned_tier", PRIORITY),
    ]:
        response = client.put(url, json={"filing_code": "新编号", field: value})
        assert response.status_code == 400 and response.get_json()["field"] == field
    assert client.put(url, json=[]).status_code == 400
    assert client.get("/api/compliance?tier=错误").status_code == 400
    assert client.put("/api/compliance/99999", json={"reviewer": "李"}).status_code == 404
    assert client.get("/api/dramas/1").get_json()["data"]["compliance"] == before


def test_cost_escalation_and_reversal(client):
    rows = client.get("/api/compliance").get_json()["data"]
    row = next(r for r in rows if r["planned_tier"] == PLATFORM and r["actual_cost"] < 100)
    assert row["tier_escalation_warning"] is False
    did = row["drama_id"]
    url = f"/api/dramas/{did}"
    entry = add_cost(client, did, round(100.01 - row["actual_cost"], 2))
    assert entry["drama_metrics"]["actual_cost"] == 100.01
    assert entry["drama_metrics"]["tier_escalation_warning"] is True
    audit = client.get(url).get_json()["data"]["compliance"]
    assert audit["planned_tier"] == PLATFORM and audit["current_tier"] == PROVINCE
    assert audit["tier_escalation_warning"] is True
    assert client.get("/api/compliance?warning=1").get_json()["total"] == 2
    chart = client.get("/api/analytics/overview").get_json()["data"]["compliance_distribution"]
    assert chart["distribution"]["越线提级"] == 2
    restored = client.delete(f"/api/budget-entries/{entry['data']['id']}").get_json()
    assert restored["drama_metrics"]["tier_escalation_warning"] is False
    assert client.get(url).get_json()["data"]["compliance"] == row


def test_default_creation_and_cascade(client, app):
    created = client.post("/api/dramas", json=project()).get_json()["data"]
    audit = created["compliance"]
    assert audit["filing_code"] == "待申领" and audit["audit_status"] == "待自检"
    assert all(audit[field] for field in AUDIT_CHECKS)
    assert client.delete(f"/api/dramas/{created['id']}").status_code == 200
    with app.app_context():
        assert db.session.get(ComplianceAudit, audit["id"]) is None
        assert ComplianceAudit.query.count() == Drama.query.count() == 28


def test_compliance_analytics_filtered_roi_and_status_sync(client):
    path = "/api/analytics/overview?genre=古装权谋"
    data = client.get(path).get_json()["data"]
    for key in ("budget_vs_actual", "monthly_trend", "cost_structure", "roi_scatter", "genre_radar"):
        assert data[key]
    charts = data["compliance_distribution"]
    assert sum(charts["status_counts"].values()) == sum(charts["tier_counts"].values()) == 5
    assert charts["tier_counts"][PROVINCE] == charts["distribution"]["越线提级"] == 1
    assert sum(charts["distribution"].values()) == 5
    projects = client.get("/api/dramas?genre=古装权谋").get_json()["data"]
    for studio in charts["studios"]:
        group = [d for d in projects if d["studio_name"] == studio["name"]]
        assert len(group) == studio["count"] == sum(studio["distribution"].values())
        rois = [d["net_roi"] for d in group if d["revenue_actual"] > 0]
        assert studio["avg_roi"] == round(sum(rois) / len(rois), 2)
    client.put("/api/compliance/9", json={"audit_status": "需整改"})
    changed = client.get(path).get_json()["data"]["compliance_distribution"]
    assert changed["status_counts"]["需整改"] == charts["status_counts"]["需整改"] + 1
    empty = client.get(path + "&stage=筹备立项").get_json()["data"]["compliance_distribution"]
    assert empty["studios"] == [] and sum(empty["status_counts"].values()) == 0


@pytest.mark.parametrize("amount,special,expected", [
    (99.99, False, PLATFORM), (100, False, PROVINCE), (299.99, False, PROVINCE),
    (300, False, PRIORITY), (1, True, PRIORITY),
])
def test_tier_boundaries(amount, special, expected):
    assert compute_regulatory_tier(amount, special) == expected


def test_special_subject_and_revised_budget(client):
    created = client.post("/api/dramas", json=project(is_special=True)).get_json()["data"]
    assert created["compliance"]["planned_tier"] == PRIORITY
    did = created["id"]
    assert add_cost(client, did, 100)["drama_metrics"]["tier_escalation_warning"] is False
    url = f"/api/dramas/{did}"
    assert client.put(url, json=project()).get_json()["data"]["is_special"] is True
    edited = client.put(url, json=project(is_special=False, budget_planned=150)).get_json()["data"]
    assert edited["compliance"]["planned_tier"] == edited["current_tier"] == PROVINCE
    metrics = add_cost(client, did, 200)["drama_metrics"]
    assert metrics["current_tier"] == PRIORITY and metrics["tier_escalation_warning"] is True
    assert "300 万" in metrics["tier_escalation_message"]


def test_web_update_unchecked_boxes_and_flash(client):
    response = client.post("/compliance/28/update?q=HG-2026-28", data={
        "audit_status": "需整改", "filing_code": "待申领", "reviewer": "林编审",
        "check_anti_vulgar": "on", "check_minor_safe": "1", "review_notes": "修改营销口播",
    }, follow_redirects=True)
    assert "已更新《星河入怀" in response.get_data(as_text=True)
    assert response.request.args["q"] == "HG-2026-28"
    row = client.get("/api/compliance?q=HG-2026-28").get_json()["data"][0]
    assert row["check_anti_vulgar"] and row["check_minor_safe"]
    assert not row["check_elder_friendly"] and not row["check_no_addiction"]
    assert row["review_notes"] == "修改营销口播"


def test_sqlite_audit_constraints_and_cascade(app):
    """绕过 ORM 验证 SQLite 自身的唯一性、枚举、开关、外键及级联约束。"""
    with app.app_context(), db.engine.begin() as conn:
        sql = conn.exec_driver_sql
        assert sql("PRAGMA foreign_key_check").all() == []
        for statement in (
            "INSERT INTO compliance_audits (drama_id, planned_tier) VALUES (1, '三类-平台自审')",
            "INSERT INTO compliance_audits (drama_id, planned_tier) VALUES (999, '三类-平台自审')",
            "UPDATE compliance_audits SET audit_status='已通过' WHERE drama_id=1",
            "UPDATE compliance_audits SET planned_tier='二类' WHERE drama_id=1",
            "UPDATE compliance_audits SET check_elder_friendly=2 WHERE drama_id=1",
        ):
            with pytest.raises(IntegrityError):
                sql(statement)
        sql("DELETE FROM dramas WHERE id=1")
        assert sql("SELECT count(*) FROM compliance_audits WHERE drama_id=1").scalar_one() == 0


def test_exact_100_and_budget_floor(client):
    created = client.post("/api/dramas", json=project()).get_json()["data"]
    did = created["id"]
    metrics = add_cost(client, did, 100)["drama_metrics"]
    assert metrics["tier_escalation_warning"] is True and metrics["current_tier"] == PROVINCE
    revised = client.put(f"/api/dramas/{did}", json=project(budget_planned=300)).get_json()["data"]
    assert revised["actual_tier"] == PROVINCE and revised["current_tier"] == PRIORITY
    assert revised["tier_escalation_warning"] is False
