"""Flask 主应用工厂与 CLI 启动入口（支持 `python src/app.py` 一键启动）。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from flask import Flask, render_template, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.blueprints.api import api_bp, api_error
from src.blueprints.pages import pages_bp
from src.config import Config, DEFAULT_DB_PATH
from src.extensions import db
from src.models import format_roi_pct
from src.security import (
    RBAC_ROLES,
    PathInteger,
    csrf_token,
    enforce_rbac,
    enforce_size_limit,
    get_current_role_info,
    protect_forms,
    security_headers,
)
from src.services.cover_service import cover_public_url
from src.services.drama_service import get_cover_palette
from src.services.seed_service import init_sqlite_database


def create_app(config_class: type[Config] = Config) -> Flask:
    """构建并配置 Flask 应用实例（App Factory 模式）。"""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(config_class)
    if app.config.get("TRUST_PROXY_HEADERS"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # 若使用默认 SQLite 文件且尚未初始化，自动建库并灌入演示数据，确保开箱即用
    db_uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if (
        not app.config.get("TESTING")
        and db_uri == f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
        and not DEFAULT_DB_PATH.exists()
    ):
        init_sqlite_database(DEFAULT_DB_PATH, load_seed=True)

    db.init_app(app)
    app.url_map.converters["int"] = PathInteger
    app.before_request(enforce_size_limit)
    app.before_request(protect_forms)
    app.before_request(enforce_rbac)
    app.after_request(security_headers)
    app.jinja_env.filters["roi_pct"] = format_roi_pct
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["current_role_info"] = get_current_role_info
    app.jinja_env.globals["rbac_roles"] = RBAC_ROLES

    # 注册视图与 JSON API 蓝图
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)

    # 注册模板全局辅助工具（注册到 jinja_env.globals 确保 {% from ... import %} 宏内可见）
    app.jinja_env.globals["get_cover_palette"] = get_cover_palette
    app.jinja_env.globals["cover_public_url"] = cover_public_url

    # 路由匹配失败时尚未选定蓝图，需在应用层按路径区分接口与页面。
    @app.errorhandler(HTTPException)
    def _routing_error(err):
        if request.path.startswith("/api/"):
            return api_error(err)
        if err.code in (400, 403, 405, 413):
            response = err.get_response()
            response.set_data(render_template("error.html", code=err.code))
            return response
        return err

    # 全局友好错误页
    @app.errorhandler(404)
    def _not_found(_err):
        if request.path.startswith("/api/"):
            return api_error(_err)
        return render_template("error.html", code=404, message="访问的页面或短剧档案不存在。"), 404

    @app.errorhandler(500)
    def _server_error(_err):
        if request.path.startswith("/api/"):
            return api_error(_err)
        return render_template("error.html", code=500, message="服务器处理请求时出现异常，请稍后重试。"), 500

    return app


app = create_app()


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    print(f"[FrameLedger] 红果短剧制片洞察平台启动中 -> http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)
