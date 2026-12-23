"""외부 API 키 표를 공용 저장소의 열에 맞춘다

``name``을 ``key``로 바꾸고 길이를 정한다. 저장한 암호문은 그대로 둔다. 0041의 CHECK는 이름을 주지 않아
DB가 정한 이름이므로 ``pg_constraint``에서 찾아 지운다.

열 이름이 바뀌므로 앞뒤 이미지를 함께 띄울 수 없다. 내리면 0041의 모양으로 돌아가고 저장한 키는 남는다.

Revision ID: 0042_provider_keys_common
Revises: 0041_provider_keys
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0042_provider_keys_common"
down_revision = "0041_provider_keys"
branch_labels = None
depends_on = None

DROP_CHECKS_SQL = """DO $$
DECLARE found name;
BEGIN
  FOR found IN
    SELECT conname FROM pg_constraint
    WHERE conrelid = 'ops.provider_keys'::regclass AND contype = 'c'
  LOOP
    EXECUTE format('ALTER TABLE ops.provider_keys DROP CONSTRAINT %I', found);
  END LOOP;
END $$"""

UPGRADE_SQL = (
    DROP_CHECKS_SQL,
    "ALTER TABLE ops.provider_keys RENAME COLUMN name TO key",
    """ALTER TABLE ops.provider_keys
  ALTER COLUMN key TYPE VARCHAR(64),
  ALTER COLUMN hint TYPE VARCHAR(8),
  ALTER COLUMN updated_by TYPE VARCHAR(200) USING left(updated_by, 200),
  ADD CONSTRAINT ck_provider_keys_ciphertext CHECK (ciphertext LIKE 'gAAAAA%')""",
)
DOWNGRADE_SQL = (
    DROP_CHECKS_SQL,
    "ALTER TABLE ops.provider_keys RENAME COLUMN key TO name",
    """ALTER TABLE ops.provider_keys
  ALTER COLUMN name TYPE TEXT,
  ALTER COLUMN hint TYPE TEXT,
  ALTER COLUMN updated_by TYPE TEXT,
  ADD CHECK (ciphertext LIKE 'gAAAAA%'),
  ADD CHECK (char_length(hint) = 4)""",
)


def _run(statements: tuple[str, ...]) -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in statements:
        op.execute(statement)


def upgrade() -> None:
    _run(UPGRADE_SQL)


def downgrade() -> None:
    _run(DOWNGRADE_SQL)
