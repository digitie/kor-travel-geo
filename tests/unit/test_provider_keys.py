"""관리 화면에서 저장한 외부 API 키의 우선순위·실패 규칙·적용 시점(AC-16)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from kortravelcommon.secrets import SecretCipher, SecretDecryptError, SecretKeyInvalid
from pydantic import SecretStr

from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.core.normalize import parse_address
from kortravelgeo.dto.admin import ProviderKeySettingsUpdate, RustfsStorageConfigPatch
from kortravelgeo.dto.geocode import GeocodeInput
from kortravelgeo.exceptions import ConfigError, InvalidInputError, KorTravelGeoError
from kortravelgeo.infra import provider_keys, rustfs
from kortravelgeo.infra.external_api import ExternalGeocodeClient
from kortravelgeo.infra.geocode_repo import GeocodeRepository
from kortravelgeo.infra.provider_keys import ProviderKeyStore, normalize_update
from kortravelgeo.settings import Settings

# kor-travel-common admin-console 표준의 고정 시험 값. cryptography 50.0.2로 만든 암호문이다.
KEYS = [
    "+//+AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw=",
    "-__-AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw=",
]
SEALED = (
    "gAAAAABlU_EAAAAAAAAAAAAAAAAAAAAAAJ-gndoNssKi0oV0NUH9ayzMxWcU3a8zARZzIOEQ6vcQ"
    "gKcaQJyReJWne6m4ErZUPGmvpfAe-lbVY68siTRk74o="
)
PLAIN = "시험용-provider-키"
KEY = KEYS[1]
OTHER_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
ENGINE: Any = object()


def _settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {"cache_enabled": False, "credential_encryption_key": SecretStr(KEY)}
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _row(name: str, value: str, key: str = KEY) -> provider_keys._Row:
    token = SecretCipher.from_value(key, required=True).encrypt(value)
    return provider_keys._Row(name, token, value[-4:], datetime.now(UTC), "tester")


def _plain(secret: SecretStr | None) -> str | None:
    return None if secret is None else secret.get_secret_value()


@pytest.mark.asyncio
@pytest.mark.parametrize("key", KEYS)
async def test_ciphertext_from_an_older_cryptography_is_readable(
    key: str, stored_provider_keys: dict[str, Any]
) -> None:
    stored_provider_keys["vworld_api_key"] = provider_keys._Row(
        "vworld_api_key", SEALED, None, datetime.now(UTC), None
    )
    store = ProviderKeyStore(_settings(credential_encryption_key=SecretStr(key)))
    await store.refresh(ENGINE)
    assert _plain(store.effective.vworld_api_key) == PLAIN


@pytest.mark.asyncio
async def test_stored_value_wins_and_removal_returns_to_the_environment(
    stored_provider_keys: dict[str, Any],
) -> None:
    now = [0.0]
    store = ProviderKeyStore(
        _settings(vworld_api_key=SecretStr("env-vworld"), juso_api_key=SecretStr("  ")),
        clock=lambda: now[0],
    )
    # 아직 DB를 읽지 않았으면 저장한 값이 있는지 모르므로 환경 변수도 쓰지 않는다.
    assert store.effective.vworld_api_key is None
    await store.refresh(ENGINE)
    assert _plain(store.effective.vworld_api_key) == "env-vworld"
    assert store.effective.juso_api_key is None  # 빈 환경 변수는 설정하지 않은 것이다

    stored_provider_keys["vworld_api_key"] = _row("vworld_api_key", "stored-vworld")
    now[0] = provider_keys.REFRESH_TTL_SECONDS - 0.1
    await store.refresh(ENGINE)
    assert _plain(store.effective.vworld_api_key) == "env-vworld"
    now[0] = provider_keys.REFRESH_TTL_SECONDS
    await store.refresh(ENGINE)
    assert _plain(store.effective.vworld_api_key) == "stored-vworld"

    stored_provider_keys.clear()
    now[0] *= 2
    await store.refresh(ENGINE)
    assert _plain(store.effective.vworld_api_key) == "env-vworld"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("key", "error"), [(None, "SECRET_KEY_MISSING"), (OTHER_KEY, "SECRET_DECRYPT_FAILED")]
)
async def test_unreadable_value_never_falls_back_to_the_environment(
    key: str | None,
    error: str,
    stored_provider_keys: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    stored_provider_keys["juso_coord_api_key"] = _row("juso_coord_api_key", "stored-coord")
    store = ProviderKeyStore(
        _settings(
            credential_encryption_key=None if key is None else SecretStr(key),
            vworld_api_key=SecretStr("env-vworld"),
            juso_api_key=SecretStr("env-juso-key"),
            juso_coord_api_key=SecretStr("env-coord-key"),
        )
    )
    with caplog.at_level(logging.DEBUG):
        shown = await store.describe(ENGINE)
    assert store.effective.juso_coord_api_key is None
    assert store.effective.juso_api_key is None  # 좌표 키를 검색 키로 몰래 대신하지 않는다
    assert _plain(store.effective.vworld_api_key) == "env-vworld"
    status = {item.key: item for item in shown.provider_keys}["juso_coord_api_key"]
    assert (status.source, status.status.configured, status.status.error) == ("db", True, error)
    assert shown.writable is (key is not None)
    assert f"juso_coord_api_key={error}" in caplog.text
    for text in (caplog.text, shown.model_dump_json()):
        assert "stored-coord" not in text and "env-" not in text and "gAAAAA" not in text


@pytest.mark.asyncio
async def test_database_failure_keeps_the_last_value_but_never_guesses(
    monkeypatch: pytest.MonkeyPatch, stored_provider_keys: dict[str, Any]
) -> None:
    now = [0.0]
    calls = 0
    broken = True

    async def load(_engine: object) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        if broken:
            raise RuntimeError("postgresql://user:pw@host/db")
        return {"vworld_api_key": _row("vworld_api_key", "stored-vworld")}

    monkeypatch.setattr(provider_keys, "load_rows", load)
    settings = _settings(vworld_api_key=SecretStr("env-vworld"))
    store = ProviderKeyStore(settings, clock=lambda: now[0])
    await store.refresh(ENGINE)
    assert store.effective.vworld_api_key is None and "vworld_api_key" in store.withheld
    with pytest.raises(ConfigError, match="읽을 수 없습니다"):
        store.require("epost_api_key")

    broken = False
    await store.refresh(ENGINE)  # 한 번도 읽지 못했으면 바로 다시 읽는다
    assert _plain(store.effective.vworld_api_key) == "stored-vworld" and calls == 2

    broken = True
    now[0] = provider_keys.REFRESH_TTL_SECONDS
    await store.refresh(ENGINE)
    await store.refresh(ENGINE)
    assert _plain(store.effective.vworld_api_key) == "stored-vworld"
    assert calls == 3  # 실패한 뒤에도 TTL 동안은 다시 묻지 않는다


@pytest.mark.asyncio
async def test_concurrent_requests_share_one_read(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    async def load(_engine: object) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return {}

    monkeypatch.setattr(provider_keys, "load_rows", load)
    store = ProviderKeyStore(_settings())
    await asyncio.gather(*(store.refresh(ENGINE) for _ in range(20)))
    assert calls == 1


def test_blank_encryption_key_is_missing_and_malformed_key_stops_startup() -> None:
    assert ProviderKeyStore(_settings(credential_encryption_key=SecretStr(" ")))._cipher is None
    with pytest.raises(SecretKeyInvalid) as caught:
        AsyncAddressClient(
            engine=ENGINE, settings=_settings(credential_encryption_key=SecretStr("not-a-key"))
        )
    assert "not-a-key" not in str(caught.value)


@pytest.mark.parametrize(
    ("values", "clear"),
    [
        ({"sekret-as-name": "x" * 12}, ()),
        ({}, ("sekret-as-name",)),
        ({"vworld_api_key": "sekret with space"}, ()),
        ({"vworld_api_key": "sekret"}, ()),
        ({"vworld_api_key": "sekret-한글키값"}, ()),
        ({"vworld_api_key": "sekret-value"}, ("vworld_api_key",)),
    ],
)
def test_rejected_update_does_not_echo_the_input(
    values: dict[str, str], clear: tuple[str, ...]
) -> None:
    with pytest.raises(InvalidInputError) as caught:
        normalize_update({name: SecretStr(value) for name, value in values.items()}, clear)
    assert "sekret" not in f"{caught.value} {caught.value.hint}"


def test_blank_value_keeps_the_stored_key() -> None:
    values = {"vworld_api_key": SecretStr(" "), "juso_api_key": None, "epost_api_key": SecretStr(
        " trimmed-key "
    )}
    assert normalize_update(values, ()) == ({"epost_api_key": "trimmed-key"}, ())


@pytest.mark.asyncio
async def test_saving_without_an_encryption_key_is_503() -> None:
    client = AsyncAddressClient(
        engine=ENGINE, settings=_settings(credential_encryption_key=None)
    )
    with pytest.raises(KorTravelGeoError) as caught:
        await client.update_provider_keys(
            ProviderKeySettingsUpdate(provider_keys={"vworld_api_key": SecretStr("new-vworld")}),
            actor="tester",
            audit={},
        )
    assert (caught.value.code, caught.value.http_status) == ("SECRET_KEY_MISSING", 503)


def _external(client: AsyncAddressClient, handler: Any) -> None:
    client._external = ExternalGeocodeClient(
        client.settings, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )
    client._former_sido_lookup._client = client._external


@pytest.mark.asyncio
async def test_api_fallback_uses_a_key_saved_while_running(
    monkeypatch: pytest.MonkeyPatch, stored_provider_keys: dict[str, Any]
) -> None:
    async def one(_self: object, _parts: object) -> str:
        return "one"

    monkeypatch.setattr(GeocodeRepository, "count_named_areas", one)
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.params["key"])
        return httpx.Response(200, json={"response": {"status": "NOT_FOUND"}})

    client = AsyncAddressClient(engine=ENGINE, settings=_settings())
    _external(client, handler)
    inp = GeocodeInput(address="서울특별시 중구 세종대로 110")
    with pytest.raises(ConfigError, match="no provider API key"):
        await client._ask_external(inp)

    stored_provider_keys["vworld_api_key"] = _row("vworld_api_key", "stored-vworld")
    client._provider_keys._checked_at = float("-inf")
    assert await client._ask_external(inp) is None
    assert sent == ["stored-vworld"]
    # 공개 API 기본 키와 다른 설정은 환경 변수 그대로다.
    assert client.settings.vworld_api_key is None

    stored_provider_keys["vworld_api_key"] = _row("vworld_api_key", "stored-vworld", OTHER_KEY)
    client._provider_keys._checked_at = float("-inf")
    with pytest.raises(ConfigError, match="읽을 수 없습니다"):
        await client._ask_external(inp)


@pytest.mark.asyncio
async def test_changed_vworld_key_forgets_the_old_keys_state(
    stored_provider_keys: dict[str, Any],
) -> None:
    asked = asyncio.Event()
    release = asyncio.Event()

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["key"] == "old-vworld-key":
            asked.set()
            await release.wait()
            return httpx.Response(200, json={"response": {
                "status": "ERROR", "error": {"code": "INVALID_KEY", "text": "x"}}})
        return httpx.Response(200, json={"response": {"status": "NOT_FOUND"}})

    client = AsyncAddressClient(
        engine=ENGINE, settings=_settings(vworld_api_key=SecretStr("old-vworld-key"))
    )
    _external(client, handler)
    inp = GeocodeInput(address="서울특별시 중구 세종대로 110")
    parts = parse_address(inp.address)

    async def lookup() -> tuple[str, str | None]:
        await client._refresh_provider_keys()
        answer = await client._former_sido_lookup.lookup(inp, parts, inp.address)
        return answer.lookup.status, answer.lookup.reason

    late = asyncio.create_task(lookup())
    await asked.wait()
    stored_provider_keys["vworld_api_key"] = _row("vworld_api_key", "new-vworld-key")
    client._provider_keys._checked_at = float("-inf")
    assert await lookup() == ("not_found", None)
    release.set()
    assert await late == ("unavailable", "provider_error")
    # 옛 키의 늦은 거절이 새 키를 막지 않는다.
    assert client._former_sido_lookup._state.blocked is None

    stored_provider_keys["vworld_api_key"] = _row("vworld_api_key", "third-key", OTHER_KEY)
    client._provider_keys._checked_at = float("-inf")
    assert await lookup() == ("unavailable", "provider_error")


def test_migration_matches_fresh_init_schema() -> None:
    from kortravelgeo.infra.sql import SCHEMA_SQL

    spec = importlib.util.spec_from_file_location(
        "provider_keys_0041", Path("alembic/versions/0041_provider_keys.py")
    )
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    executed: list[str] = []
    migration.op = SimpleNamespace(execute=executed.append)
    migration.upgrade()
    ddl = executed[-1]
    assert ddl in SCHEMA_SQL
    assert ddl in Path("sql/ddl/001_schema.sql").read_text(encoding="utf-8")
    executed.clear()
    migration.downgrade()
    assert executed[-1] == "DROP TABLE IF EXISTS ops.provider_keys"


# --- RustFS 비밀 키 -------------------------------------------------------


def _rustfs_settings(tmp_path: Path, **overrides: Any) -> Settings:
    return _settings(
        rustfs_enabled=True,
        rustfs_config_path=tmp_path / "rustfs.json",
        rustfs_access_key=SecretStr("env-access"),
        rustfs_secret_key=SecretStr("env-secret-value"),
        **overrides,
    )


def test_rustfs_secret_key_is_stored_encrypted(tmp_path: Path) -> None:
    settings = _rustfs_settings(tmp_path)
    shown = rustfs.save_rustfs_config(
        settings, RustfsStorageConfigPatch(secret_key="saved-secret-value")
    )
    text = settings.rustfs_config_path.read_text(encoding="utf-8")
    assert "saved-secret-value" not in text and "gAAAAA" in text
    assert "saved-secret-value" not in shown.model_dump_json()
    assert shown.secret_key.hint == "alue"
    assert rustfs.load_rustfs_config(settings).secret_key == "saved-secret-value"
    rustfs.save_rustfs_config(settings, RustfsStorageConfigPatch(bucket="other"))
    assert rustfs.load_rustfs_config(settings).secret_key == "saved-secret-value"
    assert [path.name for path in tmp_path.iterdir()] == ["rustfs.json"]


def test_rustfs_file_value_is_sealed_on_the_next_save(tmp_path: Path) -> None:
    settings = _rustfs_settings(tmp_path)
    settings.rustfs_config_path.write_text(json.dumps({"secret_key": "file-secret-value"}))
    assert rustfs.load_rustfs_config(settings).secret_key == "file-secret-value"
    rustfs.save_rustfs_config(settings, RustfsStorageConfigPatch(bucket="other"))
    assert "file-secret-value" not in settings.rustfs_config_path.read_text()
    assert rustfs.load_rustfs_config(settings).secret_key == "file-secret-value"


def test_rustfs_without_an_encryption_key_rejects_only_the_secret(tmp_path: Path) -> None:
    settings = _rustfs_settings(tmp_path, credential_encryption_key=None)
    with pytest.raises(KorTravelGeoError) as caught:
        rustfs.save_rustfs_config(
            settings, RustfsStorageConfigPatch(bucket="other", secret_key="saved-secret-value")
        )
    assert (caught.value.code, caught.value.http_status) == ("SECRET_KEY_MISSING", 503)
    assert not settings.rustfs_config_path.exists()
    assert rustfs.save_rustfs_config(settings, RustfsStorageConfigPatch(bucket="other")).bucket == (
        "other"
    )


def test_unreadable_rustfs_secret_does_not_use_the_environment(tmp_path: Path) -> None:
    rustfs.save_rustfs_config(
        _rustfs_settings(tmp_path), RustfsStorageConfigPatch(secret_key="saved-secret-value")
    )
    settings = _rustfs_settings(tmp_path, credential_encryption_key=SecretStr(OTHER_KEY))
    config = rustfs.load_rustfs_config(settings)
    assert config.secret_key is None and not config.credentials_configured
    assert rustfs.describe_rustfs_config(config).secret_key.error == "SECRET_DECRYPT_FAILED"
    with pytest.raises(ConfigError, match="읽을 수 없습니다"):
        rustfs.require_enabled_rustfs(settings)


def test_rustfs_secret_rotation(tmp_path: Path) -> None:
    rustfs.save_rustfs_config(
        _rustfs_settings(tmp_path), RustfsStorageConfigPatch(secret_key="saved-secret-value")
    )
    both = SecretCipher.from_value(f"{OTHER_KEY},{KEY}", required=True)
    settings = _rustfs_settings(tmp_path, credential_encryption_key=SecretStr(OTHER_KEY))
    payload, count = rustfs.rotated_rustfs_config(settings, both)
    assert count == 1
    rustfs.write_rustfs_config(settings, payload)
    assert rustfs.load_rustfs_config(settings).secret_key == "saved-secret-value"
    with pytest.raises(SecretDecryptError):
        rustfs.rotated_rustfs_config(settings, SecretCipher.from_value(KEY, required=True))
