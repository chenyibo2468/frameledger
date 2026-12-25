"""Stage 2 分账回款、档案保护及看板联动回归。"""

import pytest
from sqlalchemy.exc import IntegrityError

from src.extensions import db
from src.models import Drama, RevenueEntry, REVENUE_CHANNELS, REVENUE_STATUSES
from src.services.revenue_service import create_revenue_entry, delete_revenue_entry


def payment(**changes):
    return {
        "settlement_month": "2026-10", "channel_type": "IAA广告分账", "amount": 42.50,
        "status": "对账中", "settled_date": "2026-11-06", "handler": "陆会计",
        "voucher_note": "核验单-1106", **changes,
    }


def test_seed_exact_sql_totals_and_constraints(app):
    with app.app_context(), db.engine.begin() as conn:
        sql = conn.exec_driver_sql
        rows = sql("""
            SELECT d.revenue_actual, COALESCE(SUM(e.amount), 0), COUNT(e.id)
            FROM dramas d LEFT JOIN revenue_entries e ON e.drama_id = d.id GROUP BY d.id
        """).all()
        assert len(rows) == 28 and sum(count for _, _, count in rows) == 66
        assert sum(total > 0 for total, _, _ in rows) == 22
        for total, amount, count in rows:
            assert amount == total
            assert (2 <= count <= 4) if total else count == 0
        assert set(sql("SELECT DISTINCT status FROM revenue_entries").scalars()) == set(REVENUE_STATUSES)
        assert set(sql("SELECT DISTINCT channel_type FROM revenue_entries").scalars()) == set(REVENUE_CHANNELS)
        assert {r[1] for r in sql("PRAGMA index_list(revenue_entries)")} >= {
            "idx_revenue_drama_month", "idx_revenue_status",
        }
        for change in ("amount=0", "status='未知'", "channel_type='赠款'", "drama_id=999",
                       "settlement_month='2026-13'"):
            with pytest.raises(IntegrityError):
                sql(f"UPDATE revenue_entries SET {change} WHERE id=1")
        sql("DELETE FROM dramas WHERE id=1")
        assert not sql("SELECT id FROM revenue_entries WHERE drama_id=1").all()


def test_revenue_api_and_manual_fallback(client):
    project = {
        "drama_code": "HG-TEST-101", "title": "结算测试", "genre": "都市逆袭",
        "channel": "全龄", "episodes": 60, "stage": "红果热播", "studio_id": 1,
        "budget_planned": 50, "start_date": "2026-10-01", "revenue_actual": 150,
    }
    created = client.post("/api/dramas", json=project).json["data"]
    assert created["revenue_actual"] == 150 and created["revenue_entries"] == []
    assert created["revenue_collection_rate"] == 0
    url = f"/api/dramas/{created['id']}"
    assert client.post(url + "/budget-entries", json={
        "category": "主演片酬", "actual_amount": 20, "spent_date": "2026-10-03", "handler": "郭宁",
    }).json["drama_metrics"]["net_roi"] == 7.5
    resp = client.post(url + "/revenue-entries", json=payment())
    assert resp.status_code == 201
    metrics = resp.json["drama_metrics"]
    assert metrics == {
        "revenue_actual": 42.5, "revenue_received": 0, "revenue_reconciling": 42.5,
        "net_profit": 22.5, "net_roi": 2.12, "revenue_collection_rate": 0,
    }
    entry_url = f"/api/revenue-entries/{resp.json['data']['id']}"
    for status in ("已到账", "对账中", "已到账"):
        updated = client.patch(entry_url, json={"status": status}).json
        assert updated["data"]["status"] == status
        assert updated["drama_metrics"] == (metrics if status == "对账中" else {
            **metrics, "revenue_received": 42.50, "revenue_reconciling": 0, "revenue_collection_rate": 100,
        })
    locked = client.put(url, json={**project, "revenue_actual": 99999, "title": "新标题"}).json["data"]
    assert locked["title"] == "新标题" and locked["revenue_actual"] == 42.5
    assert locked["revenue_entries"] == [{**updated["data"], "drama_title": "新标题"}]
    deleted = client.delete(entry_url).json["drama_metrics"]
    assert deleted == {
        "revenue_actual": 0, "revenue_received": 0, "revenue_reconciling": 0,
        "net_profit": -20, "net_roi": 0, "revenue_collection_rate": 0,
    }
    assert client.delete(entry_url).status_code == 404
    assert client.put(url, json=project).json["data"]["net_roi"] == 7.5


def test_revenue_live_charts_and_home_restore(client):
    def overview():
        return client.get("/api/analytics/overview").json["data"]

    def studio_roi(data):
        return next(s["avg_roi"] for s in data["compliance_distribution"]["studios"]
                    if s["name"] == drama["studio_name"])

    drama = client.get("/api/dramas/1").json["data"]
    before = overview()
    assert before["summary"]["total_revenue"] == 4528.70
    assert before["summary"]["avg_roi"] == 3.29
    entry = client.post("/api/dramas/1/revenue-entries", json=payment()).json
    after = overview()
    assert after["summary"]["total_revenue"] == 4571.20
    assert "累计分账 4571.20 万元" in client.get("/").text
    assert after["summary"]["avg_roi"] > before["summary"]["avg_roi"]
    assert studio_roi(after) > studio_roi(before)
    month = before["monthly_trend"]["months"].index(drama["release_date"][:7])
    assert after["monthly_trend"]["total_revenue"][month] == round(
        before["monthly_trend"]["total_revenue"][month] + 42.5, 2)
    point = next(d for d in after["roi_scatter"] if d["id"] == 1)
    assert point["revenue"] == 411 and point["roi"] == entry["drama_metrics"]["net_roi"]
    assert before["genre_radar"] != after["genre_radar"]
    assert client.delete(f"/api/revenue-entries/{entry['data']['id']}").status_code == 200
    assert overview() == before
    assert "累计分账 4528.70 万元" in client.get("/").text


def test_revenue_web_detail_and_locked_edit(client):
    path = "/dramas/28"
    assert "本剧暂无回款流水" in client.get(path).text
    before = client.get("/api" + path).json["data"]
    resp = client.post(path + "/revenue-entries", data=payment())
    assert resp.location == path + "#revenue-panel"
    assert "已登记 2026-10「IAA广告分账」42.50 万元" in client.get(path).text
    assert "分账总额由回款流水自动汇总" in client.get(path + "/edit").text
    form = {k: v for k, v in before.items() if isinstance(v, (int, str, float))}
    form.update(revenue_actual="1000", is_special="0")
    assert "已更新档案" in client.post(path + "/edit", data=form, follow_redirects=True).text
    current = client.get("/api" + path).json["data"]
    assert current["revenue_actual"] == current["revenue_reconciling"] == 42.5
    assert current["net_profit"] == round(42.5 - current["actual_cost"], 2)
    assert current["net_roi"] == round(42.5 / (current["actual_cost"] or current["budget_planned"]), 2)
    row = f"/revenue-entries/{current['revenue_entries'][0]['id']}"
    resp = client.post(row + "/status", data={"status": "已到账"})
    assert resp.location == path + "#revenue-panel"
    assert client.get("/api" + path).json["data"]["revenue_received"] == 42.5
    resp = client.post(row + "/delete")
    assert resp.location == path + "#revenue-panel"
    assert "已撤销" in client.get(path).text
    assert client.get("/api" + path).json["data"] == before


def test_global_web_form_and_combined_filters(client):
    assert client.get("/revenues").status_code == 200
    resp = client.post("/revenues", data=payment(drama_id=28), follow_redirects=True)
    assert resp.status_code == 200 and "已登记" in resp.text and "核验单-1106" in resp.text
    filters = dict(q="核验单", status="对账中", channel_type="IAA广告分账", drama_id=28)
    page = client.get("/revenues", query_string=filters)
    assert page.status_code == 200 and "共 1 笔" in page.text and "核验单-1106" in page.text
    result = client.get("/api/revenues", query_string=filters).json
    assert result["summary"] == {
        "count": 1, "total_revenue": 42.5, "revenue_received": 0, "revenue_reconciling": 42.5,
    }
    assert result["global_summary"]["count"] == 67 and result["global_summary"]["total_revenue"] == 4571.20
    row, = result["data"]
    for q in (row["drama_title"], "hg-2026-28", "陆会计"):
        assert client.get("/api/revenues", query_string={"q": q}).json["data"] == [row]
    for key, value in (("drama_id", 1), ("channel_type", "版权二轮"), ("status", "已到账")):
        assert client.get("/api/revenues", query_string={**filters, key: value}).json["total"] == 0
    target = f"/revenue-entries/{row['id']}"
    resp = client.post(target + "/status", data={"status": "已到账", "source": "ledger"},
                       query_string=filters, follow_redirects=True)
    assert resp.request.args["q"] == "核验单" and "没有符合条件的回款" in resp.text
    assert client.post(target + "/delete", data={"source": "ledger"}).location == "/revenues"
    assert client.get("/api/revenues").json["total"] == 66


@pytest.mark.parametrize("field,value", [
    ("settlement_month", "2026-8"), ("settlement_month", "2026-13"), ("settlement_month", "0000-11"),
    ("settled_date", "2026-02-29"), ("amount", 0), ("amount", -1), ("amount", 0.001),
    ("amount", 50000.01), ("amount", "NaN"), ("status", "待打款"), ("channel_type", "广告"),
    ("handler", "  "), ("handler", 123),
])
def test_invalid_revenue_no_writes(client, field, value):
    before = client.get("/api/dramas/1").json
    resp = client.post("/api/dramas/1/revenue-entries", json=payment(**{field: value}))
    assert resp.status_code == 400 and resp.json["field"] == field
    assert client.get("/api/dramas/1").json == before


def test_revenue_status_validation_and_cascade(client, app):
    row = client.get("/api/dramas/1").json["data"]["revenue_entries"][0]
    path = f"/api/revenue-entries/{row['id']}"
    assert client.patch(path, json={"status": "坏账"}).status_code == 400
    assert client.get("/api/dramas/1").json["data"]["revenue_entries"][0] == row
    assert client.post("/api/dramas/999/revenue-entries", json=payment()).status_code == 404
    assert client.delete("/api/dramas/1").status_code == 200
    with app.app_context():
        assert RevenueEntry.query.filter_by(drama_id=1).count() == 0
        assert db.session.get(Drama, 1) is None


def test_total_write_failure_rolls_back_entries(app):
    with app.app_context():
        with db.engine.begin() as conn:
            conn.exec_driver_sql("""
                CREATE TRIGGER block_total BEFORE UPDATE OF revenue_actual ON dramas
                BEGIN SELECT RAISE(ABORT, 'blocked total'); END
            """)
        for operation in (lambda: create_revenue_entry(1, payment()), lambda: delete_revenue_entry(1)):
            with pytest.raises(IntegrityError, match="blocked total"):
                operation()
            db.session.rollback()
            assert RevenueEntry.query.count() == 66
            assert db.session.get(RevenueEntry, 1) is not None
            assert db.session.get(Drama, 1).revenue_actual == 368.5
