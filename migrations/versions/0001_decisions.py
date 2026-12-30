"""Create the decisions table."""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "decisions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("applicant", sa.JSON, nullable=False),
        sa.Column("prob_default", sa.Float, nullable=False),
        sa.Column("decision", sa.String(12), nullable=False),
        sa.Column("approve_below", sa.Float, nullable=False),
        sa.Column("reject_above", sa.Float, nullable=False),
        sa.Column("model_version", sa.String(12), nullable=False),
    )
    op.create_index("ix_decisions_decision", "decisions", ["decision"])


def downgrade() -> None:
    op.drop_table("decisions")
