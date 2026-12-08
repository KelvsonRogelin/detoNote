"""Orquestracao persistente e serializada da busca administrativa de capas."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.cover_matching import evaluate_game_match, rank_vertical_grids
from app.core.game_covers import GameCoverStore, InvalidGameCover, inspect_game_cover
from app.core.steamgriddb import (
    SteamGridDBAuthenticationError,
    SteamGridDBClient,
    SteamGridDBError,
    SteamGridDBRateLimitError,
    SteamGridDBUnavailableError,
)
from app.models import (
    CoverAutomationItem,
    CoverAutomationJob,
    CoverAutomationLock,
    Game,
)

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 100
MAX_BATCH_SIZE = 100
MAX_TEST_SELECTION = 30
LOCK_ROW_ID = 1


class CoverAutomationError(ValueError):
    """Erro de regra de negocio da automacao."""


def _lock_row(db: Session) -> CoverAutomationLock:
    lock = db.scalar(
        select(CoverAutomationLock)
        .where(CoverAutomationLock.id == LOCK_ROW_ID)
        .with_for_update()
    )
    if lock is None:
        lock = CoverAutomationLock(id=LOCK_ROW_ID)
        db.add(lock)
        db.flush()
    return lock


def create_preview_job(
    db: Session,
    *,
    admin_id: int,
    game_id: int | None = None,
    include_existing: bool = False,
) -> CoverAutomationJob:
    """Cria uma pre-visualizacao para o catalogo sem baixar imagens."""
    _lock_row(db)
    statement = select(Game).order_by(Game.title, Game.id)
    if game_id is not None:
        statement = statement.where(Game.id == game_id)
    elif not include_existing:
        statement = statement.where(or_(Game.cover_url.is_(None), Game.cover_url == ""))

    games = list(db.scalars(statement).all())
    if game_id is not None and not games:
        raise CoverAutomationError("O jogo selecionado não existe no catálogo.")
    if game_id is not None and games[0].cover_url and not include_existing:
        raise CoverAutomationError(
            "O jogo já possui capa. Marque a opção explícita para substituí-la."
        )

    job = CoverAutomationJob(
        mode="preview",
        status="running" if games else "preview_complete",
        include_existing=include_existing,
        replace_existing=False,
        total=len(games),
        processed=0,
        created_by=admin_id,
        finished_at=None if games else datetime.now(timezone.utc),
    )
    db.add(job)
    db.flush()
    db.add_all(
        CoverAutomationItem(job_id=job.id, game_id=game.id)
        for game in games
    )
    db.flush()
    return job


def start_test_batch(
    db: Session,
    job_id: int,
    item_ids: list[int],
    *,
    replace_existing: bool = False,
) -> CoverAutomationJob:
    """Agenda um teste manual de ate 30 resultados aprovados."""
    job = db.get(CoverAutomationJob, job_id)
    if job is None:
        raise CoverAutomationError("Prévia não encontrada.")
    if job.status != "preview_complete":
        raise CoverAutomationError("Conclua a prévia antes de iniciar o teste.")
    selected_ids = list(dict.fromkeys(item_ids))
    if not selected_ids or len(selected_ids) > MAX_TEST_SELECTION:
        raise CoverAutomationError("Selecione de 1 a 30 jogos para o teste.")

    items = list(
        db.scalars(
            select(CoverAutomationItem).where(
                CoverAutomationItem.job_id == job.id,
                CoverAutomationItem.id.in_(selected_ids),
            )
        ).all()
    )
    if len(items) != len(selected_ids):
        raise CoverAutomationError("A seleção contém jogos que não pertencem a esta prévia.")

    approved_statuses = {"exact", "high_confidence", "approved"}
    for item in items:
        if item.preview_status not in approved_statuses or not item.selected_grid_url:
            raise CoverAutomationError(
                "O teste aceita somente correspondências aprovadas ou revisadas manualmente."
            )
        game = db.get(Game, item.game_id)
        if game is None:
            item.application_status = "skipped"
            item.reason = "Jogo removido do catálogo."
        elif game.cover_url and not replace_existing:
            item.application_status = "skipped"
            item.reason = "Capa existente preservada; substituição não autorizada."
        else:
            item.application_status = "pending"

    pending = [item for item in items if item.application_status == "pending"]
    if not pending:
        raise CoverAutomationError("Nenhum jogo selecionado pode ser processado.")
    if replace_existing and not job.include_existing:
        raise CoverAutomationError(
            "A prévia não incluiu jogos com capa; inicie uma prévia com essa opção."
        )
    job.mode = "test"
    job.status = "running"
    job.replace_existing = replace_existing
    job.total = len(pending)
    job.processed = 0
    job.finished_at = None
    return job


def start_full_batch(
    db: Session,
    job_id: int,
    *,
    replace_existing: bool = False,
) -> CoverAutomationJob:
    """Agenda todas as correspondencias seguras ainda nao aplicadas."""
    job = db.get(CoverAutomationJob, job_id)
    if job is None:
        raise CoverAutomationError("Prévia não encontrada.")
    if job.status != "preview_complete":
        raise CoverAutomationError("Conclua a prévia antes do processamento completo.")
    if replace_existing and not job.include_existing:
        raise CoverAutomationError(
            "A prévia não incluiu jogos com capa; inicie uma prévia com essa opção."
        )

    eligible_statuses = {"exact", "high_confidence", "approved"}
    items = list(
        db.scalars(
            select(CoverAutomationItem).where(
                CoverAutomationItem.job_id == job.id,
                CoverAutomationItem.preview_status.in_(eligible_statuses),
                CoverAutomationItem.application_status != "applied",
            )
        ).all()
    )
    pending: list[CoverAutomationItem] = []
    for item in items:
        if not item.selected_grid_url:
            continue
        game = db.get(Game, item.game_id)
        if game is None:
            item.application_status = "skipped"
            item.reason = "Jogo removido do catálogo."
            continue
        if game.cover_url and not replace_existing:
            item.application_status = "skipped"
            item.reason = "Capa existente preservada; substituição não autorizada."
            continue
        item.application_status = "pending"
        pending.append(item)

    if not pending:
        raise CoverAutomationError("Não há capas aprovadas pendentes para processar.")
    job.mode = "full"
    job.status = "running"
    job.replace_existing = replace_existing
    job.total = len(pending)
    job.processed = 0
    job.finished_at = None
    return job


def retry_unmatched(db: Session, job_id: int) -> CoverAutomationJob:
    """Reagenda resultados sem localizacao ou com erro de busca."""
    job = db.get(CoverAutomationJob, job_id)
    if job is None:
        raise CoverAutomationError("Prévia não encontrada.")
    if job.status != "preview_complete":
        raise CoverAutomationError("A busca precisa terminar antes de ser repetida.")
    items = list(
        db.scalars(
            select(CoverAutomationItem).where(
                CoverAutomationItem.job_id == job.id,
                CoverAutomationItem.preview_status.in_({"not_found", "error"}),
            )
        ).all()
    )
    if not items:
        raise CoverAutomationError("Não há jogos sem resultado para buscar novamente.")
    for item in items:
        item.preview_status = "pending"
        item.application_status = "not_started"
        item.match_status = None
        item.confidence = None
        item.candidates = []
        item.selected_sgdb_game_id = None
        item.selected_sgdb_title = None
        item.grid_options = []
        item.selected_grid_id = None
        item.selected_grid_url = None
        item.selected_grid_thumb = None
        item.reason = None
    job.mode = "retry"
    job.status = "running"
    job.total = len(items)
    job.processed = 0
    job.finished_at = None
    return job


def inspect_candidate_grids(
    item: CoverAutomationItem,
    candidate_id: int,
    client: SteamGridDBClient,
) -> list[dict[str, Any]]:
    """Busca opcoes verticais para um candidato selecionado na revisao manual."""
    candidate = next(
        (entry for entry in item.candidates if entry.get("id") == candidate_id),
        None,
    )
    if candidate is None:
        raise CoverAutomationError("O resultado não pertence a esta prévia.")
    exact_grids = client.get_grids(candidate_id)
    try:
        unrestricted_grids = client.get_grids(candidate_id, dimensions=None)
    except SteamGridDBError:
        if not exact_grids:
            raise
        unrestricted_grids = []

    grids_by_id: dict[int, dict[str, Any]] = {}
    for grid in [*exact_grids, *unrestricted_grids]:
        try:
            grid_id = int(grid.get("id"))
        except (AttributeError, TypeError, ValueError):
            continue
        grids_by_id.setdefault(grid_id, grid)
    options = rank_vertical_grids(list(grids_by_id.values()))
    if not options:
        options = rank_vertical_grids(list(grids_by_id.values()), strict=False)
    item.candidates = [
        {**entry, "grids": options if entry.get("id") == candidate_id else entry.get("grids", [])}
        for entry in item.candidates
    ]
    if not options:
        item.reason = "Esse resultado não possui imagens de capa disponíveis."
    else:
        item.reason = None
    return options


def approve_manual_candidate(
    item: CoverAutomationItem,
    *,
    candidate_id: int,
    grid_id: int,
) -> None:
    """Registra uma escolha explicita do administrador."""
    if item.preview_status not in {"review", "exact", "high_confidence", "approved"}:
        raise CoverAutomationError("Este resultado não está disponível para revisão manual.")
    candidate = next(
        (entry for entry in item.candidates if entry.get("id") == candidate_id),
        None,
    )
    if candidate is None:
        raise CoverAutomationError("O resultado selecionado não pertence a esta prévia.")
    grid = next(
        (entry for entry in candidate.get("grids", []) if entry.get("id") == grid_id),
        None,
    )
    if grid is None:
        raise CoverAutomationError("Carregue e selecione uma capa vertical válida.")

    item.preview_status = "approved"
    item.match_status = "manual"
    item.confidence = candidate.get("score")
    item.selected_sgdb_game_id = candidate_id
    item.selected_sgdb_title = candidate.get("name")
    item.selected_grid_id = grid_id
    item.selected_grid_url = grid["url"]
    item.selected_grid_thumb = grid.get("thumb") or grid["url"]
    item.grid_options = candidate.get("grids", [])
    item.reason = "Resultado aprovado manualmente no backoffice."


def _store_preview_result(
    item: CoverAutomationItem,
    game: Game,
    client: SteamGridDBClient,
) -> None:
    candidates = client.search_games(game.title)
    decision = evaluate_game_match(
        game.title,
        candidates,
        release_date=game.release_date,
        platforms=[link.platform.name for link in game.platforms],
    )
    item.candidates = decision.candidates
    item.reason = decision.reason
    item.match_status = decision.status
    item.selected_sgdb_game_id = None
    item.selected_sgdb_title = None
    item.selected_grid_id = None
    item.selected_grid_url = None
    item.selected_grid_thumb = None
    item.grid_options = []
    item.confidence = None

    if decision.selected is None:
        item.preview_status = decision.status
        return

    selected = decision.selected
    item.confidence = selected["score"]
    item.selected_sgdb_game_id = selected["id"]
    item.selected_sgdb_title = selected["name"]
    grids = rank_vertical_grids(client.get_grids(selected["id"]))
    item.grid_options = grids
    if not grids:
        item.preview_status = "review"
        item.match_status = "review"
        item.reason = "Correspondência encontrada, mas sem capa no padrão vertical."
        item.candidates = [
            {**selected, "grids": []},
            *[candidate for candidate in decision.candidates if candidate["id"] != selected["id"]],
        ]
        return

    item.preview_status = decision.status
    item.selected_grid_id = grids[0]["id"]
    item.selected_grid_url = grids[0]["url"]
    item.selected_grid_thumb = grids[0]["thumb"]
    item.candidates = [
        {**selected, "grids": grids},
        *[candidate for candidate in decision.candidates if candidate["id"] != selected["id"]],
    ]


def _store_cover_result(
    item: CoverAutomationItem,
    job: CoverAutomationJob,
    game: Game | None,
    client: SteamGridDBClient,
    store: GameCoverStore,
) -> None:
    if game is None:
        item.application_status = "skipped"
        item.reason = "Jogo removido do catálogo."
        return
    if game.cover_url and not job.replace_existing:
        item.application_status = "skipped"
        item.reason = "Capa existente preservada."
        return
    if not item.selected_grid_url:
        item.application_status = "error"
        item.reason = "Nenhuma capa aprovada foi selecionada."
        return

    content = client.download_image(item.selected_grid_url)
    _, width, height = inspect_game_cover(content)
    if item.match_status != "manual" and (
        width < 300
        or height < 450
        or width >= height
        or width / height < 0.55
        or width / height > 0.82
    ):
        raise InvalidGameCover("A imagem baixada não tem proporção de capa vertical.")

    stored = store.save(content)
    game.cover_url = stored.url
    item.local_cover_url = stored.url
    item.application_status = "applied"
    item.reason = (
        "Capa salva localmente."
        if not stored.reused
        else "Capa local idêntica reutilizada."
    )


def purge_used_payload(db: Session, job: CoverAutomationJob) -> int:
    """Descarta os dados de revisão já sem uso para liberar espaço no servidor.

    ``candidates`` e ``grid_options`` são listas grandes de imagens (JSON) que só
    servem durante a revisão. Depois que a capa foi baixada e gravada em
    ``game.cover_url``, ou quando o processamento completo termina, esse conteúdo
    vira peso morto e é removido. Os campos leves (``selected_*``,
    ``local_cover_url``, status e motivo) são preservados para o relatório.
    """
    drop_all = job.status == "completed"
    released = 0
    items = db.scalars(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job.id)
    ).all()
    for item in items:
        if not drop_all and item.application_status != "applied":
            continue
        if not item.candidates and not item.grid_options:
            continue
        item.candidates = []
        item.grid_options = []
        released += 1
    return released


def _pause_for_service_error(error: SteamGridDBError) -> bool:
    return isinstance(
        error,
        (
            SteamGridDBAuthenticationError,
            SteamGridDBRateLimitError,
            SteamGridDBUnavailableError,
        ),
    )


def run_next_batch(
    db: Session,
    job_id: int,
    *,
    api_key: str | None,
    cover_directory: Path | None = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    client: SteamGridDBClient | None = None,
) -> dict[str, int | str | bool]:
    """Executa um lote curto; a transacao bloqueia a linha global ate o fim."""
    _lock_row(db)
    job = db.get(CoverAutomationJob, job_id)
    if job is None:
        raise CoverAutomationError("Processamento não encontrado.")
    if job.status not in {"running", "paused"}:
        raise CoverAutomationError("Esse processamento não tem etapas pendentes.")
    job.status = "running"

    if job.mode in {"preview", "retry"}:
        pending_filter = CoverAutomationItem.preview_status == "pending"
    elif job.mode in {"test", "full"}:
        pending_filter = CoverAutomationItem.application_status == "pending"
    else:
        raise CoverAutomationError("Etapa de processamento inválida.")

    items = list(
        db.scalars(
            select(CoverAutomationItem)
            .where(CoverAutomationItem.job_id == job.id, pending_filter)
            .order_by(CoverAutomationItem.id)
            .limit(max(1, min(batch_size, MAX_BATCH_SIZE)))
            .with_for_update()
        ).all()
    )
    created_client = client is None
    active_client = client or SteamGridDBClient(api_key)
    store = GameCoverStore(cover_directory) if cover_directory else GameCoverStore()
    paused = False
    applied = 0
    processed_in_batch = 0

    try:
        for item in items:
            game = db.get(Game, item.game_id)
            item.attempts += 1
            try:
                if job.mode in {"preview", "retry"}:
                    if game is None:
                        item.preview_status = "error"
                        item.reason = "Jogo removido do catálogo."
                    else:
                        _store_preview_result(item, game, active_client)
                else:
                    _store_cover_result(item, job, game, active_client, store)
                    if item.application_status == "applied":
                        applied += 1
            except (SteamGridDBError, InvalidGameCover, OSError) as error:
                reason = str(error)
                logger.warning(
                    "Falha ao processar capa do jogo %s (%s)",
                    item.game_id,
                    type(error).__name__,
                )
                if job.mode in {"preview", "retry"}:
                    item.preview_status = "error"
                else:
                    item.application_status = "error"
                item.reason = reason
                if isinstance(error, SteamGridDBError) and _pause_for_service_error(error):
                    paused = True
                    break
            job.processed += 1
            processed_in_batch += 1

        if paused:
            job.status = "paused"
        else:
            db.flush()
            remaining = db.scalar(
                select(func.count())
                .select_from(CoverAutomationItem)
                .where(CoverAutomationItem.job_id == job.id, pending_filter)
            ) or 0
            if remaining == 0:
                job.finished_at = datetime.now(timezone.utc)
                job.status = "preview_complete" if job.mode in {
                    "preview",
                    "retry",
                    "test",
                } else "completed"
                if job.mode == "test":
                    job.replace_existing = False
            elif not items:
                job.status = "preview_complete" if job.mode in {
                    "preview",
                    "retry",
                    "test",
                } else "completed"
                job.finished_at = datetime.now(timezone.utc)

        released = purge_used_payload(db, job) if not paused else 0
        db.flush()
    finally:
        if created_client:
            active_client.close()

    return {
        "job_id": job.id,
        "mode": job.mode,
        "status": job.status,
        "total": job.total,
        "processed": job.processed,
        "batch_processed": processed_in_batch,
        "applied": applied,
        "released": released,
        "paused": paused,
    }
