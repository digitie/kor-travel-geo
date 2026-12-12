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
- **runtime 역할 = 소유 역할**: geo는 운영 DB에 앱 역할 `kor_travel_geo_app` 하나만 쓰고 그 역할이
  migration도 돌린다(`docs/ports.md`; Manager registry `ops_console.runtime_roles`도 같다). 그래서
  설계 §5.7 "원장 우회는 권한으로 막는다"(runtime 역할은 `emit_event` EXECUTE만)는 **권한으로
  강제되지 않는다**. 소유자이므로 앱은 ① 원장 표(`ops_event`·pending·txmark·watermark)에 직접
  쓸 수 있고 ② `ops_action` guard trigger의 "완료된 감사 행은 정비 역할만 지운다"를 통과하며
  (소유자 구성원 예외) ③ guard가 없는 `TRUNCATE`나 `ALTER TABLE … DISABLE TRIGGER`로 감사·원장을
  비울 수 있다. 즉 감사
  흔적은 지금 **관례로만** 변조 불가다. 별도 runtime 역할은 역할 생성 권한이 없는 앱이 만들 수 없는
  외부 선행(Manager)이며, 생기면 그 역할로 API를 붙이고 `OPS_CONSOLE_RUNTIME_ROLES`와 grant
  revision을 더한다. 그 전까지 우회 방지는 코드 규칙(원장 표 직접 쓰기 금지, `emit_event`만)이다.
- DDL은 **앱 역할로** 적용한다. superuser(`postgres`)로 돌리면 표·SECURITY DEFINER 함수의 소유자가
  superuser가 되고 grant가 없으므로 앱 역할은 원장을 읽지도 쓰지도 못한다.
"""

from __future__ import annotations

import logging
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
    "OPS_CONSOLE_SCHEMA_KEY",
    "ensure_ops_console_schema",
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


async def ensure_ops_console_schema(engine: AsyncEngine) -> bool:
    """원장·저장 표가 없으면 만든다(`ktgctl init-db`·scratch DB fresh init). 만들었으면 True.

    common DDL은 `IF NOT EXISTS`가 아니므로 `ops.ops_event`의 존재로 판정하고 한 transaction에서
    전부 적용한다(부분 적용 상태를 남기지 않는다). 동시에 두 번 불려도 한쪽만 만들도록 판정 전에
    transaction advisory 잠금을 잡는다. `ops` 스키마는 SCHEMA_SQL이 먼저 만든다.
    """
    async with engine.begin() as conn:
        await conn.execute(_SCHEMA_LOCK_SQL, _LOCK_ARGS)
        exists = await conn.scalar(text("SELECT to_regclass('ops.ops_event') IS NOT NULL"))
        if exists:
            return False
        for statement in OPS_CONSOLE_UPGRADE_SQL:
            # text(): plpgsql RAISE 형식의 '%'를 psycopg 자리표시로 오해하지 않게 한다.
            await conn.execute(text(statement))
    return True


#: 복원 뒤 다시 거는 권한 문장 — role-neutral 복원(`--no-privileges`)은 ACL을 버린다.
_ACL_SQL = tuple(s for s in OPS_CONSOLE_UPGRADE_SQL if s.startswith(("REVOKE ", "GRANT ")))


async def reset_ops_console_after_restore(engine: AsyncEngine) -> bool:
    """`pg_restore`로 만든(또는 덮어쓴) DB의 원장을 정리한다. 원장이 없으면(옛 백업) False.

    - **`ledger_id`를 새로 뽑는다**(설계 §5.3). 복원한 원장의 seq는 백업 시점으로 돌아가므로, 같은
      `ledger_id`로 두면 이미 그 뒤 번호를 받은 클라이언트가 재사용된 seq를 조용히 놓친다. 새 id를
      본 클라이언트는 모든 구독을 reset하고 스냅샷부터 다시 읽는다.
    - singleton 행(`ops_event_watermark`·`ops_bridge_state`)을 다시 심는다 — partial restore가 그 표
      데이터를 건너뛰었을 수 있다. watermark가 없으면 `purged_through`는 남은 원장의 최대 seq다.
    - role-neutral 복원이 버린 `REVOKE … FROM PUBLIC`(과 runtime 역할이 생기면 그 grant)을 다시
      건다. 한 문장이 실패해도(옛 revision 백업에 없는 객체) 나머지는 건다.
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
    return True
