"""Catalogo de jogos e plataformas."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.catalog import is_new_release
from app.db.base import Base

if TYPE_CHECKING:  # pragma: no cover
    from app.models.guide import Guide
    from app.models.library import UserGame
    from app.models.review import Review


class Platform(Base):
    """Plataforma/console onde um jogo esta disponivel (ex.: Nintendo Switch)."""

    __tablename__ = "platforms"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    manufacturer: Mapped[str | None] = mapped_column(String(80), default=None)

    games: Mapped[list["GamePlatform"]] = relationship(
        back_populates="platform", cascade="all, delete-orphan"
    )


class Genre(Base):
    """Genero do catalogo, mantido no backoffice para evitar dados inconsistentes.

    `Game.genre` continua guardando o nome do genero; esta tabela e a lista de
    opcoes oferecida no formulario de jogo (um `<select>` no lugar de texto livre).
    """

    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class Edition(Base):
    """Edicao de jogo (ex.: "Standard", "Limited") usada nas ofertas.

    `GameOffer.edition` guarda o nome da edicao; esta tabela e a lista de opcoes
    oferecida ao cadastrar a oferta de afiliado.
    """

    __tablename__ = "editions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class Game(Base):
    """Jogo do catalogo. `slug` e usado em URLs amigaveis."""

    __tablename__ = "games"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    slug: Mapped[str] = mapped_column(String(220), unique=True, index=True)
    genre: Mapped[str | None] = mapped_column(String(80), default=None, index=True)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    cover_url: Mapped[str | None] = mapped_column(String(500), default=None)
    release_date: Mapped[date | None] = mapped_column(Date, default=None)
    developer: Mapped[str | None] = mapped_column(String(150), default=None)
    publisher: Mapped[str | None] = mapped_column(String(150), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    platforms: Mapped[list["GamePlatform"]] = relationship(
        back_populates="game", cascade="all, delete-orphan", lazy="selectin"
    )
    guides: Mapped[list["Guide"]] = relationship(back_populates="game", cascade="all, delete-orphan")
    library_entries: Mapped[list["UserGame"]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["Review"]] = relationship(back_populates="game", cascade="all, delete-orphan")
    offers: Mapped[list["GameOffer"]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="GameOffer.position",
    )

    @property
    def is_new_release(self) -> bool:
        """Tag de lancamento derivada da data (some sozinha apos um mes)."""
        return is_new_release(self.release_date)

    @property
    def active_offers(self) -> list["GameOffer"]:
        """Somente as ofertas visiveis ao publico (usadas na API e no portal)."""
        return [offer for offer in self.offers if offer.is_active]


class GamePlatform(Base):
    """Associacao jogo x plataforma. `edition` ex.: "Deluxe"."""

    __tablename__ = "game_platforms"
    __table_args__ = (UniqueConstraint("game_id", "platform_id", "edition", name="uq_game_platform_edition"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platforms.id", ondelete="CASCADE"), index=True)
    edition: Mapped[str | None] = mapped_column(String(80), default=None)

    game: Mapped["Game"] = relationship(back_populates="platforms")
    platform: Mapped["Platform"] = relationship(back_populates="games", lazy="joined")


class GameOffer(Base):
    """Oferta de compra de um jogo (link de afiliado) em uma loja.

    `price_cents` guarda o preco em centavos (ex.: 19990 = R$ 199,90) para
    evitar problemas de arredondamento de ponto flutuante; `currency` usa o
    codigo ISO (ex.: "BRL"). O preco e opcional: quando ausente, a loja exibe
    apenas o botao de compra.
    """

    __tablename__ = "game_offers"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    store: Mapped[str] = mapped_column(String(120), index=True)
    url: Mapped[str] = mapped_column(String(500))
    price_cents: Mapped[int | None] = mapped_column(Integer, default=None)
    currency: Mapped[str] = mapped_column(String(3), default="BRL")
    platform_id: Mapped[int | None] = mapped_column(
        ForeignKey("platforms.id", ondelete="SET NULL"), default=None, index=True
    )
    edition: Mapped[str | None] = mapped_column(String(80), default=None)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    game: Mapped["Game"] = relationship(back_populates="offers")
    platform: Mapped["Platform | None"] = relationship(lazy="joined")
