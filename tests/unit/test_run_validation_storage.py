"""원천 검사가 저장소를 쓰지 못할 때 까닭을 남기는지 본다."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from kortravelgeo.client import AsyncAddressClient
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
