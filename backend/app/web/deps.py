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


class UsernameRequired(Exception):
    """Sinaliza que o jogador ainda nao definiu o username e precisa faze-lo."""


# Rotas do proprio onboarding que nao podem disparar o redirecionamento
# (evita loop infinito: a pagina de tutorial e a acao de concluir).
_ONBOARDING_PATHS = frozenset({"/bem-vindo", "/bem-vindo/concluir"})

# Rotas da escolha de username (pagina, envio e checagem de disponibilidade),
# que precisam funcionar justamente enquanto o username ainda nao existe.
_USERNAME_PATHS = frozenset(
    {"/escolher-username", "/escolher-username/definir", "/escolher-username/disponivel"}
)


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
    tutorial; contas antigas sem username sao encaminhadas para a tela que
    pede o username. Em ambos os casos apenas nas paginas autenticadas, exceto
    as proprias rotas do tutorial e da escolha de username.
    """
    if player is None:
        raise PlayerAuthRequired
    path = request.url.path
    # As rotas da escolha de username nunca disparam o onboarding: quando a conta
    # antiga nao tem username, ela e resolvida primeiro (evita redirecionamento
    # ciclico entre /bem-vindo e /escolher-username).
    if (
        player.onboarding_seen_at is None
        and path not in _ONBOARDING_PATHS
        and path not in _USERNAME_PATHS
    ):
        raise OnboardingRequired
    if player.username is None and path not in _USERNAME_PATHS:
        raise UsernameRequired
    return player


OptionalPlayer = Annotated[User | None, Depends(get_optional_player)]
CurrentPlayer = Annotated[User, Depends(get_current_player)]
