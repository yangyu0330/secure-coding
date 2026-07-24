"""신고 사유 길이를 늘리고 대상별 열린 신고를 하나로 제한한다."""

from alembic import op
import sqlalchemy as sa


# Alembic이 사용하는 리비전 식별자
revision = "a4c8e9130d72"
down_revision = "321173b7c45b"
branch_labels = None
depends_on = None


OPEN_REPORT_INDEX = "uq_reports_open_reporter_target"


def upgrade() -> None:
    """신고 사유 길이를 늘리고 열린 신고 부분 고유 규칙을 추가한다."""
    with op.batch_alter_table("reports", schema=None) as batch_op:
        batch_op.alter_column(
            "reason",
            existing_type=sa.String(length=500),
            type_=sa.String(length=1000),
            existing_nullable=False,
        )

    op.create_index(
        OPEN_REPORT_INDEX,
        "reports",
        ["reporter_id", "target_type", "target_id"],
        unique=True,
        sqlite_where=sa.text("status = 'OPEN'"),
        postgresql_where=sa.text("status = 'OPEN'"),
    )


def downgrade() -> None:
    """열린 신고 규칙을 제거하고 기존 신고 사유 길이로 복구한다."""
    op.drop_index(OPEN_REPORT_INDEX, table_name="reports")

    with op.batch_alter_table("reports", schema=None) as batch_op:
        batch_op.alter_column(
            "reason",
            existing_type=sa.String(length=1000),
            type_=sa.String(length=500),
            existing_nullable=False,
        )
