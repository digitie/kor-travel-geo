"""관리 API로 저장한 외부 API 키를 실제 PostgreSQL에서 확인한다(opt-in)."""

from __future__ import annotations

import asyncio
import importlib.util
import logging
import os
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from kortravelcommon.secrets import SecretCipher
from kortravelcommon.testing.provider_keys import (
    LEGACY_KEY,
    LEGACY_PLAIN,
    LEGACY_SEALED,
    PROVIDER_KEY_CASES,
    run_provider_key_case,
)
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.provider_keys import PROVIDER_KEYS, make_provider_keys
from kortravelgeo.infra.sql import SCHEMA_SQL
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from sqlalchemy.ext.asyncio import AsyncEngine

ADMIN = {"X-KTG-Actor": "ops-admin", "X-KTG-Roles": "destructive_admin"}
VIEWER = {"X-KTG-Actor": "ops-viewer", "X-KTG-Roles": "source_file_viewer"}
KEY = "-__-AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw="
VALUE = "example-vworld-value"
NAMES = [key.name for key in PROVIDER_KEYS]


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
    other._provider_key_store()._due_at = float("-inf")
    await other._refresh_provider_keys()
    assert other._external.settings.vworld_api_key.get_secret_value() == VALUE

    replaced = await http.patch(
        path, headers=ADMIN, json={"provider_keys": {"vworld_api_key": "example-second-key2"}}
    )
    assert _vworld(replaced)["status"]["hint"] == "key2"
    cleared = await http.patch(
        path, headers=ADMIN, json={"provider_keys": {"vworld_api_key": None}}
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


async def test_failed_write_logs_no_ciphertext(
    engine: AsyncEngine, http: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    async with engine.begin() as conn:
        await conn.execute(
            text("ALTER TABLE ops.provider_keys ADD CONSTRAINT refuse CHECK (key = '') NOT VALID")
        )
    try:
        failed = await http.patch(
            "/v1/admin/settings", headers=ADMIN, json={"provider_keys": {"vworld_api_key": VALUE}}
        )
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("ALTER TABLE ops.provider_keys DROP CONSTRAINT refuse"))
    assert failed.status_code == 503
    assert "gAAAAA" not in failed.text + caplog.text and VALUE not in failed.text + caplog.text


@pytest.mark.parametrize("case", PROVIDER_KEY_CASES, ids=lambda case: case.__name__)
def test_common_contract(case: Any) -> None:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    url = Settings(_env_file=None, pg_dsn=dsn).pg_dsn

    def make(encryption_key: str | None, environment: Any) -> Any:
        return make_provider_keys(
            create_async_engine(url),
            SimpleNamespace(**{**dict.fromkeys(NAMES), **environment}),
            SecretCipher.from_value(encryption_key, required=False),
        )

    async def audits() -> int:
        engine = create_async_engine(url)
        await require_disposable_database(engine)
        try:
            async with engine.connect() as conn:
                return int(await conn.scalar(text(
                    "SELECT count(*) FROM ops.audit_events WHERE action = 'provider_key.update'"
                )))
        finally:
            await engine.dispose()

    asyncio.run(audits())
    run_provider_key_case(
        case, make, names=("vworld_api_key", "juso_api_key"), audit_count=audits
    )


async def test_older_table_keeps_its_ciphertext(engine: AsyncEngine) -> None:
    """0041의 표에 저장한 암호문을 0042 뒤에도 읽고, 내려도 남는다."""
    migration = _migration("0042_provider_keys_common")
    old = _migration("0041_provider_keys")

    async def run(statements: Any) -> None:
        async with engine.begin() as conn:
            for statement in statements:
                await conn.execute(text(statement))

    await run(migration.DOWNGRADE_SQL)
    before = await _shape(engine)
    await run(("ALTER TABLE ops.provider_keys RENAME TO provider_keys_new", old.TABLE_SQL))
    assert await _shape(engine) == before
    await run((
        "DROP TABLE ops.provider_keys_new",
        "INSERT INTO ops.provider_keys (name, ciphertext, hint, updated_by) "
        f"VALUES ('vworld_api_key', '{LEGACY_SEALED}', '0001', repeat('x', 300))",
        *migration.UPGRADE_SQL,
    ))
    cipher = SecretCipher.from_value(LEGACY_KEY, required=True)
    keys = make_provider_keys(engine, settings_mod.get_settings(), cipher)
    assert await keys.get("vworld_api_key") == LEGACY_PLAIN
    await run(migration.DOWNGRADE_SQL)
    assert await _shape(engine) == before and await _stored(engine) == LEGACY_SEALED
    await run(migration.UPGRADE_SQL)
    after = await _shape(engine)
    # 새 DB를 만드는 SQL도 같은 표를 만든다.
    ddl = SCHEMA_SQL[SCHEMA_SQL.index("CREATE TABLE IF NOT EXISTS ops.provider_keys"):]
    await run(("DROP TABLE ops.provider_keys", ddl[: ddl.index(");\n") + 1]))
    assert await _shape(engine) == after


def _migration(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, Path(f"alembic/versions/{name}.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def _shape(engine: AsyncEngine) -> tuple[Any, ...]:
    async with engine.connect() as conn:
        columns = await conn.execute(text(
            "SELECT column_name, data_type, character_maximum_length, is_nullable, column_default "
            "FROM information_schema.columns "
            "WHERE table_schema = 'ops' AND table_name = 'provider_keys' ORDER BY ordinal_position"
        ))
        checks = await conn.scalars(text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'ops.provider_keys'::regclass AND contype IN ('c', 'p') ORDER BY 1"
        ))
        return tuple(columns.all()), tuple(checks.all())
