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
before storing a log row) through one app :class:`~kortravelcommon.ops.redaction.Redactor` with two
Geo additions Common does not have by default (apps may add rules but never remove them, Common
ops-console design §10):

* ``extra_query_suffixes=["key"]`` — any query parameter whose name *ends* in ``key``
  (``job_key``, ``api_key`` ...). ``token``/``secret``/``password``/``passwd`` already match
  Common's substring rule, and the ``;``-separated second pass is Common's.
* an ``extra_value_patterns`` rule masking ops action UUIDs (``/ops/actions/<uuid>``,
  ``action_id=<uuid>``, ``idempotency-key: <uuid>``). Common deliberately keeps ``Idempotency-Key``.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping

from kortravelcommon.ops.redaction import Redactor

# 풀 대기 초과 등의 기존 메시지에 경로 또는 키로 남은 운영 조작 멱등 UUID도 가린다.
_ACTION_KEY_PATTERN = (
    r"""(?i)(/ops/actions/|(?:action_id|idempotency-key)["']?\s*[:=]\s*["']?)[0-9a-f-]{36}"""
)

REDACTOR = Redactor(
    extra_query_suffixes=["key"],
    extra_value_patterns=[(_ACTION_KEY_PATTERN, "{1}[REDACTED]")],
)
MASK = REDACTOR.replacement

_REDACTED_LOGGERS = ("uvicorn.access", "uvicorn.error", "httpx")
# httpx logs every request URL at INFO, httpcore its connection chatter at DEBUG.
_QUIET_LOGGERS = ("httpx", "httpcore")


def redact_log_text(text: str) -> str:
    """Common rules plus the Geo additions (see module docstring)."""

    return REDACTOR.redact_text(text)


def _redact_arg(value: object) -> object:
    if isinstance(value, str):
        return redact_log_text(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    # e.g. ``httpx.URL`` in httpx's request line. Only replace the object when masking changed
    # its text, so ``%r``/``%d`` formatting of unrelated arguments is untouched.
    try:
        text = str(value)
    except Exception:
        return value
    redacted = redact_log_text(text)
    return value if redacted == text else redacted


class SecretQueryParamFilter(logging.Filter):
    """Mask a record's message, arguments and traceback text with :func:`redact_log_text`.

    The argument tuple keeps its shape: uvicorn's ``AccessFormatter`` unpacks it positionally.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(_redact_arg(arg) for arg in record.args)
        elif isinstance(record.args, Mapping):
            record.args = {key: _redact_arg(arg) for key, arg in record.args.items()}
        msg = _redact_arg(record.msg)
        if msg is not record.msg and record.args:
            # 가림이 형식 문자열을 바꿨다(예: `token=%s` 자리표시자). 그대로 두면 형식화가 깨져
            # 줄이 사라지고 logging이 원래 인자를 stderr에 찍는다. 원래 형식 문자열로 먼저
            # 완성한 뒤 그 문장 전체를 가린다(`token=<값>`의 값은 인자만 봐서는 가릴 수 없다).
            try:
                msg = redact_log_text(str(record.msg) % record.args)
            except (TypeError, ValueError, KeyError):
                msg = record.msg
            else:
                record.args = ()
        record.msg = msg
        if record.exc_info and not record.exc_text:
            # Formatter.format() reuses a cached exc_text, so the masked text is what is written.
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            masked = redact_log_text(record.exc_text)
            if masked != record.exc_text:
                record.exc_text = masked
                # Formatters that rebuild the traceback from exc_info (JSON/rich) would undo it.
                record.exc_info = None
        if record.stack_info:
            record.stack_info = redact_log_text(record.stack_info)
        return True


_FILTER = SecretQueryParamFilter()


def install_log_redaction() -> None:
    """Attach the masking filter to the uvicorn/httpx loggers. Safe to call repeatedly."""

    for name in _REDACTED_LOGGERS:
        logging.getLogger(name).addFilter(_FILTER)
    for name in _QUIET_LOGGERS:
        logger = logging.getLogger(name)
        # Keep a level an operator set through --log-config; the filter still masks httpx.
        if logger.level == logging.NOTSET:
            logger.setLevel(logging.WARNING)


def redact_geo_log(value: str) -> str:
    """Ops console/call-log text: the same app redactor as the process log filter."""

    return REDACTOR.redact_text(value)
