"""add_txid_to_positions

Revision ID: 21a294fc046b
Revises: a1b2c3d4e5f6
Create Date: 2026-03-26 01:24:22.346760

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '21a294fc046b'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('paper_positions', sa.Column('txid', sa.String(length=128), nullable=True))


def downgrade() -> None:
    op.drop_column('paper_positions', 'txid')
