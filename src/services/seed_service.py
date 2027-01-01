"""数据库初始化服务：执行 data/schema.sql 与 data/seed_data.sql 实现一键建库与复现。"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from src.config import DATA_DIR, DEFAULT_DB_PATH

SCHEMA_SQL_PATH = DATA_DIR / "schema.sql"
SEED_SQL_PATH = DATA_DIR / "seed_data.sql"


def init_sqlite_database(
    db_path: Path | None = None, load_seed: bool = True, *,
    connection: sqlite3.Connection | None = None, reset_actor: str | None = None,
) -> dict[str, int]:
    """原子重建七表并返回最终行数。演示复位借用当前 SQLite 连接，包含内存库。"""
    schema_sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    seed_sql = SEED_SQL_PATH.read_text(encoding="utf-8") if load_seed else ""
    tables = ("studios", "dramas", "shoot_schedules", "budget_entries",
              "compliance_audits", "revenue_entries", "audit_logs")
    if connection is None:
        target = Path(db_path) if db_path else DEFAULT_DB_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(target)
    else:
        conn = connection
    try:
        # 一次执行，避免两次 executescript 之间隐式提交。任何一步失败均恢复原库。
        with conn:
            conn.executescript(f"PRAGMA foreign_keys = ON;\nBEGIN;\n{schema_sql}\n{seed_sql}")
            if conn.execute("PRAGMA foreign_key_check").fetchone():
                raise sqlite3.IntegrityError("初始化失败，存在未关联的业务记录")
            counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
            if reset_actor is not None:
                seed_count = sum(counts.values())
                if seed_count != 418:
                    raise sqlite3.IntegrityError("演示种子记录数异常，已取消复位")
                conn.execute(
                    "INSERT INTO audit_logs (entity_type, action, actor, summary) "
                    "VALUES ('drama', 'status_change', ?, ?)",
                    (reset_actor, f"【演示沙盒复位】已清空当前演示变更，重建 {seed_count} 条种子基线"),
                )
                after = conn.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]
                if after != counts["audit_logs"] + 1:
                    raise sqlite3.IntegrityError("复位审计记录数异常")
                counts["audit_logs"] = after
            return counts
    finally:
        if connection is None:
            conn.close()
