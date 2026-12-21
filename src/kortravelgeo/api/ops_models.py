"""geo `{ops}` REST 응답 모델(T-329) — common UI 파이프라인 계약을 그대로 옮긴 것.

화면 payload의 정본은 common `packages/ui/src/ops-contract-pipeline.ts`(설계 §4.4~§4.8a를
snake_case로 옮긴 타입, common #122)다. common Python에 같은 모델이 생기면(§12) 이 파일은 그것으로
바뀐다. 공용 화면 부품이 geo 응답을 변환 없이 받도록 키·값 어휘를 맞춘다. 시각은 common
`Instant`(`+09:00` ISO 8601, M7), 지속 시간은 정수 `*_ms`.

geo가 더 싣는 값(백업 artifact·"Dagster에서 열기" URL·step별 줄 수)은 추가 필드라 TS 쪽은 무시한다.
"""

from __future__ import annotations

from typing import Any, Literal

from kortravelcommon.ops.log_models import (
    OpsConsoleLogs,
    OpsConsoleTimeline,
    OpsLogCounts,
    OpsTimelineHttp,
)
from kortravelcommon.ops.models import (
    Instant,
    OpsActionTarget,
    OpsAllowedAction,
    OpsInboundRequestRecord,
)
from kortravelcommon.ops.models import OpsRunTrigger as CommonRunTrigger
from pydantic import BaseModel, ConfigDict, Field

__all__ = [
    "GeoInboundRequest",
    "GeoInboundRequestList",
    "GeoLogListData",
    "GeoTimelineData",
    "OpsAlertDelivery",
    "OpsBackupArtifact",
    "OpsCatalogJob",
    "OpsCodeLocation",
    "OpsDagsterCatalog",
    "OpsDatasetItem",
    "OpsDatasetList",
    "OpsDependencyHealth",
    "OpsFailureAck",
    "OpsFailureDetail",
    "OpsFailureList",
    "OpsFailureOccurrence",
    "OpsFailureSignature",
    "OpsJobDetail",
    "OpsJobStats7d",
    "OpsLogCounts",
    "OpsOverviewAction",
    "OpsOverviewData",
    "OpsOverviewRun",
    "OpsRun",
    "OpsRunDetail",
    "OpsRunEvent",
    "OpsRunEventList",
    "OpsRunFailure",
    "OpsRunList",
    "OpsRunListItem",
    "OpsRunStripItem",
    "OpsRunTrigger",
    "OpsScheduleItem",
    "OpsScheduleList",
    "OpsStep",
    "OpsStepAttempt",
    "OpsTickSummary",
    "OpsTimelineHttp",
]

RunStatus = Literal[
    "QUEUED", "NOT_STARTED", "STARTING", "STARTED", "CANCELING", "SUCCESS", "FAILURE", "CANCELED"
]
StepStatus = Literal["PENDING", "RUNNING", "RETRYING", "SUCCEEDED", "FAILED", "SKIPPED"]
ScheduleStatus = Literal["RUNNING", "STOPPED"]
FreshnessState = Literal["fresh", "due", "stale", "failing", "unknown"]
AlertState = Literal["open", "acked", "muted", "resolved"]
DeliveryStatus = Literal["sent", "failed", "suppressed", "disabled", "pending"]
EventLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
ActionResultValue = Literal["accepted", "unchanged", "blocked", "unknown", "rejected"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GeoInboundRequest(OpsInboundRequestRecord):
    # Geo 조회 역할에 없는 열은 응답과 직렬화 스키마에서도 제외한다.
    actor: None = Field(default=None, exclude=True)
    client: None = Field(default=None, exclude=True)
    bytes_out: None = Field(default=None, exclude=True)


class GeoInboundRequestList(_Model):
    items: list[GeoInboundRequest]


# 기존 OpenAPI 구성 요소 이름을 유지한다.
class GeoLogListData(OpsConsoleLogs):
    pass


class GeoTimelineData(OpsConsoleTimeline):
    pass


# §4.4 카탈로그 -------------------------------------------------------------------
class OpsRunStripItem(_Model):
    run_id: str
    status: RunStatus
    started_at: Instant | None = None
    duration_ms: int | None = None
    src_ver: str | None = None


class OpsJobStats7d(_Model):
    runs: int
    success_rate: float | None = None
    avg_ms: int | None = None
    p95_ms: int | None = None


class OpsCatalogJob(_Model):
    job_key: str
    name: str
    label: str | None = None
    last_runs: list[OpsRunStripItem]
    stats_7d: OpsJobStats7d
    next_run_at: Instant | None = None
    schedule_names: list[str]
    open_signatures: int


class OpsCodeLocation(_Model):
    name: str
    load_status: str
    error_code: str | None = None
    updated_at: Instant | None = None
    jobs: list[OpsCatalogJob]
    asset_count: int
    schedule_count: int
    sensor_count: int
    assets_stale: int | None = None


class OpsDagsterCatalog(_Model):
    locations: list[OpsCodeLocation]
    dagster_url: str | None = Field(default=None, description="geo 추가 — 'Dagster에서 열기' 링크")


# §4.5 실행 -----------------------------------------------------------------------
class OpsRunTrigger(CommonRunTrigger):
    pass


class OpsRun(_Model):
    run_id: str
    job_key: str
    status: RunStatus
    created_at: Instant | None = None
    started_at: Instant | None = None
    ended_at: Instant | None = None
    elapsed_ms: int | None = None
    max_runtime_ms: int | None = None
    trigger: OpsRunTrigger | None = None
    parent_run_id: str | None = None
    root_run_id: str | None = None
    attempt: int | None = None
    tags: dict[str, Any]
    process: dict[str, Any] | None = None
    src_ver: str | None = None


class OpsStepAttempt(_Model):
    n: int
    started_at: Instant | None = None
    ended_at: Instant | None = None
    status: StepStatus
    error_class: str | None = None


class OpsStep(_Model):
    step_key: str
    status: StepStatus
    started_at: Instant | None = None
    ended_at: Instant | None = None
    attempts: list[OpsStepAttempt]
    src_ver: str | None = None


class OpsRunStallSummary(_Model):
    suspected: bool
    basis: str
    threshold_ms: int | None = None


class OpsRunFailure(_Model):
    reason: str
    chain: list[dict[str, Any]] = Field(
        description="바깥(run) → 안(exception) 고리. exception message는 ops:logs일 때만"
    )


class OpsBackupArtifact(_Model):
    artifact_id: str
    state: str
    display_name: str | None = None
    size_bytes: int | None = None
    download_url: str | None = None


class OpsRunDetail(_Model):
    run: OpsRun
    steps: list[OpsStep]
    stall: OpsRunStallSummary | None = None
    failure: OpsRunFailure | None = None
    signature: str | None = None
    same_signature_count_30d: int | None = None
    event_cursor: str | None = None
    allowed_actions: list[OpsAllowedAction]
    backup_artifact: OpsBackupArtifact | None = Field(default=None, description="geo 추가")
    dagster_run_url: str | None = Field(default=None, description="geo 추가")


class OpsRunEvent(_Model):
    log_id: str
    at: Instant
    level: EventLevel
    step_key: str | None = None
    event: str
    message: str | None = None


class OpsRunEventList(_Model):
    items: list[OpsRunEvent]
    step_counts: dict[str, int] = Field(default_factory=dict, description="geo 추가 — step 묶음")
    error_counts: dict[str, int] = Field(default_factory=dict, description="geo 추가")


class OpsRunListItem(_Model):
    run_id: str
    job_key: str
    status: RunStatus
    started_at: Instant | None = None
    ended_at: Instant | None = None
    duration_ms: int | None = None
    trigger: OpsRunTrigger | None = None
    signature: str | None = None


class OpsRunList(_Model):
    items: list[OpsRunListItem]


# job 상세 -----------------------------------------------------------------------
class OpsJobDetail(_Model):
    job_key: str
    name: str
    label: str | None = None
    description: str | None = None
    location: str
    policy: dict[str, Any]
    stats_7d: OpsJobStats7d | None = None
    duration_trend: list[dict[str, Any]]
    failure_causes: list[dict[str, Any]]
    failure_total: int | None = None
    trigger_distribution: list[dict[str, Any]]
    resource_usage_provided: bool = False
    resource_usage: list[dict[str, Any]] | None = None
    assets: list[dict[str, Any]]
    allowed_actions: list[OpsAllowedAction]


# §4.6 실패 서명 -------------------------------------------------------------------
class OpsFailureAck(_Model):
    by: str
    at: Instant
    memo: str | None = None


class OpsAlertDelivery(_Model):
    channel: str
    status: DeliveryStatus
    at: Instant | None = None
    error_code: str | None = None


class OpsFailureSignature(_Model):
    signature: str
    state: AlertState
    job_keys: list[str]
    reason: str
    step_key: str | None = None
    error_class: str | None = None
    sqlstate: str | None = None
    upstream: str | None = None
    first_seen_at: Instant
    last_seen_at: Instant
    count_24h: int
    count_total: int
    last_run_id: str | None = None
    sample_message: str | None = None
    ack: OpsFailureAck | None = None
    mute_until: Instant | None = None
    delivery: OpsAlertDelivery | None = None
    allowed_actions: list[OpsAllowedAction]


class OpsFailureList(_Model):
    items: list[OpsFailureSignature]


class OpsFailureOccurrence(_Model):
    run_id: str
    job_key: str
    at: Instant


class OpsFailureDetail(_Model):
    signature: OpsFailureSignature
    occurrences: list[OpsFailureOccurrence]


# §4.8a 스케줄·데이터셋 ---------------------------------------------------------------
class OpsTickSummary(_Model):
    status: str
    at: Instant | None = None
    run_id: str | None = None
    error_code: str | None = None


class OpsScheduleItem(_Model):
    name: str
    kind: Literal["schedule", "sensor"]
    job_key: str | None = None
    code_location: str | None = None
    repository: str | None = None
    status: ScheduleStatus
    default_status: ScheduleStatus | None = None
    cron: str | None = None
    timezone: str | None = None
    flags: dict[str, bool]
    holds: list[dict[str, Any]] = Field(default_factory=list)
    last_tick: OpsTickSummary | None = None
    next_tick_at: Instant | None = None
    src_ver: str
    allowed_actions: list[OpsAllowedAction]


class OpsScheduleList(_Model):
    items: list[OpsScheduleItem]


class OpsDatasetItem(_Model):
    dataset_key: str
    label: str
    state: FreshnessState
    flags: dict[str, bool]
    policy: dict[str, Any]
    actual: dict[str, Any]
    consecutive_failures: int = 0
    cooldown_until: Instant | None = None
    quota: dict[str, Any] | None = None
    completeness: dict[str, Any] | None = None
    allowed_actions: list[OpsAllowedAction] = Field(default_factory=list)


class OpsDatasetList(_Model):
    items: list[OpsDatasetItem]


# 개요 ---------------------------------------------------------------------------
class OpsOverviewRun(_Model):
    run_id: str
    job_key: str
    status: RunStatus
    started_at: Instant | None = None
    elapsed_ms: int | None = None


class OpsDependencyHealth(_Model):
    name: str
    status: Literal["ok", "stale", "unavailable"]
    checked_at: Instant | None = None
    reason: str | None = None


class OpsOverviewAction(_Model):
    action_id: str
    action: str
    target: OpsActionTarget
    result: ActionResultValue
    actor: str
    at: Instant


class OpsOverviewData(_Model):
    provided: list[str]
    open_signatures: dict[str, Any] | None = None
    running_runs: dict[str, Any] | None = None
    stalled_runs: dict[str, Any] | None = None
    sla_exceeded_datasets: dict[str, Any] | None = None
    dependencies: list[OpsDependencyHealth] | None = None
    host_pressure: list[dict[str, Any]] | None = None
    recent_actions: list[OpsOverviewAction] | None = None
