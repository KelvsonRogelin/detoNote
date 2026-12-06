"""Estado persistente da automacao administrativa de capas."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class CoverAutomationJob(Base):
    __tablename__ = "cover_automation_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    mode: Mapped[str] = mapped_column(String(20), default="preview", index=True)
    status: Mapped[str] = mapped_column(String(24), default="running", index=True)
    include_existing: Mapped[bool] = mapped_column(Boolean, default=False)
    replace_existing: Mapped[bool] = mapped_column(Boolean, default=False)
    total: Mapped[int] = mapped_column(Integer, default=0)
    processed: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    items: Mapped[list["CoverAutomationItem"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", lazy="selectin"
    )


class CoverAutomationItem(Base):
    __tablename__ = "cover_automation_items"
    __table_args__ = (
        UniqueConstraint("job_id", "game_id", name="uq_cover_automation_job_game"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("cover_automation_jobs.id", ondelete="CASCADE"), index=True
    )
    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True
    )
    preview_status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    application_status: Mapped[str] = mapped_column(String(24), default="not_started")
    match_status: Mapped[str | None] = mapped_column(String(24), default=None)
    confidence: Mapped[float | None] = mapped_column(Float, default=None)
    candidates: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    selected_sgdb_game_id: Mapped[int | None] = mapped_column(Integer, default=None)
    selected_sgdb_title: Mapped[str | None] = mapped_column(String(250), default=None)
    grid_options: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    selected_grid_id: Mapped[int | None] = mapped_column(Integer, default=None)
    selected_grid_url: Mapped[str | None] = mapped_column(Text, default=None)
    selected_grid_thumb: Mapped[str | None] = mapped_column(Text, default=None)
    local_cover_url: Mapped[str | None] = mapped_column(String(500), default=None)
    reason: Mapped[str | None] = mapped_column(Text, default=None)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    job: Mapped[CoverAutomationJob] = relationship(back_populates="items")


class CoverAutomationLock(Base):
    """Linha unica bloqueada durante cada lote para serializar workers."""

    __tablename__ = "cover_automation_locks"

    id: Mapped[int] = mapped_column(primary_key=True)
