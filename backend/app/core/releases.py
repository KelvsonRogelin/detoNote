"""Publicacao do APK de release servido em /baixar.

O arquivo fica em app/static/downloads, que o docker-compose monta como volume.
Publicar pelo backoffice grava nesse mesmo destino, entao o download passa a
valer na hora - sem reconstruir a imagem nem reiniciar o container.
"""

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR
from app.models import AppRelease

# Folga sobre o build atual (~55 MB).
MAX_APK_BYTES = 300 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024

APK_FILENAME = "detonote.apk"
APK_DIRECTORY = Path(BASE_DIR) / "app" / "static" / "downloads"
APK_URL_PATH = f"/static/downloads/{APK_FILENAME}"


def current_release(db: Session) -> AppRelease | None:
    """APK publicado no momento, ou None se o backoffice nunca publicou."""
    return db.scalars(select(AppRelease).order_by(AppRelease.id)).first()


def save_apk(upload: UploadFile | None) -> tuple[int, str]:
    """Valida e grava o APK; devolve (tamanho em bytes, sha256).

    A gravacao e atomica: o conteudo vai para um temporario no mesmo diretorio e
    so entao substitui o APK publicado. Assim ninguem baixa um arquivo pela
    metade enquanto o upload acontece.
    """
    if upload is None or not upload.filename:
        raise ValueError("Selecione o arquivo APK.")

    if not upload.filename.lower().endswith(".apk"):
        raise ValueError("O arquivo precisa ter a extensão .apk.")

    APK_DIRECTORY.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    total = 0

    temporary = NamedTemporaryFile(dir=APK_DIRECTORY, prefix=".apk-", suffix=".tmp", delete=False)
    temp_path = Path(temporary.name)
    try:
        first_chunk = True
        while True:
            chunk = upload.file.read(CHUNK_SIZE)
            if not chunk:
                break
            if first_chunk:
                # APK e um ZIP: os primeiros bytes carregam a assinatura.
                if not chunk.startswith(b"PK"):
                    raise ValueError("O arquivo enviado não é um APK válido.")
                first_chunk = False
            total += len(chunk)
            if total > MAX_APK_BYTES:
                raise ValueError("O APK deve ter no máximo 300 MB.")
            digest.update(chunk)
            temporary.write(chunk)
        temporary.close()
    except Exception:
        temporary.close()
        temp_path.unlink(missing_ok=True)
        raise

    if total == 0:
        temp_path.unlink(missing_ok=True)
        raise ValueError("O arquivo enviado está vazio.")

    os.replace(temp_path, APK_DIRECTORY / APK_FILENAME)
    return total, digest.hexdigest()


def publish_release(
    db: Session,
    *,
    version: str,
    size_bytes: int,
    sha256: str,
    uploaded_by: str | None,
) -> AppRelease:
    """Grava (ou atualiza) o registro do APK publicado.

    Como o registro e unico, um novo upload atualiza a mesma linha em vez de
    acumular historico.
    """
    release = current_release(db)
    if release is None:
        release = AppRelease(
            version=version,
            filename=APK_FILENAME,
            size_bytes=size_bytes,
            sha256=sha256,
            uploaded_by=uploaded_by,
        )
        db.add(release)
    else:
        release.version = version
        release.size_bytes = size_bytes
        release.sha256 = sha256
        release.uploaded_by = uploaded_by
        release.uploaded_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(release)
    return release
