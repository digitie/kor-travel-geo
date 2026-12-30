"""OpenAPI 인증 선언(규약 M8).

실제 검사는 ``public_api_key``와 ``security``의 의존성이 한다. 두 검사 모두 여러 헤더를 묶어 보므로
FastAPI의 ``Security``로 옮기지 않고 완성된 문서에 선언만 더한다.
"""

from __future__ import annotations

from typing import Any

from kortravelgeo.api.public_api_key import PUBLIC_API_KEY_HEADER, PUBLIC_API_KEY_QUERY_PARAM

_METHODS = ("get", "post", "put", "patch", "delete")

_SCHEMES: dict[str, dict[str, str]] = {
    "KtgApiKey": {
        "type": "apiKey",
        "in": "header",
        "name": PUBLIC_API_KEY_HEADER,
        "description": "공개 API 인증키.",
    },
    "KtgApiKeyQuery": {
        "type": "apiKey",
        "in": "query",
        "name": PUBLIC_API_KEY_QUERY_PARAM,
        "description": "VWorld 호환 공개 API 인증키. 새 호출은 헤더를 쓴다.",
    },
    "KtgActor": {
        "type": "apiKey",
        "in": "header",
        "name": "X-KTG-Actor",
        "description": "관리 화면 서버가 넣는 사용자.",
    },
    "KtgRoles": {
        "type": "apiKey",
        "in": "header",
        "name": "X-KTG-Roles",
        "description": "관리 화면 서버가 넣는 역할. 쉼표로 나눈다.",
    },
    "KtgAdminProxySecret": {
        "type": "apiKey",
        "in": "header",
        "name": "X-KTG-Admin-Proxy-Secret",
        "description": "관리 화면 서버와 API가 나누는 비밀값.",
    },
}
#: 한 항목 안의 헤더는 모두 필요하고, 항목끼리는 하나만 맞으면 된다.
_ADMIN: dict[str, list[str]] = {"KtgActor": [], "KtgRoles": [], "KtgAdminProxySecret": []}
_PUBLIC: list[dict[str, list[str]]] = [{"KtgApiKey": []}, {"KtgApiKeyQuery": []}, _ADMIN]


def _requirement(path: str) -> list[dict[str, list[str]]]:
    if path.startswith(("/v1/admin/", "/v1/ops/")):
        return [_ADMIN]
    if path.startswith("/v2/"):
        return [{"KtgApiKey": []}, _ADMIN]
    if path.startswith("/v1/address/"):
        return _PUBLIC
    return []


def declare_security(schema: dict[str, Any]) -> None:
    """``securitySchemes``와 모든 operation의 ``security``를 채운다. 인증이 없으면 빈 목록이다."""
    schema.setdefault("components", {})["securitySchemes"] = _SCHEMES
    for path, item in schema.get("paths", {}).items():
        for method in _METHODS:
            if method in item:
                operation = item[method]
                operation["security"] = _requirement(path)
                if path.startswith("/v2/") and "parameters" in operation:
                    operation["parameters"] = [
                        p for p in operation["parameters"]
                        if p.get("in") != "query" or p.get("name") != PUBLIC_API_KEY_QUERY_PARAM
                    ]
