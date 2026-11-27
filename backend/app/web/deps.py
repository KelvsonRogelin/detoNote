"""Dependencias do portal do jogador (autenticacao via cookie de sessao)."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import User
from app.web.session import read_player_cookie


class PlayerAuthRequired(Exception):
    """Sinaliza que o portal deve redirecionar para /entrar."""


class OnboardingRequired(Exception):
    """Sinaliza que o jogador novo deve ver o onboarding antes de continuar."""


# Rotas do proprio onboarding que nao podem disparar o redirecionamento
# (evita loop infinito: a pagina de tutorial e a acao de concluir).
_ONBOARDING_PATHS = frozenset({"/bem-vindo", "/bem-vindo/concluir"})


def get_optional_player(request: Request, db: Annotated[Session, Depends(get_db)]) -> User | None:
    """Resolve o jogador logado, ou None quando nao ha sessao valida."""
    user_id = read_player_cookie(request.cookies.get(settings.player_session_cookie_name))
    if user_id is None:
        return None
    return db.get(User, user_id)


def get_current_player(
    request: Request, player: Annotated[User | None, Depends(get_optional_player)]
) -> User:
    """Exige um jogador logado: sem sessao, dispara o redirecionamento.

    Jogadores novos (onboarding ainda nao visto) sao encaminhados para o
    tutorial em qualquer pagina autenticada, exceto as proprias rotas do
    onboarding.
    """
    if player is None:
        raise PlayerAuthRequired
    if player.onboarding_seen_at is None and request.url.path not in _ONBOARDING_PATHS:
        raise OnboardingRequired
    return player


OptionalPlayer = Annotated[User | None, Depends(get_optional_player)]
CurrentPlayer = Annotated[User, Depends(get_current_player)]
