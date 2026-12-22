"""T-239 scheduled backup due-check trigger.

Manual backups alone mean a forgotten operator = a gap in coverage, which is exactly
the failure mode a low-reliability single-host server cannot afford. This module adds
an *idempotent* due-check: an external cron periodically hits
``POST /v1/admin/backups/scheduled/run-due`` and a new backup is enqueued only once
``backup_schedule_interval_hours`` has elapsed since the last scheduled run.

The decision (`decide_scheduled_backup`) is a pure function so the policy is unit-tested
without a database. `resolve_scheduled_backup_status` resolves the two DB inputs it needs:

1. the most recent **non-failed** ``retention_class='scheduled'`` backup artifact,
2. whether a scheduled backup job is currently ``queued``/``running``, and

3. how many scheduled attempts failed since (1), and when the latest one was (T-328).

(2) closes the enqueue→worker-start window where the artifact does not exist yet, so two
near-simultaneous triggers cannot both decide "due" and double-enqueue. The router additionally
serializes the decide+enqueue critical section under the ``BACKUP_SCHEDULE`` advisory lock.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from kortravelgeo.dto.admin import BackupCreateRequest, ScheduledBackupStatus
from kortravelgeo.infra.backup import BACKUP_ARTIFACT_TYPE
from kortravelgeo.settings import Settings

SCHEDULED_RETENTION_CLASS = "scheduled"

# T-328: wait after the n-th consecutive failed scheduled attempt (the last entry repeats).
# Failed artifacts do not count as "last scheduled", so without this a persistent failure
# was re-enqueued by every 15-minute run-due call (odroid 2026-12-03: 63 failed runs) — and
# a failure past the preflight would repeat a full dump each time.
SCHEDULED_FAILURE_BACKOFF: tuple[timedelta, ...] = (
    timedelta(minutes=15),
    timedelta(hours=1),
    timedelta(hours=4),
)


def scheduled_failure_backoff(consecutive_failures: int) -> timedelta:
    """Wait after ``consecutive_failures`` (>= 1) failed scheduled attempts in a row."""
    index = min(consecutive_failures, len(SCHEDULED_FAILURE_BACKOFF)) - 1
    return SCHEDULED_FAILURE_BACKOFF[max(index, 0)]


def decide_scheduled_backup(
    *,
    enabled: bool,
    last_scheduled_at: datetime | None,
    has_active_scheduled_job: bool,
    interval_hours: float,
    keep_min: int,
    now: datetime,
    consecutive_failures: int = 0,
    last_failed_at: datetime | None = None,
    pause_until: datetime | None = None,
    pause_reason: str | None = None,
) -> ScheduledBackupStatus:
    """Pure policy: should a scheduled backup be enqueued at ``now``?

    Order of precedence: disabled → in-progress → paused (until ``pause_until``, then it
    resumes by itself — T-337) → never-run (due) → interval elapsed, and
    a due backup is held back (``backoff``) until ``scheduled_failure_backoff`` has passed
    since the latest of ``consecutive_failures`` failed attempts (T-328).
    ``next_due_at`` is ``last_scheduled_at + interval`` (``None`` if none has ever run), or
    the end of the backoff; the ``due`` flag already encodes whether ``now`` has reached it.
    """
    interval = timedelta(hours=interval_hours)
    next_due_at = last_scheduled_at + interval if last_scheduled_at is not None else None
    paused = pause_until is not None and now < pause_until

    def status(*, due: bool, reason: str) -> ScheduledBackupStatus:
        return ScheduledBackupStatus(
            enabled=enabled,
            interval_hours=interval_hours,
            keep_min=keep_min,
            retention_class=SCHEDULED_RETENTION_CLASS,
            due=due,
            reason=reason,
            in_progress=has_active_scheduled_job,
            last_scheduled_at=last_scheduled_at,
            next_due_at=next_due_at,
            consecutive_failures=consecutive_failures,
            paused_until=pause_until if paused else None,
            pause_reason=pause_reason if paused else None,
        )

    if not enabled:
        return status(due=False, reason="disabled")
    if has_active_scheduled_job:
        return status(due=False, reason="in_progress")
    if paused:
        next_due_at = max(pause_until, next_due_at or pause_until)  # type: ignore[type-var]
        return status(due=False, reason="paused")
    if last_scheduled_at is not None and now < next_due_at:  # type: ignore[operator]
        return status(due=False, reason="not_due")
    if consecutive_failures > 0 and last_failed_at is not None:
        retry_at = last_failed_at + scheduled_failure_backoff(consecutive_failures)
        if now < retry_at:
            next_due_at = retry_at
            return status(due=False, reason="backoff")
    if last_scheduled_at is None:
        return status(due=True, reason="due_initial")
    return status(due=True, reason="due")


def scheduled_backup_payload(settings: Settings) -> dict[str, Any]:
    """Build the ``db_backup`` job payload for a cron-triggered scheduled backup.

    Uses the default backup profile/jobs/compression but tags the artifact
    ``retention_class='scheduled'`` so the retention janitor (T-230) keeps the newest
    ``keep_min`` and expires older ones once their TTL passes (it is not ``pinned``).
    """
    req = BackupCreateRequest(retention_class=SCHEDULED_RETENTION_CLASS)
    return req.model_dump(exclude_none=True)


async def _last_scheduled_backup_at(engine: AsyncEngine) -> datetime | None:
    """created_at of the most recent non-failed scheduled backup artifact."""
    async with engine.connect() as conn:
        value = await conn.scalar(
            text(
                """
SELECT created_at
  FROM ops.artifacts
 WHERE artifact_type = :artifact_type
   AND retention_class = :retention_class
   AND state <> 'failed'
 ORDER BY created_at DESC
 LIMIT 1
"""
            ),
            {
                "artifact_type": BACKUP_ARTIFACT_TYPE,
                "retention_class": SCHEDULED_RETENTION_CLASS,
            },
        )
    if not isinstance(value, datetime):
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


async def latest_available_backup_at(engine: AsyncEngine) -> datetime | None:
    """created_at of the newest backup whose archive can still be used (T-337).

    Scheduled and manual backups both count. ``created_at`` is close to the ``pg_dump`` snapshot,
    so its age is how much data a restore would lose. Expired/deleted archives are gone and do
    not count.
    """
    async with engine.connect() as conn:
        value = await conn.scalar(
            text(
                """
SELECT max(created_at)
  FROM ops.artifacts
 WHERE artifact_type = :artifact_type
   AND state = 'available'
"""
            ),
            {"artifact_type": BACKUP_ARTIFACT_TYPE},
        )
    return value if isinstance(value, datetime) else None


async def _scheduled_failures_since(
    engine: AsyncEngine, since: datetime | None
) -> tuple[int, datetime | None]:
    """(count, latest created_at) of failed scheduled backups newer than ``since`` (T-328)."""
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text(
                    """
SELECT count(*) AS failures, max(created_at) AS last_failed_at
  FROM ops.artifacts
 WHERE artifact_type = :artifact_type
   AND retention_class = :retention_class
   AND state = 'failed'
   AND (CAST(:since AS timestamptz) IS NULL OR created_at > CAST(:since AS timestamptz))
"""
                ),
                {
                    "artifact_type": BACKUP_ARTIFACT_TYPE,
                    "retention_class": SCHEDULED_RETENTION_CLASS,
                    "since": since,
                },
            )
        ).one()
    last_failed_at = row.last_failed_at
    if isinstance(last_failed_at, datetime) and last_failed_at.tzinfo is None:
        last_failed_at = last_failed_at.replace(tzinfo=UTC)
    return int(row.failures or 0), last_failed_at if isinstance(last_failed_at, datetime) else None


async def _has_active_scheduled_backup_job(engine: AsyncEngine) -> bool:
    """True if a scheduled backup job is currently queued or running."""
    async with engine.connect() as conn:
        count = await conn.scalar(
            text(
                """
SELECT count(*)
  FROM load_jobs
 WHERE kind = 'db_backup'
   AND state IN ('queued', 'running')
   AND payload ->> 'retention_class' = :retention_class
"""
            ),
            {"retention_class": SCHEDULED_RETENTION_CLASS},
        )
    return bool(count)


async def resolve_scheduled_backup_status(
    engine: AsyncEngine,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> ScheduledBackupStatus:
    """Resolve the DB inputs and compute the current scheduled-backup decision.

    Read-only — safe to call from the ``GET .../status`` endpoint and from inside the
    ``run-due`` critical section.
    """
    effective_now = now if isinstance(now, datetime) else datetime.now(UTC)
    last_scheduled_at = await _last_scheduled_backup_at(engine)
    has_active = await _has_active_scheduled_backup_job(engine)
    failures, last_failed_at = await _scheduled_failures_since(engine, last_scheduled_at)
    return decide_scheduled_backup(
        enabled=settings.backup_schedule_enabled,
        last_scheduled_at=last_scheduled_at,
        has_active_scheduled_job=has_active,
        interval_hours=settings.backup_schedule_interval_hours,
        keep_min=settings.backup_retention_keep_min,
        now=effective_now,
        consecutive_failures=failures,
        last_failed_at=last_failed_at,
        pause_until=settings.backup_schedule_pause_until,
        pause_reason=settings.backup_schedule_pause_reason,
    )
