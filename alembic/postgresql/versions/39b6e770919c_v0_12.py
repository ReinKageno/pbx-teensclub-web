"""v0.12: move identity tables and add role tables.

Revision ID: 39b6e770919c
Revises: 6edea6513b4f
Create Date: 2026-12-10 17:05:05.270964

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "39b6e770919c"
down_revision: Union[str, Sequence[str], None] = "6edea6513b4f"
branch_labels: Union[str, Sequence[str], None] = 'head'
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The target schemas are new; move the existing tables so their rows,
    # indexes, and constraints stay in place.
    for schema in ("auth", "authorization", "identity", "notifications"):
        op.execute(sa.text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))

    # The user identifier is changing from UUID text to PostgreSQL UUID.
    # Drop and recreate the referencing FK around the matching type changes.
    op.drop_constraint(
        "fk_donations_issuer_user_id_user",
        "donations",
        schema="economy_donation",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_server_user_user_id",
        "user",
        schema="server",
        type_="unique",
    )
    op.drop_constraint(
        "uq_server_user_id",
        "user",
        schema="server",
        type_="unique",
    )

    op.execute('ALTER TABLE server."user" SET SCHEMA identity')
    op.rename_table("user", "users", schema="identity")
    op.create_unique_constraint(
        "uq_user_uuid",
        "users",
        ["user_id"],
        schema="identity",
    )
    op.create_unique_constraint(
        "uq_user_id",
        "users",
        ["id"],
        schema="identity",
    )
    op.alter_column(
        "users",
        "user_id",
        schema="identity",
        existing_type=sa.String(),
        type_=postgresql.UUID(as_uuid=True),
        postgresql_using="user_id::uuid",
    )

    op.alter_column(
        "donations",
        "issuer_user_id",
        schema="economy_donation",
        existing_type=sa.String(),
        type_=postgresql.UUID(as_uuid=True),
        existing_nullable=True,
        postgresql_using="issuer_user_id::uuid",
    )

    op.execute("ALTER TABLE server.session SET SCHEMA auth")
    op.alter_column(
        "session",
        "id",
        schema="auth",
        existing_type=sa.String(length=255),
        type_=postgresql.UUID(as_uuid=True),
        postgresql_using="id::uuid",
    )
    op.execute(
        "ALTER INDEX auth.ix_server_session_session_id "
        "RENAME TO ix_auth_session_session_id"
    )

    op.execute("ALTER TABLE server.notifications SET SCHEMA notifications")
    op.alter_column(
        "notifications",
        "id",
        schema="notifications",
        existing_type=sa.String(),
        type_=postgresql.UUID(as_uuid=True),
        postgresql_using="id::uuid",
    )
    op.execute("ALTER TABLE server.notification_statuses SET SCHEMA notifications")

    op.create_foreign_key(
        "fk_donations_issuer_user_id_user",
        "donations",
        "users",
        ["issuer_user_id"],
        ["user_id"],
        source_schema="economy_donation",
        referent_schema="identity",
        ondelete="SET NULL"
    )

    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False, unique=True),
        schema="authorization",
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=50), nullable=False, unique=True),
        schema="authorization",
    )
    op.create_table(
        "role_permissions",
        sa.Column(
            "role_id",
            sa.Integer(),
            sa.ForeignKey("authorization.roles.id"),
            primary_key=True,
        ),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("authorization.permissions.id"),
            primary_key=True,
        ),
        schema="authorization",
    )
    op.create_table(
        "user_roles",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.users.user_id"),
            primary_key=True,
        ),
        sa.Column(
            "role_id",
            sa.Integer(),
            sa.ForeignKey("authorization.roles.id"),
            primary_key=True,
        ),
        schema="authorization",
    )

    # Seed only the access required by the application migration. Existing
    # role/permission rows are retained if this revision is reapplied manually.
    op.execute(
        "INSERT INTO \"authorization\".roles (name) VALUES "
        "('moderator'), ('admin'), ('super_admin') "
        "ON CONFLICT (name) DO NOTHING"
    )
    op.execute(
        "INSERT INTO \"authorization\".permissions (name) "
        "VALUES ('administration.access') "
        "ON CONFLICT (name) DO NOTHING"
    )
    op.execute(
        "INSERT INTO \"authorization\".role_permissions (role_id, permission_id) "
        "SELECT r.id, p.id FROM \"authorization\".roles AS r "
        "CROSS JOIN \"authorization\".permissions AS p "
        "WHERE r.name IN ('moderator', 'admin', 'super_admin') "
        "AND p.name = 'administration.access' "
        "ON CONFLICT DO NOTHING"
    )

    # Preserve the old access boundary for every existing administrator.
    # Assigning the admin role also gives these users the new permission.
    op.execute(
        "INSERT INTO \"authorization\".user_roles (user_id, role_id) "
        "SELECT u.user_id, r.id FROM \"identity\".users AS u "
        "CROSS JOIN \"authorization\".roles AS r "
        "WHERE u.is_admin IS TRUE AND r.name = 'admin' "
        "ON CONFLICT DO NOTHING"
    )
    op.drop_column("users", "is_admin", schema="identity")


def downgrade() -> None:
    # Recreate the legacy flag from the effective RBAC permission before
    # removing the authorization data.
    # The legacy flag can still exist if this revision was applied from an
    # earlier version of the migration. Keep downgrade safe in that case.
    op.execute(
        "ALTER TABLE \"identity\".users "
        "ADD COLUMN IF NOT EXISTS is_admin BOOLEAN NOT NULL DEFAULT false"
    )
    op.execute(
        "UPDATE \"identity\".users AS u SET is_admin = TRUE "
        "WHERE EXISTS ("
        "SELECT 1 FROM \"authorization\".user_roles AS ur "
        "JOIN \"authorization\".role_permissions AS rp ON rp.role_id = ur.role_id "
        "JOIN \"authorization\".permissions AS p ON p.id = rp.permission_id "
        "WHERE ur.user_id = u.user_id AND p.name = 'administration.access'"
        ")"
    )

    # These tables were introduced by this revision. Drop only those tables;
    # leave the authorization schema itself intact.
    op.drop_table("user_roles", schema="authorization")
    op.drop_table("role_permissions", schema="authorization")
    op.drop_table("roles", schema="authorization")
    op.drop_table("permissions", schema="authorization")

    op.drop_constraint(
        "fk_donations_issuer_user_id_user",
        "donations",
        schema="economy_donation",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_user_uuid",
        "users",
        schema="identity",
        type_="unique",
    )
    op.drop_constraint(
        "uq_user_id",
        "users",
        schema="identity",
        type_="unique",
    )
    op.alter_column(
        "donations",
        "issuer_user_id",
        schema="economy_donation",
        existing_type=postgresql.UUID(as_uuid=True),
        type_=sa.String(),
        existing_nullable=True,
        postgresql_using="issuer_user_id::text",
    )

    op.alter_column(
        "users",
        "user_id",
        schema="identity",
        existing_type=postgresql.UUID(as_uuid=True),
        type_=sa.String(),
        postgresql_using="user_id::text",
    )
    op.execute('ALTER TABLE identity.users SET SCHEMA server')
    op.rename_table("users", "user", schema="server")
    op.create_unique_constraint(
        "uq_server_user_user_id",
        "user",
        ["user_id"],
        schema="server",
    )
    op.create_unique_constraint(
        "uq_server_user_id",
        "user",
        ["id"],
        schema="server",
    )
    op.create_foreign_key(
        "fk_donations_issuer_user_id_user",
        "donations",
        "user",
        ["issuer_user_id"],
        ["user_id"],
        source_schema="economy_donation",
        referent_schema="server",
    )

    op.alter_column(
        "session",
        "id",
        schema="auth",
        existing_type=postgresql.UUID(as_uuid=True),
        type_=sa.String(length=255),
        postgresql_using="id::text",
    )
    op.execute("ALTER TABLE auth.session SET SCHEMA server")
    op.execute(
        "ALTER INDEX server.ix_auth_session_session_id "
        "RENAME TO ix_server_session_session_id"
    )

    op.alter_column(
        "notifications",
        "id",
        schema="notifications",
        existing_type=postgresql.UUID(as_uuid=True),
        type_=sa.String(),
        postgresql_using="id::text",
    )
    op.execute("ALTER TABLE notifications.notifications SET SCHEMA server")
    op.execute(
        "ALTER TABLE notifications.notification_statuses SET SCHEMA server"
    )

    for schema in ("auth", "authorization", "identity", "notifications"):
        op.execute(sa.text(f'DROP SCHEMA IF EXISTS "{schema}"'))