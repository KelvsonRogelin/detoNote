"""Usuario da plataforma."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:  # pragma: no cover
    from app.models.challenge import Challenge, PlayCheckin
    from app.models.guide import Guide, GuideProgress
    from app.models.library import UserGame
    from app.models.password_reset import PasswordResetToken
    from app.models.review import Review
    from app.models.support import SupportRequest


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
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
