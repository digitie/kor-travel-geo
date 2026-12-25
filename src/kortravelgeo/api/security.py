"""Admin role gate (T-202, ADR-049 #5).

Identity is injected by a trusted reverse proxy / Next.js admin proxy via the
``X-KTG-Actor`` and ``X-KTG-Roles`` headers. The backend only trusts these
headers when the request's peer address is inside the configured admin
trusted-proxy CIDRs (falling back to ``geoip_trusted_proxies``); a direct
external request that forges the same headers is ignored and therefore 403s.

Gate ordering (doc "Admin 권한 모델" #7): the ADR-037 Korea-only GeoIP gate is
installed as HTTP middleware in :func:`kortravelgeo.api.app.create_app` and runs
for the whole request *before* any route is matched. ``require_role`` is a route
*dependency*, which Starlette resolves only after middleware has run, so GeoIP
always precedes the role gate without any extra wiring. Source-management APIs do
not get a GeoIP bypass.
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import Depends, Request
from kortravelcommon.admin_roles import ADMIN, BASELINE_ROLES, OPERATOR, VIEWER, expand_roles
from kortravelcommon.auth import constant_time_equal, peer_in_networks
from kortravelcommon.ops.context import actor_var
from kortravelcommon.web.metrics_auth import bearer_metrics_dependency

from kortravelgeo.core.source_events import (
    SOURCE_AUDIT_EVENT_TYPES,
    SOURCE_FORCED_PROMOTION,
    SOURCE_HARD_DELETE,
    SOURCE_JANITOR,
    SOURCE_MATCH_SET_ACTIVATE,
    SOURCE_REBUILD_DB,
    SOURCE_UPDATE_HASH_AFTER_VERIFY,
    SOURCE_UPLOAD_REGISTER,
)
from kortravelgeo.exceptions import ForbiddenError
from kortravelgeo.infra.geoip import parse_ip
from kortravelgeo.settings import Settings, get_settings

#: Re-exported for backward compatibility: the source-management audit
#: event_type / action constants now live in ``core.source_events`` (so lower
#: layers can use them without importing ``api``), but importing them from
#: ``api.security`` must keep working.
__all__ = [
    "ACTOR_HEADER",
    "ADMIN_PROXY_SECRET_HEADER",
    "BASELINE_ROLE_GRANTS",
    "KNOWN_ADMIN_ROLES",
    "ROLES_HEADER",
    "ROLE_ADMIN",
    "ROLE_DESTRUCTIVE_ADMIN",
    "ROLE_IMPLIES",
    "ROLE_OPERATOR",
    "ROLE_REBUILD_OPERATOR",
    "ROLE_SCHEDULER",
    "ROLE_SOURCE_FILE_MANAGER",
    "ROLE_SOURCE_FILE_VIEWER",
    "ROLE_SYSTEM",
    "ROLE_VIEWER",
    "SOURCE_AUDIT_EVENT_TYPES",
    "SOURCE_FORCED_PROMOTION",
    "SOURCE_HARD_DELETE",
    "SOURCE_JANITOR",
    "SOURCE_MATCH_SET_ACTIVATE",
    "SOURCE_REBUILD_DB",
    "SOURCE_UPDATE_HASH_AFTER_VERIFY",
    "SOURCE_UPLOAD_REGISTER",
    "RequestContext",
    "get_request_context",
    "metrics_access",
    "presents_admin_identity",
    "require_role",
    "resolve_request_context",
]

# --- Roles -----------------------------------------------------------------
# Verbatim from docs/t109-backup-source-upload-management.md "Admin 권한 모델"
# 권장 role table (lines 1180-1185).
ROLE_SOURCE_FILE_VIEWER = "source_file_viewer"
ROLE_SOURCE_FILE_MANAGER = "source_file_manager"
ROLE_REBUILD_OPERATOR = "rebuild_operator"
ROLE_DESTRUCTIVE_ADMIN = "destructive_admin"

#: Least-privilege role for the internal scheduled-backup on-ramp (T-290 / ADR-066).
#: The Dagster ``scheduled_backup`` schedule calls
#: ``POST /v1/admin/backups/scheduled/run-due``, which only due-checks and enqueues a
#: scheduled backup — it needs no destructive scope. The Dagster ``admin_api`` on-ramp
#: presents this role (never ``destructive_admin``) so the shared-secret system actor is
#: confined to the run-due gate (least privilege). Unlike ``system`` it is
#: header-carriable, because the on-ramp authenticates as a trusted proxy and must pass
#: ``_parse_roles`` (which drops any role outside ``KNOWN_ADMIN_ROLES``).
ROLE_SCHEDULER = "scheduler"

#: Role name reserved for internal job / scheduler actors (doc #4). It is never
#: derived from request headers; it exists so audit rows can record role="system"
#: for ``system:<job_kind>`` actors.
ROLE_SYSTEM = "system"

# --- 공통 기준 역할(kor-travel-common ADR-024, AC-10·AC-11) ------------------------
#: ``viewer`` ⊂ ``operator`` ⊂ ``admin``. Geo 고유 역할은 그대로 두고 두 방향으로 대응시킨다.
ROLE_VIEWER = VIEWER
ROLE_OPERATOR = OPERATOR
ROLE_ADMIN = ADMIN

#: 앱 역할 → 기준 역할(AC-11). 화면 표시와 ``has_role(…, implies=ROLE_IMPLIES)`` 검사에 쓴다.
#: ``scheduler``는 Dagster 시스템 경로 전용이라 기준 역할에 대응시키지 않는다.
ROLE_IMPLIES: dict[str, str] = {
    ROLE_SOURCE_FILE_VIEWER: VIEWER,
    ROLE_SOURCE_FILE_MANAGER: OPERATOR,
    ROLE_REBUILD_OPERATOR: OPERATOR,
    ROLE_DESTRUCTIVE_ADMIN: ADMIN,
}

#: 기준 역할이 주는 Geo 역할. 기존 라우트 가드(``require_role(ROLE_SOURCE_FILE_MANAGER)`` 등)를
#: 바꾸지 않고 관리 화면 계정의 권한(``admin``·``operator``)을 받기 위한 표다. 요청이
#: 직접 실어 온 기준 역할만 펼친다(앱 역할에서 유도한 기준 역할은 다시 펼치지 않는다 —
#: ``destructive_admin`` 하나만 가진 세션이 원천 파일 관리 권한을 얻지 않게).
BASELINE_ROLE_GRANTS: dict[str, frozenset[str]] = {
    VIEWER: frozenset({ROLE_SOURCE_FILE_VIEWER}),
    OPERATOR: frozenset(
        {ROLE_SOURCE_FILE_VIEWER, ROLE_SOURCE_FILE_MANAGER, ROLE_REBUILD_OPERATOR}
    ),
    ADMIN: frozenset(
        {
            ROLE_SOURCE_FILE_VIEWER,
            ROLE_SOURCE_FILE_MANAGER,
            ROLE_REBUILD_OPERATOR,
            ROLE_DESTRUCTIVE_ADMIN,
        }
    ),
}

#: Roles that may be carried by a request via X-KTG-Roles. ``system`` is
#: intentionally excluded: external callers must never claim to be the system.
KNOWN_ADMIN_ROLES: frozenset[str] = frozenset(
    {
        ROLE_SOURCE_FILE_VIEWER,
        ROLE_SOURCE_FILE_MANAGER,
        ROLE_REBUILD_OPERATOR,
        ROLE_DESTRUCTIVE_ADMIN,
        ROLE_SCHEDULER,
        ROLE_VIEWER,
        ROLE_OPERATOR,
        ROLE_ADMIN,
    }
)

ACTOR_HEADER = "x-ktg-actor"
ROLES_HEADER = "x-ktg-roles"
ADMIN_PROXY_SECRET_HEADER = "x-ktg-admin-proxy-secret"


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Authenticated admin actor resolved from trusted proxy headers.

    ``actor`` is the identity string the proxy injected (mapped to
    ``ops.audit_events.actor_id`` with ``actor_type="ui"``). ``roles`` is the
    set of recognized roles the actor presented.
    """

    actor: str
    roles: frozenset[str]
    request_id: str | None = None
    trace_id: str | None = field(default=None)

    def has_any_role(self, roles: frozenset[str]) -> bool:
        return bool(self.roles & roles)

    @property
    def baseline_roles(self) -> frozenset[str]:
        """공통 기준 역할로 본 실효 역할(:data:`ROLE_IMPLIES`와 위계를 펼친 값)."""
        return expand_roles(self.roles, implies=ROLE_IMPLIES) & frozenset(BASELINE_ROLES)


def _peer_is_trusted(request: Request, settings: Settings) -> bool:
    proxies = settings.admin_trusted_proxy_cidrs or settings.geoip_trusted_proxies
    peer_host = request.client.host if request.client else None
    return peer_in_networks(parse_ip(peer_host), proxies)


def _parse_roles(raw: str | None) -> frozenset[str]:
    """X-KTG-Roles를 읽는다. 모르는 값은 버리고, 없으면 빈 집합(fail-closed)이다.

    요청이 실어 온 기준 역할(``viewer``·``operator``·``admin``)은 :data:`BASELINE_ROLE_GRANTS`로
    Geo 역할을 더한다. Geo 역할만 실어 온 요청의 역할 집합은 바뀌지 않는다.
    """
    if not raw:
        return frozenset()
    presented = frozenset(
        part.strip() for part in raw.split(",") if part.strip() in KNOWN_ADMIN_ROLES
    )
    granted = set(presented)
    for role in presented:
        granted |= BASELINE_ROLE_GRANTS.get(role, frozenset())
    return frozenset(granted)


def _admin_proxy_secret_matches(request: Request, settings: Settings) -> bool:
    expected = settings.admin_proxy_secret
    if expected is None:
        # 개발 환경은 신뢰 CIDR만으로 받는다. 운영(KTG_ENVIRONMENT=production)은 공유 비밀이
        # 없으면 어떤 프록시 헤더도 믿지 않는다(fail-closed, kor-travel-common AC-15).
        return not settings.is_production
    actual = (request.headers.get(ADMIN_PROXY_SECRET_HEADER) or "").strip()
    if not actual:
        return False
    return constant_time_equal(actual, expected.get_secret_value())


def presents_admin_identity(request: Request) -> bool:
    """관리자 프록시만 보내는 헤더가 있는가. 인증한 것은 아니다."""
    return any(
        name in request.headers for name in (ACTOR_HEADER, ROLES_HEADER, ADMIN_PROXY_SECRET_HEADER)
    )


def resolve_request_context(request: Request, settings: Settings) -> RequestContext | None:
    """Build a :class:`RequestContext` from trusted proxy headers, or ``None``.

    Returns ``None`` (→ 403 at the gate) when the peer is not a trusted proxy,
    the actor header is missing/blank, or no recognized role is presented. An
    empty / unrecognized role set is never treated as an administrator (doc #6).
    """
    if not _peer_is_trusted(request, settings):
        return None
    if not _admin_proxy_secret_matches(request, settings):
        return None
    actor = (request.headers.get(ACTOR_HEADER) or "").strip()
    if not actor:
        return None
    roles = _parse_roles(request.headers.get(ROLES_HEADER))
    if not roles:
        return None
    # 요청 ID는 RequestIdMiddleware가 정한 값(신뢰 프록시 값이거나 서버 발급)이다(T-329) —
    # 헤더 원문을 믿지 않는다.
    return RequestContext(
        actor=actor,
        roles=roles,
        request_id=getattr(getattr(request, "state", None), "request_id", None),
        trace_id=request.headers.get("traceparent"),
    )


async def get_request_context(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RequestContext:
    """FastAPI dependency returning the admin context or raising 403.

    async라서 endpoint와 같은 task에서 돈다 — 여기서 건 `actor_var`가 그 요청의 system 로그·호출
    로그에 남는다(sync 의존성은 threadpool 사본 context라 되돌아오지 않는다). 요청 로그
    미들웨어는 `request.state.actor`를 읽는다(T-329).
    """
    context = resolve_request_context(request, settings)
    if context is None:
        raise ForbiddenError(
            "admin identity required",
            hint="request must arrive via a trusted proxy with valid "
            "X-KTG-Actor and X-KTG-Roles headers",
        )
    request.state.actor = context.actor
    actor_var.set(context.actor)
    return context


def require_role(
    *roles: str,
) -> Callable[..., Coroutine[Any, Any, RequestContext]]:
    """Return a FastAPI dependency that requires at least one of ``roles``.

    403s when the request has no trusted admin context, the actor header is
    missing, or none of the required roles are present.
    """
    required = frozenset(roles)

    async def dependency(
        context: Annotated[RequestContext, Depends(get_request_context)],
    ) -> RequestContext:
        if not context.has_any_role(required):
            raise ForbiddenError(
                "insufficient role for this action",
                hint=f"requires one of: {', '.join(sorted(required))}",
            )
        return context

    return dependency


def metrics_access(settings: Settings) -> Callable[..., None]:
    """``/metrics``를 읽을 수 있는 요청인지 본다. 지표 전용 Bearer 토큰만 받는다.

    토큰이 다르면 401이다. 토큰을 정하지 않으면 운영에서는 404, 개발 환경에서는 그대로 연다.
    """
    token = settings.metrics_token.get_secret_value() if settings.metrics_token else None
    if not token and not settings.is_production:
        return lambda: None
    return bearer_metrics_dependency(token)
