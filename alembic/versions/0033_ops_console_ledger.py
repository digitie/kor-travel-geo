"""공용 운영 콘솔 원장·저장 표 (T-329, common ops console §5.7·§9.2)

kor-travel-common 생성기 출력을 얼린 `kortravelgeo.infra.ops_console_sql`을 적용한다:

- 이벤트 원장 `ops.ops_event`(commit 순서 seq, `CACHE 1` sequence)·`ops_event_watermark`(삭제
  경계·`ledger_id`)·`ops_event_pending`/`ops_event_txmark`(transaction 중 이벤트, deferred
  constraint trigger가 commit 직전 원장 advisory 잠금 아래 반영)·`emit_event`(SECURITY DEFINER).
- WS ticket 1회 사용 `ops_live_ticket_claim`, Dagster 브리지 상태 `ops_bridge_state`·`ops_bridge_run`.
- 저장 레코드 `ops_action`(동작 멱등·감사, 상태 전이 guard trigger)·`ops_log`·`ops_request_log`·
  `ops_call_log`.

fresh init(`ktgctl init-db`·scratch DB)은 `infra/ops_console.ensure_ops_console_schema`가 같은
상수를 적용한다(schema-drift: 같은 문장 하나가 두 경로의 정본). `sql/ddl/001_schema.sql`에는
포인터만 둔다(생성 DDL을 사람이 다시 옮겨 적지 않는다).

geo는 앱 역할 하나라 runtime 역할 grant가 없다(`infra/ops_console.py` 머리말). 표·함수 소유자가
곧 runtime이다.

Revision ID: 0033_ops_console_ledger
Revises: 0032_road_address_exact_index
Create Date: 2026-12-12
"""

from __future__ import annotations

from alembic import op

from kortravelgeo.infra.ops_console_sql import OPS_CONSOLE_DOWNGRADE_SQL, OPS_CONSOLE_UPGRADE_SQL

revision = "0033_ops_console_ledger"
down_revision = "0032_road_address_exact_index"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 새 표·함수만 만든다(기존 표 잠금 없음). op.execute는 text()로 보내므로 plpgsql RAISE 형식의
    # '%'는 SQLAlchemy가 '%%'로 바꿔 psycopg에 넘긴다(exec_driver_sql은 그 변환이 없어 깨진다).
    # 문장에 ':name' bind 표식이 없다는 것은 단위 시험이 확인한다.
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in OPS_CONSOLE_UPGRADE_SQL:
        op.execute(statement)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in OPS_CONSOLE_DOWNGRADE_SQL:
        op.execute(statement)
