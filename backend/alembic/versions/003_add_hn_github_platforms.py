"""add hackernews + github to platform_type enum

Revision ID: 003_add_hn_github_platforms
Revises: 002_market_intelligence_layer
Create Date: 2026-06-02
"""

from typing import Sequence, Union

from alembic import op


revision: str = "003_add_hn_github_platforms"
down_revision: Union[str, None] = "002_market_intelligence_layer"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ALTER TYPE ... ADD VALUE cannot run inside a transaction block.
    # We use COMMIT to break out of Alembic's wrapping transaction, add the
    # values, then let Alembic resume.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE platform_type ADD VALUE IF NOT EXISTS 'hackernews'")
        op.execute("ALTER TYPE platform_type ADD VALUE IF NOT EXISTS 'github'")


def downgrade() -> None:
    # Postgres does not support removing enum values. Downgrade is a no-op.
    pass
