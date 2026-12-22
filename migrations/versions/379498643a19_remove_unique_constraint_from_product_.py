"""remove unique constraint from product article

Revision ID: 379498643a19
Revises: f4c8b7a91d2e
"""

from typing import Sequence, Union

from alembic import op


revision: str = "379498643a19"
down_revision: Union[str, Sequence[str], None] = "f4c8b7a91d2e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Заменяем уникальный индекс обычным.
    op.drop_index("ix_products_article", table_name="products")

    op.create_index(
        "ix_products_article",
        "products",
        ["article"],
        unique=False
    )


def downgrade() -> None:
    # Возвращаем уникальный индекс.
    op.drop_index("ix_products_article", table_name="products")

    op.create_index(
        "ix_products_article",
        "products",
        ["article"],
        unique=True
    )