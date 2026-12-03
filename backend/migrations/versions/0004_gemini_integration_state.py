"""persist non-secret Gemini integration verification state

Revision ID: 0004_gemini_state
Revises: 0003_workbench
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_gemini_state"
down_revision = "0003_workbench"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "gemini_integration_state" in tables:
        return

    op.create_table(
        "gemini_integration_state",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("api_key_hint", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_gemini_integration_state_status",
        "gemini_integration_state",
        ["status"],
    )


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "gemini_integration_state" in tables:
        op.drop_table("gemini_integration_state")
