"""Schemas dos desafios e do check-in diario ("joguei hoje")."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from app.models.enums import ChallengeShareStatus, ChallengeStatus, ChallengeUnit

if TYPE_CHECKING:  # pragma: no cover
    from app.core.challenges import ChallengeProgress, CheckinStats, ParticipantProgress
    from app.models import Challenge


class ChallengeCreate(BaseModel):
    """Meta informada pelo jogador (ex.: 4 jogos em 1 mes).

    O periodo comeca hoje; `duration_value`/`duration_unit` definem o prazo.
    `game_ids` opcional fixa jogos especificos da biblioteca: eles contam dentro
    da meta e precisam ser zerados no prazo.
    """

    target_count: int = Field(ge=1, le=365)
    duration_value: int = Field(ge=1, le=365)
    duration_unit: ChallengeUnit = ChallengeUnit.DAYS
    title: str | None = Field(default=None, max_length=120)
    game_ids: list[int] = Field(default_factory=list)


class ChallengeUpdate(BaseModel):
    """Atualizacao parcial: apenas os campos enviados sao alterados."""

    title: str | None = Field(default=None, max_length=120)
    target_count: int | None = Field(default=None, ge=1, le=365)
    status: ChallengeStatus | None = None


class ChallengeGameRead(BaseModel):
    """Jogo fixado em um desafio, com o estado (zerado ou nao) no periodo."""

    game_id: int
    title: str
    cover_url: str | None = None
    completed: bool = False


class ChallengeParticipantRead(BaseModel):
    """Progresso de um participante no desafio (placar lado a lado).

    Cada participante tem o proprio progresso sobre a mesma meta e os mesmos
    jogos fixados. `rank` define a posicao no placar e `is_me` marca o jogador.
    """

    rank: int
    user_id: int
    name: str
    is_owner: bool
    is_me: bool
    completed_count: int
    target_count: int
    progress_percent: int
    status: ChallengeStatus
    status_label: str


class ChallengeShareRead(BaseModel):
    """Convite/participacao de um amigo, do ponto de vista do dono."""

    id: int
    user_id: int
    name: str
    status: ChallengeShareStatus
    status_label: str
    created_at: datetime
    responded_at: datetime | None = None

    @classmethod
    def build(cls, share) -> "ChallengeShareRead":
        return cls(
            id=share.id,
            user_id=share.user_id,
            name=share.user.username or share.user.name,
            status=share.status,
            status_label=share.status.label,
            created_at=share.created_at,
            responded_at=share.responded_at,
        )


class ChallengeShareCreate(BaseModel):
    """Convite para um amigo participar de um desafio."""

    username: str = Field(min_length=1, max_length=30)


class ChallengeInviteRead(BaseModel):
    """Convite pendente exibido ao convidado, para aceitar ou recusar."""

    id: int
    challenge_id: int
    title: str
    target_count: int
    start_date: date
    end_date: date
    owner_name: str
    games: list[ChallengeGameRead] = Field(default_factory=list)
    created_at: datetime

    @classmethod
    def build(cls, share) -> "ChallengeInviteRead":
        challenge = share.challenge
        owner = challenge.user
        return cls(
            id=share.id,
            challenge_id=challenge.id,
            title=challenge.title,
            target_count=challenge.target_count,
            start_date=challenge.start_date,
            end_date=challenge.end_date,
            owner_name=owner.username or owner.name,
            games=[
                ChallengeGameRead(
                    game_id=item.game_id,
                    title=item.game.title,
                    cover_url=item.game.cover_url,
                    completed=False,
                )
                for item in challenge.games
            ],
            created_at=share.created_at,
        )


class ChallengeRead(BaseModel):
    """Desafio com o progresso calculado (nao persistido).

    O progresso/status mostrados sao os do jogador que consulta (`viewer_id`):
    dono ou participante convidado. `participants` traz o placar de todos, e
    `shares` lista os convites (preenchido apenas para o dono).
    """

    id: int
    title: str
    target_count: int
    completed_count: int
    remaining_count: int
    progress_percent: int
    start_date: date
    end_date: date
    period_days: int
    days_left: int
    status: ChallengeStatus
    status_label: str
    is_owner: bool = True
    owner_name: str = ""
    games: list[ChallengeGameRead] = Field(default_factory=list)
    participants: list[ChallengeParticipantRead] = Field(default_factory=list)
    shares: list[ChallengeShareRead] = Field(default_factory=list)
    created_at: datetime

    @classmethod
    def build(
        cls,
        challenge: "Challenge",
        *,
        progress: "ChallengeProgress",
        reference: date,
        viewer_id: int,
        participants: list["ParticipantProgress"],
    ) -> "ChallengeRead":
        completed_count = progress.completed_count
        completed_ids = progress.completed_game_ids
        target = max(1, challenge.target_count)
        is_owner = challenge.user_id == viewer_id
        viewer = next(
            (item for item in participants if item.user_id == viewer_id), None
        )
        status = viewer.status if viewer is not None else challenge.status
        achieved = status is ChallengeStatus.COMPLETED
        return cls(
            id=challenge.id,
            title=challenge.title,
            target_count=challenge.target_count,
            completed_count=completed_count,
            remaining_count=max(0, challenge.target_count - completed_count),
            progress_percent=min(100, int(round(completed_count * 100 / target))),
            start_date=challenge.start_date,
            end_date=challenge.end_date,
            period_days=(challenge.end_date - challenge.start_date).days + 1,
            days_left=0 if achieved else max(0, (challenge.end_date - reference).days),
            status=status,
            status_label=status.label,
            is_owner=is_owner,
            owner_name=challenge.user.username or challenge.user.name,
            games=[
                ChallengeGameRead(
                    game_id=item.game_id,
                    title=item.game.title,
                    cover_url=item.game.cover_url,
                    completed=item.game_id in completed_ids,
                )
                for item in challenge.games
            ],
            participants=[
                ChallengeParticipantRead(
                    rank=rank,
                    user_id=item.user_id,
                    name=cls._participant_name(challenge, item.user_id),
                    is_owner=item.is_owner,
                    is_me=item.user_id == viewer_id,
                    completed_count=item.progress.completed_count,
                    target_count=challenge.target_count,
                    progress_percent=min(
                        100, int(round(item.progress.completed_count * 100 / target))
                    ),
                    status=item.status,
                    status_label=item.status.label,
                )
                for rank, item in enumerate(participants, start=1)
            ],
            shares=(
                [ChallengeShareRead.build(share) for share in challenge.shares]
                if is_owner
                else []
            ),
            created_at=challenge.created_at,
        )

    @staticmethod
    def _participant_name(challenge: "Challenge", user_id: int) -> str:
        """Nome publico (username) do participante, seja dono ou convidado."""
        if user_id == challenge.user_id:
            user = challenge.user
        else:
            user = next(
                (share.user for share in challenge.shares if share.user_id == user_id),
                None,
            )
        return (user.username or user.name) if user is not None else "Jogador"


class CheckinRead(BaseModel):
    """Estado do habito diario do jogador."""

    checked_today: bool
    streak: int
    total_days: int
    last_checked_on: date | None = None

    @classmethod
    def build(cls, stats: "CheckinStats") -> "CheckinRead":
        return cls(
            checked_today=stats.checked_today,
            streak=stats.streak,
            total_days=stats.total_days,
            last_checked_on=stats.last_checked_on,
        )
