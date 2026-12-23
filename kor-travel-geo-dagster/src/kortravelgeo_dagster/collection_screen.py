"""수집 화면이 읽는 주기와 부하를 Dagster 쪽에서 잇는다.

- 일정은 ``SCHEDULES``에서 cron과 표시용 metadata를 받는다.
  저장한 주기는 code server가 코드를 읽을 때 한 번 읽는다.
- 부하는 code server가 자기 자식 실행을 재서 앱 DB에 쓴다.
  실행은 ``mark_run``으로 자기가 어느 실행인지 알린다.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from typing import Any

from kortravelcommon.collection_sampler import mark_current_run, start_collection_sampler
from kortravelcommon.dagster_schedule_settings import load_schedule_settings
from kortravelcommon.schedule_settings import ScheduleSetting, read_settings
from kortravelgeo.infra.collection_catalog import (
    CATALOG,
    COLLECTION_LOAD_TABLES,
    SCHEDULE_SETTINGS_TABLE,
)
from kortravelgeo.settings import Settings
from sqlalchemy import Engine, create_engine

__all__ = ["SCHEDULES", "mark_run", "start_sampler"]


@lru_cache(maxsize=1)
def _engine() -> Engine:
    """code server만 쓰는 연결 하나. DB가 느려도 코드 읽기가 오래 멈추지 않게 짧게 기다린다."""
    return create_engine(
        Settings().pg_dsn,
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={
            "connect_timeout": 3,
            "options": "-c statement_timeout=3000",
            "application_name": "geo-collection-screen",
        },
    )


def _read_saved() -> Mapping[str, ScheduleSetting]:
    with _engine().connect() as conn:
        return read_settings(conn, SCHEDULE_SETTINGS_TABLE)


SCHEDULES = load_schedule_settings(_read_saved, CATALOG.specs)


def start_sampler() -> None:
    """code server가 아니면 아무 일도 하지 않는다."""
    start_collection_sampler(_engine, COLLECTION_LOAD_TABLES)


def mark_run(context: Any) -> None:
    """실행의 자원을 만들 때 부른다. 일정 평가처럼 실행이 아닌 곳에서는 표시하지 않는다."""
    run = getattr(context, "dagster_run", None)
    if run is not None:
        mark_current_run(run.run_id, run.job_name)
