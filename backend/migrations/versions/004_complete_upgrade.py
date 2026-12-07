"""complete upgrade: GST invoice fields, user name, raw_event status, ai_cache, background_job

Revision ID: 004
Revises: 003
Create Date: 2026-12-08

Non-destructive migration extending existing tables and adding backgroundjob / aicacheentry.
"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa
import sqlmodel

# revision identifiers, used by Alembic.
revision: str = '004'
down_revision: Union[str, None] = '003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_tables(bind) -> set[str]:
    if context.is_offline_mode():
        return set()
    insp = sa.inspect(bind)
    return set(insp.get_table_names())


def _existing_columns(bind, table_name: str) -> set[str]:
    if context.is_offline_mode():
        return set()
    insp = sa.inspect(bind)
    return {c["name"] for c in insp.get_columns(table_name)}


def _existing_indexes(bind, table_name: str) -> set[str]:
    if context.is_offline_mode():
        return set()
    insp = sa.inspect(bind)
    return {ix["name"] for ix in insp.get_indexes(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    # ---- 1. User: optional display name + business_id index ----
    user_cols = _existing_columns(bind, 'user')
    if 'name' not in user_cols:
        op.add_column('user', sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    if 'ix_user_business_id' not in _existing_indexes(bind, 'user'):
        op.create_index('ix_user_business_id', 'user', ['business_id'], unique=False)

    # ---- 2. RawEvent: status & error_message + business_id index ----
    raw_cols = _existing_columns(bind, 'rawevent')
    if 'status' not in raw_cols:
        op.add_column(
            'rawevent',
            sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default='received'),
        )
    if 'error_message' not in raw_cols:
        op.add_column('rawevent', sa.Column('error_message', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    if 'ix_rawevent_business_id' not in _existing_indexes(bind, 'rawevent'):
        op.create_index('ix_rawevent_business_id', 'rawevent', ['business_id'], unique=False)

    # ---- 3. Invoice: extended GST, payment, validation, and idempotency fields ----
    inv_cols = _existing_columns(bind, 'invoice')
    add_inv_cols = [
        ('seller_name', sa.Column('seller_name', sqlmodel.sql.sqltypes.AutoString(), nullable=True)),
        ('seller_gstin', sa.Column('seller_gstin', sqlmodel.sql.sqltypes.AutoString(), nullable=True)),
        ('buyer_name', sa.Column('buyer_name', sqlmodel.sql.sqltypes.AutoString(), nullable=True)),
        ('buyer_gstin', sa.Column('buyer_gstin', sqlmodel.sql.sqltypes.AutoString(), nullable=True)),
        ('currency', sa.Column('currency', sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default='INR')),
        ('cgst', sa.Column('cgst', sa.Float(), nullable=True)),
        ('sgst', sa.Column('sgst', sa.Float(), nullable=True)),
        ('igst', sa.Column('igst', sa.Float(), nullable=True)),
        ('discount', sa.Column('discount', sa.Float(), nullable=True)),
        ('paid_amount', sa.Column('paid_amount', sa.Float(), nullable=False, server_default='0')),
        ('notes', sa.Column('notes', sqlmodel.sql.sqltypes.AutoString(), nullable=True)),
        ('validation_warnings', sa.Column('validation_warnings', sa.JSON(), nullable=True)),
        ('idempotency_key', sa.Column('idempotency_key', sqlmodel.sql.sqltypes.AutoString(), nullable=True)),
    ]
    for col_name, col_def in add_inv_cols:
        if col_name not in inv_cols:
            op.add_column('invoice', col_def)

    inv_indexes = _existing_indexes(bind, 'invoice')
    if 'ix_invoice_invoice_number' not in inv_indexes:
        op.create_index('ix_invoice_invoice_number', 'invoice', ['invoice_number'], unique=False)
    if 'ix_invoice_idempotency_key' not in inv_indexes:
        op.create_index('ix_invoice_idempotency_key', 'invoice', ['idempotency_key'], unique=False)
    if 'ix_invoice_contact_id' not in inv_indexes:
        op.create_index('ix_invoice_contact_id', 'invoice', ['contact_id'], unique=False)

    # ---- 4. AICacheEntry (ensure tracked by Alembic) ----
    if 'aicacheentry' not in tables:
        op.create_table(
            'aicacheentry',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('cache_key', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column('namespace', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column('business_id', sa.Integer(), nullable=True),
            sa.Column('payload', sa.JSON(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('expires_at', sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index('ix_aicacheentry_cache_key', 'aicacheentry', ['cache_key'], unique=True)
        op.create_index('ix_aicacheentry_namespace', 'aicacheentry', ['namespace'], unique=False)
        op.create_index('ix_aicacheentry_business_id', 'aicacheentry', ['business_id'], unique=False)

    # ---- 5. BackgroundJob ----
    if 'backgroundjob' not in tables:
        op.create_table(
            'backgroundjob',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('job_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column('business_id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=True),
            sa.Column('job_type', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column('idempotency_key', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
            sa.Column('payload_meta', sa.JSON(), nullable=True),
            sa.Column('result', sa.JSON(), nullable=True),
            sa.Column('error_message', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
            sa.Column('attempts', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('max_attempts', sa.Integer(), nullable=False, server_default='3'),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('started_at', sa.DateTime(), nullable=True),
            sa.Column('completed_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['business_id'], ['business.id']),
            sa.ForeignKeyConstraint(['user_id'], ['user.id']),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index('ix_backgroundjob_job_id', 'backgroundjob', ['job_id'], unique=True)
        op.create_index('ix_backgroundjob_business_id', 'backgroundjob', ['business_id'], unique=False)
        op.create_index('ix_backgroundjob_user_id', 'backgroundjob', ['user_id'], unique=False)
        op.create_index('ix_backgroundjob_job_type', 'backgroundjob', ['job_type'], unique=False)
        op.create_index('ix_backgroundjob_status', 'backgroundjob', ['status'], unique=False)
        op.create_index('ix_backgroundjob_idempotency_key', 'backgroundjob', ['idempotency_key'], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    if 'backgroundjob' in tables:
        for ix in [
            'ix_backgroundjob_idempotency_key',
            'ix_backgroundjob_status',
            'ix_backgroundjob_job_type',
            'ix_backgroundjob_user_id',
            'ix_backgroundjob_business_id',
            'ix_backgroundjob_job_id',
        ]:
            op.drop_index(ix, table_name='backgroundjob')
        op.drop_table('backgroundjob')

    if 'aicacheentry' in tables:
        for ix in [
            'ix_aicacheentry_business_id',
            'ix_aicacheentry_namespace',
            'ix_aicacheentry_cache_key',
        ]:
            op.drop_index(ix, table_name='aicacheentry')
        op.drop_table('aicacheentry')

    for ix in ['ix_invoice_contact_id', 'ix_invoice_idempotency_key', 'ix_invoice_invoice_number']:
        if ix in _existing_indexes(bind, 'invoice'):
            op.drop_index(ix, table_name='invoice')

    for col in [
        'idempotency_key', 'validation_warnings', 'notes', 'paid_amount',
        'discount', 'igst', 'sgst', 'cgst', 'currency',
        'buyer_gstin', 'buyer_name', 'seller_gstin', 'seller_name',
    ]:
        if col in _existing_columns(bind, 'invoice'):
            op.drop_column('invoice', col)

    if 'ix_rawevent_business_id' in _existing_indexes(bind, 'rawevent'):
        op.drop_index('ix_rawevent_business_id', table_name='rawevent')
    for col in ['error_message', 'status']:
        if col in _existing_columns(bind, 'rawevent'):
            op.drop_column('rawevent', col)

    if 'ix_user_business_id' in _existing_indexes(bind, 'user'):
        op.drop_index('ix_user_business_id', table_name='user')
    if 'name' in _existing_columns(bind, 'user'):
        op.drop_column('user', 'name')
