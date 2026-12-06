"""Schemas de autenticacao e usuario (Pydantic v2)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.usernames import (
    USERNAME_MAX,
    USERNAME_MIN,
    UsernameError,
    validate_format,
)


def _validated_username(value: str) -> str:
    try:
        return validate_format(value)
    except UsernameError as problem:
        raise ValueError(problem.message) from problem


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120, examples=["Ana Jogadora"])
    username: str = Field(
        min_length=USERNAME_MIN, max_length=USERNAME_MAX, examples=["ana.jogadora"]
    )
    email: EmailStr = Field(examples=["ana@exemplo.com"])
    password: str = Field(min_length=8, max_length=128, examples=["senhaSegura123"])

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str) -> str:
        return _validated_username(value)


class UsernameSet(BaseModel):
    """Define/troca o username do jogador autenticado."""

    username: str = Field(min_length=USERNAME_MIN, max_length=USERNAME_MAX)

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str) -> str:
        return _validated_username(value)


class UsernameAvailability(BaseModel):
    """Resposta da checagem de disponibilidade (feedback em tempo real)."""

    username: str
    available: bool
    message: str | None = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128, examples=["novaSenha123"])


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordResetRequestResult(BaseModel):
    """Resposta da solicitacao de redefinicao.

    `reset_path` so e preenchido em desenvolvimento, quando o link tambem e
    devolvido para a tela em vez de depender do envio por e-mail.
    """

    message: str
    reset_path: str | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    # `None` apenas para contas antigas: o app/portal pede o username no login.
    username: str | None = None
    email: EmailStr
    avatar_url: str | None = None
    # `None` significa que o jogador ainda nao concluiu o onboarding: o app e o
    # portal usam isso para exibir o tutorial apenas no primeiro acesso.
    onboarding_seen_at: datetime | None = None
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenWithUser(Token):
    user: UserRead
