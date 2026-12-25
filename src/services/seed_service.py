"""数据库初始化服务：执行 data/schema.sql 与 data/seed_data.sql 实现一键建库与复现。"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from src.config import DATA_DIR, DEFAULT_DB_PATH

SCHEMA_SQL_PATH = DATA_DIR / "schema.sql"
SEED_SQL_PATH = DATA_DIR / "seed_data.sql"


def init_sqlite_database(db_path: Path | None = None, load_seed: bool = True) -> dict[str, int]:
    """根据标准 SQL 脚本初始化 SQLite 数据库并返回 7 张表的记录统计。"""
    target = Path(db_path) if db_path else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    schema_sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    seed_sql = SEED_SQL_PATH.read_text(encoding="utf-8") if load_seed else ""
    tables = ("studios", "dramas", "shoot_schedules", "budget_entries",
              "compliance_audits", "revenue_entries", "audit_logs")
    conn = sqlite3.connect(target)
    try:
        # 一次执行，避免两次 executescript 之间隐式提交。任何一步失败均恢复原库。
        with conn:
            conn.executescript(f"PRAGMA foreign_keys = ON;\nBEGIN;\n{schema_sql}\n{seed_sql}")
            if conn.execute("PRAGMA foreign_key_check").fetchone():
                raise sqlite3.IntegrityError("初始化失败，存在未关联的业务记录")
            return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
    finally:
        conn.close()
