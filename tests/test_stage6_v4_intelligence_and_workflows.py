"""Stage 6（v4.0）回归验收：OLS 统计建模与异常侦测、盈亏平衡沙盘、多剧横向竞品对比、
推演流水核销转实盘、CSV 批量预检/原子导入，以及全站 Ctrl+K 极速检索与 A4 海报印刷。"""

from __future__ import annotations

import pytest


def test_analytics_overview_includes_ols_regression_zscore_anomalies_and_sweet_spots(client):
    res = client.get("/api/analytics/overview").json
    assert res["ok"] is True
    intel = res["data"]["intelligence"]
    assert 0 <= intel["health_score"] <= 100
    assert len(intel["headlines"]) >= 2

    reg = intel["regression"]
    assert reg["sample_count"] == 22
    assert -1.0 <= reg["pearson_r"] <= 1.0
    assert 0.0 <= reg["r_squared"] <= 1.0
    assert len(reg["line_points"]) == 2
    assert reg["line_points"][0][0] < reg["line_points"][1][0]

    # Z-Score 异常成本凭证具备完整定位字段与正标准分
    assert isinstance(intel["anomalies"], list)
    for item in intel["anomalies"]:
        assert item["z_score"] > 0
        assert item["drama_id"] >= 1
        assert item["severity"] in ("高危失血", "偏高预警")

    # 六大题材全部产出预算甜点区间
    assert len(intel["sweet_spots"]) == 6
    assert all("万" in sp["sweet_spot_range"] and sp["avg_roi"] > 0 for sp in intel["sweet_spots"])

    # 筛选单题材时诊断同步重算且 Markdown 复盘简报可下载
    md_resp = client.get("/api/analytics/report.md?genre=甜宠")
    assert md_resp.status_code == 200
    assert "text/markdown" in md_resp.headers["Content-Type"]
    body = md_resp.data.decode("utf-8")
    assert "帧序 · FrameLedger 制片财务健康与统计建模复盘简报" in body
    assert "甜宠" in body
    assert "OLS" in body


def test_breakeven_sandbox_recalculates_profit_breakeven_and_escalation_cliff(client):
    # 使用第 20 部剧（核定预算 66 万，实支 65.25 万）做基准与大幅超支对比
    base = client.post(
        "/api/analytics/sandbox",
        json={"drama_id": 20, "budget_delta_pct": 0, "target_heat": 5000, "ecpm_factor": 1.0},
    ).json["data"]
    assert base["metrics"]["sim_cost"] == 65.25
    assert base["metrics"]["breakeven_heat"] > 0
    assert len(base["series"]["heat_axis"]) >= 8
    assert base["metrics"]["triggers_escalation"] is False

    # 投入上调 +60%（65.25 * 1.6 = 104.40 万）触发 100 万二类省局复审悬崖红线
    escalated = client.post(
        "/api/analytics/sandbox",
        json={"drama_id": 20, "budget_delta_pct": 60, "target_heat": 5000, "ecpm_factor": 1.0},
    ).json["data"]
    assert escalated["metrics"]["sim_cost"] == 104.4
    assert escalated["metrics"]["sim_tier"] == "二类-省局审核"
    assert escalated["metrics"]["triggers_escalation"] is True
    assert "监管悬崖警告" in escalated["advice"]
    assert escalated["metrics"]["breakeven_heat"] > base["metrics"]["breakeven_heat"]

    # 景气度提升 +30% 时保本热度显著下降、净利提升
    boom = client.post(
        "/api/analytics/sandbox",
        json={"drama_id": 20, "budget_delta_pct": 0, "target_heat": 5000, "ecpm_factor": 1.3},
    ).json["data"]
    assert boom["metrics"]["breakeven_heat"] < base["metrics"]["breakeven_heat"]
    assert boom["metrics"]["sim_profit"] > base["metrics"]["sim_profit"]


def test_compare_dramas_page_and_api_validation(client):
    # 对比第 1 部、第 7 部与第 9 部（3 部同屏）
    api = client.get("/api/compare?ids=1,7,9").json
    assert api["ok"] is True
    data = api["data"]
    assert len(data["items"]) == 3
    assert len(data["cost_series"]) == 3
    assert len(data["radar"]["series"]) == 3
    assert len(data["insights"]) >= 3

    page = client.get("/compare?ids=1,7,9")
    assert page.status_code == 200
    assert "多剧横向竞品对标台" in page.text
    assert "凤诏无声" in page.text and "长夜未央" in page.text

    # 少于 2 部或超过 3 部被校验拦截
    assert client.get("/api/compare?ids=1").status_code == 400
    assert client.get("/api/compare?ids=1,2,3,4").status_code == 400
    assert client.get("/api/compare?ids=1,99999").status_code == 404


def test_hongguo_actor_and_studio_search_then_reconcile_estimated_entries_to_actual(client):
    # 1. 支持按出品厂牌（听花岛）与主演（何健麒）检索红果片库
    by_studio = client.get("/api/hongguo/search?q=听花岛").json["data"]
    assert len(by_studio["results"]) >= 2
    assert any("厂牌命中" in r["match_reason"] for r in by_studio["results"])

    by_actor = client.get("/api/hongguo/search?q=何健麒").json["data"]
    assert len(by_actor["results"]) >= 1
    assert any("主演命中" in r["match_reason"] for r in by_actor["results"])

    # 2. 导入《闪婚老伴是豪门》，随后对其中一笔估算成本与一笔估算回款执行「核销转实盘」
    target = client.get("/api/hongguo/search?q=闪婚老伴是豪门").json["data"]["results"][0]
    imported = client.post("/api/hongguo/import", json=target).json["data"]
    did = imported["id"]
    first_budget = imported["budget_entries"][0]
    first_rev = imported["revenue_entries"][0]
    assert "[模型推演·待核销]" in first_budget["voucher_note"]
    assert "[模型推演·待核销]" in first_rev["voucher_note"]

    # 详情页出现核销按钮与 A4 决算单迷你海报
    detail_html = client.get(f"/dramas/{did}").text
    assert "data-reconcile-budget" in detail_html
    assert "data-reconcile-revenue" in detail_html
    assert "settlement-poster" in detail_html
    assert "ROI 敏感性与盈亏平衡互动沙盘" in detail_html

    # 通过 API 核销成本流水（同步将总实支精确推高 +10.00 万）
    new_b_amt = round(first_budget["actual_amount"] + 10.0, 2)
    rb = client.patch(
        f"/api/budget-entries/{first_budget['id']}/reconcile",
        json={
            "actual_amount": new_b_amt,
            "spent_date": "2026-12-20",
            "handler": "王核销",
            "voucher_note": "银行回单#REAL-B01",
        },
    )
    assert rb.status_code == 200
    assert "[实盘已核销]" in rb.json["data"]["voucher_note"]
    assert "[模型推演·待核销]" not in rb.json["data"]["voucher_note"]
    assert rb.json["drama_metrics"]["actual_cost"] == round(imported["actual_cost"] + 10.0, 2)

    # 通过 API 核销分账回款流水（同步更新全剧分账总额）
    new_r_amt = round(first_rev["amount"] + 25.0, 2)
    rr = client.patch(
        f"/api/revenue-entries/{first_rev['id']}/reconcile",
        json={
            "amount": new_r_amt,
            "status": "已到账",
            "settled_date": "2026-12-22",
            "handler": "李财务",
            "voucher_note": "红果对账回单#REAL-R01",
        },
    )
    assert rr.status_code == 200
    assert "[实盘已核销]" in rr.json["data"]["voucher_note"]
    assert rr.json["drama_metrics"]["revenue_actual"] == round(imported["revenue_actual"] + 25.0, 2)

    # 审计日志完整记录两次核销转实盘
    audits = client.get(f"/api/audit-logs?drama_id={did}").json["data"]
    assert any("核销转实盘" in a["summary"] and a["entity_type"] == "budget" for a in audits)
    assert any("核销转实盘" in a["summary"] and a["entity_type"] == "revenue" for a in audits)


def test_csv_batch_import_dry_run_escalation_warning_atomic_rollback_and_commit(client):
    assert client.get("/batch-import").status_code == 200
    tpl_b = client.get("/api/batch-import/template/budget.csv")
    assert tpl_b.status_code == 200 and tpl_b.data.startswith(b"\xef\xbb\xbf")
    tpl_r = client.get("/api/batch-import/template/revenue.csv")
    assert tpl_r.status_code == 200 and tpl_r.data.startswith(b"\xef\xbb\xbf")

    # 1. Dry-Run 含越线预警（HG-2026-20 当前实支 65.25 万，再批量加 36 万将跨越 100 万触发二类提级！）
    csv_budget_ok = (
        "drama_code,category,planned_amount,actual_amount,spent_date,handler,voucher_note\n"
        "HG-2026-20,后期剪辑特效,20.00,20.00,2026-12-24,孙会计,批量单#1\n"
        "HG-2026-20,宣发投流素材,16.00,16.00,2026-12-25,孙会计,批量单#2\n"
    )
    prev = client.post("/api/batch-import/preview", json={"kind": "budget", "csv_text": csv_budget_ok}).json["data"]
    assert prev["can_commit"] is True
    assert prev["valid_count"] == 2 and prev["error_count"] == 0
    assert prev["total_amount"] == 36.0
    assert len(prev["escalation_warnings"]) == 1
    assert prev["escalation_warnings"][0]["new_tier"] == "二类-省局审核"
    # Dry-Run 绝不写库
    assert client.get("/api/dramas/20").json["data"]["actual_cost"] == 65.25

    # 2. 含 1 行错误时整体阻断（原子性，绝不部分写入）
    csv_bad = (
        "drama_code,category,planned_amount,actual_amount,spent_date,handler,voucher_note\n"
        "HG-2026-20,后期剪辑特效,5.00,5.00,2026-12-24,孙会计,正常行\n"
        "HG-NOT-EXIST,无效科目,5.00,-1,2026-99-99,,错误行\n"
    )
    prev_bad = client.post("/api/batch-import/preview", json={"kind": "budget", "csv_text": csv_bad}).json["data"]
    assert prev_bad["can_commit"] is False and prev_bad["error_count"] == 1
    assert client.post("/api/batch-import/commit", json={"kind": "budget", "csv_text": csv_bad}).status_code == 400
    assert client.get("/api/dramas/20").json["data"]["actual_cost"] == 65.25

    # 3. 正式原子提交成本批量导入，验证实支累加与越线审计事件同步生成
    committed = client.post("/api/batch-import/commit", json={"kind": "budget", "csv_text": csv_budget_ok})
    assert committed.status_code == 201
    assert committed.json["data"]["imported_count"] == 2
    assert committed.json["data"]["escalated_count"] == 1
    d20 = client.get("/api/dramas/20").json["data"]
    assert d20["actual_cost"] == 101.25 and d20["is_tier_escalated"] is True

    # 4. 批量导入回款流水，验证 drama.revenue_actual 自动精确同步
    before_rev = client.get("/api/dramas/20").json["data"]["revenue_actual"]
    csv_rev = (
        "drama_code,settlement_month,channel_type,amount,status,settled_date,handler,voucher_note\n"
        "HG-2026-20,2026-12,阶梯激励,14.50,已到账,2026-12-26,唐晓宁,批量回款#R1\n"
    )
    rev_commit = client.post("/api/batch-import/commit", json={"kind": "revenue", "csv_text": csv_rev})
    assert rev_commit.status_code == 201
    assert client.get("/api/dramas/20").json["data"]["revenue_actual"] == round(before_rev + 14.5, 2)


def test_quick_search_ctrl_k_api_across_all_entities(client):
    # 默认空词返回热门在库剧与快捷工作台
    empty = client.get("/api/quick-search").json["data"]
    assert len(empty["dramas"]) == 5 and len(empty["shortcuts"]) >= 5

    # 搜索本地剧名 / 厂牌 / 红果片库
    hit_local = client.get("/api/quick-search?q=凤诏").json["data"]
    assert any("凤诏无声" in d["title"] for d in hit_local["dramas"])

    hit_studio = client.get("/api/quick-search?q=星澜").json["data"]
    assert any("星澜" in s["name"] for s in hit_studio["studios"])

    hit_hg = client.get("/api/quick-search?q=听花岛").json["data"]
    assert len(hit_hg["hongguo_hits"]) >= 1

    assert client.get("/api/quick-search?q=" + "x" * 81).status_code == 400


@pytest.mark.parametrize("payload", [
    {"drama_id": 20, "budget_delta_pct": -80},
    {"drama_id": 20, "budget_delta_pct": 120},
    {"drama_id": 20, "target_heat": 50},
    {"drama_id": 20, "ecpm_factor": 3.5},
    {"drama_id": 999999},
])
def test_sandbox_validation_boundaries(client, payload):
    resp = client.post("/api/analytics/sandbox", json=payload)
    assert resp.status_code in (400, 404) and resp.json["ok"] is False


@pytest.mark.parametrize("kind,csv_text", [
    ("unknown", "a,b\n1,2\n"),
    ("budget", "wrong_header\n1\n"),
    ("budget", "drama_code,category,planned_amount,actual_amount,spent_date,handler,voucher_note\n"),
    ("revenue", "drama_code,settlement_month,channel_type,amount,status,settled_date,handler,voucher_note\n"),
])
def test_batch_import_rejects_bad_kind_headers_and_empty_body(client, kind, csv_text):
    resp = client.post("/api/batch-import/preview", json={"kind": kind, "csv_text": csv_text})
    assert resp.status_code == 400 and resp.json["ok"] is False


def test_batch_import_supports_gbk_encoded_upload_and_web_reconcile_forms(client):
    import io

    gbk_csv = (
        "drama_code,category,planned_amount,actual_amount,spent_date,handler,voucher_note\n"
        "HG-2026-28,后期剪辑特效,4.00,3.80,2027-01-10,林助理,GBK编码财务单\n"
    ).encode("gb18030")
    resp = client.post(
        "/api/batch-import/preview",
        data={"kind": "budget", "file": (io.BytesIO(gbk_csv), "finance_gbk.csv")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200 and resp.json["data"]["can_commit"] is True

    # 测试网页表单 POST 核销成本与回款
    target = client.get("/api/hongguo/search?q=深情诱引").json["data"]["results"][0]
    imp = client.post("/api/hongguo/import", json=target).json["data"]
    b0 = imp["budget_entries"][0]
    r0 = imp["revenue_entries"][0]

    wb = client.post(
        f"/budget-entries/{b0['id']}/reconcile",
        data={
            "category": b0["category"],
            "actual_amount": f"{b0['actual_amount'] + 2.0:.2f}",
            "spent_date": "2026-12-20",
            "handler": "财务表单核销",
            "voucher_note": "凭证#WEB-B",
        },
        follow_redirects=True,
    )
    assert wb.status_code == 200 and "核销转为实盘凭证" in wb.text

    wr = client.post(
        f"/revenue-entries/{r0['id']}/reconcile",
        data={
            "settlement_month": r0["settlement_month"],
            "channel_type": r0["channel_type"],
            "amount": f"{r0['amount'] + 5.0:.2f}",
            "status": "已到账",
            "settled_date": "2026-12-22",
            "handler": "财务表单核销",
            "voucher_note": "凭证#WEB-R",
        },
        follow_redirects=True,
    )
    assert wr.status_code == 200 and "核销转为实盘凭证" in wr.text

    # 不存在的核销 ID 返回 404
    assert client.patch("/api/budget-entries/999999/reconcile", json={"actual_amount": 5}).status_code == 404
    assert client.patch("/api/revenue-entries/999999/reconcile", json={"amount": 5}).status_code == 404

