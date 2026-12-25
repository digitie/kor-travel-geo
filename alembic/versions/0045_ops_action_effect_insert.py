"""운영 콘솔 역할이 동작을 접수할 때 ``effect``도 쓰게 한다

공용 1.15.0의 동작 저장소는 ``ops.ops_action``에 행을 넣을 때 ``effect``를 함께 적는다. 이 역할의 INSERT는 열마다 주므로
권한이 없으면 화면의 모든 동작이 실패한다. 권한만 늘리므로 옛 이미지도 그대로 쓴다.

Revision ID: 0045_ops_action_effect_insert
Revises: 0044_collection_screen
Create Date: 2026-12-25
"""

from __future__ import annotations

from alembic import op

revision = "0045_ops_action_effect_insert"
down_revision = "0044_collection_screen"
branch_labels = None
depends_on = None

ROLE = "kor_travel_geo_runtime"


def _apply(statement: str) -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""DO $acl$ BEGIN
  IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{ROLE}') THEN
    {statement};
  END IF;
END $acl$""")


def upgrade() -> None:
    _apply(f'GRANT INSERT (effect) ON TABLE ops.ops_action TO "{ROLE}"')


def downgrade() -> None:
    _apply(f'REVOKE INSERT (effect) ON TABLE ops.ops_action FROM "{ROLE}"')
