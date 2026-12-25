"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from typing import Any, cast

from fastapi import Depends, FastAPI, Request
from fastapi.responses import ORJSONResponse, Response
from kortravelcommon.external_keys.runtime import PublicApiKeys
from kortravelcommon.ops.collection_console import CollectionConsole
from kortravelcommon.prometheus_http import HttpObservation, instrument_http
from kortravelcommon.web.admission import AdmissionEvent, AdmissionMiddleware
from kortravelcommon.web.metrics_response import metrics_response
from kortravelcommon.web.timing import RequestSample, ServerTimingMiddleware, observe_engine
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.routing import Match
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from kortravelgeo.api._dagster_recovery import (
    dagster_liveness_probe,
    dagster_orchestrator_cancel,
)
from kortravelgeo.api._reconciler import DagsterJobReconciler
from kortravelgeo.api.admission import (
    admission_scope_setting_name,
    build_admission_controller,
    scopes_for_path,
)
from kortravelgeo.api.log_redaction import install_log_redaction
from kortravelgeo.api.middleware.geoip_gate import install_geoip_gate
from kortravelgeo.api.openapi_security import declare_security
from kortravelgeo.api.ops_bridge import OpsBridge
from kortravelgeo.api.ops_console import (
    OpsLive,
    OpsTelemetry,
    install_ops_live,
    install_ops_telemetry,
    ops_engine,
)
from kortravelgeo.api.ops_rest import (
    GEO_ACTIONS,
    OPS_REST_CAPABILITIES,
    install_ops_rest,
)
from kortravelgeo.api.responses import error_payload, register_exception_handlers
from kortravelgeo.api.security import metrics_access
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.exceptions import RateLimitError
from kortravelgeo.infra.admin_repo import AdminRepository
from kortravelgeo.infra.concurrency import (
    AdvisoryLockKey,
    AdvisoryLockNamespace,
    ConcurrentExecutionError,
    cross_process_lock,
)
from kortravelgeo.infra.load_job_executor import LoadJobExecutor
from kortravelgeo.infra.metrics import (
    UNMATCHED_ROUTE,
    record_api_admission_finished,
    record_api_admission_rejection,
    record_api_admission_started,
    record_api_admission_wait,
    record_api_request,
    record_api_request_cancelled,
    record_api_requests_in_progress,
    record_db_metrics_refresh_error,
    record_db_metrics_refresh_success,
    refresh_admin_metrics,
    refresh_backup_metrics,
    refresh_db_pool_metrics,
    refresh_ops_pool_metrics,
    refresh_pg_stat_statement_metrics,
    refresh_source_registry_metrics,
)
from kortravelgeo.infra.public_api_keys import PublicApiKeyRepository
from kortravelgeo.infra.slow_observability import (
    configure_slow_observability,
    prune_slow_observability_samples,
    record_overload_event,
    record_slow_api_request,
    reset_request_observability_context,
    run_slow_observability_flush_loop,
    set_request_observability_context,
    slow_observability_enabled,
)
from kortravelgeo.loaders.runtime_warm import run_runtime_warm, runtime_warm_report_metrics
from kortravelgeo.settings import Settings, get_settings
from kortravelgeo.version import __version__

from .routers import (
    admin,
    dataset,
    geocode,
    healthz,
    pobox,
    reverse,
    search,
    v2,
    zipcode,
)

_LOGGER = logging.getLogger(__name__)
_PERFORMANCE_LOGGER = logging.getLogger("kortravelgeo.api.performance")
_ADMISSION_RETRY_AFTER_SECONDS = "1"
_CLIENT_CLOSED_STATUS_CODE = 499
_CLIENT_DISCONNECT_CANCEL_PREFIXES = (
    "/v1/address/", "/v2/", "/v1/ops/resources",
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    client = AsyncAddressClient()
    await client.__aenter__()
    app.state.client = client
    assert client.engine is not None
    # Common request timing counts SQL statements/time and pool waits per request.
    observe_engine(client.engine)
    # 운영 콘솔 기록(T-329)은 가장 먼저 시작한다 — 아래 reconcile·scheduler 경고도 남게.
    ops_telemetry = cast("OpsTelemetry | None", getattr(app.state, "ops_telemetry", None))
    if ops_telemetry is not None:
        await ops_telemetry.start()
    # 호출 로그 싱크를 건 뒤에 만들어야 외부 호출이 기록된다.
    client.prepare()
    # 요청은 키를 메모리에서 확인한다. DB를 읽지 못해도 앱은 뜨고, 읽힐 때까지 공개 키만 503이다.
    app.state.public_api_keys = client.public_api_keys
    await client.public_api_keys.start()
    key_usage_purge_task = asyncio.create_task(_purge_public_api_key_usage_daily(client.engine))
    # Executor-aware Dagster reconciler (T-290k §2h/§3) — owns the dagster half of startup
    # recovery (queue.recover_startup now does in-process only) plus a periodic convergence
    # tick, using the REAL GraphQL run-status probe + terminateRun cancel seam.
    reconciler = DagsterJobReconciler(
        client.engine,
        executor=LoadJobExecutor(
            client.engine, lease_ttl_seconds=get_settings().dagster_lease_ttl_seconds
        ),
        liveness_probe=dagster_liveness_probe(get_settings()),
        orchestrator_cancel=dagster_orchestrator_cancel(get_settings()),
    )
    app.state.job_reconciler = reconciler
    if get_settings().dagster_reconcile_on_startup:
        await reconciler.reconcile_once()
    reconciler_task = _start_dagster_reconciler_scheduler(reconciler, get_settings())
    app.state.dagster_reconciler_task = reconciler_task
    table_stats_task = _start_table_stats_capture_scheduler(client.engine, get_settings())
    app.state.table_stats_capture_task = table_stats_task
    pg_stat_task = _start_pg_stat_statements_capture_scheduler(client.engine, get_settings())
    app.state.pg_stat_statements_capture_task = pg_stat_task
    db_metrics_task = _start_db_metrics_refresh_scheduler(client, get_settings())
    app.state.db_metrics_refresh_task = db_metrics_task
    runtime_warm_task = _start_runtime_warm_scheduler(client.engine, get_settings())
    app.state.runtime_warm_task = runtime_warm_task
    slow_observability_task = _start_slow_observability_scheduler(
        client.engine,
        get_settings(),
    )
    app.state.slow_observability_task = slow_observability_task
    slow_observability_prune_task = _start_slow_observability_prune_scheduler(
        client.engine,
        get_settings(),
    )
    app.state.slow_observability_prune_task = slow_observability_prune_task
    janitor_task = _start_source_janitor_scheduler(client, get_settings())
    app.state.source_janitor_task = janitor_task
    ops_live = cast("OpsLive | None", getattr(app.state, "ops_live", None))
    if ops_live is not None:
        ops_live.start()
    # 수집 화면이 처음 열릴 때 기다리지 않게 미리 읽는다. 실패하면 화면을 열 때 다시 읽는다.
    ops_collections = cast(
        "CollectionConsole | None", getattr(app.state, "ops_collections", None)
    )
    collection_warm_task = (
        asyncio.create_task(ops_collections.warm(), name="ktg-ops-collections-warm")
        if ops_collections is not None
        else None
    )
    ops_bridge: OpsBridge | None = None
    if get_settings().ops_bridge_enabled and ops_telemetry is not None and ops_telemetry.engine:
        # 공용 Dagster webserver의 geo 코드 위치 run·step 변화 → 원장, 실패 서명·경보(T-329).
        # 감시 부가 기능이라 설정 오류(Dagster URL 등)가 API 기동을 막지 않는다.
        try:
            ops_bridge = OpsBridge(
                get_settings(),
                engine=ops_telemetry.engine,
                hub=ops_live.hub if ops_live else None,
            )
        except Exception:
            _LOGGER.warning("ops bridge disabled: setup failed", exc_info=True)
        else:
            ops_bridge.start()
    try:
        yield
    finally:
        if collection_warm_task is not None:
            collection_warm_task.cancel()  # 아래에서 닫는 조회 엔진과 HTTP client를 쓴다
            with suppress(asyncio.CancelledError):
                await collection_warm_task
        if ops_bridge is not None:
            await ops_bridge.stop()
        if ops_live is not None:
            await ops_live.stop()  # 모든 WS에 bye{1001} 뒤 닫고 tailer를 멈춘다
        ops_rest = getattr(app.state, "ops_rest", None)
        if ops_rest is not None:
            await ops_rest.aclose()
        if ops_telemetry is not None:
            await ops_telemetry.stop()
        ops_db = getattr(app.state, "ops_engine", None)
        if ops_db is not None:
            await ops_db.dispose()  # REST·실시간 채널 공용 조회 엔진 — 둘 다 멈춘 뒤 닫는다
        for task in (
            reconciler_task,
            table_stats_task,
            pg_stat_task,
            db_metrics_task,
            runtime_warm_task,
            slow_observability_task,
            slow_observability_prune_task,
            janitor_task,
            key_usage_purge_task,
        ):
            if task is not None:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
        await client.public_api_keys.stop()  # 남은 사용량을 쓴 뒤 DB 연결을 닫는다
        await client.__aexit__(None, None, None)


def create_app() -> FastAPI:
    # uvicorn has already applied its logging config when it imports this module, so the
    # filter is in place before the first access-log line (see log_redaction).
    install_log_redaction()
    settings = get_settings()
    configure_slow_observability(settings)
    app = FastAPI(
        title=settings.api_title,
        version=__version__,
        default_response_class=ORJSONResponse,
        lifespan=lifespan,
        # 문서 화면은 켠 곳에서만 연다(공용 OpenAPI 규약 S12). 명세 파일은 늘 준다.
        docs_url="/v1/docs" if settings.api_docs_enabled else None,
        redoc_url="/v1/redoc" if settings.api_docs_enabled else None,
        openapi_url="/v1/openapi.json",
    )
    register_exception_handlers(app)
    _install_admission_control(app, settings)
    install_geoip_gate(app, settings)
    _install_request_timing(app)
    _install_performance_monitoring(app, settings)
    _install_client_disconnect_cancellation(app)
    app.include_router(healthz.root_router)
    app.include_router(healthz.router, prefix="/v1")
    app.include_router(geocode.router, prefix="/v1")
    app.include_router(reverse.router, prefix="/v1")
    app.include_router(search.router, prefix="/v1")
    app.include_router(zipcode.router, prefix="/v1")
    app.include_router(pobox.router, prefix="/v1")
    app.include_router(admin.router, prefix="/v1/admin")
    app.include_router(v2.router, prefix="/v2")
    app.include_router(dataset.router, prefix="/v2/dataset")
    _install_openapi_customization(app)
    # 운영 콘솔(T-329) — REST·실시간 채널은 조회 엔진 하나를 나눠 쓰고, 기록·브리지는 telemetry의
    # 작은 엔진을 쓴다(둘 다 서빙 pool과 분리, 예산은 architecture.md "DB 연결 예산").
    ops_db = app.state.ops_engine = ops_engine(settings)
    app.state.ops_rest = install_ops_rest(app, settings, ops_db)
    app.state.ops_live = install_ops_live(
        app, settings, engine=ops_db, capabilities=OPS_REST_CAPABILITIES,
        actions=tuple(GEO_ACTIONS),
    )
    # 요청 ID가 가장 바깥이어야 하므로 다른 미들웨어보다 마지막에 붙인다.
    app.state.ops_telemetry = install_ops_telemetry(app, settings)

    @app.get(
        "/metrics", include_in_schema=False, dependencies=[Depends(metrics_access(settings))]
    )
    async def prometheus_metrics(request: Request) -> Response:
        # T-310: the scrape never queries the DB. DB-backed gauges are refreshed off this
        # path by the lifespan task (``_refresh_db_metrics_once``), which keeps last-good
        # values on failure — so a slow or unavailable DB can no longer fail or stall a
        # scrape. Only the in-process pool gauges are read here.
        client = cast("AsyncAddressClient | None", getattr(request.app.state, "client", None))
        if client is not None and client.engine is not None:
            refresh_db_pool_metrics(client.engine)
        refresh_ops_pool_metrics(ops_db, request.app.state.ops_telemetry.engine)
        response = metrics_response()
        keys = cast("PublicApiKeys | None", getattr(request.app.state, "public_api_keys", None))
        if keys is None:
            return response
        return Response(
            bytes(response.body) + keys.exposition("ktg"), media_type=response.media_type
        )

    return app


# Endpoints translate request-validation failures into explicit 400 error envelopes
# (see :mod:`kortravelgeo.api.responses`): v1 VWorld geocode/reverse -> VWorld error object,
# v2 -> structured envelope, and legacy v1/admin paths -> ``{response:{errorCode,...}}``.
# FastAPI's auto-422 is therefore never emitted on these paths, so drop it from the
# published schema.
_VALIDATION_STRUCTURED_400 = (
    ("/v1/address/geocode", "get"),
    ("/v1/address/reverse", "get"),
    ("/v2/geocode", "post"),
    ("/v2/reverse", "post"),
    ("/v2/search", "post"),
    ("/v2/regions/within-radius", "post"),
    ("/v2/dataset/version", "post"),
    ("/v2/dataset/history", "post"),
)
_VALIDATION_LEGACY_400 = (
    ("/v1/address/search", "get"),
    ("/v1/address/zipcode", "get"),
    ("/v1/address/pobox", "get"),
)
_PUBLIC_API_KEY_LEGACY_401 = _VALIDATION_LEGACY_400
_HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
_LEGACY_ERROR_ENVELOPE_REF = "#/components/schemas/LegacyErrorEnvelope"


def _install_openapi_customization(app: FastAPI) -> None:
    """Align the published OpenAPI with actual validation-error wire behaviour (T-219).

    Operations covered here emit ``400`` through the global validation handler instead of
    FastAPI's auto-generated ``422``. Remove the misleading ``422`` and publish the matching
    ``400`` envelope for legacy v1/admin paths that do not already declare a model.
    """
    base_openapi = app.openapi

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema is not None:
            return app.openapi_schema
        schema = base_openapi()
        _ensure_legacy_error_schemas(schema)
        for path, method in _VALIDATION_STRUCTURED_400:
            _drop_validation_422(schema, path=path, method=method)
        for path, method in _VALIDATION_LEGACY_400:
            _publish_legacy_validation_400(schema, path=path, method=method)
        for path, method in _PUBLIC_API_KEY_LEGACY_401:
            _publish_legacy_auth_401(schema, path=path, method=method)
        for path, path_item in schema.get("paths", {}).items():
            if not path.startswith("/v1/admin/") or not isinstance(path_item, dict):
                continue
            for method in _HTTP_METHODS:
                if method in path_item:
                    _publish_legacy_validation_400(schema, path=path, method=method)
        _drop_unused_validation_schemas(schema)
        declare_security(schema)
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]


def _drop_unused_validation_schemas(schema: dict[str, Any]) -> None:
    """FastAPI의 기본 422 모델을 어느 응답도 쓰지 않으면 지운다."""
    schemas = schema.get("components", {}).get("schemas", {})
    for name in ("HTTPValidationError", "ValidationError"):
        if f"'#/components/schemas/{name}'" not in str(schema):
            schemas.pop(name, None)


def _drop_validation_422(schema: dict[str, Any], *, path: str, method: str) -> None:
    operation = schema.get("paths", {}).get(path, {}).get(method)
    if isinstance(operation, dict):
        operation.get("responses", {}).pop("422", None)


def _publish_legacy_validation_400(schema: dict[str, Any], *, path: str, method: str) -> None:
    operation = schema.get("paths", {}).get(path, {}).get(method)
    if not isinstance(operation, dict):
        return
    responses = operation.get("responses")
    if not isinstance(responses, dict):
        return
    had_validation_422 = responses.pop("422", None) is not None
    if not had_validation_422 or "400" in responses:
        return
    responses["400"] = {
        "description": "Legacy validation error envelope",
        "content": {
            "application/json": {
                "schema": {"$ref": _LEGACY_ERROR_ENVELOPE_REF},
            },
        },
    }


def _publish_legacy_auth_401(schema: dict[str, Any], *, path: str, method: str) -> None:
    operation = schema.get("paths", {}).get(path, {}).get(method)
    if not isinstance(operation, dict):
        return
    responses = operation.get("responses")
    if not isinstance(responses, dict) or "401" in responses:
        return
    responses["401"] = {
        "description": "공개 API key 인증 실패",
        "content": {
            "application/json": {
                "schema": {"$ref": _LEGACY_ERROR_ENVELOPE_REF},
            },
        },
    }


def _ensure_legacy_error_schemas(schema: dict[str, Any]) -> None:
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    components.setdefault(
        "LegacyErrorBody",
        {
            "type": "object",
            "additionalProperties": False,
            "required": ["status", "errorCode", "errorMessage"],
            "properties": {
                "status": {"type": "string", "const": "ERROR"},
                "errorCode": {"type": "string"},
                "errorMessage": {"type": "string"},
                "hint": {"type": "string"},
            },
        },
    )
    components.setdefault(
        "LegacyErrorEnvelope",
        {
            "type": "object",
            "additionalProperties": False,
            "required": ["response"],
            "properties": {
                "response": {"$ref": "#/components/schemas/LegacyErrorBody"},
            },
        },
    )


def _install_request_timing(app: FastAPI) -> None:
    """Common ``ServerTimingMiddleware``: per-request SQL·pool·CPU cost (its own slow-request
    WARNING line is off — see below). Outside admission and the GeoIP gate (queue wait counts,
    as before), inside performance monitoring. ``Server-Timing`` stays off: it would expose
    result-cache hits and pool pressure to public callers. Slow samples go to
    ``ops.slow_observability_samples`` through ``on_complete`` (store and EXPLAIN stay Geo's)."""
    # Common's own ``slow_request`` WARNING line is turned off (threshold = infinity): the root
    # WARNING handler would copy every slow geocode into the ops-console log ledger and stderr
    # exactly when the database is already slow. ``on_complete`` runs for every request, and
    # ``record_slow_api_request`` keeps Geo's own threshold (``KTG_API_SLOW_REQUEST_MS``),
    # sampling and INFO log as before.
    app.add_middleware(
        ServerTimingMiddleware,
        slow_threshold_ms=math.inf,
        header=False,
        on_complete=_record_slow_request_sample,
    )


def _record_slow_request_sample(sample: RequestSample) -> None:
    if isinstance(sample.status, int):
        status_code = sample.status
    else:
        # No response started: the client went away (Geo's 499) or the app raised (500).
        status_code = _CLIENT_CLOSED_STATUS_CODE if sample.error == "CancelledError" else 500
    timing = sample.timing
    cost: dict[str, float | int] = {
        "sql_count": timing.statements,
        "sql_ms": round(timing.sql_seconds * 1_000, 3),
        "pool_wait_ms": round(timing.pool_wait_seconds * 1_000, 3),
        "cpu_ms": round(sample.cpu_ms, 3),
    }
    # Common already includes the detached SQL and pool cost in one caller's totals.
    if timing.cache_loads:
        cost["cache_loads"] = timing.cache_loads
        cost["cache_load_ms"] = round(timing.cache_load_seconds * 1_000, 3)
    if timing.cache_waits:
        cost["cache_waits"] = timing.cache_waits
        cost["cache_wait_ms"] = round(timing.cache_wait_seconds * 1_000, 3)
    record_slow_api_request(
        method=sample.method,
        route=UNMATCHED_ROUTE if sample.route == "unmatched" else sample.route,
        status_code=status_code,
        elapsed_ms=sample.duration_ms,
        timing=cost,
    )


def _install_performance_monitoring(app: FastAPI, settings: Settings) -> None:
    @app.middleware("http")
    async def performance_monitoring(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        method = request.method
        context_token = set_request_observability_context(
            method, _observability_route_template(request)
        )
        cancelled = False

        async def call() -> Response:
            nonlocal cancelled
            try:
                return await call_next(request)
            except asyncio.CancelledError:
                cancelled = True
                raise

        def observe(sample: HttpObservation, _response: Response | None) -> None:
            # Common은 취소를 500으로 센다. Geo는 클라이언트 종료를 499와 취소 카운터로 남긴다.
            status_code = _CLIENT_CLOSED_STATUS_CODE if cancelled else sample.status_code
            elapsed_s = sample.duration_seconds
            elapsed_ms = elapsed_s * 1_000
            route = _route_template(request)
            if cancelled:
                record_api_request_cancelled(method=method, route=route)
            record_api_request(
                method=method,
                route=route,
                status_code=status_code,
                elapsed_s=elapsed_s,
                slow_threshold_ms=settings.api_slow_request_ms,
            )
            if settings.api_performance_logging_enabled:
                _PERFORMANCE_LOGGER.info(
                    "api_request_cancelled" if cancelled else "api_request",
                    extra={
                        "method": method,
                        "route": route,
                        "status_code": status_code,
                        "elapsed_ms": round(elapsed_ms, 3),
                        "slow": elapsed_ms >= settings.api_slow_request_ms,
                    },
                )

        try:
            return await instrument_http(
                method, call, observe, in_progress=record_api_requests_in_progress
            )
        finally:
            reset_request_observability_context(context_token)


class ClientDisconnectCancellationMiddleware:
    """Cancel public address API work when the ASGI server reports disconnect."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not _cancels_on_client_disconnect(scope):
            await self.app(scope, receive, send)
            return

        queue: asyncio.Queue[Message] = asyncio.Queue()
        response_complete = asyncio.Event()

        async def send_with_response_complete(message: Message) -> None:
            await send(message)
            if message["type"] == "http.response.body" and not message.get(
                "more_body", False
            ):
                response_complete.set()

        app_task: asyncio.Future[None] = asyncio.ensure_future(
            self.app(scope, queue.get, send_with_response_complete)
        )
        receive_task = asyncio.create_task(
            _pump_disconnect_aware_receive(receive, queue, app_task, response_complete)
        )
        try:
            done, _pending = await asyncio.wait(
                {app_task, receive_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if receive_task in done:
                exc = receive_task.exception()
                if exc is not None:
                    app_task.cancel()
                    with suppress(asyncio.CancelledError):
                        await app_task
                    raise exc

                with suppress(asyncio.CancelledError):
                    await app_task
                return

            await app_task
        finally:
            if not app_task.done():
                app_task.cancel()
                with suppress(asyncio.CancelledError):
                    await app_task
            if not receive_task.done():
                receive_task.cancel()
                with suppress(asyncio.CancelledError):
                    await receive_task


async def _pump_disconnect_aware_receive(
    receive: Receive,
    queue: asyncio.Queue[Message],
    app_task: asyncio.Future[None],
    response_complete: asyncio.Event,
) -> None:
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            await queue.put(message)
            if response_complete.is_set():
                return
            app_task.cancel()
            return
        await queue.put(message)


def _install_client_disconnect_cancellation(app: FastAPI) -> None:
    app.add_middleware(ClientDisconnectCancellationMiddleware)


def _cancels_on_client_disconnect(scope: Scope) -> bool:
    path = scope.get("path")
    return isinstance(path, str) and path.startswith(_CLIENT_DISCONNECT_CANCEL_PREFIXES)


def _route_template(request: Request) -> str:
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    return str(path) if path else UNMATCHED_ROUTE


def _resolve_route_template_before_dispatch(request: Request) -> str:
    """Route template for use *before* ``call_next`` resolves ``request.scope['route']``.

    Starlette only populates ``scope['route']`` once its router actually dispatches to a
    matched route, which happens inside ``call_next``. Callers that need the templated route
    earlier (e.g. to seed observability context before a handler's DB queries run) must match
    against the app's routes themselves, mirroring what the router does internally.
    """
    return _route_template_for_scope(request.scope)


def _route_template_for_scope(scope: Scope) -> str:
    """ASGI-scope form of :func:`_resolve_route_template_before_dispatch` (Common
    ``AdmissionMiddleware(route_for=...)`` hands the raw scope, before routing)."""
    app = scope.get("app")
    for route in getattr(app, "routes", ()):
        match, _ = route.matches(scope)
        if match == Match.FULL:
            path = getattr(route, "path", None)
            if path:
                return str(path)
    return UNMATCHED_ROUTE


def _observability_route_template(request: Request) -> str:
    """Pre-dispatch route template, but only pay for the route-matching scan when slow
    observability is enabled — its sole consumer here is ``_REQUEST_CONTEXT``, read solely by
    ``record_slow_query``. Every other request (the default, feature disabled) keeps the cheap
    ``request.url.path`` read this replaced."""
    if not slow_observability_enabled():
        return request.url.path
    return _resolve_route_template_before_dispatch(request)


def _install_admission_control(app: FastAPI, settings: Settings) -> None:
    """Common ``AdmissionMiddleware`` with Geo's scope table, VWorld envelope and metrics.

    Differences from the former ``BaseHTTPMiddleware``: a slot is now held until the response
    body has been sent (not just until ``call_next`` returns).
    """
    controller = build_admission_controller(settings)
    if controller is None:
        return

    app.state.admission_control = controller

    def on_event(event: AdmissionEvent) -> None:
        # route is always set: route_for below is given. It feeds admission metrics/logging
        # as well as record_overload_event's slow_observability throttle key, so (unlike
        # _observability_route_template) it is not gated behind the slow-observability flag.
        route = event.route or UNMATCHED_ROUTE
        if event.outcome == "finished":
            record_api_admission_finished(scope=event.scope)
            return
        record_api_admission_wait(
            method=event.method,
            route=route,
            scope=event.scope,
            outcome=event.outcome,
            elapsed_s=event.wait_seconds,
        )
        if event.outcome == "accepted":
            record_api_admission_started(scope=event.scope)
            return
        record_api_admission_rejection(method=event.method, route=route, scope=event.scope)
        record_overload_event(method=event.method, route=route, scope=event.scope)
        _log_admission_rejection(settings, method=event.method, route=route, scope=event.scope)

    def render(scope: Scope, name: str) -> Response:
        return _admission_error_response(scope=name, path=str(scope.get("path", "")))

    app.add_middleware(
        AdmissionMiddleware,
        controller=controller,
        scopes_for=lambda scope: scopes_for_path(str(scope.get("path", ""))),
        timeout_seconds=settings.api_admission_timeout_ms / 1_000,
        render=render,
        on_event=on_event,
        route_for=_route_template_for_scope,
    )


def _admission_error_response(*, scope: str, path: str) -> ORJSONResponse:
    setting_name = admission_scope_setting_name(scope)
    error = RateLimitError(
        f"too many concurrent {scope} API requests",
        hint=(
            f"increase {setting_name} or lower caller concurrency after checking "
            "database capacity"
        ),
    )
    return ORJSONResponse(
        error_payload(error, path=path),
        status_code=error.http_status,
        headers={"Retry-After": _ADMISSION_RETRY_AFTER_SECONDS, "Cache-Control": "no-store"},
    )


def _log_admission_rejection(
    settings: Settings,
    *,
    method: str,
    route: str,
    scope: str,
) -> None:
    if not settings.api_performance_logging_enabled:
        return
    _PERFORMANCE_LOGGER.warning(
        "api_admission_rejected",
        extra={"method": method, "route": route, "scope": scope},
    )


app = create_app()


def _start_table_stats_capture_scheduler(
    engine: AsyncEngine,
    settings: Settings,
) -> asyncio.Task[None] | None:
    if settings.ops_table_stats_capture_interval_minutes <= 0:
        return None
    return asyncio.create_task(_run_table_stats_capture_scheduler(engine, settings))


async def _run_table_stats_capture_scheduler(engine: AsyncEngine, settings: Settings) -> None:
    interval_s = settings.ops_table_stats_capture_interval_minutes * 60
    if settings.ops_table_stats_capture_on_startup:
        await _capture_table_stats_once(engine, settings)

    while True:
        await asyncio.sleep(interval_s)
        await _capture_table_stats_once(engine, settings)


async def _capture_table_stats_once(engine: AsyncEngine, settings: Settings) -> None:
    try:
        rows = await AdminRepository(engine).capture_table_stats_snapshots(
            limit=settings.ops_table_stats_capture_limit,
            skip_if_locked=True,
        )
    except Exception:
        _LOGGER.exception("failed to capture ops.table_stats_snapshots")
        return

    _LOGGER.info(
        "captured ops.table_stats_snapshots",
        extra={"row_count": len(rows), "limit": settings.ops_table_stats_capture_limit},
    )


def _start_pg_stat_statements_capture_scheduler(
    engine: AsyncEngine,
    settings: Settings,
) -> asyncio.Task[None] | None:
    if settings.ops_pg_stat_statements_capture_interval_minutes <= 0:
        return None
    return asyncio.create_task(_run_pg_stat_statements_capture_scheduler(engine, settings))


async def _run_pg_stat_statements_capture_scheduler(
    engine: AsyncEngine,
    settings: Settings,
) -> None:
    interval_s = settings.ops_pg_stat_statements_capture_interval_minutes * 60
    if settings.ops_pg_stat_statements_capture_on_startup:
        await _capture_pg_stat_statements_once(engine, settings)

    while True:
        await asyncio.sleep(interval_s)
        await _capture_pg_stat_statements_once(engine, settings)


async def _capture_pg_stat_statements_once(engine: AsyncEngine, settings: Settings) -> None:
    try:
        rows = await AdminRepository(engine).capture_pg_stat_statement_snapshots(
            limit=settings.ops_pg_stat_statements_capture_limit,
            skip_if_locked=True,
            retention_days=settings.ops_pg_stat_statements_retention_days,
        )
    except Exception:
        _LOGGER.exception("failed to capture ops.pg_stat_statements_snapshots")
        return

    _LOGGER.info(
        "captured ops.pg_stat_statements_snapshots",
        extra={
            "row_count": len(rows),
            "limit": settings.ops_pg_stat_statements_capture_limit,
            "retention_days": settings.ops_pg_stat_statements_retention_days,
        },
    )


# T-310: one source's DB reads are cut off after this long and its gauges keep their last-good
# values. Matches the API statement_timeout default (5s) and also bounds connect / pool checkout,
# which hang during shared-instance crash windows (``the database system is in recovery mode``).
_DB_METRICS_REFRESH_TIMEOUT_S = 5.0


def _start_db_metrics_refresh_scheduler(
    client: AsyncAddressClient,
    settings: Settings,
) -> asyncio.Task[None] | None:
    if settings.metrics_db_refresh_interval_seconds <= 0:
        return None
    return asyncio.create_task(_run_db_metrics_refresh_scheduler(client, settings))


async def _run_db_metrics_refresh_scheduler(
    client: AsyncAddressClient,
    settings: Settings,
) -> None:
    interval_s = settings.metrics_db_refresh_interval_seconds
    while True:
        await _refresh_db_metrics_once(client, settings)
        await asyncio.sleep(interval_s)


async def _refresh_db_metrics_once(
    client: AsyncAddressClient,
    settings: Settings,
    *,
    timeout_s: float = _DB_METRICS_REFRESH_TIMEOUT_S,
) -> None:
    """Refresh the DB-backed ``/metrics`` gauges once, off the scrape path (T-310).

    Before T-310 every 15s scrape ran these reads inline — including an exact ``geo_cache``
    aggregate that was most of the geo tenant's logical reads on the shared instance — and any
    ``OperationalError`` (statement timeout, crash-recovery connect refusal) turned the scrape
    into a 503. Each source is now bounded by ``timeout_s`` and isolated: a failure is counted
    in ``ktg_metrics_db_refresh_errors_total`` and leaves that source's gauges at their
    last-good values while the other sources still refresh.
    """

    async def cache_load_jobs() -> None:
        cache = await client.cache_metrics()
        load_jobs = await client.load_job_metric_counts()
        refresh_admin_metrics(cache=cache, load_jobs=load_jobs)

    async def source_registry() -> None:
        capacity = await client.source_storage_capacity()
        session_state_counts = await client.source_upload_session_state_counts()
        refresh_source_registry_metrics(
            capacity=capacity, session_state_counts=session_state_counts
        )

    async def pg_stat_statements() -> None:
        rows = await client.list_pg_stat_statement_snapshots(
            limit=settings.ops_pg_stat_statements_capture_limit
        )
        refresh_pg_stat_statement_metrics(rows)

    async def backup() -> None:
        refresh_backup_metrics(
            latest_available_at=await client.latest_available_backup_at(),
            schedule_enabled=settings.backup_schedule_enabled,
            interval_hours=settings.backup_schedule_interval_hours,
        )

    sources: tuple[tuple[str, Callable[[], Awaitable[None]]], ...] = (
        ("cache_load_jobs", cache_load_jobs),
        ("source_registry", source_registry),
        ("backup", backup),
        ("pg_stat_statements", pg_stat_statements),
    )
    for source, refresh in sources:
        try:
            await asyncio.wait_for(refresh(), timeout=timeout_s)
        except Exception as exc:
            error_type = exc.__class__.__name__
            record_db_metrics_refresh_error(source=source, error_type=error_type)
            _LOGGER.warning(
                "DB-backed metrics refresh failed for %s (%s); keeping last-good values",
                source,
                error_type,
            )
        else:
            record_db_metrics_refresh_success(source=source)


def _start_dagster_reconciler_scheduler(
    reconciler: DagsterJobReconciler,
    settings: Settings,
) -> asyncio.Task[None] | None:
    """Periodic executor-aware reconciler tick (T-290k §3). ``interval <= 0`` disables it
    (startup-only). Each tick converges ``executor='dagster'`` rows against their real Dagster
    run state so a job whose lease looks alive but whose run died is failed between restarts."""

    if settings.dagster_reconcile_interval_seconds <= 0:
        return None
    return asyncio.create_task(_run_dagster_reconciler_scheduler(reconciler, settings))


async def _run_dagster_reconciler_scheduler(
    reconciler: DagsterJobReconciler,
    settings: Settings,
) -> None:
    interval_s = settings.dagster_reconcile_interval_seconds
    while interval_s > 0:
        await asyncio.sleep(interval_s)
        try:
            await reconciler.reconcile_once()
        except Exception:
            _LOGGER.exception("dagster reconciler tick failed")


def _start_runtime_warm_scheduler(
    engine: AsyncEngine,
    settings: Settings,
) -> asyncio.Task[None] | None:
    if (
        not settings.runtime_warm_on_startup
        and settings.runtime_warm_interval_minutes <= 0
    ):
        return None
    return asyncio.create_task(_run_runtime_warm_scheduler(engine, settings))


async def _run_runtime_warm_scheduler(engine: AsyncEngine, settings: Settings) -> None:
    interval_s = settings.runtime_warm_interval_minutes * 60
    if settings.runtime_warm_on_startup:
        await _run_runtime_warm_once(engine, settings)
    while interval_s > 0:
        await asyncio.sleep(interval_s)
        await _run_runtime_warm_once(engine, settings)


async def _run_runtime_warm_once(engine: AsyncEngine, settings: Settings) -> None:
    key = AdvisoryLockKey.global_key(AdvisoryLockNamespace.RUNTIME_WARM)
    try:
        async with cross_process_lock(engine, key):
            report = await run_runtime_warm(
                engine,
                mode="execute",
                prewarm_enabled=settings.runtime_warm_prewarm_enabled,
                prewarm_relations=settings.runtime_warm_prewarm_relations,
                query_limit=settings.runtime_warm_query_limit,
                statement_timeout_ms=settings.runtime_warm_statement_timeout_ms,
            )
    except ConcurrentExecutionError:
        _LOGGER.info("runtime warm skipped because another worker holds the lock")
        return
    except Exception:
        _LOGGER.exception("runtime warm pass failed")
        return

    metrics = runtime_warm_report_metrics(report)
    _LOGGER.info(
        "runtime warm scheduler pass",
        extra={
            "status": "failed" if metrics["error_count"] else "ok",
            "samples": metrics["samples"],
            "error_count": metrics["error_count"],
            "warning_count": metrics["warning_count"],
            "max_ms": metrics["max_ms"],
        },
    )


def _start_slow_observability_scheduler(
    engine: AsyncEngine,
    settings: Settings,
) -> asyncio.Task[None] | None:
    if not settings.ops_slow_samples_enabled:
        return None
    return asyncio.create_task(run_slow_observability_flush_loop(engine))


def _start_slow_observability_prune_scheduler(
    engine: AsyncEngine,
    settings: Settings,
) -> asyncio.Task[None] | None:
    if not settings.ops_slow_samples_enabled:
        return None
    if settings.ops_slow_sample_prune_interval_minutes <= 0:
        return None
    return asyncio.create_task(_run_slow_observability_prune_scheduler(engine, settings))


async def _run_slow_observability_prune_scheduler(
    engine: AsyncEngine,
    settings: Settings,
) -> None:
    interval_s = settings.ops_slow_sample_prune_interval_minutes * 60
    while True:
        await asyncio.sleep(interval_s)
        await _prune_slow_observability_samples_once(engine, settings)


async def _prune_slow_observability_samples_once(
    engine: AsyncEngine,
    settings: Settings,
) -> None:
    try:
        deleted = await prune_slow_observability_samples(
            engine, retention_days=settings.ops_slow_sample_retention_days
        )
    except Exception:
        _LOGGER.exception("failed to prune ops.slow_observability_samples")
        return

    _LOGGER.info(
        "pruned ops.slow_observability_samples",
        extra={
            "deleted_count": deleted,
            "retention_days": settings.ops_slow_sample_retention_days,
        },
    )


async def _purge_public_api_key_usage_daily(engine: AsyncEngine) -> None:
    while True:
        try:
            await PublicApiKeyRepository(engine).purge_usage()
        except Exception:
            _LOGGER.exception("failed to purge ops.public_api_keys_usage")
        await asyncio.sleep(86_400)


def _start_source_janitor_scheduler(
    client: AsyncAddressClient,
    settings: Settings,
) -> asyncio.Task[None] | None:
    """Opt-in upload-session janitor scheduler (T-203c).

    Mirrors the T-050 table-stats scheduler: default interval ``0`` is disabled.
    The janitor itself takes the ``SOURCE_JANITOR`` advisory lock, so multiple
    API processes scheduling it concurrently still run at most one pass.
    """
    if settings.source_janitor_interval_minutes <= 0:
        return None
    return asyncio.create_task(_run_source_janitor_scheduler(client, settings))


async def _run_source_janitor_scheduler(
    client: AsyncAddressClient,
    settings: Settings,
) -> None:
    interval_s = settings.source_janitor_interval_minutes * 60
    if settings.source_janitor_on_startup:
        await _run_source_janitor_once(client)
    while True:
        await asyncio.sleep(interval_s)
        await _run_source_janitor_once(client)


async def _run_source_janitor_once(client: AsyncAddressClient) -> None:
    try:
        summary = await client.run_source_upload_janitor()
    except Exception:
        _LOGGER.exception("source upload janitor pass failed")
        return
    _LOGGER.info("source upload janitor scheduler pass", extra=summary.model_dump())
