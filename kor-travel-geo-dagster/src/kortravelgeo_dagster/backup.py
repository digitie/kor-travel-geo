"""Dagster scheduled-backup onramp (T-290f).

This milestone deliberately does NOT move the backup leaf into Dagster yet. The
schedule creates a Dagster run that calls the existing idempotent admin endpoint
``POST /v1/admin/backups/scheduled/run-due``. The API keeps the due decision,
advisory lock, audit event, and in-process job queue ownership until T-290g moves
``db_backup`` execution itself into Dagster.

IMPORTANT (dagster-boundary §10): this module must NOT use
``from __future__ import annotations`` — Dagster validates decorated function
annotations at runtime.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Final, cast

from dagster import (
    DefaultScheduleStatus,
    Failure,
    OpExecutionContext,
    RunRequest,
    ScheduleEvaluationContext,
    op,
    schedule,
)
from kortravelgeo.infra.collection_catalog import SCHEDULE_CRONS

from .collection_screen import SCHEDULES
from .recovery import geo_job, schedule_eligible
from .resources import op_resource

if TYPE_CHECKING:
    from .resources import DagsterAdminApiClient

__all__ = [
    "BACKUP_JOBS",
    "BACKUP_SCHEDULES",
    "JOB_ID_TAG",
    "JOB_KIND_TAG",
    "SCHEDULED_BACKUP_JOB_TAGS",
    "run_due_scheduled_backup_op",
    "scheduled_backup_run_due_job",
    "scheduled_backup_schedule",
]

SCHEDULED_BACKUP_JOB_TAGS: Final[dict[str, str]] = {
    "kor_travel_geo.job_scope": "maintenance",
    "kor_travel_geo.job_kind": "scheduled_backup_run_due",
}
"""Common tags for the scheduled-backup onramp Dagster job."""

SCHEDULED_BACKUP_TIMEZONE: Final[str] = "Asia/Seoul"

JOB_ID_TAG: Final[str] = "kor_travel_geo.job_id"
"""Dagster run tag carrying the app ``load_jobs`` id when an onramp sets it (else absent)."""

JOB_KIND_TAG: Final[str] = "kor_travel_geo.job_kind"
"""Dagster run tag carrying the job kind (e.g. ``scheduled_backup_run_due``, ``mv_refresh``)."""


@op(
    name="run_due_scheduled_backup",
    description=(
        "Call the geo admin run-due endpoint. The API decides whether a scheduled "
        "db_backup should be enqueued and keeps the advisory lock/audit boundary."
    ),
    required_resource_keys={"admin_api"},
)
async def run_due_scheduled_backup_op(context: OpExecutionContext) -> dict[str, Any]:
    """Trigger the existing scheduled-backup due-check endpoint once."""

    admin_api = cast("DagsterAdminApiClient", op_resource(context, "admin_api"))
    try:
        payload = await admin_api.run_due_scheduled_backup()
    except Exception as exc:
        # str(ReadTimeout) is empty; keep the exception type so the alert has a reason (T-318).
        raise Failure(
            description=f"scheduled backup run-due call failed: {type(exc).__name__}: {exc}",
        ) from exc

    metadata = _run_due_metadata(payload)
    context.add_output_metadata(metadata)
    if payload.get("enqueued"):
        context.log.info("scheduled backup enqueued: %s", payload.get("job_id"))
    else:
        reason = _nested_value(payload, "status", "reason") or "unknown"
        context.log.info("scheduled backup not enqueued: %s", reason)
    return payload


@geo_job(
    name="scheduled_backup_run_due",
    tags=SCHEDULED_BACKUP_JOB_TAGS,
    description=(
        "Dagster schedule onramp for scheduled backups. The job calls the existing "
        "API run-due endpoint; T-290g moves db_backup execution into Dagster."
    ),
)
def scheduled_backup_run_due_job() -> None:
    run_due_scheduled_backup_op()


@schedule(
    name="scheduled_backup",
    job=scheduled_backup_run_due_job,
    # 자주 확인해도 안전하다. 백업할 때인지는 API ``run-due``가 정한다.
    cron_schedule=SCHEDULES.cron("scheduled_backup", SCHEDULE_CRONS["scheduled_backup"]),
    metadata=SCHEDULES.metadata("scheduled_backup"),
    should_execute=SCHEDULES.should_execute(
        "scheduled_backup", also=schedule_eligible("scheduled_backup_run_due")
    ),
    execution_timezone=SCHEDULED_BACKUP_TIMEZONE,
    # D4 (dagster-shared plan): on/off state is declared in code, not toggled in the DB.
    # Prod ran this RUNNING via a DB-only toggle; a fresh shared instance would have brought
    # it up STOPPED. The API's KTG_BACKUP_SCHEDULE_ENABLED stays the due/no-op authority.
    default_status=DefaultScheduleStatus.RUNNING,
    description=(
        "Every 15 minutes, call the idempotent geo API scheduled-backup run-due "
        "endpoint. RUNNING by default; the API's KTG_BACKUP_SCHEDULE_ENABLED policy "
        "decides whether a tick actually enqueues a backup."
    ),
)
def scheduled_backup_schedule(context: ScheduleEvaluationContext) -> RunRequest:
    return _scheduled_backup_run_request(context.scheduled_execution_time)


def _scheduled_backup_run_request(scheduled_at: datetime | None) -> RunRequest:
    """Build the scheduled-backup ``RunRequest``.

    Split out of the ``@schedule`` so ``run_key`` derivation (including the
    no-scheduled-time fallback) is unit-testable without a real
    ``ScheduleEvaluationContext`` (direct schedule invocation type-checks the context).
    The ``run_key`` is the scheduled minute's ISO timestamp so Dagster dedups one run
    per tick; ``None`` when the time is unavailable.
    """
    run_key = scheduled_at.isoformat() if scheduled_at is not None else None
    return RunRequest(
        run_key=run_key,
        tags={
            **SCHEDULED_BACKUP_JOB_TAGS,
            "kor_travel_geo.schedule": "scheduled_backup",
        },
    )


BACKUP_JOBS: Final = [scheduled_backup_run_due_job]
BACKUP_SCHEDULES: Final = [scheduled_backup_schedule]


def _run_due_metadata(payload: dict[str, Any]) -> dict[str, object]:
    status = payload.get("status")
    return {
        "enqueued": bool(payload.get("enqueued")),
        "job_id": payload.get("job_id"),
        "skipped_locked": bool(payload.get("skipped_locked")),
        "due": _dict_value(status, "due"),
        "reason": _dict_value(status, "reason"),
        "next_due_at": _dict_value(status, "next_due_at"),
    }


def _nested_value(payload: dict[str, Any], key: str, nested_key: str) -> object:
    return _dict_value(payload.get(key), nested_key)


def _dict_value(value: object, key: str) -> object:
    return value.get(key) if isinstance(value, dict) else None
