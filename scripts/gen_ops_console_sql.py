"""`src/kortravelgeo/infra/ops_console_sql.py`를 핀한 kor-travel-common 생성기에서 다시 만든다.

    python scripts/gen_ops_console_sql.py          # 파일을 쓴다
    python scripts/gen_ops_console_sql.py --check  # 다르면 1로 끝난다

geo 설정(스키마·advisory 키·역할)의 정본은 `kortravelgeo.infra.ops_console_config`이다.
현재 DDL(fresh init용)만 만든다. alembic revision(0033)은 문장을 따로 고정한다.
생성기 출력이 바뀌면 차이를 새 revision으로 옮긴 뒤 이 스크립트로 현재 DDL을 다시 만든다.
"""

from __future__ import annotations

from pathlib import Path

from kortravelcommon.ops.events import LedgerConfig
from kortravelcommon.ops.sql_freeze import ops_console_sql_cli, render_ops_console_sql

from kortravelgeo.infra.ops_console_config import (
    OPS_CONSOLE_BRIDGE_KEY,
    OPS_CONSOLE_LEDGER_KEY,
    OPS_CONSOLE_LOCK_TIMEOUT,
    OPS_CONSOLE_MAINTENANCE_ROLES,
    OPS_CONSOLE_NAMESPACE,
    OPS_CONSOLE_RUNTIME_ROLES,
    OPS_CONSOLE_SCHEMA,
)

TARGET = Path(__file__).resolve().parents[1] / "src/kortravelgeo/infra/ops_console_sql.py"

HEADER = '''"""생성 파일 — 손으로 고치지 않는다. `scripts/gen_ops_console_sql.py`가 만든다.

kor-travel-common `kortravelcommon.ops.events.ledger_upgrade_sql`·`ops.store.store_upgrade_sql`
출력을 geo 설정(`infra/ops_console.py`)으로 렌더한 **현재** DDL이다. fresh init(`ktgctl init-db`·
scratch DB)이 쓴다. alembic revision은 자기 문장을 따로 얼린다(`0033_ops_console_ledger`).
"""

from __future__ import annotations

__all__ = ["OPS_CONSOLE_DOWNGRADE_SQL", "OPS_CONSOLE_UPGRADE_SQL"]
'''


def ledger_config() -> LedgerConfig:
    return LedgerConfig(
        namespace_key=OPS_CONSOLE_NAMESPACE,
        schema=OPS_CONSOLE_SCHEMA,
        ledger_key=OPS_CONSOLE_LEDGER_KEY,
        bridge_key=OPS_CONSOLE_BRIDGE_KEY,
        runtime_roles=OPS_CONSOLE_RUNTIME_ROLES,
        maintenance_roles=OPS_CONSOLE_MAINTENANCE_ROLES,
        lock_timeout=OPS_CONSOLE_LOCK_TIMEOUT,
    )


def render() -> str:
    return render_ops_console_sql(ledger_config(), header=HEADER)


def main() -> int:
    return ops_console_sql_cli(TARGET, render)


if __name__ == "__main__":
    raise SystemExit(main())
