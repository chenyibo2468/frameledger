"""pytest 测试夹具：每个测试使用独立临时 SQLite 数据库，互不污染项目数据文件。"""

from __future__ import annotations

import sys
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.app import create_app
from src.config import Config
from src.extensions import db
from src.services.seed_service import init_sqlite_database


@pytest.fixture()
def app(tmp_path: Path):
    db_file = tmp_path / "test_frameledger.db"
    init_sqlite_database(db_file, load_seed=True)

    class IsolatedTestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_file.as_posix()}"
        COVER_STORAGE_DIR = tmp_path / "covers"

    flask_app = create_app(IsolatedTestConfig)
    yield flask_app
    with flask_app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()
