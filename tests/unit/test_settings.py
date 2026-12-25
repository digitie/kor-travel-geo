import pytest

from kortravelgeo.settings import Settings, get_settings, reset_settings, set_settings


def test_settings_normalize_postgresql_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_settings()
    monkeypatch.setenv("KTG_PG_DSN", "postgresql://u:p@localhost:5432/kor_travel_geo")

    settings = get_settings()

    assert settings.pg_dsn == "postgresql+psycopg://u:p@localhost:5432/kor_travel_geo"
    reset_settings()


def test_settings_default_pg_dsn_targets_shared_instance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KTG_PG_DSN", raising=False)

    settings = Settings(_env_file=None)

    # T-313: 옛 전용 instance(:12500, addr role)는 은퇴했다. 기본값은 공용 instance 앱 role이고
    # 비밀번호는 placeholder다(실제 값은 KTG_PG_DSN으로만 준다).
    assert settings.pg_dsn == (
        "postgresql+psycopg://kor_travel_geo_app:change-me@127.0.0.1:11000/kor_travel_geo"
    )


def test_settings_default_mvm_res_code_actions() -> None:
    settings = Settings()

    assert settings.mvm_res_code_actions["31"] == "insert"
    assert settings.mvm_res_code_actions["34"] == "update"
    assert settings.mvm_res_code_actions["63"] == "delete"


def test_set_settings_overrides_singleton() -> None:
    settings = Settings(api_title="custom")

    set_settings(settings)

    assert get_settings() is settings
    reset_settings()


def test_settings_defaults_match_backend_spec() -> None:
    settings = Settings()

    assert settings.pg_pool_size == 10
    assert settings.pg_max_overflow == 5
    assert settings.pg_pool_timeout_ms == 1_000
    assert settings.pg_statement_timeout_ms == 5_000
    assert settings.pg_search_path == "public,x_extension"
    assert settings.api_cors_origins == ()
    assert settings.pg_prepare_threshold == 5
    assert settings.api_default_radius_m == 200
    assert settings.api_max_upload_bytes == 2 * 1024 * 1024 * 1024
    assert settings.api_explain_timeout_ms == 3_000
    assert settings.api_max_concurrency is None
    assert settings.api_geocode_max_concurrency is None
    assert settings.api_reverse_max_concurrency is None
    assert settings.api_search_max_concurrency is None
    assert settings.api_zipcode_max_concurrency is None
    assert settings.api_pobox_max_concurrency is None
    assert settings.api_regions_max_concurrency is None
    assert settings.api_admission_timeout_ms == 30_000
    assert settings.api_readiness_timeout_ms == 1_000
    assert settings.api_performance_logging_enabled is False
    assert settings.api_slow_request_ms == 500
    assert settings.upload_set_ttl_days == 30
    assert settings.upload_set_active_grace_minutes == 360
    assert settings.ops_table_stats_capture_interval_minutes == 0
    assert settings.ops_table_stats_capture_limit == 500
    assert settings.ops_table_stats_capture_on_startup is False
    assert settings.ops_pg_stat_statements_capture_interval_minutes == 15
    assert settings.ops_pg_stat_statements_capture_limit == 20
    assert settings.ops_pg_stat_statements_capture_on_startup is True
    assert settings.ops_pg_stat_statements_retention_days == 7
    assert settings.metrics_db_refresh_interval_seconds == 60.0
    assert settings.ops_slow_samples_enabled is False
    assert settings.ops_slow_query_ms == 250
    assert settings.ops_slow_sample_rate == 1.0
    assert settings.ops_slow_sample_min_interval_ms == 1_000
    assert settings.ops_slow_sample_queue_size == 1_000
    assert settings.ops_slow_sample_flush_interval_ms == 1_000
    assert settings.ops_slow_sample_flush_batch_size == 50
    assert settings.ops_slow_query_explain_enabled is False
    assert settings.ops_slow_query_explain_timeout_ms == 3_000
    assert settings.dagster_url == "http://127.0.0.1:12502"
    assert settings.dagster_graphql_url is None
    assert settings.dagster_allowed_hosts == (
        "127.0.0.1",
        "localhost",
        "::1",
        "kor-travel-geo-dagster",
        "dagster",
    )
    assert settings.dagster_request_timeout_seconds == 3.0
    assert settings.dagster_repository_name == "__repository__"
    assert settings.dagster_repository_location_name == "kortravelgeo_dagster.definitions"
    assert settings.runtime_warm_on_startup is False
    assert settings.runtime_warm_interval_minutes == 0
    assert settings.runtime_warm_query_limit == 32
    assert settings.runtime_warm_statement_timeout_ms == 30_000
    assert settings.runtime_warm_prewarm_enabled is False
    assert settings.runtime_warm_prewarm_relations == (
        "mv_geocode_target",
        "mv_geocode_text_search",
        "region_radius_parts",
    )
    assert settings.epost_download_url == (
        "http://openapi.epost.go.kr/postal/downloadAreaCodeService/"
        "downloadAreaCodeService/getAreaCodeInfo"
    )
    assert settings.backup_allowed_dirs == (settings.loader_data_dir / "backups",)
    assert settings.backup_default_jobs == 4
    assert settings.backup_default_compression_level == 3
    assert "localhost" in settings.backup_callback_allowed_hosts
    assert settings.backup_callback_secret is None
    assert settings.backup_callback_max_attempts == 3
    assert settings.backup_callback_backoff_ms == 500
    assert settings.geoip_db_path == settings.loader_data_dir / "geoip/GeoLite2-Country.mmdb"
    assert settings.geoip_gate_mode == "strict"
    assert settings.geoip_open_paths == ("/health", "/v1/healthz", "/metrics")
    assert settings.geoip_allow_cidrs == ()
    assert settings.geoip_deny_cidrs == ()
    assert settings.geoip_trusted_proxies == ()
    assert settings.geoip_audit_denials is True


def test_settings_normalize_pg_search_path() -> None:
    settings = Settings(pg_search_path=" _ktg_t133_shadow, public ,x_extension ")

    assert settings.pg_search_path == "_ktg_t133_shadow,public,x_extension"


def test_settings_reject_invalid_pg_search_path_identifier() -> None:
    with pytest.raises(ValueError, match="pg_search_path"):
        Settings(pg_search_path="public;DROP SCHEMA public")


def test_settings_accepts_disabled_pg_prepare_threshold() -> None:
    settings = Settings(pg_prepare_threshold="none")

    assert settings.pg_prepare_threshold is None


def test_settings_normalize_backup_csv_values() -> None:
    settings = Settings(
        backup_allowed_dirs="/tmp/a,/tmp/b",
        backup_callback_allowed_hosts="localhost,internal.example",
        geoip_allow_cidrs="203.0.113.0/24,2001:db8::/32",
        geoip_trusted_proxies="127.0.0.1/32",
        geoip_open_paths="/v1/healthz,/metrics",
        dagster_allowed_hosts="127.0.0.1,dagster",
        runtime_warm_prewarm_relations="mv_geocode_target,region_radius_parts",
    )

    assert tuple(path.as_posix() for path in settings.backup_allowed_dirs) == ("/tmp/a", "/tmp/b")
    assert settings.backup_callback_allowed_hosts == ("localhost", "internal.example")
    assert str(settings.geoip_allow_cidrs[0]) == "203.0.113.0/24"
    assert str(settings.geoip_allow_cidrs[1]) == "2001:db8::/32"
    assert str(settings.geoip_trusted_proxies[0]) == "127.0.0.1/32"
    assert settings.geoip_open_paths == ("/v1/healthz", "/metrics")
    assert settings.dagster_allowed_hosts == ("127.0.0.1", "dagster")
    assert settings.runtime_warm_prewarm_relations == (
        "mv_geocode_target",
        "region_radius_parts",
    )
