"""adiciona processamento administrativo de capas

Revision ID: 9c4d8e2f6a1b
Revises: e7f2a4c9b1d6
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9c4d8e2f6a1b"
down_revision: Union[str, Sequence[str], None] = "e7f2a4c9b1d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "cover_automation_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("include_existing", sa.Boolean(), nullable=False),
        sa.Column("replace_existing", sa.Boolean(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("processed", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cover_automation_jobs_mode", "cover_automation_jobs", ["mode"])
    op.create_index("ix_cover_automation_jobs_status", "cover_automation_jobs", ["status"])
    op.create_index("ix_cover_automation_jobs_created_by", "cover_automation_jobs", ["created_by"])

    op.create_table(
        "cover_automation_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("preview_status", sa.String(length=24), nullable=False),
        sa.Column("application_status", sa.String(length=24), nullable=False),
        sa.Column("match_status", sa.String(length=24), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("candidates", sa.JSON(), nullable=False),
        sa.Column("selected_sgdb_game_id", sa.Integer(), nullable=True),
        sa.Column("selected_sgdb_title", sa.String(length=250), nullable=True),
        sa.Column("grid_options", sa.JSON(), nullable=False),
        sa.Column("selected_grid_id", sa.Integer(), nullable=True),
        sa.Column("selected_grid_url", sa.Text(), nullable=True),
        sa.Column("selected_grid_thumb", sa.Text(), nullable=True),
        sa.Column("local_cover_url", sa.String(length=500), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["cover_automation_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "game_id", name="uq_cover_automation_job_game"),
    )
    op.create_index("ix_cover_automation_items_job_id", "cover_automation_items", ["job_id"])
    op.create_index("ix_cover_automation_items_game_id", "cover_automation_items", ["game_id"])
    op.create_index(
        "ix_cover_automation_items_preview_status",
        "cover_automation_items",
        ["preview_status"],
    )

    op.create_table(
        "cover_automation_locks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    lock_table = sa.table(
        "cover_automation_locks",
        sa.column("id", sa.Integer()),
    )
    op.bulk_insert(lock_table, [{"id": 1}])


def downgrade() -> None:
    op.drop_table("cover_automation_locks")
    op.drop_index(
        "ix_cover_automation_items_preview_status",
        table_name="cover_automation_items",
    )
    op.drop_index("ix_cover_automation_items_game_id", table_name="cover_automation_items")
    op.drop_index("ix_cover_automation_items_job_id", table_name="cover_automation_items")
    op.drop_table("cover_automation_items")
    op.drop_index("ix_cover_automation_jobs_created_by", table_name="cover_automation_jobs")
    op.drop_index("ix_cover_automation_jobs_status", table_name="cover_automation_jobs")
    op.drop_index("ix_cover_automation_jobs_mode", table_name="cover_automation_jobs")
    op.drop_table("cover_automation_jobs")
