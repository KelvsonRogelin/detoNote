"""Aplicacao FastAPI: API v1 (app mobile) + portal web + backoffice."""

from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.admin.deps import AdminAuthRequired
from app.admin.routes import router as admin_router
from app.api.v1.router import api_router
from app.core.config import BASE_DIR, settings
from app.web.deps import OnboardingRequired, PlayerAuthRequired, UsernameRequired
from app.web.routes import router as web_router

DESCRIPTION = """
Backend do **DetoNOTE** - biblioteca gamer, detonados, backlog e avaliacoes.

* `/api/v1/*` - consumida pelo app mobile (autenticacao JWT no header `Authorization: Bearer <token>`).
* `/` - portal web publico (landing, catalogo, detonados e area do jogador).
* `/admin/*` - backoffice web usado para cadastrar jogos e publicar detonados.

Os dados carregados por `python -m app.seed` sao **ficticios, apenas para demonstracao**.
"""


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=DESCRIPTION,
        # Em producao (DEBUG=false) a documentacao interativa fica desligada:
        # o mapa da API nao precisa ficar exposto publicamente.
        docs_url="/api/docs" if settings.debug else None,
        redoc_url="/api/redoc" if settings.debug else None,
        openapi_url="/api/openapi.json" if settings.debug else None,
    )

    allow_all = "*" in settings.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=not allow_all,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.mount("/static", StaticFiles(directory=Path(BASE_DIR) / "app" / "static"), name="static")

    app.include_router(api_router)
    app.include_router(web_router)
    app.include_router(admin_router)

    @app.exception_handler(AdminAuthRequired)
    async def _redirect_to_login(_: Request, __: AdminAuthRequired) -> RedirectResponse:
        return RedirectResponse(url="/admin/login", status_code=303)

    @app.exception_handler(PlayerAuthRequired)
    async def _redirect_to_player_login(
        request: Request, __: PlayerAuthRequired
    ) -> RedirectResponse:
        # Guarda o destino para voltar depois do login.
        target = request.url.path
        if request.url.query:
            target = f"{target}?{request.url.query}"
        return RedirectResponse(url=f"/entrar?next={quote(target, safe='')}", status_code=303)

    @app.exception_handler(OnboardingRequired)
    async def _redirect_to_onboarding(_: Request, __: OnboardingRequired) -> RedirectResponse:
        # Jogador novo: leva para o tutorial antes de qualquer pagina autenticada.
        return RedirectResponse(url="/bem-vindo", status_code=303)

    @app.exception_handler(UsernameRequired)
    async def _redirect_to_username(_: Request, __: UsernameRequired) -> RedirectResponse:
        # Conta sem username (criada antes da mudanca): pede o username antes
        # de liberar o uso do portal.
        return RedirectResponse(url="/escolher-username", status_code=303)

    return app


app = create_app()
