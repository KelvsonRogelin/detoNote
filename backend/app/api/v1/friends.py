"""Amizades entre jogadores.

Regras de negocio (detalhadas em ``app/core/friends.py``):
- o pedido e enviado informando o username do outro jogador;
- quem recebe aceita ou recusa;
- sendo amigos, cada um pode ver a biblioteca do outro (status e progresso,
  sem a nota privada).

Todos os eventos geram notificacoes para o sino do destinatario.
"""

from fastapi import APIRouter, HTTPException, Response, status as http_status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core import friends as friends_core
from app.models import PRIORITY_ORDER, Friendship, User, UserGame
from app.schemas import (
    FriendLibraryEntryRead,
    FriendRead,
    FriendRequestCreate,
    FriendRequestRead,
)

router = APIRouter(prefix="/friends", tags=["Amigos"])


def _raise(error: friends_core.FriendError) -> None:
    raise HTTPException(status_code=error.status_code, detail=error.message)


def _get_friendship(db: DbSession, viewer_id: int, request_id: int) -> Friendship:
    item = db.get(Friendship, request_id)
    if item is None or viewer_id not in (item.requester_id, item.addressee_id):
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
    return item


@router.get("", response_model=list[FriendRead], summary="Lista seus amigos")
def list_friends(current_user: CurrentUser, db: DbSession) -> list[FriendRead]:
    return [FriendRead.build(user) for user in friends_core.list_friends(db, current_user.id)]


@router.get(
    "/requests",
    response_model=list[FriendRequestRead],
    summary="Lista os pedidos pendentes (recebidos e enviados)",
)
def list_requests(current_user: CurrentUser, db: DbSession) -> list[FriendRequestRead]:
    incoming = friends_core.incoming_requests(db, current_user.id)
    outgoing = friends_core.outgoing_requests(db, current_user.id)
    return [
        FriendRequestRead.build(item, viewer_id=current_user.id)
        for item in [*incoming, *outgoing]
    ]


@router.post(
    "/requests",
    response_model=FriendRequestRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Envia um pedido de amizade pelo username",
)
def create_request(
    payload: FriendRequestCreate, current_user: CurrentUser, db: DbSession
) -> FriendRequestRead:
    try:
        item = friends_core.send_request(db, current_user, payload.username)
    except friends_core.FriendError as error:
        _raise(error)
    return FriendRequestRead.build(item, viewer_id=current_user.id)


@router.post(
    "/requests/{request_id}/accept",
    response_model=FriendRequestRead,
    summary="Aceita um pedido de amizade",
)
def accept_request(
    request_id: int, current_user: CurrentUser, db: DbSession
) -> FriendRequestRead:
    item = _get_friendship(db, current_user.id, request_id)
    if item.addressee_id != current_user.id:
        raise HTTPException(http_status.HTTP_403_FORBIDDEN, "Este pedido não é seu para responder.")
    try:
        item = friends_core.respond(db, item, accept=True)
    except friends_core.FriendError as error:
        _raise(error)
    return FriendRequestRead.build(item, viewer_id=current_user.id)


@router.post(
    "/requests/{request_id}/reject",
    response_model=FriendRequestRead,
    summary="Recusa um pedido de amizade",
)
def reject_request(
    request_id: int, current_user: CurrentUser, db: DbSession
) -> FriendRequestRead:
    item = _get_friendship(db, current_user.id, request_id)
    if item.addressee_id != current_user.id:
        raise HTTPException(http_status.HTTP_403_FORBIDDEN, "Este pedido não é seu para responder.")
    try:
        item = friends_core.respond(db, item, accept=False)
    except friends_core.FriendError as error:
        _raise(error)
    return FriendRequestRead.build(item, viewer_id=current_user.id)


@router.delete(
    "/{friend_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Desfaz a amizade",
)
def remove_friend(friend_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    try:
        friends_core.remove_friend(db, current_user.id, friend_id)
    except friends_core.FriendError as error:
        _raise(error)
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


@router.get(
    "/{friend_id}/library",
    response_model=list[FriendLibraryEntryRead],
    summary="Biblioteca de um amigo (sem a nota privada)",
)
def friend_library(
    friend_id: int, current_user: CurrentUser, db: DbSession
) -> list[UserGame]:
    if db.get(User, friend_id) is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Jogador não encontrado.")
    if not friends_core.are_friends(db, current_user.id, friend_id):
        raise HTTPException(http_status.HTTP_403_FORBIDDEN, "Vocês não são amigos.")

    return list(
        db.scalars(
            select(UserGame)
            .where(UserGame.user_id == friend_id)
            .order_by(PRIORITY_ORDER, UserGame.updated_at.desc(), UserGame.id.desc())
        ).all()
    )
