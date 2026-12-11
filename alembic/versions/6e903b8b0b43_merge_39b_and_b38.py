"""merge 39b and b38

Revision ID: 6e903b8b0b43
Revises: a17d9c4e6b20, b38191ce7622
Create Date: 2026-12-11 10:52:33.979931

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6e903b8b0b43'
down_revision: Union[str, Sequence[str], None] = ('a17d9c4e6b20', 'b38191ce7622')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
