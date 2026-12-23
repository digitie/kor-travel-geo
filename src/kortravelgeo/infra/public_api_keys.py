"""외부에 발급하는 공개 API 키.

표, 확인, 한도, 사용량은 공용(``kortravelcommon.external_keys``)이 맡는다.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from kortravelcommon.external_keys.api import (
    PublicApiKeyIssue,
    PublicApiKeyIssued,
    PublicApiKeyItem,
    PublicApiKeyUpdate,
    PublicApiKeyUsageItem,
    issued_item,
    key_item,
    usage_items,
)
from kortravelcommon.external_keys.runtime import PublicApiKeys
from kortravelcommon.external_keys.store import (
    KST,
    PublicApiKeyNotEditable,
    issue_public_api_key,
    list_public_api_keys,
    public_api_key_tables,
    public_api_key_usage,
    purge_public_api_key_usage,
    revoke_public_api_key,
    update_public_api_key,
)
from kortravelcommon.public_api_keys import hash_public_api_key
from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from kortravelgeo.exceptions import ConflictError, InvalidInputError, NotFoundError
from kortravelgeo.infra.admin_repo import AdminRepository
from kortravelgeo.settings import Settings

PUBLIC_API_KEY_TABLES = public_api_key_tables(MetaData(), schema="ops")
#: 화면이 보이는 사용량 기간과 남겨 두는 기간(일, 한국 날짜).
USAGE_SHOWN_DAYS = 30
USAGE_KEPT_DAYS = 90
_AUDITED = {"label", "key_hint", "scopes", "expires_at", "per_minute", "per_day", "sites"}


def make_public_api_keys(engine: AsyncEngine, settings: Settings) -> PublicApiKeys:
    """사용 중인 키가 하나도 없으면 환경 변수의 VWorld 키를 받는다.

    관리 화면에서 저장한 VWorld 키는 받지 않는다.
    """
    default = settings.vworld_api_key.get_secret_value().strip() if settings.vworld_api_key else ""
    return PublicApiKeys(
        engine,
        PUBLIC_API_KEY_TABLES,
        fallback_sha256=[hash_public_api_key(default)] if default else [],
    )


class PublicApiKeyRepository:
    """관리 API의 발급·바꾸기·폐기. 감사 기록과 같은 트랜잭션에서 쓴다."""

    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def list_keys(self, *, limit: int = 100) -> list[PublicApiKeyItem]:
        async with self.engine.connect() as conn:
            rows = await list_public_api_keys(conn, PUBLIC_API_KEY_TABLES, limit=limit)
        return [key_item(row) for row in rows]

    async def usage(self, key_id: str) -> list[PublicApiKeyUsageItem]:
        async with self.engine.connect() as conn:
            rows = await public_api_key_usage(
                conn, PUBLIC_API_KEY_TABLES, since=_days_ago(USAGE_SHOWN_DAYS - 1), key_id=key_id
            )
        return usage_items(rows)

    async def purge_usage(self) -> int:
        async with self.engine.begin() as conn:
            return await purge_public_api_key_usage(
                conn, PUBLIC_API_KEY_TABLES, before=_days_ago(USAGE_KEPT_DAYS)
            )

    async def issue(
        self, req: PublicApiKeyIssue, *, actor: str | None, audit: Mapping[str, Any]
    ) -> PublicApiKeyIssued:
        async with self.engine.begin() as conn:
            try:
                issued = await issue_public_api_key(
                    conn, PUBLIC_API_KEY_TABLES, created_by=actor, **req.model_dump()
                )
            except ValueError as exc:
                raise InvalidInputError(str(exc)) from None
            result = issued_item(issued)
            detail = result.item.model_dump(mode="json", include=_AUDITED)
            await self._audit(conn, "create", result.item.id, detail, actor, audit)
        return result

    async def update(
        self, key_id: str, req: PublicApiKeyUpdate, *, actor: str | None, audit: Mapping[str, Any]
    ) -> PublicApiKeyItem:
        async with self.engine.begin() as conn:
            try:
                change = await update_public_api_key(
                    conn, PUBLIC_API_KEY_TABLES, key_id, req.changes
                )
            except PublicApiKeyNotEditable as exc:
                raise ConflictError(str(exc)) from None
            except ValueError as exc:
                raise InvalidInputError(str(exc)) from None
            if change is None:
                raise _not_found()
            detail = {"key_hint": change.after.key_hint, "changed": change.changed}
            await self._audit(conn, "update", change.after.id, detail, actor, audit)
        return key_item(change.after)

    async def revoke(
        self, key_id: str, *, actor: str | None, audit: Mapping[str, Any]
    ) -> PublicApiKeyItem:
        async with self.engine.begin() as conn:
            record = await revoke_public_api_key(
                conn, PUBLIC_API_KEY_TABLES, key_id, revoked_by=actor
            )
            if record is None:
                raise _not_found()
            detail = {"key_hint": record.key_hint}
            await self._audit(conn, "revoke", record.id, detail, actor, audit)
        return key_item(record)

    async def _audit(
        self,
        conn: AsyncConnection,
        action: str,
        key_id: str,
        payload: dict[str, Any],
        actor: str | None,
        audit: Mapping[str, Any],
    ) -> None:
        await AdminRepository(self.engine).record_audit_event(
            action=f"public_api_key.{action}",
            actor_type="ui",
            actor_id=actor,
            outcome="succeeded",
            payload=payload,
            resource_type="public_api_key",
            resource_id=key_id,
            conn=conn,
            **audit,
        )


def _days_ago(days: int) -> date:
    return datetime.now(KST).date() - timedelta(days=days)


def _not_found() -> NotFoundError:
    return NotFoundError("사용 중인 공개 API 키를 찾지 못했습니다.")
