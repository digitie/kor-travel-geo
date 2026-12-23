"""수집 화면이 보이는 일정의 설명과 그 화면이 쓰는 표.

Dagster 코드와 API가 함께 읽는다. Geo의 일정은 모두 운영 작업이라 화면에서 주기를 바꾸지 못한다.
주소 원천은 사람이 올려 적재하므로 일정이 없다.
"""

from __future__ import annotations

from typing import Final

from kortravelcommon.collection_load import collection_load_tables
from kortravelcommon.collection_spec import (
    INTERNAL,
    Cadence,
    CollectionCatalog,
    CollectionSpec,
    EditRule,
    Recommendation,
)
from kortravelcommon.schedule_settings import schedule_settings_table
from sqlalchemy import MetaData

__all__ = ["CATALOG", "COLLECTION_LOAD_TABLES", "SCHEDULE_CRONS", "SCHEDULE_SETTINGS_TABLE"]

SCHEDULE_CRONS: Final[dict[str, str]] = {
    "scheduled_backup": "*/15 * * * *",
    "backup_restore_drill_daily": "0 4 * * *",
    "backup_retention_janitor_daily": "0 6 * * *",
}

_LOCKED = EditRule(locked_reason="운영 작업")

CATALOG: Final = CollectionCatalog(
    specs=(
        CollectionSpec(
            schedule="scheduled_backup",
            label="DB 백업",
            kind=INTERNAL,
            provides="백업할 때가 됐는지 확인하고, 됐으면 DB를 백업한다",
            cadence=Cadence(every="설정한 백업 간격마다 한 번", mode="check"),
            recommended=Recommendation(
                cron=SCHEDULE_CRONS["scheduled_backup"],
                reason="확인은 가벼워 자주 하고, 백업 간격은 설정이 정한다",
                decided_by_owner=True,
            ),
            work_job="db_backup",
            edit=_LOCKED,
        ),
        CollectionSpec(
            schedule="backup_restore_drill_daily",
            label="백업 복원 연습",
            kind=INTERNAL,
            provides="가장 새 백업을 임시 DB에 복원해 쓸 수 있는지 확인한다",
            recommended=Recommendation(
                cron=SCHEDULE_CRONS["backup_restore_drill_daily"],
                reason="조회가 적은 새벽에 돌리고, 오래된 백업 정리보다 먼저 끝낸다",
            ),
            edit=_LOCKED,
        ),
        CollectionSpec(
            schedule="backup_retention_janitor_daily",
            label="오래된 백업 정리",
            kind=INTERNAL,
            provides="보관 기간이 지난 백업과 오래된 실행 기록을 지운다",
            recommended=Recommendation(
                cron=SCHEDULE_CRONS["backup_retention_janitor_daily"],
                reason="보관 기간이 하루 단위라 하루 한 번이면 된다",
            ),
            edit=_LOCKED,
        ),
    ),
    schedules=SCHEDULE_CRONS,
    jobs=frozenset({"db_backup"}),
)

_METADATA = MetaData()
SCHEDULE_SETTINGS_TABLE: Final = schedule_settings_table(_METADATA, schema="ops")
COLLECTION_LOAD_TABLES: Final = collection_load_tables(_METADATA, schema="ops")
