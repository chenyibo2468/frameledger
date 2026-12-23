"""页面视图蓝图：负责 7 个独立 HTML 页面的渲染与表单 CRUD 交互闭环。"""

from __future__ import annotations

from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, url_for

from src.models import (
    BUDGET_CATEGORY_CHOICES,
    CHANNEL_CHOICES,
    GENRE_CHOICES,
    PALETTE_CHOICES,
    SCHEDULE_STATUS_CHOICES,
    STAGE_CHOICES,
    TIER_CHOICES,
    Drama,
)
from src.services.analytics_service import get_drama_cost_breakdown, get_home_summary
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
    get_drama_or_404,
    list_dramas,
    list_schedules,
    list_studios,
    update_drama,
    update_schedule_status,
    update_studio,
)

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def index():
    """页面 1：策展总览首页。"""
    summary = get_home_summary()
    return render_template("index.html", summary=summary, active_nav="home")


@pages_bp.route("/dramas")
def dramas_list():
    """页面 2：红果短剧片单库与多维检索。"""
    keyword = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    channel = request.args.get("channel", "").strip()
    stage = request.args.get("stage", "").strip()
    sort_by = request.args.get("sort", "heat_desc").strip()
    view_mode = request.args.get("view", "grid").strip()
    studio_id = request.args.get("studio_id", type=int)
    page = request.args.get("page", 1, type=int)

    result = list_dramas(
        keyword=keyword,
        genre=genre,
        channel=channel,
        stage=stage,
        studio_id=studio_id,
        sort_by=sort_by,
        page=page,
        per_page=9,
    )
    studios = list_studios()
    return render_template(
        "dramas.html",
        result=result,
        studios=studios,
        filters={
            "q": keyword,
            "genre": genre,
            "channel": channel,
            "stage": stage,
            "studio_id": studio_id or "",
            "sort": sort_by,
            "view": view_mode if view_mode in ("grid", "table") else "grid",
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
        "drama_code": f"HG-2026-{Drama.query.count() + 1:02d}",
        "episodes": 80,
        "genre": "甜宠",
        "channel": "女频",
        "stage": "筹备立项",
        "start_date": date.today().isoformat(),
        "budget_planned": "55.0",
        "hongguo_heat": "0",
        "favorites_count": "0",
        "revenue_actual": "0.0",
        "cover_palette": "cinnabar",
    }
    error_field = None

    if request.method == "POST":
        form_data = request.form.to_dict()
        try:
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
        palettes=PALETTE_CHOICES,
        active_nav="dramas",
    )


@pages_bp.route("/dramas/<int:drama_id>")
def drama_detail(drama_id: int):
    """页面 3：单剧深度档案、拍摄通告与成本核算工作台。"""
    try:
        drama = get_drama_or_404(drama_id)
    except ServiceValidationError:
        return render_template("error.html", code=404, message="未找到该短剧档案，可能已被移除。"), 404

    cost_breakdown = get_drama_cost_breakdown(drama)
    next_day = max((s.shoot_day for s in drama.schedules), default=0) + 1
    return render_template(
        "drama_detail.html",
        drama=drama,
        cost_breakdown=cost_breakdown,
        next_shoot_day=next_day,
        today_str=date.today().isoformat(),
        schedule_statuses=SCHEDULE_STATUS_CHOICES,
        budget_categories=BUDGET_CATEGORY_CHOICES,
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
        "stage": drama.stage,
        "start_date": drama.start_date.isoformat() if drama.start_date else "",
        "release_date": drama.release_date.isoformat() if drama.release_date else "",
        "budget_planned": f"{drama.budget_planned:.2f}",
        "hongguo_heat": drama.hongguo_heat,
        "favorites_count": drama.favorites_count,
        "revenue_actual": f"{drama.revenue_actual:.2f}",
        "studio_id": drama.studio_id,
        "logline": drama.logline,
        "cover_palette": drama.cover_palette,
    }

    if request.method == "POST":
        form_data = request.form.to_dict()
        try:
            updated = update_drama(drama.id, form_data)
            flash(f"已更新档案：《{updated.title}》", "success")
            return redirect(url_for("pages.drama_detail", drama_id=updated.id))
        except ServiceValidationError as err:
            error_field = err.field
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
        palettes=PALETTE_CHOICES,
        active_nav="dramas",
    )


@pages_bp.route("/dramas/<int:drama_id>/delete", methods=["POST"])
def drama_delete_post(drama_id: int):
    """删除剧目及其关联通告与成本流水。"""
    try:
        title = delete_drama(drama_id)
        flash(f"已删除短剧《{title}》及其关联通告与成本流水", "success")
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
    next_url = request.form.get("next") or url_for("pages.schedules_board")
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
        return redirect(next_url or url_for("pages.drama_detail", drama_id=drama_id))
    except ServiceValidationError as err:
        flash(err.message, "error")
        return redirect(next_url or url_for("pages.schedules_board"))


@pages_bp.route("/dramas/<int:drama_id>/budget-entries", methods=["POST"])
def drama_add_budget(drama_id: int):
    """在单剧详情页登记一笔成本支出流水，自动重算总实支与超支率。"""
    try:
        entry = create_budget_entry(drama_id, request.form.to_dict())
        flash(
            f"已入账「{entry.category}」实支 {entry.actual_amount:.2f} 万元，已同步重算预算执行率与 ROI",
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


@pages_bp.route("/analytics")
def analytics_dashboard():
    """页面 5：红果制片与分账数据洞察看板（5 种实时联动 ECharts 动态图表）。"""
    return render_template(
        "analytics.html",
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

    studios = list_studios()
    return render_template(
        "studios.html",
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
    if request.method == "POST":
        drama_id = request.form.get("drama_id", type=int)
        if not drama_id:
            flash("请选择通告所属短剧", "error")
        else:
            try:
                sch = create_schedule(drama_id, request.form.to_dict())
                flash(f"已发布通告：Day {sch.shoot_day}（{sch.scene_range}）", "success")
                return redirect(url_for("pages.schedules_board"))
            except ServiceValidationError as err:
                flash(err.message, "error")

    status = request.args.get("status", "").strip()
    drama_id = request.args.get("drama_id", type=int)
    schedules = list_schedules(status=status, drama_id=drama_id)
    all_dramas = Drama.query.order_by(Drama.drama_code.desc()).all()

    status_counts = {s: 0 for s in SCHEDULE_STATUS_CHOICES}
    for s in list_schedules():
        if s.status in status_counts:
            status_counts[s.status] += 1

    return render_template(
        "schedules.html",
        schedules=schedules,
        dramas=all_dramas,
        status_counts=status_counts,
        statuses=SCHEDULE_STATUS_CHOICES,
        current_status=status,
        current_drama_id=drama_id or "",
        today_str=date.today().isoformat(),
        active_nav="schedules",
    )
