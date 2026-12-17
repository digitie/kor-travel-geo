"""T-202 admin role gate: header parsing, RequestContext, require_role."""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from kortravelgeo.api.responses import register_exception_handlers
from kortravelgeo.api.security import (
    BASELINE_ROLE_GRANTS,
    KNOWN_ADMIN_ROLES,
    ROLE_DESTRUCTIVE_ADMIN,
    ROLE_IMPLIES,
    ROLE_REBUILD_OPERATOR,
    ROLE_SCHEDULER,
    ROLE_SOURCE_FILE_MANAGER,
    ROLE_SOURCE_FILE_VIEWER,
    SOURCE_AUDIT_EVENT_TYPES,
    RequestContext,
    require_role,
    resolve_request_context,
)
from kortravelgeo.exceptions import ForbiddenError
from kortravelgeo.settings import Settings

_TRUSTED = "10.0.0.1"
_UNTRUSTED = "203.0.113.9"
_SETTINGS = Settings(
    _env_file=None,
    admin_trusted_proxy_cidrs="10.0.0.0/8",
    geoip_gate_mode="off",
)


_REBUILD_DEP = Depends(require_role(ROLE_REBUILD_OPERATOR))


def _build_app() -> FastAPI:
    from kortravelgeo.settings import get_settings

    app = FastAPI()
    register_exception_handlers(app)
    app.dependency_overrides[get_settings] = lambda: _SETTINGS

    @app.get("/protected")
    def protected(ctx: RequestContext = _REBUILD_DEP) -> dict[str, object]:
        return {"actor": ctx.actor, "roles": sorted(ctx.roles)}

    return app


# --- role / constant fixtures ---------------------------------------------


def test_admin_role_names_match_doc() -> None:
    expected = {
        "source_file_viewer",
        "source_file_manager",
        "rebuild_operator",
        "destructive_admin",
        # T-290 / ADR-066: least-privilege role for the Dagster scheduled-backup on-ramp.
        "scheduler",
        # kor-travel-common ADR-024 기준 역할.
        "viewer",
        "operator",
        "admin",
    }
    assert set(KNOWN_ADMIN_ROLES) == expected
    assert ROLE_SOURCE_FILE_VIEWER == "source_file_viewer"
    assert ROLE_SOURCE_FILE_MANAGER == "source_file_manager"
    assert ROLE_REBUILD_OPERATOR == "rebuild_operator"
    assert ROLE_DESTRUCTIVE_ADMIN == "destructive_admin"
    assert ROLE_SCHEDULER == "scheduler"


def test_scheduler_is_header_carriable_but_system_is_not() -> None:
    # scheduler must survive header parsing (the on-ramp presents it); system must not.
    assert ROLE_SCHEDULER in KNOWN_ADMIN_ROLES
    assert "system" not in KNOWN_ADMIN_ROLES
    ctx = _resolve(
        _TRUSTED,
        {"X-KTG-Actor": "system:dagster", "X-KTG-Roles": "scheduler, system"},
    )
    assert ctx is not None
    assert ctx.roles == frozenset({"scheduler"})


def test_source_audit_event_types_defined() -> None:
    assert "source_upload.register" in SOURCE_AUDIT_EVENT_TYPES
    assert "source_match_set.activate" in SOURCE_AUDIT_EVENT_TYPES
    assert "source.rebuild_db" in SOURCE_AUDIT_EVENT_TYPES
    assert "source.forced_promotion" in SOURCE_AUDIT_EVENT_TYPES
    assert "source.hard_delete" in SOURCE_AUDIT_EVENT_TYPES
    assert "source.update_hash_after_verify" in SOURCE_AUDIT_EVENT_TYPES
    assert "source.janitor" in SOURCE_AUDIT_EVENT_TYPES


# --- resolve_request_context (header parsing) ------------------------------


class _FakeRequest:
    def __init__(
        self, host: str | None, headers: dict[str, str], request_id: str | None = None
    ) -> None:
        self.client = None if host is None else type("C", (), {"host": host})()
        self.headers = {k.lower(): v for k, v in headers.items()}
        # RequestIdMiddleware가 정한 값(T-329) — 헤더 원문이 아니다.
        self.state = type("S", (), {"request_id": request_id})()


def _resolve(
    host: str | None, headers: dict[str, str], request_id: str | None = None
) -> RequestContext | None:
    return resolve_request_context(  # type: ignore[arg-type]
        _FakeRequest(host, headers, request_id), _SETTINGS
    )


def test_resolve_parses_actor_and_roles_from_trusted_proxy() -> None:
    ctx = _resolve(
        _TRUSTED,
        {
            "X-KTG-Actor": "alice@example.com",
            "X-KTG-Roles": "source_file_viewer, rebuild_operator",
            "x-request-id": "forged-by-client",
        },
        request_id="req-1",
    )
    assert ctx is not None
    assert ctx.actor == "alice@example.com"
    assert ctx.roles == frozenset({"source_file_viewer", "rebuild_operator"})
    # 요청 ID는 미들웨어 값이다 — 헤더 원문을 그대로 믿지 않는다(T-329).
    assert ctx.request_id == "req-1"
    assert ctx.has_any_role(frozenset({"rebuild_operator"})) is True


def test_proxy_fallback_preserves_geo_address_parsing_and_requires_secret() -> None:
    settings = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs=(),
        geoip_trusted_proxies="2001:db8::/64",
        admin_proxy_secret="proxy-secret",
        geoip_gate_mode="off",
    )
    headers = {
        "X-KTG-Actor": "alice",
        "X-KTG-Roles": "source_file_viewer",
        "X-KTG-Admin-Proxy-Secret": " proxy-secret ",
    }
    request = _FakeRequest("[2001:db8::1]:443", headers)
    ctx = resolve_request_context(request, settings)  # type: ignore[arg-type]
    assert ctx is not None and ctx.actor == "alice"
    request.headers["x-ktg-admin-proxy-secret"] = "é"
    assert resolve_request_context(request, settings) is None  # type: ignore[arg-type]


def test_resolve_ignores_unrecognized_roles() -> None:
    ctx = _resolve(
        _TRUSTED,
        {"X-KTG-Actor": "bob", "X-KTG-Roles": "rebuild_operator, superuser, system"},
    )
    assert ctx is not None
    assert ctx.roles == frozenset({"rebuild_operator"})


def test_resolve_none_when_no_recognized_role() -> None:
    assert _resolve(_TRUSTED, {"X-KTG-Actor": "bob", "X-KTG-Roles": "superuser"}) is None
    # empty roles must never be treated as admin (doc #6)
    assert _resolve(_TRUSTED, {"X-KTG-Actor": "bob", "X-KTG-Roles": ""}) is None
    assert _resolve(_TRUSTED, {"X-KTG-Actor": "bob"}) is None


def test_resolve_none_when_actor_missing() -> None:
    assert _resolve(_TRUSTED, {"X-KTG-Roles": "rebuild_operator"}) is None
    assert _resolve(_TRUSTED, {"X-KTG-Actor": "  ", "X-KTG-Roles": "rebuild_operator"}) is None


def test_resolve_none_from_untrusted_peer_even_with_headers() -> None:
    headers = {"X-KTG-Actor": "mallory", "X-KTG-Roles": "destructive_admin"}
    assert _resolve(_UNTRUSTED, headers) is None
    assert _resolve(None, headers) is None


# --- require_role via TestClient -------------------------------------------


def test_require_role_passes_with_matching_role() -> None:
    client = TestClient(_build_app(), client=(_TRUSTED, 5000))
    resp = client.get(
        "/protected",
        headers={"X-KTG-Actor": "carol", "X-KTG-Roles": "rebuild_operator"},
    )
    assert resp.status_code == 200
    assert resp.json() == {"actor": "carol", "roles": ["rebuild_operator"]}


def test_require_role_403_when_header_missing() -> None:
    client = TestClient(_build_app(), client=(_TRUSTED, 5000))
    resp = client.get("/protected")
    assert resp.status_code == 403
    assert resp.json()["response"]["errorCode"] == "E0403"


def test_require_role_403_when_role_missing() -> None:
    client = TestClient(_build_app(), client=(_TRUSTED, 5000))
    # valid actor + a recognized but insufficient role
    resp = client.get(
        "/protected",
        headers={"X-KTG-Actor": "dave", "X-KTG-Roles": "source_file_viewer"},
    )
    assert resp.status_code == 403
    assert resp.json()["response"]["errorCode"] == "E0403"


def test_require_role_403_when_role_unrecognized() -> None:
    client = TestClient(_build_app(), client=(_TRUSTED, 5000))
    resp = client.get(
        "/protected",
        headers={"X-KTG-Actor": "erin", "X-KTG-Roles": "root"},
    )
    assert resp.status_code == 403
    assert resp.json()["response"]["errorCode"] == "E0403"


def test_require_role_403_from_untrusted_peer() -> None:
    client = TestClient(_build_app(), client=(_UNTRUSTED, 5000))
    resp = client.get(
        "/protected",
        headers={"X-KTG-Actor": "frank", "X-KTG-Roles": "rebuild_operator"},
    )
    assert resp.status_code == 403


def test_forbidden_error_is_403() -> None:
    err = ForbiddenError("nope")
    assert err.code == "E0403"
    assert err.http_status == 403


# --- 공통 기준 역할 대응(kor-travel-common ADR-024 AC-10·AC-11) --------------------


def test_baseline_roles_grant_geo_roles_for_existing_guards() -> None:
    cases = {
        "viewer": {"viewer", "source_file_viewer"},
        "operator": {
            "operator", "source_file_viewer", "source_file_manager", "rebuild_operator",
        },
        "admin": {
            "admin", "source_file_viewer", "source_file_manager", "rebuild_operator",
            "destructive_admin",
        },
    }
    for presented, expected in cases.items():
        ctx = _resolve(_TRUSTED, {"X-KTG-Actor": "ops", "X-KTG-Roles": presented})
        assert ctx is not None
        assert ctx.roles == frozenset(expected), presented
    # 기준 역할 표는 scheduler·system을 주지 않는다.
    assert not any({"scheduler", "system"} & grants for grants in BASELINE_ROLE_GRANTS.values())


def test_baseline_admin_passes_destructive_guard_but_viewer_does_not() -> None:
    destructive = Depends(require_role(ROLE_DESTRUCTIVE_ADMIN))
    app = _build_app()

    @app.get("/destructive")
    def destructive_route(ctx: RequestContext = destructive) -> dict[str, str]:
        return {"actor": ctx.actor}

    client = TestClient(app, client=(_TRUSTED, 5000))
    ok = client.get("/destructive", headers={"X-KTG-Actor": "a", "X-KTG-Roles": "admin"})
    assert ok.status_code == 200
    for role in ("viewer", "operator"):
        denied = client.get("/destructive", headers={"X-KTG-Actor": "a", "X-KTG-Roles": role})
        assert denied.status_code == 403, role


def test_geo_roles_map_to_baseline_without_widening_geo_roles() -> None:
    assert ROLE_IMPLIES == {
        "source_file_viewer": "viewer",
        "source_file_manager": "operator",
        "rebuild_operator": "operator",
        "destructive_admin": "admin",
    }
    ctx = _resolve(_TRUSTED, {"X-KTG-Actor": "a", "X-KTG-Roles": "destructive_admin"})
    assert ctx is not None
    # 앱 역할에서 유도한 기준 역할은 다시 Geo 역할로 펼치지 않는다(기존 가드 의미 유지).
    assert ctx.roles == frozenset({"destructive_admin"})
    assert ctx.baseline_roles == frozenset({"viewer", "operator", "admin"})
    viewer = _resolve(_TRUSTED, {"X-KTG-Actor": "a", "X-KTG-Roles": "source_file_viewer"})
    assert viewer is not None and viewer.baseline_roles == frozenset({"viewer"})
    scheduler = _resolve(_TRUSTED, {"X-KTG-Actor": "a", "X-KTG-Roles": "scheduler"})
    assert scheduler is not None and scheduler.baseline_roles == frozenset()


def test_unset_proxy_secret_is_fail_closed_only_in_production() -> None:
    headers = {"X-KTG-Actor": "alice", "X-KTG-Roles": "source_file_viewer"}
    for environment, trusted in (
        ("development", True), ("production", False), ("prod", False), (" Production ", False),
    ):
        settings = Settings(
            _env_file=None,
            admin_trusted_proxy_cidrs="10.0.0.0/8",
            geoip_gate_mode="off",
            environment=environment,
        )
        ctx = resolve_request_context(  # type: ignore[arg-type]
            _FakeRequest(_TRUSTED, headers), settings
        )
        assert (ctx is not None) is trusted, environment
    # 운영에서도 공유 비밀을 설정하고 맞게 보내면 통과한다.
    production = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="10.0.0.0/8",
        geoip_gate_mode="off",
        environment="production",
        admin_proxy_secret="proxy-secret",
    )
    with_secret = {**headers, "X-KTG-Admin-Proxy-Secret": "proxy-secret"}
    ctx = resolve_request_context(  # type: ignore[arg-type]
        _FakeRequest(_TRUSTED, with_secret), production
    )
    assert ctx is not None
    assert resolve_request_context(  # type: ignore[arg-type]
        _FakeRequest(_TRUSTED, headers), production
    ) is None
