"""발급한 공개 API 키를 실제 PostgreSQL에서 확인한다(opt-in)."""

from __future__ import annotations

import asyncio
import importlib.util
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from kortravelcommon.external_keys.store import KST
from kortravelcommon.public_api_keys import hash_public_api_key
from pydantic import SecretStr
from sqlalchemy import text

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.api.deps import get_client
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.dto.v2 import GeocodeV2Input, GeocodeV2Response
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.public_api_keys import PublicApiKeyRepository
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from sqlalchemy.ext.asyncio import AsyncEngine

ADMIN = {"X-KTG-Actor": "ops-admin", "X-KTG-Roles": "admin,operator"}
VIEWER = {"X-KTG-Actor": "ops-viewer", "X-KTG-Roles": "source_file_viewer"}
PATH = "/v1/admin/public-api-keys"
DEFAULT = "env-vworld-value"
OLD = "issued-before-limits-0001"
OLD_INSERT = text(
    "INSERT INTO ops.public_api_keys (public_api_key_id, key_hash, key_hint, label) "
    "VALUES (gen_random_uuid(), :hash, right(:value, 6), '예전 키')"
)
TABLES = ("public_api_keys", "public_api_keys_counters", "public_api_keys_usage")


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
            vworld_api_key=SecretStr(DEFAULT),
        ),
    )
    engine = make_async_engine(settings_mod.get_settings())
    await require_disposable_database(engine)
    try:
        yield engine
    finally:
        async with engine.begin() as conn:
            for table in TABLES:
                await conn.execute(text(f"DELETE FROM ops.{table}"))
        await engine.dispose()


class _Address(AsyncAddressClient):
    async def geocode(self, query: str | None = None, **_kwargs: Any) -> GeocodeV2Response:
        return GeocodeV2Response(status="OK", input=GeocodeV2Input(query=query))


class _Api:
    """키를 확인하는 앱 하나. 관리 요청은 신뢰 프록시에서, 주소 조회는 밖에서 온다."""

    def __init__(self, engine: AsyncEngine) -> None:
        self.app = create_app()
        self.client = _Address(engine=engine, settings=settings_mod.get_settings())
        self.keys = self.client.public_api_keys
        self.app.state.client = self.client
        self.app.state.public_api_keys = self.keys
        self.app.dependency_overrides[get_client] = lambda: self.client

    async def call(self, method: str, path: str, *, peer: str, **kwargs: Any) -> httpx.Response:
        transport = httpx.ASGITransport(app=self.app, client=(peer, 40000))
        async with httpx.AsyncClient(transport=transport, base_url="http://geo") as http:
            return await http.request(method, path, **kwargs)

    async def admin(self, method: str, path: str = PATH, **kwargs: Any) -> httpx.Response:
        return await self.call(method, path, peer="127.0.0.1", **{"headers": ADMIN, **kwargs})

    async def lookup(self, key: str, *, header: bool) -> int:
        carried = {"headers": {"X-KTG-API-Key": key}} if header else {"params": {"key": key}}
        body = {"query": "서울시청"}
        response = await self.call(
            "POST", "/v2/geocode", peer="198.51.100.7", json=body, **carried
        )
        return response.status_code


async def test_issue_change_revoke_and_usage(engine: AsyncEngine) -> None:
    api = _Api(engine)
    assert await api.keys.refresh()
    # v2 본문 조회는 발급 여부와 관계없이 주소의 키를 거부한다.
    assert await api.lookup(DEFAULT, header=False) == 403
    assert await api.lookup(DEFAULT, header=True) == 200

    body = {"label": "연동 앱", "per_minute": None, "per_day": 2}
    issued = await api.admin("POST", json=body)
    assert issued.status_code == 200 and issued.headers["cache-control"] == "no-store"
    key, item = issued.json()["api_key"], issued.json()["item"]
    assert (item["created_by"], item["sites"], item["per_day"]) == ("ops-admin", [], 2)

    # 첫 키를 발급하면 기본 키는 막힌다. 새 키는 헤더로만 받는다.
    assert await api.lookup(DEFAULT, header=True) == 401
    assert await api.lookup(key, header=False) == 403
    assert [await api.lookup(key, header=True) for _ in range(3)] == [200, 200, 429]

    path = f"{PATH}/{item['id']}"
    changed = await api.admin("PATCH", path, json={"per_day": 3})
    assert changed.status_code == 200 and changed.json()["per_day"] == 3
    assert await api.lookup(key, header=True) == 200

    assert await api.keys.flush()
    listed = (await api.admin("GET", headers=VIEWER)).json()
    assert [(row["today_requests"], row["today_limited"]) for row in listed] == [(3, 1)]
    usage = (await api.admin("GET", f"{path}/usage", headers=VIEWER)).json()
    assert [(r["operation"], r["requests"], r["limited"]) for r in usage] == [
        ("/v2/geocode", 3, 1)
    ]

    other = _Api(engine)  # 다른 프로세스도 다음에 읽을 때 폐기를 안다
    assert await other.keys.refresh()
    assert (await api.admin("DELETE", path)).json()["status"] == "revoked"
    assert await api.lookup(key, header=True) == 401
    assert await other.keys.refresh() and await other.lookup(key, header=True) == 401
    assert (await api.admin("PATCH", path, json={"per_day": 9})).status_code == 409
    assert (await api.admin("DELETE", path)).status_code == 404
    assert (await api.admin("DELETE", f"{PATH}/not-a-uuid")).status_code == 404

    async with engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT action, actor_id, payload_redacted::text FROM ops.audit_events "
                    "WHERE resource_id = :id ORDER BY created_at"
                ),
                {"id": item["id"]},
            )
        ).all()
    assert [(row[0], row[1]) for row in rows] == [
        (f"public_api_key.{action}", "ops-admin") for action in ("create", "update", "revoke")
    ]
    assert '"after": 3' in rows[1][2] and '"before": 2' in rows[1][2]
    everything = issued.text.replace(key, "", 1) + str(rows) + changed.text
    assert key not in everything and hash_public_api_key(key) not in everything


async def test_issue_needs_the_role_and_valid_input(engine: AsyncEngine) -> None:
    api = _Api(engine)
    body = {"label": "연동 앱", "per_minute": 1, "per_day": 1}
    assert (await api.admin("POST", json=body, headers=VIEWER)).status_code == 403
    assert (await api.admin("POST", json=body, headers={})).status_code == 403
    for bad in (
        {"label": "한도 없음"},
        {**body, "scopes": ["ops:read"]},
        {**body, "sites": ["https://map.example/path"]},
        {**body, "expires_at": "2020-01-01T00:00:00+09:00"},
    ):
        assert (await api.admin("POST", json=bad)).status_code == 400
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM ops.public_api_keys")) == 0


async def test_failed_audit_leaves_no_key(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("audit")

    monkeypatch.setattr(PublicApiKeyRepository, "_audit", refuse)
    api = _Api(engine)
    with pytest.raises(RuntimeError):
        await api.admin("POST", json={"label": "연동 앱", "per_minute": 1, "per_day": 1})
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM ops.public_api_keys")) == 0


async def test_old_usage_is_purged(engine: AsyncEngine) -> None:
    today = datetime.now(KST).date()
    async with engine.begin() as conn:
        for days in (0, 90, 91):
            await conn.execute(
                text(
                    "INSERT INTO ops.public_api_keys_usage VALUES "
                    "(gen_random_uuid(), :day, '/v2/geocode', 1, 0)"
                ),
                {"day": today - timedelta(days=days)},
            )
    assert await PublicApiKeyRepository(engine).purge_usage() == 1


def _migration(name: str) -> Any:
    path = Path(__file__).parents[2] / f"alembic/versions/{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def _columns(engine: AsyncEngine) -> list[Any]:
    """표의 열과 제약. migration과 ``init-db``가 같은 것을 만드는지 견준다."""
    async with engine.connect() as conn:
        columns = await conn.execute(
            text(
                "SELECT table_name, column_name, data_type, is_nullable, column_default "
                "FROM information_schema.columns WHERE table_schema = 'ops' "
                "AND table_name = ANY(:tables) ORDER BY 1, 2"
            ),
            {"tables": list(TABLES)},
        )
        checks = await conn.execute(
            text(
                "SELECT conrelid::regclass::text, pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conrelid::regclass::text = ANY(:tables) AND contype IN ('c', 'p', 'u') "
                "ORDER BY 1, 2"
            ),
            {"tables": [f"ops.{table}" for table in TABLES]},
        )
        return [tuple(row) for row in (*columns, *checks)]


async def test_migration_keeps_issued_keys_and_refuses_to_drop_limits(engine: AsyncEngine) -> None:
    migration = _migration("0043_public_api_key_limits")

    async def run(statements: tuple[str, ...]) -> None:
        async with engine.begin() as conn:
            for statement in statements:
                await conn.execute(text(statement))

    created = await _columns(engine)
    await run(migration.DOWNGRADE_SQL)
    try:
        async with engine.begin() as conn:
            await conn.execute(OLD_INSERT, {"hash": hash_public_api_key(OLD), "value": OLD})
    finally:
        await run(migration.UPGRADE_SQL)
    assert await _columns(engine) == created

    api = _Api(engine)
    assert await api.keys.refresh()
    # 이관한 키도 헤더로만 쓸 수 있고 기본 키를 대체한다.
    assert await api.lookup(OLD, header=False) == 403
    assert await api.lookup(OLD, header=True) == 200
    assert await api.lookup(DEFAULT, header=True) == 401

    # 제한이 있는 키를 옛 이미지가 제한 없이 받지 않게 멈춘다.
    row = (await api.admin("GET")).json()[0]
    assert (await api.admin("PATCH", f"{PATH}/{row['id']}", json={"per_day": 9})).status_code == 200
    with pytest.raises(Exception, match="먼저 폐기"):
        await run(migration.DOWNGRADE_SQL)
    assert await _columns(engine) == created


async def _schema(engine: AsyncEngine) -> tuple[str, list[tuple[str, str]]]:
    async with engine.connect() as conn:
        version = await conn.scalar(text("SELECT version_num FROM alembic_version"))
        columns = await conn.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'ops' ORDER BY 1, 2"
            )
        )
        return str(version), [(row[0], row[1]) for row in columns]


@pytest.mark.parametrize("table", ["collection_run_load", "public_api_keys", "provider_keys"])
async def test_downgrade_gives_up_on_a_busy_table_and_changes_nothing(
    engine: AsyncEngine, table: str
) -> None:
    """표를 읽는 중이면(백업 등) 5초만 기다리고, 앞에서 내린 것까지 모두 되돌린다."""
    before = await _schema(engine)
    async with engine.begin() as reader:
        await reader.execute(text(f"LOCK TABLE ops.{table} IN ACCESS SHARE MODE"))
        result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-m", "alembic", "downgrade", "0041_provider_keys"],
            env={**os.environ, "KTG_PG_DSN": os.environ["KTG_TEST_PG_DSN"]},
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    assert result.returncode != 0
    assert "LockNotAvailable" in result.stderr
    assert await _schema(engine) == before


async def test_explain_never_writes(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(OLD_INSERT, {"hash": "0" * 64, "value": OLD})
        await conn.execute(text("CREATE SEQUENCE ktg_test_probe_seq"))
        await conn.execute(
            text(
                "CREATE FUNCTION ktg_test_wipe_keys() RETURNS void LANGUAGE sql VOLATILE "
                "AS 'DELETE FROM ops.public_api_keys'"
            )
        )
    api = _Api(engine)
    try:
        await _explain_refuses_writes(api)
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("DROP FUNCTION ktg_test_wipe_keys()"))
            await conn.execute(text("DROP SEQUENCE ktg_test_probe_seq"))
    async with engine.connect() as conn:
        labels = await conn.scalars(text("SELECT label FROM ops.public_api_keys"))
        assert labels.all() == ["예전 키"]


async def _explain_refuses_writes(api: _Api) -> None:
    for sql in (
        "WITH gone AS (DELETE FROM ops.public_api_keys RETURNING 1) SELECT * FROM gone",
        "WITH new AS (UPDATE ops.public_api_keys SET label = '' RETURNING 1) SELECT * FROM new",
        # 함수 안에서 쓰는 것도 막는다.
        "SELECT ktg_test_wipe_keys()",
        "SELECT nextval('ktg_test_probe_seq')",
        "SELECT set_config('transaction_read_only', 'off', true), ktg_test_wipe_keys()",
    ):
        body = {"sql": sql, "analyze": True}
        answer = await api.admin("POST", "/v1/admin/explain", json=body)
        assert answer.status_code >= 400, (sql, answer.text)
    body = {"sql": "SELECT * FROM ops.public_api_keys", "analyze": True}
    assert (await api.admin("POST", "/v1/admin/explain", json=body)).status_code == 200
