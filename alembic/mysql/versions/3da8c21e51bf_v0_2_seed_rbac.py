"""Seed the built-in RBAC catalog for MySQL installations.

Revision ID: 3da8c21e51bf
Revises: b93e84fdabc8
Create Date: 2026-12-13

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "3da8c21e51bf"
down_revision: Union[str, Sequence[str], None] = "b93e84fdabc8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PERMISSIONS = (
    "administration.access",
    "users.view",
    "users.create",
    "users.update",
    "users.delete",
    "users.manage",
    "roles.view",
    "roles.create",
    "roles.update",
    "roles.delete",
    "roles.assign",
    "permissions.view",
    "permissions.assign",
    "donations.view",
    "donations.create",
    "donations.update",
    "donations.delete",
    "donations.approve",
    "donations.manage",
    "goals.view",
    "goals.create",
    "goals.update",
    "goals.delete",
    "notifications.view",
    "notifications.create",
    "notifications.update",
    "notifications.delete",
    "notifications.manage",
)

ROLE_GRANTS = {
    "super_admin": tuple(permission for permission in PERMISSIONS if permission != "administration.access"),
    "admin": (
        "users.view",
        "users.create",
        "users.update",
        "roles.view",
        "permissions.view",
        "donations.view",
        "donations.create",
        "donations.update",
        "donations.delete",
        "donations.approve",
        "donations.manage",
        "goals.view",
        "goals.create",
        "goals.update",
        "goals.delete",
        "notifications.view",
        "notifications.create",
        "notifications.update",
        "notifications.delete",
        "notifications.manage",
    ),
    "moderator": (
        "users.view",
        "donations.view",
        "goals.view",
        "notifications.view",
        "notifications.create",
        "notifications.update",
    ),
    "treasurer": (
        "donations.view",
        "donations.create",
        "donations.update",
        "donations.delete",
        "donations.approve",
        "donations.manage",
        "goals.view",
        "goals.create",
        "goals.update",
        "goals.delete",
    ),
    "user": (
        "donations.view",
        "donations.create",
        "goals.view",
        "notifications.view",
    ),
    "guest": (),
}

BUILTIN_ROLES = tuple(ROLE_GRANTS)
ADMIN_ACCESS_ROLES = ("moderator", "admin", "super_admin")


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(inspect(bind).get_table_names())
    if "authorization_roles" not in existing_tables:
        op.create_table(
            "authorization_roles",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=50), nullable=False, unique=True),
        )
    if "authorization_permissions" not in existing_tables:
        op.create_table(
            "authorization_permissions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=100), nullable=False, unique=True),
        )

    roles = sa.table(
        "authorization_roles",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
    )
    permissions = sa.table(
        "authorization_permissions",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
    )
    role_permissions = sa.table(
        "authorization_role_permissions",
        sa.column("role_id", sa.Integer),
        sa.column("permission_id", sa.Integer),
    )
    user_roles = sa.table(
        "authorization_user_roles",
        sa.column("user_id", sa.Uuid),
        sa.column("role_id", sa.Integer),
    )
    users = sa.table(
        "identity_users",
        sa.column("user_id", sa.Uuid),
    )

    # Add catalog rows by unique name so this also repairs a database where
    # some built-in rows were inserted manually before this revision ran.
    role_ids = dict(bind.execute(sa.select(roles.c.name, roles.c.id)).all())
    for name in BUILTIN_ROLES:
        if name not in role_ids:
            bind.execute(sa.insert(roles).values(name=name))
    role_ids = dict(bind.execute(sa.select(roles.c.name, roles.c.id)).all())

    permission_ids = dict(
        bind.execute(sa.select(permissions.c.name, permissions.c.id)).all()
    )
    for name in PERMISSIONS:
        if name not in permission_ids:
            bind.execute(sa.insert(permissions).values(name=name))
    permission_ids = dict(
        bind.execute(sa.select(permissions.c.name, permissions.c.id)).all()
    )

    expected_grants = {
        (role, permission)
        for role, grants in ROLE_GRANTS.items()
        for permission in grants
    }
    expected_grants.update(
        (role, "administration.access") for role in ADMIN_ACCESS_ROLES
    )
    existing_grants = set(
        bind.execute(
            sa.select(role_permissions.c.role_id, role_permissions.c.permission_id)
        ).all()
    )
    missing_grants = [
        {
            "role_id": role_ids[role],
            "permission_id": permission_ids[permission],
        }
        for role, permission in sorted(expected_grants)
        if (role_ids[role], permission_ids[permission]) not in existing_grants
    ]
    if missing_grants:
        bind.execute(sa.insert(role_permissions), missing_grants)

    # Match the PostgreSQL seed migration: give existing accounts the standard
    # user role only when they do not already have any role assignment.
    assigned_user_ids = set(bind.execute(sa.select(user_roles.c.user_id)).scalars())
    user_role_id = role_ids["user"]
    missing_user_roles = [
        {"user_id": user_id, "role_id": user_role_id}
        for user_id in bind.execute(sa.select(users.c.user_id)).scalars()
        if user_id not in assigned_user_ids
    ]
    if missing_user_roles:
        bind.execute(sa.insert(user_roles), missing_user_roles)


def downgrade() -> None:
    # Keep the built-in catalog and assignments. They can be in use by accounts
    # created after this revision, so deleting them during a downgrade would
    # remove live authorization data.
    pass
