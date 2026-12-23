"""관리 화면에서 저장하는 비밀값의 암호화 키(``KTG_CREDENTIAL_ENCRYPTION_KEY``).

공용 ``kortravelcommon.secrets.SecretCipher``만 쓴다(kor-travel-common AC-16).
"""

from __future__ import annotations

from kortravelcommon.secrets import (
    SECRET_DECRYPT_FAILED,
    SECRET_KEY_MISSING,
    SECRET_KEY_MISSING_STATUS,
    SecretCipher,
    SecretDecryptError,
    credential_key_env_name,
)
from kortravelcommon.settings import SecretStatusError

from kortravelgeo.exceptions import ConfigError, KorTravelGeoError
from kortravelgeo.settings import Settings

__all__ = [
    "CREDENTIAL_KEY_ENV",
    "credential_cipher",
    "key_missing_error",
    "open_secret",
    "required_cipher",
    "unreadable_error",
]

CREDENTIAL_KEY_ENV = credential_key_env_name("KTG_")


def credential_cipher(settings: Settings) -> SecretCipher | None:
    """빈 값이면 ``None``, 형식이 틀리면 ``SecretKeyInvalid``다."""
    configured = settings.credential_encryption_key
    if configured is None:
        return None
    return SecretCipher.from_value(
        configured.get_secret_value(), required=False, env_name=CREDENTIAL_KEY_ENV
    )


def required_cipher(settings: Settings) -> SecretCipher:
    cipher = credential_cipher(settings)
    if cipher is None:
        raise key_missing_error()
    return cipher


def open_secret(
    cipher: SecretCipher | None, token: str
) -> tuple[str | None, SecretStatusError | None]:
    """저장한 암호문을 푼다. 실패하면 값 대신 까닭을 준다."""
    if cipher is None:
        return None, SECRET_KEY_MISSING
    try:
        return cipher.decrypt(token), None
    except SecretDecryptError:
        return None, SECRET_DECRYPT_FAILED


def key_missing_error() -> KorTravelGeoError:
    return KorTravelGeoError(
        f"암호화 키({CREDENTIAL_KEY_ENV})가 없어 비밀값을 저장할 수 없습니다.",
        code=SECRET_KEY_MISSING,
        http_status=SECRET_KEY_MISSING_STATUS,
    )


def unreadable_error(what: str) -> ConfigError:
    return ConfigError(
        f"저장한 {what}를 읽을 수 없습니다.",
        hint=f"DB 연결과 {CREDENTIAL_KEY_ENV}를 확인하세요. 환경 변수 값으로 대신하지 않습니다.",
    )
