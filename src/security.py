"""表单防伪令牌与站内跳转校验。"""

import secrets
from urllib.parse import unquote

from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.routing import IntegerConverter
from flask import current_app, render_template, request, session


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
