"""운영 콘솔 telemetry 연결 단위 시험(T-329) — DB 없이 보는 부분."""

from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from kortravelgeo.api.app import create_app
from kortravelgeo.api.ops_console import _trusted_peer, derive_ops_key
from kortravelgeo.infra import ops_calllog
from kortravelgeo.settings import Settings


def test_every_response_carries_a_server_issued_request_id() -> None:
    # 요청 ID 미들웨어가 가장 바깥이라 healthz처럼 다른 미들웨어를 지나는 응답에도 붙는다.
    client = TestClient(create_app())
    first = client.get("/v1/healthz", headers={"X-Request-ID": "not-a-uuid"})
    forged = client.get(
        "/v1/healthz", headers={"X-Request-ID": "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"}
    )
    assert first.headers["x-request-id"] != "not-a-uuid"
    # TestClient peer("testclient")는 신뢰 프록시가 아니다 — 형식이 맞아도 재사용하지 않는다.
    assert forged.headers["x-request-id"] != "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"


def test_trusted_peer_is_the_admin_proxy_cidr_only() -> None:
    trusted = _trusted_peer(Settings(admin_trusted_proxy_cidrs=("10.0.0.0/8",)))
    assert trusted({"client": ("10.1.2.3", 1)}) is True
    assert trusted({"client": ("192.168.1.9", 1)}) is False
    assert trusted({}) is False
    assert _trusted_peer(Settings())({"client": ("10.1.2.3", 1)}) is False


def test_ops_keys_are_derived_per_label_and_stable() -> None:
    settings = Settings(ops_secret="s" * 40)
    assert derive_ops_key(settings, "a") == derive_ops_key(settings, "a")
    assert derive_ops_key(settings, "a") != derive_ops_key(settings, "b")
    assert len(derive_ops_key(Settings(), "a")) == 32  # 비밀이 없으면 프로세스 무작위 키


def test_call_log_transport_is_off_without_a_sink() -> None:
    ops_calllog.set_call_sink(None)
    assert ops_calllog.call_log_client_kwargs("x") == {}  # client 생성 인자가 예전과 같다

    class Sink:
        def __init__(self) -> None:
            self.records: list[dict[str, object]] = []

        def submit(self, record: dict[str, object]) -> None:
            self.records.append(record)

    sink = Sink()
    ops_calllog.set_call_sink(sink)
    try:
        kwargs = ops_calllog.call_log_client_kwargs(
            "rustfs", inner=httpx.MockTransport(lambda r: httpx.Response(200))
        )
        assert set(kwargs) == {"transport"}
    finally:
        ops_calllog.set_call_sink(None)
