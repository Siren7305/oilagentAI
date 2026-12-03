"""add auxiliary direction classification metrics

Revision ID: 0002_direction_metrics
Revises: 0001_initial
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_direction_metrics"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    # 0001 historically used Base.metadata.create_all(), so a fresh install with
    # newer model metadata can already contain these columns.
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("model_metrics")}
    if "f1_score" not in columns:
        op.add_column("model_metrics", sa.Column("f1_score", sa.Float(), nullable=True))
    if "roc_auc" not in columns:
        op.add_column("model_metrics", sa.Column("roc_auc", sa.Float(), nullable=True))


def downgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("model_metrics")}
    if "roc_auc" in columns:
        op.drop_column("model_metrics", "roc_auc")
    if "f1_score" in columns:
        op.drop_column("model_metrics", "f1_score")
