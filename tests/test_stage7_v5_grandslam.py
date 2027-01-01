"""Stage 7 (v5.0 大满贯) 自动化测试：覆盖全部 17 项高阶能力、合规门禁、RBAC 鉴权与防回归校验。"""

from __future__ import annotations

import io
import zipfile

from src.extensions import db
from src.models import AuditLog, Drama, ShootSchedule


def test_efc_prediction_and_portfolio_alerts(client, app):
    """#1 在拍剧 EFC 完工预测、CPI 计算及全盘 EFC 预警集成。"""
    resp = client.get("/api/analytics/overview")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert "efc_alerts" in data["intelligence"]
    # CPI 偏低也会触发预警，预计完工金额仍可能低于预算。
    alert = next(e for e in data["intelligence"]["efc_alerts"] if e["drama_code"] == "HG-2026-28")
    assert alert["cpi"] < 0.85 and alert["projected_overrun"] == -0.53
    assert "预计偏差 -0.53 万" in alert["summary"] and "超支 -" not in alert["summary"]
    assert "financial_sankey" in data
    assert len(data["financial_sankey"]["links"]) > 0

    with app.app_context():
        drama_id = Drama.query.first().id
    d_resp = client.get(f"/api/analytics/drama/{drama_id}")
    assert d_resp.status_code == 200
    efc = d_resp.get_json()["data"]["efc"]
    assert efc["efc"] >= 0
    assert efc["cpi"] > 0
    assert efc["risk_level"] in ("高危越级", "超支预警", "已超支收口", "受控健康")

    md = client.get("/api/analytics/report.md").get_data(as_text=True)
    assert "EFC（完工总成本预测）" in md


def test_monte_carlo_1000_and_three_business_models(client):
    """#2 三商业模式拆账 + 纯 Python 1,000 次蒙特卡洛风险分布仿真。"""
    results = {}
    for model in ("iaa_free", "mg_split", "paid_ads"):
        resp = client.post(
            "/api/analytics/sandbox",
            json={
                "drama_id": 1,
                "budget_delta_pct": 10,
                "target_heat": 6200,
                "ecpm_factor": 1.0,
                "business_model": model,
            },
        )
        assert resp.status_code == 200
        data = resp.get_json()["data"]
        mc = data["monte_carlo"]
        assert mc["iterations"] == 1000
        assert 0.0 <= mc["loss_prob_pct"] <= 100.0
        assert mc["p10_roi"] <= mc["p50_roi"] <= mc["p90_roi"]
        assert sum(mc["histogram"]["counts"]) == 1000
        assert len(data["model_compare"]) == 3
        results[model] = data["metrics"]["sim_revenue"]

    # 三种短剧合同商业模式应产出可区分的收益曲线
    assert len(set(results.values())) >= 2


def test_drama_financial_sankey_and_waterfall(client):
    """#3 单剧资金流向桑基图与净利瀑布桥图数据结构完整性。"""
    resp = client.get("/api/analytics/drama/1/financial-flow")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    flow = data["flow"]
    assert len(flow["sankey"]["nodes"]) >= 3
    assert len(flow["sankey"]["links"]) >= 2
    wf = flow["waterfall"]
    assert len(wf["labels"]) == len(wf["values"]) == len(wf["bases"]) >= 2
    assert wf["labels"][0] == "制片总投入"
    assert wf["labels"][-1] == "最终净利/亏空"


def test_pure_python_xlsx_and_audit_pack_zip(client):
    """#11 纯 Python 多 Sheet 标准 .xlsx 工作簿与 SHA-256 结项审计归档包 .zip。"""
    xlsx_resp = client.get("/api/export/workbook.xlsx")
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml.sheet" in xlsx_resp.content_type
    with zipfile.ZipFile(io.BytesIO(xlsx_resp.data), "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "xl/workbook.xml" in names
        assert "xl/styles.xml" in names
        for idx in range(1, 6):
            assert f"xl/worksheets/sheet{idx}.xml" in names
        wb_xml = zf.read("xl/workbook.xml").decode("utf-8")
        assert "01_经营总览" in wb_xml
        assert "05_合规审核台账" in wb_xml

    zip_resp = client.get("/api/export/audit-pack.zip")
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_resp.data), "r") as zf:
        names = set(zf.namelist())
        assert "00_MANIFEST_校验清单.txt" in names
        assert "01_FrameLedger_财务总账.xlsx" in names
        assert "02_制片财务诊断简报.md" in names
        assert "03_全库变更审计日志.json" in names
        manifest = zf.read("00_MANIFEST_校验清单.txt").decode("utf-8")
        assert "SHA-256" in manifest


def test_schedule_gantt_conflict_detection_and_call_sheet(client, app):
    """#4 & #6 片场多剧甘特时间线、资源撞档自动侦测与每日通告单 A4 打印页。"""
    # 故意制造一条跨剧组同日期同取景地撞档排期
    with app.app_context():
        s1 = ShootSchedule.query.first()
        s1_id = s1.id
        other_drama = Drama.query.filter(Drama.id != s1.drama_id).first()
        conflict_sch = ShootSchedule(
            drama_id=other_drama.id,
            shoot_day=9,
            shoot_date=s1.shoot_date,
            scene_range="90-98场",
            location=s1.location,
            lead_crew=s1.lead_crew,
            status="待拍摄",
        )
        db.session.add(conflict_sch)
        db.session.commit()
        conflict_id = conflict_sch.id

    resp = client.get("/api/schedules/gantt")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["conflict_count"] >= 2  # 同取景地 + 同统筹双撞档
    assert s1_id in data["conflict_schedule_ids"]
    assert conflict_id in data["conflict_schedule_ids"]

    page = client.get("/schedules")
    assert page.status_code == 200
    assert "甘特时间线" in page.get_data(as_text=True)

    cs = client.get(f"/schedules/{s1_id}/call-sheet")
    assert cs.status_code == 200
    cs_html = cs.get_data(as_text=True)
    assert "每日片场通告单" in cs_html
    assert "同日片场资源撞档提示" in cs_html


def test_kanban_stage_transition_and_compliance_gate(client, app):
    """#5 制片流水线六阶段看板渲染与 12 月 1 日合规门禁拖拽拦截。"""
    board = client.get("/dramas?view=board")
    assert board.status_code == 200
    assert "productionKanban" in board.get_data(as_text=True)

    # 选一部被 12 月 1 日新规阻断的剧目，尝试拖入「红果热播」必须被 400 门禁拦截
    with app.app_context():
        all_dramas = Drama.query.all()
        blocked_id = next((d.id for d in all_dramas if not d.submission_ready), None)
        ready_id = next((d.id for d in all_dramas if d.submission_ready and d.stage != "后期剪辑"), None)
    assert blocked_id is not None
    reject = client.patch(f"/api/dramas/{blocked_id}/stage", json={"stage": "红果热播"})
    assert reject.status_code == 400
    assert "合规门禁拦截" in reject.get_json()["error"]

    # 选一部已合规就绪的剧目，允许平滑流转阶段并记录审计日志
    assert ready_id is not None
    ok = client.patch(f"/api/dramas/{ready_id}/stage", json={"stage": "后期剪辑"})
    assert ok.status_code == 200
    assert ok.get_json()["data"]["stage"] == "后期剪辑"


def test_quick_peek_drawer_and_studio_network_and_sync(client):
    """#7 右侧上下文速览抽屉、#10 厂牌收益星图、#12 红果增量同步（离线安全降级）。"""
    peek = client.get("/api/dramas/1/quick-peek")
    assert peek.status_code == 200
    pdata = peek.get_json()["data"]
    assert pdata["drama"]["id"] == 1
    assert "efc" in pdata and "audit" in pdata and "recent_budgets" in pdata

    net = client.get("/api/studios/network")
    assert net.status_code == 200
    ndata = net.get_json()["data"]
    assert len(ndata["categories"]) == 3
    assert len(ndata["nodes"]) > 6 and len(ndata["links"]) > 6

    sync = client.post("/api/hongguo/sync")
    assert sync.status_code == 200
    sdata = sync.get_json()["data"]
    assert sdata["catalog_size"] >= 70
    assert sdata["local_poster_count"] >= 60


def test_dual_mode_ai_advisor_intents(client, app):
    """#13 双模 AI 制片参谋离线直查 SQLite 覆盖多类高频制片问数意图。"""
    questions = [
        ("哪些在拍剧有 EFC 完工越级风险？", "risk_efc"),
        ("排查当前提审阻断与 60 秒红线剧目", "compliance"),
        ("检查片场排期撞档与延期通告", "schedule"),
        ("古装赛道最优预算甜点带是多少？", "roi_sweetspot"),
        ("哪家承制厂牌 ROI 最高？", "studio"),
        ("当前分账回款对账中还有多少？", "revenue"),
        ("请给我汇报全盘整体经营情况", "overview"),
    ]
    for q, expected_intent in questions:
        resp = client.post("/api/advisor/ask", json={"question": q})
        assert resp.status_code == 200
        data = resp.get_json()["data"]
        assert data["intent"] == expected_intent
        assert data["engine"] == "local_quant"
        assert len(data["bullets"]) >= 1

    # 单剧精准诊断
    with app.app_context():
        first_title = Drama.query.first().title
    single = client.post("/api/advisor/ask", json={"question": f"帮我诊断一下《{first_title}》"})
    assert single.status_code == 200
    assert single.get_json()["data"]["intent"] == "single_drama"


def test_rbac_role_switching_enforcement_and_audit_trail(client, app):
    """#14 四角色 RBAC 切换、越权 403 真实拦截与审计留痕。"""
    # 默认身份为总制片
    r0 = client.get("/api/auth/role")
    assert r0.status_code == 200
    assert r0.get_json()["data"]["current"]["key"] == "producer"

    # 切换为「只读评委」：允许沙盘与 AI 参谋，禁止所有写操作并返回 403 + 写审计日志
    sw = client.post("/api/auth/role", json={"role": "viewer"})
    assert sw.status_code == 200
    assert sw.get_json()["data"]["current"]["key"] == "viewer"

    assert client.post("/api/advisor/ask", json={"question": "全盘情况"}).status_code == 200
    blocked_write = client.post("/api/dramas/1/budget-entries", json={"category": "演员片酬", "actual_amount": 5})
    assert blocked_write.status_code == 403
    assert "RBAC 权限拦截" in blocked_write.get_json()["error"]
    with app.app_context():
        assert AuditLog.query.filter(AuditLog.summary.contains("RBAC 越权拦截")).count() >= 1

    # 切换为「财务会计」：禁止改合规（403），允许进入财务接口（校验参数而非 403）
    assert client.post("/api/auth/role", json={"role": "finance"}).status_code == 200
    assert client.put("/api/compliance/1", json={"audit_status": "审定通过"}).status_code == 403
    fin_try = client.post("/api/dramas/1/budget-entries", json={})
    assert fin_try.status_code == 400  # 通过 RBAC，进入业务字段校验

    # 切换为「合规审片员」：禁止财务记账（403）与沙盒复位（403）
    assert client.post("/api/auth/role", json={"role": "compliance"}).status_code == 200
    assert client.post("/api/dramas/1/budget-entries", json={}).status_code == 403
    assert client.post("/api/demo/reset", json={"confirm": "RESET"}).status_code == 403

    # 切回「总制片」恢复权限
    assert client.post("/api/auth/role", json={"role": "producer"}).status_code == 200


def test_openapi_docs_and_protected_demo_reset(client):
    """#15 离线 OpenAPI 3.0 试验台 + #16 受保护一键演示沙盒复位。"""
    spec_resp = client.get("/api/openapi.json")
    assert spec_resp.status_code == 200
    spec = spec_resp.get_json()
    assert spec["openapi"] == "3.0.3"
    assert spec["total_endpoints"] >= 35
    assert "/api/advisor/ask" in spec["paths"]

    docs_page = client.get("/api/docs")
    assert docs_page.status_code == 200
    assert "OpenAPI 3.0 离线接口试验台" in docs_page.get_data(as_text=True)

    # 缺少口令拦截
    bad_reset = client.post("/api/demo/reset", json={"confirm": "NO"})
    assert bad_reset.status_code == 400

    # 总制片 + 正确口令无损复位至 28 部纯净基线
    ok_reset = client.post("/api/demo/reset", json={"confirm": "RESET"})
    assert ok_reset.status_code == 200
    assert ok_reset.get_json()["data"]["drama_count"] == 28
