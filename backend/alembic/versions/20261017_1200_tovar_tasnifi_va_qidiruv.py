"""tovar tasnifi va noaniq qidiruv

Revision ID: 3c9e5b2f8a41
Revises: 7a835f1ba03d
Create Date: 2026-10-17 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.search_text import build_search_text

revision: str = '3c9e5b2f8a41'
down_revision: Union[str, None] = '7a835f1ba03d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # pg_trgm PostgreSQL 13+ da «trusted» kengaytma: superuser shart emas,
    # baza egasi o'rnata oladi.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.add_column('products', sa.Column('search_keywords', sa.Text(), nullable=True))
    op.add_column(
        'products',
        sa.Column('search_text', sa.Text(), server_default='', nullable=False),
    )

    # Mavjud tovarlar: `search_text` Python'da hisoblanadi (transliteratsiya
    # SQL'da yozilsa, ilova bilan ikki xil natija chiqib qolishi mumkin edi).
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, name, search_keywords FROM products")).all()
    for row in rows:
        conn.execute(
            sa.text("UPDATE products SET search_text = :t WHERE id = :id"),
            {"t": build_search_text(row.name, row.search_keywords), "id": row.id},
        )

    op.create_index(
        'ix_product_search_text_trgm',
        'products',
        ['search_text'],
        unique=False,
        postgresql_using='gin',
        postgresql_ops={'search_text': 'gin_trgm_ops'},
    )


def downgrade() -> None:
    op.drop_index('ix_product_search_text_trgm', table_name='products')
    op.drop_column('products', 'search_text')
    op.drop_column('products', 'search_keywords')
    # Kengaytma o'chirilmaydi: boshqa jadval yoki qo'lda yozilgan so'rov
    # unga tayanayotgan bo'lishi mumkin.
