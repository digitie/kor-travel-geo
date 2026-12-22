"""같은 연결에서 되풀이한 조회의 실행 계획 종류를 센다."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import text

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncEngine


async def region_plan_counts(engine: AsyncEngine) -> list[tuple[int, bool]]:
    """경계 표를 읽는 prepared statement마다 (generic plan 횟수, 값으로 계획한 적이 있는가).

    pool이 연결 하나만 만든 동안에만 쓴다. psycopg는 여섯 번째 실행부터 prepare하고, PostgreSQL은
    값으로 다섯 번 계획한 뒤 generic plan을 고를 수 있어 열한 번 넘게 실행해야 차이가 보인다.
    """
    assert engine.pool.checkedin() == 1  # type: ignore[attr-defined]
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT generic_plans, custom_plans FROM pg_prepared_statements"
                " WHERE statement LIKE '%tl_scco_%'"
            )
        )
        return [(row.generic_plans, row.custom_plans > 0) for row in rows]
