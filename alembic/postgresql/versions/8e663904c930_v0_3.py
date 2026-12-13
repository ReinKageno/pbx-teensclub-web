"""v0.3

Revision ID: 8e663904c930
Revises: 7f7d3de67a5d
Create Date: 2026-11-03 12:43:36.651686

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8e663904c930'
down_revision: Union[str, Sequence[str], None] = '7f7d3de67a5d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        'session',
        'user_id',
        existing_type=sa.INTEGER(),
        type_=sa.String(),
        existing_nullable=False,
        schema='server',
        postgresql_using='user_id::varchar'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        'session',
        'user_id',
        existing_type=sa.String(),
        type_=sa.INTEGER(),
        existing_nullable=False,
        schema='server',
        postgresql_using='user_id::integer'
    )

