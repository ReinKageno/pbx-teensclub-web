"""v0.11 Refactor transaction to donation

Revision ID: 6edea6513b4f
Revises: 98c2e14a7d31
Create Date: 2026-12-09 13:32:05.509926

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '6edea6513b4f'
down_revision: Union[str, Sequence[str], None] = '98c2e14a7d31'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Rename the transaction storage in place so existing records are kept."""
    op.execute(
        "ALTER TYPE economy_donation.transactionio RENAME TO donationio"
    )
    op.execute(
        "ALTER TYPE economy_donation.transactionstatus RENAME TO donationstatus"
    )
    op.rename_table(
        "transactions",
        "donations",
        schema="economy_donation",
    )
    op.execute(
        "ALTER TABLE economy_donation.donations "
        "RENAME CONSTRAINT transactions_pkey TO donations_pkey"
    )
    op.execute(
        "ALTER TABLE economy_donation.donations "
        "RENAME CONSTRAINT fk_transactions_issuer_user_id_user "
        "TO fk_donations_issuer_user_id_user"
    )
    op.execute(
        "ALTER INDEX economy_donation.ix_transactions_issuer_user_id "
        "RENAME TO ix_economy_donation_donations_issuer_user_id"
    )
    op.create_unique_constraint(
        "uq_server_user_id",
        "user",
        ["id"],
        schema="server",
    )


def downgrade() -> None:
    """Restore the previous names without removing donation records."""
    op.drop_constraint(
        "uq_server_user_id",
        "user",
        schema="server",
        type_="unique",
    )
    op.execute(
        "ALTER INDEX economy_donation.ix_economy_donation_donations_issuer_user_id "
        "RENAME TO ix_transactions_issuer_user_id"
    )
    op.execute(
        "ALTER TABLE economy_donation.donations "
        "RENAME CONSTRAINT fk_donations_issuer_user_id_user "
        "TO fk_transactions_issuer_user_id_user"
    )
    op.execute(
        "ALTER TABLE economy_donation.donations "
        "RENAME CONSTRAINT donations_pkey TO transactions_pkey"
    )
    op.rename_table(
        "donations",
        "transactions",
        schema="economy_donation",
    )
    op.execute(
        "ALTER TYPE economy_donation.donationstatus RENAME TO transactionstatus"
    )
    op.execute(
        "ALTER TYPE economy_donation.donationio RENAME TO transactionio"
    )
