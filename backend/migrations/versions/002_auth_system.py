"""auth system: extend business, alter user, add authsession + useridentity

Revision ID: 002
Revises: 001
Create Date: 2026-08-10

Non-destructive: adds new columns/tables, renames hashed_password -> password_hash.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---- Business: add new columns ----
    op.add_column('business', sa.Column('business_uid', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('business_type', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('city', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('area', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('state', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('pincode', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('address', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('gstin', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('udyam_number', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('phone', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('email', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('business', sa.Column('verification_status', sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default='UNVERIFIED'))
    op.add_column('business', sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')))
    op.add_column('business', sa.Column('updated_at', sa.DateTime(), nullable=True))
    op.create_index('ix_business_business_uid', 'business', ['business_uid'], unique=True)

    # ---- User: add new columns, rename hashed_password -> password_hash ----
    op.add_column('user', sa.Column('phone', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('user', sa.Column('password_hash', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('user', sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')))
    op.add_column('user', sa.Column('is_verified', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('user', sa.Column('updated_at', sa.DateTime(), nullable=True))
    op.add_column('user', sa.Column('last_login_at', sa.DateTime(), nullable=True))
    # Backfill password_hash from legacy hashed_password, then drop old column
    op.execute('UPDATE "user" SET password_hash = hashed_password WHERE password_hash IS NULL')
    op.drop_column('user', 'hashed_password')
    if op.get_bind().dialect.name != 'sqlite':
        op.alter_column('user', 'password_hash', nullable=False)

    # ---- AuthSession table ----
    op.create_table(
        'authsession',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('refresh_token_hash', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('last_used_at', sa.DateTime(), nullable=True),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('replaced_by', sa.Integer(), nullable=True),
        sa.Column('user_agent', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('ip_address', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['user.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_authsession_user_id', 'authsession', ['user_id'])
    op.create_index('ix_authsession_refresh_token_hash', 'authsession', ['refresh_token_hash'], unique=True)

    # ---- UserIdentity table ----
    op.create_table(
        'useridentity',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('provider', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('provider_subject', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('provider', 'provider_subject', name='uq_identity_provider_subject'),
    )
    op.create_index('ix_useridentity_user_id', 'useridentity', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_useridentity_user_id', table_name='useridentity')
    op.drop_table('useridentity')
    op.drop_index('ix_authsession_refresh_token_hash', table_name='authsession')
    op.drop_index('ix_authsession_user_id', table_name='authsession')
    op.drop_table('authsession')
    op.add_column('user', sa.Column('hashed_password', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.execute('UPDATE "user" SET hashed_password = password_hash WHERE hashed_password IS NULL')
    op.drop_column('user', 'password_hash')
    op.drop_column('user', 'last_login_at')
    op.drop_column('user', 'updated_at')
    op.drop_column('user', 'is_verified')
    op.drop_column('user', 'is_active')
    op.drop_column('user', 'phone')
    op.drop_index('ix_business_business_uid', table_name='business')
    for col in ['updated_at', 'is_active', 'verification_status', 'email', 'phone',
                'udyam_number', 'gstin', 'address', 'pincode', 'state', 'area',
                'city', 'business_type', 'business_uid']:
        op.drop_column('business', col)
