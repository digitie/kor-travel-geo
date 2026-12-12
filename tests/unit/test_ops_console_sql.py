"""운영 콘솔 원장 DDL drift 시험(T-329).

`infra/ops_console_sql.py`는 핀한 kor-travel-common 생성기 출력을 얼린 파일이다. common 핀을
올렸는데 생성기 출력이 달라졌다면 이 시험이 실패한다 — 그때는 0033을 고치지 말고(이미 적용된
migration) 차이를 새 migration으로 옮긴 뒤 `scripts/gen_ops_console_sql.py`로 파일을 다시 만든다.
"""

from __future__ import annotations

from pathlib import Path

from kortravelgeo.infra import ops_console_sql
from scripts.gen_ops_console_sql import TARGET, render

_ROOT = Path(__file__).resolve().parents[2]


def test_frozen_ddl_matches_pinned_common_generator() -> None:
    assert TARGET.read_text(encoding="utf-8") == render()


def test_frozen_ddl_has_the_ledger_and_store_objects() -> None:
    joined = "\n".join(ops_console_sql.OPS_CONSOLE_UPGRADE_SQL)
    for name in ("ops.ops_event ", "ops.ops_event_seq", "ops.ops_event_watermark",
                 "ops.ops_event_pending", "ops.ops_event_txmark", "ops.emit_event(",
                 "ops.ops_live_ticket_claim", "ops.ops_bridge_state", "ops.ops_bridge_run",
                 "ops.ops_action ", "ops.ops_log ", "ops.ops_request_log", "ops.ops_call_log"):
        assert name in joined, name
    # seq 순서 = commit 순서의 전제(설계 §5.7): CACHE 1, 두 정수 advisory 키.
    assert "CACHE 1" in joined
    assert "pg_advisory_xact_lock(1262944432, 1)" in joined
    # 저장 표를 먼저, 원장을 나중에 지운다.
    down = ops_console_sql.OPS_CONSOLE_DOWNGRADE_SQL
    assert down.index("DROP TABLE IF EXISTS ops.ops_action") < down.index(
        "DROP TABLE IF EXISTS ops.ops_event"
    )


def test_migration_0033_applies_the_frozen_constants() -> None:
    migration = (_ROOT / "alembic/versions/0033_ops_console_ledger.py").read_text(
        encoding="utf-8"
    )
    assert 'revision = "0033_ops_console_ledger"' in migration
    assert 'down_revision = "0032_road_address_exact_index"' in migration
    assert "OPS_CONSOLE_UPGRADE_SQL" in migration
    assert "op.execute(statement)" in migration


def test_frozen_statements_carry_no_bind_markers() -> None:
    # 0033·init-db는 text()로 보낸다 — ':name' 표식이 있으면 bind로 오해된다.
    from sqlalchemy import text

    for statement in (*ops_console_sql.OPS_CONSOLE_UPGRADE_SQL,
                      *ops_console_sql.OPS_CONSOLE_DOWNGRADE_SQL):
        assert not text(statement).compile().params, statement[:60]


def test_fresh_init_paths_apply_the_same_constants() -> None:
    for relative in ("src/kortravelgeo/cli/main.py", "src/kortravelgeo/infra/scratch_db.py"):
        source = (_ROOT / relative).read_text(encoding="utf-8")
        assert "ensure_ops_console_schema(" in source, relative
