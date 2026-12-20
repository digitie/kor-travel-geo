"""Admin checks expose only server-selected outcomes."""

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from kortravelgeo.api.responses import register_exception_handlers
from kortravelgeo.api.routers.admin import router
from kortravelgeo.settings import Settings, get_settings


def test_admin_checks() -> None:
    app = FastAPI()
    app.include_router(router, prefix="/v1/admin")
    register_exception_handlers(app)
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, admin_trusted_proxy_cidrs="10.0.0.0/8", geoip_gate_mode="off"
    )
    app.state.client = SimpleNamespace(engine=None)
    headers = {"X-KTG-Actor": "alice", "X-KTG-Roles": "source_file_viewer"}
    path = "/v1/admin/api-checks/"
    with TestClient(app, client=("10.0.0.1", 5000)) as client:
        assert client.post(path + "database").status_code == 403
        assert client.post(path + "other", headers=headers).status_code == 404
        result = client.post(path + "database", headers=headers).json()
        assert result["status"] == "unconfigured"
        assert result["id"] == "database"
        assert set(result) == {"id", "status", "elapsed_ms"}
