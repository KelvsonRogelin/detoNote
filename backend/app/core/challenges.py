"""Regras de negocio dos desafios (metas de jogos zerados em um periodo).

O progresso e sempre derivado da biblioteca: conta os jogos marcados como
"Concluído" cujo `completed_at` cai dentro de [start_date, end_date]. O status
do desafio (em andamento / concluido / nao cumprido / cancelado) tambem e
avaliado aqui, para que API e portal usem exatamente a mesma regra.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Challenge,
    ChallengeStatus,
    ChallengeUnit,
    GameStatus,
    PlayCheckin,
    UserGame,
)


def today() -> date:
    return datetime.now(UTC).date()


def _add_months(reference: date, months: int) -> date:
    """Soma meses respeitando o fim do mes (31/01 + 1 mes -> 28/02)."""
    month_index = reference.month - 1 + months
    year = reference.year + month_index // 12
    month = month_index % 12 + 1
    day = min(reference.day, monthrange(year, month)[1])
    return date(year, month, day)


def compute_end_date(start: date, value: int, unit: ChallengeUnit) -> date:
    """Ultimo dia (inclusivo) do periodo do desafio."""
    if unit is ChallengeUnit.DAYS:
        end = start + timedelta(days=value)
    elif unit is ChallengeUnit.WEEKS:
        end = start + timedelta(weeks=value)
    elif unit is ChallengeUnit.MONTHS:
        end = _add_months(start, value)
    else:
        end = _add_months(start, value * 12)
    return end - timedelta(days=1)


def default_title(target_count: int, value: int, unit: ChallengeUnit) -> str:
    game_word = "jogo" if target_count == 1 else "jogos"
    unit_word = unit.singular if value == 1 else unit.label
    return f"Zerar {target_count} {game_word} em {value} {unit_word}"


def count_completed(db: Session, challenge: Challenge) -> int:
    """Jogos zerados pelo usuario dentro do periodo do desafio."""
    start = datetime.combine(challenge.start_date, time.min, tzinfo=UTC)
    end = datetime.combine(challenge.end_date, time.max, tzinfo=UTC)
    return (
        db.scalar(
            select(func.count())
            .select_from(UserGame)
            .where(
                UserGame.user_id == challenge.user_id,
                UserGame.status == GameStatus.COMPLETED,
                UserGame.completed_at.is_not(None),
                UserGame.completed_at >= start,
                UserGame.completed_at <= end,
            )
        )
        or 0
    )


def evaluate_status(
    challenge: Challenge, completed_count: int, reference: date
) -> ChallengeStatus:
    """Status efetivo do desafio (cancelamento tem prioridade)."""
    if challenge.status is ChallengeStatus.CANCELLED:
        return ChallengeStatus.CANCELLED
    if completed_count >= challenge.target_count:
        return ChallengeStatus.COMPLETED
    if reference > challenge.end_date:
        return ChallengeStatus.FAILED
    return ChallengeStatus.ACTIVE


def sync_challenges(
    db: Session, challenges: list[Challenge], *, reference: date | None = None
) -> dict[int, int]:
    """Recalcula o progresso e persiste mudancas de status de uma lista.

    Retorna um mapa `challenge_id -> total zerado`, para quem exibe nao precisar
    consultar o banco de novo.
    """
    reference = reference or today()
    counts: dict[int, int] = {}
    dirty = False
    for challenge in challenges:
        completed = count_completed(db, challenge)
        counts[challenge.id] = completed
        status = evaluate_status(challenge, completed, reference)
        if status is not challenge.status:
            challenge.status = status
            dirty = True
    if dirty:
        db.commit()
    return counts


@dataclass(frozen=True)
class CheckinStats:
    """Resumo do habito diario do jogador."""

    checked_today: bool
    streak: int
    total_days: int
    last_checked_on: date | None


def register_checkin(db: Session, user_id: int, *, reference: date | None = None) -> CheckinStats:
    """Marca "joguei hoje" (idempotente no mesmo dia)."""
    reference = reference or today()
    existing = db.scalar(
        select(PlayCheckin).where(
            PlayCheckin.user_id == user_id, PlayCheckin.checked_on == reference
        )
    )
    if existing is None:
        db.add(PlayCheckin(user_id=user_id, checked_on=reference))
        db.commit()
    return checkin_stats(db, user_id, reference=reference)


def checkin_stats(db: Session, user_id: int, *, reference: date | None = None) -> CheckinStats:
    """Dias seguidos jogando, contando ate hoje (ou ontem, se ainda nao jogou hoje)."""
    reference = reference or today()
    dates = list(
        db.scalars(
            select(PlayCheckin.checked_on)
            .where(PlayCheckin.user_id == user_id)
            .order_by(PlayCheckin.checked_on.desc())
        ).all()
    )
    if not dates:
        return CheckinStats(False, 0, 0, None)

    last = dates[0]
    checked_today = last == reference

    streak = 0
    if (reference - last).days <= 1:
        expected = last
        for checked_on in dates:
            if checked_on != expected:
                break
            streak += 1
            expected -= timedelta(days=1)

    return CheckinStats(checked_today, streak, len(dates), last)
