"""add self-service workbench datasets and runs

Revision ID: 0003_workbench
Revises: 0002_direction_metrics
"""

from alembic import op
import sqlalchemy as sa


revision = "0003_workbench"
down_revision = "0002_direction_metrics"
branch_labels = None
depends_on = None


def upgrade():
    # 0001 creates current metadata on a fresh database. The guards preserve
    # compatibility with that legacy pattern and with an older live database.
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "workbench_datasets" not in tables:
        op.create_table(
            "workbench_datasets",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("content_hash", sa.String(length=64), nullable=False),
            sa.Column("row_count", sa.Integer(), nullable=False),
            sa.Column("columns_json", sa.JSON(), nullable=False),
            sa.Column("records_json", sa.JSON(), nullable=False),
            sa.Column("suggested_mapping_json", sa.JSON(), nullable=False),
            sa.Column("quality_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_workbench_datasets_content_hash", "workbench_datasets", ["content_hash"])
        op.create_index("ix_workbench_datasets_created_at", "workbench_datasets", ["created_at"])
    if "workbench_runs" not in tables:
        op.create_table(
            "workbench_runs",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("dataset_id", sa.String(length=36), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("cutoff_date", sa.Date(), nullable=True),
            sa.Column("target", sa.String(length=16), nullable=False),
            sa.Column("champion_model", sa.String(length=64), nullable=True),
            sa.Column("mapping_json", sa.JSON(), nullable=False),
            sa.Column("config_json", sa.JSON(), nullable=False),
            sa.Column("result_json", sa.JSON(), nullable=False),
            sa.Column("error_text", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["dataset_id"], ["workbench_datasets.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_workbench_runs_dataset_id", "workbench_runs", ["dataset_id"])
        op.create_index("ix_workbench_runs_status", "workbench_runs", ["status"])
        op.create_index("ix_workbench_runs_created_at", "workbench_runs", ["created_at"])


def downgrade():
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "workbench_runs" in tables:
        op.drop_table("workbench_runs")
    if "workbench_datasets" in tables:
        op.drop_table("workbench_datasets")
