"""Detonados publicados, consumidos pelo app mobile.

Apenas guias com status PUBLISHED sao expostos: rascunhos, guias em revisao e
arquivados continuam restritos ao backoffice. Como o restante do catalogo,
nenhum endpoint exige autenticacao.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import DbSession
from app.models import Game, Guide, GuideStatus
from app.schemas import GuideRead, GuideSectionRead, GuideSummaryRead

router = APIRouter(tags=["Guias"])

LIST_LIMIT = 50


def _payload(guide: Guide) -> dict:
    """Campos comuns ao item da lista e ao detalhe (o jogo vem por relacao)."""
    return {
        "id": guide.id,
        "title": guide.title,
        "slug": guide.slug,
        "type": guide.type,
        "summary": guide.summary,
        "spoiler_level": guide.spoiler_level,
        "game_id": guide.game_id,
        "game_title": guide.game.title,
        "game_slug": guide.game.slug,
        "updated_at": guide.updated_at,
    }


@router.get("/guides", response_model=list[GuideSummaryRead], summary="Lista os detonados publicados")
def list_guides(
    db: DbSession,
    q: Annotated[str | None, Query(description="Busca por título do guia ou do jogo (parcial)")] = None,
    game_id: Annotated[int | None, Query(description="Filtra pelos detonados de um jogo")] = None,
) -> list[GuideSummaryRead]:
    stmt = select(Guide).join(Game).where(Guide.status == GuideStatus.PUBLISHED)

    if game_id is not None:
        stmt = stmt.where(Guide.game_id == game_id)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            func.lower(Guide.title).like(like) | func.lower(Game.title).like(like)
        )

    stmt = stmt.order_by(Guide.updated_at.desc(), Guide.id.desc()).limit(LIST_LIMIT)
    guides = db.scalars(stmt).unique().all()
    return [GuideSummaryRead.model_validate(_payload(guide)) for guide in guides]


@router.get("/guides/{slug}", response_model=GuideRead, summary="Detalhe de um detonado publicado")
def get_guide(slug: str, db: DbSession) -> GuideRead:
    guide = db.scalar(
        select(Guide).where(Guide.slug == slug, Guide.status == GuideStatus.PUBLISHED)
    )
    if guide is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Detonado não encontrado.")

    return GuideRead.model_validate(
        {
            **_payload(guide),
            "sections": [GuideSectionRead.model_validate(section) for section in guide.sections],
        }
    )
