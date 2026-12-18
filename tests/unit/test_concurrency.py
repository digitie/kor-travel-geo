from __future__ import annotations

import inspect

import pytest

from kortravelgeo.cli import main as cli_main
from kortravelgeo.infra.concurrency import (
    AdvisoryLockKey,
    AdvisoryLockNamespace,
    ConcurrentExecutionError,
    cross_process_lock,
)


class _FakeResult:
    def __init__(self, value: bool) -> None:
        self.value = value

    def scalar(self) -> bool:
        return self.value


class _FakeConnection:
    def __init__(self, *, acquired: bool) -> None:
        self.acquired = acquired
        self.calls: list[str] = []
        self.commits = 0
        self.isolation_level: str | None = None
        self.invalidated = False

    async def scalar(self, statement: object, params: object) -> bool:
        self.calls.append(str(statement))
        if "pg_try_advisory_lock" in str(statement):
            return self.acquired
        return True

    async def execute(self, statement: object, params: object) -> _FakeResult:
        # Common ``pg_advisory`` path (exclusive locks).
        self.calls.append(str(statement))
        _ = params
        if "pg_try_advisory_lock" in str(statement):
            return _FakeResult(self.acquired)
        return _FakeResult(True)

    async def execution_options(self, **options: str) -> _FakeConnection:
        self.isolation_level = options.get("isolation_level")
        return self

    async def invalidate(self) -> None:
        self.invalidated = True

    async def commit(self) -> None:
        self.commits += 1


class _FakeConnectContext:
    def __init__(self, conn: _FakeConnection) -> None:
        self.conn = conn

    async def __aenter__(self) -> _FakeConnection:
        return self.conn

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        _ = (exc_type, exc, tb)


class _FakeEngine:
    def __init__(self, conn: _FakeConnection) -> None:
        self.conn = conn

    def connect(self) -> _FakeConnectContext:
        return _FakeConnectContext(self.conn)


def test_advisory_lock_key_uses_namespace_and_resource_hash() -> None:
    key = AdvisoryLockKey.for_resource(AdvisoryLockNamespace.LOAD_JUSO_TEXT, "/data/juso.txt")

    assert key.as_int() >> 32 == AdvisoryLockNamespace.LOAD_JUSO_TEXT
    assert key.resource_hash != 0
    assert key.label().startswith("LOAD_JUSO_TEXT:")
    assert AdvisoryLockKey.global_key(AdvisoryLockNamespace.MV_REFRESH).resource_hash == 0


@pytest.mark.asyncio
async def test_cross_process_lock_unlocks_after_success() -> None:
    conn = _FakeConnection(acquired=True)

    async with cross_process_lock(
        _FakeEngine(conn),  # type: ignore[arg-type]
        AdvisoryLockKey.global_key(AdvisoryLockNamespace.MV_REFRESH),
    ):
        pass

    assert conn.calls == [
        "SELECT pg_try_advisory_lock(:lock_id)",
        "SELECT pg_advisory_unlock(:lock_id)",
    ]
    # Common ``exclusive``: a dedicated AUTOCOMMIT connection that only holds the lock.
    assert conn.isolation_level == "AUTOCOMMIT"
    assert not conn.invalidated


@pytest.mark.asyncio
async def test_cross_process_lock_raises_conflict_when_busy() -> None:
    conn = _FakeConnection(acquired=False)

    with pytest.raises(ConcurrentExecutionError) as excinfo:
        async with cross_process_lock(
            _FakeEngine(conn),  # type: ignore[arg-type]
            AdvisoryLockKey.global_key(AdvisoryLockNamespace.MV_REFRESH),
        ):
            pass

    assert excinfo.value.http_status == 409
    assert excinfo.value.code == "E0409"
    assert not any("pg_advisory_unlock" in call for call in conn.calls)


@pytest.mark.asyncio
async def test_lock_busy_raised_inside_the_body_is_not_relabelled() -> None:
    from kortravelcommon.pg_advisory import LockBusy

    conn = _FakeConnection(acquired=True)
    with pytest.raises(LockBusy):
        async with cross_process_lock(
            _FakeEngine(conn),  # type: ignore[arg-type]
            AdvisoryLockKey.global_key(AdvisoryLockNamespace.MV_REFRESH),
        ):
            raise LockBusy(1)
    assert conn.calls[-1] == "SELECT pg_advisory_unlock(:lock_id)"


def test_lock_key_values_match_common_namespaced_lock_key() -> None:
    from kortravelcommon.pg_advisory import namespaced_lock_key

    namespace = AdvisoryLockNamespace.LOAD_JUSO_TEXT
    assert AdvisoryLockKey.for_resource(namespace, "/data/juso.txt").as_int() == (
        namespaced_lock_key(namespace, "/data/juso.txt")
    )
    assert AdvisoryLockKey.global_key(namespace).as_int() == namespaced_lock_key(namespace)


@pytest.mark.asyncio
async def test_shared_source_lock_is_released_after_failure() -> None:
    conn = _FakeConnection(acquired=True)
    with pytest.raises(RuntimeError):
        async with cross_process_lock(
            _FakeEngine(conn),  # type: ignore[arg-type]
            AdvisoryLockKey.global_key(AdvisoryLockNamespace.SOURCE_STATE), shared=True,
        ):
            raise RuntimeError("적재 실패")
    # Common ``exclusive(shared=True)``: the same dedicated AUTOCOMMIT connection, shared mode.
    assert conn.calls == [
        "SELECT pg_try_advisory_lock_shared(:lock_id)",
        "SELECT pg_advisory_unlock_shared(:lock_id)",
    ]
    assert conn.isolation_level == "AUTOCOMMIT"
    assert not conn.invalidated


@pytest.mark.asyncio
async def test_shared_source_lock_busy_is_a_conflict() -> None:
    conn = _FakeConnection(acquired=False)
    with pytest.raises(ConcurrentExecutionError):
        async with cross_process_lock(
            _FakeEngine(conn),  # type: ignore[arg-type]
            AdvisoryLockKey.global_key(AdvisoryLockNamespace.SOURCE_STATE), shared=True,
        ):
            pass
    assert conn.calls == ["SELECT pg_try_advisory_lock_shared(:lock_id)"]


def test_cli_and_api_register_cross_process_lock_helpers() -> None:
    from kortravelgeo.loaders import batch_dag

    cli_source = inspect.getsource(cli_main)
    # Per-source cross-process locking moved from the retired in-process handlers into the
    # Dagster-executed batch DAG leaf (T-290k): each source loader runs under its own lock.
    dag_source = inspect.getsource(batch_dag)

    for name in (
        "LOAD_JUSO_TEXT",
        "LOAD_DAILY_JUSO",
        "LOAD_PARCEL_LINK",
        "LOAD_ROADADDR_ENTRANCES",
        "MV_REFRESH",
        "BACKUP_CREATE",
        "RESTORE_CREATE",
    ):
        assert name in cli_source

    assert "lock_conflict" in dag_source
    assert "cross_process_lock" in dag_source
    assert "AdvisoryLockNamespace.LOAD_JUSO_TEXT" in dag_source
    assert "on_busy" not in inspect.getsource(cross_process_lock)
