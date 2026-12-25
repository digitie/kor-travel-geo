"""버전 접두가 없는 운영 경로와 OpenAPI 인증 선언(규약 M5·M8)."""

from __future__ import annotations

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from kortravelgeo.api.app import create_app
from kortravelgeo.version import __version__

TOKEN = "metrics-" + "x" * 32
METHODS = ("get", "post", "put", "patch", "delete")


@pytest.fixture(autouse=True)
def _settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.delenv("KTG_METRICS_TOKEN", raising=False)
    monkeypatch.delenv("KTG_ENVIRONMENT", raising=False)
    monkeypatch.setattr("kortravelgeo.settings._settings", None)


def _client() -> TestClient:
    # lifespan을 시작하지 않는다. DB 없이 경로와 인증만 본다.
    return TestClient(create_app(), raise_server_exceptions=False)


def test_operational_routes_and_their_aliases_answer_alike() -> None:
    client = _client()

    assert client.get("/health").json() == client.get("/v1/healthz").json() == {"status": "ok"}
    assert client.get("/version").json() == {
        "service": "kor-travel-geo-api",
        "version": __version__,
    }
    ready, alias = client.get("/readyz"), client.get("/v1/readyz")
    assert ready.status_code == alias.status_code == 503
    assert ready.json() == alias.json()


@pytest.mark.parametrize(
    ("environment", "token", "header", "status"),
    [
        ("production", TOKEN, f"Bearer {TOKEN}", 200),
        ("production", TOKEN, None, 401),
        ("production", TOKEN, "Bearer wrong", 401),
        ("production", TOKEN, TOKEN, 401),
        ("production", "", None, 404),
        ("production", None, f"Bearer {TOKEN}", 404),
        ("production", "short", "Bearer short", 404),
        ("development", None, None, 200),
        ("development", TOKEN, None, 401),
        ("development", TOKEN, f"Bearer {TOKEN}", 200),
    ],
)
def test_metrics_access(
    monkeypatch: pytest.MonkeyPatch,
    environment: str,
    token: str | None,
    header: str | None,
    status: int,
) -> None:
    monkeypatch.setenv("KTG_ENVIRONMENT", environment)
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


def test_ops_routes_declare_problem_json_for_422() -> None:
    for method, path, operation in _operations():
        assert "HTTPValidationError" not in str(operation["responses"]), (method, path)
