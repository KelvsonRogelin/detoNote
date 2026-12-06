"""Regras de amizade entre jogadores.

Centraliza o ciclo de vida do pedido (enviar, aceitar, recusar, desfazer) e a
consulta da lista de amigos, usados tanto pela API quanto pelo portal web. As
notificacoes do sino sao disparadas aqui, no momento de cada evento.
"""

from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.notifications import notify
from app.models import (
    Friendship,
    FriendshipStatus,
    NotificationType,
    User,
)


class FriendError(Exception):
    """Erro de regra de amizade (mensagem exibida ao jogador)."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _pair_filter(user_id: int, other_id: int):
    """Condicao que casa o pedido entre dois jogadores em qualquer direcao."""
    return or_(
        (Friendship.requester_id == user_id) & (Friendship.addressee_id == other_id),
        (Friendship.requester_id == other_id) & (Friendship.addressee_id == user_id),
    )


def friendship_between(db: Session, user_id: int, other_id: int) -> Friendship | None:
    return db.scalar(select(Friendship).where(_pair_filter(user_id, other_id)))


def are_friends(db: Session, user_id: int, other_id: int) -> bool:
    item = friendship_between(db, user_id, other_id)
    return item is not None and item.status is FriendshipStatus.ACCEPTED


def list_friends(db: Session, user_id: int) -> list[User]:
    """Amigos confirmados, ordenados por nome."""
    rows = db.scalars(
        select(Friendship).where(
            Friendship.status == FriendshipStatus.ACCEPTED,
            or_(Friendship.requester_id == user_id, Friendship.addressee_id == user_id),
        )
    ).all()
    friends = [
        row.addressee if row.requester_id == user_id else row.requester for row in rows
    ]
    return sorted(friends, key=lambda user: (user.username or user.name).lower())


def incoming_requests(db: Session, user_id: int) -> list[Friendship]:
    """Pedidos pendentes que aguardam a resposta do jogador."""
    return list(
        db.scalars(
            select(Friendship)
            .where(
                Friendship.addressee_id == user_id,
                Friendship.status == FriendshipStatus.PENDING,
            )
            .order_by(Friendship.created_at.desc())
        ).all()
    )


def outgoing_requests(db: Session, user_id: int) -> list[Friendship]:
    """Pedidos pendentes que o jogador enviou e ainda nao foram respondidos."""
    return list(
        db.scalars(
            select(Friendship)
            .where(
                Friendship.requester_id == user_id,
                Friendship.status == FriendshipStatus.PENDING,
            )
            .order_by(Friendship.created_at.desc())
        ).all()
    )


def send_request(db: Session, requester: User, username: str) -> Friendship:
    """Envia um pedido de amizade para o dono do username informado."""
    target = db.scalar(
        select(User).where(func.lower(User.username) == username.strip().lower())
    )
    if target is None:
        raise FriendError(
            "Não encontramos nenhum jogador com esse username.", status_code=404
        )
    if target.id == requester.id:
        raise FriendError("Você não pode adicionar você mesmo.")

    existing = friendship_between(db, requester.id, target.id)
    if existing is not None:
        if existing.status is FriendshipStatus.ACCEPTED:
            raise FriendError("Vocês já são amigos.", status_code=409)
        if existing.status is FriendshipStatus.PENDING:
            if existing.requester_id == requester.id:
                raise FriendError("Você já enviou um pedido para este jogador.", status_code=409)
            raise FriendError(
                "Este jogador já te enviou um pedido. Aceite na sua lista de solicitações.",
                status_code=409,
            )
        # Pedido anterior recusado: reaproveita o registro com a nova direcao.
        existing.requester_id = requester.id
        existing.addressee_id = target.id
        existing.status = FriendshipStatus.PENDING
        existing.responded_at = None
        item = existing
    else:
        item = Friendship(
            requester_id=requester.id,
            addressee_id=target.id,
            status=FriendshipStatus.PENDING,
        )
        db.add(item)

    db.flush()
    notify(
        db,
        target.id,
        kind=NotificationType.FRIEND_REQUEST,
        title="Novo pedido de amizade",
        body=f"{requester.username or requester.name} quer ser seu amigo.",
        url="/amigos",
        reference_id=item.id,
    )
    db.commit()
    db.refresh(item)
    return item


def respond(db: Session, friendship: Friendship, *, accept: bool) -> Friendship:
    """Aceita ou recusa um pedido pendente, notificando quem enviou."""
    if friendship.status is not FriendshipStatus.PENDING:
        raise FriendError("Este pedido já foi respondido.", status_code=409)

    friendship.status = FriendshipStatus.ACCEPTED if accept else FriendshipStatus.REJECTED
    friendship.responded_at = datetime.now(timezone.utc)

    if accept:
        notify(
            db,
            friendship.requester_id,
            kind=NotificationType.FRIEND_ACCEPTED,
            title="Pedido de amizade aceito",
            body=f"{friendship.addressee.username or friendship.addressee.name} aceitou seu pedido de amizade.",
            url="/amigos",
            reference_id=friendship.id,
        )
    db.commit()
    db.refresh(friendship)
    return friendship


def remove_friend(db: Session, user_id: int, other_id: int) -> None:
    """Desfaz uma amizade confirmada (nos dois sentidos)."""
    item = friendship_between(db, user_id, other_id)
    if item is None or item.status is not FriendshipStatus.ACCEPTED:
        raise FriendError("Vocês não são amigos.", status_code=404)
    db.delete(item)
    db.commit()
