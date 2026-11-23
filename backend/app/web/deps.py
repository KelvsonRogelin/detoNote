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


def get_optional_player(request: Request, db: Annotated[Session, Depends(get_db)]) -> User | None:
    """Resolve o jogador logado, ou None quando nao ha sessao valida."""
    user_id = read_player_cookie(request.cookies.get(settings.player_session_cookie_name))
    if user_id is None:
        return None
    return db.get(User, user_id)


def get_current_player(player: Annotated[User | None, Depends(get_optional_player)]) -> User:
    """Exige um jogador logado: sem sessao, dispara o redirecionamento."""
    if player is None:
        raise PlayerAuthRequired
    return player


OptionalPlayer = Annotated[User | None, Depends(get_optional_player)]
CurrentPlayer = Annotated[User, Depends(get_current_player)]
