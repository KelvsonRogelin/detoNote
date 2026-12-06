"""Schemas das notificacoes do sino (Pydantic v2)."""

from datetime import datetime

from pydantic import BaseModel

from app.models.enums import NotificationType


class NotificationRead(BaseModel):
    id: int
    type: NotificationType
    type_label: str
    title: str
    body: str
    url: str | None = None
    read: bool
    created_at: datetime

    @classmethod
    def build(cls, item) -> "NotificationRead":
        return cls(
            id=item.id,
            type=item.type,
            type_label=item.type.label,
            title=item.title,
            body=item.body,
            url=item.url,
            read=item.read_at is not None,
            created_at=item.created_at,
        )


class NotificationFeed(BaseModel):
    """Lista de notificacoes + total nao lidas (badge do sino)."""

    unread: int
    items: list[NotificationRead]
