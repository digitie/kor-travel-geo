"""외부 주소 서비스 API 키(``ops.provider_keys``)를 이 앱의 설정·감사 기록에 잇는다.

저장, 읽기, 암호화 키 교체의 규칙은 공용 ``kortravelcommon.provider_keys``를 따른다. 여기에는 키
목록과 감사 기록, 그리고 읽은 값을 ``Settings`` 사본에 옮기는 규칙만 둔다.

``KTG_VWORLD_API_KEY``는 활성 공개 API 키가 없을 때 들어오는 요청의 기본 키이기도 하다. 그 용도는
환경 변수에 묶여 있어 여기서 바꿔도 달라지지 않는다.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, Final

from kortravelcommon.provider_keys import (
    AsyncProviderKeys,
    ProviderKey,
    ProviderKeyChange,
    ProviderKeyError,
    provider_key_table,
)
from kortravelcommon.secrets import SecretCipher, SecretKeyMissing
from pydantic import SecretStr
from sqlalchemy import MetaData

from kortravelgeo.exceptions import ConfigError, KorTravelGeoError

from .admin_repo import AdminRepository
from .credentials import CREDENTIAL_KEY_ENV, key_missing_error, unreadable_error

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

    from kortravelgeo.settings import Settings

__all__ = [
    "PROVIDER_KEYS",
    "PROVIDER_KEYS_TABLE",
    "REQUEST_AUDIT",
    "effective_settings",
    "make_provider_keys",
    "provider_key_failure",
    "unreadable_provider_keys_error",
]

#: ``name``은 ``Settings`` 필드 이름이자 표의 기본 키다. 화면에 보이는 순서다.
PROVIDER_KEYS: Final = (
    ProviderKey("vworld_api_key", "VWorld 주소 조회", "KTG_VWORLD_API_KEY"),
    ProviderKey("juso_api_key", "도로명주소 검색(juso)", "KTG_JUSO_API_KEY"),
    ProviderKey("juso_coord_api_key", "도로명주소 좌표(juso)", "KTG_JUSO_COORD_API_KEY"),
    ProviderKey("epost_api_key", "우체국 우편번호 파일", "KTG_EPOST_API_KEY"),
)
PROVIDER_KEYS_TABLE: Final = provider_key_table(MetaData(), name="provider_keys", schema="ops")

#: 관리 API가 저장하는 동안의 요청 정보(주소·요청 번호). 비어 있으면 명령으로 바꾼 것이다.
REQUEST_AUDIT: Final[ContextVar[Mapping[str, Any] | None]] = ContextVar(
    "provider_key_request_audit", default=None
)


def make_provider_keys(
    engine: AsyncEngine, settings: Settings, cipher: SecretCipher | None, **options: Any
) -> AsyncProviderKeys:
    async def audit(conn: AsyncConnection, changes: tuple[ProviderKeyChange, ...]) -> None:
        request = REQUEST_AUDIT.get()
        names = {
            label: [change.name for change in changes if change.action == action]
            for label, action in (("saved", "set"), ("cleared", "clear"), ("rotated", "rotate"))
        }
        await AdminRepository(engine).record_audit_event(
            action="provider_key.update",
            actor_type="cli" if request is None else "ui",
            actor_id=changes[0].actor,
            outcome="succeeded",
            payload={label: found for label, found in names.items() if found},
            resource_type="provider_key",
            conn=conn,
            **(request or {}),
        )

    return AsyncProviderKeys(
        engine,
        PROVIDER_KEYS_TABLE,
        PROVIDER_KEYS,
        environment=lambda name: getattr(settings, name),
        cipher=cipher,
        key_env=CREDENTIAL_KEY_ENV,
        audit=audit,
        **options,
    )


def effective_settings(
    keys: AsyncProviderKeys, settings: Settings
) -> tuple[Settings, frozenset[str]]:
    """지금 쓸 키를 넣은 ``Settings`` 사본과, 읽지 못해 비워 둔 키 이름."""
    withheld = frozenset(keys.blocked())
    values: dict[str, SecretStr | None] = {}
    for key in keys.keys:
        value = None if key.name in withheld else keys.peek(key.name)
        values[key.name] = None if value is None else SecretStr(value)
    if "juso_coord_api_key" in withheld:
        # 좌표 키가 없으면 검색 키로 대신한다. 읽지 못한 키를 다른 키로 몰래 대신하지 않도록
        # juso 조회 전체를 쉰다(검색과 좌표 조회는 늘 함께 쓴다).
        values["juso_api_key"] = None
    return settings.model_copy(update=values), withheld


def provider_key_failure(exc: ProviderKeyError | SecretKeyMissing) -> KorTravelGeoError:
    """이 앱의 오류로 바꾼다. 공용 오류의 문구에는 값도 모르는 이름도 없다."""
    if isinstance(exc, SecretKeyMissing):
        return key_missing_error()
    return KorTravelGeoError(str(exc), code=exc.code, http_status=exc.status)


def unreadable_provider_keys_error() -> ConfigError:
    return unreadable_error("외부 API 키")
