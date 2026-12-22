"""Runtime settings loaded from ``KTG_*`` environment variables."""

from __future__ import annotations

import re
from ipaddress import IPv4Network, IPv6Network, ip_network
from pathlib import Path
from typing import Annotated, Literal

from kortravelcommon.origins import normalize_origin
from pydantic import (
    AliasChoices,
    AwareDatetime,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

LoadCodeAction = Literal["insert", "update", "delete"]
_PG_SEARCH_PATH_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def _canonical_origin(raw: str) -> str:
    # Geo는 명시한 HTTP도 허용하되 잘못된 항목이 하나라도 있으면 기동을 거부한다.
    origin = normalize_origin(raw, http="allow")
    if origin is None:
        raise ValueError("실시간 연결 허용 출처는 http(s)://host[:port] 형식이어야 합니다.")
    return origin


def _default_mvm_res_code_actions() -> dict[str, LoadCodeAction]:
    return {
        "31": "insert",
        "33": "insert",
        "34": "update",
        "35": "update",
        "36": "update",
        "63": "delete",
        "64": "delete",
    }


class Settings(BaseSettings):
    """Application settings shared by library, API, CLI, and loaders."""

    model_config = SettingsConfigDict(
        env_prefix="KTG_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        # 운영 콘솔 env는 Manager가 다섯 앱 공통 이름(`KT_OPS_*`)으로 렌더한다 — validation_alias로
        # 읽고, 코드·시험은 필드 이름으로 넘길 수 있게 한다.
        populate_by_name=True,
    )

    # 공용 instance(:11000, T-308). 비밀번호는 placeholder라 KTG_PG_DSN을 명시한다.
    pg_dsn: str = "postgresql+psycopg://kor_travel_geo_app:change-me@127.0.0.1:11000/kor_travel_geo"
    pg_pool_size: int = Field(default=10, ge=1)
    pg_max_overflow: int = Field(default=5, ge=0)
    pg_pool_timeout_ms: int = Field(default=1_000, ge=1)
    pg_statement_timeout_ms: int = Field(default=5_000, ge=1)
    #: PostgreSQL ``client_connection_check_interval`` for this engine's sessions (0 = server
    #: default, off). The Dagster maintenance engine turns it on so a statement whose run worker
    #: died is cancelled by the server instead of running on (G-01 follow-up b).
    pg_client_connection_check_interval_ms: int = Field(default=0, ge=0)
    pg_search_path: str = "public,x_extension"
    pg_pool_recycle_s: int = Field(default=3_600, ge=1)
    pg_prepare_threshold: int | None = Field(default=5, ge=0)
    pg_query_metrics_enabled: bool = True

    api_title: str = "kor-travel-geo"
    api_cors_origins: tuple[str, ...] = Field(default_factory=tuple)
    api_default_radius_m: int = Field(default=200, ge=1, le=2_000)
    api_max_search_size: int = Field(default=100, ge=1, le=100)
    api_max_upload_bytes: int = Field(default=2 * 1024 * 1024 * 1024, ge=1)
    api_explain_timeout_ms: int = Field(default=3_000, ge=1)
    api_max_concurrency: int | None = Field(default=None, ge=1)
    api_geocode_max_concurrency: int | None = Field(default=None, ge=1)
    api_reverse_max_concurrency: int | None = Field(default=None, ge=1)
    api_search_max_concurrency: int | None = Field(default=None, ge=1)
    api_zipcode_max_concurrency: int | None = Field(default=None, ge=1)
    api_pobox_max_concurrency: int | None = Field(default=None, ge=1)
    api_regions_max_concurrency: int | None = Field(default=None, ge=1)
    api_dataset_max_concurrency: int | None = Field(default=None, ge=1)
    api_admission_timeout_ms: int = Field(default=30_000, ge=1)
    api_readiness_timeout_ms: int = Field(default=1_000, ge=1)
    api_performance_logging_enabled: bool = False
    api_slow_request_ms: int = Field(default=500, ge=1)
    geoip_db_path: Path | None = Path("data/geoip/GeoLite2-Country.mmdb")
    geoip_gate_mode: Literal["strict", "permissive", "off"] = "strict"
    geoip_allow_cidrs: Annotated[tuple[IPv4Network | IPv6Network, ...], NoDecode] = ()
    geoip_deny_cidrs: Annotated[tuple[IPv4Network | IPv6Network, ...], NoDecode] = ()
    geoip_open_paths: Annotated[tuple[str, ...], NoDecode] = ("/v1/healthz", "/metrics")
    geoip_trusted_proxies: Annotated[tuple[IPv4Network | IPv6Network, ...], NoDecode] = ()
    geoip_audit_denials: bool = True

    # T-202: admin role gate trusts X-KTG-Actor / X-KTG-Roles headers only from
    # these reverse-proxy / admin-proxy remote addresses. Empty falls back to
    # geoip_trusted_proxies so a single trusted-proxy config can drive both gates.
    admin_trusted_proxy_cidrs: Annotated[
        tuple[IPv4Network | IPv6Network, ...], NoDecode
    ] = ()
    admin_proxy_secret: SecretStr | None = None
    #: 실행 환경. ``production``(또는 ``prod``)이면 ``admin_proxy_secret``이 없을 때 관리 요청을
    #: 신뢰하지 않는다(fail-closed, kor-travel-common AC-15). 기본은 개발 환경이다.
    environment: str = "development"

    juso_api_key: SecretStr | None = None
    juso_search_url: str = "https://business.juso.go.kr/addrlink/addrLinkApi.do"
    juso_coord_url: str = "https://business.juso.go.kr/addrlink/addrCoordApi.do"
    juso_coord_api_key: SecretStr | None = None
    vworld_api_key: SecretStr | None = None
    vworld_url: str = "https://api.vworld.kr/req/address"
    #: ``fallback='auto'``가 옛 시도 이름 주소로 VWorld를 부르는 프로세스별 하루 상한. 0이면 끈다.
    vworld_auto_daily_limit: int = Field(default=5_000, ge=0)
    #: 그 호출 한 번의 전체 시간 상한(초). 넘기면 로컬 답만 돌려준다.
    vworld_auto_timeout_seconds: float = Field(default=2.0, gt=0, le=10)
    epost_api_key: SecretStr | None = None
    epost_download_url: str = (
        "http://openapi.epost.go.kr/postal/downloadAreaCodeService/"
        "downloadAreaCodeService/getAreaCodeInfo"
    )

    cache_enabled: bool = True
    cache_ttl_days: int = Field(default=30, ge=1)
    cache_memory_max_bytes: int = Field(default=64 * 1024 * 1024, ge=0)

    log_level: str = "INFO"
    log_format: Literal["json", "console"] = "json"

    loader_data_dir: Path = Path("data")
    loader_batch_size: int = Field(default=5_000, ge=1)
    loader_temp_schema: str = "staging"
    upload_set_ttl_days: int = Field(default=30, ge=1)
    upload_set_active_grace_minutes: int = Field(default=360, ge=1)
    rustfs_enabled: bool = False
    rustfs_endpoint_url: str = "http://127.0.0.1:12101"
    rustfs_bucket: str = "kor-travel-geo"
    rustfs_region: str = "us-east-1"
    rustfs_prefix: str = "kor-travel-geo"
    rustfs_force_path_style: bool = True
    rustfs_access_key: SecretStr | None = None
    rustfs_secret_key: SecretStr | None = None
    rustfs_config_path: Path = Path("data/rustfs/config.json")
    rustfs_materialize_dir: Path = Path("data/rustfs/materialized")
    rustfs_retention_days: int = Field(default=0, ge=0)
    rustfs_local_import_roots: Annotated[tuple[Path, ...], NoDecode] = (Path("data"),)
    ops_table_stats_capture_interval_minutes: int = Field(default=0, ge=0)
    ops_table_stats_capture_limit: int = Field(default=500, ge=1, le=2_000)
    ops_table_stats_capture_on_startup: bool = False
    # T-310: 공용 instance(T-308)에서는 capture마다 모든 tenant의 pg_stat_statements 항목과
    # query text 파일을 읽는다. snapshot은 추세 관측용이라 15분 간격이면 충분하다.
    ops_pg_stat_statements_capture_interval_minutes: int = Field(default=15, ge=0)
    ops_pg_stat_statements_capture_limit: int = Field(default=20, ge=1, le=100)
    ops_pg_stat_statements_capture_on_startup: bool = True
    ops_pg_stat_statements_retention_days: int = Field(default=7, ge=1)
    # T-310: /metrics의 DB 기반 gauge(cache·load_jobs·source registry·pg_stat_statements
    # snapshot)를 scrape 경로 밖에서 갱신하는 API lifespan 주기. ``0``이면 갱신하지 않는다
    # (해당 gauge는 기동 후 값이 채워지지 않는다). scrape 자체는 DB를 조회하지 않는다.
    metrics_db_refresh_interval_seconds: float = Field(default=60.0, ge=0.0, le=3_600.0)
    ops_slow_samples_enabled: bool = False
    ops_slow_query_ms: int = Field(default=250, ge=1)
    ops_slow_sample_rate: float = Field(default=1.0, ge=0.0, le=1.0)
    ops_slow_sample_min_interval_ms: int = Field(default=1_000, ge=0)
    ops_slow_sample_queue_size: int = Field(default=1_000, ge=1, le=100_000)
    ops_slow_sample_flush_interval_ms: int = Field(default=1_000, ge=100)
    ops_slow_sample_flush_batch_size: int = Field(default=50, ge=1, le=1_000)
    ops_slow_sample_retention_days: int = Field(default=7, ge=1)
    ops_slow_sample_prune_interval_minutes: int = Field(default=60, ge=0)
    ops_slow_query_explain_enabled: bool = False
    #: 공용 운영 콘솔(T-329) 앱 비밀(32바이트 이상). 용도별 키(요청 로그 client HMAC·WS ticket·
    #: cursor 서명·동작 본문 지문)를 HMAC으로 파생한다. 없으면 요청 로그 client 해시는 프로세스마다
    #: 새 키다.
    ops_secret: SecretStr | None = None
    ops_prometheus_url: str = Field(
        default="", validation_alias=AliasChoices("KT_OPS_PROMETHEUS_URL", "KTG_OPS_PROMETHEUS_URL")
    )
    ops_resource_containers: str = (
        "kor-travel-geo-api-latest,kor-travel-geo-ui-latest,"
        "kor-travel-geo-dagster-code-server-latest,kor-travel-dagster-webserver,"
        "kor-travel-dagster-daemon"
    )
    ops_host_network: bool = True
    #: 운영 콘솔 WS `/v1/ops/live`의 `Origin` 허용 목록(관리자 화면 origin, 쉼표 구분). Manager
    #: registry가 다섯 앱 공통 이름 `KT_OPS_LIVE_ALLOWED_ORIGINS`로 렌더한다(ADR-73) — `KTG_` 접두가
    #: 없다.
    ops_live_allowed_origins: Annotated[tuple[str, ...], NoDecode] = Field(
        default_factory=tuple,
        validation_alias=AliasChoices(
            "KT_OPS_LIVE_ALLOWED_ORIGINS", "KTG_OPS_LIVE_ALLOWED_ORIGINS"
        ),
    )
    #: 운영 콘솔 앱 이름(경보 첫 줄 `[geo]`, ticket `aud`). Manager가 `KT_OPS_APP`으로 렌더한다.
    ops_app: str = Field(
        default="geo",
        pattern=r"^[a-z][a-z0-9-]{0,31}$",
        validation_alias=AliasChoices("KT_OPS_APP", "KTG_OPS_APP"),
    )
    #: 다섯 앱 공용 운영 Telegram bot·그룹(설계 Q4, Manager ADR-73 `KT_OPS_TELEGRAM_*`). 둘 다
    #: 있어야 실패 서명 경보를 보낸다.
    ops_telegram_bot_token: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("KT_OPS_TELEGRAM_BOT_TOKEN", "KTG_OPS_TELEGRAM_BOT_TOKEN"),
    )
    ops_telegram_chat_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("KT_OPS_TELEGRAM_CHAT_ID", "KTG_OPS_TELEGRAM_CHAT_ID"),
    )
    #: 운영 콘솔 조회 pool(`{ops}` REST·동작 + 실시간 채널). 기록·브리지는 따로 2+1, 브리지 leader
    #: 전용 세션 1 — 운영 몫 최대 = 이 둘의 합 + 4(기본 3+2 → 9). 합은 3 이상(재전송 동시 2 + 1).
    #: 정본은 `docs/architecture/architecture.md` "DB 연결 예산".
    ops_pg_dsn: SecretStr | None = None
    ops_pg_pool_size: int = Field(default=3, ge=1, le=8)
    ops_pg_max_overflow: int = Field(default=2, ge=0, le=8)
    #: 조회 pool에서 연결을 기다리는 상한. 넘으면 `{ops}` 조회는 503 `OPS_DB_BUSY`(problem+json).
    ops_pg_pool_timeout_ms: int = Field(default=3_000, ge=100, le=10_000)
    #: Dagster 브리지(run·step 원장 이벤트·실패 서명). 시험·오프라인 환경에서 끈다.
    ops_bridge_enabled: bool = True
    ops_slow_query_explain_timeout_ms: int = Field(default=3_000, ge=1)
    dagster_url: str = "http://127.0.0.1:12502"
    # Browser-facing Dagster URL returned to the admin UI for the iframe/links (prod =
    # the router-proxied public HTTPS domain). Empty -> fall back to `dagster_url`. NOT
    # used for backend GraphQL (that stays internal `dagster_url`, SSRF-allowlisted).
    dagster_public_url: str = ""
    dagster_graphql_url: str | None = None
    dagster_admin_api_url: str = "http://127.0.0.1:12501"
    dagster_allowed_hosts: Annotated[tuple[str, ...], NoDecode] = (
        "127.0.0.1",
        "localhost",
        "::1",
        "kor-travel-geo-dagster",
        "dagster",
    )
    dagster_request_timeout_seconds: float = Field(default=3.0, ge=0.2, le=30.0)
    # 관측 조회만 별도 예산을 둔다. 실행/취소/생존 확인의 짧은 제한은 유지한다.
    dagster_observability_timeout_seconds: float = Field(default=10.0, ge=0.2, le=20.0)
    # launchRun은 webserver가 code-server(gRPC)에서 job snapshot을 받아야 끝나므로 조회용
    # 3초로는 cold code location에서 끊긴다(T-318: 2026-09-28 첫 백업 launch가 3초 timeout으로
    # 502, run은 Dagster에서 따로 시작됐다). 조회 경로는 짧게 두고 launch만 길게 준다.
    dagster_launch_timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0)
    # Grace window (seconds) beyond one cron interval before a RUNNING schedule that
    # missed a fire is flagged ``overdue`` in the summary (T-290h). Generous by default
    # so a briefly-behind scheduler daemon does not flap the overdue banner.
    dagster_schedule_overdue_grace_seconds: int = Field(default=300, ge=0, le=86_400)
    dagster_repository_name: str = Field(default="__repository__", min_length=1)
    dagster_repository_location_name: str = Field(
        default="kortravelgeo_dagster.definitions",
        min_length=1,
    )
    # Lease TTL for executor='dagster' load_jobs (ADR-066 §5 / dagster-boundary §6). A
    # Dagster op renews this while it runs; executor-aware startup recovery keeps a job
    # 'running' only while its lease is still valid (or a live run is confirmed) and
    # fails it once the lease expires with no live-run reference. In-process jobs never
    # take a lease, so this has no effect on current behavior.
    dagster_lease_ttl_seconds: float = Field(default=300.0, ge=1.0, le=86_400.0)
    # Periodic executor-aware reconciler tick (T-290k PR2). At startup and every
    # ``dagster_reconcile_interval_seconds`` the DagsterJobReconciler converges
    # ``executor='dagster'`` load_jobs toward their real Dagster run state (GraphQL run-status
    # probe), so a job whose lease looks alive but whose run actually died is failed between
    # restarts — not only at startup. ``0`` disables the periodic tick (startup-only).
    dagster_reconcile_on_startup: bool = True
    dagster_reconcile_interval_seconds: float = Field(default=60.0, ge=0.0, le=3_600.0)
    runtime_warm_on_startup: bool = False
    runtime_warm_interval_minutes: int = Field(default=0, ge=0)
    runtime_warm_query_limit: int = Field(default=32, ge=1, le=500)
    runtime_warm_statement_timeout_ms: int = Field(default=30_000, ge=1)
    runtime_warm_prewarm_enabled: bool = False
    runtime_warm_prewarm_relations: Annotated[tuple[str, ...], NoDecode] = (
        "mv_geocode_target",
        "mv_geocode_text_search",
        "region_radius_parts",
    )
    # T-203c source upload-session janitor (doc 1차 기본값, lines ~519-525).
    source_upload_session_ttl_days: int = Field(default=7, ge=1)
    source_registration_deadline_days: int = Field(default=30, ge=1)
    source_janitor_interval_minutes: int = Field(default=0, ge=0)
    source_janitor_on_startup: bool = False
    source_janitor_session_limit: int = Field(default=500, ge=1, le=5_000)
    # T-204 RustFS reconciliation. Rolling-deep window (force a deep rehash of an
    # otherwise-unchanged object whose last deep verify is older than this) and a
    # soft storage-capacity limit used only for the preflight warning (the
    # retention POLICY itself is T-212).
    source_reconcile_rolling_deep_days: int = Field(default=30, ge=1)
    source_reconcile_object_limit: int = Field(default=50_000, ge=1, le=1_000_000)
    source_storage_capacity_limit_bytes: int | None = Field(default=None, ge=0)
    mvm_res_code_actions: dict[str, LoadCodeAction] = Field(
        default_factory=_default_mvm_res_code_actions
    )
    backup_allowed_dirs: Annotated[tuple[Path, ...], NoDecode] = (Path("data/backups"),)
    # T-236: extra allowlist for off-host backup copies (empty → reuse backup_allowed_dirs).
    backup_copy_targets: Annotated[tuple[Path, ...], NoDecode] = ()
    backup_temp_dir: Path = Path("/tmp/kor-travel-geo-backup")
    backup_default_jobs: int = Field(default=4, ge=1, le=64)
    backup_default_compression_level: int = Field(default=3, ge=1, le=19)
    backup_artifact_ttl_days: int = Field(default=30, ge=1)
    # T-228: disk-space fail-fast preflight before a backup dump starts.
    backup_space_safety_factor: float = Field(default=1.3, ge=1.0)
    backup_require_free_space_check: bool = True
    # T-328: the expected archive is never below db_size x this ratio (observed serving-ready
    # archives 0.096~0.134 of pg_database_size), whatever the previous-backup reference says.
    backup_space_min_archive_ratio: float = Field(default=0.2, ge=0.0, le=1.0)
    # T-328: free space that must REMAIN after dump + archive — the backup disk is shared
    # with the PostgreSQL data directory. Reserve = max(bytes, ratio x filesystem total).
    backup_space_min_free_reserve_bytes: int = Field(default=20 * 1024**3, ge=0)
    backup_space_min_free_reserve_ratio: float = Field(default=0.02, ge=0.0, le=0.5)
    # T-230: retention janitor keeps at least this many newest backups even if expired.
    backup_retention_keep_min: int = Field(default=3, ge=0)
    # T-239: opt-in scheduled backup. An external cron hits POST /backups/scheduled/run-due;
    # a new backup is enqueued only once interval_hours has passed since the last scheduled run.
    backup_schedule_enabled: bool = False
    backup_schedule_interval_hours: float = Field(default=24.0, gt=0.0, le=8760.0)
    # T-337: intended pause. Set both; run-due holds back until pause_until and then resumes by
    # itself, and the stale-backup alert counts from pause_until. Leave the Dagster schedule on.
    backup_schedule_pause_until: AwareDatetime | None = None
    backup_schedule_pause_reason: str | None = Field(default=None, max_length=200)
    # T-234: restore hard-fails on PG major / PostGIS major.minor mismatch unless set.
    restore_allow_version_mismatch: bool = False
    # T-235: cleanup of a partially-filled new_database target on cancel/fail.
    # quarantine (rename) | drop | keep. replace_current is never auto-cleaned.
    restore_failed_target_cleanup: str = "quarantine"
    # T-312: DB lifecycle features (hot-swap, restore drill, scratch full-load, db_restore)
    # need CREATEDB + CONNECT on the maintenance `postgres` DB. `auto` probes the connected
    # role (a dedicated superuser instance keeps everything enabled); `enabled`/`disabled`
    # force the answer without probing (e.g. `disabled` on the shared control-plane instance).
    db_lifecycle_mode: Literal["auto", "enabled", "disabled"] = "auto"
    backup_callback_allowed_hosts: Annotated[tuple[str, ...], NoDecode] = (
        "localhost",
        "127.0.0.1",
        "::1",
    )
    backup_callback_secret: SecretStr | None = None
    backup_callback_max_attempts: int = Field(default=3, ge=1, le=10)
    backup_callback_backoff_ms: int = Field(default=500, ge=0, le=60_000)
    backup_download_token_secret: SecretStr | None = None

    @field_validator("pg_dsn", mode="before")
    @classmethod
    def normalize_pg_dsn(cls, value: object) -> str:
        text = str(value)
        if text.startswith("postgresql://"):
            return text.replace("postgresql://", "postgresql+psycopg://", 1)
        return text

    @field_validator("ops_pg_dsn", mode="before")
    @classmethod
    def normalize_ops_pg_dsn(cls, value: object) -> str | None:
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        return cls.normalize_pg_dsn(value) if value else None

    @field_validator("pg_prepare_threshold", mode="before")
    @classmethod
    def normalize_pg_prepare_threshold(cls, value: object) -> int | object | None:
        if value is None or isinstance(value, int):
            return value
        text = str(value).strip().lower()
        if text in {"", "none", "null", "off", "disable", "disabled"}:
            return None
        return value

    @field_validator("pg_search_path", mode="before")
    @classmethod
    def normalize_pg_search_path(cls, value: object) -> str:
        if value is None:
            msg = "pg_search_path must not be empty"
            raise ValueError(msg)
        if isinstance(value, (list, tuple, set)):
            parts = [str(part).strip() for part in value]
        else:
            parts = [part.strip() for part in str(value).split(",")]
        normalized = [part for part in parts if part]
        if not normalized:
            msg = "pg_search_path must not be empty"
            raise ValueError(msg)
        invalid = [part for part in normalized if not _PG_SEARCH_PATH_IDENTIFIER.fullmatch(part)]
        if invalid:
            msg = f"pg_search_path contains invalid identifier: {invalid[0]!r}"
            raise ValueError(msg)
        return ",".join(normalized)

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> str:
        return str(value).upper()

    @field_validator(
        "backup_schedule_pause_until", "backup_schedule_pause_reason", mode="before"
    )
    @classmethod
    def blank_backup_pause_is_unset(cls, value: object) -> object:
        # compose passes unset variables as "".
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("backup_allowed_dirs", "backup_copy_targets", mode="before")
    @classmethod
    def normalize_backup_allowed_dirs(cls, value: object) -> tuple[Path, ...]:
        if isinstance(value, str):
            return tuple(Path(part.strip()) for part in value.split(",") if part.strip())
        if value is None:
            return ()
        if isinstance(value, (list, tuple, set)):
            return tuple(Path(part) for part in value)
        return (Path(str(value)),)

    @field_validator("rustfs_local_import_roots", mode="before")
    @classmethod
    def normalize_rustfs_local_import_roots(cls, value: object) -> tuple[Path, ...]:
        if isinstance(value, str):
            return tuple(Path(part.strip()) for part in value.split(",") if part.strip())
        if value is None:
            return ()
        if isinstance(value, (list, tuple, set)):
            return tuple(Path(part) for part in value)
        return (Path(str(value)),)

    @field_validator(
        "backup_callback_allowed_hosts",
        "dagster_allowed_hosts",
        mode="before",
    )
    @classmethod
    def normalize_backup_callback_allowed_hosts(cls, value: object) -> tuple[str, ...]:
        if isinstance(value, str):
            return tuple(part.strip().lower() for part in value.split(",") if part.strip())
        if value is None:
            return ()
        if isinstance(value, (list, tuple, set)):
            return tuple(str(part).lower() for part in value)
        return (str(value).lower(),)

    @field_validator("runtime_warm_prewarm_relations", mode="before")
    @classmethod
    def normalize_runtime_warm_prewarm_relations(cls, value: object) -> tuple[str, ...]:
        if isinstance(value, str):
            return tuple(part.strip() for part in value.split(",") if part.strip())
        if value is None:
            return ()
        if isinstance(value, (list, tuple, set)):
            return tuple(str(part).strip() for part in value if str(part).strip())
        return (str(value).strip(),)

    @field_validator(
        "geoip_allow_cidrs",
        "geoip_deny_cidrs",
        "geoip_trusted_proxies",
        "admin_trusted_proxy_cidrs",
        mode="before",
    )
    @classmethod
    def normalize_geoip_cidrs(cls, value: object) -> tuple[IPv4Network | IPv6Network, ...]:
        if value is None:
            return ()
        if isinstance(value, str):
            return tuple(
                ip_network(part.strip(), strict=False)
                for part in value.split(",")
                if part.strip()
            )
        if isinstance(value, (list, tuple, set)):
            return tuple(ip_network(str(part), strict=False) for part in value)
        return (ip_network(str(value), strict=False),)

    @field_validator("ops_live_allowed_origins", mode="before")
    @classmethod
    def normalize_ops_live_origins(cls, value: object) -> tuple[str, ...]:
        """브라우저 `Origin` 직렬화와 같은 꼴(소문자 scheme·host, 기본 포트 없음, 경로 없음)로
        맞춘다. `null`·`*`·경로가 있는 값·http(s) 밖은 거부한다(CSWSH 경계 — 설계 §10)."""
        if value is None:
            return ()
        if isinstance(value, str):
            parts = value.split(",")
        elif isinstance(value, (list, tuple, set)):
            parts = [str(v) for v in value]
        else:
            parts = [str(value)]
        return tuple(_canonical_origin(part.strip()) for part in parts if part.strip())

    @model_validator(mode="after")
    def require_backup_pause_reason_and_end(self) -> Settings:
        if (self.backup_schedule_pause_until is None) != (
            self.backup_schedule_pause_reason is None
        ):
            raise ValueError(
                "KTG_BACKUP_SCHEDULE_PAUSE_UNTIL and KTG_BACKUP_SCHEDULE_PAUSE_REASON "
                "must be set together"
            )
        return self

    @model_validator(mode="after")
    def require_ops_pool_room(self) -> Settings:
        if self.ops_pg_pool_size + self.ops_pg_max_overflow < 3:
            raise ValueError(
                "KTG_OPS_PG_POOL_SIZE + KTG_OPS_PG_MAX_OVERFLOW must be at least 3 "
                "(live replay concurrency 2 + 1)"
            )
        return self

    @field_validator("ops_secret")
    @classmethod
    def require_long_ops_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value().encode("utf-8")) < 32:
            raise ValueError("KTG_OPS_SECRET must be at least 32 bytes")
        return value

    @field_validator("geoip_open_paths", mode="before")
    @classmethod
    def normalize_geoip_open_paths(cls, value: object) -> tuple[str, ...]:
        if value is None:
            return ()
        if isinstance(value, str):
            return tuple(part.strip() for part in value.split(",") if part.strip())
        if isinstance(value, (list, tuple, set)):
            return tuple(str(part) for part in value)
        return (str(value),)

    @field_validator("geoip_db_path", mode="before")
    @classmethod
    def normalize_geoip_db_path(cls, value: object) -> Path | None:
        if value is None:
            return None
        text = str(value).strip()
        return Path(text) if text else None

    @property
    def is_production(self) -> bool:
        """``KTG_ENVIRONMENT``가 운영(``production``·``prod``)인가."""
        return self.environment.strip().lower() in {"production", "prod"}


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return a lazy singleton settings object."""

    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def set_settings(settings: Settings) -> None:
    """Override the settings singleton, primarily for tests."""

    global _settings
    _settings = settings


def reset_settings() -> None:
    """Clear the settings singleton, primarily for tests."""

    global _settings
    _settings = None
