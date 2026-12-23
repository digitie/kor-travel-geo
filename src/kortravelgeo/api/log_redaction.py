"""Mask secret query-parameter values in the API process logs.

uvicorn's access log writes the full request target, query string included, so a public API
key sent as ``?key=...`` would land in the container log in clear text. The same shape shows up
in uvicorn's error log (WebSocket request lines, tracebacks of ``httpx.HTTPStatusError`` whose
message embeds the provider URL with ``serviceKey``/``confmKey``) and in httpx's own
``HTTP Request: GET <url>`` INFO line.

:func:`install_log_redaction` attaches one filter to those loggers. It is called from
``create_app()``, which uvicorn imports *after* it has applied its logging config (CLI and
``uvicorn.run`` alike), and logging config never removes logger filters, so the filter holds
for the shipped ``uvicorn kortravelgeo.api.app:app`` start command.

The rules are Common's (``kortravelcommon.ops.redaction`` — the same set the ops console applies
before storing a log row) through one app :class:`~kortravelcommon.ops.redaction.Redactor` with
three Geo additions Common does not have by default (apps may add rules but never remove them,
Common ops-console design §10):

* ``extra_query_suffixes=["key"]`` — any query parameter whose name *ends* in ``key``
  (``job_key``, ``api_key`` ...). ``token``/``secret``/``password``/``passwd`` already match
  Common's substring rule, and the ``;``-separated second pass is Common's.
* ``extra_query_params`` — the searched address and coordinates (``address``, ``query``, ``x``,
  ``y`` ...), ours and the providers' (``keyword``, ``point``). A lookup says where somebody is or
  lives. Region codes, ``type`` and paging stay readable for diagnosis.
* an ``extra_value_patterns`` rule masking ops action UUIDs (``/ops/actions/<uuid>``,
  ``action_id=<uuid>``, ``idempotency-key: <uuid>``). Common deliberately keeps ``Idempotency-Key``.
"""

from __future__ import annotations

import logging

from kortravelcommon.ops.redaction import Redactor
from kortravelcommon.web.access_log import install_access_log_redaction

# 풀 대기 초과 등의 기존 메시지에 경로 또는 키로 남은 운영 조작 멱등 UUID도 가린다.
_ACTION_KEY_PATTERN = (
    r"""(?i)(/ops/actions/|(?:action_id|idempotency-key)["']?\s*[:=]\s*["']?)[0-9a-f-]{36}"""
)

# 찾은 주소·좌표·건물 번호. 우리 API와 외부 주소 API의 이름에, 잘못 쓰기 쉬운 이름을 더한다.
_LOOKUP_PARAMS = (
    "address", "road_address", "query", "q", "keyword", "point", "x", "y", "lat", "lon",
    "bd_mgt_sn",
)

REDACTOR = Redactor(
    extra_query_params=_LOOKUP_PARAMS,
    extra_query_suffixes=["key"],
    extra_value_patterns=[(_ACTION_KEY_PATTERN, "{1}[REDACTED]")],
)
MASK = REDACTOR.replacement

# httpx logs every request URL at INFO, httpcore its connection chatter at DEBUG.
_QUIET_LOGGERS = ("httpx", "httpcore")


def redact_log_text(text: str) -> str:
    """Common rules plus the Geo additions (see module docstring)."""

    return REDACTOR.redact_text(text)


def install_log_redaction() -> None:
    """Attach the masking filter to the uvicorn/httpx loggers. Safe to call repeatedly."""

    install_access_log_redaction(REDACTOR)
    for name in _QUIET_LOGGERS:
        logger = logging.getLogger(name)
        # Keep a level an operator set through --log-config; the filter still masks httpx.
        if logger.level == logging.NOTSET:
            logger.setLevel(logging.WARNING)


def redact_geo_log(value: str) -> str:
    """Ops console/call-log text: the same app redactor as the process log filter."""

    return REDACTOR.redact_text(value)
