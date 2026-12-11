"""v0.15: add the identity users ID sequence.

Revision ID: e5a2c8f19d73
Revises: d3f71a9c4e82
Create Date: 2026-12-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5a2c8f19d73"
down_revision: Union[str, Sequence[str], None] = "d3f71a9c4e82"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("CREATE SEQUENCE IF NOT EXISTS identity.users_id_seq"))
    op.execute(
        sa.text(
            "ALTER TABLE identity.users "
            "ALTER COLUMN id SET DEFAULT nextval('identity.users_id_seq'::regclass)"
        )
    )
    op.execute(
        sa.text(
            "ALTER SEQUENCE identity.users_id_seq "
            "OWNED BY identity.users.id"
        )
    )
    op.execute(
        sa.text(
            "SELECT setval("
            "'identity.users_id_seq', "
            "COALESCE((SELECT MAX(id) FROM identity.users), 0) + 1, "
            "false"
            ")"
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text("ALTER TABLE identity.users ALTER COLUMN id DROP DEFAULT")
    )
    op.execute(sa.text("DROP SEQUENCE IF EXISTS identity.users_id_seq"))
