"""늦게 답하는 실제 서버로 Dagster 호출의 제한 시간을 확인한다."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from kortravelcommon.ops.dagster_bridge import OPERATIONS

from kortravelgeo.api import ops_bridge, ops_rest
from kortravelgeo.settings import Settings

if TYPE_CHECKING:
    import pytest
    from sqlalchemy.ext.asyncio import AsyncEngine

#: httpx 기본값(5초 무응답)보다 늦고 geo의 10초보다 이르다.
_DELAY_SECONDS = 5.5
_BODY = json.dumps({"data": {"version": "test"}}).encode()


async def _late_reply(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    head = await reader.readuntil(b"\r\n\r\n")
    length = next(
        int(line.split(b":")[1])
        for line in head.split(b"\r\n")
        if line.lower().startswith(b"content-length:")
    )
    await reader.readexactly(length)
    await asyncio.sleep(_DELAY_SECONDS)
    writer.write(
        b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
        b"Content-Length: %d\r\n\r\n%s" % (len(_BODY), _BODY)
    )
    await writer.drain()
    writer.close()


async def test_dagster_calls_wait_longer_than_the_httpx_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = await asyncio.start_server(_late_reply, "127.0.0.1", 0)
    url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/graphql"
    urls = SimpleNamespace(graphql_url=url)
    monkeypatch.setattr(ops_rest, "_dagster_urls", lambda _settings: urls)
    monkeypatch.setattr(ops_bridge, "_dagster_urls", lambda _settings: urls)
    settings = Settings()
    engine = cast("AsyncEngine", SimpleNamespace())
    rest = ops_rest.OpsRest(settings, engine)
    bridge = ops_bridge.OpsBridge(settings, engine=engine)
    operation = next(iter(OPERATIONS))
    try:
        async with server:
            raw, read, polled = await asyncio.gather(
                rest.raw_gql("query { version }", {}),
                rest.gql(operation, {}),
                bridge.graphql.execute(operation, {}),
            )
    finally:
        await rest._client().aclose()
        await bridge.http.aclose()
        await bridge.leader_engine.dispose()

    assert raw == {"data": {"version": "test"}}
    assert read == polled == {"version": "test"}
