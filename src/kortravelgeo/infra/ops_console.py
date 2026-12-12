"""공용 운영 콘솔(common ops console) 원장·저장 표 — geo 설정과 스키마 적용(T-329).

정본 설계는 kor-travel-common `docs/architecture/ops-console.md` §5.7·§9.2·§13.1-2,
결정은 common ADR-022·ADR-023이다. DDL은 common 생성기(`kortravelcommon.ops.events.
ledger_upgrade_sql`·`ops.store.store_upgrade_sql`)가 만든다.

- **현재 DDL** `infra/ops_console_sql.py`: 핀한 common 생성기
  출력(`scripts/gen_ops_console_sql.py`가 만들고 drift 시험이 대조). fresh init(`ktgctl
  init-db`·scratch DB)이 쓴다.
- **revision DDL**: alembic `0033_ops_console_ledger`는 자기 문장을 파일 안에 얼려 둔다(sha256
  고정). 생성기 출력이 바뀌면 차이를 새 revision으로 옮기고 현재 DDL만 다시 만든다.

geo 값:

- 스키마 `ops`(geo 운영 메타데이터 스키마, T-049).
- advisory 키는 두 정수 형식 `(OPS_CONSOLE_NAMESPACE, 0)`=스키마 적용·복원 뒤 정리,
  `(…, 1)`=원장 반영, `(…, 2)`=Dagster 브리지 leader. 두 정수 키는 geo의 bigint 한 개 키
  (`AdvisoryLockNamespace`)와 다른 공간이다.
- `KTG_OPS_PG_DSN`을 설정한 API의 REST·실시간 채널은 Manager가 만든
  `kor_travel_geo_runtime`으로 접속한다. 소유 역할이 스키마를 만들며 런타임에는 원장 읽기와
  `emit_event` 실행, REST 동작·ticket에 필요한 권한만 부여한다. 서빙·브리지·보존 정리는 별도
  pool에서 아직 소유 DSN을 사용한다.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from sqlalchemy import text

from kortravelgeo.infra.ops_console_runtime_sql import RUNTIME_GRANTS, RUNTIME_ROLE
from kortravelgeo.infra.ops_console_sql import OPS_CONSOLE_UPGRADE_SQL

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

__all__ = [
    "OPS_CONSOLE_BRIDGE_KEY",
    "OPS_CONSOLE_LEDGER_KEY",
    "OPS_CONSOLE_LOCK_TIMEOUT",
    "OPS_CONSOLE_MAINTENANCE_ROLES",
    "OPS_CONSOLE_NAMESPACE",
    "OPS_CONSOLE_RUNTIME_ROLES",
    "OPS_CONSOLE_SCHEMA",
    "OPS_CONSOLE_SCHEMA_KEY",
    "ensure_ops_console_schema",
    "grant_ops_console_runtime",
    "reset_ops_console_after_restore",
]

_LOGGER = logging.getLogger(__name__)

OPS_CONSOLE_SCHEMA = "ops"
#: 'KG' + 0x00B0 — geo의 bigint advisory 키 접두(0x4B47_xxxx)와 같은 규칙으로 고른 int4.
OPS_CONSOLE_NAMESPACE = 0x4B47_00B0
OPS_CONSOLE_SCHEMA_KEY = 0
OPS_CONSOLE_LEDGER_KEY = 1
OPS_CONSOLE_BRIDGE_KEY = 2
OPS_CONSOLE_LOCK_TIMEOUT = "30s"
OPS_CONSOLE_RUNTIME_ROLES: tuple[str, ...] = ()
OPS_CONSOLE_MAINTENANCE_ROLES: tuple[str, ...] = ()

_SCHEMA_LOCK_SQL = text("SELECT pg_advisory_xact_lock(:ns, :key)")
_LOCK_ARGS = {"ns": OPS_CONSOLE_NAMESPACE, "key": OPS_CONSOLE_SCHEMA_KEY}


async def _grant_runtime_access(conn: AsyncConnection) -> None:
    if not await conn.scalar(
        text("SELECT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = :role)"),
        {"role": RUNTIME_ROLE},
    ):
        raise RuntimeError(f"DB role {RUNTIME_ROLE} has not been provisioned by Manager")
    for acl in RUNTIME_GRANTS:
        await conn.execute(text(f'GRANT {acl} TO "{RUNTIME_ROLE}"'))


async def _restored_runtime_acl_expected(conn: AsyncConnection) -> bool:
    if not await conn.scalar(text("SELECT to_regclass('public.alembic_version') IS NOT NULL")):
        return False
    return bool(await conn.scalar(
        text("SELECT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = :role) "
             "AND EXISTS (SELECT FROM public.alembic_version "
             "WHERE substring(version_num FROM '^[0-9]{4}') >= '0037')"),
        {"role": RUNTIME_ROLE},
    ))


async def grant_ops_console_runtime(engine: AsyncEngine) -> None:
    """운영 DB 소유자로 현재 운영 콘솔 권한을 다시 부여한다."""
    async with engine.begin() as conn:
        await conn.execute(_SCHEMA_LOCK_SQL, _LOCK_ARGS)
        await _grant_runtime_access(conn)


async def ensure_ops_console_schema(
    engine: AsyncEngine, *, grant_runtime: bool = False
) -> bool:
    """원장·저장 표가 없으면 만든다(`ktgctl init-db`·scratch DB fresh init). 만들었으면 True.

    common DDL은 `IF NOT EXISTS`가 아니므로 `ops.ops_event`의 존재로 판정하고 한 transaction에서
    전부 적용한다(부분 적용 상태를 남기지 않는다). 동시에 두 번 불려도 한쪽만 만들도록 판정 전에
    transaction advisory 잠금을 잡는다. `ops` 스키마는 SCHEMA_SQL이 먼저 만든다.
    """
    async with engine.begin() as conn:
        await conn.execute(_SCHEMA_LOCK_SQL, _LOCK_ARGS)
        exists = await conn.scalar(text("SELECT to_regclass('ops.ops_event') IS NOT NULL"))
        if not exists:
            for statement in OPS_CONSOLE_UPGRADE_SQL:
                # text(): plpgsql RAISE 형식의 '%'를 psycopg 자리표시로 오해하지 않게 한다.
                await conn.execute(text(statement))
        if grant_runtime:
            await _grant_runtime_access(conn)
    return not exists


#: 복원 뒤 다시 거는 권한 문장 — role-neutral 복원(`--no-privileges`)은 ACL을 버린다.
_ACL_SQL = tuple(s for s in OPS_CONSOLE_UPGRADE_SQL if s.startswith(("REVOKE ", "GRANT ")))


async def reset_ops_console_after_restore(engine: AsyncEngine) -> bool:
    """`pg_restore`로 만든(또는 덮어쓴) DB의 원장을 정리한다. 원장이 없으면(옛 백업) False.

    - **`ledger_id`를 새로 뽑는다**(설계 §5.3). 복원한 원장의 seq는 백업 시점으로 돌아가므로, 같은
      `ledger_id`로 두면 이미 그 뒤 번호를 받은 클라이언트가 재사용된 seq를 조용히 놓친다. 새 id를
      본 클라이언트는 모든 구독을 reset하고 스냅샷부터 다시 읽는다.
    - singleton 행(`ops_event_watermark`·`ops_bridge_state`)을 다시 심는다 — partial restore가 그 표
      데이터를 건너뛰었을 수 있다. watermark가 없으면 `purged_through`는 남은 원장의 최대 seq다.
    - role-neutral 복원이 버린 PUBLIC 회수와 운영 콘솔 역할의 권한을 다시 적용한다.
    """
    async with engine.begin() as conn:
        await conn.execute(_SCHEMA_LOCK_SQL, _LOCK_ARGS)
        if not await conn.scalar(text("SELECT to_regclass('ops.ops_event') IS NOT NULL")):
            return False
        await conn.execute(
            text(
                "INSERT INTO ops.ops_event_watermark (id, purged_through, ledger_id) "
                "VALUES (1, COALESCE((SELECT max(seq) FROM ops.ops_event), 0), gen_random_uuid()) "
                "ON CONFLICT (id) DO UPDATE SET ledger_id = gen_random_uuid()"
            )
        )
        await conn.execute(
            text("INSERT INTO ops.ops_bridge_state (id) VALUES (1) ON CONFLICT (id) DO NOTHING")
        )
        for statement in _ACL_SQL:
            try:
                async with conn.begin_nested():
                    await conn.execute(text(statement))
            except Exception:
                _LOGGER.warning("ops console ACL re-apply skipped: %s", statement, exc_info=True)
        if await _restored_runtime_acl_expected(conn):
            await _grant_runtime_access(conn)
    return True
