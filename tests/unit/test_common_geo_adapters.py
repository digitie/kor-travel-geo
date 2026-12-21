"""Geo owns readiness thresholds, public validation errors and gauge fallback policy."""

from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from kortravelcommon import pool_status
from kortravelcommon.geo_data_version import DATA_TOKEN_PATTERN
from pydantic import ValidationError

from kortravelgeo.api.routers import healthz
from kortravelgeo.core.dataset_version import DATA_TOKEN_RE
from kortravelgeo.dto.admin import ServingRelease
from kortravelgeo.dto.v2 import DatasetRef, DatasetVersionEntry
from kortravelgeo.infra import metrics
from kortravelgeo.settings import Settings


def test_dd1_schema_and_validation_across_public_and_admin_models() -> None:
    version = "dv1-" + "a" * 32
    stamp = "2026-12-21T00:00:00Z"
    token = "dd1-" + "0123456789abcdef" * 2
    assert DATA_TOKEN_RE.pattern == DATA_TOKEN_PATTERN == r"^dd1-[0-9a-f]{32}$"
    for model, fields in (
        (DatasetRef, {"version_token": version}),
        (
            DatasetVersionEntry,
            {"version_token": version, "activated_at": stamp, "change_type": "full"},
        ),
        (
            ServingRelease,
            {
                "serving_release_id": "r",
                "dataset_snapshot_id": "s",
                "state": "active",
                "release_kind": "full_load",
                "created_at": stamp,
            },
        ),
    ):
        schema = model.model_json_schema()["properties"]["data_token"]
        assert schema["anyOf"] == [
            {"pattern": DATA_TOKEN_PATTERN, "type": "string"},
            {"type": "null"},
        ]
        assert "data_token" not in model.model_validate(fields).model_dump(exclude_none=True)
        assert model.model_validate({**fields, "data_token": token}).data_token == token
        for bad in (version, token.upper(), token[:-1], token + "\n"):
            with pytest.raises(ValidationError) as caught:
                model.model_validate({**fields, "data_token": bad})
            (error,) = caught.value.errors()
            assert error["loc"] == ("data_token",)
            assert error["type"] == "string_pattern_mismatch"


def test_pool_observation_and_geo_fallbacks(monkeypatch: pytest.MonkeyPatch) -> None:
    observe = Mock(wraps=pool_status.read_pool_status)
    monkeypatch.setattr(pool_status, "read_pool_status", observe)
    pool = Mock()
    pool.size.return_value = 10
    pool.checkedin.return_value = 1
    pool.checkedout.return_value = 8
    pool.overflow.return_value = -1
    engine = SimpleNamespace(sync_engine=SimpleNamespace(pool=pool))
    settings = Settings(pg_pool_size=10, pg_max_overflow=0)
    component = healthz._pool_component(engine, settings)
    assert component.status == "degraded"
    assert component.detail["overflow"] == -1
    assert component.detail["utilization"] == 0.8
    observe.assert_called_once_with(pool)
    pool.overflow.side_effect = RuntimeError("private")
    component = healthz._pool_component(engine, settings)
    assert component.status == "degraded"
    assert component.detail["overflow"] is None
    pool.overflow.side_effect = None
    pool.checkedin.side_effect = RuntimeError("private")
    pool.checkedout.return_value = True
    component = healthz._pool_component(engine, settings)
    assert component.status == "unknown" and component.detail == {}

    size, idle, used, overflow = Mock(), Mock(), Mock(), Mock()
    monkeypatch.setattr(metrics, "PG_POOL_SIZE", size)
    monkeypatch.setattr(metrics, "PG_POOL_CHECKED_IN", idle)
    monkeypatch.setattr(metrics, "PG_POOL_CHECKED_OUT", used)
    monkeypatch.setattr(metrics, "PG_POOL_OVERFLOW", overflow)
    gauges = {key: Mock() for key in ("size", "checkedin", "checkedout", "overflow")}
    monkeypatch.setattr(metrics, "OPS_POOL_GAUGES", gauges)
    observe.reset_mock()
    metrics.refresh_db_pool_metrics(engine)
    metrics.refresh_db_pool_metrics(None)
    size.set.assert_called_once_with(10.0)
    idle.set.assert_not_called()
    used.set.assert_not_called()
    overflow.set.assert_called_once_with(0.0)
    metrics.refresh_ops_pool_metrics(None, engine)
    for gauge in gauges.values():
        assert gauge.labels.call_args_list == [call(pool="ops"), call(pool="ops_writer")]
    assert gauges["size"].labels.return_value.set.call_args_list == [call(0), call(10.0)]
    assert gauges["overflow"].labels.return_value.set.call_args_list == [call(0), call(0.0)]
    for key in ("checkedin", "checkedout"):
        gauges[key].labels.return_value.set.assert_called_once_with(0)
    assert observe.call_args_list.count(call(pool)) == 2
    pool.connect.assert_not_called()
