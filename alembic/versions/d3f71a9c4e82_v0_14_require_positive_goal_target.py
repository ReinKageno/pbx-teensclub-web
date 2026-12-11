"""v0.14: require positive goal targets.

Revision ID: d3f71a9c4e82
Revises: 6e903b8b0b43
Create Date: 2026-12-11

"""
from typing import Sequence, Union

from alembic import op


revision: str = "d3f71a9c4e82"
down_revision: Union[str, Sequence[str], None] = "6e903b8b0b43"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "check_goal_target_amount_positive",
        "goals",
        "target_amount > 0",
        schema="economy_donation",
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_goal_target_amount_positive",
        "goals",
        schema="economy_donation",
        type_="check",
    )
