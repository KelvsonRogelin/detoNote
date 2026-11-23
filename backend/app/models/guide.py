"""Detonados e guias: estrutura navegavel em secoes/etapas."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import GuideStatus, GuideType, SpoilerLevel, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.catalog import Game
    from app.models.user import User


class Guide(Base):
    """Guia/detonado vinculado a um jogo."""

    __tablename__ = "guides"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), default=None)

    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(220), unique=True, index=True)
    type: Mapped[GuideType] = mapped_column(enum_column(GuideType), default=GuideType.WALKTHROUGH)
    summary: Mapped[str | None] = mapped_column(String(500), default=None)
    spoiler_level: Mapped[SpoilerLevel] = mapped_column(enum_column(SpoilerLevel), default=SpoilerLevel.NONE)
    status: Mapped[GuideStatus] = mapped_column(enum_column(GuideStatus), default=GuideStatus.DRAFT)

    # Registro editorial exigido no documento (autoria/licenca/atualizacao).
    source: Mapped[str | None] = mapped_column(String(300), default=None)
    license: Mapped[str | None] = mapped_column(String(120), default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    game: Mapped["Game"] = relationship(back_populates="guides", lazy="joined")
    author: Mapped[Optional["User"]] = relationship(back_populates="guides")
    sections: Mapped[list["GuideSection"]] = relationship(
        back_populates="guide",
        cascade="all, delete-orphan",
        order_by="GuideSection.position",
    )


class GuideSection(Base):
    """Etapa/secao de um guia. `position` define a ordem de leitura."""

    __tablename__ = "guide_sections"
    __table_args__ = (UniqueConstraint("guide_id", "position", name="uq_guide_section_position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    guide_id: Mapped[int] = mapped_column(ForeignKey("guides.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)

    guide: Mapped["Guide"] = relationship(back_populates="sections")
    progress_entries: Mapped[list["GuideProgress"]] = relationship(
        back_populates="section", cascade="all, delete-orphan"
    )


class GuideProgress(Base):
    """Etapa marcada como concluida por um usuario.

    Regra de negocio: o progresso do guia e independente do status geral do jogo.
    """

    __tablename__ = "guide_progress"
    __table_args__ = (UniqueConstraint("user_id", "guide_section_id", name="uq_guide_progress"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    guide_section_id: Mapped[int] = mapped_column(
        ForeignKey("guide_sections.id", ondelete="CASCADE"), index=True
    )
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="guide_progress")
    section: Mapped["GuideSection"] = relationship(back_populates="progress_entries")
