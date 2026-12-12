"""운영 콘솔 REST·WebSocket에 소유권 없는 Geo 런타임 역할을 부여한다."""

from __future__ import annotations

from alembic import op

revision = "0037_ops_runtime_grants"
down_revision = "0036_ops_action_requery"
branch_labels = None
depends_on = None

# 과거 revision을 재실행해도 권한이 바뀌지 않도록 여기 고정한다.
ROLE = "kor_travel_geo_runtime"
GRANTS = (
    "USAGE ON SCHEMA ops",
    "SELECT ON TABLE ops.ops_event, ops.ops_event_watermark",
    "EXECUTE ON FUNCTION ops.emit_event(text, text, text, jsonb, text, text)",
    "SELECT, INSERT, DELETE ON TABLE ops.ops_live_ticket_claim",
    "SELECT, DELETE ON TABLE ops.ops_action",
    "INSERT (actor, action_id, action, target_kind, target_id, tier, reason, params, dry_run, "
    "request_fingerprint, request_id, state, lease_until, attempt_token) ON TABLE ops.ops_action",
    "UPDATE (state, result, http_status, effect, reason_code, lease_until, attempt, attempt_token, "
    "recovered_request_id, resolved_by, resolved_request_id, updated_at) ON TABLE ops.ops_action",
    "SELECT ON TABLE ops.ops_run_summary, ops.ops_failure_signature, ops.ops_failure_occurrence, "
    "ops.ops_alert_delivery, ops.serving_releases, ops.artifacts",
    "UPDATE (state, ack_by, ack_at, ack_memo, mute_until) ON TABLE ops.ops_failure_signature",
)


def _apply(*, grant: bool) -> None:
    verb, direction = ("GRANT", "TO") if grant else ("REVOKE", "FROM")
    statements = "\n".join(f'    {verb} {acl} {direction} "{ROLE}";' for acl in GRANTS)
    # 역할 없는 로컬·샌드박스 및 기존 설치의 upgrade도 계속 지원한다.
    op.execute(f"""
DO $acl$
BEGIN
  IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{ROLE}') THEN
{statements}
  END IF;
END
$acl$
""")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    _apply(grant=True)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    _apply(grant=False)
