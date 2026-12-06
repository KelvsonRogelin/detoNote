"""adiciona username ao usuario

Revision ID: a4f1c7e29b58
Revises: c8d2e4f61a97
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a4f1c7e29b58"
down_revision: Union[str, Sequence[str], None] = "c8d2e4f61a97"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Coluna nula para nao quebrar contas antigas: elas definem o username no
    # proximo login. O indice funcional garante a unicidade sem diferenciar
    # maiusculas/minusculas.
    op.add_column("users", sa.Column("username", sa.String(length=30), nullable=True))
    op.create_index(
        "uq_users_username_lower",
        "users",
        [sa.text("lower(username)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_users_username_lower", table_name="users")
    op.drop_column("users", "username")
