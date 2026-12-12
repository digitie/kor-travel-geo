"""run의 DB 세션을 pg_stat_activity에서 run에 대응하는 application_name(T-329, ops-console §7.2)."""

from __future__ import annotations

from kortravelgeo_dagster.resources import run_application_name


def test_run_sessions_carry_the_run_id_prefix() -> None:
    assert run_application_name("5f0c1a2b-3c4d-4e5f-8a9b-0c1d2e3f4a5b") == {
        "application_name": "dagster-run:5f0c1a2b"
    }
    assert run_application_name(None) == {}  # sensor·schedule 평가는 run이 아니다
