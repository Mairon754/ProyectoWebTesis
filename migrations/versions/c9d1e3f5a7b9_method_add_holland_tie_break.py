"""method: add resolved Holland code with explicit tie-break

Revision ID: c9d1e3f5a7b9
Revises: b8c0d2e4f6a8
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa


revision = "c9d1e3f5a7b9"
down_revision = "b8c0d2e4f6a8"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "riasec_results",
        sa.Column("holland_code_resolved", sa.String(length=3), nullable=True),
    )
    op.add_column(
        "riasec_results",
        sa.Column("tie_break_level", sa.SmallInteger(), nullable=True),
    )
    op.create_check_constraint(
        "ck_riasec_results_holland_code_resolved",
        "riasec_results",
        "holland_code_resolved IS NULL OR "
        "holland_code_resolved ~ '^[RIASEC]{3}$'",
    )
    op.create_check_constraint(
        "ck_riasec_results_tie_break_level",
        "riasec_results",
        "tie_break_level IS NULL OR tie_break_level BETWEEN 0 AND 3",
    )


def downgrade():
    op.drop_constraint(
        "ck_riasec_results_tie_break_level",
        "riasec_results",
        type_="check",
    )
    op.drop_constraint(
        "ck_riasec_results_holland_code_resolved",
        "riasec_results",
        type_="check",
    )
    op.drop_column("riasec_results", "tie_break_level")
    op.drop_column("riasec_results", "holland_code_resolved")
