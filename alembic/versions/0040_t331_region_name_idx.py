"""T-331/T-334 읍면동·리 이름 색인

``tl_scco_emd``·``tl_scco_li``에는 코드 PK와 도형 GIST 색인만 있어 이름으로 찾는 조회가 표 전체를
읽었다. 도형이 행 안에 있어 표가 이름보다 훨씬 크다. 코드를 함께 담은 이름 색인을 두면 지번의
법정동 조회(``infra/geocode_repo.py``)는 같은 이름의 행만 읽고, 행정구역 후보 검색
(``infra/search_repo.py``)은 도형 없이 색인만 읽는다.

일반 ``CREATE INDEX``(CONCURRENTLY 아님)다. 두 표는 SHP 적재만 쓰므로 만드는 동안 쓰기만 막히고
API 읽기는 막히지 않는다. 적재가 쓰는 중이면 5초만 기다리고 실패한다. 되돌릴 때의 ``DROP INDEX``는
기다리는 동안 뒤에 온 읽기까지 막으므로 역시 5초로 제한한다. fresh-init DDL
(``src/kortravelgeo/infra/sql.py`` INDEX_SQL)과 ``sql/indexes.sql``에도 같은 정의가 있다.

Revision ID: 0040_t331_region_name_idx
Revises: 0039_ops_action_resolution
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0040_t331_region_name_idx"
down_revision = "0039_ops_action_resolution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute("SET LOCAL statement_timeout = 0")
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_scco_emd_name "
        "ON tl_scco_emd (emd_kor_nm) INCLUDE (emd_cd);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_scco_li_name ON tl_scco_li (li_kor_nm) INCLUDE (li_cd);"
    )


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute("DROP INDEX IF EXISTS idx_scco_li_name")
    op.execute("DROP INDEX IF EXISTS idx_scco_emd_name")
