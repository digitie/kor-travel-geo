"""운영 콘솔 GraphQL 문서가 이미지의 Dagster 스키마에 맞는지(T-329).

Dagster가 설치된 CI job(dagster)에서 돈다.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from kortravelcommon.ops.dagster_bridge import DagsterBridge
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.pool import NullPool

from kortravelgeo.api.ops_bridge import GEO_OPERATIONS, TAIL_EVENTS
from kortravelgeo.api.ops_console import LEDGER
from kortravelgeo.api.ops_rest import GEO_REST_OPERATIONS, _job_retry


def test_geo_graphql_documents_validate_against_dagster_schema() -> None:
    graphql = pytest.importorskip("graphql")
    schema_mod = pytest.importorskip("dagster_graphql.schema")
    schema = schema_mod.create_schema()
    for name, document in {**GEO_OPERATIONS, **GEO_REST_OPERATIONS}.items():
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
