"""adiciona generos e edicoes e torna lancamento derivado da data

Revision ID: b3f7a2c91d40
Revises: d5a8b7c21f90
Create Date: 2026-12-03

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b3f7a2c91d40"
down_revision: Union[str, Sequence[str], None] = "d5a8b7c21f90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "genres",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=80), nullable=False, unique=True),
    )
    op.create_table(
        "editions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=80), nullable=False, unique=True),
    )

    # Preserva os generos e as edicoes ja usados no catalogo como opcoes iniciais.
    connection = op.get_bind()
    genres_table = sa.table("genres", sa.column("name", sa.String))
    editions_table = sa.table("editions", sa.column("name", sa.String))

    game_genres = connection.execute(
        sa.text("SELECT DISTINCT genre FROM games WHERE genre IS NOT NULL ORDER BY genre")
    ).scalars().all()
    if game_genres:
        connection.execute(genres_table.insert(), [{"name": name} for name in game_genres])

    offer_editions = set(
        connection.execute(
            sa.text("SELECT DISTINCT edition FROM game_offers WHERE edition IS NOT NULL")
        ).scalars().all()
    )
    edition_names = sorted({"Standard", "Limited"} | offer_editions)
    connection.execute(editions_table.insert(), [{"name": name} for name in edition_names])

    # A tag de lancamento agora e calculada pela data de lancamento.
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.drop_column("is_new_release")


def downgrade() -> None:
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("is_new_release", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
    op.drop_table("editions")
    op.drop_table("genres")
