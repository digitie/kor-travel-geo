"""수집 화면의 읽기 API(보기만). 주기 변경은 붙이지 않는다."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, cast

from fastapi import APIRouter, Request
from kortravelcommon.ops.collection_console import CollectionConsole
from kortravelcommon.ops.models import OpsCollectionLive
from kortravelcommon.ops.read_router import (
    OpsReaders,
    OpsReadQuery,
    OpsReadResult,
    build_ops_read_router,
)
from kortravelcommon.ops.resource_router import can_read_resources

from kortravelgeo.infra.collection_catalog import (
    CATALOG,
    COLLECTION_LOAD_TABLES,
    SCHEDULE_SETTINGS_TABLE,
)

if TYPE_CHECKING:
    from kortravelcommon.ops.resource_reader import ResourceReader

    from kortravelgeo.api.ops_rest import OpsRest

__all__ = ["collection_console", "collection_router"]

_HOST = "odroid"
# 같은 서버의 공용 Dagster를 쓰는 앱. 겹치는 일정을 앱 이름으로 보인다.
_APP_LABELS = {
    "kortravelweather_dagster.definitions": "날씨",
    "kor-travel-transport": "교통",
}


class _Resources:
    """자원 화면의 reader를 요청할 때 얻는다. 앱이 멈출 때 닫고 다시 만들 수 있다."""

    def __init__(self, rest: OpsRest) -> None:
        self._rest = rest

    async def read(self) -> Any:
        return await self._rest.resource_reader().read()


def collection_console(rest: OpsRest) -> CollectionConsole:
    return CollectionConsole(
        CATALOG,
        location=rest.location,
        graphql=rest.raw_gql,
        engine=lambda: rest.engine,
        settings_table=SCHEDULE_SETTINGS_TABLE,
        load_tables=COLLECTION_LOAD_TABLES,
        resources=cast("ResourceReader", _Resources(rest)),
        host=_HOST,
        app_labels={rest.location: "주소", **_APP_LABELS},
    )


def collection_router(console: CollectionConsole, authenticate: Callable[..., Any]) -> APIRouter:
    readers = console.readers()

    async def live(query: OpsReadQuery) -> OpsReadResult:
        """서버 전체의 CPU와 메모리는 자원 화면과 같은 권한으로만 보인다."""
        result = await console.read_live(query)
        if not can_read_resources(query.principal.scopes):
            cast("OpsCollectionLive", result.data).server = None
        return result

    def request_id(request: Request) -> str:
        return getattr(request.state, "request_id", "") or ""

    return build_ops_read_router(
        OpsReaders(**{**readers, "collection_live": live}),
        authenticate=authenticate,
        request_id=request_id,
    )
