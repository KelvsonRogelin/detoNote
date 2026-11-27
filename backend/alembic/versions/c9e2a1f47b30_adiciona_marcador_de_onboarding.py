"""adiciona marcador de onboarding no usuario

Revision ID: c9e2a1f47b30
Revises: b7c1e4f92a63
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c9e2a1f47b30"
down_revision: Union[str, Sequence[str], None] = "b7c1e4f92a63"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("onboarding_seen_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("onboarding_seen_at")
