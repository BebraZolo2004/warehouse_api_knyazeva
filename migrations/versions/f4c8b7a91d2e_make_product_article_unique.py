
"""make product article unique

Revision ID: f4c8b7a91d2e
Revises: ae46722fab9a
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f4c8b7a91d2e"
down_revision: Union[str, Sequence[str], None] = "ae46722fab9a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    # Исправляем повторяющиеся артикулы, сохраняя все товары.
    rows = bind.execute(
        sa.text("SELECT id, article FROM products ORDER BY id")
    ).fetchall()

    seen = set()
    existing = {row.article for row in rows}

    for row in rows:
        if row.article in seen:
            new_article = f"{row.article}-DUP-{row.id}"

            while new_article in existing:
                new_article += "-X"

            bind.execute(
                sa.text(
                    "UPDATE products SET article = :article WHERE id = :id"
                ),
                {"article": new_article, "id": row.id}
            )

            existing.add(new_article)

        else:
            seen.add(row.article)

    # Заменяем обычный индекс уникальным.
    op.drop_index("ix_products_article", table_name="products")

    op.create_index(
        "ix_products_article",
        "products",
        ["article"],
        unique=True
    )


def downgrade() -> None:
    op.drop_index("ix_products_article", table_name="products")

    op.create_index(
        "ix_products_article",
        "products",
        ["article"],
        unique=False
    )
