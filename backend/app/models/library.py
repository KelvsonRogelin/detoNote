"""Biblioteca pessoal do usuario (relacao usuario x jogo)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    case,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import GameStatus, Priority, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.catalog import Game, Platform
    from app.models.user import User


class UserGame(Base):
    """Um unico registro por usuario/jogo (regra de negocio essencial)."""

    __tablename__ = "user_games"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_user_game"),
        CheckConstraint("progress >= 0 AND progress <= 100", name="ck_user_game_progress"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)

    status: Mapped[GameStatus] = mapped_column(enum_column(GameStatus), default=GameStatus.WANT_TO_PLAY)
    platform_id: Mapped[int | None] = mapped_column(
        ForeignKey("platforms.id", ondelete="SET NULL"), default=None
    )
    priority: Mapped[Priority | None] = mapped_column(enum_column(Priority), default=None)

    # Progresso percentual do usuario no jogo (independente do progresso do guia).
    progress: Mapped[int] = mapped_column(Integer, default=0)

    # Marco adicional: 100% / Platina NAO substitui o status "Concluído".
    platinum_achieved: Mapped[bool] = mapped_column(default=False)

    # Marcador "Comprado": quando ativo, os links de compra saem da tela.
    purchased: Mapped[bool] = mapped_column(default=False)

    # Anotacao privada do jogador.
    private_note: Mapped[str | None] = mapped_column(String(1000), default=None)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="library")
    game: Mapped["Game"] = relationship(back_populates="library_entries", lazy="joined")
    platform: Mapped[Optional["Platform"]] = relationship(lazy="joined")


# Ordenacao da biblioteca por prioridade: Alta -> Media -> Baixa; sem
# prioridade por ultimo. Reutilizada pela API e pelo portal.
PRIORITY_ORDER = case(
    (UserGame.priority == Priority.HIGH, 0),
    (UserGame.priority == Priority.MEDIUM, 1),
    (UserGame.priority == Priority.LOW, 2),
    else_=3,
)
