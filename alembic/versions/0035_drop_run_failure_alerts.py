"""옛 Dagster run 실패 경보 표 `ops.run_failure_alerts` 제거 (T-329)

`ops.run_failure_alerts`(T-290h, alembic `0025_t290h_run_failure_alerts`)는 Dagster
`run_failure_sensor`가 실패 run마다 한 행을 쓰고 옛 observe 라우터
(`/v1/ops/legacy-dagster/*`)가 읽던 경보 원장이었다. 공용 운영 콘솔(T-329)의 Dagster
브리지가 같은 사실을 실패 서명 표 `ops.ops_failure_signature`·`ops.ops_failure_occurrence`와
경보 전달 표 `ops.ops_alert_delivery`(alembic `0034_ops_console_bridge`)로 대체했으므로,
sensor·라우터와 함께 표를 지운다.

fresh init DDL(`infra/sql.py` SCHEMA_SQL·INDEX_SQL), `sql/ddl/001_schema.sql`,
`sql/indexes.sql`에서도 같은 표·인덱스를 뺐다(schema-drift 3곳 규칙). downgrade는
`0025_t290h_run_failure_alerts`와 같은 문장으로 표·인덱스를 다시 만든다(옛 행은 돌아오지 않는다).

Revision ID: 0035_drop_run_failure_alerts
Revises: 0034_ops_console_bridge
Create Date: 2026-12-12
"""

from __future__ import annotations

from alembic import op

revision = "0035_drop_run_failure_alerts"
down_revision = "0034_ops_console_bridge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    # 인덱스는 표와 함께 지워진다.
    op.execute("DROP TABLE IF EXISTS ops.run_failure_alerts")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(
        """
CREATE TABLE IF NOT EXISTS ops.run_failure_alerts (
  run_id          TEXT PRIMARY KEY,
  job_id          TEXT,
  job_name        TEXT,
  job_kind        TEXT,
  status          TEXT NOT NULL,
  error_code      TEXT,
  run_failed_at   TIMESTAMPTZ NOT NULL,
  recorded_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  acknowledged_at TIMESTAMPTZ
);
"""
    )
    op.execute(
        """
CREATE INDEX IF NOT EXISTS idx_ops_run_failure_alerts_unacked_recent
  ON ops.run_failure_alerts (run_failed_at DESC)
  WHERE acknowledged_at IS NULL;
"""
    )
