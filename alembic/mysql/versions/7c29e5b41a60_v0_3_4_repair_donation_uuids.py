"""v0.3.4 Repair invalid donation UUIDs left by the required-column migration.

Revision ID: 7c29e5b41a60
Revises: 1f071c0edb7d
"""
import sqlalchemy as sa
from alembic import op

revision = "7c29e5b41a60"
down_revision = "1f071c0edb7d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # SQLAlchemy's MySQL Uuid representation is 32 hexadecimal characters.
    # Existing valid IDs must be retained because they may be referenced elsewhere.
    op.execute(
        sa.text(
            """
            UPDATE economy_donations
            SET donation_uuid = REPLACE(UUID(), '-', '')
            WHERE donation_uuid IS NULL
               OR LENGTH(donation_uuid) <> 32
               OR donation_uuid NOT REGEXP '^[0-9a-fA-F]{32}$'
            """,
        ),
    )


def downgrade() -> None:
    # The previous invalid values cannot be reconstructed.
    pass
