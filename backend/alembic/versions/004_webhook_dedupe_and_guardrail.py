"""webhook idempotency + engagement guardrail snapshot

Revision ID: 004_webhook_dedupe_and_guardrail
Revises: 003_add_hn_github_platforms
Create Date: 2026-06-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "004_webhook_dedupe_and_guardrail"
down_revision: Union[str, None] = "003_add_hn_github_platforms"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "webhook_deliveries",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("delivery_id", sa.String(255), nullable=False),
        sa.Column("event_type", sa.String(128), nullable=True),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("provider", "delivery_id", name="uq_webhook_provider_delivery"),
    )
    op.create_index(
        "ix_webhook_deliveries_received_at",
        "webhook_deliveries",
        ["received_at"],
    )

    op.add_column(
        "engagements",
        sa.Column("guardrail_snapshot", postgresql.JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("engagements", "guardrail_snapshot")
    op.drop_index("ix_webhook_deliveries_received_at", table_name="webhook_deliveries")
    op.drop_table("webhook_deliveries")
