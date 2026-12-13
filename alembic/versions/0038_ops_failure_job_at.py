"""작업별 최근 실패 원인·건수 조회용 색인."""

from alembic import op

revision = "0038_ops_failure_job_at"
down_revision = "0037_ops_runtime_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_ops_failure_occurrence_job_at "
        "ON ops.ops_failure_occurrence (job_key, at DESC)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ops.idx_ops_failure_occurrence_job_at")
