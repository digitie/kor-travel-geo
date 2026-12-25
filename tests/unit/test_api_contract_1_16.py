"""공용 OpenAPI 규약: 문서 화면(S12)과 시각 입력(M7)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from kortravelgeo.api import app as app_module
from kortravelgeo.dto.admin import BenchmarkArtifactRegisterRequest, MaintenanceWindowCreate
from kortravelgeo.dto.source import ReconcileResolveRequest
from kortravelgeo.settings import get_settings

_DOCS = ("/v1/docs", "/v1/redoc")


def _client(monkeypatch: pytest.MonkeyPatch, *, enabled: bool) -> TestClient:
    settings = get_settings().model_copy(update={"api_docs_enabled": enabled})
    monkeypatch.setattr(app_module, "get_settings", lambda: settings)
    # `with`로 열지 않는다. 시작 단계가 DB에 연결한다.
    return TestClient(
        app_module.create_app(), raise_server_exceptions=False, client=("127.0.0.1", 40000)
    )


@pytest.mark.parametrize("enabled", [False, True])
def test_docs_pages_open_only_when_enabled(
    monkeypatch: pytest.MonkeyPatch, enabled: bool
) -> None:
    client = _client(monkeypatch, enabled=enabled)
    assert {client.get(path).status_code for path in _DOCS} == {200 if enabled else 404}
    for old in ("/docs", "/redoc"):
        assert client.get(old).status_code == 404
    assert client.get("/v1/openapi.json").status_code == 200


def test_docs_pages_are_off_by_default() -> None:
    assert type(get_settings()).model_fields["api_docs_enabled"].default is False


def test_time_without_an_offset_is_answered_as_a_bad_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.setattr("kortravelgeo.settings._settings", None)
    client = _client(monkeypatch, enabled=False)
    # 입력을 거절하면 쓰지 않는다. 시작 단계를 거치지 않아 자리만 채운다.
    client.app.state.client = object()  # type: ignore[attr-defined]
    response = client.post(
        "/v1/admin/ops/maintenance-windows",
        json={
            "kind": "restore",
            "reason": "점검",
            "confirmation": "확인함",
            "starts_at": "2026-12-25T09:00:00",
        },
        headers={"X-KTG-Actor": "ops", "X-KTG-Roles": "destructive_admin"},
    )
    assert response.status_code == 400
    assert response.json()["response"]["errorCode"] == "E0100"
    assert "starts_at" in response.text


@pytest.mark.parametrize(
    ("model", "field", "values"),
    [
        (
            MaintenanceWindowCreate,
            "starts_at",
            {"kind": "restore", "reason": "점검", "confirmation": "확인함"},
        ),
        (
            MaintenanceWindowCreate,
            "ends_at",
            {"kind": "restore", "reason": "점검", "confirmation": "확인함"},
        ),
        (
            BenchmarkArtifactRegisterRequest,
            "captured_at",
            {"run_id": "r", "kind": "sql", "display_name": "sql run", "metrics": {"qps": 1.0}},
        ),
        (
            ReconcileResolveRequest,
            "registration_deadline_at",
            {"action": "extend_registration_deadline"},
        ),
    ],
)
def test_request_times_need_an_offset(model: type, field: str, values: dict[str, object]) -> None:
    accepted = model.model_validate({**values, field: "2026-12-25T09:00:00+09:00"})
    assert getattr(accepted, field).utcoffset() is not None
    with pytest.raises(ValidationError) as caught:
        model.model_validate({**values, field: "2026-12-25T09:00:00"})
    assert [error["type"] for error in caught.value.errors()] == ["timezone_aware"]
