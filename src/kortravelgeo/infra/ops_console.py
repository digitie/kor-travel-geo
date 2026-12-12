"""공용 운영 콘솔(common ops console) 원장·저장 표 — geo 설정과 스키마 적용(T-329).

정본 설계는 kor-travel-common `docs/architecture/ops-console.md` §5.7·§9.2·§13.1-2,
결정은 common ADR-022·ADR-023이다. DDL은 common 생성기(`kortravelcommon.ops.events.
ledger_upgrade_sql`·`ops.store.store_upgrade_sql`)가 만들고, geo는 그 출력을
`infra/ops_console_sql.py`에 **얼려 둔다**(migration은 한 번 적용되면 바뀌면 안 된다 —
common 핀이 오르며 생성기 출력이 바뀌어도 이미 적용된 0033이 소급해 달라지지 않게).
`scripts/gen_ops_console_sql.py`가 그 파일을 다시 만들고, 단위 시험이 핀한 common의
생성기 출력과 같은지 확인한다(drift 시험).

geo 값:

- 스키마 `ops`(geo 운영 메타데이터 스키마, T-049).
- advisory 키는 두 정수 형식 `(OPS_CONSOLE_NAMESPACE, 1)`=원장 반영, `(…, 2)`=Dagster 브리지
  leader. 두 정수 키는 geo의 bigint 한 개 키(`AdvisoryLockNamespace`)와 다른 공간이다.
- **runtime 역할 = 소유 역할**: geo는 운영 DB에 앱 역할 `kor_travel_geo_app` 하나만 쓰고 그
  역할이 migration도 돌린다(`docs/ports.md`). 그래서 설계 §5.7 "원장 우회는 권한으로 막는다"
  (runtime 역할은 `emit_event` EXECUTE만)는 아직 권한으로 강제되지 않는다 — 소유자는 모든
  권한을 가진다. 별도 runtime 역할은 Manager가 만들어야 하는 외부 선행이며(역할 생성 권한이
  앱에 없다), 그때 이 값에 역할을 넣고 grant migration을 더한다. 그 전까지 우회 방지는 코드
  규칙(원장 표 직접 쓰기 금지, `emit_event`만)이다.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import text

from kortravelgeo.infra.ops_console_sql import OPS_CONSOLE_UPGRADE_SQL

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = [
    "OPS_CONSOLE_BRIDGE_KEY",
    "OPS_CONSOLE_LEDGER_KEY",
    "OPS_CONSOLE_LOCK_TIMEOUT",
    "OPS_CONSOLE_MAINTENANCE_ROLES",
    "OPS_CONSOLE_NAMESPACE",
    "OPS_CONSOLE_RUNTIME_ROLES",
    "OPS_CONSOLE_SCHEMA",
    "ensure_ops_console_schema",
]

OPS_CONSOLE_SCHEMA = "ops"
#: 'KG' + 0x00B0 — geo의 bigint advisory 키 접두(0x4B47_xxxx)와 같은 규칙으로 고른 int4.
OPS_CONSOLE_NAMESPACE = 0x4B47_00B0
OPS_CONSOLE_LEDGER_KEY = 1
OPS_CONSOLE_BRIDGE_KEY = 2
OPS_CONSOLE_LOCK_TIMEOUT = "30s"
OPS_CONSOLE_RUNTIME_ROLES: tuple[str, ...] = ()
OPS_CONSOLE_MAINTENANCE_ROLES: tuple[str, ...] = ()


async def ensure_ops_console_schema(engine: AsyncEngine) -> bool:
    """원장·저장 표가 없으면 만든다(`ktgctl init-db`·scratch DB fresh init). 만들었으면 True.

    common DDL은 `IF NOT EXISTS`가 아니므로 `ops.ops_event`의 존재로 판정하고 한 transaction에서
    전부 적용한다(부분 적용 상태를 남기지 않는다). `ops` 스키마는 SCHEMA_SQL이 먼저 만든다.
    기존 DB는 alembic `0033_ops_console_ledger`가 같은 문장을 적용한다.
    """
    async with engine.begin() as conn:
        exists = await conn.scalar(text("SELECT to_regclass('ops.ops_event') IS NOT NULL"))
        if exists:
            return False
        for statement in OPS_CONSOLE_UPGRADE_SQL:
            # text(): plpgsql RAISE 형식의 '%'를 psycopg 자리표시로 오해하지 않게 한다.
            await conn.execute(text(statement))
    return True
