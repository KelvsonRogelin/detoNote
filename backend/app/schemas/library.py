"""Schemas da biblioteca pessoal do usuario (relacao usuario x jogo)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models.enums import GameStatus, Priority
from app.schemas.catalog import GameRead, PlatformRead


class LibraryEntryCreate(BaseModel):
    """Dados para adicionar um jogo a biblioteca."""

    game_id: int
    status: GameStatus = GameStatus.WANT_TO_PLAY
    platform_id: int | None = None
    priority: Priority | None = None
    progress: int = Field(default=0, ge=0, le=100)
    purchased: bool = False
    private_note: str | None = Field(default=None, max_length=1000)


class LibraryEntryUpdate(BaseModel):
    """Atualizacao parcial: apenas os campos enviados sao alterados."""

    status: GameStatus | None = None
    platform_id: int | None = None
    priority: Priority | None = None
    progress: int | None = Field(default=None, ge=0, le=100)
    platinum_achieved: bool | None = None
    purchased: bool | None = None
    private_note: str | None = Field(default=None, max_length=1000)


class LibraryEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    game: GameRead
    status: GameStatus
    platform: PlatformRead | None = None
    priority: Priority | None = None
    progress: int
    platinum_achieved: bool
    purchased: bool
    private_note: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def status_label(self) -> str:
        return self.status.label

    @computed_field
    @property
    def priority_label(self) -> str | None:
        return self.priority.label if self.priority else None


class FriendLibraryEntryRead(BaseModel):
    """Item da biblioteca de um amigo.

    Mesma visao de `LibraryEntryRead`, mas sem a nota privada: ao visitar a
    biblioteca de um amigo o jogador ve status e progresso, nunca as anotacoes.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    game: GameRead
    status: GameStatus
    platform: PlatformRead | None = None
    priority: Priority | None = None
    progress: int
    platinum_achieved: bool
    purchased: bool
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def status_label(self) -> str:
        return self.status.label

    @computed_field
    @property
    def priority_label(self) -> str | None:
        return self.priority.label if self.priority else None
