"""RESTful JSON API 蓝图：支撑前后端联动、动态图表实时聚合查询、CSV 导出与自动化测试。"""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify, request
from werkzeug.exceptions import HTTPException

from src.extensions import db

from src.security import RBAC_ROLES, get_current_role_info, set_current_role
from src.services.advisor_service import (
    ask_production_advisor,
    build_openapi_catalog,
    reset_demo_database_safely,
)
from src.services.audit_service import ACTION_LABELS, ENTITY_LABELS, audit_filters, list_audit_logs
from src.services.analytics_service import get_dashboard_analytics, get_drama_cost_breakdown
from src.services.batch_import_service import build_template_csv, commit_csv_import, preview_csv_import
from src.services.compliance_service import export_compliance_csv, list_compliance, update_compliance
from src.services.estimator_service import estimate_drama_ledger, import_estimated_drama
from src.services.export_pack_service import build_audit_archive_zip, build_financial_workbook_xlsx
from src.services.hongguo_service import (
    get_hongguo_showcase,
    search_hongguo_dramas,
    sync_hongguo_catalog_incremental,
)
from src.services.intelligence_service import (
    build_drama_comparison,
    build_drama_financial_flow,
    compute_breakeven_sandbox,
    compute_drama_efc,
    quick_search_workspace,
    render_diagnostics_markdown,
)
from src.services.reconcile_service import reconcile_budget_entry, reconcile_revenue_entry
from src.services.revenue_service import (
    create_revenue_entry, delete_revenue_entry, export_revenues_csv, list_revenues, update_revenue_status,
)
from src.services.schedule_intel_service import (
    build_drama_quick_peek,
    build_schedule_gantt_and_conflicts,
    build_studio_network_graph,
)
from src.services.drama_service import (
    ServiceValidationError,
    backfill_historical_drama,
    catalog_filters,
    csv_text,
    _parse_int,
    create_budget_entry,
    create_drama,
    create_schedule,
    create_studio,
    delete_budget_entry,
    delete_drama,
    delete_schedule,
    delete_studio,
    export_dramas_csv,
    get_drama_or_404,
    list_dramas,
    list_schedules,
    list_studios,
    transition_drama_stage,
    update_drama,
    update_schedule_status,
    update_studio,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _integer_arg(name, default=None, maximum=2**63 - 1):
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    return _parse_int(raw, "查询参数", 1, maximum, field=name)


def _page_size():
    # 两个别名都校验，优先采用 per_page。
    limit = _integer_arg("limit", 50, 200)
    return _integer_arg("per_page", limit, 200)


def _json_object() -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ServiceValidationError("请提交有效的 JSON 对象")
    return payload


@api_bp.before_request
def _check_path_ids():
    if any(isinstance(v, int) and not 0 < v < 2**63 for v in request.view_args.values()):
        raise ServiceValidationError("路径编号超出有效范围")


@api_bp.errorhandler(400)
@api_bp.errorhandler(404)
@api_bp.errorhandler(405)
@api_bp.errorhandler(500)
@api_bp.errorhandler(HTTPException)
@api_bp.errorhandler(ValueError)
def api_error(err):
    code = err.code if isinstance(err, HTTPException) else 400
    message = {
        400: "请求参数或格式错误", 404: "接口或记录不存在", 405: "该接口不支持此请求方法",
        413: "提交内容超出大小限制，请缩减至 2 MB 以内",
        500: "服务器处理请求时发生错误，请稍后重试",
    }.get(code, "请求无法处理")
    response = jsonify(ok=False, error=message)
    response.status_code = code
    if code == 405 and err.valid_methods:
        response.headers["Allow"] = ", ".join(err.valid_methods)
    return response


@api_bp.errorhandler(Exception)
def _unexpected_error(err):
    db.session.rollback()
    current_app.logger.exception("接口处理异常")
    return jsonify(ok=False, error="服务器处理请求时发生错误，请稍后重试"), 500


@api_bp.errorhandler(ServiceValidationError)
def _handle_validation_error(err: ServiceValidationError):
    return jsonify({"ok": False, "error": err.message, "field": err.field}), err.status_code


@api_bp.get("/audit-logs")
def api_audit_logs():
    result = list_audit_logs(
        drama_id=_integer_arg("drama_id"), **audit_filters(request.args),
        page=_integer_arg("page", 1), per_page=_page_size(),
    )
    return jsonify(ok=True, **result)


@api_bp.get("/audit-logs/export.csv")
def api_export_audit_logs_csv():
    records = list_audit_logs(drama_id=_integer_arg("drama_id"), per_page=None, **audit_filters(request.args))
    headers = ["事件编号", "变更时间（UTC）", "对象", "动作", "剧目编号", "剧名", "经办人", "变更摘要", "档案状态"]
    rows = (
        (r["id"], r["created_at"], ENTITY_LABELS[r["entity_type"]], ACTION_LABELS[r["action"]],
         r["drama_code"], r["drama_title"], r["actor"], r["summary"],
         "在库" if r["drama_id"] else "剧目已删 · 快照留存" if r["drama_code"] else "")
        for r in records["data"]
    )
    return _csv_response(csv_text(headers, rows), "audit_logs")


@api_bp.route("/health")
def api_health():
    return jsonify({"ok": True, "service": "FrameLedger", "status": "running"})


# ---------------------------------------------------------------------------
# 1. 短剧 CRUD & CSV 导出 API
# ---------------------------------------------------------------------------

@api_bp.route("/dramas", methods=["GET"])
def api_list_dramas():
    result = list_dramas(
        **catalog_filters(request.args),
        keyword=request.args.get("q", ""),
        genre=request.args.get("genre", ""),
        channel=request.args.get("channel", ""),
        stage=request.args.get("stage", ""),
        studio_id=_integer_arg("studio_id"),
        sort_by=request.args.get("sort", "heat_desc"),
        page=_integer_arg("page", 1),
        per_page=_page_size(),
    )
    return jsonify(
        {
            "ok": True,
            "total": result["total"],
            "page": result["page"],
            "pages": result["pages"],
            "data": [d.to_dict() for d in result["items"]],
        }
    )


@api_bp.route("/dramas", methods=["POST"])
def api_create_drama():
    payload = _json_object()
    drama = create_drama(payload)
    return jsonify({"ok": True, "data": drama.to_dict(include_children=True)}), 201


@api_bp.post("/dramas/historical-backfill")
@api_bp.post("/dramas/<int:drama_id>/historical-backfill")
def api_historical_backfill(drama_id=None):
    """总制片补录历史剧目或订正历史阶段，必填 backfill_reason（至少 6 字）。"""
    drama = backfill_historical_drama(_json_object(), drama_id)
    return jsonify(ok=True, data=drama.to_dict(include_children=True)), 201 if drama_id is None else 200


@api_bp.route("/dramas/<int:drama_id>", methods=["GET"])
def api_get_drama(drama_id: int):
    drama = get_drama_or_404(drama_id)
    return jsonify({"ok": True, "data": drama.to_dict(include_children=True)})


@api_bp.route("/dramas/<int:drama_id>", methods=["PUT", "PATCH"])
def api_update_drama(drama_id: int):
    payload = _json_object()
    drama = update_drama(drama_id, payload, partial=request.method == "PATCH")
    return jsonify({"ok": True, "data": drama.to_dict(include_children=True)})


@api_bp.route("/dramas/<int:drama_id>", methods=["DELETE"])
def api_delete_drama(drama_id: int):
    title = delete_drama(drama_id)
    return jsonify({"ok": True, "deleted_title": title})


@api_bp.route("/dramas/export.csv", methods=["GET"])
def api_export_dramas_csv():
    result = list_dramas(
        **catalog_filters(request.args),
        keyword=request.args.get("q", ""),
        genre=request.args.get("genre", ""),
        channel=request.args.get("channel", ""),
        stage=request.args.get("stage", ""),
        studio_id=_integer_arg("studio_id"),
        sort_by=request.args.get("sort", "heat_desc"),
        per_page=None, include_schedules=False,
    )
    return _csv_response(export_dramas_csv(result["items"]), "hongguo_dramas")


def _csv_response(content, name):
    return Response(content, mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=frameledger_{name}.csv"})


@api_bp.get("/revenues/export.csv")
def api_export_revenues_csv():
    return _csv_response(export_revenues_csv(list_revenues(request.args)["items"]), "revenues")


@api_bp.get("/compliance/export.csv")
def api_export_compliance_csv():
    return _csv_response(export_compliance_csv(list_compliance(request.args)["items"]), "compliance")


# ---------------------------------------------------------------------------
# 2. 承制厂牌 CRUD API
# ---------------------------------------------------------------------------

@api_bp.route("/studios", methods=["GET"])
def api_list_studios():
    return jsonify({"ok": True, "data": [s.to_dict() for s in list_studios(with_metrics=True)]})


@api_bp.route("/studios", methods=["POST"])
def api_create_studio():
    payload = _json_object()
    studio = create_studio(payload)
    return jsonify({"ok": True, "data": studio.to_dict()}), 201


@api_bp.route("/studios/<int:studio_id>", methods=["PUT"])
def api_update_studio(studio_id: int):
    payload = _json_object()
    studio = update_studio(studio_id, payload)
    return jsonify({"ok": True, "data": studio.to_dict()})


@api_bp.route("/studios/<int:studio_id>", methods=["DELETE"])
def api_delete_studio(studio_id: int):
    name = delete_studio(studio_id)
    return jsonify({"ok": True, "deleted_name": name})


# ---------------------------------------------------------------------------
# 3. 拍摄通告 & 成本流水 API
# ---------------------------------------------------------------------------

@api_bp.route("/schedules", methods=["GET"])
def api_list_schedules():
    items = list_schedules(
        status=request.args.get("status", ""),
        drama_id=_integer_arg("drama_id"),
    )
    return jsonify({"ok": True, "data": [s.to_dict() for s in items]})


@api_bp.route("/schedules", methods=["POST"])
def api_create_schedule():
    payload = _json_object()
    drama_id = payload.get("drama_id")
    if not drama_id:
        raise ServiceValidationError("缺少 drama_id 参数", field="drama_id")
    schedule = create_schedule(_parse_int(drama_id, "所属剧目", 1, 2**63 - 1), payload)
    return jsonify({"ok": True, "data": schedule.to_dict()}), 201


@api_bp.route("/schedules/<int:schedule_id>", methods=["PATCH"])
def api_patch_schedule(schedule_id: int):
    payload = _json_object()
    schedule = update_schedule_status(schedule_id, payload.get("status", ""))
    return jsonify({"ok": True, "data": schedule.to_dict()})


@api_bp.route("/schedules/<int:schedule_id>", methods=["DELETE"])
def api_delete_schedule(schedule_id: int):
    drama_id = delete_schedule(schedule_id)
    return jsonify({"ok": True, "drama_id": drama_id})


@api_bp.route("/dramas/<int:drama_id>/budget-entries", methods=["POST"])
def api_create_budget_entry(drama_id: int):
    payload = _json_object()
    entry = create_budget_entry(drama_id, payload)
    drama = get_drama_or_404(drama_id)
    return jsonify(
        {
            "ok": True,
            "data": entry.to_dict(),
            "drama_metrics": {
                "actual_cost": drama.actual_cost,
                "overrun_rate": drama.overrun_rate,
                "net_roi": drama.net_roi, **drama.return_metrics(),
                **drama.regulatory_metrics(),
            },
        }
    ), 201


@api_bp.route("/budget-entries/<int:entry_id>", methods=["DELETE"])
def api_delete_budget_entry(entry_id: int):
    drama_id = delete_budget_entry(entry_id)
    drama = get_drama_or_404(drama_id)
    return jsonify(
        {
            "ok": True,
            "drama_id": drama_id,
            "drama_metrics": {
                "actual_cost": drama.actual_cost,
                "overrun_rate": drama.overrun_rate,
                "net_roi": drama.net_roi, **drama.return_metrics(),
                **drama.regulatory_metrics(),
            },
        }
    )


@api_bp.get("/revenues")
def api_revenues():
    result = list_revenues(request.args)
    return jsonify(ok=True, total=len(result["items"]), data=[e.to_dict() for e in result["items"]],
                   summary=result["summary"], global_summary=result["global_summary"])


@api_bp.post("/dramas/<int:drama_id>/revenue-entries")
def api_create_revenue_entry(drama_id: int):
    entry = create_revenue_entry(drama_id, _json_object())
    return jsonify(ok=True, data=entry.to_dict(), drama_metrics=entry.drama.revenue_metrics(),
                   return_metrics=entry.drama.return_metrics()), 201


@api_bp.patch("/revenue-entries/<int:entry_id>")
def api_patch_revenue_entry(entry_id: int):
    entry = update_revenue_status(entry_id, _json_object())
    return jsonify(ok=True, data=entry.to_dict(), drama_metrics=entry.drama.revenue_metrics(),
                   return_metrics=entry.drama.return_metrics())


@api_bp.delete("/revenue-entries/<int:entry_id>")
def api_delete_revenue_entry(entry_id: int):
    drama = delete_revenue_entry(entry_id)
    return jsonify(ok=True, drama_id=drama.id, drama_metrics=drama.revenue_metrics(),
                   return_metrics=drama.return_metrics())


@api_bp.get("/compliance")
def api_list_compliance():
    result = list_compliance(request.args)
    return jsonify(ok=True, total=len(result["items"]), data=result["items"],
                   summary=result["summary"], blocked_alerts=result["blocked_alerts"])


@api_bp.put("/compliance/<int:drama_id>")
def api_update_compliance(drama_id: int):
    audit = update_compliance(drama_id, _json_object())
    return jsonify(ok=True, data=audit.to_dict())


@api_bp.route("/analytics/overview", methods=["GET"])
def api_analytics_overview():
    data = get_dashboard_analytics(
        genre=request.args.get("genre", "").strip(),
        channel=request.args.get("channel", "").strip(),
        stage=request.args.get("stage", "").strip(),
    )
    return jsonify({"ok": True, "data": data})


@api_bp.route("/analytics/drama/<int:drama_id>", methods=["GET"])
def api_analytics_drama(drama_id: int):
    drama = get_drama_or_404(drama_id)
    return jsonify(
        {
            "ok": True,
            "data": {
                "drama": drama.to_dict(),
                "breakdown": get_drama_cost_breakdown(drama),
                "efc": compute_drama_efc(drama),
            },
        }
    )


@api_bp.get("/analytics/drama/<int:drama_id>/financial-flow")
def api_drama_financial_flow(drama_id: int):
    drama = get_drama_or_404(drama_id)
    return jsonify(
        ok=True,
        data={
            "efc": compute_drama_efc(drama),
            "flow": build_drama_financial_flow(drama),
        },
    )


@api_bp.get("/export/workbook.xlsx")
def api_export_workbook_xlsx():
    payload = build_financial_workbook_xlsx(
        genre=request.args.get("genre", "").strip(),
        channel=request.args.get("channel", "").strip(),
        stage=request.args.get("stage", "").strip(),
    )
    return Response(
        payload,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=frameledger_financial_workbook.xlsx"},
    )


@api_bp.get("/export/audit-pack.zip")
def api_export_audit_pack_zip():
    payload = build_audit_archive_zip(
        genre=request.args.get("genre", "").strip(),
        channel=request.args.get("channel", "").strip(),
        stage=request.args.get("stage", "").strip(),
    )
    return Response(
        payload,
        mimetype="application/zip",
        headers={"Content-Disposition": "attachment; filename=frameledger_audit_pack.zip"},
    )


# ---------------------------------------------------------------------------
# 4. 红果全网短剧检索、全周期流水精算与一键入库 API
# ---------------------------------------------------------------------------

@api_bp.get("/hongguo/showcase")
def api_hongguo_showcase():
    limit = _integer_arg("limit", 12, 40)
    return jsonify(ok=True, data=get_hongguo_showcase(limit=limit))


@api_bp.get("/hongguo/search")
def api_hongguo_search():
    q = request.args.get("q", "").strip()
    if len(q) > 80:
        raise ServiceValidationError("搜索关键词不能超过 80 个字符", field="q")
    limit = _integer_arg("limit", 10, 30)
    data = search_hongguo_dramas(q, limit=limit)
    return jsonify(ok=True, data=data)


@api_bp.post("/hongguo/estimate")
def api_hongguo_estimate():
    payload = _json_object()
    result = estimate_drama_ledger(payload)
    return jsonify(ok=True, data=result)


@api_bp.post("/hongguo/import")
def api_hongguo_import():
    payload = _json_object()
    drama = import_estimated_drama(payload)
    return jsonify(ok=True, data=drama.to_dict(include_children=True)), 201


# ---------------------------------------------------------------------------
# 5. v4.0 统计诊断简报、盈亏平衡沙盘、竞品对比、核销转实盘、批量导入与 Ctrl+K 检索 API
# ---------------------------------------------------------------------------

@api_bp.get("/analytics/report.md")
def api_analytics_report_md():
    data = get_dashboard_analytics(
        genre=request.args.get("genre", "").strip(),
        channel=request.args.get("channel", "").strip(),
        stage=request.args.get("stage", "").strip(),
    )
    md = render_diagnostics_markdown(data)
    return Response(
        md,
        mimetype="text/markdown; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=frameledger_diagnostics_report.md"},
    )


@api_bp.post("/analytics/sandbox")
def api_analytics_sandbox():
    return jsonify(ok=True, data=compute_breakeven_sandbox(_json_object()))


@api_bp.get("/compare")
def api_compare_dramas():
    raw = request.args.get("ids", "").strip()
    ids = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        ids.append(_parse_int(part, "剧目编号", 1, 2**63 - 1, field="ids"))
    return jsonify(ok=True, data=build_drama_comparison(ids))


@api_bp.get("/quick-search")
def api_quick_search():
    q = request.args.get("q", "").strip()
    if len(q) > 80:
        raise ServiceValidationError("搜索词不能超过 80 字符", field="q")
    return jsonify(ok=True, data=quick_search_workspace(q))


@api_bp.patch("/budget-entries/<int:entry_id>/reconcile")
def api_reconcile_budget(entry_id: int):
    entry = reconcile_budget_entry(entry_id, _json_object())
    drama = entry.drama
    return jsonify(
        ok=True,
        data=entry.to_dict(),
        drama_metrics={
            "actual_cost": drama.actual_cost,
            "overrun_rate": drama.overrun_rate,
            "net_roi": drama.net_roi, **drama.return_metrics(),
            **drama.regulatory_metrics(),
        },
    )


@api_bp.patch("/revenue-entries/<int:entry_id>/reconcile")
def api_reconcile_revenue(entry_id: int):
    entry = reconcile_revenue_entry(entry_id, _json_object())
    return jsonify(ok=True, data=entry.to_dict(), drama_metrics=entry.drama.revenue_metrics(),
                   return_metrics=entry.drama.return_metrics())


@api_bp.get("/batch-import/template/<kind>.csv")
def api_batch_import_template(kind: str):
    content = build_template_csv(kind)
    return _csv_response(content, f"template_{kind}")


def _extract_batch_csv_payload() -> tuple[str, str | bytes]:
    if request.is_json:
        payload = _json_object()
        kind = str(payload.get("kind") or "").strip()
        csv_body = str(payload.get("csv_text") or "")
        return kind, csv_body
    kind = request.form.get("kind", "").strip()
    file_obj = request.files.get("file")
    if file_obj and file_obj.filename:
        return kind, file_obj.read()
    return kind, request.form.get("csv_text", "")


@api_bp.post("/batch-import/preview")
def api_batch_import_preview():
    kind, raw = _extract_batch_csv_payload()
    return jsonify(ok=True, data=preview_csv_import(kind, raw))


@api_bp.post("/batch-import/commit")
def api_batch_import_commit():
    kind, raw = _extract_batch_csv_payload()
    return jsonify(ok=True, data=commit_csv_import(kind, raw)), 201


# ---------------------------------------------------------------------------
# 6. v5.0 制片看板门禁流转、右侧速览抽屉、甘特冲突侦测、厂牌星图与红果增量同步 API
# ---------------------------------------------------------------------------

@api_bp.patch("/dramas/<int:drama_id>/stage")
def api_transition_drama_stage(drama_id: int):
    payload = _json_object()
    target_stage = str(payload.get("stage") or "").strip()
    actor = str(payload.get("actor") or "制片看板").strip()[:40] or "制片看板"
    drama = transition_drama_stage(drama_id, target_stage, actor=actor)
    return jsonify(ok=True, data=drama.to_dict())


@api_bp.get("/dramas/<int:drama_id>/quick-peek")
def api_drama_quick_peek(drama_id: int):
    return jsonify(ok=True, data=build_drama_quick_peek(drama_id))


@api_bp.get("/schedules/gantt")
def api_schedules_gantt():
    status = request.args.get("status", "").strip()
    drama_id = _integer_arg("drama_id")
    return jsonify(ok=True, data=build_schedule_gantt_and_conflicts(status=status, drama_id=drama_id))


@api_bp.get("/studios/network")
def api_studios_network():
    return jsonify(ok=True, data=build_studio_network_graph())


@api_bp.post("/hongguo/sync")
def api_hongguo_sync():
    return jsonify(ok=True, data=sync_hongguo_catalog_incremental())


# ---------------------------------------------------------------------------
# 7. v5.0 双模 AI 制片参谋、多角色 RBAC 演示鉴权、OpenAPI 契约与受保护沙盒复位 API
# ---------------------------------------------------------------------------

@api_bp.post("/advisor/ask")
def api_advisor_ask():
    """双模制片财务参谋问数（默认离线 SQLite 量化直查，配 Key 自动增强真 LLM）。"""
    payload = _json_object()
    return jsonify(ok=True, data=ask_production_advisor(str(payload.get("question") or "")))


@api_bp.get("/auth/role")
def api_get_role():
    """查询当前会话演示 RBAC 角色与全部可选角色清单。"""
    return jsonify(ok=True, data={"current": get_current_role_info(), "roles": list(RBAC_ROLES.values())})


@api_bp.post("/auth/role")
def api_set_role():
    """一键切换当前会话演示 RBAC 角色（总制片 / 财务会计 / 合规审片员 / 只读评委）。"""
    payload = _json_object()
    try:
        info = set_current_role(str(payload.get("role") or ""))
    except ValueError as err:
        raise ServiceValidationError(str(err), field="role") from err
    return jsonify(ok=True, data={"current": info})


@api_bp.get("/openapi.json")
def api_openapi_spec():
    """自省输出完整 OpenAPI 3.0 风格 REST API 契约清单。"""
    return jsonify(build_openapi_catalog(current_app))


@api_bp.post("/demo/reset")
def api_demo_reset():
    """受总制片 RBAC + 二次确认口令保护的一键沙盒数据复位接口。"""
    payload = _json_object()
    if str(payload.get("confirm") or "").strip().upper() != "RESET":
        raise ServiceValidationError("二次确认口令错误，请提交 confirm='RESET' 执行沙盒复位", field="confirm")
    role_info = get_current_role_info()
    return jsonify(ok=True, data=reset_demo_database_safely(actor=role_info["label"]))
