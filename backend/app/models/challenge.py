"""Desafios do jogador: metas de jogos zerados dentro de um periodo.

O progresso NAO e armazenado: e sempre calculado a partir da biblioteca
(`UserGame.completed_at` dentro de [start_date, end_date]). Assim basta marcar o
jogo como "Concluído" na biblioteca para o desafio avancar.
"""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import ChallengeStatus, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.user import User


class Challenge(Base):
    """Uma meta do jogador (ex.: zerar 4 jogos em 1 mes)."""

    __tablename__ = "challenges"
    __table_args__ = (
        CheckConstraint("target_count > 0", name="ck_challenge_target_count"),
        CheckConstraint("end_date >= start_date", name="ck_challenge_dates"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    title: Mapped[str] = mapped_column(String(120))
    target_count: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)

    status: Mapped[ChallengeStatus] = mapped_column(
        enum_column(ChallengeStatus), default=ChallengeStatus.ACTIVE
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="challenges")


class PlayCheckin(Base):
    """Registro diario "joguei hoje" (base da constancia/streak)."""

    __tablename__ = "play_checkins"
    __table_args__ = (UniqueConstraint("user_id", "checked_on", name="uq_play_checkin_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    checked_on: Mapped[date] = mapped_column(Date)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="play_checkins")
