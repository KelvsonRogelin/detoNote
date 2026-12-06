"""Notificações exibidas no sino do portal e do app.

Cada registro é algo que o jogador deve saber: pedido de amizade recebido,
amizade aceita, chamado de suporte resolvido ou jogo da lista de desejos que
saiu. A leitura é marcada por `read_at` (None = não lida).
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import NotificationType, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.user import User


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    type: Mapped[NotificationType] = mapped_column(enum_column(NotificationType))
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text)

    # Destino opcional ao clicar (ex.: "/amigos", "/minha-biblioteca").
    url: Mapped[str | None] = mapped_column(String(255), default=None)

    # Id do objeto relacionado (pedido de amizade, chamado, jogo). Usado para
    # evitar notificações repetidas (ex.: mesmo jogo lançado duas vezes).
    reference_id: Mapped[int | None] = mapped_column(Integer, default=None, index=True)

    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    user: Mapped["User"] = relationship(back_populates="notifications")
