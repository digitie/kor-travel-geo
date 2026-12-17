"""GeoIP country lookup and Korea-only gate decisions.

The decision rules, the MaxMind reader and the forwarded-chain parsing are Common's
(``kortravelcommon.web.geoip``·``kortravelcommon.web.client_ip``). Geo keeps only the
settings → reader wiring (``KTG_GEOIP_*``).
"""

from __future__ import annotations

from kortravelcommon.web.client_ip import (
    IPNetwork,
    client_ip_from_forwarded,
    in_networks,
    is_open_path,
    parse_ip,
)
from kortravelcommon.web.geoip import (
    GeoIpCountryReader,
    GeoIpDecision,
    GeoIpGateMode,
    MaxMindCountryReader,
    classify_ip,
    open_country_reader,
)

from kortravelgeo.settings import Settings

__all__ = [
    "GeoIpCountryReader",
    "GeoIpDecision",
    "GeoIpGateMode",
    "IPNetwork",
    "MaxMindCountryReader",
    "build_geoip_reader",
    "classify_ip",
    "client_ip_from_forwarded",
    "in_networks",
    "is_open_path",
    "parse_ip",
]


def build_geoip_reader(settings: Settings) -> GeoIpCountryReader | None:
    if settings.geoip_gate_mode == "off":
        return None
    return open_country_reader(settings.geoip_db_path)
