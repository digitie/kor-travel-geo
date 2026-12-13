"""Geo 자원 화면의 읽기 전용 수집기."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import httpx
from kortravelcommon.ops.models import OpsDatabase, OpsResources, OpsRunQueue
from kortravelcommon.ops.resources import read_prometheus
from sqlalchemy import text

if TYPE_CHECKING:
    from kortravelgeo.api.ops_rest import OpsRest


async def _prom(rest: OpsRest) -> Any:
    settings = rest.settings
    targets = tuple(
        ("odroid", name) for name in settings.ops_resource_containers.split(",") if name
    )
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as client:
        return await read_prometheus(
            client,
            settings.ops_prometheus_url,
            container_targets=targets,
            shared_network_targets=targets if settings.ops_host_network else (),
            mount_targets=(("n150", "/"), ("odroid", "/"), ("odroid", "/mnt/media")),
        )


async def _db(rest: OpsRest) -> OpsDatabase:
    async with rest.engine.begin() as conn:
        await conn.execute(text("SET LOCAL statement_timeout = '1500ms'"))
        row = (
            (
                await conn.execute(
                    text("""
            WITH activity AS MATERIALIZED (
                SELECT pid, state, xact_start, wait_event_type FROM ops_monitor.db_activity()
            )
            SELECT pg_database_size(current_database()) AS size_bytes,
                count(DISTINCT pid) FILTER (WHERE wait_event_type = 'Lock') AS lock_waits,
                (SELECT coalesce(json_agg(t), '[]'::json) FROM (
                    SELECT pid, state, NULL AS application_name, NULL AS query_fingerprint,
                     floor(extract(epoch FROM now() - xact_start) * 1000)::bigint AS xact_age_ms
                    FROM activity WHERE xact_start < now() - interval '1 minute'
                    ORDER BY xact_start, pid LIMIT 50
                ) AS t) AS long_transactions
            FROM activity
        """)
                )
            )
            .mappings()
            .one()
        )
        tables = (
            (
                await conn.execute(
                    text("""
            SELECT schemaname || '.' || relname AS "table", n_dead_tup, last_autovacuum
            FROM pg_stat_user_tables WHERE n_dead_tup > 0
            ORDER BY n_dead_tup DESC, schemaname, relname LIMIT 10
        """)
                )
            )
            .mappings()
            .all()
        )
        return OpsDatabase.model_validate({**row, "dead_tuple_top": [dict(t) for t in tables]})


async def _queue(rest: OpsRest) -> OpsRunQueue:
    data = await rest.gql(
        "KtGeoResourceCounts",
        {
            "queued": {"tags": [rest.repository_tag], "statuses": ["QUEUED"]},
            "running": {
                "tags": [rest.repository_tag],
                "statuses": ["STARTING", "STARTED", "CANCELING"],
            },
        },
    )
    return OpsRunQueue(
        counts_scope="app",
        queued=data["queued"]["count"],
        in_progress=data["running"]["count"],
        max_concurrent=None,
    )


async def resources(rest: OpsRest) -> tuple[OpsResources, list[dict[str, Any]]]:
    """원천별 지연이나 권한 오류를 나머지 지표와 격리한다."""

    async def collect(name: str, reader: Any) -> tuple[Any, dict[str, Any]]:
        status: dict[str, Any] = {"name": name, "checked_at": datetime.now(UTC), "status": "ok"}
        try:
            async with asyncio.timeout(5):
                result = await reader(rest)
                if name == "prometheus":
                    hosts, containers, source = result
                    return (hosts, containers), source.model_dump()
                return result, status
        except Exception as exc:
            reason = "TIMEOUT" if isinstance(exc, TimeoutError) else "QUERY_FAILED"
            return None, {**status, "status": "unavailable", "reason": reason}

    prom, db, dagster = await asyncio.gather(
        collect("prometheus", _prom), collect("postgres", _db), collect("dagster", _queue)
    )
    hosts, containers = prom[0] or (None, None)
    return OpsResources(
        hosts=hosts,
        containers=containers,
        db=db[0],
        run_queue=dagster[0],
        concurrency=None,
        valkey=None,
    ), [prom[1], db[1], dagster[1]]
