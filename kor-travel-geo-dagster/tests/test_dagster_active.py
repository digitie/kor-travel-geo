"""예약은 조회 실패 시 한 번 보류하고 다음 tick에 다시 확인한다."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

from kortravelcommon.deadline import DeadlineExceeded

from kortravelgeo_dagster.recovery import schedule_eligible


def test_schedule_deadline_and_warning() -> None:
    context = SimpleNamespace(instance=Mock(), log=Mock())
    eligible = schedule_eligible("scheduled_backup_run_due")
    with patch("kortravelcommon.dagster_active.call_with_deadline") as bounded:
        bounded.side_effect = [DeadlineExceeded("private"), False, True]
        assert not eligible(context)
        assert eligible(context)
        assert not eligible(context)
        assert [call.kwargs["timeout_seconds"] for call in bounded.call_args_list] == [10] * 3
    context.log.warning.assert_called_once_with(
        "실행 저장소를 확인하지 못해 이번 예약 발화를 보류합니다."
    )
