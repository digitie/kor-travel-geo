"""수집 화면이 쓰는 표 세 개를 만든다

- ``dagster_schedule_settings``: 화면에서 저장한 주기. Geo는 모든 일정이 잠겨 있어 비어 있다.
- ``collection_run_load``: 실행마다 쓴 CPU, 메모리, 디스크, DB
- ``collection_run_load_watch``: 실시간 화면을 보는 중인지

열은 ``kortravelcommon``의 정의를 옮긴 것이다. 운영 콘솔 역할이 있으면 조회 권한을 함께 준다. 옛 이미지는 이 표를 쓰지
않는다.

Revision ID: 0044_collection_screen
Revises: 0043_public_api_key_limits
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0044_collection_screen"
down_revision = "0043_public_api_key_limits"
branch_labels = None
depends_on = None

ROLE = "kor_travel_geo_runtime"

UPGRADE_SQL = (
    """CREATE TABLE ops.dagster_schedule_settings (
  schedule_name     VARCHAR(200) PRIMARY KEY,
  cron              VARCHAR(120),
  base_cron         VARCHAR(500) NOT NULL,
  revision          INTEGER NOT NULL,
  applied_cron      VARCHAR(500),
  applied_revision  INTEGER,
  applied_at        TIMESTAMPTZ,
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_by        VARCHAR(200) NOT NULL,
  reason            VARCHAR(500) NOT NULL,
  CONSTRAINT dagster_schedule_settings_revision_check CHECK (revision >= 1),
  CONSTRAINT dagster_schedule_settings_applied_revision_check CHECK (
    applied_revision IS NULL OR applied_revision <= revision),
  CONSTRAINT dagster_schedule_settings_applied_shape_check CHECK (
    (applied_revision IS NULL) = (applied_at IS NULL)
    AND (applied_revision IS NULL) = (applied_cron IS NULL))
)""",
    """CREATE TABLE ops.collection_run_load (
  run_id                VARCHAR(36) PRIMARY KEY,
  job_name              VARCHAR(200) NOT NULL,
  started_at            TIMESTAMPTZ NOT NULL,
  sampled_at            TIMESTAMPTZ NOT NULL,
  finished              BOOLEAN NOT NULL,
  samples               INTEGER NOT NULL,
  cpu_seconds           DOUBLE PRECISION NOT NULL,
  peak_rss_bytes        BIGINT NOT NULL,
  read_bytes            BIGINT NOT NULL,
  write_bytes           BIGINT NOT NULL,
  db_active_seconds     DOUBLE PRECISION NOT NULL,
  db_lock_seconds       DOUBLE PRECISION NOT NULL,
  db_read_bytes         BIGINT NOT NULL,
  db_wal_bytes          BIGINT NOT NULL,
  now_cpu_cores         DOUBLE PRECISION NOT NULL,
  now_rss_bytes         BIGINT NOT NULL,
  now_read_per_second   DOUBLE PRECISION NOT NULL,
  now_write_per_second  DOUBLE PRECISION NOT NULL,
  now_db_sessions       INTEGER NOT NULL,
  now_db_active         INTEGER NOT NULL,
  now_db_waiting        INTEGER NOT NULL
)""",
    """CREATE INDEX collection_run_load_job_idx
  ON ops.collection_run_load (job_name, started_at)""",
    """CREATE INDEX collection_run_load_started_idx ON ops.collection_run_load (started_at)""",
    """CREATE TABLE ops.collection_run_load_watch (
  id     SMALLINT PRIMARY KEY,
  until  TIMESTAMPTZ NOT NULL,
  CONSTRAINT collection_run_load_watch_one_row_check CHECK (id = 1)
)""",
    f"""DO $acl$ BEGIN
  IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{ROLE}') THEN
    GRANT SELECT ON TABLE ops.dagster_schedule_settings, ops.collection_run_load TO "{ROLE}";
    GRANT SELECT, INSERT, UPDATE ON TABLE ops.collection_run_load_watch TO "{ROLE}";
  END IF;
END $acl$""",
)

DOWNGRADE_SQL = (
    """DROP TABLE ops.collection_run_load_watch""",
    """DROP TABLE ops.collection_run_load""",
    """DROP TABLE ops.dagster_schedule_settings""",
)


def _run(statements: tuple[str, ...]) -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in statements:
        op.execute(statement)


def upgrade() -> None:
    _run(UPGRADE_SQL)


def downgrade() -> None:
    _run(DOWNGRADE_SQL)
