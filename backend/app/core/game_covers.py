"""Validacao e armazenamento local de capas de jogos."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4
import warnings

from PIL import Image

from app.core.config import BASE_DIR

COVER_DIRECTORY = Path(BASE_DIR) / "app" / "static" / "img" / "games"
MAX_COVER_BYTES = 5 * 1024 * 1024
MAX_COVER_PIXELS = 24_000_000
_FORMAT_EXTENSIONS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
_ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


class InvalidGameCover(ValueError):
    """Arquivo nao e uma capa JPEG, PNG ou WebP valida."""


@dataclass(frozen=True)
class GameCover:
    url: str
    path: Path
    extension: str
    width: int
    height: int
    sha256: str
    reused: bool


def inspect_game_cover(content: bytes) -> tuple[str, int, int]:
    """Valida tamanho, assinatura e decodificacao da imagem."""
    if not content:
        raise InvalidGameCover("O arquivo da capa está vazio.")
    if len(content) > MAX_COVER_BYTES:
        raise InvalidGameCover("A imagem deve ter no máximo 5 MB.")

    if content.startswith(b"\xff\xd8\xff"):
        expected_format = "JPEG"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        expected_format = "PNG"
    elif len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        expected_format = "WEBP"
    else:
        raise InvalidGameCover("Envie uma imagem JPG, PNG ou WebP válida.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as image:
                if image.format != expected_format:
                    raise InvalidGameCover("A assinatura não corresponde ao formato da imagem.")
                width, height = image.size
                if width <= 0 or height <= 0 or width * height > MAX_COVER_PIXELS:
                    raise InvalidGameCover("A resolução da imagem é inválida ou muito grande.")
                image.verify()
            with Image.open(io.BytesIO(content)) as image:
                image.load()
    except InvalidGameCover:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise InvalidGameCover("A resolução da imagem é inválida ou muito grande.") from error
    except Exception as error:
        raise InvalidGameCover("O conteúdo do arquivo não é uma imagem válida.") from error

    return _FORMAT_EXTENSIONS[expected_format], width, height


class GameCoverStore:
    """Persiste capas sob o caminho estatico usado pelo catalogo e pelo CSV."""

    def __init__(self, directory: Path = COVER_DIRECTORY) -> None:
        self.directory = Path(directory)
        self._hashes: dict[str, Path] | None = None

    def _build_hash_index(self) -> dict[str, Path]:
        index: dict[str, Path] = {}
        if not self.directory.is_dir():
            return index
        resolved_directory = self.directory.resolve()
        for path in self.directory.iterdir():
            if path.suffix.lower() not in _ALLOWED_SUFFIXES or not path.is_file():
                continue
            try:
                if path.resolve().parent != resolved_directory:
                    continue
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                continue
            index.setdefault(digest, path)
        return index

    def save(self, content: bytes) -> GameCover:
        extension, width, height = inspect_game_cover(content)
        digest = hashlib.sha256(content).hexdigest()
        if self._hashes is None:
            self._hashes = self._build_hash_index()

        existing_path = self._hashes.get(digest)
        if existing_path is not None:
            return GameCover(
                url=f"/static/img/games/{existing_path.name}",
                path=existing_path,
                extension=existing_path.suffix.lstrip("."),
                width=width,
                height=height,
                sha256=digest,
                reused=True,
            )

        self.directory.mkdir(parents=True, exist_ok=True)
        while True:
            filename = f"{uuid4().hex}.{extension}"
            path = self.directory / filename
            try:
                with path.open("xb") as image_file:
                    image_file.write(content)
                break
            except FileExistsError:
                continue

        self._hashes[digest] = path
        return GameCover(
            url=f"/static/img/games/{filename}",
            path=path,
            extension=extension,
            width=width,
            height=height,
            sha256=digest,
            reused=False,
        )
