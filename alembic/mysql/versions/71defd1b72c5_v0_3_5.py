"""v0.3.5

Revision ID: 71defd1b72c5
Revises: 7c29e5b41a60
Create Date: 2026-12-22 22:30:07.417005

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '71defd1b72c5'
down_revision: Union[str, Sequence[str], None] = '7c29e5b41a60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CHECK_NAME = "ck_economy_donations_check_donation_handler"


def drop_handler_check() -> None:
    # MySQL may have committed the DROP during a previous failed upgrade.
    checks = sa.inspect(op.get_bind()).get_check_constraints("economy_donations")
    if any(check["name"] == CHECK_NAME for check in checks):
        op.drop_constraint(op.f(CHECK_NAME), "economy_donations", type_="check")


def upgrade() -> None:
    """Upgrade schema."""
    drop_handler_check()
    op.execute(
        sa.text(
            "UPDATE economy_donations SET handler = 'Manual' WHERE handler = 'Manual "
            "add'",
        ),
    )
    op.create_check_constraint(
        op.f(CHECK_NAME),
        "economy_donations",
        "handler IN ('Midtrans', 'Manual', 'System')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    drop_handler_check()
    op.execute(
        sa.text(
            "UPDATE economy_donations SET handler = 'Manual add' WHERE handler = "
            "'Manual'",
        ),
    )
    op.create_check_constraint(
        op.f(CHECK_NAME),
        "economy_donations",
        "handler IN ('Midtrans', 'Manual add', 'System')",
    )
