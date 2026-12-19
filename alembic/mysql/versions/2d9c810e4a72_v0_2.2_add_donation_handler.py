"""v0.2.2 Add a handler category to each donation.

Revision ID: 2d9c810e4a72
Revises: fba7af361110
Create Date: 2026-12-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "2d9c810e4a72"
down_revision: Union[str, Sequence[str], None] = "fba7af361110"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "economy_donations",
        sa.Column("handler", sa.String(length=32), server_default="System", nullable=False),
    )
    op.execute(
        sa.text(
            "UPDATE economy_donations "
            "SET handler = 'Midtrans' "
            "WHERE lower(last_modified_by) = 'midtrans'"
        )
    )
    op.create_check_constraint(
        "check_donation_handler",
        "economy_donations",
        "handler IN ('Midtrans', 'Manual add', 'System')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_donation_handler",
        "economy_donations",
        type_="check",
    )
    op.drop_column("economy_donations", "handler")
