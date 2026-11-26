"""adiciona anexo nos chamados de suporte

Revision ID: e4c7a91b2f38
Revises: d9f2b1c47a10
Create Date: 2026-11-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e4c7a91b2f38"
down_revision: Union[str, Sequence[str], None] = "d9f2b1c47a10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("support_requests", schema=None) as batch_op:
        batch_op.add_column(sa.Column("attachment_url", sa.String(length=255), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("support_requests", schema=None) as batch_op:
        batch_op.drop_column("attachment_url")
