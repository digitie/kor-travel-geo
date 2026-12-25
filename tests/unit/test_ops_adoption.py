"""운영 콘솔 최신 평가 조회의 비용과 상태 범위."""

import re
from pathlib import Path

from kortravelcommon.ops.models import OpsRunTrigger as CommonRunTrigger

from kortravelgeo.api import ops_rest
from kortravelgeo.api.ops_models import OpsRunTrigger
from kortravelgeo.api.ops_rest import GEO_REST_OPERATIONS


def test_catalog_limits_both_tick_queries_without_hiding_any_state() -> None:
    document = GEO_REST_OPERATIONS["KtOpsGeoRepository"]
    assert document.count("ticks(") == 2
    assert document.count("ticks(limit: 1, statuses: [STARTED, SKIPPED, SUCCESS, FAILURE])") == 2
    assert "afterTimestamp" not in document


def test_trigger_retains_local_name_and_open_kind() -> None:
    assert issubclass(OpsRunTrigger, CommonRunTrigger)
    assert OpsRunTrigger.model_json_schema()["title"] == "OpsRunTrigger"
    assert OpsRunTrigger(kind="other").model_dump() == {"kind": "other", "name": None}


def test_runtime_cannot_force_ledger_flush_or_edit_events() -> None:
    # 앱 SQL만 검사한다. DDL 생성과 복구 전용 SQL은 별도 소유 경계다.
    forbidden = re.compile(
        r"\bset\s+constraints\b[^;]*\bimmediate\b"
        r"|\b(?:insert\s+into|update|delete\s+from|truncate(?:\s+table)?)\s+"
        r"(?:(?:\w+|\{\w+\})\.)?ops_event(?:_pending|_txmark|_watermark|_seq)?\b"
        r"|\b(?:setval|nextval)\s*\([^)]*ops_event_seq\b",
        re.I,
    )

    def unsafe(sql: str) -> bool:
        return bool(forbidden.search(sql.replace('"', "")))

    for sample in (
        "set constraints ALL immediate",
        'SET CONSTRAINTS "ops"."ops_event_txmark_apply" IMMEDIATE',
        'INSERT INTO "ops"."ops_event_pending" VALUES (1)',
        "UPDATE ops_event SET seq = 3",
        "SELECT setval('ops_console.ops_event_seq', 7)",
    ):
        assert unsafe(sample)
    assert not unsafe("SELECT seq FROM ops_event")
    root = Path(__file__).resolve().parents[2]
    src = root / "src/kortravelgeo"
    sources = [src]
    assert all(directory.is_dir() for directory in sources)
    assert not [
        str(path)
        for directory in sources
        for path in directory.rglob("*.py")
        if path not in (src / "infra/ops_console_sql.py", src / "infra/ops_console.py")
        and unsafe(path.read_text(encoding="utf-8"))
    ]


def test_step_attempt_and_unrecognized_run_stay_local() -> None:
    assert ops_rest._status("MANAGED") == "NOT_STARTED"
    assert ops_rest._status("SUSPENDED") == "SUSPENDED"
    assert ops_rest._status("CANCELING") == "CANCELING"
    row = {"stepKey": "load", "status": "IN_PROGRESS", "attempts": [{"endTime": 1.0}]}
    assert ops_rest._step(row).status == "RETRYING"
    assert ops_rest._step({**row, "status": "NEW"}).status == "PENDING"
    assert ops_rest._step({**row, "attempts": [{}]}).status == "RUNNING"
