"""Avaliacoes pessoais dos usuarios.

Decisao (Fase 1): nota inteira de 0 a 10.
Para trocar por "1 a 5 estrelas", altere apenas `SCORE_MIN`/`SCORE_MAX` abaixo
e a validacao em `app/schemas/review.py` - nenhum modelo precisa mudar.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
from app.models.enums import ReviewVisibility, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.catalog import Game
    from app.models.user import User

SCORE_MIN = 0
SCORE_MAX = 10


class Review(Base):
    """Uma avaliacao por usuario/jogo."""

    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_user_game_review"),
        CheckConstraint(f"score >= {SCORE_MIN} AND score <= {SCORE_MAX}", name="ck_review_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)

    score: Mapped[int] = mapped_column(Integer)
    title: Mapped[str | None] = mapped_column(String(150), default=None)
    body: Mapped[str | None] = mapped_column(Text, default=None)

    # Conteudo com spoiler deve ser identificado e ocultado por padrao.
    contains_spoilers: Mapped[bool] = mapped_column(Boolean, default=False)
    visibility: Mapped[ReviewVisibility] = mapped_column(
        enum_column(ReviewVisibility), default=ReviewVisibility.PRIVATE
    )

    # Opcionais informados pelo usuario.
    platform_id: Mapped[int | None] = mapped_column(
        ForeignKey("platforms.id", ondelete="SET NULL"), default=None
    )
    finished_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="reviews")
    game: Mapped["Game"] = relationship(back_populates="reviews", lazy="joined")
