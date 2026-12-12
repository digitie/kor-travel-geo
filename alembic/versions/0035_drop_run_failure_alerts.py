"""옛 Dagster run 실패 경보 표 `ops.run_failure_alerts` 제거 (T-329)

`ops.run_failure_alerts`(T-290h, alembic `0025_t290h_run_failure_alerts`)는 Dagster
`run_failure_sensor`가 실패 run마다 한 행을 쓰고 옛 observe 라우터
(`/v1/ops/legacy-dagster/*`)가 읽던 경보 원장이었다. 공용 운영 콘솔(T-329)의 Dagster
브리지가 같은 사실을 실패 서명 표 `ops.ops_failure_signature`·`ops.ops_failure_occurrence`와
경보 전달 표 `ops.ops_alert_delivery`(alembic `0034_ops_console_bridge`)로 대체한다.
기존 미확인 실패 중 브리지가 기록하지 않은 run은 개별 서명으로 이관한다.

fresh init DDL(`infra/sql.py` SCHEMA_SQL·INDEX_SQL), `sql/ddl/001_schema.sql`,
`sql/indexes.sql`에서도 같은 표·인덱스를 뺐다(schema-drift 3곳 규칙). downgrade는
`0025_t290h_run_failure_alerts`와 같은 문장으로 표·인덱스를 다시 만들고 이관한 미확인 실패를 복원한다.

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
    op.execute(
        """
DO $migration$
BEGIN
  IF to_regclass('ops.run_failure_alerts') IS NULL THEN
    RETURN;
  END IF;
  LOCK TABLE ops.run_failure_alerts IN ACCESS EXCLUSIVE MODE;
  LOCK TABLE ops.ops_failure_signature, ops.ops_failure_occurrence
    IN SHARE ROW EXCLUSIVE MODE;

  WITH pending AS (
    SELECT a.run_id, 'legacy:' || md5(a.run_id) AS signature,
           COALESCE(NULLIF(a.job_name, ''), NULLIF(a.job_id, ''), 'unknown') AS job_key,
           a.run_failed_at
    FROM ops.run_failure_alerts AS a
    WHERE a.acknowledged_at IS NULL
      AND NOT EXISTS (SELECT 1 FROM ops.ops_failure_occurrence AS o WHERE o.run_id = a.run_id)
  ), imported AS (
    INSERT INTO ops.ops_failure_signature
      (signature, components, job_keys, first_seen_at, last_seen_at, count_total, last_run_id, state)
    SELECT signature, '{"failure_reason":"legacy_alert"}'::jsonb, ARRAY[job_key],
           run_failed_at, run_failed_at, 1, run_id, 'open'
    FROM pending
    ON CONFLICT (signature) DO NOTHING
    RETURNING signature
  )
  INSERT INTO ops.ops_failure_occurrence (run_id, signature, job_key, at)
  SELECT p.run_id, p.signature, p.job_key, p.run_failed_at
  FROM pending AS p
  JOIN imported AS i USING (signature)
  ON CONFLICT (run_id) DO NOTHING;

  DROP TABLE ops.run_failure_alerts;
END;
$migration$;
"""
    )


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
    op.execute(
        """
INSERT INTO ops.run_failure_alerts (run_id, job_name, status, run_failed_at)
SELECT o.run_id, o.job_key, 'FAILURE', o.at
FROM ops.ops_failure_occurrence AS o
JOIN ops.ops_failure_signature AS s USING (signature)
WHERE s.signature LIKE 'legacy:%' AND s.state = 'open'
ON CONFLICT (run_id) DO NOTHING
"""
    )
