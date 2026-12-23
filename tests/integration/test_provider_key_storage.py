"""관리 API로 저장한 외부 API 키를 실제 PostgreSQL에서 확인한다(opt-in)."""

from __future__ import annotations

import asyncio
import logging
import os
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from kortravelcommon.secrets import SecretCipher, SecretDecryptError
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.provider_keys import rotate_provider_keys
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from sqlalchemy.ext.asyncio import AsyncEngine

ADMIN = {"X-KTG-Actor": "ops-admin", "X-KTG-Roles": "destructive_admin"}
VIEWER = {"X-KTG-Actor": "ops-viewer", "X-KTG-Roles": "source_file_viewer"}
KEY = "-__-AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw="
NEW_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
VALUE = "example-vworld-value"


@pytest.fixture
async def engine(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncEngine]:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    monkeypatch.setattr(
        settings_mod,
        "_settings",
        Settings(
            _env_file=None,
            pg_dsn=dsn,
            geoip_gate_mode="off",
            admin_trusted_proxy_cidrs="127.0.0.1/32",
            credential_encryption_key=SecretStr(KEY),
            vworld_api_key=SecretStr("env-vworld-value"),
        ),
    )
    engine = make_async_engine(settings_mod.get_settings())
    await require_disposable_database(engine)
    try:
        yield engine
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM ops.provider_keys"))
        await engine.dispose()


@pytest.fixture
async def http(engine: AsyncEngine) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()
    app.state.client = AsyncAddressClient(engine=engine, settings=settings_mod.get_settings())
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
    async with httpx.AsyncClient(transport=transport, base_url="http://geo") as client:
        yield client


def _vworld(response: httpx.Response) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    return next(i for i in response.json()["provider_keys"] if i["key"] == "vworld_api_key")


async def _stored(engine: AsyncEngine) -> str | None:
    async with engine.connect() as conn:
        return await conn.scalar(text("SELECT ciphertext FROM ops.provider_keys"))


async def test_save_use_replace_and_clear(
    engine: AsyncEngine, http: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    path = "/v1/admin/settings"
    before = _vworld(await http.get(path, headers=VIEWER))
    assert before["source"] == "env" and before["status"]["hint"] == "alue"

    # 다른 프로세스도 다음 확인 때 새 값을 쓴다.
    other = AsyncAddressClient(engine=engine, settings=settings_mod.get_settings())
    await other._refresh_provider_keys()
    assert other._external.settings.vworld_api_key.get_secret_value() == "env-vworld-value"

    saved = await http.patch(path, headers=ADMIN, json={"provider_keys": {"vworld_api_key": VALUE}})
    shown = _vworld(saved)
    assert (shown["source"], shown["updated_by"]) == ("db", "ops-admin")
    token = await _stored(engine)
    assert token is not None and token.startswith("gAAAAA") and VALUE not in token
    other._provider_keys._checked_at = float("-inf")
    await other._refresh_provider_keys()
    assert other._external.settings.vworld_api_key.get_secret_value() == VALUE

    replaced = await http.patch(
        path, headers=ADMIN, json={"provider_keys": {"vworld_api_key": "example-second-key2"}}
    )
    assert _vworld(replaced)["status"]["hint"] == "key2"
    cleared = await http.patch(
        path, headers=ADMIN, json={"clear_provider_keys": ["vworld_api_key"]}
    )
    assert _vworld(cleared)["source"] == "env" and await _stored(engine) is None

    async with engine.connect() as conn:
        payloads = (
            await conn.scalars(
                text(
                    "SELECT payload_redacted::text FROM ops.audit_events "
                    "WHERE action = 'provider_key.update' ORDER BY created_at DESC LIMIT 3"
                )
            )
        ).all()
    assert len(payloads) == 3 and all("vworld_api_key" in item for item in payloads)
    everything = " ".join([saved.text, replaced.text, cleared.text, caplog.text, *payloads])
    for secret in (VALUE, "example-second-key2", "env-vworld-value", token):
        assert secret not in everything


async def test_writes_need_the_admin_role_and_valid_input(
    engine: AsyncEngine, http: httpx.AsyncClient
) -> None:
    path = "/v1/admin/settings"
    body = {"provider_keys": {"vworld_api_key": VALUE}}
    assert (await http.patch(path, json=body)).status_code == 403
    assert (await http.patch(path, headers=VIEWER, json=body)).status_code == 403
    assert (await http.get(path)).status_code == 403
    for bad in (
        {"provider_keys": {"vworld_api_key": "sekret has space"}},
        {"provider_keys": {"sekret-name": VALUE}},
        {"provider_keys": {"vworld_api_key": ["sekret-list"]}},
    ):
        rejected = await http.patch(path, headers=ADMIN, json=bad)
        assert rejected.status_code in (400, 422) and "sekret" not in rejected.text
    assert await _stored(engine) is None


async def test_rotation_is_all_or_nothing(engine: AsyncEngine, http: httpx.AsyncClient) -> None:
    keys = {"vworld_api_key": VALUE, "epost_api_key": "example-epost-value"}
    await http.patch("/v1/admin/settings", headers=ADMIN, json={"provider_keys": keys})
    both = SecretCipher.from_value(f"{NEW_KEY},{KEY}", required=True)
    assert await rotate_provider_keys(engine, both) == 2
    new = settings_mod.get_settings().model_copy(
        update={"credential_encryption_key": SecretStr(NEW_KEY)}
    )
    client = AsyncAddressClient(engine=engine, settings=new)
    assert (await client.epost_settings()).epost_api_key.get_secret_value() == keys["epost_api_key"]

    async with engine.begin() as conn:
        await conn.execute(
            text("UPDATE ops.provider_keys SET ciphertext = :c WHERE name = 'vworld_api_key'"),
            {"c": SecretCipher.from_value(KEY, required=True).encrypt(VALUE)},
        )
    with pytest.raises(SecretDecryptError):
        await rotate_provider_keys(engine, SecretCipher.from_value(NEW_KEY, required=True))
    assert (await client.epost_settings()).epost_api_key is not None


async def test_table_refuses_plain_text(engine: AsyncEngine) -> None:
    with pytest.raises(IntegrityError):
        async with engine.begin() as conn:
            await conn.execute(
                text("INSERT INTO ops.provider_keys (name, ciphertext) VALUES ('x', 'plain')")
            )


async def test_failed_save_leaves_nothing(
    engine: AsyncEngine, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kortravelgeo.infra.admin_repo import AdminRepository

    async def broken(*_args: Any, **_kwargs: Any) -> None:
        raise asyncio.CancelledError

    monkeypatch.setattr(AdminRepository, "record_audit_event", broken)
    client = AsyncAddressClient(engine=engine, settings=settings_mod.get_settings())
    with pytest.raises(asyncio.CancelledError):
        await client._provider_keys.update(
            engine, writes={"vworld_api_key": VALUE}, clear=(), actor="x", audit={}
        )
    assert await _stored(engine) is None


@pytest.mark.parametrize("command", ["save_and_clear", "rotate"])
async def test_rows_are_locked_in_name_order(
    engine: AsyncEngine, http: httpx.AsyncClient, command: str
) -> None:
    """앞 이름의 행을 기다리는 동안 뒤 이름의 행을 잡지 않아, 엇갈려도 교착하지 않는다."""
    first, last = "epost_api_key", "vworld_api_key"
    # 뒤 이름을 먼저 넣어 표에 놓인 순서와 이름 순서를 다르게 한다.
    for name in (last, first):
        body = {"provider_keys": {name: VALUE}}
        await http.patch("/v1/admin/settings", headers=ADMIN, json=body)
    lock = text("SELECT 1 FROM ops.provider_keys WHERE name = :name FOR UPDATE NOWAIT")
    waiting = text(
        "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
        "AND wait_event_type = 'Lock' AND query LIKE '%ops.provider_keys%'"
    )
    if command == "rotate":
        work = rotate_provider_keys(engine, SecretCipher.from_value(KEY, required=True))
    else:
        store = AsyncAddressClient(engine=engine, settings=settings_mod.get_settings())
        work = store._provider_keys.update(
            engine, writes={last: VALUE}, clear=(first,), actor="x", audit={}
        )
    async with engine.connect() as holder, engine.connect() as probe:
        await holder.execute(lock, {"name": first})
        task = asyncio.create_task(work)
        async with asyncio.timeout(10):
            while not await probe.scalar(waiting):
                await probe.rollback()
                await asyncio.sleep(0.02)
        await probe.rollback()
        await probe.execute(lock, {"name": last})
        await probe.rollback()
        await holder.rollback()
        await asyncio.wait_for(task, 10)


async def test_failed_write_logs_no_ciphertext(
    engine: AsyncEngine, http: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    async with engine.begin() as conn:
        await conn.execute(
            text("ALTER TABLE ops.provider_keys ADD CONSTRAINT refuse CHECK (name = '') NOT VALID")
        )
    try:
        failed = await http.patch(
            "/v1/admin/settings", headers=ADMIN, json={"provider_keys": {"vworld_api_key": VALUE}}
        )
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("ALTER TABLE ops.provider_keys DROP CONSTRAINT refuse"))
    assert failed.status_code == 500
    assert "gAAAAA" not in failed.text + caplog.text and VALUE not in failed.text + caplog.text
