"""数据库初始化服务：执行 data/schema.sql 与 data/seed_data.sql 实现一键建库与复现。"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from src.config import DATA_DIR, DEFAULT_DB_PATH

SCHEMA_SQL_PATH = DATA_DIR / "schema.sql"
SEED_SQL_PATH = DATA_DIR / "seed_data.sql"


def init_sqlite_database(db_path: Path | None = None, load_seed: bool = True) -> dict[str, int]:
    """根据标准 SQL 脚本初始化 SQLite 数据库并返回 4 张表的记录统计。"""
    target = Path(db_path) if db_path else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    schema_sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(target)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)
        if load_seed and SEED_SQL_PATH.exists():
            seed_sql = SEED_SQL_PATH.read_text(encoding="utf-8")
            conn.executescript(seed_sql)
        conn.commit()

        counts: dict[str, int] = {}
        for table in ("studios", "dramas", "shoot_schedules", "budget_entries"):
            row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            counts[table] = int(row[0]) if row else 0
        return counts
    finally:
        conn.close()
