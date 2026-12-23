"""RESTful JSON API 蓝图：支撑前后端联动、动态图表实时聚合查询、CSV 导出与自动化测试。"""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from src.services.analytics_service import get_dashboard_analytics, get_drama_cost_breakdown
from src.services.drama_service import (
    ServiceValidationError,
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
    update_drama,
    update_schedule_status,
    update_studio,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.errorhandler(ServiceValidationError)
def _handle_validation_error(err: ServiceValidationError):
    return jsonify({"ok": False, "error": err.message, "field": err.field}), err.status_code


@api_bp.route("/health")
def api_health():
    return jsonify({"ok": True, "service": "FrameLedger", "status": "running"})


# ---------------------------------------------------------------------------
# 1. 短剧 CRUD & CSV 导出 API
# ---------------------------------------------------------------------------

@api_bp.route("/dramas", methods=["GET"])
def api_list_dramas():
    result = list_dramas(
        keyword=request.args.get("q", ""),
        genre=request.args.get("genre", ""),
        channel=request.args.get("channel", ""),
        stage=request.args.get("stage", ""),
        studio_id=request.args.get("studio_id", type=int),
        sort_by=request.args.get("sort", "heat_desc"),
        page=request.args.get("page", 1, type=int),
        per_page=request.args.get("per_page", 50, type=int),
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
    payload = request.get_json(silent=True) or {}
    drama = create_drama(payload)
    return jsonify({"ok": True, "data": drama.to_dict(include_children=True)}), 201


@api_bp.route("/dramas/<int:drama_id>", methods=["GET"])
def api_get_drama(drama_id: int):
    drama = get_drama_or_404(drama_id)
    return jsonify({"ok": True, "data": drama.to_dict(include_children=True)})


@api_bp.route("/dramas/<int:drama_id>", methods=["PUT", "PATCH"])
def api_update_drama(drama_id: int):
    payload = request.get_json(silent=True) or {}
    drama = update_drama(drama_id, payload)
    return jsonify({"ok": True, "data": drama.to_dict(include_children=True)})


@api_bp.route("/dramas/<int:drama_id>", methods=["DELETE"])
def api_delete_drama(drama_id: int):
    title = delete_drama(drama_id)
    return jsonify({"ok": True, "deleted_title": title})


@api_bp.route("/dramas/export.csv", methods=["GET"])
def api_export_dramas_csv():
    result = list_dramas(
        keyword=request.args.get("q", ""),
        genre=request.args.get("genre", ""),
        channel=request.args.get("channel", ""),
        stage=request.args.get("stage", ""),
        studio_id=request.args.get("studio_id", type=int),
        sort_by=request.args.get("sort", "heat_desc"),
        per_page=None,
    )
    csv_text = export_dramas_csv(result["items"])
    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=frameledger_hongguo_dramas.csv"},
    )


# ---------------------------------------------------------------------------
# 2. 承制厂牌 CRUD API
# ---------------------------------------------------------------------------

@api_bp.route("/studios", methods=["GET"])
def api_list_studios():
    return jsonify({"ok": True, "data": [s.to_dict() for s in list_studios()]})


@api_bp.route("/studios", methods=["POST"])
def api_create_studio():
    payload = request.get_json(silent=True) or {}
    studio = create_studio(payload)
    return jsonify({"ok": True, "data": studio.to_dict()}), 201


@api_bp.route("/studios/<int:studio_id>", methods=["PUT"])
def api_update_studio(studio_id: int):
    payload = request.get_json(silent=True) or {}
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
        drama_id=request.args.get("drama_id", type=int),
    )
    return jsonify({"ok": True, "data": [s.to_dict() for s in items]})


@api_bp.route("/schedules", methods=["POST"])
def api_create_schedule():
    payload = request.get_json(silent=True) or {}
    drama_id = payload.get("drama_id")
    if not drama_id:
        raise ServiceValidationError("缺少 drama_id 参数", field="drama_id")
    schedule = create_schedule(int(drama_id), payload)
    return jsonify({"ok": True, "data": schedule.to_dict()}), 201


@api_bp.route("/schedules/<int:schedule_id>", methods=["PATCH"])
def api_patch_schedule(schedule_id: int):
    payload = request.get_json(silent=True) or {}
    schedule = update_schedule_status(schedule_id, payload.get("status", ""))
    return jsonify({"ok": True, "data": schedule.to_dict()})


@api_bp.route("/schedules/<int:schedule_id>", methods=["DELETE"])
def api_delete_schedule(schedule_id: int):
    drama_id = delete_schedule(schedule_id)
    return jsonify({"ok": True, "drama_id": drama_id})


@api_bp.route("/dramas/<int:drama_id>/budget-entries", methods=["POST"])
def api_create_budget_entry(drama_id: int):
    payload = request.get_json(silent=True) or {}
    entry = create_budget_entry(drama_id, payload)
    drama = get_drama_or_404(drama_id)
    return jsonify(
        {
            "ok": True,
            "data": entry.to_dict(),
            "drama_metrics": {
                "actual_cost": drama.actual_cost,
                "overrun_rate": drama.overrun_rate,
                "net_roi": drama.net_roi,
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
                "net_roi": drama.net_roi,
            },
        }
    )


# ---------------------------------------------------------------------------
# 4. 动态可视化聚合数据接口（实时响应 SQLite 变化）
# ---------------------------------------------------------------------------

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
            },
        }
    )
