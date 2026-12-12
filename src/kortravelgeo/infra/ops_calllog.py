"""아웃바운드 호출 로그 연결점(T-329, common ops console §9.4) — 프로세스 전역 싱크 하나.

API lifespan이 common `QueueCallSink`(→ `ops.ops_call_log`)를 만들어 `set_call_sink`로 건다.
httpx client를 만드는 자리는 `**call_log_client_kwargs(target)`를 넘긴다. 싱크가 없으면
(CLI·Dagster code-server·시험) 빈 dict라 client 생성 인자가 예전과 같다 — 기록하지 않을 뿐 동작도
같다. transport 래퍼는 응답 없는 실패(timeout·연결 실패)까지 남긴다(event hook은 못 남긴다).

common은 api extra에만 있으므로 import는 싱크가 걸렸을 때만 일어난다(core 설치는 common 없이 돈다).
본문은 저장하지 않고 URL은 common 가림 규칙으로 가린다(S3 presign 서명·`serviceKey` 등).
"""

from __future__ import annotations

from typing import Any

import httpx

__all__ = ["call_log_client_kwargs", "call_log_transport", "set_call_sink"]

_SINK: Any = None


def set_call_sink(sink: Any) -> None:
    """프로세스 전역 호출 로그 싱크를 건다(None이면 끈다)."""
    global _SINK
    _SINK = sink


def call_log_transport(
    target: str, *, inner: httpx.AsyncBaseTransport | None = None
) -> httpx.AsyncBaseTransport | None:
    """`httpx.AsyncClient(transport=...)`에 넘길 기록 transport. 싱크가 없으면 None.

    `inner`는 감쌀 transport(기본 `httpx.AsyncHTTPTransport()` — client 기본값과 같다).
    """
    sink = _SINK
    if sink is None:
        return None
    from kortravelcommon.ops.calllog import AsyncCallLogTransport

    transport: httpx.AsyncBaseTransport = AsyncCallLogTransport(
        inner or httpx.AsyncHTTPTransport(), target=target, sink=sink
    )
    return transport


def call_log_client_kwargs(
    target: str, *, inner: httpx.AsyncBaseTransport | None = None
) -> dict[str, Any]:
    """`httpx.AsyncClient(**call_log_client_kwargs(target))` — 싱크가 없으면 빈 dict."""
    transport = call_log_transport(target, inner=inner)
    return {} if transport is None else {"transport": transport}
