"""Schemas dos desafios e do check-in diario ("joguei hoje")."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from app.models.enums import ChallengeStatus, ChallengeUnit

if TYPE_CHECKING:  # pragma: no cover
    from app.core.challenges import CheckinStats
    from app.models import Challenge


class ChallengeCreate(BaseModel):
    """Meta informada pelo jogador (ex.: 4 jogos em 1 mes).

    O periodo comeca hoje; `duration_value`/`duration_unit` definem o prazo.
    """

    target_count: int = Field(ge=1, le=365)
    duration_value: int = Field(ge=1, le=365)
    duration_unit: ChallengeUnit = ChallengeUnit.DAYS
    title: str | None = Field(default=None, max_length=120)


class ChallengeUpdate(BaseModel):
    """Atualizacao parcial: apenas os campos enviados sao alterados."""

    title: str | None = Field(default=None, max_length=120)
    target_count: int | None = Field(default=None, ge=1, le=365)
    status: ChallengeStatus | None = None


class ChallengeRead(BaseModel):
    """Desafio com o progresso calculado (nao persistido)."""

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
    created_at: datetime

    @classmethod
    def build(
        cls, challenge: "Challenge", *, completed_count: int, reference: date
    ) -> "ChallengeRead":
        target = max(1, challenge.target_count)
        achieved = completed_count >= challenge.target_count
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
            status=challenge.status,
            status_label=challenge.status.label,
            created_at=challenge.created_at,
        )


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
