"""Geo 운영 콘솔 REST·WebSocket의 DB 권한. 소유 역할로 적용한다."""

# Common 0.1.0.dev10 원장·동작 저장소에서 이 pool이 사용하는 부분과 Geo 조회·동작 권한.
# 보존 삭제, 원장 내부 표·시퀀스, 기록 쓰기와 브리지 쓰기는 이 pool에 부여하지 않는다.
RUNTIME_ROLE = "kor_travel_geo_runtime"
RUNTIME_GRANTS = (
    "USAGE ON SCHEMA ops",
    "SELECT ON TABLE ops.ops_event, ops.ops_event_watermark",
    "EXECUTE ON FUNCTION ops.emit_event(text, text, text, jsonb, text, text)",
    "SELECT, INSERT, DELETE ON TABLE ops.ops_live_ticket_claim",
    "SELECT (log_id, at, level, logger, event, message, request_id, run_id) ON TABLE ops.ops_log",
    "SELECT (request_log_id, request_id, at, method, route, status, duration_ms, error_code) "
    "ON TABLE ops.ops_request_log",
    "SELECT (call_id, request_id, started_at, target, method, status, duration_ms, "
    "direction, error_class) "
    "ON TABLE ops.ops_call_log",
    "SELECT, DELETE ON TABLE ops.ops_action",
    "INSERT (actor, action_id, action, target_kind, target_id, tier, reason, params, dry_run, "
    "request_fingerprint, request_id, state, lease_until, attempt_token, effect) "
    "ON TABLE ops.ops_action",
    "UPDATE (state, result, http_status, effect, reason_code, lease_until, attempt, attempt_token, "
    "recovered_request_id, resolved_by, resolved_request_id, updated_at) ON TABLE ops.ops_action",
    "SELECT ON TABLE ops.ops_run_summary, ops.ops_failure_signature, ops.ops_failure_occurrence, "
    "ops.ops_alert_delivery, ops.serving_releases, ops.artifacts",
    "UPDATE (state, ack_by, ack_at, ack_memo, mute_until) ON TABLE ops.ops_failure_signature",
    # 수집 화면(0044). 보는 동안 watch 한 행만 쓴다.
    "SELECT ON TABLE ops.dagster_schedule_settings, ops.collection_run_load",
    "SELECT, INSERT, UPDATE ON TABLE ops.collection_run_load_watch",
)
