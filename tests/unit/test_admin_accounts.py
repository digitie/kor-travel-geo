"""관리 화면 계정마다의 권한과 작업 기록의 이름(ADR-076)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, ClassVar

import httpx
import pytest
from fastapi.routing import APIRoute
from kortravelcommon.ops.context import actor_var

from kortravelgeo.api.app import create_app
from kortravelgeo.api.deps import get_client
from kortravelgeo.api.routers.admin import router
from kortravelgeo.api.security import KNOWN_ADMIN_ROLES, RequestContext
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.dto.admin import AuditEvent, LoadJobStatus, MaintenanceWindow
from kortravelgeo.exceptions import ForbiddenError
from kortravelgeo.infra.batch import BATCH_SOURCE_KINDS
from kortravelgeo.settings import Settings, get_settings

if TYPE_CHECKING:
    from pathlib import Path

OPERATOR = frozenset({"operator", "source_file_viewer", "source_file_manager", "rebuild_operator"})
SESSIONS = "/source-files/upload-sessions"
SLOT = f"{SESSIONS}/{{upload_session_id}}/files/{{slot_id}}"
GROUP = "/source-file-groups/{source_file_group_id}"
MATCH = "/source-match-sets/{source_match_set_id}"
SAMPLES = "/consistency/{report_id}/cases/{case_code}/samples"

# 운영자가 쓸 수 있는 쓰기. 새 쓰기 API는 여기에 적거나 관리자만 쓰게 한다. 지우는 것은 적지 않는다.
OPERATOR_WRITES = {
    ("POST", "/normalize"),
    # 실제로 실행하는 ANALYZE는 관리자만 한다. 본문을 보고 가른다(아래 시험).
    ("POST", "/explain"),
    ("POST", "/api-checks/{check_id}"),
    # 로그인 경계가 쓴다. 브라우저에서는 관리 화면 서버가 막는다.
    ("POST", "/auth-events"),
    # 원천 파일 올리기. 등록하기 전의 올리기를 그만두거나 바꾸는 것까지다.
    ("POST", "/upload/sido-zip"),
    ("POST", SESSIONS),
    ("POST", "/source-files/epost-fetch"),
    ("POST", f"{SLOT}/multipart"),
    ("PUT", f"{SLOT}/multipart/{{part_number}}"),
    ("POST", f"{SLOT}/multipart/complete"),
    ("DELETE", f"{SLOT}/multipart"),
    ("POST", f"{SLOT}/replace"),
    ("POST", f"{SESSIONS}/{{upload_session_id}}/register"),
    ("POST", f"{SESSIONS}/{{upload_session_id}}/preview-validate"),
    ("POST", f"{GROUP}/validate"),
    ("POST", f"{GROUP}/restore"),
    ("POST", f"{GROUP}/relink"),
    ("POST", "/source-files/reconcile"),
    # 지우는 해결만 관리자가 한다. 본문을 보고 가른다(아래 시험).
    ("POST", "/source-files/reconcile/items/{source_storage_reconcile_item_id}/resolve"),
    ("POST", "/storage/rustfs/check"),
    ("POST", "/storage/rustfs/import-prefix"),
    ("POST", "/storage/rustfs/sync-local"),
    # 적재와 검증. 정합성 오류를 무시하는 승격만 관리자가 한다. 본문을 보고 가른다(아래 시험).
    ("POST", "/source-match-sets"),
    ("POST", f"{MATCH}/validate"),
    ("POST", f"{MATCH}/activate"),
    ("POST", f"{MATCH}/retire"),
    ("POST", f"{MATCH}/rebuild-db"),
    ("POST", f"{MATCH}/run-validation"),
    ("POST", "/maintenance/refresh-mv"),
    ("POST", "/loads"),
    ("POST", "/loads/{job_id}/cancel"),
    ("POST", "/jobs/{job_id}/cancel"),
    ("POST", "/consistency/run"),
    ("PATCH", f"{SAMPLES}/{{sample_id}}/decision"),
    ("POST", f"{SAMPLES}/bulk-decision"),
    ("POST", f"{SAMPLES}/{{sample_id}}/recheck"),
    ("POST", "/backups"),
    ("POST", "/backups/{artifact_id}/copy"),
    ("POST", "/backups/{artifact_id}/verify"),
    ("POST", "/ops/benchmark-artifacts"),
    ("POST", "/ops/maintenance-windows"),
    ("POST", "/ops/maintenance-windows/{maintenance_window_id}/end"),
    ("POST", "/ops/table-stats/capture"),
    ("POST", "/ops/pg-stat-statements/capture"),
}


async def _allows(route: APIRoute, roles: frozenset[str]) -> bool:
    """route에 걸린 역할 검사를 모두 부른다."""
    context = RequestContext(actor="someone", roles=roles)
    for dependency in route.dependant.dependencies:
        call: Any = dependency.call
        if getattr(call, "__qualname__", "").startswith("require_role."):
            try:
                await call(context)
            except ForbiddenError:
                return False
    return True


async def test_every_write_is_admin_only_or_listed_for_operators() -> None:
    routes = [route for route in router.routes if isinstance(route, APIRoute)]
    writes = {
        (method, route.path)
        for route in routes
        if await _allows(route, OPERATOR)
        for method in route.methods - {"GET", "HEAD"}
    }
    assert writes == OPERATOR_WRITES
    assert all([await _allows(route, KNOWN_ADMIN_ROLES) for route in routes])
    # 작업 기록과 백업 내려받기는 조회지만 관리자만 한다.
    refused = {
        route.path
        for route in routes
        if "GET" in route.methods and not await _allows(route, OPERATOR)
    }
    assert refused == {"/ops/audit-events", "/backups/{artifact_id}/download"}


class _Repository:
    """`AdminRepository` 대신 저장할 값을 받아 둔다."""

    rows: ClassVar[list[dict[str, Any]]] = []

    def __init__(self, _engine: object) -> None:
        pass

    async def record_audit_event(self, **row: Any) -> AuditEvent:
        self.rows.append(row)
        return AuditEvent(
            audit_event_id="audit",
            occurred_at=datetime(2026, 12, 24, tzinfo=UTC),
            actor_type=row["actor_type"],
            actor_id=row["actor_id"],
            action=row["action"],
            outcome=row["outcome"],
            payload_hash="0" * 64,
        )


@pytest.fixture
def repository(monkeypatch: pytest.MonkeyPatch) -> type[_Repository]:
    monkeypatch.setattr("kortravelgeo.client.AdminRepository", _Repository)
    monkeypatch.setattr(AsyncAddressClient, "_engine", lambda _self: None)
    monkeypatch.setattr(_Repository, "rows", [])
    return _Repository


def _settings() -> Settings:
    return Settings(_env_file=None, admin_trusted_proxy_cidrs="127.0.0.0/8", geoip_gate_mode="off")


def _as(actor: str, roles: str) -> dict[str, str]:
    return {"X-KTG-Actor": actor, "X-KTG-Roles": roles}


async def test_audit_rows_keep_the_signed_in_account(
    repository: type[_Repository], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def skip(*_args: Any, **_kwargs: Any) -> None:
        return None

    async def status(_self: AsyncAddressClient, job_id: str) -> LoadJobStatus:
        return LoadJobStatus(job_id=job_id, kind="mv_refresh", state="cancelled")

    monkeypatch.setattr("kortravelgeo.api.routers.admin.cancel_load_job_converged", skip)
    monkeypatch.setattr(AsyncAddressClient, "load_status", status)
    app = create_app()
    app.dependency_overrides[get_settings] = _settings
    app.dependency_overrides[get_client] = lambda: AsyncAddressClient(_settings())
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        for actor, roles in (("kim", "admin"), ("lee", "operator")):
            answer = await http.post("/v1/admin/loads/job/cancel", headers=_as(actor, roles))
            assert answer.status_code == 200, answer.text
    assert [(row["actor_type"], row["actor_id"]) for row in repository.rows] == [
        ("ui", "kim"),
        ("ui", "lee"),
    ]


async def test_audit_rows_outside_the_admin_screen_have_no_account(
    repository: type[_Repository],
) -> None:
    client = AsyncAddressClient(_settings())
    token = actor_var.set(None)
    try:
        await client.record_audit_event(action="load.submit")
    finally:
        actor_var.reset(token)
    assert [(row["actor_type"], row["actor_id"]) for row in repository.rows] == [("api", None)]


async def test_names_in_the_request_body_are_not_trusted() -> None:
    seen: list[str | None] = []

    class Client:
        async def create_maintenance_window(self, req: Any) -> MaintenanceWindow:
            seen.append(req.requested_by)
            return MaintenanceWindow(
                maintenance_window_id="window",
                kind=req.kind,
                state="scheduled",
                reason=req.reason,
                requested_by=req.requested_by,
                created_at=datetime(2026, 12, 24, tzinfo=UTC),
            )

        async def update_consistency_sample_decision(self, **values: Any) -> Any:
            seen.append(values["req"].reviewer)
            raise ForbiddenError("여기까지만 본다")

    app = create_app()
    app.dependency_overrides[get_settings] = _settings
    app.dependency_overrides[get_client] = Client
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        window = await http.post(
            "/v1/admin/ops/maintenance-windows",
            headers=_as("lee", "operator"),
            json={
                "kind": "full_load",
                "reason": "시험",
                "confirmation": "확인함",
                "requested_by": "kim",
            },
        )
        await http.patch(
            "/v1/admin/consistency/report/cases/C1/samples/1/decision",
            headers=_as("lee", "operator"),
            json={"decision_state": "approved", "reason_code": "checked", "reviewer": "kim"},
        )
    assert window.status_code == 200, window.text
    assert seen == ["lee", "lee"]


RESOLVE = "/source-files/reconcile/items/item/resolve"


def _batch(**extra: object) -> dict[str, Any]:
    payloads = {kind: {"path": f"/data/{kind}"} for kind in BATCH_SOURCE_KINDS}
    return {"kind": "full_load_batch", "payload": {"payloads": payloads, **extra}}


class _ReachedError(Exception):
    """권한 검사를 지나 client까지 왔다."""


class _Stop:
    def __getattr__(self, name: str) -> Any:
        raise _ReachedError(name)


async def _post(path: str, body: dict[str, Any], roles: str) -> int | str:
    """거절한 상태 코드, 또는 검사를 지나 처음 부른 client 메서드."""
    app = create_app()
    app.dependency_overrides[get_settings] = _settings
    app.dependency_overrides[get_client] = _Stop
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        try:
            answer = await http.post(f"/v1/admin{path}", headers=_as("lee", roles), json=body)
        except _ReachedError as reached:
            return str(reached)
    return answer.status_code


@pytest.mark.parametrize(
    ("path", "body", "operator", "admin"),
    [
        ("/explain", {"sql": "SELECT 1"}, "explain", "explain"),
        ("/explain", {"sql": "SELECT 1", "analyze": True}, 403, "explain"),
        ("/source-match-sets/set/rebuild-db", {"force_promotion": True}, 403, 400),
        # 강제 승격은 확인 문구를 받는 rebuild-db로만 한다. 관리자도 여기서는 못 한다.
        ("/loads", _batch(forced_promotion=True), 400, 400),
        ("/loads", _batch(forced_promotion_actor="kim"), 400, 400),
        ("/loads", _batch(source_match_set_id="set"), 400, 400),
        ("/loads", _batch(resume_from_batch_id="batch"), 400, 400),
        ("/loads", {"kind": "mv_refresh", "payload": {}}, 400, 400),
        ("/loads", _batch(source_yyyymm="202612"), "_engine", "_engine"),
        *(
            (RESOLVE, {"action": action}, 403, "resolve_source_reconcile_item")
            for action in ("soft_delete_db_row", "delete_object", "retry_delete_object")
        ),
        *(
            (RESOLVE, {"action": action}, *["resolve_source_reconcile_item"] * 2)
            for action in ("mark_db_missing", "restore_soft_deleted")
        ),
    ],
)
async def test_the_body_decides_what_operators_may_do(
    path: str, body: dict[str, Any], operator: int | str, admin: int | str
) -> None:
    assert await _post(path, body, "operator") == operator
    assert await _post(path, body, "admin,operator") == admin


async def test_storage_settings_record_the_account_and_changed_names(
    repository: type[_Repository], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings().model_copy(update={"rustfs_config_path": tmp_path / "config.json"})
    monkeypatch.setattr("kortravelgeo.api.routers.admin.get_settings", lambda: settings)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_client] = lambda: AsyncAddressClient(settings)
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        answer = await http.patch(
            "/v1/admin/storage/rustfs/config",
            headers=_as("kim", "admin"),
            json={"bucket": "geo", "access_key": "example-access"},
        )
    assert answer.status_code == 200, answer.text
    [row] = repository.rows
    assert (row["actor_id"], row["payload"]) == ("kim", {"fields": ["access_key", "bucket"]})
