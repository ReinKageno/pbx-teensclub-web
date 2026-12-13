"""v0.12.1 (Reskuker): Add account status

Revision ID: b38191ce7622
Revises: 6edea6513b4f
Create Date: 2026-12-10 13:14:29.681474

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'b38191ce7622'
down_revision: Union[str, Sequence[str], None] = '6edea6513b4f'
branch_labels: Union[str, Sequence[str], None] = 'reskuker'
depends_on: Union[str, Sequence[str], None] = '39b6e770919c'


def upgrade() -> None:
    op.execute("""
        CREATE TYPE server.userstatus AS ENUM ('ACTIVE', 'SUSPENDED')
    """)

    op.add_column( "users",
        sa.Column( "status",
            postgresql.ENUM(
                "ACTIVE",
                "SUSPENDED",
                name="userstatus",
                schema="server",
                create_type=False,
            ),
            server_default="ACTIVE",
            nullable=False,
        ),
        schema="identity",
    )


def downgrade() -> None:
    op.drop_column("users", "status", schema="identity")
    op.execute("DROP TYPE server.userstatus")