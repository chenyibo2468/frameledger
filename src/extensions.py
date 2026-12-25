"""Flask 扩展实例集中管理，并自动为 SQLite 连接开启外键约束。"""

from __future__ import annotations

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """SQLite 默认关闭外键检查，在每次建立连接时自动开启 PRAGMA foreign_keys=ON。"""
    module_name = type(dbapi_connection).__module__
    if "sqlite" in module_name:
        # SQLite 内置 round 在恰逢半数时向外舍入。排序沿用模型的偶数舍入和同分规则。
        dbapi_connection.create_function("metric_round", 2, round, deterministic=True)
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
