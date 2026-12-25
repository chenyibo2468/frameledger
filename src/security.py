"""表单防伪令牌与站内跳转校验。"""

import secrets
from urllib.parse import unquote

from flask import current_app, render_template, request, session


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
