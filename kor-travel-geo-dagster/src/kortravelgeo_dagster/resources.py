"""Dagster resource factory (geo).

Production deployments use this module's default resources as-is, or replace them
in a test/special deployment via ``Definitions(..., resources={...})``.

Resources share the *configuration* (``Settings``, env prefix ``KTG_*``) and the
main-lib *constructors*, NOT live resource objects (dagster-boundary §3). Missing
credentials fail at run init with a key-specific message rather than at import, so
the code location always loads.
"""

from __future__ import annotations

import asyncio
import inspect
import threading
from collections.abc import Awaitable, Iterator
from dataclasses import dataclass
from typing import Any, cast
from urllib.parse import urljoin, urlparse

import httpx
from dagster import InitResourceContext, resource
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.rustfs import RustfsClient, load_rustfs_config
from kortravelgeo.settings import Settings

from .collection_screen import mark_run

__all__ = [
    "ACTOR_HEADER",
    "ADMIN_PROXY_SECRET_HEADER",
    "DESTRUCTIVE_ADMIN_ROLE",
    "ROLES_HEADER",
    "SCHEDULER_ROLE",
    "SYSTEM_ACTOR",
    "DagsterAdminApiClient",
    "admin_api_resource",
    "client_resource",
    "op_resource",
    "optional_op_resource",
    "rustfs_resource",
    "settings_resource",
]

ACTOR_HEADER = "x-ktg-actor"
ROLES_HEADER = "x-ktg-roles"
ADMIN_PROXY_SECRET_HEADER = "x-ktg-admin-proxy-secret"
SYSTEM_ACTOR = "system:dagster"
DESTRUCTIVE_ADMIN_ROLE = "destructive_admin"
#: Least-privilege role the scheduled-backup on-ramp presents to the geo admin API
#: (T-290 / ADR-066). Mirrors ``kortravelgeo.api.security.ROLE_SCHEDULER`` as a local
#: literal so this Dagster package need not import ``kortravelgeo.api`` (and FastAPI) just
#: to name a role string. ``POST /v1/admin/backups/scheduled/run-due`` is gated to this
#: role, so the shared-secret system actor gets no destructive scope. A destructive
#: on-ramp (e.g. a future restore) constructs the client with
#: ``roles=(DESTRUCTIVE_ADMIN_ROLE,)`` explicitly.
SCHEDULER_ROLE = "scheduler"


@dataclass(frozen=True, slots=True)
class DagsterAdminApiClient:
    """Small authenticated client for Dagster -> geo admin API onramp calls.

    Defaults to the least-privilege ``scheduler`` role (T-290 / ADR-066): the only
    current on-ramp is the scheduled-backup ``run-due`` due-check, which needs no
    destructive scope. A future destructive on-ramp (e.g. restore) must override
    ``roles`` explicitly with ``DESTRUCTIVE_ADMIN_ROLE``.
    """

    base_url: str
    timeout_seconds: float
    admin_proxy_secret: str | None = None
    actor: str = SYSTEM_ACTOR
    roles: tuple[str, ...] = (SCHEDULER_ROLE,)

    @classmethod
    def from_settings(cls, settings: Settings) -> DagsterAdminApiClient:
        secret = settings.admin_proxy_secret
        return cls(
            base_url=_normalize_http_base_url(settings.dagster_admin_api_url),
            # run-due는 API 안에서 launchRun(최대 dagster_launch_timeout_seconds)을 기다리므로
            # 그보다 길게 기다려야 API가 성공한 호출을 이쪽이 먼저 실패로 적지 않는다(T-318).
            timeout_seconds=settings.dagster_launch_timeout_seconds + 15.0,
            admin_proxy_secret=secret.get_secret_value() if secret is not None else None,
        )

    async def run_due_scheduled_backup(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> dict[str, Any]:
        """Call ``POST /v1/admin/backups/scheduled/run-due`` and return its JSON body."""

        async def _post(client: httpx.AsyncClient) -> dict[str, Any]:
            response = await client.post(
                self.url_for("/v1/admin/backups/scheduled/run-due"),
                headers=self.headers(),
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                msg = "scheduled backup run-due response must be a JSON object"
                raise RuntimeError(msg)
            return cast("dict[str, Any]", payload)

        if http_client is not None:
            return await _post(http_client)
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            return await _post(client)

    def url_for(self, path: str) -> str:
        return urljoin(f"{self.base_url}/", path.lstrip("/"))

    def headers(self) -> dict[str, str]:
        headers = {
            ACTOR_HEADER: self.actor,
            ROLES_HEADER: ",".join(self.roles),
        }
        if self.admin_proxy_secret:
            headers[ADMIN_PROXY_SECRET_HEADER] = self.admin_proxy_secret
        return headers


def _normalize_http_base_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        msg = "KTG_DAGSTER_ADMIN_API_URL must be an absolute http(s) URL"
        raise ValueError(msg)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        msg = "KTG_DAGSTER_ADMIN_API_URL must not include userinfo, query, or fragment"
        raise ValueError(msg)
    return value.rstrip("/")


async def _await_result(awaitable: Awaitable[object]) -> object:
    return await awaitable


def run_coroutine_blocking(awaitable: Awaitable[object]) -> object:
    """Run an async coroutine to completion from synchronous Dagster code.

    Sensors and resource teardowns run synchronously, but the ``client`` resource
    and engine disposal are async. If there is no running loop, run it directly;
    otherwise run it on a short-lived worker thread so we never call ``asyncio.run``
    inside an active event loop. Returns the coroutine's result and re-raises any
    exception it raised.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_await_result(awaitable))

    result: list[object] = []
    raised: list[BaseException] = []

    def _runner() -> None:
        try:
            result.append(asyncio.run(_await_result(awaitable)))
        except BaseException as exc:  # pragma: no cover - exercised via re-raise below
            raised.append(exc)

    thread = threading.Thread(
        target=_runner,
        name="kor-travel-geo-dagster-sync-call",
    )
    thread.start()
    thread.join()
    if raised:
        raise raised[0]
    return result[0] if result else None


def _run_async_resource_teardown(awaitable: Awaitable[object]) -> None:
    """Run an async cleanup from a Dagster sync-generator resource teardown."""
    run_coroutine_blocking(awaitable)


def _dispose_async_engine(engine: Any) -> None:
    """Dispose a SQLAlchemy ``AsyncEngine`` from a sync-generator teardown.

    An ``AsyncEngine`` exposes ``sync_engine.dispose(close=False)`` which tears down
    the pool without needing an event loop; prefer it. Fall back to awaiting the
    async ``dispose()`` on a dedicated loop when that path is unavailable. (Same
    helper the kor-travel-map Dagster resources use.)
    """
    sync_engine = getattr(engine, "sync_engine", None)
    sync_dispose = getattr(sync_engine, "dispose", None)
    if sync_dispose is not None:
        sync_dispose(close=False)
        return

    dispose_result = engine.dispose()
    if inspect.isawaitable(dispose_result):
        _run_async_resource_teardown(cast("Awaitable[object]", dispose_result))


#: G-01 follow-up b: a maintenance statement can run for hours (6 h ceiling). If its run worker
#: dies (run monitor terminate, OOM, container recreate) PostgreSQL otherwise keeps executing it —
#: holding its locks — until it ends. With this set, the server polls the client socket while the
#: query runs and cancels it within about this interval once the client is gone (Linux only).
MAINTENANCE_CONNECTION_CHECK_INTERVAL_MS = 10_000


def run_application_name(run_id: str | None) -> dict[str, str]:
    """run의 DB 세션을 `pg_stat_activity`에서 run에 대응한다(운영 콘솔 §7.2·§13.1-8, T-329).

    `application_name = dagster-run:<run_id 앞 8자>`. run 밖(sensor·schedule 평가)은 비워 둔다.
    """
    return {"application_name": f"dagster-run:{run_id[:8]}"} if run_id else {}


def _maintenance_engine_settings(settings: Settings) -> Settings:
    """Return ``settings`` with the serving ``statement_timeout`` disabled.

    A Dagster orchestration engine runs long MAINTENANCE work — ``mv_refresh``,
    backup, restore, full-load — never online serving, so it must NOT carry the
    short serving ``statement_timeout`` (default 5s) that ``make_async_engine`` bakes
    into every connection via ``-c statement_timeout=...`` (``infra/engine.py``
    ``_connect_options``). We set ``pg_statement_timeout_ms=0`` (PostgreSQL "disabled")
    so no maintenance statement inherits the serving cap. This is belt-and-suspenders
    with each leaf's own ``SET LOCAL statement_timeout`` (``0`` for restore/hot-swap, the
    ``MAINTENANCE_STATEMENT_TIMEOUT`` ceiling for post-load/MV leaves — G-01): the concurrent
    ``refresh_mv`` path (``loaders/postload.py``) has a follow-up statement
    (``GeoCacheRepository.clear`` on a fresh connection) that does not reset the
    timeout, and future backup/restore/full-load ops must be
    protected too (ADR-066 §7 — the Dagster runtime is a maintenance engine).

    ``model_copy`` does not re-validate, so the ``ge=1`` field bound is intentionally
    bypassed here — ``0`` is a valid PostgreSQL sentinel meaning "no timeout". It also turns on
    ``client_connection_check_interval`` (:data:`MAINTENANCE_CONNECTION_CHECK_INTERVAL_MS`).
    """
    return settings.model_copy(
        update={
            "pg_statement_timeout_ms": 0,
            "pg_client_connection_check_interval_ms": MAINTENANCE_CONNECTION_CHECK_INTERVAL_MS,
        }
    )


@resource(description="AsyncAddressClient bound to the kor-travel-geo app DB (KTG_PG_DSN).")
def client_resource(context: InitResourceContext) -> Iterator[AsyncAddressClient]:
    """Default Dagster ``client`` resource.

    Builds a **maintenance** async engine (serving ``statement_timeout`` disabled — see
    :func:`_maintenance_engine_settings`) from ``Settings()`` and yields an
    ``AsyncAddressClient`` bound to it. Because the client is given an explicit engine,
    it does NOT own the engine (its ``close()`` will not dispose it) — so the engine is
    disposed here on teardown.
    """
    mark_run(context)
    settings = Settings()
    engine = make_async_engine(
        _maintenance_engine_settings(settings),
        connect_args=run_application_name(getattr(context, "run_id", None)),
    )
    try:
        yield AsyncAddressClient(settings, engine=engine)
    finally:
        _dispose_async_engine(engine)


@resource(
    description=(
        "RustFS (S3-compatible) client for backup archive/artifact storage "
        "(KTG_RUSTFS_*). Fails at run init when disabled or missing credentials."
    )
)
def rustfs_resource(_context: InitResourceContext) -> RustfsClient:
    """Default Dagster ``rustfs`` resource.

    Loads the effective RustFS config from ``KTG_RUSTFS_*``. When RustFS is disabled
    or the access/secret keys are missing, raises a key-specific ``RuntimeError`` so
    the code location import still succeeds and only the *run* fails (mirrors map's
    missing-credential behaviour).
    """
    settings = Settings()
    config = load_rustfs_config(settings)
    if not config.enabled:
        raise RuntimeError(
            "Dagster resource 'rustfs' is not configured: RustFS storage is disabled. "
            "Set KTG_RUSTFS_ENABLED=true together with KTG_RUSTFS_ACCESS_KEY and "
            "KTG_RUSTFS_SECRET_KEY to enable it."
        )
    if config.secret_key_error is not None:
        raise RuntimeError(
            "Dagster resource 'rustfs' cannot read the stored secret key: "
            f"{config.secret_key_error}. Check KTG_CREDENTIAL_ENCRYPTION_KEY."
        )
    if not config.credentials_configured:
        raise RuntimeError(
            "Dagster resource 'rustfs' is not configured: RustFS access key / secret "
            "key are missing. Set KTG_RUSTFS_ACCESS_KEY and KTG_RUSTFS_SECRET_KEY."
        )
    return RustfsClient(config)


@resource(description="kor-travel-geo Settings loaded from KTG_* environment variables.")
def settings_resource(_context: InitResourceContext) -> Settings:
    """Default Dagster ``settings`` resource — the source for value/settings resources."""
    return Settings()


@resource(
    description=(
        "Authenticated geo admin API client for Dagster onramp calls "
        "(KTG_DAGSTER_ADMIN_API_URL + optional KTG_ADMIN_PROXY_SECRET)."
    )
)
def admin_api_resource(context: InitResourceContext) -> DagsterAdminApiClient:
    """Default Dagster ``admin_api`` resource for API-backed orchestration onramps.

    Deployment prerequisite (peer-trust / GeoIP): onramp calls reach the geo admin API
    from the Dagster container, whose peer IP is NOT loopback. The API's
    ``resolve_request_context`` / ``_peer_is_trusted`` (``kortravelgeo.api.security``)
    plus the ADR-037 GeoIP gate will reject the call with **403** unless the Dagster
    network CIDR is added to ``KTG_ADMIN_TRUSTED_PROXY_CIDRS``. The actual CIDR is
    applied at M2 deploy (see docs/architecture/dagster-boundary.md §7).
    """
    mark_run(context)
    return DagsterAdminApiClient.from_settings(Settings())


def op_resource(context: object, name: str) -> object:
    """The named Dagster resource for this op; raises if the run didn't provide it.

    The single accessor every op uses to unwrap ``context.resources`` (dagster-boundary §3),
    instead of each op module hand-rolling the ``hasattr`` / ``getattr`` dance.
    """
    resources = cast("Any", context).resources
    if not hasattr(resources, name):
        raise AttributeError(f"Dagster resource missing: {name}")
    return getattr(resources, name)


def optional_op_resource(context: object, name: str) -> object | None:
    """The named Dagster resource if the run provided it, else ``None`` (optional resources)."""
    context_obj = cast("Any", context)
    if not hasattr(context_obj, "resources"):
        return None
    resources = context_obj.resources
    if not hasattr(resources, name):
        return None
    return cast("object", getattr(resources, name))
