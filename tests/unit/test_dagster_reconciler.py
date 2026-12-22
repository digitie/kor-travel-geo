"""T-290k §2h DagsterJobReconciler: pure reconcile_once over stubbed rows/probe/executor."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, cast

import pytest

from kortravelgeo.api._reconciler import DagsterJobReconciler
from kortravelgeo.core.job_recovery import OrchestratorRunState, ReconcileOutcome, RunLivenessProbe

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class _FakeExecutor:
    def __init__(self) -> None:
        self.done: list[str] = []
        self.failed: list[tuple[str, str]] = []
        self.cancelled: list[str] = []
        self.progress: list[tuple[str, str | None, str | None]] = []

    async def reconcile_transition(
        self,
        job_id: str,
        *,
        state: str,
        orchestrator_run_id: str | None,
        lease_expires_at: datetime | None,
        reason: str,
    ) -> bool:
        if state == "done":
            self.done.append(job_id)
        elif state == "failed":
            self.failed.append((job_id, reason))
        else:
            self.cancelled.append(job_id)
        return True

    async def mark_done(self, job_id: str) -> None:
        self.done.append(job_id)

    async def mark_failed(self, job_id: str, message: str) -> None:
        self.failed.append((job_id, message))

    async def mark_cancelled(self, job_id: str) -> None:
        self.cancelled.append(job_id)

    async def set_progress(
        self,
        job_id: str,
        *,
        progress: float | None = None,
        stage: str | None = None,
        message: str | None = None,
    ) -> None:
        self.progress.append((job_id, stage, message))


def _probe(state: OrchestratorRunState) -> RunLivenessProbe:
    async def probe(*, run_ids: Sequence[str]) -> Mapping[str, OrchestratorRunState]:
        return dict.fromkeys(run_ids, state)

    return probe


class _StubReconciler(DagsterJobReconciler):
    def __init__(
        self,
        rows: list[dict[str, Any]],
        *,
        executor: _FakeExecutor,
        liveness_probe: RunLivenessProbe,
        orchestrator_cancel: Any,
    ) -> None:
        super().__init__(
            cast("Any", None),
            executor=cast("Any", executor),
            liveness_probe=liveness_probe,
            orchestrator_cancel=orchestrator_cancel,
        )
        self._rows = rows

    async def _reconcile_rows(self) -> list[dict[str, Any]]:
        return self._rows


def _row(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "job_id": "j1",
        "state": "running",
        "orchestrator_run_id": "r1",
        "lease_expires_at": datetime.now(UTC) + timedelta(hours=1),
    }
    base.update(over)
    return base


async def _noop_cancel(*, job_id: str, orchestrator_run_id: str | None) -> None:
    return None


@pytest.mark.asyncio
async def test_probe_timeout_keeps_every_row_and_moves_on(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def timeout(*, run_ids: Sequence[str]) -> Mapping[str, OrchestratorRunState]:
        raise TimeoutError

    created = datetime.now(UTC)
    executor = _FakeExecutor()
    reconciler = _StubReconciler(
        [
            _row(job_id=f"j{n}", orchestrator_run_id=f"r{n}", created_at=created)
            for n in range(100)
        ],
        executor=executor,
        liveness_probe=timeout,
        orchestrator_cancel=_noop_cancel,
    )
    with caplog.at_level(logging.WARNING):
        results = await reconciler.reconcile_once()
    assert {action.outcome for _, action in results} == {ReconcileOutcome.KEEP_RUNNING}
    # 가득 찬 페이지는 다음 페이지로 넘어가 뒤의 실행을 굶기지 않는다.
    assert reconciler._cursors[False] == (created, "j99")
    assert not executor.done and not executor.failed and not executor.cancelled
    assert len(caplog.records) == 1
    assert caplog.records[0].exc_info is None


@pytest.mark.asyncio
async def test_exhausted_budget_defers_the_write_and_checkpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.api import _reconciler

    clock = iter([0.0, 0.0, 6.0])
    monkeypatch.setattr(_reconciler, "monotonic", lambda: next(clock))
    created = datetime.now(UTC)
    executor = _FakeExecutor()
    reconciler = _StubReconciler(
        [_row(created_at=created), _row(job_id="j2", orchestrator_run_id="r2", created_at=created)],
        executor=executor,
        liveness_probe=_probe(OrchestratorRunState.SUCCESS),
        orchestrator_cancel=_noop_cancel,
    )
    results = await reconciler.reconcile_once()
    assert [action.outcome for _, action in results] == [ReconcileOutcome.NOOP]
    assert reconciler._cursors[False] == (created, "j1")
    assert not executor.done


@pytest.mark.asyncio
async def test_old_terminal_runs_are_confirmed_in_one_slow_call(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """운영 재현: 과거 실패 93건, 호출 한 번에 0.2초면 건별 확인은 5초에 끝나지 않는다."""

    from kortravelgeo.api import _reconciler

    now = [0.0]
    monkeypatch.setattr(_reconciler, "monotonic", lambda: now[0])
    calls: list[int] = []

    async def slow_probe(*, run_ids: Sequence[str]) -> Mapping[str, OrchestratorRunState]:
        calls.append(len(run_ids))
        now[0] += 0.2
        return dict.fromkeys(run_ids, OrchestratorRunState.FAILED)

    rows = [
        _row(job_id=f"j{n}", state="failed", orchestrator_run_id=f"r{n}", lease_expires_at=None)
        for n in range(93)
    ]
    reconciler = _StubReconciler(
        rows,
        executor=_FakeExecutor(),
        liveness_probe=slow_probe,
        orchestrator_cancel=_noop_cancel,
    )
    reconciler._scan_terminal = True
    with caplog.at_level(logging.WARNING):
        results = await reconciler.reconcile_once()
    assert len(results) == 93
    assert calls == [93]
    assert reconciler._settled_run_ids == {f"r{n}" for n in range(93)}
    assert not caplog.records


@pytest.mark.asyncio
@pytest.mark.parametrize("state", [OrchestratorRunState.UNKNOWN, OrchestratorRunState.RUNNING])
async def test_unconfirmed_or_live_run_is_never_settled(state: OrchestratorRunState) -> None:
    reconciler = _StubReconciler(
        [_row(state="failed", lease_expires_at=None)],
        executor=_FakeExecutor(),
        liveness_probe=_probe(state),
        orchestrator_cancel=_noop_cancel,
    )
    await reconciler.reconcile_once()
    assert reconciler._settled_run_ids == set()


@pytest.mark.asyncio
async def test_success_run_converges_done() -> None:
    ex = _FakeExecutor()
    rec = _StubReconciler(
        [_row()],
        executor=ex,
        liveness_probe=_probe(OrchestratorRunState.SUCCESS),
        orchestrator_cancel=_noop_cancel,
    )
    results = await rec.reconcile_once()
    assert ex.done == ["j1"]
    assert results[0][1].outcome is ReconcileOutcome.CONVERGE_DONE


@pytest.mark.asyncio
async def test_failed_run_converges_failed() -> None:
    ex = _FakeExecutor()
    rec = _StubReconciler(
        [_row()],
        executor=ex,
        liveness_probe=_probe(OrchestratorRunState.FAILED),
        orchestrator_cancel=_noop_cancel,
    )
    await rec.reconcile_once()
    assert ex.failed and ex.failed[0][0] == "j1"


@pytest.mark.asyncio
async def test_missing_run_expired_lease_fails() -> None:
    ex = _FakeExecutor()
    rec = _StubReconciler(
        [_row(orchestrator_run_id=None, lease_expires_at=None)],
        executor=ex,
        liveness_probe=_probe(OrchestratorRunState.MISSING),
        orchestrator_cancel=_noop_cancel,
    )
    await rec.reconcile_once()
    assert ex.failed and "lease expired" in ex.failed[0][1]


@pytest.mark.asyncio
async def test_missing_run_valid_lease_keeps_running() -> None:
    ex = _FakeExecutor()
    rec = _StubReconciler(
        [_row()],  # lease is 1h out
        executor=ex,
        liveness_probe=_probe(OrchestratorRunState.MISSING),
        orchestrator_cancel=_noop_cancel,
    )
    results = await rec.reconcile_once()
    assert not ex.done and not ex.failed and not ex.cancelled
    assert results[0][1].outcome is ReconcileOutcome.KEEP_RUNNING


@pytest.mark.asyncio
async def test_live_run_but_terminal_job_flags_orphan_and_terminates() -> None:
    ex = _FakeExecutor()
    cancelled: list[tuple[str, str | None]] = []

    async def cancel(*, job_id: str, orchestrator_run_id: str | None) -> None:
        cancelled.append((job_id, orchestrator_run_id))

    rec = _StubReconciler(
        [_row(state="failed")],
        executor=ex,
        liveness_probe=_probe(OrchestratorRunState.RUNNING),
        orchestrator_cancel=cancel,
    )
    results = await rec.reconcile_once()
    assert results[0][1].outcome is ReconcileOutcome.FLAG_ORPHAN
    assert cancelled == [("j1", "r1")]
    assert any("orphan" in (msg or "") for _, _, msg in ex.progress)
