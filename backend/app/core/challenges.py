"""Regras de negocio dos desafios (metas de jogos zerados em um periodo).

O progresso e sempre derivado da biblioteca: conta os jogos marcados como
"Concluído" cujo `completed_at` cai dentro de [start_date, end_date]. O status
do desafio (em andamento / concluido / nao cumprido / cancelado) tambem e
avaliado aqui, para que API e portal usem exatamente a mesma regra.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Challenge,
    ChallengeShareStatus,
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


def _period_bounds(challenge: Challenge) -> tuple[datetime, datetime]:
    """Intervalo em que um jogo zerado conta para o desafio.

    O limite inferior e o instante de criacao do desafio: um jogo ja zerado
    antes de o desafio existir nao pode avancar a meta (mesmo que tenha sido
    zerado no mesmo dia). O limite superior e o fim do ultimo dia do prazo.
    """
    start = datetime.combine(challenge.start_date, time.min, tzinfo=UTC)
    created_at = challenge.created_at
    if created_at is not None:
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        else:
            created_at = created_at.astimezone(UTC)
        if created_at > start:
            start = created_at
    end = datetime.combine(challenge.end_date, time.max, tzinfo=UTC)
    return start, end


def completed_game_ids(db: Session, challenge: Challenge, user_id: int) -> set[int]:
    """Jogos que `user_id` zerou dentro do periodo do desafio.

    Cada participante (dono ou amigo convidado) tem o proprio progresso, entao
    a contagem nunca vem do `challenge.user_id`: quem exibe informa de quem e o
    progresso desejado.
    """
    start, end = _period_bounds(challenge)
    return set(
        db.scalars(
            select(UserGame.game_id).where(
                UserGame.user_id == user_id,
                UserGame.status == GameStatus.COMPLETED,
                UserGame.completed_at.is_not(None),
                UserGame.completed_at >= start,
                UserGame.completed_at <= end,
            )
        ).all()
    )


def challenge_completed_count(challenge: Challenge, completed_ids: set[int]) -> int:
    """Conta fixados nas vagas reservadas e limita os jogos aleatorios ao restante."""
    pinned_ids = {item.game_id for item in challenge.games}
    completed_pinned = len(pinned_ids & completed_ids)
    open_slots = max(0, challenge.target_count - len(pinned_ids))
    completed_open = len(completed_ids - pinned_ids)
    return completed_pinned + min(completed_open, open_slots)


def evaluate_status(
    challenge: Challenge,
    *,
    completed_count: int,
    completed_ids: set[int],
    reference: date,
) -> ChallengeStatus:
    """Status efetivo do desafio (cancelamento tem prioridade).

    Quando ha jogos fixados, alem de bater a contagem e preciso que todos eles
    estejam entre os jogos zerados no periodo.
    """
    if challenge.status is ChallengeStatus.CANCELLED:
        return ChallengeStatus.CANCELLED
    pinned_done = all(item.game_id in completed_ids for item in challenge.games)
    if completed_count >= challenge.target_count and pinned_done:
        return ChallengeStatus.COMPLETED
    if reference > challenge.end_date:
        return ChallengeStatus.FAILED
    return ChallengeStatus.ACTIVE


def challenge_completion_at(
    db: Session, challenge: Challenge, user_id: int
) -> datetime | None:
    """Instante em que o participante atingiu a meta, se ja concluiu.

    Jogos fixados so contam quando todos estiverem concluidos. As vagas
    restantes sao preenchidas pelos jogos nao fixados com menor data.
    """
    start, end = _period_bounds(challenge)
    rows = db.execute(
        select(UserGame.game_id, UserGame.completed_at).where(
            UserGame.user_id == user_id,
            UserGame.status == GameStatus.COMPLETED,
            UserGame.completed_at.is_not(None),
            UserGame.completed_at >= start,
            UserGame.completed_at <= end,
        )
    ).all()
    completed_at_by_game = {
        game_id: (
            completed_at.replace(tzinfo=UTC)
            if completed_at.tzinfo is None
            else completed_at.astimezone(UTC)
        )
        for game_id, completed_at in rows
    }

    pinned_ids = {item.game_id for item in challenge.games}
    if not pinned_ids.issubset(completed_at_by_game):
        return None

    open_slots = max(0, challenge.target_count - len(pinned_ids))
    open_dates = sorted(
        completed_at
        for game_id, completed_at in completed_at_by_game.items()
        if game_id not in pinned_ids
    )
    if len(open_dates) < open_slots:
        return None

    required_dates = [completed_at_by_game[game_id] for game_id in pinned_ids]
    required_dates.extend(open_dates[:open_slots])
    return max(required_dates)


@dataclass(frozen=True)
class ChallengeProgress:
    """Progresso efetivo e IDs zerados no periodo."""

    completed_count: int
    completed_game_ids: frozenset[int]


def sync_challenges(
    db: Session, challenges: list[Challenge], *, reference: date | None = None
) -> dict[int, ChallengeProgress]:
    """Recalcula o progresso do DONO e persiste mudancas de status de uma lista.

    O status persistido em `Challenge.status` reflete sempre o dono do desafio
    (os participantes convidados tem o proprio status derivado, sem persistir).
    Retorna um mapa `challenge_id -> ChallengeProgress` do dono, para quem exibe
    nao precisar consultar o banco de novo.
    """
    reference = reference or today()
    progress: dict[int, ChallengeProgress] = {}
    dirty = False
    for challenge in challenges:
        completed_ids = completed_game_ids(db, challenge, challenge.user_id)
        completed = challenge_completed_count(challenge, completed_ids)
        progress[challenge.id] = ChallengeProgress(completed, frozenset(completed_ids))
        status = evaluate_status(
            challenge,
            completed_count=completed,
            completed_ids=completed_ids,
            reference=reference,
        )
        if status is not challenge.status:
            challenge.status = status
            dirty = True
    if dirty:
        db.commit()
    return progress


def progress_for(
    db: Session, challenge: Challenge, user_id: int, *, reference: date | None = None
) -> ChallengeProgress:
    """Progresso de um usuario especifico (dono ou participante) no desafio."""
    completed_ids = completed_game_ids(db, challenge, user_id)
    completed = challenge_completed_count(challenge, completed_ids)
    return ChallengeProgress(completed, frozenset(completed_ids))


@dataclass(frozen=True)
class ParticipantProgress:
    """Linha do placar: o progresso de um participante no desafio."""

    user_id: int
    is_owner: bool
    progress: ChallengeProgress
    status: ChallengeStatus
    completion_at: datetime | None = None


def accepted_participant_ids(challenge: Challenge) -> list[int]:
    """IDs dos amigos que ja aceitaram o convite (nao inclui o dono)."""
    return [
        share.user_id
        for share in challenge.shares
        if share.status is ChallengeShareStatus.ACCEPTED
    ]


def participant_progress(
    db: Session, challenge: Challenge, *, reference: date | None = None
) -> list[ParticipantProgress]:
    """Progresso de todos os participantes (dono primeiro, depois os aceitos).

    O status de cada um e derivado do proprio progresso sobre a mesma meta e os
    mesmos jogos fixados. `Challenge.status` guarda apenas o status do dono
    (e o cancelamento, que vale para todos).
    """
    reference = reference or today()
    rows: list[ParticipantProgress] = []
    participants = [(challenge.user_id, True)]
    participants += [(user_id, False) for user_id in accepted_participant_ids(challenge)]
    for user_id, is_owner in participants:
        progress = progress_for(db, challenge, user_id, reference=reference)
        status = evaluate_status(
            challenge,
            completed_count=progress.completed_count,
            completed_ids=set(progress.completed_game_ids),
            reference=reference,
        )
        completion_at = (
            challenge_completion_at(db, challenge, user_id)
            if status in (ChallengeStatus.COMPLETED, ChallengeStatus.CANCELLED)
            else None
        )
        rows.append(
            ParticipantProgress(user_id, is_owner, progress, status, completion_at)
        )

    return sorted(
        rows,
        key=lambda item: (
            item.completion_at is None,
            item.completion_at.timestamp() if item.completion_at else 0,
            -item.progress.completed_count if item.completion_at is None else 0,
            0 if item.is_owner else 1,
            item.user_id,
        ),
    )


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
