"""FastAPI wiring for the Korea-only GeoIP gate.

The gate itself is Common's ``GeoIpGateMiddleware`` (one pure ASGI middleware for HTTP and the
ops-console WebSocket). Geo supplies its settings, the VWorld-style ``E0403`` envelope and the
``geoip.denied`` audit row.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.responses import ORJSONResponse
from kortravelcommon.web.geoip import GeoIpGateMiddleware
from starlette.types import Scope

from kortravelgeo.infra.admin_repo import AdminRepository
from kortravelgeo.infra.geoip import GeoIpCountryReader, GeoIpDecision, build_geoip_reader
from kortravelgeo.settings import Settings

_LOGGER = logging.getLogger(__name__)


def install_geoip_gate(
    app: FastAPI,
    settings: Settings,
    *,
    reader: GeoIpCountryReader | None = None,
) -> None:
    if settings.geoip_gate_mode == "off":
        return
    resolved_reader = reader if reader is not None else build_geoip_reader(settings)
    app.add_middleware(
        GeoIpGateMiddleware,
        reader=resolved_reader,
        mode=settings.geoip_gate_mode,
        trusted_proxies=settings.geoip_trusted_proxies,
        allow_cidrs=settings.geoip_allow_cidrs,
        deny_cidrs=settings.geoip_deny_cidrs,
        open_paths=settings.geoip_open_paths,
        deny_response=_deny_response,
        on_deny=_record_denial_audit if settings.geoip_audit_denials else None,
    )


def _deny_response(decision: GeoIpDecision, path: str) -> ORJSONResponse:
    del path
    return ORJSONResponse(
        {
            "response": {
                "status": "ERROR",
                "errorCode": "E0403",
                "errorMessage": "이 서비스는 대한민국 IP에서만 호출할 수 있습니다.",
                "message_en": "This service is restricted to requests from South Korea.",
                "client_country": decision.country_code,
                "reason": decision.reason,
            }
        },
        status_code=403,
    )


def _header(scope: Scope, name: bytes) -> str | None:
    for key, value in scope.get("headers") or ():
        if key == name:
            return bytes(value).decode("latin-1")
    return None


async def _record_denial_audit(scope: Scope, decision: GeoIpDecision) -> None:
    app = scope.get("app")
    client = getattr(getattr(app, "state", None), "client", None)
    engine = getattr(client, "engine", None)
    if engine is None:
        return
    path = str(scope.get("path", ""))
    try:
        await AdminRepository(engine).record_audit_event(
            action="geoip.denied",
            actor_type="api",
            outcome="denied",
            client_ip=decision.client_ip,
            user_agent=_header(scope, b"user-agent"),
            payload={
                "path": path,
                "method": str(scope.get("method") or "WEBSOCKET"),
                "client_country": decision.country_code,
                "reason": decision.reason,
            },
            resource_type="http_request",
            resource_id=path,
        )
    except Exception:
        _LOGGER.exception("failed to record geoip.denied audit event")
