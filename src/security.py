"""表单防伪令牌与站内跳转校验。"""

import secrets
from urllib.parse import unquote

from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.routing import IntegerConverter
from flask import current_app, flash, jsonify, redirect, render_template, request, session, url_for

RBAC_ROLES: dict[str, dict[str, str]] = {
    "producer": {
        "key": "producer",
        "label": "总制片",
        "badge": "全权",
        "scope": "全站读写、排期调度、财务核销、合规终审与沙盒复位",
    },
    "finance": {
        "key": "finance",
        "label": "财务会计",
        "badge": "财务",
        "scope": "成本入账、分账回款、估算核销转实盘与 CSV 批量导入（禁改合规与删剧）",
    },
    "compliance": {
        "key": "compliance",
        "label": "合规审片员",
        "badge": "合规",
        "scope": "广电分级复核、12月1日提审门禁与看板阶段放行（禁改财务账目）",
    },
    "viewer": {
        "key": "viewer",
        "label": "只读评委",
        "badge": "只读",
        "scope": "全站浏览、盈亏沙盘/蒙特卡洛模拟、AI 参谋问数与报表导出（禁止落库写操作）",
    },
}

_READONLY_POST_PATHS = {
    "/api/analytics/sandbox",
    "/api/hongguo/estimate",
    "/api/hongguo/sync",
    "/api/batch-import/preview",
    "/api/advisor/ask",
    "/api/auth/role",
    "/auth/role",
}


def get_current_role() -> str:
    role = session.get("fl_role", "producer")
    return role if role in RBAC_ROLES else "producer"


def get_current_role_info() -> dict[str, str]:
    return RBAC_ROLES[get_current_role()]


def set_current_role(role: str) -> dict[str, str]:
    key = (role or "").strip().lower()
    if key not in RBAC_ROLES:
        raise ValueError("无效的角色标识")
    session["fl_role"] = key
    return RBAC_ROLES[key]


def _required_domain_for_write(path: str) -> tuple[str, set[str], str]:
    """将写请求路径映射到细粒度权限域、允许角色集合及中文动作名。"""
    if path.endswith("/historical-backfill"):
        return "historical_backfill", {"producer"}, "历史补录"
    if path.startswith("/api/demo/reset"):
        return "admin_reset", {"producer"}, "沙盒数据复位"
    if any(seg in path for seg in ("/budget-entries", "/revenue-entries", "/revenues", "/batch-import/commit")):
        return "finance", {"producer", "finance"}, "财务记账/核销/批量入库"
    if "/compliance" in path:
        return "compliance", {"producer", "compliance"}, "合规备案审核"
    if path.endswith("/stage"):
        return "stage_gate", {"producer", "compliance"}, "制片看板阶段流转"
    return "production", {"producer"}, "剧目/厂牌/排期主数据变更"


def enforce_rbac():
    """轻量级多角色 RBAC 权限拦截器：默认总制片零门槛进入；切换角色后真实执行写接口 403 拦截并写入审计留痕。"""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    path = request.path or "/"
    if path in _READONLY_POST_PATHS:
        return None

    role = get_current_role()
    if role == "producer":
        return None

    _domain, allowed_roles, action_label = _required_domain_for_write(path)
    if role in allowed_roles:
        return None

    role_label = RBAC_ROLES[role]["label"]
    allowed_labels = " / ".join(RBAC_ROLES[r]["label"] for r in ("producer", "finance", "compliance") if r in allowed_roles)
    message = f"RBAC 权限拦截：当前角色「{role_label}」无权执行「{action_label}」，请切换至「{allowed_labels}」。"

    # 真实写入审计日志，留存越权尝试记录
    try:
        from src.extensions import db
        from src.services.audit_service import record_change

        record_change("compliance", "status_change", f"{role_label}(RBAC)", f"【RBAC 越权拦截】{request.method} {path} —— {action_label}")
        db.session.commit()
    except Exception:
        pass

    if path.startswith("/api/"):
        return jsonify(
            ok=False,
            error=message,
            current_role=role,
            required_roles=sorted(allowed_roles),
        ), 403
    return render_template("error.html", code=403, message=message), 403


class PathInteger(IntegerConverter):
    """先限制有效位数，避免路由匹配时超出 Python 的整数转换限制。"""

    def to_python(self, value):
        digits = value.lstrip("0") or "0"
        if len(digits) > 19:
            # 保持普通超界值与极长路径在各蓝图中的响应一致。
            return 2**63
        return super().to_python(digits)


def enforce_size_limit():
    limit = current_app.config["MAX_CONTENT_LENGTH"]
    if limit is not None and (request.content_length or 0) > limit:
        raise RequestEntityTooLarge()


def security_headers(response):
    response.headers.update({
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Content-Security-Policy": (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        ),
    })
    return response


def _safe_redirect_target(url, fallback):
    """仅接受以单个斜线开头的站内路径，逐层检查编码的分隔符。"""
    value = url or ""
    for _ in range(4):
        if (not value.startswith("/") or value.startswith("//") or "\\" in value
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)):
            return fallback
        decoded = unquote(value)
        if decoded == value:
            return url
        value = decoded
    return fallback


def csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def protect_forms():
    if request.method != "POST" or request.path.startswith("/api/"):
        return
    config = current_app.config
    if not config.get("CSRF_ENABLED", config.get("WTF_CSRF_ENABLED", not current_app.testing)):
        return
    token = session.get("csrf_token")
    supplied = request.form.get("csrf_token", "")
    if not token or not supplied.isascii() or not secrets.compare_digest(token, supplied):
        return render_template("error.html", code=400, message="表单验证失败，请刷新页面后重新提交。"), 400
