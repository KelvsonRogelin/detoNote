"""adiciona jogos especificos nos desafios

Revision ID: f2b5a9c3d741
Revises: b3f7a2c91d40
Create Date: 2026-12-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f2b5a9c3d741"
down_revision: Union[str, Sequence[str], None] = "b3f7a2c91d40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "challenge_games",
        sa.Column("challenge_id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(["challenge_id"], ["challenges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("challenge_id", "game_id"),
    )
    op.create_index("ix_challenge_games_game_id", "challenge_games", ["game_id"])


def downgrade() -> None:
    op.drop_index("ix_challenge_games_game_id", table_name="challenge_games")
    op.drop_table("challenge_games")
