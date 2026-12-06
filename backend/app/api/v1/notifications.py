"""Notificacoes do sino do portal e do app.

Ao abrir o feed, sincronizamos os lancamentos da lista de desejos
(`sync_wishlist_releases`), garantindo que a checagem acontece sempre que o
jogador entra no site ou no app.
"""

from fastapi import APIRouter, HTTPException, Response, status as http_status

from app.api.deps import CurrentUser, DbSession
from app.core import notifications as notifications_core
from app.schemas import NotificationFeed, NotificationRead

router = APIRouter(prefix="/notifications", tags=["Notificações"])


@router.get("", response_model=NotificationFeed, summary="Feed do sino de notificações")
def feed(current_user: CurrentUser, db: DbSession) -> NotificationFeed:
    # Checagem ao abrir: gera avisos de jogos da wishlist que ja saíram.
    notifications_core.sync_wishlist_releases(db, current_user.id)
    items = notifications_core.latest(db, current_user.id)
    return NotificationFeed(
        unread=notifications_core.unread_count(db, current_user.id),
        items=[NotificationRead.build(item) for item in items],
    )


@router.post(
    "/{notification_id}/read",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Marca uma notificação como lida",
)
def mark_read(notification_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    if not notifications_core.mark_read(db, current_user.id, notification_id):
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Notificação não encontrada.")
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


@router.post(
    "/read-all",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Marca todas as notificações como lidas",
)
def mark_all_read(current_user: CurrentUser, db: DbSession) -> Response:
    notifications_core.mark_all_read(db, current_user.id)
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
