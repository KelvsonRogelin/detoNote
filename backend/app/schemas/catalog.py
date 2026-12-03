"""Schemas do catalogo (jogos e plataformas)."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class PlatformRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    manufacturer: str | None = None


class OfferRead(BaseModel):
    """Oferta de compra (link de afiliado) exibida na pagina do jogo."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    store: str
    url: str
    price_cents: int | None = None
    currency: str = "BRL"
    edition: str | None = None
    platform_id: int | None = None
    # Plataforma da oferta (ex.: "Nintendo Switch 2"): deixa explicito ao
    # jogador qual console esta sendo vendido em cada link.
    platform: PlatformRead | None = None


class GamePlatformRead(BaseModel):
    """Plataforma onde o jogo esta disponivel, com a edicao opcional."""

    model_config = ConfigDict(from_attributes=True)

    platform: PlatformRead
    edition: str | None = None


class GameRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str
    genre: str | None = None
    description: str | None = None
    cover_url: str | None = None
    release_date: date | None = None
    is_new_release: bool = False
    developer: str | None = None
    publisher: str | None = None
    platforms: list[GamePlatformRead] = []
    # Apenas ofertas ativas: a propriedade `Game.active_offers` filtra as inativas.
    offers: list[OfferRead] = Field(default_factory=list, validation_alias="active_offers")


class GamePage(BaseModel):
    """Pagina de resultados da busca do catalogo."""

    items: list[GameRead]
    total: int
    page: int
    page_size: int
