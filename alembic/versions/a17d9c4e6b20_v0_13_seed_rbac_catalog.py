"""v0.13: Seed the RBAC catalog and initial role grants.

Revision ID: a17d9c4e6b20
Revises: 39b6e770919c
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a17d9c4e6b20"
down_revision: Union[str, Sequence[str], None] = "39b6e770919c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PERMISSIONS = (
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
    "super_admin": PERMISSIONS,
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


def upgrade() -> None:
    # v0.12 seeds the three administrative roles and administration.access.
    # Insert the rest of the catalog by unique key so this also works on
    # databases that already applied v0.12 before this revision was added.
    op.execute(
        sa.text(
            "INSERT INTO \"authorization\".roles (name) VALUES "
            "('treasurer'), ('user'), ('guest') "
            "ON CONFLICT (name) DO NOTHING"
        )
    )

    permission_values = ", ".join(f"('{name}')" for name in PERMISSIONS)
    op.execute(
        sa.text(
            "INSERT INTO \"authorization\".permissions (name) VALUES "
            f"{permission_values} ON CONFLICT (name) DO NOTHING"
        )
    )

    grant_values = ", ".join(
        f"('{role_name}', '{permission_name}')"
        for role_name, permissions in ROLE_GRANTS.items()
        for permission_name in permissions
    )
    op.execute(
        sa.text(
            "INSERT INTO \"authorization\".role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id "
            f"FROM (VALUES {grant_values}) AS grants(role_name, permission_name) "
            "JOIN \"authorization\".roles AS r ON r.name = grants.role_name "
            "JOIN \"authorization\".permissions AS p ON p.name = grants.permission_name "
            "ON CONFLICT DO NOTHING"
        )
    )

    # Existing administrators were assigned the admin role by v0.12. Give all
    # other existing accounts the standard role; leave any custom role intact.
    op.execute(
        sa.text(
            "INSERT INTO \"authorization\".user_roles (user_id, role_id) "
            "SELECT u.user_id, r.id "
            "FROM \"identity\".users AS u "
            "CROSS JOIN \"authorization\".roles AS r "
            "WHERE r.name = 'user' "
            "AND NOT EXISTS ("
            "SELECT 1 FROM \"authorization\".user_roles AS ur "
            "WHERE ur.user_id = u.user_id"
            ") "
            "ON CONFLICT DO NOTHING"
        )
    )


def downgrade() -> None:
    permission_names = ", ".join(f"'{name}'" for name in PERMISSIONS)
    op.execute(
        sa.text(
            "DELETE FROM \"authorization\".user_roles AS ur "
            "USING \"authorization\".roles AS r "
            "WHERE ur.role_id = r.id AND r.name = 'user'"
        )
    )
    op.execute(
        sa.text(
            "DELETE FROM \"authorization\".role_permissions AS rp "
            "USING \"authorization\".permissions AS p "
            f"WHERE rp.permission_id = p.id AND p.name IN ({permission_names})"
        )
    )
    op.execute(
        sa.text(
            "DELETE FROM \"authorization\".permissions "
            f"WHERE name IN ({permission_names})"
        )
    )
    op.execute(
        sa.text(
            "DELETE FROM \"authorization\".roles AS r "
            "WHERE r.name IN ('treasurer', 'user', 'guest') "
            "AND NOT EXISTS ("
            "SELECT 1 FROM \"authorization\".role_permissions AS rp "
            "WHERE rp.role_id = r.id"
            ") AND NOT EXISTS ("
            "SELECT 1 FROM \"authorization\".user_roles AS ur "
            "WHERE ur.role_id = r.id"
            ")"
        )
    )
