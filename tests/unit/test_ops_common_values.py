"""공용 상태 어휘를 쓰면서 Geo의 신선도와 로그 필드는 유지한다."""

import pytest
from kortravelcommon.ops import models
from pydantic import ValidationError

from kortravelgeo.api import ops_models as geo


def test_run_and_event_contracts() -> None:
    assert geo.OpsRun.model_fields["status"].annotation == models.RunStatus
    assert geo.OpsStepAttempt.model_fields["status"].annotation == models.StepStatus
    assert geo.OpsRunEvent.model_fields["level"].annotation == models.LogLevel
    assert geo.OpsStepAttempt(n=1, status="RETRYING").started_at is None
    assert geo.OpsDependencyHealth(name="db", status="stale").checked_at is None
    with pytest.raises(ValidationError):
        geo.OpsRunStripItem.model_validate({"run_id": "r", "status": "MANAGED"})


def test_dataset_state_stays_narrow() -> None:
    props = geo.OpsDatasetItem.model_json_schema()["properties"]
    assert props["state"]["enum"] == ["fresh", "due", "stale", "failing", "unknown"]
