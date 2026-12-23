"""외부 주소 서비스 API 키의 암호문 표

관리 화면에서 저장한 VWorld·juso·우체국 키를 암호문으로만 둔다. 새 표만 만들고 기존 표는 건드리지
않는다. 앱 역할이 표를 소유하고 직접 읽고 쓴다. 운영 콘솔 역할(``kor_travel_geo_runtime``)은 이 표를
쓰지 않으므로 권한을 주지 않는다. fresh-init DDL(``src/kortravelgeo/infra/sql.py`` SCHEMA_SQL)과
``sql/ddl/001_schema.sql``에도 같은 정의가 있다.

내리면 저장한 키가 사라지고 환경 변수 값을 쓴다.

Revision ID: 0041_provider_keys
Revises: 0040_t331_region_name_idx
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0041_provider_keys"
down_revision = "0040_t331_region_name_idx"
branch_labels = None
depends_on = None

TABLE_SQL = """CREATE TABLE IF NOT EXISTS ops.provider_keys (
  name        TEXT PRIMARY KEY,
  ciphertext  TEXT NOT NULL CHECK (ciphertext LIKE 'gAAAAA%'),
  hint        TEXT CHECK (char_length(hint) = 4),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_by  TEXT
);"""


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(TABLE_SQL)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute("DROP TABLE IF EXISTS ops.provider_keys")
