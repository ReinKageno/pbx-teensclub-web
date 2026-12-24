"""v0.3.2

Revision ID: 136e2be933d0
Revises: e9088ad02369
Create Date: 2026-12-22 14:40:56.960343

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = '136e2be933d0'
down_revision: Union[str, Sequence[str], None] = 'e9088ad02369'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def constraint_or_index_exists(table_name: str, name: str, constraint_type: str) -> (
        bool):
    bind = op.get_bind()
    inspector = inspect(bind)

    if constraint_type == 'index':
        return any(idx.get('name') == name for idx in inspector.get_indexes(table_name))

    if constraint_type == 'unique':
        if any(
                uq.get('name') == name for uq in
                inspector.get_unique_constraints(table_name)
        ):
            return True
        return any(idx.get('name') == name for idx in inspector.get_indexes(table_name))

    if constraint_type == 'foreignkey':
        if any(fk.get('name') == name for fk in inspector.get_foreign_keys(table_name)):
            return True
        # Fallback check against MySQL's TABLE_CONSTRAINTS in case reflection misses
        # a partial state
        # noinspection SqlDialectInspection
        sql = sa.text(
            """
            SELECT 1
            FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = :table_name
              AND CONSTRAINT_NAME = :name
              AND CONSTRAINT_TYPE = 'FOREIGN KEY' LIMIT 1
            """,
        )
        return (
            bind.execute(sql,{'table_name': table_name, 'name': name},)
            .first() is not None
        )

    raise ValueError(f'Unsupported constraint_type: {constraint_type}')


OLD_DONATION_FK = 'fk_donations_issuer_user_id_user'
NEW_DONATION_FK = 'fk_donations_reporter_uuid_user'
OLD_DONATION_INDEX = 'ix_economy_donations_issuer_user_id'
NEW_DONATION_INDEX = 'ix_economy_donations_reporter_uuid'
DEFAULT_ROLE_FK = 'fk_authorization_user_roles_user_id_identity_users'


def detach_role_user_fk() -> dict:
    # The initial migration lets MySQL name this foreign key.
    foreign_keys = inspect(op.get_bind()).get_foreign_keys('authorization_user_roles')
    for fk in foreign_keys:
        if (fk['constrained_columns'] == ['user_id']
                and fk['referred_table'] == 'identity_users'):
            if not fk['name']:
                raise RuntimeError('Cannot determine the user-role foreign key name')
            op.drop_constraint(
                fk['name'],
                'authorization_user_roles',
                type_='foreignkey',
            )
            return {'name': fk['name'], 'options': fk.get('options') or {}}
    return {'name': DEFAULT_ROLE_FK, 'options': {}}


def attach_role_user_fk(fk: dict, user_column: str) -> None:
    op.create_foreign_key(
        fk['name'], 'authorization_user_roles', 'identity_users',
        ['user_id'], [user_column], **fk['options'],
    )


def drop_donation_fks() -> None:
    for name in (OLD_DONATION_FK, NEW_DONATION_FK):
        if constraint_or_index_exists('economy_donations', name, 'foreignkey'):
            op.drop_constraint(name, 'economy_donations', type_='foreignkey')


def drop_donation_index(name: str) -> None:
    if constraint_or_index_exists('economy_donations', name, 'index'):
        op.drop_index(name, table_name='economy_donations')


def create_donation_index(name: str, column: str) -> None:
    if not constraint_or_index_exists('economy_donations', name, 'index'):
        op.create_index(name, 'economy_donations', [column], unique=False)


def upgrade() -> None:
    """Upgrade schema."""
    # MySQL stores SQLAlchemy Uuid values as 32 hexadecimal characters.
    # Reject values that cannot be converted before changing the schema.
    bind = op.get_bind()
    invalid = bind.execute(
        sa.text(
            """
            SELECT 1
            FROM economy_donations
            WHERE last_modified_by_user_id IS NOT NULL
              AND NOT (last_modified_by_user_id REGEXP
              '^([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[
              0-9a-fA-F]{4}-[0-9a-fA-F]{12})$')
                LIMIT 1
            """,
        ),
    ).first()
    if invalid is not None:
        raise ValueError('last_modified_by_user_id contains a value that is not a UUID')

    # Detach every foreign key referencing the renamed user column first.
    drop_donation_fks()
    role_fk = detach_role_user_fk()
    drop_donation_index(OLD_DONATION_INDEX)

    op.alter_column(
        'identity_users', 'user_id', new_column_name='user_uuid',
        existing_type=sa.Uuid(), existing_nullable=False,
    )
    # MySQL updates indexes on renamed columns. Keep uq_user_uuid in place.
    op.alter_column(
        'economy_donations',
        'issuer',
        new_column_name='reporter',
        existing_type=sa.String(50),
        server_default='anonymous',
        existing_nullable=False,
    )
    op.alter_column(
        'economy_donations', 'issuer_user_id', new_column_name='reporter_uuid',
        existing_type=sa.Uuid(), existing_nullable=True,
    )
    bind.execute(
        sa.text(
            """
            UPDATE economy_donations
            SET last_modified_by_user_id = REPLACE(last_modified_by_user_id, '-', '')
            WHERE last_modified_by_user_id IS NOT NULL
            """,
        ),
    )
    op.alter_column(
        'economy_donations',
        'last_modified_by_user_id',
        new_column_name='last_modified_by_uuid',
        existing_type=sa.String(255),
        type_=sa.Uuid(),
        existing_nullable=True,
        nullable=True,
    )

    create_donation_index(NEW_DONATION_INDEX, 'reporter_uuid')
    attach_role_user_fk(role_fk, 'user_uuid')
    op.create_foreign_key(
        NEW_DONATION_FK, 'economy_donations', 'identity_users',
        ['reporter_uuid'], ['user_uuid'], ondelete='SET NULL',
    )


def downgrade() -> None:
    """Downgrade schema."""
    drop_donation_fks()
    role_fk = detach_role_user_fk()
    drop_donation_index(NEW_DONATION_INDEX)

    op.alter_column(
        'identity_users', 'user_uuid', new_column_name='user_id',
        existing_type=sa.Uuid(), existing_nullable=False,
    )
    op.alter_column(
        'economy_donations',
        'reporter',
        new_column_name='issuer',
        existing_type=sa.String(50),
        server_default='anonymous',
        existing_nullable=False,
    )
    op.alter_column(
        'economy_donations', 'reporter_uuid', new_column_name='issuer_user_id',
        existing_type=sa.Uuid(), existing_nullable=True,
    )
    op.alter_column(
        'economy_donations',
        'last_modified_by_uuid',
        new_column_name='last_modified_by_user_id',
        existing_type=sa.Uuid(),
        type_=sa.String(255),
        existing_nullable=True,
        nullable=True,
    )

    create_donation_index(OLD_DONATION_INDEX, 'issuer_user_id')
    attach_role_user_fk(role_fk, 'user_id')
    op.create_foreign_key(
        OLD_DONATION_FK, 'economy_donations', 'identity_users',
        ['issuer_user_id'], ['user_id'], ondelete='SET NULL',
    )
