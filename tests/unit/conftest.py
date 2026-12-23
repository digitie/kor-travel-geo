"""단위 시험 공용 fixture."""

from __future__ import annotations

import ipaddress
import socket
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator


def _is_local(host: object) -> bool:
    if isinstance(host, bytes):
        host = host.decode()
    if host in (None, "", "localhost"):
        return True
    try:
        return ipaddress.ip_address(str(host).split("%", 1)[0]).is_loopback
    except ValueError:
        return False


@pytest.fixture(autouse=True)
def _no_external_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """단위 시험이 이 컴퓨터 밖으로 나가려 하면 실패시킨다.

    ``pytest.fail``은 ``Exception``이 아니라서 제품 코드의 ``except Exception``에 먹히지 않는다.
    그래도 먹힌 시도가 있으면 시험이 끝날 때 다시 실패시킨다.
    """
    attempts: list[str] = []

    def check(host: object) -> None:
        if not _is_local(host):
            attempts.append(str(host))
            pytest.fail(f"단위 시험이 외부로 연결하려 했습니다: {host}")

    real_getaddrinfo = socket.getaddrinfo
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        check(host)
        return real_getaddrinfo(host, *args, **kwargs)

    def connect(self: socket.socket, address: Any) -> None:
        if self.family in (socket.AF_INET, socket.AF_INET6):
            check(address[0])
        real_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> int:
        if self.family in (socket.AF_INET, socket.AF_INET6):
            check(address[0])
        return real_connect_ex(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    yield
    assert not attempts, f"단위 시험이 외부로 연결하려 했습니다: {attempts}"


@pytest.fixture(autouse=True)
def stored_provider_keys(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """단위 시험의 DB에는 저장한 외부 API 키가 없다. 시험이 이 dict에 행을 넣어 바꾼다."""
    rows: dict[str, Any] = {}

    async def load_rows(_engine: object) -> dict[str, Any]:
        return dict(rows)

    monkeypatch.setattr("kortravelgeo.infra.provider_keys.load_rows", load_rows)
    return rows
