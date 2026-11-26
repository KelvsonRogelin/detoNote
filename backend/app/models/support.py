"""Chamados de suporte abertos pelos jogadores (bug ou pedido de jogo)."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import SupportRequestStatus, SupportRequestType, enum_column

if TYPE_CHECKING:  # pragma: no cover
    from app.models.user import User


class SupportRequest(Base):
    """Solicitacao criada no app ou no portal e triada no backoffice.

    Nasce sempre com status ``OPEN``; a mudanca de status e a anotacao interna
    sao responsabilidade do backoffice.
    """

    __tablename__ = "support_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    type: Mapped[SupportRequestType] = mapped_column(enum_column(SupportRequestType))
    subject: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(Text)

    # Anexo opcional (imagem) enviado junto do chamado.
    attachment_url: Mapped[str | None] = mapped_column(String(255), default=None)

    status: Mapped[SupportRequestStatus] = mapped_column(
        enum_column(SupportRequestStatus), default=SupportRequestStatus.OPEN, index=True
    )

    # Anotacao interna da triagem (nao aparece para o jogador).
    admin_note: Mapped[str | None] = mapped_column(Text, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="support_requests", lazy="joined")
