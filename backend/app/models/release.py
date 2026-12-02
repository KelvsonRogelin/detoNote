"""APK de release publicado pelo backoffice.

Existe uma unica linha: o registro representa sempre o APK servido em /baixar.
O arquivo em si fica em app/static/downloads (volume montado no deploy).
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AppRelease(Base):
    """Metadados do APK publicado (versao, tamanho, hash e autor do upload)."""

    __tablename__ = "app_releases"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Versao informada no formulario; entra na URL como ?v=<versao>.
    version: Mapped[str] = mapped_column(String(40))
    filename: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))

    # Quem publicou (nome do admin), para rastrear a ultima troca.
    uploaded_by: Mapped[str | None] = mapped_column(String(160), default=None)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
