"""Verificacao de saude da API (usada por monitors e pelo app)."""

from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.config import settings

router = APIRouter(tags=["Sistema"])


@router.get("/health", summary="Estado da API e do banco de dados")
def health(db: DbSession) -> dict[str, object]:
    try:
        db.execute(text("SELECT 1"))
        database_ok = True
        database_error = None
    except Exception as exc:  # pragma: no cover - depende do ambiente
        database_ok = False
        database_error = str(exc)

    return {
        "status": "ok" if database_ok else "degraded",
        "app": settings.app_name,
        "version": settings.app_version,
        "database": {"connected": database_ok, "driver": settings.database_url.split("://")[0], "error": database_error},
    }
