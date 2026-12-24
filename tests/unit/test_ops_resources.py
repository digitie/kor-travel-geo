"""Geo 운영 자원 권한은 capability와 실제 조회에 동일하게 적용한다."""

from typing import TYPE_CHECKING

import httpx
from fastapi.testclient import TestClient
from kortravelcommon.ops import resource_snapshot

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app

if TYPE_CHECKING:
    import pytest


def test_resources_viewer_cannot_access_cached_sample(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.setattr(settings_mod, "_settings", None)
    calls = []

    async def fail_db(_engine: object) -> None:
        calls.append("db")
        raise RuntimeError("private-db")

    async def upstream(_transport: object, _request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="private-upstream")

    monkeypatch.setattr(resource_snapshot, "read_database", fail_db)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", upstream)
    app = create_app()
    client = TestClient(app, client=("127.0.0.1", 40000))
    viewer = {"X-KTG-Actor": "viewer", "X-KTG-Roles": "source_file_viewer"}
    admin = {"X-KTG-Actor": "operator", "X-KTG-Roles": "destructive_admin"}
    path = "/v1/ops/resources"
    try:
        for headers, allowed in ((viewer, False), (admin, True), (admin, True), (viewer, False)):
            caps = client.get("/v1/ops/capabilities", headers=headers).json()["data"]
            assert ("resources" in caps["capabilities"]) is allowed
            response = client.get(path, headers=headers)
            assert response.status_code == (200 if allowed else 403)
            assert "private-" not in response.text
        assert calls == ["db"]
    finally:
        client.close()
