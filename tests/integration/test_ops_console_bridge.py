"""운영 콘솔 Dagster 브리지 콜백(run 요약·실패 서명·경보 전달)을 실제 PostgreSQL로
확인한다(T-329, opt-in).

Dagster는 띄우지 않는다. 가짜 GraphQL 응답으로 실제 브리지 주기와 종료 콜백을 확인한다.
``ktgctl init-db`` + ``alembic stamp head`` DB가 필요하다.
"""

from __future__ import annotations

import base64
import json
import os
import time
import uuid
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from kortravelcommon.ops.dagster_bridge import BridgeRun
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from kortravelgeo.api.ops_bridge import FailureRecorder, OpsBridge, TelegramAlertSender
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

pytestmark = pytest.mark.asyncio
LOCATION = "kortravelgeo_dagster.definitions"
REPOSITORY = "__repository__"
_APP_FRAME = '  File "/app/src/kortravelgeo/loaders/x.py", line 9, in load'


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    eng = make_async_engine(Settings(pg_dsn=dsn))
    try:
        await require_disposable_database(eng)
        yield eng
    finally:
        await eng.dispose()


class FakeGraphQL:
    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}

    async def execute(self, operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        run = self.runs[variables["runId"]]
        if operation == "KtOpsGeoRunTail":
            assert variables["limit"] == 1000
            return {"logsForRun": {"__typename": "EventConnection",
                                   "events": run["eventConnection"]["events"]}}
        assert operation == "KtOpsGeoRunFinished"
        return {"runOrError": {k: v for k, v in run.items() if k != "eventConnection"}}


def _failed_run(run_id: str, job: str, *, error_class: str = "ValueError") -> dict[str, Any]:
    now = time.time()
    return {
        "__typename": "Run", "runId": run_id, "jobName": job, "status": "FAILURE",
        "repositoryOrigin": {"repositoryLocationName": LOCATION, "repositoryName": REPOSITORY},
        "startTime": now - 30, "endTime": now, "parentRunId": None,
        "tags": [{"key": "dagster/schedule_name", "value": "nightly"},
                 {"key": "dagster/failure_reason", "value": "STEP_FAILURE"}],
        "eventConnection": {"events": [{
            "__typename": "ExecutionStepFailureEvent", "runId": run_id, "stepKey": "load_step[3]",
            "timestamp": str(int(now * 1000)), "message": "step failed",
            "error": {
                "className": "DagsterExecutionStepExecutionError",
                "message": "wrapper", "stack": [],
                "cause": {"className": error_class,
                          "message": f"bad row id=42 run={run_id} serviceKey=abc",
                          "stack": [_APP_FRAME],
                          "cause": None},
            },
        }]},
    }


def _ok_run(run_id: str, job: str) -> dict[str, Any]:
    now = time.time()
    return {"__typename": "Run", "runId": run_id, "jobName": job, "status": "SUCCESS",
            "repositoryOrigin": {"repositoryLocationName": LOCATION, "repositoryName": REPOSITORY},
            "startTime": now - 5, "endTime": now + 1, "parentRunId": None, "tags": [],
            "eventConnection": {"events": []}}


async def _prepare(recorder: FailureRecorder, run: BridgeRun) -> BridgeRun:
    payload = await recorder.prepare_finished(run, None)
    assert payload is not None
    return replace(run, terminal_payload=payload)


async def _finish(engine: AsyncEngine, recorder: FailureRecorder, fake: FakeGraphQL,
                  run: dict[str, Any]) -> None:
    bridge_run = BridgeRun(run["runId"], LOCATION, run["jobName"], run["status"],
                           run["endTime"], run["startTime"], run["endTime"])
    fake.runs[run["runId"]] = run
    bridge_run = await _prepare(recorder, bridge_run)
    async with engine.begin() as conn:
        await recorder(conn, bridge_run)


@pytest.mark.parametrize(("mismatch", "fail_insert"), [
    ("detail", False), ("logs_missing", False), ("logs_foreign", False),
    ("tail_missing", False), ("tail_foreign", False), ("tail_missing", True),
])
async def test_poll_defers_only_unverified_run_and_retries_without_losing_events(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch, mismatch: str, fail_insert: bool,
) -> None:
    delayed, valid = str(uuid.uuid4()), str(uuid.uuid4())
    fake = FakeGraphQL()
    async with engine.connect() as conn:
        watermark = await conn.scalar(text(
            "SELECT runs_updated_after FROM ops.ops_bridge_state WHERE id = 1"
        ))
    anchor = max(time.time() - 120, watermark or 0)
    for key in (delayed, valid):
        row = _failed_run(key, f"job_{key}", error_class=f"E{key[:8]}")
        row["updateTime"] = anchor if key == delayed else anchor + 120
        fake.runs[key] = row
    calls: list[tuple[str, str]] = []
    retry = False
    final_cursor = base64.b64encode(b'{"type":"STORAGE_ID","value":1123}').decode()

    async def respond(*args: Any, **kwargs: Any) -> httpx.Response:
        request = kwargs["json"]
        op, variables = request["operationName"], request["variables"]
        if op == "KtOpsRunsUpdatedSince":
            # 보류한 실행이 30초 겹침 구간 밖에 있어도 다음 주기에 다시 읽어야 한다.
            rows = [run for run in fake.runs.values()
                    if run["updateTime"] > variables["filter"]["updatedAfter"]]
            return httpx.Response(200, json={"data": {
                "runsOrError": {"__typename": "Runs", "results": rows},
            }})
        key = variables["runId"]
        calls.append((op, key))
        invalid = key == delayed and not retry
        bad_event = {} if mismatch.endswith("_missing") else {"runId": valid}
        if op == "KtOpsRunEvents":
            event = {"runId": key, "timestamp": "1700000000000", "stepKey": "load_step",
                     "eventType": "STEP_FAILURE", "level": "ERROR"}
            events = [event, bad_event] if invalid and mismatch.startswith("logs") else [event]
            data = {"logsForRun": {"__typename": "EventConnection", "events": events,
                                   "hasMore": False, "cursor": final_cursor}}
        else:
            data = await fake.execute(op, variables)
            if op == "KtOpsGeoRunTail":
                assert json.loads(base64.b64decode(variables["afterCursor"]))["value"] == 123
                if invalid and mismatch.startswith("tail"):
                    tail = data["logsForRun"]
                    tail["events"] = [*tail["events"], bad_event]
            elif invalid and mismatch == "detail":
                data["runOrError"]["jobName"] = "foreign"
        return httpx.Response(200, json={"data": data})

    async def counts(key: str) -> tuple[int, ...]:
        async with engine.connect() as conn:
            return tuple((await conn.execute(text("""
                SELECT (SELECT count(*) FROM ops.ops_bridge_run WHERE run_id = :r),
                       (SELECT count(*) FROM ops.ops_event WHERE data->>'run_id' = :r),
                       (SELECT count(*) FROM ops.ops_run_summary WHERE run_id = :r),
                       (SELECT count(*) FROM ops.ops_failure_occurrence WHERE run_id = :r),
                       (SELECT count(*) FROM ops.ops_alert_delivery WHERE run_id = :r)
            """), {"r": key})).one())

    monkeypatch.setattr("kortravelgeo.api.ops_bridge.bounded_request", respond)
    settings = Settings(pg_dsn=os.environ["KTG_TEST_PG_DSN"], ops_telegram_bot_token="123:abc",
                        ops_telegram_chat_id="-1")
    bridge = OpsBridge(settings, engine=engine)
    try:
        if fail_insert:
            async def reject_summary(conn: AsyncConnection, *args: Any) -> None:
                # 경보를 쓴 뒤 마지막 요약 INSERT에서 실제 NOT NULL 위반을 일으킨다.
                await conn.execute(text("INSERT INTO ops.ops_run_summary (run_id) VALUES (NULL)"))

            with monkeypatch.context() as patch:
                patch.setattr(bridge.recorder, "_summary", reject_summary)
                with pytest.raises(IntegrityError):
                    await bridge.bridge.poll_once()
            for key in (delayed, valid):
                assert await counts(key) == (0, 0, 0, 0, 0)
            async with engine.connect() as conn:
                assert await conn.scalar(text(
                    "SELECT runs_updated_after FROM ops.ops_bridge_state WHERE id = 1"
                )) == watermark
            calls.clear()

        first = await bridge.bridge.poll_once()
        assert first and first.runs_seen == 2
        assert first.run_ids == [valid] and first.finished == 1
        assert await counts(delayed) == (0, 0, 0, 0, 0)
        assert await counts(valid) == (1, 3, 1, 1, 1)
        assert calls.count(("KtOpsGeoRunTail", delayed)) == int(mismatch.startswith("tail"))
        bridge.recorder.batch_committed()
        retry = True
        second = await bridge.bridge.poll_once()
        assert second and second.run_ids == [delayed] and second.finished == 1
        bridge.recorder.batch_committed()
        third = await bridge.bridge.poll_once()
        assert third and third.finished == 0
        for key in (delayed, valid):
            assert await counts(key) == (1, 3, 1, 1, 1)
            async with engine.connect() as conn:
                assert (await conn.execute(text(
                    "SELECT finished, log_cursor FROM ops.ops_bridge_run WHERE run_id = :r"
                ), {"r": key})).one() == (True, final_cursor)
        assert calls.count(("KtOpsGeoRunFinished", valid)) == 1
        assert calls.count(("KtOpsGeoRunTail", valid)) == 1
    finally:
        await bridge.stop()


async def test_failure_signature_lifecycle_and_alert_delivery(engine: AsyncEngine) -> None:
    job = f"t329_job_{uuid.uuid4().hex[:8]}"
    fake = FakeGraphQL()
    recorder = FailureRecorder(
        fake,  # type: ignore[arg-type]
        location=LOCATION, repository=REPOSITORY, telegram_enabled=True,
    )
    first, second = str(uuid.uuid4()), str(uuid.uuid4())
    await _finish(engine, recorder, fake, _failed_run(first, job))
    await _finish(engine, recorder, fake, _failed_run(first, job))  # 재처리 — 두 번 세지 않는다
    await _finish(engine, recorder, fake, _failed_run(second, job))  # 1시간 안 재발 — 경보 묶음
    async with engine.connect() as conn:
        sig = (await conn.execute(text(
            "SELECT signature, count_total, state, components, sample_message "
            "FROM ops.ops_failure_signature WHERE $1 = ANY(job_keys)".replace(
                "$1", "CAST(:job AS text)")), {"job": f"{LOCATION}:{job}"})).one()
        deliveries = (await conn.execute(text(
            "SELECT run_id, status FROM ops.ops_alert_delivery WHERE signature = :s"),
            {"s": sig[0]})).all()
        summary = (await conn.execute(text(
            "SELECT trigger_kind, trigger_name, signature, duration_ms FROM ops.ops_run_summary "
            "WHERE run_id = :r"), {"r": first})).one()
        events = (await conn.execute(text(
            "SELECT kind, data FROM ops.ops_event WHERE topic = 'failure.signature' AND key = :s "
            "ORDER BY seq"), {"s": sig[0]})).all()
    components = sig[3] if isinstance(sig[3], dict) else json.loads(sig[3])
    assert sig[0].startswith("v1:") and sig[1] == 2 and sig[2] == "open"
    assert components["root_error_class"] == "ValueError"  # Dagster wrapper를 벗긴다
    assert components["step_key_normalized"] == "load_step"
    assert components["app_frame"] == "kortravelgeo.loaders.x:load"
    assert "abc" not in (sig[4] or "")  # 표본 message도 가린다
    assert deliveries == [(first, "pending")]
    assert summary[0] == "schedule" and summary[1] == "nightly" and summary[2] == sig[0]
    assert [k for k, _ in events] == ["signature.created", "signature.recurred"]
    assert all("message" not in d and "sample_message" not in d for _, d in events)

    ok = str(uuid.uuid4())
    await _finish(engine, recorder, fake, _ok_run(ok, job))
    third = str(uuid.uuid4())
    await _finish(engine, recorder, fake, _failed_run(third, job))  # 해소 뒤 재발 → 다시 경보
    async with engine.connect() as conn:
        state = await conn.scalar(text(
            "SELECT state FROM ops.ops_failure_signature WHERE signature = :s"), {"s": sig[0]})
        runs = set((await conn.execute(text(
            "SELECT run_id FROM ops.ops_alert_delivery WHERE signature = :s"),
            {"s": sig[0]})).scalars())
    assert state == "open" and runs == {first, third}

    sent: list[dict[str, Any]] = []

    def telegram(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    settings = Settings(ops_telegram_bot_token="123:abc", ops_telegram_chat_id="-1")
    sender = TelegramAlertSender(settings, transport=httpx.MockTransport(telegram))
    async with engine.begin() as conn:  # TTL을 지난 것처럼
        await conn.execute(text("UPDATE ops.ops_alert_delivery SET next_attempt_at = now() "
                                "WHERE signature = :s"), {"s": sig[0]})
    await sender.sweep(engine, limit=100)
    mine = [m["text"] for m in sent if sig[0] in m["text"]]  # 다른 시험의 남은 행도 함께 간다
    assert len(mine) == 2 and all(t.startswith(f"[geo] {job} · {sig[0]}") for t in mine)
    async with engine.connect() as conn:
        statuses = set((await conn.execute(text(
            "SELECT status FROM ops.ops_alert_delivery WHERE signature = :s"),
            {"s": sig[0]})).scalars())
    assert statuses == {"sent"}


async def test_infra_failures_get_a_fixed_signature_without_telegram(engine: AsyncEngine) -> None:
    job = f"t329_job_{uuid.uuid4().hex[:8]}"
    fake = FakeGraphQL()
    recorder = FailureRecorder(
        fake,  # type: ignore[arg-type]
        location=LOCATION, repository=REPOSITORY, telegram_enabled=True,
    )
    run = _failed_run(str(uuid.uuid4()), job)
    run["tags"] = [{"key": "dagster/failure_reason", "value": "UNEXPECTED_TERMINATION"}]
    run["eventConnection"] = {"events": []}
    await _finish(engine, recorder, fake, run)
    async with engine.connect() as conn:
        delivered = await conn.scalar(text(
            "SELECT status FROM ops.ops_alert_delivery WHERE signature = "
            "'infra:UNEXPECTED_TERMINATION' AND run_id = :r"), {"r": run["runId"]})
        signature = await conn.scalar(text(
            "SELECT signature FROM ops.ops_run_summary WHERE run_id = :r"), {"r": run["runId"]})
    # 경보 등급을 낮춘다 — 보내지 않고 suppressed로만 남긴다(§8).
    assert signature == "infra:UNEXPECTED_TERMINATION" and delivered in (None, "suppressed")


async def test_failed_delivery_waits_for_backoff(engine: AsyncEngine) -> None:
    job = f"t329_job_{uuid.uuid4().hex[:8]}"
    fake = FakeGraphQL()
    recorder = FailureRecorder(
        fake,  # type: ignore[arg-type]
        location=LOCATION, repository=REPOSITORY, telegram_enabled=True,
    )
    run = _failed_run(str(uuid.uuid4()), job, error_class=f"E{uuid.uuid4().hex[:6]}")
    await _finish(engine, recorder, fake, run)
    calls: list[int] = []

    def limited(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(429)

    settings = Settings(ops_telegram_bot_token="123:abc", ops_telegram_chat_id="-1")
    sender = TelegramAlertSender(settings, transport=httpx.MockTransport(limited))
    for _ in range(4):  # 연달아 sweep해도 backoff가 지나기 전에는 다시 보내지 않는다
        await sender.sweep(engine, limit=100)
    async with engine.connect() as conn:
        row = (await conn.execute(text(
            "SELECT status, attempts FROM ops.ops_alert_delivery WHERE run_id = :r"),
            {"r": run["runId"]})).one()
    assert row == ("failed", 1)


async def test_hangul_messages_are_not_stored_and_bad_runs_are_skipped(
    engine: AsyncEngine,
) -> None:
    job = f"t329_job_{uuid.uuid4().hex[:8]}"
    fake = FakeGraphQL()
    recorder = FailureRecorder(
        fake,  # type: ignore[arg-type]
        location=LOCATION, repository=REPOSITORY, telegram_enabled=False,
    )
    run = _failed_run(str(uuid.uuid4()), job, error_class=f"E{uuid.uuid4().hex[:6]}")
    cause = run["eventConnection"]["events"][0]["error"]["cause"]
    cause["message"] = '잘못된 값: "서울특별시 종로구 세종대로 209"'
    await _finish(engine, recorder, fake, run)
    async with engine.connect() as conn:
        sample = await conn.scalar(text(
            "SELECT s.sample_message FROM ops.ops_failure_signature s JOIN "
            "ops.ops_failure_occurrence o USING (signature) WHERE o.run_id = :r"),
            {"r": run["runId"]})
    assert sample is not None and "세종대로" not in sample

    broken = _failed_run(str(uuid.uuid4()), job)
    broken["startTime"] = "not-a-number"  # 이 run만 기록 실패 — 예외가 주기를 멈추지 않는다
    await _finish(engine, recorder, fake, broken)


async def test_dagster_outage_retries_the_cycle_then_records_without_facts(
    engine: AsyncEngine,
) -> None:
    from kortravelcommon.ops.dagster_bridge import DagsterUnavailable

    class Down:
        async def execute(self, operation: str, variables: dict[str, Any]) -> dict[str, Any]:
            raise DagsterUnavailable("HTTP_502")

    recorder = FailureRecorder(
        Down(),  # type: ignore[arg-type]
        location=LOCATION, repository=REPOSITORY, telegram_enabled=False,
    )
    run_id = str(uuid.uuid4())
    run = BridgeRun(run_id, LOCATION, f"t329_job_{uuid.uuid4().hex[:8]}", "SUCCESS",
                    time.time(), time.time() - 1, time.time())
    for _ in range(2):  # 주기 전체를 되돌려 다음 주기가 다시 처리한다
        with pytest.raises(DagsterUnavailable):
            await _prepare(recorder, run)
    prepared = await _prepare(recorder, run)
    async with engine.begin() as conn:  # 세 번째에는 사실 없이라도 기록하고 넘어간다
        await recorder(conn, prepared)
    async with engine.connect() as conn:
        status = await conn.scalar(text(
            "SELECT status FROM ops.ops_run_summary WHERE run_id = :r"), {"r": run_id})
    assert status == "SUCCESS"


async def test_tail_error_retries_before_recording_failure(engine: AsyncEngine) -> None:
    from kortravelcommon.ops.dagster_bridge import DagsterUnavailable

    class TransientError(FakeGraphQL):
        failed = False

        async def execute(self, operation: str, variables: dict[str, Any]) -> dict[str, Any]:
            if operation == "KtOpsGeoRunTail" and not self.failed:
                self.failed = True
                return {"logsForRun": {"__typename": "PythonError"}}
            return await super().execute(operation, variables)

    fake = TransientError()
    recorder = FailureRecorder(
        fake,  # type: ignore[arg-type]
        location=LOCATION, repository=REPOSITORY, telegram_enabled=False,
    )
    run = _failed_run(str(uuid.uuid4()), f"t329_job_{uuid.uuid4().hex[:8]}")
    with pytest.raises(DagsterUnavailable):
        await _finish(engine, recorder, fake, run)
    await _finish(engine, recorder, fake, run)
    async with engine.connect() as conn:
        assert await conn.scalar(text(
            "SELECT s.components ->> 'root_error_class' FROM ops.ops_failure_signature s "
            "JOIN ops.ops_failure_occurrence o USING (signature) WHERE o.run_id = :r"
        ), {"r": run["runId"]}) == "ValueError"


@pytest.mark.parametrize("success_at", [1, 3])
async def test_tail_failure_preserves_timeout_tags_across_batch_rollbacks(
    engine: AsyncEngine, success_at: int,
) -> None:
    from kortravelcommon.ops.dagster_bridge import DagsterUnavailable

    class NoTail(FakeGraphQL):
        def __init__(self) -> None:
            super().__init__()
            self.attempts: dict[str, int] = {}

        async def execute(self, operation: str, variables: dict[str, Any]) -> dict[str, Any]:
            key = variables["runId"]
            if operation == "KtOpsGeoRunFinished":
                self.attempts[key] = self.attempts.get(key, 0) + 1
                if key == next(iter(self.runs)) and self.attempts[key] > success_at:
                    raise DagsterUnavailable("HTTP_503")
            elif self.attempts[key] != success_at or key != next(iter(self.runs)):
                raise DagsterUnavailable("HTTP_500")
            return await super().execute(operation, variables)

    fake = NoTail()
    recorder = FailureRecorder(
        fake,  # type: ignore[arg-type]
        location=LOCATION, repository=REPOSITORY, telegram_enabled=False,
    )
    runs = []
    for _ in range(2):
        run_id = str(uuid.uuid4())
        job = f"t329_job_{uuid.uuid4().hex[:8]}"
        row = fake.runs[run_id] = _failed_run(run_id, job)
        row.update(status="CANCELED", tags=[{"key": "dagster/max_runtime", "value": "10"}])
        runs.append(BridgeRun(run_id, LOCATION, job, "CANCELED", row["endTime"],
                              row["startTime"], row["endTime"]))
    for _ in range(4):
        with pytest.raises(DagsterUnavailable):
            for run in runs:
                await _prepare(recorder, run)
    prepared = [await _prepare(recorder, run) for run in runs]
    async with engine.begin() as conn:
        for run in prepared:
            await recorder(conn, run)
    recorder.batch_committed()
    async with engine.connect() as conn:
        for run in runs:
            signature = await conn.scalar(text(
                "SELECT signature FROM ops.ops_failure_occurrence WHERE run_id = :r"
            ), {"r": run.run_id})
            assert signature and not signature.startswith("CANCELED:manual:")
