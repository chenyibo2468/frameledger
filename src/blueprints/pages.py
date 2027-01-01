"""页面视图蓝图：负责 10 个独立 HTML 页面的渲染与表单 CRUD 交互闭环。"""

from __future__ import annotations

from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for

from src.security import _safe_redirect_target, get_current_role_info, set_current_role
from src.services.advisor_service import build_openapi_catalog
from src.services.cover_service import normalize_cover_path, resolve_cover_file, save_uploaded_cover
from src.services.hongguo_service import get_hongguo_showcase, search_hongguo_dramas
from src.services.intelligence_service import (
    SLIDER_MAX_HEAT,
    BUSINESS_MODEL_CHOICES,
    build_drama_comparison,
    compute_drama_efc,
)
from src.services.reconcile_service import reconcile_budget_entry, reconcile_revenue_entry
from src.models import (
    aggregate_returns,
    AI_PROOFS,
    AUDIT_CHECKS,
    AUDIT_STATUSES,
    REGULATORY_TIERS,
    REVENUE_CHANNELS,
    REVENUE_STATUSES,
    BUDGET_CATEGORY_CHOICES,
    CHANNEL_CHOICES,
    GENRE_CHOICES,
    SCHEDULE_STATUS_CHOICES,
    STAGE_CHOICES,
    TIER_CHOICES,
    Drama,
)
from src.services.analytics_service import get_drama_cost_breakdown, get_home_summary
from src.services.audit_service import ACTION_LABELS, ENTITY_LABELS, audit_filters, audit_summary, list_audit_logs
from src.services.compliance_service import compliance_row, list_compliance, update_compliance
from src.services.revenue_service import (
    create_revenue_entry, delete_revenue_entry, list_revenues, update_revenue_status,
)
from src.services.schedule_intel_service import build_call_sheet_data, build_schedule_gantt_and_conflicts
from src.services.drama_service import (
    COVER_PALETTES,
    ServiceValidationError,
    backfill_historical_drama,
    _parse_int,
    catalog_filters,
    schedule_status_counts,
    create_budget_entry,
    create_drama,
    create_schedule,
    create_studio,
    delete_budget_entry,
    delete_drama,
    delete_schedule,
    delete_studio,
    get_drama_or_404,
    list_dramas,
    list_schedules,
    list_studios,
    next_drama_code,
    update_drama,
    update_schedule_status,
    update_studio,
)

pages_bp = Blueprint("pages", __name__)


@pages_bp.before_request
def _check_path_ids():
    if any(isinstance(v, int) and not 0 < v < 2**63 for v in request.view_args.values()):
        return render_template("error.html", code=404, message="编号超出有效范围，请从台账重新选择。"), 404


def _positive_int(source, key, default=None):
    raw = source.get(key)
    if raw in (None, ""):
        return default
    try:
        return _parse_int(raw, "页码" if key == "page" else "编号", 1, 2**63 - 1)
    except ServiceValidationError as err:
        flash(err.message, "error")
        return default


@pages_bp.route("/")
def index():
    """页面 1：策展总览首页。"""
    summary = get_home_summary()
    return render_template("index.html", summary=summary, active_nav="home")


@pages_bp.get("/media/covers/<path:rel_path>")
def media_cover(rel_path: str):
    """同源安全供应本地电影海报、上传海报与红果缓存海报，严格遵守 CSP img-src 'self'。"""
    file_path = resolve_cover_file(rel_path)
    if file_path is None:
        abort(404)
    resp = send_file(file_path, conditional=True, max_age=86400)
    resp.headers.setdefault("Cache-Control", "public, max-age=86400")
    return resp


@pages_bp.get("/discover")
def discover_hongguo():
    """页面 11：红果全网短剧直通检索与全周期流水精算工作台。"""
    query = request.args.get("q", "").strip()
    showcase = get_hongguo_showcase(limit=10)
    studios = list_studios()
    initial_search = search_hongguo_dramas(query, limit=10) if query else None
    return render_template(
        "discover.html",
        query=query,
        showcase=showcase,
        initial_search=initial_search,
        studios=studios,
        genres=GENRE_CHOICES,
        channels=CHANNEL_CHOICES,
        stages=STAGE_CHOICES,
        active_nav="discover",
    )


@pages_bp.get("/compare")
def compare_dramas():
    """页面 12：多剧横向竞品对标工作台（支持 2~3 部剧同屏成本、雷达与单集效率对比）。"""
    all_dramas = Drama.query.order_by(Drama.hongguo_heat.desc(), Drama.id.asc()).all()
    raw_ids = request.args.get("ids", "").strip()
    selected_ids: list[int] = []
    if raw_ids:
        for part in raw_ids.split(","):
            part = part.strip()
            if part.isdecimal() and 0 < int(part) < 2**63:
                selected_ids.append(int(part))
    if len(selected_ids) < 2 and len(all_dramas) >= 2:
        selected_ids = [all_dramas[0].id, all_dramas[1].id]
    comparison = None
    if len(selected_ids) >= 2:
        try:
            comparison = build_drama_comparison(selected_ids[:3])
        except ServiceValidationError as err:
            flash(err.message, "error")
    return render_template(
        "compare.html",
        all_dramas=all_dramas,
        selected_ids=selected_ids[:3],
        comparison=comparison,
        active_nav="dramas",
    )


@pages_bp.get("/batch-import")
def batch_import_page():
    """页面 13：财务 CSV 批量预检（Dry-Run）与原子导入向导。"""
    return render_template("batch_import.html", active_nav="revenues")


@pages_bp.post("/budget-entries/<int:entry_id>/reconcile")
def budget_reconcile_post(entry_id: int):
    """将单笔模型推演成本流水核销转为实盘凭证。"""
    try:
        entry = reconcile_budget_entry(entry_id, request.form.to_dict())
        flash(f"已将「{entry.category}」{entry.actual_amount:.2f} 万元核销转为实盘凭证，已重算全剧实支、分账收入倍数与净投资回报率", "success")
        return redirect(url_for("pages.drama_detail", drama_id=entry.drama_id) + "#budget-panel")
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(_safe_redirect_target(request.form.get("next"), url_for("pages.dramas_list")))


@pages_bp.post("/revenue-entries/<int:entry_id>/reconcile")
def revenue_reconcile_post(entry_id: int):
    """将单笔模型推演回款流水核销转为实盘银行对账凭证。"""
    try:
        entry = reconcile_revenue_entry(entry_id, request.form.to_dict())
        flash(f"已将 {entry.settlement_month}「{entry.channel_type}」{entry.amount:.2f} 万元核销转为实盘凭证", "success")
        return redirect(url_for("pages.drama_detail", drama_id=entry.drama_id) + "#revenue-panel")
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(_safe_redirect_target(request.form.get("next"), url_for("pages.revenues")))


@pages_bp.route("/dramas")
def dramas_list():
    """页面 2：红果短剧片单库与多维检索。"""
    keyword = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    channel = request.args.get("channel", "").strip()
    stage = request.args.get("stage", "").strip()
    sort_by = request.args.get("sort", "heat_desc").strip()
    view_mode = request.args.get("view", "grid").strip()
    studio_id = _positive_int(request.args, "studio_id")
    page = _positive_int(request.args, "page", 1)

    try:
        extra = catalog_filters(request.args)
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(url_for("pages.dramas_list"))
    safe_view = view_mode if view_mode in ("grid", "table", "board") else "grid"
    result = list_dramas(
        **extra, include_schedules=False, include_revenues=False,
        keyword=keyword,
        genre=genre,
        channel=channel,
        stage=stage,
        studio_id=studio_id,
        sort_by=sort_by,
        page=1 if safe_view == "board" else page,
        per_page=None if safe_view == "board" else 9,
    )
    board_columns = {st: [] for st in STAGE_CHOICES}
    if safe_view == "board":
        for d in result["items"]:
            board_columns.setdefault(d.stage, []).append(d)
    studios = list_studios()
    return render_template(
        "dramas.html",
        result=result,
        board_columns=board_columns,
        tiers=REGULATORY_TIERS,
        extra=extra,
        query_args={key: request.args[key] for key in (*extra, "q", "genre", "channel", "stage", "studio_id", "sort")
                    if request.args.get(key) and (key != "studio_id" or studio_id)},
        studios=studios,
        filters={
            "q": keyword,
            "genre": genre,
            "channel": channel,
            "stage": stage,
            "studio_id": studio_id or "",
            "sort": sort_by,
            "view": safe_view,
        },
        genres=GENRE_CHOICES,
        channels=CHANNEL_CHOICES,
        stages=STAGE_CHOICES,
        active_nav="dramas",
    )


@pages_bp.route("/dramas/new", methods=["GET", "POST"])
def drama_create():
    """页面 4A：立项新建短剧工作台。"""
    studios = list_studios()
    form_data = {
        "drama_code": next_drama_code(),
        "episodes": 80,
        "min_episode_seconds": 75,
        "has_ai_content": False,
        "genre": "甜宠",
        "channel": "女频",
        "stage": "筹备立项",
        "start_date": date.today().isoformat(),
        "budget_planned": "55.0",
        "hongguo_heat": "0",
        "favorites_count": "0",
        "revenue_actual": "0.0",
        "cover_palette": "cinnabar",
        "cover_path": "",
        "cover_source": "svg_slate",
    }
    error_field = None

    if request.method == "POST":
        form_data = request.form.to_dict()
        try:
            cover_file = request.files.get("cover_file")
            if cover_file and cover_file.filename:
                form_data["cover_path"] = save_uploaded_cover(cover_file)
                form_data["cover_source"] = "uploaded"
            elif form_data.get("cover_mode") == "svg_slate":
                form_data["cover_path"] = ""
                form_data["cover_source"] = "svg_slate"
            drama = create_drama(form_data)
            flash(f"已保存立项：《{drama.title}》（{drama.drama_code}）", "success")
            return redirect(url_for("pages.drama_detail", drama_id=drama.id))
        except ServiceValidationError as err:
            error_field = err.field
            flash(err.message, "error")

    return render_template(
        "drama_form.html",
        mode="create",
        drama=None,
        form_data=form_data,
        error_field=error_field,
        studios=studios,
        genres=GENRE_CHOICES,
        channels=CHANNEL_CHOICES,
        stages=STAGE_CHOICES,
        cover_palettes=COVER_PALETTES,
        active_nav="dramas",
    ), 400 if error_field == "stage" else 200


@pages_bp.post("/dramas/historical-backfill")
@pages_bp.post("/dramas/<int:drama_id>/historical-backfill")
def historical_backfill_post(drama_id=None):
    try:
        data = request.form.to_dict()
        cover_file = request.files.get("cover_file")
        if drama_id is None and cover_file and cover_file.filename:
            data.update(cover_path=save_uploaded_cover(cover_file), cover_source="uploaded")
        drama = backfill_historical_drama(data, drama_id)
    except ServiceValidationError as err:
        return render_template("error.html", code=err.status_code, message=err.message), err.status_code
    flash(f"已补录《{drama.title}》的历史阶段，提审状态仍按备案核验。", "success")
    return redirect(url_for("pages.drama_detail", drama_id=drama.id))


@pages_bp.route("/dramas/<int:drama_id>")
def drama_detail(drama_id: int):
    """页面 3：单剧深度档案、拍摄通告与成本核算工作台。"""
    try:
        drama = get_drama_or_404(drama_id)
    except ServiceValidationError:
        return render_template("error.html", code=404, message="未找到该短剧档案，可能已被移除。"), 404

    cost_breakdown = get_drama_cost_breakdown(drama)
    efc_report = compute_drama_efc(drama)
    next_day = max((s.shoot_day for s in drama.schedules), default=0) + 1
    return render_template(
        "drama_detail.html",
        drama=drama,
        cost_breakdown=cost_breakdown,
        efc=efc_report,
        business_models=BUSINESS_MODEL_CHOICES,
        slider_max_heat=SLIDER_MAX_HEAT,
        stages=STAGE_CHOICES,
        checks=AUDIT_CHECKS,
        audit=compliance_row(drama),
        proofs=AI_PROOFS,
        entities=ENTITY_LABELS, actions=ACTION_LABELS,
        audit_logs=list_audit_logs(drama_id=drama.id, per_page=20)["data"],
        next_shoot_day=next_day,
        today_str=date.today().isoformat(),
        schedule_statuses=SCHEDULE_STATUS_CHOICES,
        budget_categories=BUDGET_CATEGORY_CHOICES,
        revenue_channels=REVENUE_CHANNELS,
        revenue_statuses=REVENUE_STATUSES,
        active_nav="dramas",
    )


@pages_bp.route("/dramas/<int:drama_id>/edit", methods=["GET", "POST"])
def drama_edit(drama_id: int):
    """页面 4B：编辑既有短剧档案工作台。"""
    try:
        drama = get_drama_or_404(drama_id)
    except ServiceValidationError:
        return render_template("error.html", code=404, message="未找到待编辑的短剧档案。"), 404

    studios = list_studios()
    error_field = None
    form_data = {
        "drama_code": drama.drama_code,
        "title": drama.title,
        "genre": drama.genre,
        "channel": drama.channel,
        "episodes": drama.episodes,
        "min_episode_seconds": drama.min_episode_seconds,
        "has_ai_content": drama.has_ai_content,
        "stage": drama.stage,
        "is_special": drama.is_special,
        "start_date": drama.start_date.isoformat() if drama.start_date else "",
        "release_date": drama.release_date.isoformat() if drama.release_date else "",
        "budget_planned": f"{drama.budget_planned:.2f}",
        "hongguo_heat": drama.hongguo_heat,
        "favorites_count": drama.favorites_count,
        "revenue_actual": f"{drama.revenue_actual:.2f}",
        "studio_id": drama.studio_id,
        "logline": drama.logline,
        "cover_palette": drama.cover_palette,
        "cover_path": drama.cover_path,
        "cover_source": drama.cover_source,
    }

    if request.method == "POST":
        form_data = request.form.to_dict()
        try:
            cover_file = request.files.get("cover_file")
            if cover_file and cover_file.filename:
                form_data["cover_path"] = save_uploaded_cover(cover_file)
                form_data["cover_source"] = "uploaded"
            elif form_data.get("cover_mode") == "svg_slate":
                form_data["cover_path"] = ""
                form_data["cover_source"] = "svg_slate"
            else:
                # 保留原海报，不因编辑文本字段覆盖掉已有封面
                kept = normalize_cover_path(drama.cover_path)
                form_data["cover_path"] = kept
                form_data["cover_source"] = drama.cover_source if kept else "svg_slate"
            updated = update_drama(drama.id, form_data)
            flash(f"已更新档案：《{updated.title}》", "success")
            return redirect(url_for("pages.drama_detail", drama_id=updated.id))
        except ServiceValidationError as err:
            error_field = err.field
            form_data.setdefault("cover_path", drama.cover_path)
            form_data.setdefault("cover_source", drama.cover_source)
            flash(err.message, "error")

    return render_template(
        "drama_form.html",
        mode="edit",
        drama=drama,
        form_data=form_data,
        error_field=error_field,
        studios=studios,
        genres=GENRE_CHOICES,
        channels=CHANNEL_CHOICES,
        stages=STAGE_CHOICES,
        cover_palettes=COVER_PALETTES,
        active_nav="dramas",
    ), 400 if error_field == "stage" else 200


@pages_bp.route("/dramas/<int:drama_id>/delete", methods=["POST"])
def drama_delete_post(drama_id: int):
    """删除剧目及其关联通告与成本流水。"""
    try:
        title = delete_drama(drama_id)
        flash(f"已删除短剧《{title}》及其关联通告、成本流水、回款流水与合规备案", "success")
    except ServiceValidationError as err:
        flash(err.message, "error")
    return redirect(url_for("pages.dramas_list"))


@pages_bp.route("/dramas/<int:drama_id>/schedules", methods=["POST"])
def drama_add_schedule(drama_id: int):
    """在单剧详情页新增一条分日拍摄通告。"""
    try:
        sch = create_schedule(drama_id, request.form.to_dict())
        flash(f"已登记 Day {sch.shoot_day} 拍摄通告（{sch.scene_range}）", "success")
    except ServiceValidationError as err:
        flash(err.message, "error")
    return redirect(url_for("pages.drama_detail", drama_id=drama_id) + "#schedules-panel")


@pages_bp.route("/schedules/<int:schedule_id>/status", methods=["POST"])
def schedule_change_status(schedule_id: int):
    """快速切换通告状态（待拍摄/拍摄中/已杀青/延期）。"""
    next_url = _safe_redirect_target(request.form.get("next"), url_for("pages.schedules_board"))
    new_status = request.form.get("status", "").strip()
    try:
        sch = update_schedule_status(schedule_id, new_status)
        flash(f"已更新通告 Day {sch.shoot_day} 状态为「{sch.status}」", "success")
    except ServiceValidationError as err:
        flash(err.message, "error")
    return redirect(next_url)


@pages_bp.route("/schedules/<int:schedule_id>/delete", methods=["POST"])
def schedule_delete_post(schedule_id: int):
    """删除一条拍摄通告。"""
    next_url = request.form.get("next")
    try:
        drama_id = delete_schedule(schedule_id)
        flash("已删除该条拍摄通告", "success")
        return redirect(_safe_redirect_target(next_url, url_for("pages.drama_detail", drama_id=drama_id)))
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(_safe_redirect_target(next_url, url_for("pages.schedules_board")))


@pages_bp.route("/dramas/<int:drama_id>/budget-entries", methods=["POST"])
def drama_add_budget(drama_id: int):
    """在单剧详情页登记一笔成本支出流水，自动重算总实支与超支率。"""
    try:
        entry = create_budget_entry(drama_id, request.form.to_dict())
        flash(
            f"已入账「{entry.category}」实支 {entry.actual_amount:.2f} 万元，已同步重算预算执行率、分账收入倍数与净投资回报率",
            "success",
        )
    except ServiceValidationError as err:
        flash(err.message, "error")
    return redirect(url_for("pages.drama_detail", drama_id=drama_id) + "#budget-panel")


@pages_bp.route("/budget-entries/<int:entry_id>/delete", methods=["POST"])
def budget_delete_post(entry_id: int):
    """删除一笔成本流水并同步回算单剧支出。"""
    try:
        drama_id = delete_budget_entry(entry_id)
        flash("已撤销该笔成本流水并重新核算总实支", "success")
        return redirect(url_for("pages.drama_detail", drama_id=drama_id) + "#budget-panel")
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(url_for("pages.dramas_list"))


def _revenue_filters():
    """登记、状态切换、撤销和 CSV 导出沿用同一组台账筛选。"""
    return {k: request.args[k] for k in ("q", "status", "channel_type", "drama_id") if request.args.get(k)}


def _revenue_return(drama_id=None):
    if drama_id and request.form.get("source") != "ledger":
        return redirect(url_for("pages.drama_detail", drama_id=drama_id, _anchor="revenue-panel"))
    return redirect(url_for("pages.revenues", **_revenue_filters()))


@pages_bp.get("/revenues")
def revenues():
    """页面 9：全局分账回款台账。"""
    try:
        result = list_revenues(request.args)
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(url_for("pages.revenues"))
    return render_template(
        "revenues.html", **result, form_data=request.form, query_args=_revenue_filters(),
        active_nav="revenues", today_str=date.today().isoformat(),
        revenue_channels=REVENUE_CHANNELS, revenue_statuses=REVENUE_STATUSES,
    )


@pages_bp.post("/revenues")
@pages_bp.post("/dramas/<int:drama_id>/revenue-entries")
def drama_add_revenue(drama_id=None):
    target = drama_id or _positive_int(request.form, "drama_id")
    try:
        if not target:
            raise ServiceValidationError("请选择回款所属剧目", "drama_id")
        entry = create_revenue_entry(target, request.form.to_dict())
        flash(f"已登记 {entry.settlement_month}「{entry.channel_type}」{entry.amount:.2f} 万元，"
              "已同步重算总分账、分账收入倍数与净投资回报率", "success")
    except ServiceValidationError as err:
        flash(err.message, "error")
        if drama_id is None:
            return revenues()
    return _revenue_return(drama_id)


@pages_bp.post("/revenue-entries/<int:entry_id>/status")
def revenue_change_status(entry_id: int):
    return_id = _positive_int(request.form, "drama_id")
    if "drama_id" in request.form and not return_id:
        return _revenue_return()
    try:
        entry = update_revenue_status(entry_id, request.form.to_dict())
        flash(f"《{entry.drama.title}》{entry.amount:.2f} 万元回款已更新为「{entry.status}」", "success")
        return _revenue_return(entry.drama_id)
    except ServiceValidationError as err:
        flash(err.message, "error")
        return _revenue_return(return_id)


@pages_bp.post("/revenue-entries/<int:entry_id>/delete")
def revenue_delete_post(entry_id: int):
    try:
        drama = delete_revenue_entry(entry_id)
        flash(f"已撤销《{drama.title}》该笔回款，已同步重算总分账、分账收入倍数与净投资回报率", "success")
        return _revenue_return(drama.id)
    except ServiceValidationError as err:
        flash(err.message, "error")
        return _revenue_return()


@pages_bp.route("/analytics")
def analytics_dashboard():
    """页面 5：红果制片与分账数据洞察看板（7 种实时联动 ECharts 动态图表）。"""
    return render_template(
        "analytics.html",
        returns=aggregate_returns(list_dramas(per_page=None, include_schedules=False, include_revenues=False)["items"]),
        genres=GENRE_CHOICES,
        channels=CHANNEL_CHOICES,
        stages=STAGE_CHOICES,
        active_nav="analytics",
    )


@pages_bp.route("/studios", methods=["GET", "POST"])
def studios_hub():
    """页面 6：承制厂牌与主创团队管理中心（独立 CRUD）。"""
    if request.method == "POST":
        try:
            studio = create_studio(request.form.to_dict())
            flash(f"已登记承制厂牌「{studio.name}」（{studio.tier} 级）", "success")
            return redirect(url_for("pages.studios_hub"))
        except ServiceValidationError as err:
            flash(err.message, "error")

    studios = list_studios(with_metrics=True)
    return render_template(
        "studios.html", form_data=request.form,
        studios=studios,
        tiers=TIER_CHOICES,
        active_nav="studios",
    )


@pages_bp.route("/studios/<int:studio_id>/edit", methods=["POST"])
def studio_edit_post(studio_id: int):
    """更新承制厂牌档案。"""
    try:
        studio = update_studio(studio_id, request.form.to_dict())
        flash(f"已更新厂牌「{studio.name}」信息", "success")
    except ServiceValidationError as err:
        flash(err.message, "error")
        if err.status_code == 400:
            return render_template(
                "studios.html", studios=list_studios(with_metrics=True), tiers=TIER_CHOICES,
                active_nav="studios", edit_id=studio_id, edit_error=err.message, form_data={},
                edit_data={k: v for k, v in request.form.items() if k != "csrf_token"},
            )
    return redirect(url_for("pages.studios_hub"))


@pages_bp.route("/studios/<int:studio_id>/delete", methods=["POST"])
def studio_delete_post(studio_id: int):
    """删除承制厂牌（若仍有关联剧目则拦截提示）。"""
    try:
        name = delete_studio(studio_id)
        flash(f"已移除承制厂牌「{name}」", "success")
    except ServiceValidationError as err:
        flash(err.message, "error")
    return redirect(url_for("pages.studios_hub"))


@pages_bp.route("/schedules", methods=["GET", "POST"])
def schedules_board():
    """页面 7：全局片场通告日历与排期调度中心。"""
    filters = {k: request.args[k] for k in ("status", "drama_id") if request.args.get(k)}
    if request.method == "POST":
        drama_id = _positive_int(request.form, "drama_id")
        if not drama_id:
            flash("请选择通告所属短剧", "error")
        else:
            try:
                sch = create_schedule(drama_id, request.form.to_dict())
                flash(f"已发布通告：Day {sch.shoot_day}（{sch.scene_range}）", "success")
                return redirect(url_for("pages.schedules_board", **filters))
            except ServiceValidationError as err:
                flash(err.message, "error")

    status = request.args.get("status", "").strip()
    drama_id = _positive_int(request.args, "drama_id")
    if not drama_id:
        filters.pop("drama_id", None)
    schedules = list_schedules(status=status, drama_id=drama_id)
    gantt_summary = build_schedule_gantt_and_conflicts(status=status, drama_id=drama_id)
    all_dramas = Drama.query.order_by(Drama.drama_code.desc()).all()

    status_counts = schedule_status_counts()

    return render_template(
        "schedules.html", form_data=request.form, query_args=filters,
        schedules=schedules,
        gantt_summary=gantt_summary,
        conflict_ids=set(gantt_summary["conflict_schedule_ids"]),
        dramas=all_dramas,
        status_counts=status_counts,
        statuses=SCHEDULE_STATUS_CHOICES,
        current_status=status,
        current_drama_id=drama_id or "",
        today_str=date.today().isoformat(),
        active_nav="schedules",
    )


@pages_bp.route("/schedules/<int:schedule_id>/call-sheet")
def schedule_call_sheet(schedule_id: int):
    """电影制片标准每日通告单（Call Sheet）A4 打印页。"""
    try:
        ctx = build_call_sheet_data(schedule_id)
    except ServiceValidationError:
        return render_template("error.html", code=404, message="未找到该拍摄通告。"), 404
    return render_template("call_sheet.html", active_nav="schedules", **ctx)


@pages_bp.route("/api/docs")
@pages_bp.route("/api-docs")
def api_docs_page():
    """离线零依赖交互式 OpenAPI 3.0 接口试验台。"""
    spec = build_openapi_catalog(current_app)
    return render_template("api_docs.html", spec=spec, active_nav="")


@pages_bp.post("/auth/role")
def switch_role_post():
    """页面表单快捷切换演示 RBAC 角色。"""
    role = request.form.get("role", "").strip()
    try:
        info = set_current_role(role)
        flash(f"已切换当前工作身份为「{info['label']}」：{info['scope']}", "success")
    except ValueError:
        flash("无效的角色标识", "error")
    return redirect(_safe_redirect_target(request.form.get("next"), url_for("pages.index")))


@pages_bp.get("/compliance")
def compliance():
    """页面 8：审核台账与越线提级预警。"""
    try:
        result = list_compliance(request.args)
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(url_for("pages.compliance"))
    return render_template(
        "compliance.html", **result, active_nav="compliance",
        statuses=AUDIT_STATUSES, tiers=REGULATORY_TIERS, checks=AUDIT_CHECKS, proofs=AI_PROOFS,
    )


@pages_bp.get("/audit-logs")
def audit_logs():
    """页面 10：跨业务台账检索，保留已移除剧目的历史快照。"""
    filters = audit_filters(request.args)
    try:
        result = list_audit_logs(**filters, page=_positive_int(request.args, "page", 1), per_page=20)
    except ValueError as err:
        flash(str(err), "error")
        return redirect(url_for("pages.audit_logs"))
    return render_template(
        "audit_logs.html", result=result, filters=filters, summary=audit_summary(),
        entities=ENTITY_LABELS, actions=ACTION_LABELS, active_nav="compliance",
    )


@pages_bp.post("/compliance/<int:drama_id>/update")
def compliance_update(drama_id: int):
    data = request.form.to_dict()
    try:
        if not {"filing_code", "reviewer", "audit_status"}.issubset(data):
            raise ServiceValidationError("请完整填写备案号、审核责任人与审核状态")
        data.pop("csrf_token", None)
        # 非 AI 项目的证明区不提交，保留已有归档。
        fields = (*AUDIT_CHECKS, *AI_PROOFS) if "ai_proof_ref" in data else AUDIT_CHECKS
        for field in fields:
            data.setdefault(field, "0")
        audit = update_compliance(drama_id, data)
        flash(f"已更新《{audit.drama.title}》合规档案，当前状态为「{audit.audit_status}」", "success")
    except ServiceValidationError as err:
        flash(err.message, "error")
    filters = {k: request.args[k] for k in ("q", "tier", "status", "warning", "rectify", "blocked", "ai_only") if k in request.args}
    return redirect(url_for("pages.compliance", **filters))
