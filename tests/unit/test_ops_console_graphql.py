"""운영 콘솔 GraphQL 문서가 이미지의 Dagster 스키마에 맞는지(T-329).

Dagster가 설치된 CI job(dagster)에서 돈다.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from kortravelcommon.ops.dagster_bridge import OPERATIONS, BridgeRun, DagsterBridge, DeferBridgeRun
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.pool import NullPool

from kortravelgeo.api.ops_bridge import (
    GEO_OPERATIONS,
    TAIL_EVENTS,
    FailureRecorder,
    GeoDagsterGraphQL,
)
from kortravelgeo.api.ops_console import LEDGER
from kortravelgeo.api.ops_rest import GEO_REST_OPERATIONS, _job_retry


def test_geo_graphql_documents_validate_against_dagster_schema() -> None:
    graphql = pytest.importorskip("graphql")
    schema_mod = pytest.importorskip("dagster_graphql.schema")
    schema = schema_mod.create_schema()
    documents = {**GEO_OPERATIONS, **GEO_REST_OPERATIONS}
    documents["KtOpsBridgeRunScope"] = OPERATIONS["KtOpsBridgeRunScope"]
    documents["KtOpsRunEvents"] = OPERATIONS["KtOpsRunEvents"]
    for name, document in documents.items():
        errors = graphql.validate(schema.graphql_schema, graphql.parse(document))
        assert not errors, (name, [e.message for e in errors])


def test_job_retry_distinguishes_explicit_zero_from_unknown() -> None:
    assert _job_retry({"dagster/max_retries": "0"}) == {
        "max_retries": 0, "delay_ms": None, "backoff": None,
    }
    assert _job_retry({}) is None
    for value in ("", "-1", "1.5", "none", "9" * 5000):
        assert _job_retry({"dagster/max_retries": value}) is None


def _bridge(page_limit: int) -> DagsterBridge:
    engine = Mock(spec=AsyncEngine, pool=Mock(spec=NullPool))
    return DagsterBridge(
        engine=engine, leader_engine=engine, cfg=LEDGER, graphql=Mock(),
        code_locations=["geo"], page_limit=page_limit, overlap_ids=0,
    )


def test_bridge_accepts_logs_for_run_boundaries() -> None:
    assert TAIL_EVENTS == 1000
    for limit in (1, TAIL_EVENTS):
        assert _bridge(limit).page_limit == limit


@pytest.mark.parametrize("limit", [0, -1, 1001, True, 1.5, "500"])
def test_bridge_rejects_invalid_logs_for_run_page_limit(limit: int) -> None:
    with pytest.raises(ValueError, match="logsForRun page_limit"):
        _bridge(limit)


@pytest.mark.parametrize("invalid", ["jobName", "runId", "missing", "repositoryName", "not_found"])
async def test_foreign_run_never_reads_tail_or_records_failure(invalid: str) -> None:
    origin = {"repositoryLocationName": "geo", "repositoryName": "repo"}
    node = {"__typename": "Run", "runId": "id", "jobName": "job", "repositoryOrigin": origin}
    if invalid == "missing":
        del node["runId"]
    elif invalid == "not_found":
        node = {"__typename": "RunNotFoundError"}
    elif invalid == "repositoryName":
        origin[invalid] = "foreign"
    else:
        node[invalid] = "foreign"
    graphql = Mock(execute=AsyncMock(return_value={"runOrError": node}))
    recorder = FailureRecorder(graphql, location="geo", repository="repo", telegram_enabled=False)
    run = BridgeRun("id", "geo", "job", "FAILURE", None, None, None)
    for _ in range(4):  # 범위 불일치는 장애 재시도 한도를 지나도 기록하지 않는다.
        assert await recorder.prepare_finished(run, None) is None
        graphql.execute.assert_awaited_once_with("KtOpsGeoRunFinished", {"runId": "id"})
        graphql.execute.reset_mock()
    conn = Mock()
    with pytest.raises(RuntimeError):
        await recorder(conn, run)
    conn.begin_nested.assert_not_called()


@pytest.mark.parametrize("operation", ["KtOpsRunEvents", "KtOpsGeoRunTail"])
@pytest.mark.parametrize("unverified", [{}, {"runId": "other"}, {"runId": None}])
async def test_unverified_event_defers_whole_run(
    operation: str, unverified: dict[str, str | None],
) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"logsForRun": {
            "__typename": "EventConnection", "events": [{"runId": "id"}, unverified],
        }}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        graphql = GeoDagsterGraphQL(client, "http://dagster.test/graphql")
        with pytest.raises(DeferBridgeRun):
            await graphql.execute(operation, {"runId": "id"})


@pytest.mark.parametrize("unverified", [{}, {"runId": "other"}, {"runId": None}])
async def test_unverified_tail_never_falls_back_to_metadata(
    unverified: dict[str, str | None],
) -> None:
    node = {
        "__typename": "Run", "runId": "id", "jobName": "job",
        "repositoryOrigin": {"repositoryLocationName": "geo", "repositoryName": "repo"},
    }
    events = [{"runId": "id"}, unverified]
    graphql = Mock(execute=AsyncMock(side_effect=[
        {"runOrError": dict(node)} if i % 2 == 0 else
        {"logsForRun": {"__typename": "EventConnection", "events": events}}
        for i in range(8)
    ]))
    recorder = FailureRecorder(graphql, location="geo", repository="repo", telegram_enabled=False)
    run = BridgeRun("id", "geo", "job", "FAILURE", None, None, None)
    for _ in range(4):
        with pytest.raises(DeferBridgeRun):
            await recorder.prepare_finished(run, None)
