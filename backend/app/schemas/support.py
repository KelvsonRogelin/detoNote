"""Schemas das solicitacoes de suporte (bug, pedido de jogo ou duvidas)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models.enums import SupportRequestStatus, SupportRequestType


class SupportRequestUpdate(BaseModel):
    """Triagem do chamado (usada apenas pelo backoffice)."""

    status: SupportRequestStatus | None = None
    admin_note: str | None = Field(default=None, max_length=4000)


class SupportRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: SupportRequestType
    subject: str
    message: str
    attachment_url: str | None = None
    status: SupportRequestStatus
    admin_note: str | None = None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def type_label(self) -> str:
        return self.type.label

    @computed_field
    @property
    def status_label(self) -> str:
        return self.status.label
