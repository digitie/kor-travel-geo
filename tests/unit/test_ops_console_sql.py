"""운영 콘솔 원장 DDL 시험(T-329).

- 현재 DDL(`infra/ops_console_sql.py`)은 핀한 kor-travel-common 생성기 출력과 같아야 한다(drift).
- revision `0033`은 자기 문장을 파일 안에 얼린다 — sha256으로 고정한다(한 번 적용된 migration은
  바뀌면 안 된다). common 핀을 올려 생성기 출력이 달라지면 0033은 그대로 두고 차이를 새
  revision으로 옮긴 뒤 `scripts/gen_ops_console_sql.py`로 현재 DDL을 다시 만든다. 그때 "현재 DDL
  == 0033" 시험은 "0033 + 새 revision == 현재 DDL"을 확인하는 시험으로 바꾼다.
"""

from __future__ import annotations

import hashlib
import importlib.util
import runpy
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from kortravelcommon.ops.store import store_patch_downgrade_sql, store_patch_sql
from sqlalchemy import text

from kortravelgeo.infra import ops_console_sql
from scripts.gen_ops_console_sql import TARGET, ledger_config, render

if TYPE_CHECKING:
    from types import ModuleType

_ROOT = Path(__file__).resolve().parents[2]
_0033_UPGRADE_SHA256 = "b77fe60968a59c86d733dd6de9efaaed72d4bc094058135acc2fff23ddfe0695"
_0033_DOWNGRADE_SHA256 = "4866cd5abc34ee6d5f317c163608f6338b59407e08add21244d699a2eebc4b44"


def _migration_0033() -> ModuleType:
    path = _ROOT / "alembic/versions/0033_ops_console_ledger.py"
    spec = importlib.util.spec_from_file_location("ops_console_0033", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sha(statements: tuple[str, ...]) -> str:
    return hashlib.sha256("\0".join(statements).encode("utf-8")).hexdigest()


def test_current_ddl_matches_pinned_common_generator() -> None:
    assert TARGET.read_bytes() == render().encode("utf-8")


def test_cli_checks_raw_bytes_without_importing_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    script = tmp_path / "scripts/gen_ops_console_sql.py"
    script.parent.mkdir()
    script.write_bytes((_ROOT / "scripts/gen_ops_console_sql.py").read_bytes())
    target = tmp_path / "src/kortravelgeo/infra/ops_console_sql.py"
    target.parent.mkdir(parents=True)
    for module in ("ops_console", "ops_console_sql"):
        monkeypatch.setitem(sys.modules, f"kortravelgeo.infra.{module}", None)

    def invoke(*args: str) -> int:
        monkeypatch.setattr(sys, "argv", [str(script), *args])
        with pytest.raises(SystemExit) as exc:
            runpy.run_path(str(script), run_name="__main__")
        assert isinstance(exc.value.code, int)
        return exc.value.code

    assert invoke("--check") == 1
    assert not target.exists()
    expected = TARGET.read_bytes()
    for stale in (b"raise AssertionError()", expected.replace(b"\n", b"\r\n"), b"\xff"):
        target.write_bytes(stale)
        assert invoke("--check") == 1
        assert target.read_bytes() == stale
    assert invoke() == 0
    assert target.read_bytes() == expected
    assert invoke("--check") == 0


def test_revision_0033_is_frozen() -> None:
    migration = _migration_0033()
    assert migration.revision == "0033_ops_console_ledger"
    assert migration.down_revision == "0032_road_address_exact_index"
    assert _sha(migration.UPGRADE_SQL) == _0033_UPGRADE_SHA256
    assert _sha(migration.DOWNGRADE_SQL) == _0033_DOWNGRADE_SHA256


def _migration(name: str) -> ModuleType:
    path = _ROOT / f"alembic/versions/{name}.py"
    spec = importlib.util.spec_from_file_location(f"ops_patch_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_store_patch_matches_pinned_common() -> None:
    # 0036(dev10 재조회 확정)은 얼린 채로 두고, 핀한 Common(1.7.0) patch 전체는 0039가 실행한다.
    dev10 = _migration("0036_ops_action_requery")
    assert dev10.PATCH_SQL[0] == (
        "ALTER TABLE ops.ops_action ADD COLUMN IF NOT EXISTS resolved_by text NULL"
        " CHECK (resolved_by IN ('requery'))"
    )
    module = _migration("0039_ops_action_resolution")
    assert module.down_revision == "0038_ops_failure_job_at"
    assert tuple(store_patch_sql(ledger_config())) == module.PATCH_SQL
    assert all(not text(statement).compile().params for statement in module.PATCH_SQL)
    fresh = "\n".join(ops_console_sql.OPS_CONSOLE_UPGRADE_SQL)
    for column in ("resolved_by", "resolved_request_id", "resolution_actor", "resolution_reason"):
        assert column in fresh, column
        assert any(column in statement for statement in module.PATCH_SQL), column
    assert "ops_action_target_idx" in fresh


def test_store_patch_downgrade_matches_pinned_common() -> None:
    # 0039 이전(0036)은 dev10 모양이라 Common 1.8.0 역연산이 정확하다.
    # 운영자 확정 행이 있으면 거절한다.
    module = _migration("0039_ops_action_resolution")
    assert tuple(store_patch_downgrade_sql(ledger_config())) == module.DOWNGRADE_SQL
    assert module.DOWNGRADE_SQL[0].startswith("LOCK TABLE ops.ops_action")
    downgrade = module.DOWNGRADE_SQL
    assert any("object_not_in_prerequisite_state" in statement for statement in downgrade)
    assert all(not text(statement).compile().params for statement in module.DOWNGRADE_SQL)


def test_ddl_has_the_ledger_and_store_objects() -> None:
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


def test_statements_carry_no_bind_markers() -> None:
    # 0033·init-db는 text()로 보낸다 — ':name' 표식이 있으면 bind로 오해된다.
    migration = _migration_0033()
    for statement in (*migration.UPGRADE_SQL, *migration.DOWNGRADE_SQL,
                      *ops_console_sql.OPS_CONSOLE_UPGRADE_SQL):
        assert not text(statement).compile().params, statement[:60]
