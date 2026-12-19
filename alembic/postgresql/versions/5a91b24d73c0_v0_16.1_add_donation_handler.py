"""v0.16.1 Add a handler category to each donation.

Revision ID: 5a91b24d73c0
Revises: 4f76f05ba3a2
Create Date: 2026-12-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "5a91b24d73c0"
down_revision: Union[str, Sequence[str], None] = "4f76f05ba3a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "economy_donations",
        sa.Column("handler", sa.String(length=32), server_default="System", nullable=False),
        schema="public",
    )
    op.execute(
        sa.text(
            "UPDATE public.economy_donations "
            "SET handler = 'Midtrans' "
            "WHERE lower(last_modified_by) = 'midtrans'"
        )
    )
    op.create_check_constraint(
        "check_donation_handler",
        "economy_donations",
        "handler IN ('Midtrans', 'Manual add', 'System')",
        schema="public",
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_donation_handler",
        "economy_donations",
        schema="public",
        type_="check",
    )
    op.drop_column("economy_donations", "handler", schema="public")
