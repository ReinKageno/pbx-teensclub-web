"""v0.18

Revision ID: 974c861c5bb6
Revises: f0689594b4e7
Create Date: 2026-12-29 15:44:23.574678

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '974c861c5bb6'
down_revision: Union[str, Sequence[str], None] = 'f0689594b4e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# noinspection SqlDialectInspection
def upgrade() -> None:
    op.create_table(
        'oracle_code',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_uuid', sa.Uuid(), nullable=False),
        sa.Column('user_code', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False
        ),
        sa.Column(
            'expires_at',
            sa.DateTime(timezone=True),
            nullable=False
        ),
        sa.PrimaryKeyConstraint(
            'id',
            'user_code',
            name=op.f('pk_oracle_code')
        ),
    )

    op.alter_column(
        'identity_users',
        'user_id',
        new_column_name='user_uuid',
        existing_type=sa.Uuid(),
        existing_nullable=False
    )

    op.alter_column(
        'authorization_user_roles',
        'user_id',
        new_column_name='user_uuid',
        existing_type=sa.Uuid(),
        existing_nullable=False
    )

    op.execute("""
        ALTER TABLE authorization_user_roles
        RENAME CONSTRAINT
            fk_user_roles_user_id_users
        TO fk_authorization_user_roles_user_uuid_identity_users
    """)

    op.add_column(
        'economy_donations',
        sa.Column(
            'donation_uuid',
            sa.Uuid(),
            server_default=sa.text('gen_random_uuid()'),
            nullable=False
        )
    )

    op.alter_column(
        'economy_donations',
        'donation_uuid',
        existing_type=sa.Uuid(),
        server_default=None
    )

    op.alter_column(
        'economy_donations',
        'issuer',
        new_column_name='reporter',
        existing_type=sa.String(50),
        existing_nullable=False
    )

    op.alter_column(
        'economy_donations',
        'issuer_user_id',
        new_column_name='reporter_uuid',
        existing_type=sa.Uuid(),
        existing_nullable=True
    )

    op.alter_column(
        'economy_donations',
        'last_modified_by_user_id',
        new_column_name='last_reported_by_user_uuid',
        existing_type=sa.Uuid(),
        existing_nullable=True
    )

    op.execute("""
        ALTER INDEX ix_economy_donations_issuer_user_id
        RENAME TO ix_economy_donations_reporter_uuid
    """)

    op.create_foreign_key(
        'fk_donations_issuer_user_uuid_user',
        'economy_donations',
        'identity_users',
        ['reporter_uuid'],
        ['user_uuid'],
        ondelete='SET NULL'
    )

    op.drop_constraint(
        op.f('fk_donations_issuer_user_id_user'),
        'economy_donations',
        type_='foreignkey'
    )


# noinspection SqlDialectInspection
def downgrade() -> None:
    # Economy: restore foreign key
    op.drop_constraint(
        'fk_donations_issuer_user_uuid_user',
        'economy_donations',
        type_='foreignkey'
    )

    op.create_foreign_key(
        op.f('fk_donations_issuer_user_id_user'),
        'economy_donations',
        'identity_users',
        ['reporter_uuid'],
        ['user_uuid'],
        ondelete='SET NULL'
    )

    # Economy: restore index name
    op.execute("""
        ALTER INDEX ix_economy_donations_reporter_uuid
        RENAME TO ix_economy_donations_issuer_user_id
    """)

    # Economy: restore column names
    op.alter_column(
        'economy_donations',
        'last_reported_by_user_uuid',
        new_column_name='last_modified_by_user_id',
        existing_type=sa.Uuid(),
        existing_nullable=True
    )

    op.alter_column(
        'economy_donations',
        'reporter_uuid',
        new_column_name='issuer_user_id',
        existing_type=sa.Uuid(),
        existing_nullable=True
    )

    op.alter_column(
        'economy_donations',
        'reporter',
        new_column_name='issuer',
        existing_type=sa.String(50),
        existing_nullable=False
    )

    op.drop_column(
        'economy_donations',
        'donation_uuid'
    )

    # Authorization: restore constraint name
    op.execute("""
        ALTER TABLE authorization_user_roles
        RENAME CONSTRAINT
            fk_authorization_user_roles_user_uuid_identity_users
        TO fk_user_roles_user_id_users
    """)

    # Authorization: restore column name
    op.alter_column(
        'authorization_user_roles',
        'user_uuid',
        new_column_name='user_id',
        existing_type=sa.Uuid(),
        existing_nullable=False
    )

    # Identity: restore column name
    op.alter_column(
        'identity_users',
        'user_uuid',
        new_column_name='user_id',
        existing_type=sa.Uuid(),
        existing_nullable=False
    )

    # Oracle
    op.drop_table('oracle_code')
    # ### end Alembic commands ###
