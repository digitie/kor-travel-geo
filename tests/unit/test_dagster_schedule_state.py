"""T-337: the before/after check of Dagster schedule states around a deployment."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import pytest

from scripts import dagster_schedule_state as guard

if TYPE_CHECKING:
    from pathlib import Path

_URL = "http://dagster.invalid"


def _payload(**states: str) -> dict[str, object]:
    def node(location: str, items: dict[str, str]) -> dict[str, object]:
        return {
            "location": {"name": location},
            "schedules": [
                {"name": name, "scheduleState": {"status": status}}
                for name, status in items.items()
            ],
            "sensors": [{"name": "run_failure", "sensorState": {"status": "RUNNING"}}],
        }

    return {
        "data": {
            "repositoriesOrError": {
                "nodes": [node("other", {"theirs": "STOPPED"}), node(guard.LOCATION, states)]
            }
        }
    }


def _serve(monkeypatch: pytest.MonkeyPatch, *answers: dict[str, object] | None) -> None:
    """Each fetch takes the next answer; the last one repeats. ``None`` = unreachable."""
    queue = list(answers)

    def fetch(url: str, location: str) -> dict[str, str]:
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if answer is None:
            raise guard.StateError("unreachable")
        return guard.parse_states(answer, location)

    monkeypatch.setattr(guard, "fetch_states", fetch)
    monkeypatch.setattr(guard.time, "sleep", lambda _seconds: None)


def _run(out: Path, *deploy: str, wait: str = "0") -> int:
    return guard.main(["--url", _URL, "run", "--wait", wait, "--out", str(out), "--", *deploy])


def test_only_the_requested_location_is_read() -> None:
    states = guard.parse_states(_payload(scheduled_backup="RUNNING"), guard.LOCATION)
    assert states == {"schedule scheduled_backup": "RUNNING", "sensor run_failure": "RUNNING"}


@pytest.mark.parametrize("payload", [{}, {"data": None}, _payload()])
def test_an_unusable_answer_is_not_read_as_no_difference(payload: dict[str, object]) -> None:
    with pytest.raises(guard.StateError):
        guard.parse_states(payload, "missing-location")


def test_schedule_left_stopped_fails_even_if_the_deploy_succeeded(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _serve(
        monkeypatch, _payload(scheduled_backup="RUNNING"), _payload(scheduled_backup="STOPPED")
    )
    assert _run(tmp_path / "before.json", sys.executable, "-c", "pass") == 1
    assert "schedule scheduled_backup: 배포 전 RUNNING, 지금 STOPPED" in capsys.readouterr().err


def test_failed_deploy_is_still_checked_and_reported(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    same = _payload(scheduled_backup="RUNNING")
    _serve(monkeypatch, same)
    assert _run(tmp_path / "a.json", sys.executable, "-c", "raise SystemExit(7)") == 7
    _serve(monkeypatch, same, _payload(scheduled_backup="STOPPED"))
    assert _run(tmp_path / "b.json", sys.executable, "-c", "raise SystemExit(7)") == 1


def test_waits_for_the_code_server_and_ignores_added_schedules(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _serve(
        monkeypatch,
        _payload(scheduled_backup="RUNNING", drill="STOPPED"),
        None,
        _payload(scheduled_backup="RUNNING", drill="STOPPED", new="STOPPED"),
    )
    assert _run(tmp_path / "before.json", sys.executable, "-c", "pass", wait="60") == 0
    out = capsys.readouterr().out
    assert "schedule drill" in out
    assert "schedule new(STOPPED)" in out


def test_unreachable_dagster_is_an_error_not_a_pass(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _serve(monkeypatch, _payload(scheduled_backup="RUNNING"), None)
    assert _run(tmp_path / "before.json", sys.executable, "-c", "pass") == 2


def test_saved_state_is_never_overwritten_and_can_be_checked_later(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    out = tmp_path / "before.json"
    _serve(monkeypatch, _payload(scheduled_backup="RUNNING"))
    assert guard.main(["--url", _URL, "save", "--out", str(out)]) == 0
    assert guard.main(["--url", _URL, "save", "--out", str(out)]) == 2
    assert guard.main(["--url", _URL, "check", "--wait", "0", "--before", str(out)]) == 0
    _serve(monkeypatch, _payload())
    assert guard.main(["--url", _URL, "check", "--wait", "0", "--before", str(out)]) == 1


def test_deploy_does_not_start_when_the_state_cannot_be_saved(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _serve(monkeypatch, None)
    marker = tmp_path / "ran"
    code = f"open({str(marker)!r}, 'w').close()"
    assert _run(tmp_path / "before.json", sys.executable, "-c", code) == 2
    assert not marker.exists()


def test_interrupted_deploy_is_still_checked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _serve(
        monkeypatch, _payload(scheduled_backup="RUNNING"), _payload(scheduled_backup="STOPPED")
    )

    def interrupted(*_args: object, **_kwargs: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(guard.subprocess, "run", interrupted)
    assert _run(tmp_path / "before.json", "deploy") == 1
