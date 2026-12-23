"""발급한 공개 API 키에 권한, 만료, 호출 한도, 허용 사이트와 사용량을 더한다

SQL은 ``kortravelcommon.external_keys.store.public_api_key_upgrade_sql``의 결과를 옮긴 것이다. 이미 발급한 키는
지금의 조건 그대로 쓸 수 있다.

내리면 만료, 한도, 사이트가 사라져 옛 이미지가 그 키를 제한 없이 받는다. 그래서 제한이 있는 사용 중인 키가 있으면
내리기를 멈춘다. 그 키(만료된 키도)를 먼저 폐기한다.

Revision ID: 0043_public_api_key_limits
Revises: 0042_provider_keys_common
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0043_public_api_key_limits"
down_revision = "0042_provider_keys_common"
branch_labels = None
depends_on = None

UPGRADE_SQL = (
    """ALTER TABLE ops.public_api_keys
  ADD COLUMN scopes text[] NOT NULL DEFAULT ARRAY['public:read'],
  ADD COLUMN expires_at timestamptz,
  ADD COLUMN per_minute integer,
  ADD COLUMN per_day integer,
  ADD COLUMN sites text[],
  ADD CONSTRAINT ck_public_api_keys_scopes CHECK (
    array_to_string(scopes, ',', '') ~ '^public:[a-z0-9:._-]{1,57}(,public:[a-z0-9:._-]{1,57})*$'),
  ADD CONSTRAINT ck_public_api_keys_limits CHECK (per_minute > 0 AND per_day > 0)""",
    """CREATE TABLE ops.public_api_keys_counters (
  key_id uuid PRIMARY KEY,
  last_used_at timestamptz NOT NULL,
  day date NOT NULL,
  day_count bigint NOT NULL,
  minute timestamptz NOT NULL,
  minute_count integer NOT NULL
) WITH (fillfactor = 50)""",
    """CREATE TABLE ops.public_api_keys_usage (
  key_id uuid NOT NULL,
  day date NOT NULL,
  operation text NOT NULL,
  requests bigint NOT NULL,
  limited bigint NOT NULL,
  PRIMARY KEY (key_id, day, operation)
) WITH (fillfactor = 80)""",
    """CREATE INDEX public_api_keys_usage_day_idx ON ops.public_api_keys_usage (day)""",
)

DOWNGRADE_SQL = (
    """DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM ops.public_api_keys WHERE state = 'active' AND (expires_at IS NOT NULL
      OR per_minute IS NOT NULL OR per_day IS NOT NULL OR cardinality(sites) > 0
      OR scopes <> ARRAY['public:read'])) THEN
    RAISE EXCEPTION '제한이 있는 키를 먼저 폐기하세요(만료된 키도)';
  END IF;
END $$""",
    """DROP TABLE ops.public_api_keys_usage""",
    """DROP TABLE ops.public_api_keys_counters""",
    """ALTER TABLE ops.public_api_keys
  DROP CONSTRAINT ck_public_api_keys_limits, DROP CONSTRAINT ck_public_api_keys_scopes,
  DROP COLUMN sites, DROP COLUMN per_day, DROP COLUMN per_minute,
  DROP COLUMN expires_at, DROP COLUMN scopes""",
)


def _run(statements: tuple[str, ...]) -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in statements:
        op.execute(statement)


def upgrade() -> None:
    _run(UPGRADE_SQL)


def downgrade() -> None:
    _run(DOWNGRADE_SQL)
