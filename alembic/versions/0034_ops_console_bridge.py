"""공용 운영 콘솔 Dagster 브리지 산출 표 (T-329, common ops-console §6.1·§8)

- `ops.ops_run_summary`: 끝난 run 한 행(카탈로그 통계·job 상세 원천, 보존 90일).
- `ops.ops_failure_signature`: 실패 서명 묶음(첫·마지막 발생, 횟수, ack·mute, 보존 마지막 발생 뒤 180일).
- `ops.ops_failure_occurrence`: 서명별 발생 run(보존 90일).
- `ops.ops_alert_delivery`: 경보 전달 기록(pending → sent/failed, UNIQUE(signature, run_id, channel)).

geo 소유 DDL이라 fresh init DDL(`infra/sql.py` SCHEMA_SQL·INDEX_SQL), `sql/ddl/001_schema.sql`,
`sql/indexes.sql`에도 같은 문장이 있다(schema-drift 3곳 규칙). 문장은 이 파일에 얼린다.

Revision ID: 0034_ops_console_bridge
Revises: 0033_ops_console_ledger
Create Date: 2026-12-12
"""

from __future__ import annotations

from alembic import op

revision = "0034_ops_console_bridge"
down_revision = "0033_ops_console_ledger"
branch_labels = None
depends_on = None

UPGRADE_SQL = """
-- 공용 운영 콘솔 Dagster 브리지 산출(T-329, common ops-console §6.1·§8). geo 소유 DDL.
CREATE TABLE IF NOT EXISTS ops.ops_run_summary (
  run_id        TEXT PRIMARY KEY,
  job_key       TEXT NOT NULL,
  status        TEXT NOT NULL,
  trigger_kind  TEXT NOT NULL
                CHECK (trigger_kind IN ('schedule','sensor','action','reexecution','manual')),
  trigger_name  TEXT,
  parent_run_id TEXT,
  started_at    TIMESTAMPTZ,
  ended_at      TIMESTAMPTZ,
  duration_ms   BIGINT CHECK (duration_ms IS NULL OR duration_ms >= 0),
  signature     TEXT,
  max_cpu_pct   DOUBLE PRECISION,
  max_rss_bytes BIGINT,
  recorded_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.ops_failure_signature (
  signature       TEXT PRIMARY KEY,
  components      JSONB NOT NULL,
  job_keys        TEXT[] NOT NULL,
  first_seen_at   TIMESTAMPTZ NOT NULL,
  last_seen_at    TIMESTAMPTZ NOT NULL,
  count_total     BIGINT NOT NULL CHECK (count_total >= 1),
  last_run_id     TEXT NOT NULL,
  sample_message  TEXT,
  state           TEXT NOT NULL CHECK (state IN ('open','acked','resolved')),
  ack_by          TEXT,
  ack_at          TIMESTAMPTZ,
  ack_memo        TEXT,
  mute_until      TIMESTAMPTZ,
  last_alerted_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS ops.ops_failure_occurrence (
  run_id    TEXT PRIMARY KEY,
  signature TEXT NOT NULL REFERENCES ops.ops_failure_signature(signature) ON DELETE CASCADE,
  job_key   TEXT NOT NULL,
  at        TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS ops.ops_alert_delivery (
  delivery_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  signature       TEXT NOT NULL REFERENCES ops.ops_failure_signature(signature) ON DELETE CASCADE,
  run_id          TEXT NOT NULL,
  channel         TEXT NOT NULL,
  status          TEXT NOT NULL CHECK (status IN ('pending','sent','failed','suppressed')),
  attempts        SMALLINT NOT NULL DEFAULT 0,
  error_code      TEXT,
  next_attempt_at TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  sent_at         TIMESTAMPTZ,
  CONSTRAINT ops_alert_delivery_once UNIQUE (signature, run_id, channel)
);

CREATE INDEX IF NOT EXISTS idx_ops_run_summary_job_ended
  ON ops.ops_run_summary (job_key, ended_at DESC);
CREATE INDEX IF NOT EXISTS idx_ops_run_summary_ended
  ON ops.ops_run_summary (ended_at);
CREATE INDEX IF NOT EXISTS idx_ops_failure_signature_last_seen
  ON ops.ops_failure_signature (last_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_ops_failure_occurrence_signature_at
  ON ops.ops_failure_occurrence (signature, at DESC);
CREATE INDEX IF NOT EXISTS idx_ops_alert_delivery_due
  ON ops.ops_alert_delivery (next_attempt_at)
  WHERE status IN ('pending','failed');
"""


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute("DROP TABLE IF EXISTS ops.ops_alert_delivery")
    op.execute("DROP TABLE IF EXISTS ops.ops_failure_occurrence")
    op.execute("DROP TABLE IF EXISTS ops.ops_failure_signature")
    op.execute("DROP TABLE IF EXISTS ops.ops_run_summary")
