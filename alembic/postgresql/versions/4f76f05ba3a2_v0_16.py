"""Flatten the PostgreSQL schema names into prefixed table names.

Revision ID: 4f76f05ba3a2
Revises: 712e6f097f85
Create Date: 2026-12-13 18:22:34.426676

This revision is intentionally PostgreSQL-specific: the preceding migration
history is PostgreSQL-specific as well. It moves and renames the existing
tables in place so all rows, indexes, primary keys, and foreign keys survive.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "4f76f05ba3a2"
down_revision: Union[str, Sequence[str], None] = "712e6f097f85"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (table, column, enum schema, enum name, labels). The labels match the
# PostgreSQL enum values used by the existing database and SQLAlchemy's
# generic Enum defaults (Python enum member names).
ENUM_COLUMNS = (
    ("identity_users", "status", "identity", "userstatus", ("ACTIVE", "SUSPENDED")),
    (
        "notifications",
        "level",
        "notifications",
        "notifylevel",
        ("EMAIL", "SYSTEM", "DONATION", "SAVING"),
    ),
    (
        "economy_donations",
        "io",
        "economy_donation",
        "donationio",
        ("INCOME", "EXPENSE"),
    ),
    (
        "economy_donations",
        "status",
        "economy_donation",
        "donationstatus",
        ("PENDING", "CONFIRMED", "CANCELLED"),
    ),
    (
        "economy_donation_goals",
        "status",
        "economy_donation",
        "goalstatus",
        ("ACTIVE", "UPCOMING", "FINISHED"),
    ),
)

# (old schema, old table name, new table name)
TABLES = (
    ("auth", "session", "auth_session"),
    ("authorization", "roles", "authorization_roles"),
    ("authorization", "permissions", "authorization_permissions"),
    ("authorization", "role_permissions", "authorization_role_permissions"),
    ("authorization", "user_roles", "authorization_user_roles"),
    ("identity", "users", "identity_users"),
    ("notifications", "notifications", "notifications"),
    ("notifications", "notification_statuses", "notification_statuses"),
    ("economy_donation", "donations", "economy_donations"),
    ("economy_donation", "goals", "economy_donation_goals"),
)


def _enum_type(schema: str, name: str, labels: tuple[str, ...]) -> postgresql.ENUM:
    return postgresql.ENUM(*labels, name=name, schema=schema)


def _convert_enums_to_strings() -> None:
    for table, column, schema, name, labels in ENUM_COLUMNS:
        enum_type = _enum_type(schema, name, labels)
        string_type = sa.String(length=max(map(len, labels)))

        # PostgreSQL enum defaults are typed expressions, so remove them
        # before converting the column to VARCHAR.
        op.alter_column(table, column, schema="public", server_default=None)
        op.alter_column(
            table,
            column,
            schema="public",
            existing_type=enum_type,
            type_=string_type,
            existing_nullable=False,
            postgresql_using=f'"{column}"::text',
        )
        accepted = ", ".join(f"'{label}'" for label in labels)
        op.create_check_constraint(
            constraint_name=name,
            table_name=table,
            schema="public",
            condition=f'"{column}" IN ({accepted})',
        )


def _convert_strings_to_enums() -> None:
    for table, column, schema, name, labels in ENUM_COLUMNS:
        op.drop_constraint(name, table, type_="check", schema="public")
        op.alter_column(table, column, schema="public", server_default=None)
        op.alter_column(
            table,
            column,
            schema="public",
            existing_type=sa.String(length=max(map(len, labels))),
            type_=_enum_type(schema, name, labels),
            existing_nullable=False,
            postgresql_using=f'"{column}"::text::{schema}.{name}',
        )


def _move_tables_to_public() -> None:
    # Move each existing table and rename it in place. PostgreSQL updates
    # dependent foreign keys and index ownership when a table is moved/renamed.
    for schema, old_name, new_name in TABLES:
        op.execute(
            sa.text(
                f'ALTER TABLE "{schema}"."{old_name}" SET SCHEMA public'
            )
        )
        if old_name != new_name:
            op.rename_table(old_name, new_name, schema="public")


def _move_tables_back() -> None:
    for schema, old_name, new_name in reversed(TABLES):
        if old_name != new_name:
            op.rename_table(new_name, old_name, schema="public")
        op.execute(
            sa.text(
                f'ALTER TABLE public."{old_name}" SET SCHEMA "{schema}"'
            )
        )


def upgrade() -> None:
    # Existing PostgreSQL enum types become VARCHAR columns with matching
    # constraints, as required by the updated portable SQLAlchemy models.
    _move_tables_to_public()
    _convert_enums_to_strings()

    # Keep the existing index but align its name with the flattened table name.
    op.execute(
        sa.text(
            "ALTER INDEX public.ix_economy_donation_donations_issuer_user_id "
            "RENAME TO ix_economy_donations_issuer_user_id"
        )
    )

    # Match the generic Enum's stored labels. The Python enum members are
    # persisted by name, so this must be uppercase.
    op.alter_column(
        "identity_users",
        "status",
        schema="public",
        server_default="ACTIVE",
    )
    op.alter_column(
        "economy_donation_goals",
        "status",
        schema="public",
        server_default="UPCOMING",
    )


def downgrade() -> None:
    # Restore the previous index name before moving the donation table back.
    op.execute(
        sa.text(
            "ALTER INDEX public.ix_economy_donations_issuer_user_id "
            "RENAME TO ix_economy_donation_donations_issuer_user_id"
        )
    )

    _convert_strings_to_enums()
    _move_tables_back()

    # Restore the server defaults that existed on the PostgreSQL schema.
    op.alter_column(
        "users",
        "status",
        schema="identity",
        server_default=sa.text("'ACTIVE'::identity.userstatus"),
    )
    op.alter_column(
        "notifications",
        "level",
        schema="notifications",
        server_default=sa.text("'SYSTEM'::notifications.notifylevel"),
    )
    op.alter_column(
        "goals",
        "status",
        schema="economy_donation",
        server_default=sa.text("'UPCOMING'::economy_donation.goalstatus"),
    )
