"""add users and product ownership

Revision ID: ae46722fab9a
Revises: cbd185d57b5b
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ae46722fab9a"
down_revision: Union[str, Sequence[str], None] = "cbd185d57b5b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table("users") as batch_op:
        batch_op.create_index("ix_users_id", ["id"], unique=False)
        batch_op.create_index("ix_users_username", ["username"], unique=True)

    with op.batch_alter_table("products") as batch_op:
        batch_op.add_column(
            sa.Column("owner_id", sa.Integer(), nullable=True)
        )
        batch_op.create_index(
            "ix_products_owner_id",
            ["owner_id"],
            unique=False
        )
        batch_op.create_foreign_key(
            "fk_products_owner_id_users",
            "users",
            ["owner_id"],
            ["id"],
            ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_constraint(
            "fk_products_owner_id_users",
            type_="foreignkey"
        )
        batch_op.drop_index("ix_products_owner_id")
        batch_op.drop_column("owner_id")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_username")
        batch_op.drop_index("ix_users_id")

    op.drop_table("users")