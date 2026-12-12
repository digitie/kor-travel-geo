"""`src/kortravelgeo/infra/ops_console_sql.py`를 핀한 kor-travel-common 생성기에서 다시 만든다.

    python scripts/gen_ops_console_sql.py          # 파일을 쓴다
    python scripts/gen_ops_console_sql.py --check  # 다르면 1로 끝난다

geo 설정(스키마·advisory 키·역할)은 `kortravelgeo.infra.ops_console`이 정본이다. 이미 적용된
migration은 소급해 바뀌면 안 되므로, 생성기 출력이 바뀌면 새 migration으로 옮긴다(이 파일을
덮어쓰기 전에 0033이 이 상수를 import한다는 사실을 확인할 것).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kortravelcommon.ops.events import LedgerConfig, ledger_downgrade_sql, ledger_upgrade_sql
from kortravelcommon.ops.store import store_downgrade_sql, store_upgrade_sql

from kortravelgeo.infra.ops_console import (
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
출력을 geo 설정(`infra/ops_console.py`)으로 얼린 것이다. alembic `0033_ops_console_ledger`와
`ktgctl init-db`가 같은 상수를 쓴다.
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


def _literal(statement: str) -> str:
    if '"""' in statement or "\\" in statement or statement.endswith('"'):
        raise ValueError("문장을 삼중 따옴표 문자열로 옮길 수 없다")
    return f'    """{statement}""",\n'


def render() -> str:
    cfg = ledger_config()
    upgrade = [*ledger_upgrade_sql(cfg), *store_upgrade_sql(cfg)]
    # 저장 표(감사 trigger 함수 포함)를 먼저 지운 뒤 원장을 지운다.
    downgrade = [*store_downgrade_sql(cfg), *ledger_downgrade_sql(cfg)]
    parts = [HEADER, "\nOPS_CONSOLE_UPGRADE_SQL: tuple[str, ...] = (\n"]
    parts += [_literal(s) for s in upgrade]
    parts.append(")\n\nOPS_CONSOLE_DOWNGRADE_SQL: tuple[str, ...] = (\n")
    parts += [_literal(s) for s in downgrade]
    parts.append(")\n")
    return "".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = render()
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != rendered:
            print(f"{TARGET} is stale — run scripts/gen_ops_console_sql.py", file=sys.stderr)
            return 1
        return 0
    TARGET.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
