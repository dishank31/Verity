"""rich invoice schema for parsed-bill review workflow

Revision ID: 003
Revises: 002
Create Date: 2026-08-12

Rebuilds the legacy `invoice` table (amount/type/description) into the rich
parsed-bill schema (direction, counterparty, amounts, line_items, review
workflow). Existing rows are preserved where a mapping exists:

  amount      -> total_amount
  type        -> direction   ('inflow'/'outflow' kept; anything else -> 'outflow')
  due_date    -> due_date    (cast date -> timestamp)
  description -> raw_text
  status      -> status      (legacy values mapped into the review vocabulary)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    # ---- 1. Create the new table ----
    op.create_table(
        'invoice_new',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), nullable=False),
        sa.Column('direction', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('counterparty_name', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('counterparty_type', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('invoice_number', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('issue_date', sa.DateTime(), nullable=True),
        sa.Column('due_date', sa.DateTime(), nullable=True),
        sa.Column('subtotal', sa.Float(), nullable=False),
        sa.Column('tax_amount', sa.Float(), nullable=False),
        sa.Column('total_amount', sa.Float(), nullable=False),
        sa.Column('payment_status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('line_items', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('raw_text', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('source', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('source_file_path', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('parsed_by', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('confidence', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('contact_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('confirmed_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['business_id'], ['business.id']),
        sa.ForeignKeyConstraint(['contact_id'], ['contact.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_invoice_new_business_id'), 'invoice_new', ['business_id'], unique=False)

    # ---- 2. Copy legacy rows across (best-effort mapping) ----
    if bind.dialect.name == "postgresql":
        bind.execute(sa.text("""
            INSERT INTO invoice_new (
                id, business_id, direction, counterparty_name, counterparty_type,
                invoice_number, issue_date, due_date, subtotal, tax_amount,
                total_amount, payment_status, line_items, raw_text, source,
                source_file_path, parsed_by, status, confidence, contact_id,
                created_at, confirmed_at
            )
            SELECT
                id,
                business_id,
                CASE WHEN type IN ('inflow', 'outflow') THEN type ELSE 'outflow' END,
                NULL, NULL,
                NULL, NULL,
                due_date::timestamp,
                0.0, 0.0,
                amount,
                'unknown',
                NULL,
                description,
                'upload',
                NULL, NULL,
                CASE WHEN status IN ('pending_review', 'confirmed', 'rejected')
                     THEN status ELSE 'confirmed' END,
                NULL,
                contact_id,
                NOW(),
                NULL
            FROM invoice
        """))

        # ---- 3. Keep the PK sequence ahead of the copied ids ----
        bind.execute(sa.text("""
            SELECT setval(pg_get_serial_sequence('invoice_new', 'id'),
                          COALESCE((SELECT MAX(id) FROM invoice_new), 1))
        """))

        # ---- 4. Drop the FK from transaction -> invoice, swap tables, re-add ----
        op.drop_constraint('transaction_invoice_id_fkey', 'transaction', type_='foreignkey')
        op.drop_table('invoice')
        op.rename_table('invoice_new', 'invoice')
        op.create_index(op.f('ix_invoice_business_id'), 'invoice', ['business_id'], unique=False)
        op.drop_index(op.f('ix_invoice_new_business_id'), table_name='invoice')
        op.create_foreign_key(
            'transaction_invoice_id_fkey', 'transaction', 'invoice',
            ['invoice_id'], ['id'],
        )
    else:
        bind.execute(sa.text("""
            INSERT INTO invoice_new (
                id, business_id, direction, counterparty_name, counterparty_type,
                invoice_number, issue_date, due_date, subtotal, tax_amount,
                total_amount, payment_status, line_items, raw_text, source,
                source_file_path, parsed_by, status, confidence, contact_id,
                created_at, confirmed_at
            )
            SELECT
                id,
                business_id,
                CASE WHEN type IN ('inflow', 'outflow') THEN type ELSE 'outflow' END,
                NULL, NULL,
                NULL, NULL,
                due_date,
                0.0, 0.0,
                amount,
                'unknown',
                NULL,
                description,
                'upload',
                NULL, NULL,
                CASE WHEN status IN ('pending_review', 'confirmed', 'rejected')
                     THEN status ELSE 'confirmed' END,
                NULL,
                contact_id,
                CURRENT_TIMESTAMP,
                NULL
            FROM invoice
        """))
        op.drop_table('invoice')
        op.rename_table('invoice_new', 'invoice')
        op.create_index(op.f('ix_invoice_business_id'), 'invoice', ['business_id'], unique=False)


def downgrade() -> None:
    bind = op.get_bind()

    op.create_table(
        'invoice_old',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), nullable=False),
        sa.Column('contact_id', sa.Integer(), nullable=True),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('type', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=True),
        sa.Column('description', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.ForeignKeyConstraint(['business_id'], ['business.id']),
        sa.ForeignKeyConstraint(['contact_id'], ['contact.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    bind.execute(sa.text("""
        INSERT INTO invoice_old (id, business_id, contact_id, amount, type, status, due_date, description)
        SELECT id, business_id, contact_id, total_amount, direction, status,
               due_date::date, raw_text
        FROM invoice
    """))

    bind.execute(sa.text("""
        SELECT setval(pg_get_serial_sequence('invoice_old', 'id'),
                      COALESCE((SELECT MAX(id) FROM invoice_old), 1))
    """))

    op.drop_constraint('transaction_invoice_id_fkey', 'transaction', type_='foreignkey')
    op.drop_table('invoice')
    op.rename_table('invoice_old', 'invoice')
    op.create_foreign_key(
        'transaction_invoice_id_fkey', 'transaction', 'invoice',
        ['invoice_id'], ['id'],
    )
