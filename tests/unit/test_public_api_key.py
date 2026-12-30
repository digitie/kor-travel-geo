from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import httpx
import pytest
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from kortravelcommon.public_api_keys import hash_public_api_key
from kortravelcommon.testing.api_callers import assert_external_key_stays_outside
from pydantic import SecretStr

from kortravelgeo.api.app import create_app
from kortravelgeo.api.deps import get_client
from kortravelgeo.api.public_api_key import PUBLIC_API_KEY_HEADER, require_public_api_key
from kortravelgeo.api.responses import register_exception_handlers
from kortravelgeo.api.security import ROLE_SOURCE_FILE_VIEWER, require_role
from kortravelgeo.dto.v2 import GeocodeV2Input, GeocodeV2Response
from kortravelgeo.infra.public_api_keys import make_public_api_keys
from kortravelgeo.settings import Settings, get_settings, reset_settings, set_settings

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

_SCRAPE_TOKEN = "scrape-" + "x" * 32
_VWORLD_DEFAULT_KEY = "vworld-default-key"
_TRUSTED_HEADERS = {"X-KTG-Actor": "ui-admin", "X-KTG-Roles": "source_file_viewer"}


@pytest.fixture(autouse=True)
def _settings() -> Iterator[None]:
    set_settings(
        Settings(
            _env_file=None,
            admin_trusted_proxy_cidrs="127.0.0.0/8",
            geoip_gate_mode="off",
            vworld_api_key=SecretStr(_VWORLD_DEFAULT_KEY),
        )
    )
    try:
        yield
    finally:
        reset_settings()


def _issued(value: str, **limits: Any) -> SimpleNamespace:
    """``ops.public_api_keys``에서 읽은 한 줄. 아무것도 주지 않으면 이 기능 전에 발급한 키다."""
    row = {"expires_at": None, "per_minute": None, "per_day": None, "sites": None, **limits}
    return SimpleNamespace(
        key_id=uuid4(), key_hash=hash_public_api_key(value), scopes=["public:read"], **row
    )


async def _accept(app: FastAPI, *rows: SimpleNamespace, settings: Settings | None = None) -> None:
    """DB 없이 키 목록을 읽은 상태로 만든다."""

    @asynccontextmanager
    async def begin() -> AsyncIterator[Any]:
        results = [None, rows, []]  # 시간 제한, 키 목록, 호출 수

        async def execute(_statement: Any) -> Any:
            return results.pop(0)

        yield SimpleNamespace(execute=execute)

    engine: Any = SimpleNamespace(begin=begin)
    keys = make_public_api_keys(engine, settings or get_settings())
    assert await keys.refresh()
    app.state.public_api_keys = keys


class _FakeV2Client:
    async def geocode(self, **kwargs: Any) -> GeocodeV2Response:
        return GeocodeV2Response(status="OK", input=GeocodeV2Input(query=kwargs["query"]))


@pytest.mark.asyncio
async def test_v1_requires_key_query_parameter() -> None:
    app = create_app()
    await _accept(app)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/address/geocode", params={"address": "서울시청"})

    payload = response.json()["response"]
    assert response.status_code == 400
    assert payload["status"] == "ERROR"
    assert payload["error"]["code"] == "PARAM_REQUIRED"
    assert "<key>" in payload["error"]["text"]


@pytest.mark.asyncio
async def test_v1_rejects_invalid_key_against_vworld_default() -> None:
    app = create_app()
    await _accept(app)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/v1/address/geocode",
            params={"address": "서울시청", "key": "wrong"},
        )

    payload = response.json()["response"]
    assert response.status_code == 401
    assert payload["error"]["code"] == "INVALID_KEY"


@pytest.mark.asyncio
async def test_v2_requires_key_query_parameter() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/v2/geocode", json={"query": "서울시청"})

    payload = response.json()
    assert response.status_code == 400
    assert payload["status"] == "ERROR"
    assert payload["error"]["code"] == "E0100"
    assert payload["error"]["field"] == "key"


@pytest.mark.asyncio
async def test_v2_accepts_vworld_default_key_when_no_db_key_exists() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v2/geocode",
            headers={PUBLIC_API_KEY_HEADER: _VWORLD_DEFAULT_KEY},
            json={"query": "서울시청"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "OK"


@pytest.mark.asyncio
async def test_v2_accepts_public_api_key_header_for_server_clients() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v2/geocode",
            headers={PUBLIC_API_KEY_HEADER: _VWORLD_DEFAULT_KEY},
            json={"query": "서울시청"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "OK"


def test_public_api_key_header_and_401_are_published_for_all_public_routes() -> None:
    schema = create_app().openapi()
    operations = (
        ("/v1/address/geocode", "get"),
        ("/v1/address/reverse", "get"),
        ("/v1/address/search", "get"),
        ("/v1/address/zipcode", "get"),
        ("/v1/address/pobox", "get"),
        ("/v2/geocode", "post"),
        ("/v2/reverse", "post"),
        ("/v2/search", "post"),
        ("/v2/regions/within-radius", "post"),
    )
    for path, method in operations:
        operation = schema["paths"][path][method]
        header = next(
            parameter
            for parameter in operation["parameters"]
            if parameter["in"] == "header" and parameter["name"] == PUBLIC_API_KEY_HEADER
        )
        value_schema = next(
            candidate
            for candidate in header["schema"]["anyOf"]
            if candidate.get("type") == "string"
        )
        assert value_schema["minLength"] == 1
        assert value_schema["maxLength"] == 128
        assert "401" in operation["responses"]
        assert ({"KtgApiKeyQuery": []} in operation["security"]) == (method == "get")
        assert any(p["in"] == "query" and p["name"] == "key" for p in operation["parameters"]) == (
            method == "get"
        )


@pytest.mark.asyncio
async def test_v2_rejects_conflicting_query_and_header_keys() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v2/geocode",
            params={"key": _VWORLD_DEFAULT_KEY},
            headers={PUBLIC_API_KEY_HEADER: "different-key"},
            json={"query": "서울시청"},
        )

    payload = response.json()
    assert response.status_code == 401
    assert payload["error"]["code"] == "E0401"
    assert _VWORLD_DEFAULT_KEY not in response.text
    assert "different-key" not in response.text


@pytest.mark.asyncio
async def test_trusted_proxy_still_rejects_conflicting_public_keys() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v2/geocode",
            params={"key": _VWORLD_DEFAULT_KEY},
            headers={**_TRUSTED_HEADERS, PUBLIC_API_KEY_HEADER: "different-key"},
            json={"query": "서울시청"},
        )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "E0401"


@pytest.mark.asyncio
@pytest.mark.parametrize("duplicate_source", ["query", "header"])
async def test_v2_rejects_duplicate_public_key_values(duplicate_source: str) -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    params: list[tuple[str, str]] = [("key", _VWORLD_DEFAULT_KEY)]
    headers: list[tuple[str, str]] = [(PUBLIC_API_KEY_HEADER, _VWORLD_DEFAULT_KEY)]
    if duplicate_source == "query":
        params.append(("key", "different-key"))
    else:
        headers.append((PUBLIC_API_KEY_HEADER, "different-key"))

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v2/geocode",
            params=params,
            headers=headers,
            json={"query": "서울시청"},
        )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "E0401"


@pytest.mark.asyncio
async def test_v2_non_ascii_dual_public_key_is_handled_without_500() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v2/geocode?key=%C3%A9",
            headers=[(b"X-KTG-API-Key", b"\xe9")],
            json={"query": "서울시청"},
        )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "E0401"


@pytest.mark.asyncio
async def test_v2_header_shape_error_reports_header_location() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v2/geocode",
            headers={PUBLIC_API_KEY_HEADER: "x" * 129},
            json={"query": "서울시청"},
        )

    payload = response.json()
    assert response.status_code == 400
    assert payload["error"]["field"].lower() == "header.x-ktg-api-key"
    assert "header." in payload["error"]["hint"].lower()


@pytest.mark.asyncio
async def test_public_api_key_header_does_not_authorize_admin_route() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    viewer_dep = Depends(require_role(ROLE_SOURCE_FILE_VIEWER))

    @app.get("/v1/admin/probe")
    async def probe(_ctx: Any = viewer_dep) -> dict[str, bool]:
        return {"ok": True}

    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/v1/admin/probe",
            headers={PUBLIC_API_KEY_HEADER: _VWORLD_DEFAULT_KEY},
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_trusted_proxy_identity_bypasses_public_key_for_v2() -> None:
    app = create_app()
    await _accept(app)
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        missing_key = await client.post(
            "/v2/geocode",
            headers=_TRUSTED_HEADERS,
            json={"query": "서울시청"},
        )
        wrong_key = await client.post(
            "/v2/geocode",
            headers=_TRUSTED_HEADERS,
            params={"key": "wrong"},
            json={"query": "서울시청"},
        )

    assert missing_key.status_code == 200
    assert wrong_key.status_code == 200


@pytest.mark.asyncio
async def test_trusted_proxy_identity_bypasses_public_key_for_v1_dependency() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        vworld_api_key=SecretStr(_VWORLD_DEFAULT_KEY),
    )

    @app.get("/v1/address/geocode")
    async def protected(_api_key: None = Depends(require_public_api_key)) -> dict[str, bool]:
        return {"ok": True}

    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/address/geocode", headers=_TRUSTED_HEADERS)

    assert response.status_code == 200
    assert response.json() == {"ok": True}


async def _ask(app: FastAPI, **request: Any) -> httpx.Response:
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post("/v2/geocode", json={"query": "서울시청"}, **request)


@pytest.mark.asyncio
async def test_legacy_key_is_header_only_and_replaces_the_default() -> None:
    app = create_app()
    await _accept(app, _issued("issued-long-ago"))

    in_url = await _ask(app, params={"key": "issued-long-ago"})
    in_header = await _ask(app, headers={PUBLIC_API_KEY_HEADER: "issued-long-ago"})
    default = await _ask(app, headers={PUBLIC_API_KEY_HEADER: _VWORLD_DEFAULT_KEY})

    assert (in_url.status_code, in_header.status_code) == (403, 200)
    assert default.status_code == 401


@pytest.mark.asyncio
async def test_rejections_use_the_v2_error_format() -> None:
    app = create_app()
    await _accept(
        app,
        _issued("header-only", sites=[]),
        _issued("one-site", sites=["https://map.example"]),
        _issued("expired", expires_at=datetime.now(UTC) - timedelta(days=1)),
        _issued("limited", per_day=1),
    )
    site = {"Origin": "https://map.example"}
    assert (await _ask(app, headers={PUBLIC_API_KEY_HEADER: "header-only"})).status_code == 200
    assert (await _ask(app, params={"key": "one-site"}, headers=site)).status_code == 403
    assert (await _ask(app, headers={**site, PUBLIC_API_KEY_HEADER: "one-site"})).status_code == 200
    assert (await _ask(app, headers={PUBLIC_API_KEY_HEADER: "limited"})).status_code == 200

    for params, code in (
        ({"key": "header-only"}, "E0403"),
        ({"key": "one-site"}, "E0403"),
        ({"key": "expired"}, "E0401"),
        ({"key": "limited"}, "E0200"),
    ):
        refused = await _ask(app, params=params) if code == "E0403" else await _ask(
            app, headers={PUBLIC_API_KEY_HEADER: params["key"]}
        )
        assert refused.json()["error"]["code"] == code
        assert refused.status_code == {"E0403": 403, "E0401": 401, "E0200": 429}[code]
        assert ("retry-after" in refused.headers) == (code == "E0200")


@pytest.mark.asyncio
async def test_keys_not_read_yet_are_temporarily_unavailable() -> None:
    app = create_app()
    app.state.public_api_keys = make_public_api_keys(SimpleNamespace(), get_settings())  # type: ignore[arg-type]
    refused = await _ask(app, headers={PUBLIC_API_KEY_HEADER: _VWORLD_DEFAULT_KEY})
    assert refused.status_code == 503 and int(refused.headers["retry-after"]) > 0
    assert refused.json()["error"]["code"] == "E0500"


@pytest.mark.asyncio
async def test_metrics_count_checks_without_key_ids() -> None:
    set_settings(get_settings().model_copy(update={"metrics_token": SecretStr(_SCRAPE_TOKEN)}))
    app = create_app()
    row = _issued("issued-long-ago")
    await _accept(app, row)
    await _ask(app, headers={PUBLIC_API_KEY_HEADER: "issued-long-ago"})
    await _ask(app, headers={PUBLIC_API_KEY_HEADER: "wrong"})
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        scraped = await client.get(
            "/metrics", headers={"Authorization": f"Bearer {_SCRAPE_TOKEN}"}
        )
    metrics = scraped.text
    assert 'ktg_public_api_key_checks_total{result="accepted"} 1' in metrics
    assert 'ktg_public_api_key_checks_total{result="invalid"} 1' in metrics
    assert "ktg_public_api_key_ready 1" in metrics
    assert str(row.key_id) not in metrics


@pytest.mark.asyncio
async def test_issued_key_opens_nothing_but_the_address_api() -> None:
    # 실시간 채널을 켠다. 꺼 두면 ticket 경로가 권한을 보기 전에 404로 답한다.
    set_settings(
        get_settings().model_copy(
            update={
                "ops_live_allowed_origins": ("https://admin.example",),
                "metrics_token": SecretStr(_SCRAPE_TOKEN),
            }
        )
    )
    app = create_app()
    await _accept(app, _issued("issued-long-ago"))
    addresses = ("/v1/address/", "/v2/")
    open_to_all = {
        "/health", "/readyz", "/version", "/v1/healthz", "/v1/readyz", "/v1/openapi.json",
    }

    def public(_method: str, path: str) -> bool:
        return path.startswith((*addresses, "/v1/docs", "/docs/", "/redoc")) or path in open_to_all

    # `with`로 열지 않는다. 앱이 시작하면 DB에서 키를 다시 읽어 위에서 넣은 목록이 사라진다.
    client = TestClient(app, raise_server_exceptions=False, client=("127.0.0.1", 40000))
    count = assert_external_key_stays_outside(
        client,
        app,
        "issued-long-ago",
        public=public,
        carriers=[
            PUBLIC_API_KEY_HEADER,
            "Authorization",
            "X-KTG-Actor",
            "X-KTG-Roles",
            "X-KTG-Admin-Proxy-Secret",
        ],
        queries=["key"],
    )
    assert count > 100


def _proxy_secret_settings() -> Settings:
    return Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        admin_proxy_secret=SecretStr("proxy-secret"),
        vworld_api_key=SecretStr(_VWORLD_DEFAULT_KEY),
    )


@pytest.mark.asyncio
async def test_admin_proxy_secret_required_for_admin_route_when_configured() -> None:
    # When admin_proxy_secret is set, a trusted-peer request with the admin identity headers is
    # still denied (403) unless it also carries the matching X-KTG-Admin-Proxy-Secret.
    app = FastAPI()
    register_exception_handlers(app)
    app.dependency_overrides[get_settings] = _proxy_secret_settings
    # Hoist the parameterized dependency out of the argument default (ruff B008).
    viewer_dep = Depends(require_role(ROLE_SOURCE_FILE_VIEWER))

    @app.get("/v1/admin/probe")
    async def probe(_ctx: Any = viewer_dep) -> dict[str, bool]:
        return {"ok": True}

    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        missing = await client.get("/v1/admin/probe", headers=_TRUSTED_HEADERS)
        wrong = await client.get(
            "/v1/admin/probe",
            headers={**_TRUSTED_HEADERS, "X-KTG-Admin-Proxy-Secret": "nope"},
        )
        ok = await client.get(
            "/v1/admin/probe",
            headers={**_TRUSTED_HEADERS, "X-KTG-Admin-Proxy-Secret": "proxy-secret"},
        )

    assert missing.status_code == 403
    assert wrong.status_code == 403
    assert ok.status_code == 200
    assert ok.json() == {"ok": True}


@pytest.mark.asyncio
async def test_admin_proxy_secret_gates_public_key_bypass() -> None:
    # The trusted-proxy public-key bypass is gated by the same secret: correct secret bypasses
    # the key requirement (200). A missing secret is refused even with a valid key (403).
    app = FastAPI()
    register_exception_handlers(app)
    app.dependency_overrides[get_settings] = _proxy_secret_settings

    @app.get("/v1/address/geocode")
    async def protected(_api_key: None = Depends(require_public_api_key)) -> dict[str, bool]:
        return {"ok": True}

    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        bypassed = await client.get(
            "/v1/address/geocode",
            headers={**_TRUSTED_HEADERS, "X-KTG-Admin-Proxy-Secret": "proxy-secret"},
        )
        denied = await client.get(
            "/v1/address/geocode",
            headers={**_TRUSTED_HEADERS, PUBLIC_API_KEY_HEADER: "any-key"},
        )

    assert bypassed.status_code == 200
    assert bypassed.json() == {"ok": True}
    # 관리자 헤더를 보내고 인증하지 못한 요청은 공개 키가 있어도 받지 않는다.
    assert denied.status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize("source", ["query", "header"])
async def test_invalid_key_is_absent_from_validation_exception(source: str) -> None:
    """외부 키는 응답뿐 아니라 검증 예외와 그 표시에도 담지 않는다."""
    app = create_app()
    app.dependency_overrides[get_client] = lambda: _FakeV2Client()
    seen: list[bool] = []
    original = app.exception_handlers[RequestValidationError]
    marker = "synthetic-" + "z" * 130

    @app.exception_handler(RequestValidationError)
    async def capture(request: Request, exc: RequestValidationError) -> Response:
        seen.append(all(marker not in text for text in (str(exc), repr(exc), repr(exc.errors()))))
        return await original(request, exc)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/v2/geocode",
            params={"key": marker} if source == "query" else {},
            headers={PUBLIC_API_KEY_HEADER: marker} if source == "header" else {},
            json={"query": "서울시청"},
        )
    assert response.status_code == 400
    assert marker not in response.text
    assert "128" in response.json()["error"]["hint"]
    assert seen == [True]


@pytest.mark.asyncio
async def test_browser_key_requires_registered_origin_on_v1() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    await _accept(app, _issued("site-key", sites=["https://map.example"]))

    @app.get("/v1/address/geocode")
    @app.get("/v1/other")
    async def protected(_api_key: None = Depends(require_public_api_key)) -> dict[str, bool]:
        return {"ok": True}

    site = {"Origin": "https://map.example"}
    url = "/v1/address/geocode?key=site-key"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get(url, headers=site)).status_code == 200
        assert (await client.get(url)).status_code == 403
        mixed = {**site, PUBLIC_API_KEY_HEADER: "site-key"}
        assert (await client.get(url, headers=mixed)).status_code == 401
        assert (await client.get("/v1/other?key=site-key", headers=site)).status_code == 403
