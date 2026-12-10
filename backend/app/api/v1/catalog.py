"""Catalogo publico consumido pelo app mobile: jogos, plataformas e generos.

Nenhum endpoint exige autenticacao - o catalogo e informacao publica.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import DbSession
from app.core.catalog import new_release_range
from app.core.genres import catalog_genres, genre_variants
from app.models import Game, GamePlatform, Platform
from app.schemas import GamePage, GameRead, PlatformRead

router = APIRouter(tags=["Catálogo"])

# Limites da paginacao: protegem o servidor de consultas muito grandes.
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50


@router.get("/games", response_model=GamePage, summary="Lista e busca jogos do catálogo")
def list_games(
    db: DbSession,
    q: Annotated[str | None, Query(description="Busca por título (parcial, sem diferenciar maiúsculas)")] = None,
    platform_id: Annotated[list[int] | None, Query(description="Filtra por uma ou mais plataformas")] = None,
    genre: Annotated[list[str] | None, Query(description="Filtra por um ou mais gêneros")] = None,
    new_releases: Annotated[bool, Query(description="Mostra apenas lançamentos")] = False,
    sort: Annotated[Literal["asc", "desc"], Query(description="Ordenação alfabética pelo título")] = "asc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> GamePage:
    stmt = select(Game)

    if q and q.strip():
        stmt = stmt.where(func.lower(Game.title).like(f"%{q.strip().lower()}%"))
    if genre:
        # Cada genero pode ter mais de uma grafia no banco (com/sem acento);
        # reunimos as grafias de todos os generos escolhidos (combinacao por OU).
        variants: set[str] = set()
        for value in genre:
            if value and value.strip():
                variants.update(item.lower() for item in genre_variants(db, value))
        if variants:
            stmt = stmt.where(func.lower(Game.genre).in_(variants))
    if platform_id:
        stmt = stmt.where(Game.platforms.any(GamePlatform.platform_id.in_(platform_id)))
    if new_releases:
        start, end = new_release_range()
        stmt = stmt.where(
            Game.release_date.is_not(None),
            Game.release_date >= start,
            Game.release_date <= end,
        )

    # Ordenação alfabética pelo título (crescente por padrão).
    order = Game.title.desc() if sort == "desc" else Game.title.asc()

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    games = db.scalars(
        stmt.order_by(order).offset((page - 1) * page_size).limit(page_size)
    ).all()

    return GamePage(
        items=[GameRead.model_validate(game) for game in games],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/games/{game_id}", response_model=GameRead, summary="Detalhe de um jogo")
def get_game(game_id: int, db: DbSession) -> Game:
    game = db.get(Game, game_id)
    if game is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Jogo não encontrado.")
    return game


@router.get("/platforms", response_model=list[PlatformRead], summary="Lista as plataformas cadastradas")
def list_platforms(db: DbSession) -> list[Platform]:
    return list(db.scalars(select(Platform).order_by(Platform.name)).all())


@router.get("/genres", response_model=list[str], summary="Gêneros disponíveis no catálogo")
def list_genres(db: DbSession) -> list[str]:
    return catalog_genres(db)
