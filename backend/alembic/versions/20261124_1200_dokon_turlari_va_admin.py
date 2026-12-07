"""do'kon turlari, quyi do'konlar va asosiy admin

Revision ID: 5d1f7a9c2e60
Revises: 3c9e5b2f8a41
Create Date: 2026-11-24 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '5d1f7a9c2e60'
down_revision: Union[str, None] = '3c9e5b2f8a41'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Mavjud do'konlar "universal" turini oladi: ularning kategoriyalari
    # allaqachon bor, birliklar esa eng keng to'plam bo'lishi kerak.
    op.add_column(
        'stores',
        sa.Column('store_type', sa.String(length=32), server_default='general', nullable=False),
    )
    op.add_column('stores', sa.Column('parent_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_stores_parent_id'), 'stores', ['parent_id'], unique=False)
    op.create_foreign_key(
        'fk_stores_parent_id', 'stores', 'stores', ['parent_id'], ['id'], ondelete='SET NULL'
    )

    op.add_column(
        'users',
        sa.Column('is_superadmin', sa.Boolean(), server_default='false', nullable=False),
    )


def downgrade() -> None:
    op.drop_column('users', 'is_superadmin')
    op.drop_constraint('fk_stores_parent_id', 'stores', type_='foreignkey')
    op.drop_index(op.f('ix_stores_parent_id'), table_name='stores')
    op.drop_column('stores', 'parent_id')
    op.drop_column('stores', 'store_type')
