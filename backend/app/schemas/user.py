"""Schemas de autenticacao e usuario (Pydantic v2)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120, examples=["Ana Jogadora"])
    email: EmailStr = Field(examples=["ana@exemplo.com"])
    password: str = Field(min_length=8, max_length=128, examples=["senhaSegura123"])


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
