"""외부 주소 서비스 API 키 저장(``ops.provider_keys``).

규칙(kor-travel-common AC-16, kor-travel-forest ``runtime_settings``와 같다):

- 쓰는 값은 관리 화면에서 저장한 값이고, 없으면 환경 변수(``Settings``) 값이다.
- DB에는 공용 ``SecretCipher`` 암호문만 둔다. 암호화 키는 ``KTG_CREDENTIAL_ENCRYPTION_KEY``다.
  없으면 저장만 거절하고, 틀린 값이면 만들 때(기동) 실패한다.
- 저장한 값을 읽지 못하면(DB 조회 실패·암호화 키 없음·복호화 실패) 환경 변수로 넘어가지 않고 그 키를
  비운다. 한 번 읽은 뒤의 조회 실패는 마지막 값을 유지한다.
- 외부에 묻기 직전에만 확인하며, ``REFRESH_TTL_SECONDS`` 안에는 DB를 다시 읽지 않는다. 그래서 다른
  프로세스가 바꾼 값도 그 시간 안에 쓴다.

``KTG_VWORLD_API_KEY``는 활성 공개 API 키가 없을 때 들어오는 요청의 기본 키이기도 하다
(``api/public_api_key.py``). 그 용도는 환경 변수에 묶여 있어 여기서 바꿔도 달라지지 않는다.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from kortravelcommon.secrets import SecretCipher
from kortravelcommon.settings import SecretStatus, SecretStatusError
from pydantic import SecretStr
from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from kortravelgeo.dto.admin import ProviderKeySecretStatus, ProviderKeySetting, ProviderKeySettings
from kortravelgeo.exceptions import ConfigError, InvalidInputError
from kortravelgeo.settings import Settings

from .admin_repo import AdminRepository
from .credentials import credential_cipher, key_missing_error, open_secret, unreadable_error

__all__ = [
    "PROVIDER_KEYS",
    "REFRESH_TTL_SECONDS",
    "ProviderKey",
    "ProviderKeyStore",
    "normalize_update",
    "rotate_provider_keys",
    "unreadable_provider_keys_error",
]

_LOGGER = logging.getLogger(__name__)

REFRESH_TTL_SECONDS = 30.0
#: 저장할 수 있는 값: 공백·제어 문자가 없는 출력 가능한 ASCII.
_SECRET_CHARACTERS = re.compile(r"[!-~]+")
_MIN_LENGTH, _MAX_LENGTH = 8, 1024


@dataclass(frozen=True, slots=True)
class ProviderKey:
    """``name``은 ``Settings`` 필드 이름이자 표의 기본 키다."""

    name: str
    label: str
    env_var: str


#: 화면에 보이는 순서다. 이 목록 밖의 이름은 읽지도 쓰지도 않는다.
PROVIDER_KEYS = (
    ProviderKey("vworld_api_key", "VWorld 주소 조회", "KTG_VWORLD_API_KEY"),
    ProviderKey("juso_api_key", "도로명주소 검색(juso)", "KTG_JUSO_API_KEY"),
    ProviderKey("juso_coord_api_key", "도로명주소 좌표(juso)", "KTG_JUSO_COORD_API_KEY"),
    ProviderKey("epost_api_key", "우체국 우편번호 파일", "KTG_EPOST_API_KEY"),
)
_NAMES = tuple(key.name for key in PROVIDER_KEYS)
_LABELS = {key.name: key.label for key in PROVIDER_KEYS}


@dataclass(frozen=True, slots=True)
class _Row:
    name: str
    ciphertext: str
    hint: str | None
    updated_at: datetime
    updated_by: str | None


_SELECT = text(
    "SELECT name, ciphertext, hint, updated_at, updated_by "
    "FROM ops.provider_keys WHERE name IN :names"
).bindparams(bindparam("names", expanding=True))
_UPSERT = text(
    """
INSERT INTO ops.provider_keys (name, ciphertext, hint, updated_by)
VALUES (:name, :ciphertext, :hint, :actor)
ON CONFLICT (name) DO UPDATE
   SET ciphertext = EXCLUDED.ciphertext, hint = EXCLUDED.hint,
       updated_at = now(), updated_by = EXCLUDED.updated_by
"""
)
_DELETE = text("DELETE FROM ops.provider_keys WHERE name = :name")


async def _select_rows(conn: AsyncConnection) -> dict[str, _Row]:
    rows = (await conn.execute(_SELECT, {"names": _NAMES})).mappings().all()
    return {str(row["name"]): _Row(**row) for row in rows}


async def load_rows(engine: AsyncEngine) -> dict[str, _Row]:
    async with engine.connect() as conn:
        return await _select_rows(conn)


def _env_value(settings: Settings, name: str) -> SecretStr | None:
    """빈 환경 변수(compose의 ``${X:-}``)는 "설정 안 함"이다."""
    value: SecretStr | None = getattr(settings, name)
    return value if value is not None and value.get_secret_value().strip() else None


def normalize_update(
    values: Mapping[str, SecretStr | None], clear: Iterable[str]
) -> tuple[dict[str, str], tuple[str, ...]]:
    """저장할 값과 지울 이름을 검사한다. 빈 값은 "그대로 둔다"는 뜻이라 뺀다.

    오류 문구에는 받은 값도 모르는 이름도 싣지 않는다(이름 자리에 키를 넣었을 수 있다).
    """
    cleared = tuple(sorted(set(clear)))
    if not (set(values) | set(cleared)) <= set(_NAMES):
        raise _rejected("지원하지 않는 키 이름이 있습니다.", f"가능한 이름: {', '.join(_NAMES)}")
    writes: dict[str, str] = {}
    for name, secret in values.items():
        value = "" if secret is None else secret.get_secret_value().strip()
        if not value:
            continue
        if _SECRET_CHARACTERS.fullmatch(value) is None:
            raise _rejected(f"{_LABELS[name]}: 키에 공백이나 쓸 수 없는 문자가 있습니다.")
        if not _MIN_LENGTH <= len(value) <= _MAX_LENGTH:
            raise _rejected(f"{_LABELS[name]}: 키는 {_MIN_LENGTH}~{_MAX_LENGTH}자여야 합니다.")
        writes[name] = value
    if set(writes) & set(cleared):
        raise _rejected("같은 키를 저장하면서 지울 수 없습니다.")
    return writes, cleared


def _rejected(message: str, hint: str | None = None) -> InvalidInputError:
    """화면이 이 코드를 보고 문구를 그대로 보인다."""
    return InvalidInputError(message, code="INVALID_PROVIDER_KEY", hint=hint)


class ProviderKeyStore:
    """한 프로세스가 쓰는 외부 API 키. ``effective``가 지금 쓸 값이 든 ``Settings`` 사본이다."""

    def __init__(
        self, settings: Settings, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._env = {name: _env_value(settings, name) for name in _NAMES}
        self._settings = settings
        self._cipher = credential_cipher(settings)
        self._clock = clock
        self._lock = asyncio.Lock()
        self._checked_at: float | None = None
        self._rows: dict[str, _Row] = {}
        self._unreadable: dict[str, SecretStatusError] = {}
        # 아직 DB를 읽지 않았으므로 저장한 값이 있는지 모른다. 모두 비워 둔다.
        self.withheld: frozenset[str] = frozenset(_NAMES)
        self.effective = settings.model_copy(update=dict.fromkeys(_NAMES))

    async def refresh(self, engine: AsyncEngine) -> None:
        """마지막 확인에서 ``REFRESH_TTL_SECONDS``가 지났으면 다시 읽는다. 실패해도 예외가 없다."""
        if self._fresh():
            return
        async with self._lock:
            if self._fresh():
                return
            try:
                rows = await load_rows(engine)
            except Exception as exc:
                # 예외 문구에 접속 정보가 있을 수 있어 종류만 남긴다. 한 번도 읽지 못했으면 다음
                # 요청이 바로 다시 읽는다.
                _LOGGER.warning("외부 API 키를 읽지 못했습니다: %s", type(exc).__name__)
                if self._checked_at is not None:
                    self._checked_at = self._clock()
                return
            self._apply(rows)

    def _fresh(self) -> bool:
        checked = self._checked_at
        return checked is not None and self._clock() - checked < REFRESH_TTL_SECONDS

    def _apply(self, rows: dict[str, _Row]) -> None:
        values: dict[str, SecretStr | None] = dict(self._env)
        unreadable: dict[str, SecretStatusError] = {}
        for name, row in rows.items():
            value, error = open_secret(self._cipher, row.ciphertext)
            values[name] = None if value is None else SecretStr(value)
            if error is not None:
                unreadable[name] = error
        if "juso_coord_api_key" in unreadable:
            # 좌표 키가 없으면 검색 키로 대신한다. 읽지 못한 키를 다른 키로 몰래 대신하지 않도록
            # juso 조회 전체를 쉰다(검색과 좌표 조회는 늘 함께 쓴다).
            values["juso_api_key"] = None
        if unreadable and unreadable != self._unreadable:
            _LOGGER.warning(
                "저장한 외부 API 키를 읽을 수 없습니다: %s",
                " ".join(f"{name}={code}" for name, code in sorted(unreadable.items())),
            )
        self._rows = rows
        self._unreadable = unreadable
        self.withheld = frozenset(unreadable)
        self.effective = self._settings.model_copy(update=values)
        self._checked_at = self._clock()

    def require(self, name: str) -> Settings:
        """``name``을 읽지 못한 상태면 "키 없음"이 아니라 그 사실을 알리는 오류다."""
        if name in self.withheld:
            raise unreadable_provider_keys_error()
        return self.effective

    async def describe(self, engine: AsyncEngine) -> ProviderKeySettings:
        """설정 화면이 보는 상태. DB를 바로 읽고 이 프로세스에도 적용한다. 값은 싣지 않는다."""
        async with self._lock:
            self._apply(await load_rows(engine))
            return self._describe()

    def _describe(self) -> ProviderKeySettings:
        return ProviderKeySettings(
            writable=self._cipher is not None,
            provider_keys=tuple(self._setting(key) for key in PROVIDER_KEYS),
        )

    def _setting(self, key: ProviderKey) -> ProviderKeySetting:
        row = self._rows.get(key.name)
        env = self._env[key.name]
        source: Literal["db", "env", "none"]
        if row is not None:
            source = "db"
            error = self._unreadable.get(key.name)
            status = (
                SecretStatus.unreadable(error, hint=row.hint)
                if error
                else SecretStatus(True, row.hint)
            )
        elif env is not None:
            source, status = "env", SecretStatus.from_value(env.get_secret_value())
        else:
            source, status = "none", SecretStatus(False)
        return ProviderKeySetting(
            key=key.name,
            label=key.label,
            env_var=key.env_var,
            source=source,
            status=ProviderKeySecretStatus(**status.to_dict()),
            updated_at=row.updated_at if row else None,
            updated_by=row.updated_by if row else None,
        )

    async def update(
        self,
        engine: AsyncEngine,
        *,
        writes: Mapping[str, str],
        clear: tuple[str, ...],
        actor: str | None,
        audit: Mapping[str, Any],
    ) -> ProviderKeySettings:
        """저장·삭제와 감사 기록을 한 transaction으로 쓰고 이 프로세스에 바로 적용한다.

        다른 프로세스나 키 교체 명령과 엇갈려도 서로 기다리지 않도록 행은 늘 이름 순으로 잠근다.
        """
        if writes and self._cipher is None:
            raise key_missing_error()
        async with self._lock:
            async with engine.begin() as conn:
                for name in sorted({*writes, *clear}):
                    value = writes.get(name)
                    if value is None:
                        await conn.execute(_DELETE, {"name": name})
                        continue
                    assert self._cipher is not None
                    await conn.execute(
                        _UPSERT,
                        {
                            "name": name,
                            "ciphertext": self._cipher.encrypt(value),
                            "hint": SecretStatus.from_value(value).hint,
                            "actor": actor,
                        },
                    )
                if writes or clear:
                    await AdminRepository(engine).record_audit_event(
                        action="provider_key.update",
                        actor_type="ui",
                        actor_id=actor,
                        outcome="succeeded",
                        payload={"saved": sorted(writes), "cleared": list(clear)},
                        resource_type="provider_key",
                        conn=conn,
                        **audit,
                    )
                rows = await _select_rows(conn)
            self._apply(rows)
            return self._describe()


def unreadable_provider_keys_error() -> ConfigError:
    return unreadable_error("외부 API 키")


async def rotate_provider_keys(engine: AsyncEngine, cipher: SecretCipher) -> int:
    """저장한 값을 모두 첫 번째 암호화 키로 다시 암호화하고 바꾼 개수를 돌려준다.

    하나라도 풀지 못하면 아무것도 바꾸지 않고 ``SecretDecryptError``다.
    """
    async with engine.begin() as conn:
        rows = (
            await conn.execute(
                text("SELECT name, ciphertext FROM ops.provider_keys ORDER BY name FOR UPDATE")
            )
        ).all()
        for name, ciphertext in rows:
            await conn.execute(
                text("UPDATE ops.provider_keys SET ciphertext = :c WHERE name = :n"),
                {"c": cipher.rotate(ciphertext), "n": name},
            )
    return len(rows)
