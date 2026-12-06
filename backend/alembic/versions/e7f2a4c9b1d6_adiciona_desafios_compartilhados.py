"""adiciona desafios compartilhados

Revision ID: e7f2a4c9b1d6
Revises: a4f1c7e29b58
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7f2a4c9b1d6"
down_revision: Union[str, Sequence[str], None] = "a4f1c7e29b58"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Convite/participacao de um amigo em um desafio. O desafio continua do
    # criador; cada linha liga um amigo ao desafio, com o proprio progresso
    # derivado da biblioteca dele.
    op.create_table(
        "challenge_shares",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("challenge_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "accepted",
                "declined",
                name="challengesharestatus",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["challenge_id"], ["challenges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("challenge_id", "user_id", name="uq_challenge_share"),
    )
    op.create_index("ix_challenge_shares_challenge_id", "challenge_shares", ["challenge_id"])
    op.create_index("ix_challenge_shares_user_id", "challenge_shares", ["user_id"])
    op.create_index("ix_challenge_shares_status", "challenge_shares", ["status"])


def downgrade() -> None:
    op.drop_index("ix_challenge_shares_status", table_name="challenge_shares")
    op.drop_index("ix_challenge_shares_user_id", table_name="challenge_shares")
    op.drop_index("ix_challenge_shares_challenge_id", table_name="challenge_shares")
    op.drop_table("challenge_shares")
