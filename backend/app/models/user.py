"""Usuario da plataforma."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Index, String, column, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:  # pragma: no cover
    from app.models.challenge import Challenge, ChallengeShare, PlayCheckin
    from app.models.friendship import Friendship
    from app.models.guide import Guide, GuideProgress
    from app.models.library import UserGame
    from app.models.notification import Notification
    from app.models.password_reset import PasswordResetToken
    from app.models.review import Review
    from app.models.support import SupportRequest


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # Identificador publico usado para adicionar/pesquisar amigos. Fica nulo
    # apenas para contas antigas (criadas antes da mudanca): o portal e o app
    # pedem o username no proximo login e so liberam o uso depois de defini-lo.
    # A unicidade sem diferenciar maiusculas e garantida pelo indice funcional
    # declarado em `__table_args__`.
    username: Mapped[str | None] = mapped_column(String(30), default=None)
    password_hash: Mapped[str] = mapped_column(String(255))
    avatar_url: Mapped[str | None] = mapped_column(String(500), default=None)

    # Necessario para o backoffice: apenas administradores publicam guias oficiais.
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)

    # Marca quando o jogador concluiu o onboarding. `None` indica que ele ainda
    # nao viu o tutorial: e o gatilho para exibi-lo no primeiro acesso (app/web).
    # Fica na conta para nao repetir o onboarding em cada dispositivo.
    onboarding_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    library: Mapped[list["UserGame"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    reviews: Mapped[list["Review"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    guides: Mapped[list["Guide"]] = relationship(back_populates="author")
    guide_progress: Mapped[list["GuideProgress"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    support_requests: Mapped[list["SupportRequest"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    password_reset_tokens: Mapped[list["PasswordResetToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    challenges: Mapped[list["Challenge"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    play_checkins: Mapped[list["PlayCheckin"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    challenge_shares: Mapped[list["ChallengeShare"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    friend_requests_sent: Mapped[list["Friendship"]] = relationship(
        back_populates="requester",
        foreign_keys="Friendship.requester_id",
        cascade="all, delete-orphan",
    )
    friend_requests_received: Mapped[list["Friendship"]] = relationship(
        back_populates="addressee",
        foreign_keys="Friendship.addressee_id",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    __table_args__ = (
        # Unicidade do username ignorando maiusculas/minusculas: a coluna guarda
        # o valor como o jogador digitou, mas o indice funcional impede que
        # "Kelvson" e "kelvson" coexistam.
        Index("uq_users_username_lower", func.lower(column("username")), unique=True),
    )
