"""T-239 scheduled backup due-check policy (pure).

``decide_scheduled_backup`` is the unit-tested core of the cron ``run-due`` trigger:
given whether scheduling is enabled, when the last scheduled backup ran, and whether one
is in progress, it decides whether to enqueue another at ``now``. ``scheduled_backup_payload``
tags the enqueued job ``retention_class='scheduled'``.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from kortravelgeo.infra.backup_schedule import (
    SCHEDULED_RETENTION_CLASS,
    decide_scheduled_backup,
    scheduled_backup_payload,
    scheduled_failure_backoff,
)
from kortravelgeo.settings import Settings

_NOW = datetime(2026, 6, 16, 12, 0, 0, tzinfo=UTC)


def _decide(**overrides: object):
    base: dict[str, object] = {
        "enabled": True,
        "last_scheduled_at": None,
        "has_active_scheduled_job": False,
        "interval_hours": 24.0,
        "keep_min": 3,
        "now": _NOW,
    }
    base.update(overrides)
    return decide_scheduled_backup(**base)  # type: ignore[arg-type]


def test_disabled_is_never_due() -> None:
    status = _decide(enabled=False, last_scheduled_at=_NOW - timedelta(days=10))
    assert status.enabled is False
    assert status.due is False
    assert status.reason == "disabled"


def test_never_run_is_due_initial() -> None:
    status = _decide(last_scheduled_at=None)
    assert status.due is True
    assert status.reason == "due_initial"
    assert status.last_scheduled_at is None
    assert status.next_due_at is None


def test_in_progress_blocks_even_when_interval_elapsed() -> None:
    status = _decide(
        last_scheduled_at=_NOW - timedelta(days=5),
        has_active_scheduled_job=True,
    )
    assert status.due is False
    assert status.reason == "in_progress"
    assert status.in_progress is True


def test_within_interval_is_not_due() -> None:
    last = _NOW - timedelta(hours=10)
    status = _decide(last_scheduled_at=last, interval_hours=24.0)
    assert status.due is False
    assert status.reason == "not_due"
    assert status.next_due_at == last + timedelta(hours=24)


def test_interval_elapsed_is_due() -> None:
    last = _NOW - timedelta(hours=25)
    status = _decide(last_scheduled_at=last, interval_hours=24.0)
    assert status.due is True
    assert status.reason == "due"
    assert status.next_due_at == last + timedelta(hours=24)


def test_exact_interval_boundary_is_due() -> None:
    last = _NOW - timedelta(hours=24)
    status = _decide(last_scheduled_at=last, interval_hours=24.0)
    assert status.due is True
    assert status.reason == "due"


def test_status_echoes_interval_and_keep_min() -> None:
    status = _decide(interval_hours=6.0, keep_min=5)
    assert status.interval_hours == 6.0
    assert status.keep_min == 5
    assert status.retention_class == SCHEDULED_RETENTION_CLASS


def test_payload_tags_scheduled_retention_class() -> None:
    payload = scheduled_backup_payload(Settings(pg_dsn="postgresql://a:b@localhost:5432/db"))
    assert payload["retention_class"] == SCHEDULED_RETENTION_CLASS
    # default profile is preserved so a scheduled backup is serving-ready by default
    assert payload["profile"] == "serving-ready"


# --- T-328: failed scheduled attempts back off 15 min → 1 h → 4 h -----------------------


@pytest.mark.parametrize(
    ("failures", "expected"),
    [
        (1, timedelta(minutes=15)),
        (2, timedelta(hours=1)),
        (3, timedelta(hours=4)),
        (63, timedelta(hours=4)),
    ],
)
def test_failure_backoff_steps(failures: int, expected: timedelta) -> None:
    assert scheduled_failure_backoff(failures) == expected


def test_due_backup_waits_out_the_backoff_after_failures() -> None:
    status = _decide(
        last_scheduled_at=_NOW - timedelta(days=2),
        consecutive_failures=2,
        last_failed_at=_NOW - timedelta(minutes=30),
    )
    assert status.due is False
    assert status.reason == "backoff"
    assert status.consecutive_failures == 2
    assert status.next_due_at == _NOW + timedelta(minutes=30)  # failed + 1 h


def test_backoff_elapsed_is_due_again() -> None:
    status = _decide(
        last_scheduled_at=_NOW - timedelta(days=2),
        consecutive_failures=3,
        last_failed_at=_NOW - timedelta(hours=4),
    )
    assert status.due is True
    assert status.reason == "due"


def test_backoff_also_holds_the_initial_backup() -> None:
    status = _decide(
        last_scheduled_at=None,
        consecutive_failures=1,
        last_failed_at=_NOW - timedelta(minutes=5),
    )
    assert status.reason == "backoff"
    assert status.next_due_at == _NOW + timedelta(minutes=10)


def test_odroid_20261203_retry_storm_is_bounded() -> None:
    """63 failures in 18 h at 15-minute retries; with backoff the same day allows ~7."""
    start = datetime(2026, 12, 3, 4, 0, tzinfo=UTC)
    end = datetime(2026, 12, 3, 22, 30, tzinfo=UTC)
    now, failures, last_failed_at, attempts = start, 0, None, 0
    while now < end:
        status = _decide(
            last_scheduled_at=start - timedelta(days=1, hours=1),
            consecutive_failures=failures,
            last_failed_at=last_failed_at,
            now=now,
        )
        if status.due:  # every attempt fails the preflight that day
            attempts += 1
            failures += 1
            last_failed_at = now
        now += timedelta(minutes=15)
    assert attempts <= 7


def test_not_due_wins_over_backoff_inside_the_interval() -> None:
    status = _decide(
        last_scheduled_at=_NOW - timedelta(hours=1),
        consecutive_failures=1,
        last_failed_at=_NOW - timedelta(minutes=1),
    )
    assert status.reason == "not_due"


def test_intended_pause_holds_a_due_backup_and_ends_by_itself() -> None:
    until = _NOW + timedelta(days=3)
    overdue: dict[str, object] = {
        "last_scheduled_at": _NOW - timedelta(days=5),
        "pause_until": until,
        "pause_reason": "disk replacement",
    }
    paused = _decide(**overdue)
    assert (paused.due, paused.reason) == (False, "paused")
    assert paused.next_due_at == until
    assert (paused.paused_until, paused.pause_reason) == (until, "disk replacement")

    resumed = _decide(**overdue, now=until)
    assert (resumed.due, resumed.reason) == (True, "due")
    assert (resumed.paused_until, resumed.pause_reason) == (None, None)


def test_pause_does_not_pull_the_next_backup_forward() -> None:
    status = _decide(
        last_scheduled_at=_NOW - timedelta(hours=1), pause_until=_NOW + timedelta(hours=2)
    )
    assert status.reason == "paused"
    assert status.next_due_at == _NOW + timedelta(hours=23)


@pytest.mark.parametrize(
    "given",
    [
        {"backup_schedule_pause_until": "2026-07-01T00:00:00+09:00"},
        {"backup_schedule_pause_reason": "disk replacement"},
        {
            "backup_schedule_pause_until": "2026-07-01T00:00:00",
            "backup_schedule_pause_reason": "no time zone",
        },
    ],
)
def test_pause_needs_a_reason_and_an_end_with_time_zone(given: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **given)  # type: ignore[arg-type]


def test_blank_pause_settings_mean_no_pause() -> None:
    settings = Settings(
        _env_file=None,
        backup_schedule_pause_until="",  # type: ignore[arg-type]
        backup_schedule_pause_reason=" ",
    )
    assert settings.backup_schedule_pause_until is None
    assert settings.backup_schedule_pause_reason is None
