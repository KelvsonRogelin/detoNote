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
from app.models.enums import ChallengeShareStatus, ChallengeStatus, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.catalog import Game
    from app.models.user import User


class Challenge(Base):
    """Uma meta do jogador (ex.: zerar 4 jogos em 1 mes).

    Alem da contagem, o desafio pode fixar jogos especificos (ex.: "zerar o The
    Last of Us"): eles contam dentro da meta, mas so avancam quando concluidos.
    """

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
    games: Mapped[list["ChallengeGame"]] = relationship(
        back_populates="challenge",
        cascade="all, delete-orphan",
        order_by="ChallengeGame.position",
        lazy="selectin",
    )
    shares: Mapped[list["ChallengeShare"]] = relationship(
        back_populates="challenge",
        cascade="all, delete-orphan",
        order_by="ChallengeShare.id",
        lazy="selectin",
    )


class ChallengeShare(Base):
    """Convite para um amigo participar de um desafio.

    O desafio continua pertencendo ao criador (`Challenge.user_id`); este
    registro representa o convite e, depois de aceito, a participacao. Cada
    participante acompanha o proprio progresso (derivado da propria biblioteca)
    sobre a mesma meta e os mesmos jogos fixados.
    """

    __tablename__ = "challenge_shares"
    __table_args__ = (
        # Um convite por amigo em cada desafio.
        UniqueConstraint("challenge_id", "user_id", name="uq_challenge_share"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[int] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    status: Mapped[ChallengeShareStatus] = mapped_column(
        enum_column(ChallengeShareStatus), default=ChallengeShareStatus.PENDING, index=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )

    challenge: Mapped["Challenge"] = relationship(back_populates="shares")
    user: Mapped["User"] = relationship(
        back_populates="challenge_shares", lazy="joined"
    )


class ChallengeGame(Base):
    """Jogo fixado em um desafio (ex.: "zerar The Last of Us").

    Conta dentro do total da meta e, obrigatoriamente, precisa ser zerado no
    prazo para o desafio ser concluido.
    """

    __tablename__ = "challenge_games"

    challenge_id: Mapped[int] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"), primary_key=True
    )
    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    challenge: Mapped["Challenge"] = relationship(back_populates="games")
    game: Mapped["Game"] = relationship(lazy="joined")


class PlayCheckin(Base):
    """Registro diario "joguei hoje" (base da constancia/streak)."""

    __tablename__ = "play_checkins"
    __table_args__ = (UniqueConstraint("user_id", "checked_on", name="uq_play_checkin_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    checked_on: Mapped[date] = mapped_column(Date)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="play_checkins")
