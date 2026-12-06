"""Pedidos de amizade entre jogadores.

Um único registro representa o pedido e, depois de aceito, a própria amizade:
`requester_id` enviou para `addressee_id`. A amizade existe quando o status é
`ACCEPTED` (a checagem é feita nas duas direções, ver `app/core/friends.py`).
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import FriendshipStatus, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.user import User


class Friendship(Base):
    __tablename__ = "friendships"

    id: Mapped[int] = mapped_column(primary_key=True)

    requester_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    addressee_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    status: Mapped[FriendshipStatus] = mapped_column(
        enum_column(FriendshipStatus), default=FriendshipStatus.PENDING, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )

    requester: Mapped["User"] = relationship(
        back_populates="friend_requests_sent", foreign_keys=[requester_id], lazy="joined"
    )
    addressee: Mapped["User"] = relationship(
        back_populates="friend_requests_received", foreign_keys=[addressee_id], lazy="joined"
    )

    __table_args__ = (
        # Evita pedidos duplicados no mesmo sentido.
        UniqueConstraint("requester_id", "addressee_id", name="uq_friendship_pair"),
        # Um jogador não pode ser amigo/pedido de si mesmo.
        CheckConstraint("requester_id <> addressee_id", name="ck_friendship_not_self"),
    )
