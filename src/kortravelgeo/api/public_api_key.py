"""Public API key dependency for REST v1/v2 surfaces."""

from __future__ import annotations

import hmac
from collections.abc import Sequence
from typing import Annotated, Literal

from fastapi import Depends, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from kortravelcommon.external_keys.runtime import ApiKeyRejected, PublicApiKeys
from kortravelcommon.ops.request_log import route_template
from kortravelcommon.web.callers import note_caller
from pydantic import Field

from kortravelgeo.api.security import presents_admin_identity, resolve_request_context
from kortravelgeo.exceptions import (
    ApiKeyError,
    DatabaseError,
    ForbiddenError,
    KorTravelGeoError,
    RateLimitError,
)
from kortravelgeo.settings import Settings, get_settings

PUBLIC_API_KEY_HEADER = "X-KTG-API-Key"
PUBLIC_API_KEY_QUERY_PARAM = "key"

_KeyContract = Annotated[str, Field(json_schema_extra={"minLength": 1, "maxLength": 128})]

_REJECTIONS: dict[str, tuple[type[KorTravelGeoError], str]] = {
    "unavailable": (
        DatabaseError,
        "공개 API 인증키를 확인할 수 없습니다. 잠시 후 다시 시도하세요.",
    ),
    "expired": (ApiKeyError, "만료된 공개 API 인증키입니다."),
    "query": (
        ForbiddenError,
        f"이 인증키는 주소에 붙여 쓸 수 없습니다. {PUBLIC_API_KEY_HEADER} 헤더로 보내세요.",
    ),
    "site": (ForbiddenError, "이 인증키를 쓸 수 있는 사이트가 아닙니다."),
    "scope": (ForbiddenError, "이 인증키로 할 수 없는 요청입니다."),
    "limit": (RateLimitError, "호출 한도를 넘었습니다. 잠시 후 다시 시도하세요."),
}


async def require_public_api_key(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    _query_key_contract: _KeyContract | None = Query(
        default=None,
        alias=PUBLIC_API_KEY_QUERY_PARAM,
        description=(
            "브라우저/VWorld 호환 공개 API 인증키. 서버 간 호출은 X-KTG-API-Key를 사용한다."
        ),
    ),
    _header_key_contract: _KeyContract | None = Header(
        default=None,
        alias=PUBLIC_API_KEY_HEADER,
        description="서버 간 공개 API 인증키. 관리자 권한을 부여하지 않는다.",
    ),
) -> None:
    """Require a valid public API key for public REST endpoints."""

    # 길이 규칙은 OpenAPI에 표시하되, 원문을 예외에 담는 자동 검증 대신 아래에서 검사한다.
    api_key, source = _resolve_public_api_key(
        request.query_params.getlist(PUBLIC_API_KEY_QUERY_PARAM),
        request.headers.getlist(PUBLIC_API_KEY_HEADER),
    )
    if api_key is not None and source is not None:
        _validate_public_api_key_shape(api_key, source=source)
    if resolve_request_context(request, settings) is not None:
        return
    # 관리자 헤더를 보냈는데 인증하지 못했으면 공개 키로 넘어가지 않는다.
    if presents_admin_identity(request):
        raise ForbiddenError("관리자 인증을 확인하지 못했습니다.")
    if api_key is None:
        _validate_public_api_key_shape(None, source="query")
    assert api_key is not None
    assert source is not None
    keys: PublicApiKeys = request.app.state.public_api_keys
    try:
        caller = keys.authenticate(
            api_key,
            via=source,
            site=request.headers.get("origin") or request.headers.get("referer"),
            operation=route_template(request.scope),
        )
    except ApiKeyRejected as rejected:
        error, message = _REJECTIONS.get(
            rejected.reason, (ApiKeyError, "VWorld 호환 인증키가 유효하지 않습니다.")
        )
        raise error(message, retry_after=rejected.retry_after) from None
    note_caller(request, caller)


def _resolve_public_api_key(
    query_keys: Sequence[str],
    header_keys: Sequence[str],
) -> tuple[str | None, Literal["query", "header"] | None]:
    if len(query_keys) > 1 or len(header_keys) > 1:
        raise ApiKeyError("공개 API 인증키를 같은 위치에 여러 번 전달할 수 없습니다.")
    query_key = query_keys[0] if query_keys else None
    header_key = header_keys[0] if header_keys else None
    if query_key is not None and header_key is not None:
        if not hmac.compare_digest(query_key.encode(), header_key.encode()):
            raise ApiKeyError("공개 API 인증키 전달값이 서로 다릅니다.")
        return header_key, "header"
    if header_key is not None:
        return header_key, "header"
    if query_key is not None:
        return query_key, "query"
    return None, None


def _validate_public_api_key_shape(
    key: str | None,
    *,
    source: Literal["query", "header"],
) -> None:
    if key is None:
        raise _public_api_key_validation_error(
            "missing", "Field required", source=source
        )
    if len(key) < 1:
        raise _public_api_key_validation_error(
            "string_too_short",
            "String should have at least 1 character",
            context={"min_length": 1},
            source=source,
        )
    if len(key) > 128:
        raise _public_api_key_validation_error(
            "string_too_long",
            "String should have at most 128 characters",
            context={"max_length": 128},
            source=source,
        )


def _public_api_key_validation_error(
    error_type: str,
    message: str,
    *,
    source: Literal["query", "header"],
    context: dict[str, int] | None = None,
) -> RequestValidationError:
    field = PUBLIC_API_KEY_HEADER if source == "header" else PUBLIC_API_KEY_QUERY_PARAM
    return RequestValidationError(
        [
            {
                "type": error_type,
                "loc": (source, field),
                "msg": message,
                "ctx": context or {},
            }
        ]
    )
