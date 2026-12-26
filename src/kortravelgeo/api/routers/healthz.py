"""Health endpoints."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final, cast

from fastapi import APIRouter, Request, Response
from kortravelcommon import pool_status
from kortravelcommon.health import ProbeFailure, bounded_probe, liveness, readiness_status_code
from sqlalchemy import text

from kortravelgeo.api.admission import AdmissionScopeSnapshot
from kortravelgeo.dto.health import (
    ComponentStatus,
    ReadinessComponent,
    ReadinessResponse,
    ReadinessStatus,
    VersionResponse,
)
from kortravelgeo.settings import Settings, get_settings
from kortravelgeo.version import __version__, source_commit

router = APIRouter(tags=["health"])
#: 버전 접두가 없는 운영 경로. ``/v1/healthz``와 ``/v1/readyz``는 같은 답을 주는 별칭이다.
root_router = APIRouter(tags=["health"])

#: 준비되지 않아도 본문은 200과 같은 모양이다.
_NOT_READY: Final[dict[int | str, dict[str, Any]]] = {
    503: {
        "model": ReadinessResponse,
        "description": "준비되지 않았다. DB에 연결하지 못하거나 연결 풀이 가득 찼다.",
    }
}

# Relations geocode/search read directly. When they are missing, unpopulated or empty (before
# the first load, after a restore without MV data, mid refresh) requests return nothing or fall
# into slow fallbacks that hit statement_timeout (2026-09-28). An empty DB before the first
# load is a legitimate state, so this only marks readiness degraded (HTTP 200), never 503.
_SERVING_RELATIONS = ("mv_geocode_target", "mv_geocode_text_search")
_SERVING_CATALOG_SQL = """
SELECT r.relation_name, c.relispopulated
  FROM unnest(CAST(:names AS text[])) AS r(relation_name)
  LEFT JOIN pg_class c ON c.oid = to_regclass(r.relation_name)
"""


@root_router.get("/health")
@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return liveness()


@root_router.get("/version")
async def version() -> VersionResponse:
    return VersionResponse(
        service="kor-travel-geo-api", version=__version__, commit=source_commit()
    )


@root_router.get(
    "/readyz",
    response_model=ReadinessResponse,
    response_model_exclude_none=True,
    responses=_NOT_READY,
)
@router.get(
    "/readyz",
    response_model=ReadinessResponse,
    response_model_exclude_none=True,
    responses=_NOT_READY,
)
async def readyz(request: Request, response: Response) -> ReadinessResponse:
    client = getattr(request.app.state, "client", None)
    engine = getattr(client, "engine", None)
    settings = get_settings()

    if engine is None:
        response.status_code = 503
        components = {
            "database": ReadinessComponent(
                status="unavailable",
                detail={"reason": "client_not_started"},
            ),
            "pool": ReadinessComponent(status="unknown"),
        }
        admission = _admission_component(request, settings)
        if admission is not None:
            components["admission"] = admission
        return ReadinessResponse(
            status="unavailable",
            ready=False,
            degraded=True,
            components=components,
        )

    pool = _pool_component(engine, settings)
    if pool.status == "saturated":
        response.status_code = 503
        components = {
            "database": ReadinessComponent(
                status="skipped",
                detail={"reason": "pool_saturated"},
            ),
            "pool": pool,
        }
        admission = _admission_component(request, settings)
        if admission is not None:
            components["admission"] = admission
        return ReadinessResponse(
            status="unavailable",
            ready=False,
            degraded=True,
            components=components,
        )

    database = await _database_component(engine, settings.api_readiness_timeout_ms)
    serving = (
        await _serving_component(engine, settings.api_readiness_timeout_ms)
        if database.status == "ok"
        else ReadinessComponent(status="skipped", detail={"reason": "database_unavailable"})
    )
    admission = _admission_component(request, settings)
    ready = database.status == "ok"
    degraded = (
        database.status != "ok"
        or pool.status == "degraded"
        or serving.status == "degraded"
        or (admission is not None and admission.status in {"degraded", "saturated"})
    )
    response.status_code = readiness_status_code(ready)
    components = {"database": database, "pool": pool, "serving": serving}
    if admission is not None:
        components["admission"] = admission
    return ReadinessResponse(
        status=_readiness_status(ready=ready, degraded=degraded),
        ready=ready,
        degraded=degraded,
        components=components,
    )


async def _database_component(engine: Any, timeout_ms: int) -> ReadinessComponent:
    result = await bounded_probe(lambda: probe_database(engine), timeout_seconds=timeout_ms / 1000)
    if isinstance(result, ProbeFailure):
        return ReadinessComponent(
            status="unavailable", latency_ms=result.latency_ms, error_type=result.error_type
        )

    row = result.value
    return ReadinessComponent(
        status="ok",
        latency_ms=result.latency_ms,
        detail={
            "current_database": str(row.get("current_database") or ""),
            "postgres_version": str(row.get("postgres_version") or ""),
        },
    )


async def probe_database(engine: Any) -> dict[str, Any]:
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text(
                    """
SELECT current_database() AS current_database,
       current_setting('server_version') AS postgres_version
"""
                )
            )
        ).mappings().one()
    return dict(row)


async def _serving_component(engine: Any, timeout_ms: int) -> ReadinessComponent:
    """Serving MV state: ``ok``, ``degraded`` (a relation is not ok) or ``unknown``.

    A failed or slow probe reports ``unknown`` and does not flip ``degraded`` (same as the pool
    component): the database probe alone decides readiness.
    """
    result = await bounded_probe(
        lambda: _probe_serving_relations(engine), timeout_seconds=timeout_ms / 1000
    )
    if isinstance(result, ProbeFailure):
        return ReadinessComponent(
            status="unknown", latency_ms=result.latency_ms, error_type=result.error_type
        )
    relations = result.value
    ok = all(state == "ok" for state in relations.values())
    return ReadinessComponent(
        status="ok" if ok else "degraded",
        latency_ms=result.latency_ms,
        detail={"relations": relations},
    )


async def _probe_serving_relations(engine: Any) -> dict[str, str]:
    """Per relation ``ok``/``empty``/``not_populated``/``missing``.

    Never ``count(*)`` (6.4M rows each). The catalog lookup settles missing/unpopulated
    relations (selecting from an unpopulated MV raises), then one ``EXISTS (SELECT 1 ...)``
    per populated relation stops at the first row.
    """
    async with engine.connect() as conn:
        catalog = (
            await conn.execute(
                text(_SERVING_CATALOG_SQL),
                {"names": list(_SERVING_RELATIONS)},
            )
        ).mappings().all()
        states: dict[str, str] = {}
        populated: list[str] = []
        for row in catalog:
            name = str(row["relation_name"])
            if row["relispopulated"] is None:
                states[name] = "missing"
            elif not row["relispopulated"]:
                states[name] = "not_populated"
            else:
                populated.append(name)
        if populated:
            # Names come from the fixed _SERVING_RELATIONS allowlist, never from input.
            exists_sql = "SELECT " + ", ".join(
                f"EXISTS (SELECT 1 FROM {name}) AS {name}" for name in populated
            )
            found = (await conn.execute(text(exists_sql))).mappings().one()
            for name in populated:
                states[name] = "ok" if found[name] else "empty"
    return {name: states.get(name, "missing") for name in _SERVING_RELATIONS}


def _pool_component(engine: Any, settings: Settings) -> ReadinessComponent:
    pool = getattr(getattr(engine, "sync_engine", engine), "pool", None)
    status = pool_status.read_pool_status(pool)
    size, checked_in, checked_out = status.size, status.checkedin, status.checkedout
    if size is None or checked_in is None or checked_out is None:
        return ReadinessComponent(status="unknown")

    capacity = int(settings.pg_pool_size) + int(settings.pg_max_overflow)
    utilization = checked_out / capacity if capacity > 0 else 1.0
    detail = {
        "size": size,
        "checked_in": checked_in,
        "checked_out": checked_out,
        "overflow": status.overflow,
        "capacity": capacity,
        "utilization": round(utilization, 4),
        "timeout_ms": settings.pg_pool_timeout_ms,
    }
    if checked_out >= capacity and checked_in <= 0:
        return ReadinessComponent(status="saturated", detail=detail)
    if utilization >= 0.8:
        return ReadinessComponent(status="degraded", detail=detail)
    return ReadinessComponent(status="ok", detail=detail)


def _admission_component(request: Request, settings: Settings) -> ReadinessComponent | None:
    controller = getattr(request.app.state, "admission_control", None)
    snapshots_method = getattr(controller, "snapshots", None)
    if not callable(snapshots_method):
        return None

    snapshots = tuple(cast("Sequence[AdmissionScopeSnapshot]", snapshots_method()))
    if not snapshots:
        return None

    max_utilization = max(snapshot.utilization for snapshot in snapshots)
    status: ComponentStatus = "ok"
    if any(snapshot.available <= 0 for snapshot in snapshots):
        status = "saturated"
    elif max_utilization >= 0.8:
        status = "degraded"
    return ReadinessComponent(
        status=status,
        detail={
            "timeout_ms": settings.api_admission_timeout_ms,
            "max_utilization": round(max_utilization, 4),
            "scopes": [
                {
                    "scope": snapshot.scope,
                    "limit": snapshot.limit,
                    "in_use": snapshot.in_use,
                    "available": snapshot.available,
                    "utilization": snapshot.utilization,
                }
                for snapshot in snapshots
            ],
        },
    )


def _readiness_status(*, ready: bool, degraded: bool) -> ReadinessStatus:
    if not ready:
        return "unavailable"
    return "degraded" if degraded else "ok"
