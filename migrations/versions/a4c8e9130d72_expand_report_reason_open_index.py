"""Expand report reasons and enforce one open report per target."""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "a4c8e9130d72"
down_revision = "321173b7c45b"
branch_labels = None
depends_on = None


OPEN_REPORT_INDEX = "uq_reports_open_reporter_target"


def upgrade() -> None:
    """Widen report reasons and add the partial open-report uniqueness rule."""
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
    """Remove the open-report rule and restore the prior reason length."""
    op.drop_index(OPEN_REPORT_INDEX, table_name="reports")

    with op.batch_alter_table("reports", schema=None) as batch_op:
        batch_op.alter_column(
            "reason",
            existing_type=sa.String(length=1000),
            type_=sa.String(length=500),
            existing_nullable=False,
        )
