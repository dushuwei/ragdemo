"""model usage tracking

Revision ID: 0002_model_usage
Revises: 0001_initial
Create Date: 2026-06-24
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_model_usage"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_usage",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("prompt_tokens", sa.Integer()),
        sa.Column("completion_tokens", sa.Integer()),
        sa.Column("total_tokens", sa.Integer()),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("error_message", sa.Text()),
    )
    op.create_index("ix_model_usage_created_at", "model_usage", ["created_at"])
    op.create_index("ix_model_usage_model", "model_usage", ["model"])
    op.create_index("ix_model_usage_status", "model_usage", ["status"])


def downgrade() -> None:
    op.drop_index("ix_model_usage_status", table_name="model_usage")
    op.drop_index("ix_model_usage_model", table_name="model_usage")
    op.drop_index("ix_model_usage_created_at", table_name="model_usage")
    op.drop_table("model_usage")
