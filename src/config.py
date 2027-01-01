"""应用配置模块：统一从环境变量读取配置，零硬编码路径与敏感凭据。"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

# 项目根目录：frameledger/
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "frameledger.db"

# 若存在本地 .env 则自动加载（仓库仅提交脱敏的 .env.example）
load_dotenv(BASE_DIR / ".env")


def _resolve_database_uri() -> str:
    """解析数据库连接 URI；默认指向项目 data/frameledger.db。"""
    raw_uri = os.getenv("DATABASE_URL", "").strip()
    if not raw_uri or raw_uri == "sqlite:///frameledger.db":
        return f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    if raw_uri.startswith("sqlite:///") and not raw_uri.startswith("sqlite:////"):
        rel_path = raw_uri.replace("sqlite:///", "", 1)
        if not Path(rel_path).is_absolute():
            return f"sqlite:///{(DATA_DIR / rel_path).as_posix()}"
    return raw_uri


class Config:
    """默认运行配置。"""

    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    SQLALCHEMY_DATABASE_URI = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_AS_ASCII = False
    ITEMS_PER_PAGE = 9
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.getenv("RENDER", "").lower() == "true"
        or os.getenv("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
    )
    TRUST_PROXY_HEADERS = (
        SESSION_COOKIE_SECURE
        or os.getenv("TRUST_PROXY_HEADERS", "").lower() in ("1", "true", "yes")
    )
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024


class TestingConfig(Config):
    """自动化测试专用配置（使用独立临时或内存数据库）。"""

    TESTING = True
    SESSION_COOKIE_SECURE = False
    TRUST_PROXY_HEADERS = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
