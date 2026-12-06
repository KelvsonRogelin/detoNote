"""Desafios do jogador e check-in diario ("joguei hoje").

O progresso e derivado da biblioteca (jogos concluidos dentro do periodo), entao
a API nunca aceita um contador manual: basta marcar o jogo como "Concluído".
A lista sempre chama `sync_challenges` para atualizar o status antes de exibir.

Desafios compartilhados: o dono convida amigos; aceito o convite, cada amigo
acompanha o proprio progresso sobre a mesma meta e os mesmos jogos fixados.
"""

from fastapi import APIRouter, HTTPException, Response, status as http_status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core import challenge_shares as shares_core
from app.core.challenges import (
    checkin_stats,
    compute_end_date,
    default_title,
    participant_progress,
    progress_for,
    register_checkin,
    sync_challenges,
    today,
)
from app.models import (
    Challenge,
    ChallengeGame,
    ChallengeShare,
    ChallengeShareStatus,
    ChallengeStatus,
    UserGame,
)
from app.schemas import (
    ChallengeCreate,
    ChallengeInviteRead,
    ChallengeRead,
    ChallengeShareCreate,
    ChallengeShareRead,
    ChallengeUpdate,
    CheckinRead,
)

router = APIRouter(prefix="/challenges", tags=["Desafios"])
checkins_router = APIRouter(prefix="/checkins", tags=["Desafios"])


def _raise(error: shares_core.ChallengeShareError) -> None:
    raise HTTPException(status_code=error.status_code, detail=error.message)


def _get_owned_challenge(db: DbSession, user_id: int, challenge_id: int) -> Challenge:
    challenge = db.scalar(
        select(Challenge).where(Challenge.id == challenge_id, Challenge.user_id == user_id)
    )
    if challenge is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Desafio não encontrado.")
    return challenge


def _get_visible_challenge(db: DbSession, user_id: int, challenge_id: int) -> Challenge:
    """Desafio do dono ou compartilhado com o jogador (convite aceito)."""
    challenge = db.get(Challenge, challenge_id)
    if challenge is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Desafio não encontrado.")
    if challenge.user_id == user_id:
        return challenge
    share = shares_core.share_for(db, challenge_id, user_id)
    if share is None or share.status is not ChallengeShareStatus.ACCEPTED:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Desafio não encontrado.")
    return challenge


def _get_invite(db: DbSession, user_id: int, share_id: int) -> ChallengeShare:
    share = db.get(ChallengeShare, share_id)
    if share is None or share.user_id != user_id:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Convite não encontrado.")
    return share


def _read(db: DbSession, challenges: list[Challenge], *, viewer_id: int) -> list[ChallengeRead]:
    """Monta a resposta com o progresso do jogador e o placar dos participantes."""
    reference = today()
    sync_challenges(db, challenges, reference=reference)
    return [
        ChallengeRead.build(
            challenge,
            progress=progress_for(db, challenge, viewer_id, reference=reference),
            reference=reference,
            viewer_id=viewer_id,
            participants=participant_progress(db, challenge, reference=reference),
        )
        for challenge in challenges
    ]


def _resolve_pinned_games(
    db: DbSession, user_id: int, game_ids: list[int], target_count: int
) -> list[int]:
    """Valida os jogos fixados: sem repeticao, dentro da meta e da biblioteca."""
    unique: list[int] = []
    for game_id in game_ids:
        if game_id not in unique:
            unique.append(game_id)
    if not unique:
        return []
    if len(unique) > target_count:
        raise HTTPException(
            http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Você fixou mais jogos específicos do que a meta permite.",
        )
    owned = set(
        db.scalars(
            select(UserGame.game_id).where(
                UserGame.user_id == user_id, UserGame.game_id.in_(unique)
            )
        ).all()
    )
    if any(game_id not in owned for game_id in unique):
        raise HTTPException(
            http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Escolha apenas jogos que estão na sua biblioteca.",
        )
    return unique


@router.get("", response_model=list[ChallengeRead], summary="Lista os desafios do usuário")
def list_challenges(
    current_user: CurrentUser,
    db: DbSession,
    status: ChallengeStatus | None = None,
) -> list[ChallengeRead]:
    """Desafios do jogador: os que ele criou e os que aceitou de amigos."""
    challenges = shares_core.visible_challenges(db, current_user.id)
    cards = _read(db, challenges, viewer_id=current_user.id)
    if status is not None:
        cards = [card for card in cards if card.status is status]
    return cards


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
    game_ids = _resolve_pinned_games(db, current_user.id, payload.game_ids, payload.target_count)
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
    db.flush()
    for position, game_id in enumerate(game_ids):
        db.add(ChallengeGame(challenge_id=challenge.id, game_id=game_id, position=position))
    db.commit()
    db.refresh(challenge)
    return _read(db, [challenge], viewer_id=current_user.id)[0]


@router.get(
    "/invites",
    response_model=list[ChallengeInviteRead],
    summary="Lista os convites de desafio pendentes",
)
def list_invites(current_user: CurrentUser, db: DbSession) -> list[ChallengeInviteRead]:
    return [
        ChallengeInviteRead.build(share)
        for share in shares_core.pending_invites(db, current_user.id)
    ]


@router.post(
    "/invites/{share_id}/accept",
    response_model=ChallengeRead,
    summary="Aceita um convite e passa a participar do desafio",
)
def accept_invite(share_id: int, current_user: CurrentUser, db: DbSession) -> ChallengeRead:
    share = _get_invite(db, current_user.id, share_id)
    try:
        shares_core.respond_to_share(db, share, accept=True)
    except shares_core.ChallengeShareError as error:
        _raise(error)
    challenge = _get_visible_challenge(db, current_user.id, share.challenge_id)
    return _read(db, [challenge], viewer_id=current_user.id)[0]


@router.post(
    "/invites/{share_id}/decline",
    response_model=ChallengeShareRead,
    summary="Recusa um convite de desafio",
)
def decline_invite(share_id: int, current_user: CurrentUser, db: DbSession) -> ChallengeShareRead:
    share = _get_invite(db, current_user.id, share_id)
    try:
        share = shares_core.respond_to_share(db, share, accept=False)
    except shares_core.ChallengeShareError as error:
        _raise(error)
    return ChallengeShareRead.build(share)


@router.get("/{challenge_id}", response_model=ChallengeRead, summary="Detalhe de um desafio")
def get_challenge(challenge_id: int, current_user: CurrentUser, db: DbSession) -> ChallengeRead:
    challenge = _get_visible_challenge(db, current_user.id, challenge_id)
    return _read(db, [challenge], viewer_id=current_user.id)[0]


@router.patch("/{challenge_id}", response_model=ChallengeRead, summary="Atualiza um desafio")
def update_challenge(
    challenge_id: int,
    payload: ChallengeUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> ChallengeRead:
    challenge = _get_owned_challenge(db, current_user.id, challenge_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(challenge, field, value)
    db.commit()
    db.refresh(challenge)
    return _read(db, [challenge], viewer_id=current_user.id)[0]


@router.delete(
    "/{challenge_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Remove um desafio",
)
def delete_challenge(challenge_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    db.delete(_get_owned_challenge(db, current_user.id, challenge_id))
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


@router.post("/{challenge_id}/cancel", response_model=ChallengeRead, summary="Cancela um desafio")
def cancel_challenge(challenge_id: int, current_user: CurrentUser, db: DbSession) -> ChallengeRead:
    challenge = _get_owned_challenge(db, current_user.id, challenge_id)
    challenge.status = ChallengeStatus.CANCELLED
    db.commit()
    db.refresh(challenge)
    return _read(db, [challenge], viewer_id=current_user.id)[0]


@router.post(
    "/{challenge_id}/share",
    response_model=ChallengeShareRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Convida um amigo (pelo username) para o desafio",
)
def share_challenge(
    challenge_id: int,
    payload: ChallengeShareCreate,
    current_user: CurrentUser,
    db: DbSession,
) -> ChallengeShareRead:
    challenge = _get_owned_challenge(db, current_user.id, challenge_id)
    try:
        share = shares_core.share_challenge(db, current_user, challenge, payload.username)
    except shares_core.ChallengeShareError as error:
        _raise(error)
    return ChallengeShareRead.build(share)


@router.delete(
    "/{challenge_id}/leave",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Sai de um desafio compartilhado",
)
def leave_challenge(challenge_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    try:
        shares_core.leave_challenge(db, current_user.id, challenge_id)
    except shares_core.ChallengeShareError as error:
        _raise(error)
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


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
