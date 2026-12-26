"""버전 접두가 없는 운영 경로와 OpenAPI 인증 선언(규약 M5·M8)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import pytest
from fastapi.testclient import TestClient

from kortravelgeo.api.app import create_app
from kortravelgeo.version import __version__

if TYPE_CHECKING:
    from pathlib import Path

TOKEN = "metrics-" + "x" * 32
METHODS = ("get", "post", "put", "patch", "delete")


@pytest.fixture(autouse=True)
def _settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.delenv("KTG_METRICS_TOKEN", raising=False)
    monkeypatch.setattr("kortravelgeo.settings._settings", None)


def _client() -> TestClient:
    # lifespan을 시작하지 않는다. DB 없이 경로와 인증만 본다.
    return TestClient(create_app(), raise_server_exceptions=False)


def test_operational_routes_and_their_aliases_answer_alike(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 커밋을 적은 이미지 안에서 돌려도 같은 답이 나오게 한다.
    monkeypatch.setattr("kortravelgeo.version._COMMIT_FILE", tmp_path / "none")
    client = _client()

    assert client.get("/health").json() == client.get("/v1/healthz").json() == {"status": "ok"}
    assert client.get("/version").json() == {
        "service": "kor-travel-geo-api",
        "version": __version__,
        "commit": None,
    }
    ready, alias = client.get("/readyz"), client.get("/v1/readyz")
    assert ready.status_code == alias.status_code == 503
    assert ready.json() == alias.json()
    # 명세도 503의 본문이 200과 같다고 적는다.
    for path in ("/readyz", "/v1/readyz"):
        answers = client.get("/v1/openapi.json").json()["paths"][path]["get"]["responses"]
        assert answers["503"]["content"] == answers["200"]["content"]


@pytest.mark.parametrize(
    ("token", "header", "status"),
    [
        (TOKEN, f"Bearer {TOKEN}", 200),
        (TOKEN, None, 401),
        (TOKEN, "Bearer wrong", 401),
        (TOKEN, TOKEN, 401),
        ("", None, 404),
        (None, None, 404),
        (None, f"Bearer {TOKEN}", 404),
        ("short", "Bearer short", 404),
    ],
)
def test_bearer_contract(
    monkeypatch: pytest.MonkeyPatch, token: str | None, header: str | None, status: int
) -> None:
    if token is not None:
        monkeypatch.setenv("KTG_METRICS_TOKEN", token)

    response = _client().get("/metrics", headers={"Authorization": header} if header else {})

    assert response.status_code == status
    assert ("ktg_" in response.text) is (status == 200)
    if status == 401:
        assert response.headers["www-authenticate"] == "Bearer"


def _operations() -> list[tuple[str, str, dict[str, Any]]]:
    paths = create_app().openapi()["paths"]
    return [(m, p, item[m]) for p, item in paths.items() for m in METHODS if m in item]


def test_every_operation_declares_the_security_it_enforces() -> None:
    schemes = create_app().openapi()["components"]["securitySchemes"]
    client = _client()
    unauthenticated = set()
    for method, path, operation in _operations():
        assert all(name in schemes for need in operation["security"] for name in need)
        if not operation["security"]:
            unauthenticated.add(path)
            continue
        if path == "/v1/ops/live/ticket":
            continue  # 실시간 채널을 켜지 않은 앱은 누구에게나 404다.
        # 키 없는 요청은 선언대로 거절된다. 공개 API는 없는 키를 400으로 답한다(ADR-061).
        response = client.request(method, re.sub(r"\{[^}]+\}", "1", path))
        assert response.status_code in (400, 401, 403), (method, path, response.status_code)
    assert unauthenticated == {"/health", "/readyz", "/v1/healthz", "/v1/readyz", "/version"}


@pytest.mark.parametrize(
    "path",
    [
        "/v1/ops/dagster/runs?page_size=0",
        "/v1/ops/dagster/runs/x/events?page_size=0",
        "/v1/ops/failures?state=bogus",
        "/v1/ops/logs?page_size=0",
    ],
)
def test_ops_routes_answer_bad_queries_as_declared(
    monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    client = TestClient(
        create_app(), raise_server_exceptions=False, client=("127.0.0.1", 40000)
    )
    response = client.get(path, headers={"X-KTG-Actor": "ops", "X-KTG-Roles": "rebuild_operator"})

    assert response.status_code == 422, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "BAD_FILTER"


def test_ops_routes_declare_problem_json_for_422() -> None:
    for method, path, operation in _operations():
        assert "HTTPValidationError" not in str(operation["responses"]), (method, path)


def test_openapi_has_no_unused_validation_models() -> None:
    schemas = create_app().openapi()["components"]["schemas"]
    assert not {"HTTPValidationError", "ValidationError"} & schemas.keys()
