"""独立命令行建库入口：运行 `python src/init_db.py` 即可一键构建并灌入演示数据。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_DB_PATH
from src.services.seed_service import init_sqlite_database


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化《帧序 · FrameLedger》SQLite 数据库")
    parser.add_argument(
        "--db",
        type=str,
        default=str(DEFAULT_DB_PATH),
        help="目标 SQLite 数据库文件路径（默认 data/frameledger.db）",
    )
    parser.add_argument(
        "--schema-only",
        action="store_true",
        help="仅建表，不导入初始演示数据",
    )
    args = parser.parse_args()

    counts = init_sqlite_database(Path(args.db), load_seed=not args.schema_only)
    print(f"[FrameLedger] 数据库初始化成功：{args.db}")
    print(
        f"  - studios（承制厂牌）        : {counts['studios']} 条\n"
        f"  - dramas（红果微短剧）       : {counts['dramas']} 条\n"
        f"  - shoot_schedules（拍摄通告）: {counts['shoot_schedules']} 条\n"
        f"  - budget_entries（成本流水） : {counts['budget_entries']} 条\n"
        f"  - compliance_audits（合规备案）: {counts['compliance_audits']} 条\n"
        f"  - revenue_entries（分账回款）: {counts['revenue_entries']} 条\n"
        f"  - audit_logs（变更审计）       : {counts['audit_logs']} 条\n"
        f"  - {len(counts)} 张表合计关联业务记录 : {sum(counts.values())} 条"
    )


if __name__ == "__main__":
    main()
