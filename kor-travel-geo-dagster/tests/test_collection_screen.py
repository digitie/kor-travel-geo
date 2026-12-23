"""수집 화면이 읽는 일정 표시, 저장한 주기, 실행 표시."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from dagster import build_init_resource_context
from kortravelcommon.collection_spec import check_collections
from kortravelcommon.dagster_schedule_settings import (
    DEFAULT_CRON_KEY,
    LABEL_KEY,
    SOURCE_KEY,
    load_schedule_settings,
)
from kortravelgeo.infra.collection_catalog import CATALOG, SCHEDULE_CRONS

from kortravelgeo_dagster import collection_screen, resources
from kortravelgeo_dagster.definitions import defs

if TYPE_CHECKING:
    from kortravelcommon.schedule_settings import ScheduleSetting


def test_every_schedule_is_described_and_carries_its_label() -> None:
    assert check_collections(CATALOG) == []
    labels = {spec.schedule: spec.label for spec in CATALOG.specs}
    assert {job.name for job in defs.resolve_all_job_defs()} >= CATALOG.jobs
    schedules = defs.get_repository_def().schedule_defs
    assert {schedule.name for schedule in schedules} == labels.keys() == SCHEDULE_CRONS.keys()
    for schedule in schedules:
        assert schedule.cron_schedule == SCHEDULE_CRONS[schedule.name]
        found = {key: value.value for key, value in schedule.metadata.items()}
        assert found[LABEL_KEY] == labels[schedule.name]
        assert found[DEFAULT_CRON_KEY] == schedule.cron_schedule
        assert found[SOURCE_KEY] == "default"


@pytest.mark.parametrize("broken", [False, True])
def test_locked_schedules_ignore_stored_crons_and_run_without_the_db(broken: bool) -> None:
    setting = SimpleNamespace(cron="0 3 * * *", base_cron="*/15 * * * *", revision=1)

    def read() -> dict[str, ScheduleSetting]:
        if broken:
            raise OSError
        return dict.fromkeys(SCHEDULE_CRONS, setting)  # type: ignore[misc]

    loaded = load_schedule_settings(
        read, CATALOG.specs, is_code_server=lambda: True, sleep=lambda _: None
    )
    for name, cron in SCHEDULE_CRONS.items():
        assert loaded.cron(name, cron) == cron
        assert loaded.should_execute(name, also=lambda _: True)(None)


def test_importing_definitions_does_not_open_the_db() -> None:
    # 시험과 실행 프로세스는 code server가 아니므로 앱 DB를 읽지 않는다.
    assert collection_screen._engine.cache_info().currsize == 0


def test_a_run_marks_itself_but_a_schedule_tick_does_not(monkeypatch: pytest.MonkeyPatch) -> None:
    marked: list[Any] = []
    monkeypatch.setattr(collection_screen, "mark_current_run", lambda *args: marked.append(args))
    monkeypatch.setenv("KTG_DAGSTER_ADMIN_API_URL", "http://geo-api.internal:12501")
    resources.admin_api_resource(build_init_resource_context())
    assert marked == []
    collection_screen.mark_run(
        SimpleNamespace(dagster_run=SimpleNamespace(run_id="r1", job_name="backup_verify"))
    )
    assert marked == [("r1", "backup_verify")]
