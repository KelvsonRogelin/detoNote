"""adiciona marcador comprado na biblioteca

Revision ID: a71f3c9d2e04
Revises: c54d8a7e1b92
Create Date: 2026-11-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a71f3c9d2e04"
down_revision: Union[str, Sequence[str], None] = "c54d8a7e1b92"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("user_games", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "purchased",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("user_games", schema=None) as batch_op:
        batch_op.drop_column("purchased")
