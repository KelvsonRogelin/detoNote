"""Schemas de amizade (Pydantic v2)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import FriendshipStatus


class FriendRead(BaseModel):
    """Resumo de um jogador exibido na lista de amigos."""

    id: int
    name: str
    # Identificador publico exibido (o e-mail e pessoal e nao entra aqui).
    username: str | None = None
    email: str
    avatar_url: str | None = None

    @classmethod
    def build(cls, user) -> "FriendRead":
        return cls(
            id=user.id,
            name=user.name,
            username=user.username,
            email=user.email,
            avatar_url=user.avatar_url,
        )


class FriendRequestCreate(BaseModel):
    """Pedido de amizade feito informando o username do outro jogador."""

    username: str = Field(min_length=1, max_length=30)


class FriendRequestRead(BaseModel):
    """Pedido de amizade, visto por uma das pontas."""

    id: int
    status: FriendshipStatus
    status_label: str
    # "incoming": recebido (voce decide) | "outgoing": enviado por voce.
    direction: str
    created_at: datetime
    user: FriendRead

    @classmethod
    def build(cls, friendship, *, viewer_id: int) -> "FriendRequestRead":
        incoming = friendship.addressee_id == viewer_id
        other = friendship.requester if incoming else friendship.addressee
        return cls(
            id=friendship.id,
            status=friendship.status,
            status_label=friendship.status.label,
            direction="incoming" if incoming else "outgoing",
            created_at=friendship.created_at,
            user=FriendRead.build(other),
        )
