"""live trading phase1: encrypted_private_key + trading_mode extension

Revision ID: a1b2c3d4e5f6
Revises: fc15321a7c93
Create Date: 2026-03-25

"""
from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "fc15321a7c93"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_trading_configs",
        sa.Column("encrypted_private_key", sa.String(256), nullable=True),
    )

    op.execute("ALTER TYPE trading_mode ADD VALUE IF NOT EXISTS 'manual'")
    op.execute("ALTER TYPE trading_mode ADD VALUE IF NOT EXISTS 'auto'")


def downgrade() -> None:
    op.drop_column("user_trading_configs", "encrypted_private_key")
