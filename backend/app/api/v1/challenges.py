"""Desafios do jogador e check-in diario ("joguei hoje").

O progresso e derivado da biblioteca (jogos concluidos dentro do periodo), entao
a API nunca aceita um contador manual: basta marcar o jogo como "Concluído".
A lista sempre chama `sync_challenges` para atualizar o status antes de exibir.
"""

from fastapi import APIRouter, HTTPException, Response, status as http_status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.challenges import (
    checkin_stats,
    compute_end_date,
    default_title,
    register_checkin,
    sync_challenges,
    today,
)
from app.models import Challenge, ChallengeStatus
from app.schemas import ChallengeCreate, ChallengeRead, ChallengeUpdate, CheckinRead

router = APIRouter(prefix="/challenges", tags=["Desafios"])
checkins_router = APIRouter(prefix="/checkins", tags=["Desafios"])


def _get_challenge(db: DbSession, user_id: int, challenge_id: int) -> Challenge:
    challenge = db.scalar(
        select(Challenge).where(Challenge.id == challenge_id, Challenge.user_id == user_id)
    )
    if challenge is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Desafio não encontrado.")
    return challenge


def _read(db: DbSession, challenges: list[Challenge]) -> list[ChallengeRead]:
    """Monta a resposta com o progresso calculado e o status ja sincronizado."""
    reference = today()
    counts = sync_challenges(db, challenges, reference=reference)
    return [
        ChallengeRead.build(challenge, completed_count=counts[challenge.id], reference=reference)
        for challenge in challenges
    ]


@router.get("", response_model=list[ChallengeRead], summary="Lista os desafios do usuário")
def list_challenges(
    current_user: CurrentUser,
    db: DbSession,
    status: ChallengeStatus | None = None,
) -> list[ChallengeRead]:
    stmt = select(Challenge).where(Challenge.user_id == current_user.id)
    if status is not None:
        stmt = stmt.where(Challenge.status == status)
    stmt = stmt.order_by(Challenge.created_at.desc(), Challenge.id.desc())
    return _read(db, list(db.scalars(stmt).all()))


@router.post(
    "",
    response_model=ChallengeRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Cria um desafio (ex.: zerar 4 jogos em 1 mês)",
)
def create_challenge(
    payload: ChallengeCreate,
    current_user: CurrentUser,
    db: DbSession,
) -> ChallengeRead:
    start = today()
    end = compute_end_date(start, payload.duration_value, payload.duration_unit)
    challenge = Challenge(
        user_id=current_user.id,
        title=payload.title
        or default_title(payload.target_count, payload.duration_value, payload.duration_unit),
        target_count=payload.target_count,
        start_date=start,
        end_date=end,
        status=ChallengeStatus.ACTIVE,
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return _read(db, [challenge])[0]


@router.get("/{challenge_id}", response_model=ChallengeRead, summary="Detalhe de um desafio")
def get_challenge(challenge_id: int, current_user: CurrentUser, db: DbSession) -> ChallengeRead:
    return _read(db, [_get_challenge(db, current_user.id, challenge_id)])[0]


@router.patch("/{challenge_id}", response_model=ChallengeRead, summary="Atualiza um desafio")
def update_challenge(
    challenge_id: int,
    payload: ChallengeUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> ChallengeRead:
    challenge = _get_challenge(db, current_user.id, challenge_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(challenge, field, value)
    db.commit()
    db.refresh(challenge)
    return _read(db, [challenge])[0]


@router.delete(
    "/{challenge_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Remove um desafio",
)
def delete_challenge(challenge_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    db.delete(_get_challenge(db, current_user.id, challenge_id))
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


@router.post("/{challenge_id}/cancel", response_model=ChallengeRead, summary="Cancela um desafio")
def cancel_challenge(challenge_id: int, current_user: CurrentUser, db: DbSession) -> ChallengeRead:
    challenge = _get_challenge(db, current_user.id, challenge_id)
    challenge.status = ChallengeStatus.CANCELLED
    db.commit()
    db.refresh(challenge)
    return _read(db, [challenge])[0]


# ---------------------------------------------------------------------------
# Check-in diario ("joguei hoje")
# ---------------------------------------------------------------------------


@checkins_router.get("/today", response_model=CheckinRead, summary="Estado do check-in de hoje")
def get_checkin(current_user: CurrentUser, db: DbSession) -> CheckinRead:
    return CheckinRead.build(checkin_stats(db, current_user.id))


@checkins_router.post(
    "/today",
    response_model=CheckinRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Registra o check-in de hoje (joguei hoje)",
)
def post_checkin(current_user: CurrentUser, db: DbSession) -> CheckinRead:
    return CheckinRead.build(register_checkin(db, current_user.id))
