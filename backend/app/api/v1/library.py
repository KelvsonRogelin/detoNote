"""Biblioteca pessoal do usuario autenticado.

Regras de negocio aplicadas aqui:
- um unico registro por usuario/jogo (409 ao tentar duplicar);
- cada usuario so enxerga e altera a propria biblioteca;
- mudar o status nao apaga progresso, anotacao nem avaliacoes;
- o progresso da biblioteca e independente do progresso nos guias.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Response, status as http_status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.library import status_after_purchase
from app.models import PRIORITY_ORDER, Game, GameStatus, Platform, Priority, UserGame
from app.schemas import LibraryEntryCreate, LibraryEntryRead, LibraryEntryUpdate

router = APIRouter(prefix="/library", tags=["Biblioteca"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _get_entry(db: DbSession, user_id: int, game_id: int) -> UserGame | None:
    return db.scalar(
        select(UserGame).where(UserGame.user_id == user_id, UserGame.game_id == game_id)
    )


def _apply_status_dates(entry: UserGame, new_status: GameStatus) -> None:
    """Preenche as datas apenas uma vez, quando o status correspondente aparece."""
    if new_status == GameStatus.PLAYING and entry.started_at is None:
        entry.started_at = _now()
    if new_status == GameStatus.COMPLETED and entry.completed_at is None:
        entry.completed_at = _now()


@router.get("", response_model=list[LibraryEntryRead], summary="Lista a biblioteca do usuário")
def list_library(
    current_user: CurrentUser,
    db: DbSession,
    status: GameStatus | None = None,
    priority: Priority | None = None,
    platform_id: int | None = None,
    genre: str | None = None,
    q: str | None = None,
) -> list[UserGame]:
    """Lista a biblioteca, com filtros opcionais (combináveis).

    Filtros pré-definidos e builder personalizado usam os mesmos parâmetros:
    status, prioridade, plataforma, gênero e busca por título.
    """
    stmt = select(UserGame).where(UserGame.user_id == current_user.id)
    if status is not None:
        stmt = stmt.where(UserGame.status == status)
    if priority is not None:
        stmt = stmt.where(UserGame.priority == priority)
    if platform_id is not None:
        stmt = stmt.where(UserGame.platform_id == platform_id)
    if genre:
        stmt = stmt.where(UserGame.game.has(Game.genre == genre))
    if q and q.strip():
        stmt = stmt.where(UserGame.game.has(Game.title.ilike(f"%{q.strip()}%")))
    # Ordenada por prioridade (Alta -> Baixa; sem prioridade por ultimo).
    stmt = stmt.order_by(PRIORITY_ORDER, UserGame.updated_at.desc(), UserGame.id.desc())
    return list(db.scalars(stmt).all())


@router.post(
    "",
    response_model=LibraryEntryRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Adiciona um jogo à biblioteca",
)
def add_to_library(
    payload: LibraryEntryCreate,
    current_user: CurrentUser,
    db: DbSession,
) -> UserGame:
    if db.get(Game, payload.game_id) is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Jogo não encontrado.")
    if _get_entry(db, current_user.id, payload.game_id) is not None:
        raise HTTPException(http_status.HTTP_409_CONFLICT, "Este jogo já está na sua biblioteca.")
    if payload.platform_id is not None and db.get(Platform, payload.platform_id) is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Plataforma não encontrada.")

    # Adicionar ja marcado como comprado entra na fila da biblioteca, como no
    # check "Comprado" do portal.
    status = payload.status
    if payload.purchased:
        status = status_after_purchase(status)

    entry = UserGame(
        user_id=current_user.id,
        game_id=payload.game_id,
        status=status,
        platform_id=payload.platform_id,
        priority=payload.priority,
        progress=payload.progress,
        purchased=payload.purchased,
        private_note=payload.private_note,
    )
    _apply_status_dates(entry, status)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/{game_id}", response_model=LibraryEntryRead, summary="Detalhe de um item da biblioteca")
def get_entry(game_id: int, current_user: CurrentUser, db: DbSession) -> UserGame:
    entry = _get_entry(db, current_user.id, game_id)
    if entry is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Jogo não está na sua biblioteca.")
    return entry


@router.patch("/{game_id}", response_model=LibraryEntryRead, summary="Atualiza um item da biblioteca")
def update_entry(
    game_id: int,
    payload: LibraryEntryUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> UserGame:
    entry = _get_entry(db, current_user.id, game_id)
    if entry is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Jogo não está na sua biblioteca.")

    changes = payload.model_dump(exclude_unset=True)
    if changes.get("platform_id") is not None and db.get(Platform, changes["platform_id"]) is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Plataforma não encontrada.")

    for field, value in changes.items():
        setattr(entry, field, value)
    if "status" in changes and changes["status"] is not None:
        _apply_status_dates(entry, changes["status"])
    elif changes.get("purchased") is True:
        # Comprado sem status escolhido na mesma acao (ex.: check do detalhe do
        # jogo): quem estava so na lista de desejo entra na fila da biblioteca.
        entry.status = status_after_purchase(entry.status)

    db.commit()
    db.refresh(entry)
    return entry


@router.delete(
    "/{game_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Remove um jogo da biblioteca",
)
def remove_entry(game_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    entry = _get_entry(db, current_user.id, game_id)
    if entry is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Jogo não está na sua biblioteca.")
    db.delete(entry)
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
