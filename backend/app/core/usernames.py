"""Regras do username do jogador.

O username e o identificador publico usado para adicionar e pesquisar amigos
(no lugar do e-mail, que e pessoal). E unico sem diferenciar maiusculas e
minusculas, mas preserva a caixa digitada pelo jogador — no estilo Discord/Steam.
"""

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User

# Limites e formato acordados com o produto.
USERNAME_MIN = 3
USERNAME_MAX = 30

# Deve comecar com letra e terminar com letra ou numero; no meio aceita letras,
# numeros, ponto (.) e underline (_).
_USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9._]{1,28}[A-Za-z0-9]$")

USERNAME_RULES_MESSAGE = (
    "Use de 3 a 30 caracteres: letras, números, ponto ou underline, "
    "começando com uma letra."
)


class UsernameError(Exception):
    """Username invalido (formato ou ja em uso)."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def normalize_username(value: str) -> str:
    """Remove espacos das pontas, sem alterar a caixa."""
    return value.strip()


def validate_format(value: str) -> str:
    """Valida o formato e devolve o username limpo; levanta [UsernameError]."""
    username = normalize_username(value)
    if not _USERNAME_RE.match(username):
        raise UsernameError(USERNAME_RULES_MESSAGE)
    return username


def is_taken(db: Session, username: str, *, exclude_user_id: int | None = None) -> bool:
    """Diz se o username (ignorando maiusculas) ja pertence a outra conta."""
    stmt = select(User.id).where(func.lower(User.username) == username.strip().lower())
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    return db.scalar(stmt) is not None


def validate_available(
    db: Session, value: str, *, exclude_user_id: int | None = None
) -> str:
    """Valida formato e disponibilidade, devolvendo o username pronto para uso."""
    username = validate_format(value)
    if is_taken(db, username, exclude_user_id=exclude_user_id):
        raise UsernameError("Este username já está em uso. Escolha outro.", status_code=409)
    return username
