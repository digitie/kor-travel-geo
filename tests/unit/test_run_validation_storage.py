"""원천 검사가 저장소를 쓰지 못할 때 까닭을 남기는지 본다."""

from __future__ import annotations

from typing import TYPE_CHECKING

import httpx
import pytest

from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.infra.rustfs import (
    RustfsBucketMissingError,
    RustfsClient,
    RustfsResponseError,
    load_rustfs_config,
)
from kortravelgeo.settings import Settings

if TYPE_CHECKING:
    from pathlib import Path

_KEYS = {"rustfs_access_key": "fixture-access", "rustfs_secret_key": "fixture-secret"}


@pytest.mark.parametrize(
    ("values", "stored", "reason"),
    [
        ({"rustfs_enabled": False}, None, "disabled"),
        ({"rustfs_enabled": True}, None, "credentials_missing"),
        (
            {"rustfs_enabled": True, **_KEYS},
            '{"secret_key_ciphertext": "broken"}',
            "credentials_unreadable",
        ),
        ({"rustfs_enabled": True, **_KEYS}, "{", "invalid_config"),
        (
            {"rustfs_enabled": True, "rustfs_endpoint_url": "ftp://storage", **_KEYS},
            None,
            "invalid_config",
        ),
        ({"rustfs_enabled": True, **_KEYS}, None, None),
    ],
)
def test_verifier_or_the_reason_it_is_missing(
    tmp_path: Path, values: dict[str, object], stored: str | None, reason: str | None
) -> None:
    path = tmp_path / "rustfs.json"
    if stored is not None:
        path.write_text(stored, encoding="utf-8")
    client = AsyncAddressClient.__new__(AsyncAddressClient)
    client.settings = Settings(_env_file=None, rustfs_config_path=path, **values)  # type: ignore[arg-type]

    verifier, unverified = client._build_run_validation_verifier()

    assert (verifier is None) is (reason is not None)
    assert (unverified.reason if unverified else None) == reason


@pytest.mark.parametrize(
    ("status", "error"),
    [(404, RustfsBucketMissingError), (403, RustfsResponseError), (503, RustfsResponseError)],
)
async def test_missing_bucket_is_not_taken_for_missing_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int, error: type[Exception]
) -> None:
    async def answer(method: str, *_args: object) -> httpx.Response:
        assert method == "HEAD"
        return httpx.Response(status)

    monkeypatch.setattr("kortravelgeo.infra.rustfs._httpx_send", answer)
    client = AsyncAddressClient.__new__(AsyncAddressClient)
    client.settings = Settings(  # type: ignore[arg-type]
        _env_file=None, rustfs_config_path=tmp_path / "none", rustfs_enabled=True, **_KEYS
    )
    verifier, _ = client._build_run_validation_verifier()
    assert verifier is not None

    with pytest.raises(error) as caught:
        await verifier("group", "locsum_full")
    assert type(caught.value) is error


async def test_object_errors_keep_their_own_type(tmp_path: Path) -> None:
    async def answer(*_args: object) -> httpx.Response:
        return httpx.Response(503)

    settings = Settings(  # type: ignore[arg-type]
        _env_file=None, rustfs_config_path=tmp_path / "none", rustfs_enabled=True, **_KEYS
    )
    client = RustfsClient(load_rustfs_config(settings), sender=answer)
    with pytest.raises(RustfsResponseError):
        await client.head_object("key")
