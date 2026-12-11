"""geo의 실행 예산을 common 예약·인프라 복구 계약에 연결한다."""

import logging
import re
from collections.abc import Mapping
from os import environ
from typing import Any

from dagster import SensorDefinition, job, multiprocess_executor
from kortravelcommon.dagster import RecoveryPolicy, has_active_run
from kortravelcommon.dagster_recovery import native_incarnation_recovery_sensor
from kortravelcommon.dagster_runtime import SINGLE_PROCESS_EXECUTOR
from kortravelcommon.deadline import call_with_deadline

PROJECT = "geo"
LOCATION_NAME = environ.get(
    "KTG_DAGSTER_REPOSITORY_LOCATION_NAME", "kortravelgeo_dagster.definitions"
)
LONG_JOBS = frozenset({"full_load_batch", "load_source", "db_restore", "backup_restore_drill"})
IDEMPOTENT_RETRY_JOBS = frozenset({"backup_verify"})
GEO_EXECUTOR = multiprocess_executor.configured({"max_concurrent": 1})
# run 하나 = 프로세스 하나(in-process executor)로 도는 짧은 job. multiprocess executor는 run
# worker 위에 step 자식 프로세스를 하나 더 띄워 code location을 다시 import한다. 15분 예약
# onramp(API 호출 한 번, op 본문 p50 1.5초)는 14일 동안 geo run 1,067개 중 975개였고, run마다
# step 자식 기동·import에 p50 약 27초(기동 16.7초 + step 시작까지 10.1초)를 썼다
# (2026-12-12 운영 Dagster 이벤트, 표본 82). 장시간·비멱등이거나 pg_dump 같은 자식 프로세스를
# 띄우는 job(백업·복원·적재·MV 교체)은 기동 비용이 실행 시간에 비해 작아 기존 step 프로세스
# 격리와 종료 동작을 유지한다. RetryPolicy 대기가 있는 op는 넣지 않는다(in-process에서 재시도
# 대기는 종료 요청을 막는다 — kortravelcommon.dagster_runtime).
SINGLE_PROCESS_JOBS = frozenset({"scheduled_backup_run_due"})


def native_recovery_sensors() -> list[SensorDefinition]:
    """운영에서 확인한 origin을 명시한 경우에만 STOPPED 복구 센서를 추가한다."""
    key = "KTG_DAGSTER_NATIVE_RECOVERY_REPOSITORY_ORIGIN_ID"
    origin_id = environ.get(key)
    if origin_id is None or not origin_id.strip():
        return []
    if re.fullmatch(r"[0-9a-f]{40}", origin_id) is None:
        logging.getLogger(__name__).warning(
            "%s 형식이 잘못되어 native 복구 센서를 등록하지 않습니다.", key
        )
        return []
    return [
        native_incarnation_recovery_sensor(
            name="geo_native_incarnation_recovery",
            project=PROJECT,
            location_name=LOCATION_NAME,
            repository_origin_id=origin_id,
        )
    ]


def policy_for_job(name: str) -> RecoveryPolicy:
    """전국 전체분 48시간·긴 원천/복원 24시간과 비멱등 재시도 금지를 보존한다."""
    safe_retry = name in IDEMPOTENT_RETRY_JOBS
    max_runtime = 86400 if name in LONG_JOBS else 21600
    if name == "full_load_batch":
        max_runtime = 172800
    return RecoveryPolicy(
        max_runtime_seconds=max_runtime,
        idempotent=safe_retry,
        infrastructure_retries=1 if safe_retry else 0,
    )


def executor_for_job(name: str) -> Any:
    """짧은 onramp는 in-process, 나머지는 직렬 multiprocess(``SINGLE_PROCESS_JOBS``)."""
    return SINGLE_PROCESS_EXECUTOR if name in SINGLE_PROCESS_JOBS else GEO_EXECUTOR


def geo_job(*, name: str, tags: Mapping[str, str] | None = None, **kwargs: Any) -> Any:
    """각 직접 실행·예약·API 발화에도 같은 실행 상한과 메모리 예산을 적용한다."""
    return job(
        name=name,
        tags={**(tags or {}), **policy_for_job(name).tags(project=PROJECT, job_name=name)},
        executor_def=executor_for_job(name),
        **kwargs,
    )


def schedule_eligible(job_name: str) -> Any:
    """이 location의 같은 작업이나 조회 장애가 있으면 발화를 보류한다."""

    def eligible(context: Any) -> bool:
        try:
            return not call_with_deadline(
                lambda: has_active_run(
                    context.instance,
                    job_name=job_name,
                    project=PROJECT,
                    location_name=LOCATION_NAME,
                ),
                timeout_seconds=10,
            )
        except Exception:
            context.log.warning("실행 저장소를 확인하지 못해 이번 예약 발화를 보류합니다.")
            return False

    return eligible
