"""Guardar imagens enviadas pelos formularios (anexos de chamados de suporte).

A validacao e feita pelos *magic bytes*, nao pela extensao enviada, e o arquivo
recebe um nome aleatorio para nao colidir com outro envio.
"""

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import BASE_DIR

MAX_IMAGE_BYTES = 5 * 1024 * 1024

# Pasta publica dos anexos de suporte (servida em /static).
SUPPORT_ATTACHMENT_DIRECTORY = Path(BASE_DIR) / "app" / "static" / "img" / "support"
SUPPORT_ATTACHMENT_URL_PREFIX = "/static/img/support/"


def save_support_attachment(upload: UploadFile | None) -> str | None:
    """Valida e salva o anexo de um chamado; devolve a URL publica ou None.

    Levanta ``ValueError`` com uma mensagem pronta para o jogador quando o
    arquivo nao e uma imagem aceita ou passa do limite de tamanho.
    """
    if upload is None or not upload.filename:
        return None

    content = upload.file.read(MAX_IMAGE_BYTES + 1)
    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError("A imagem deve ter no máximo 5 MB.")

    if content.startswith(b"\xff\xd8\xff"):
        extension = "jpg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = "png"
    elif len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        extension = "webp"
    else:
        raise ValueError("Envie uma imagem JPG, PNG ou WebP válida.")

    SUPPORT_ATTACHMENT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.{extension}"
    (SUPPORT_ATTACHMENT_DIRECTORY / filename).write_bytes(content)
    return f"/static/img/support/{filename}"


def remove_support_attachment(url: str | None) -> bool:
    """Remove um anexo local sem permitir que a URL escolha outro caminho."""
    if not url or not url.startswith(SUPPORT_ATTACHMENT_URL_PREFIX):
        return False

    filename = url.removeprefix(SUPPORT_ATTACHMENT_URL_PREFIX)
    if not filename or Path(filename).name != filename:
        return False

    directory = SUPPORT_ATTACHMENT_DIRECTORY.resolve()
    path = (directory / filename).resolve()
    if path.parent != directory:
        return False

    try:
        path.unlink(missing_ok=True)
    except OSError:
        return False
    return True
