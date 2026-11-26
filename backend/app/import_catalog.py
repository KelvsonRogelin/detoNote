"""Importa jogos em massa para o catalogo a partir de uma planilha CSV.

COLUNAS (a primeira linha do arquivo e o cabecalho)

    title           obrigatoria. nome do jogo.
    slug            opcional. gerado a partir do title quando vazio.
    genre           opcional. ex.: "RPG de acao".
    description     opcional. texto livre.
    cover_url       opcional. URL http(s) da capa OU caminho local (/static/...).
                    URLs sao baixadas e guardadas em app/static/img/games/.
    release_date    opcional. AAAA-MM-DD ou DD/MM/AAAA.
    developer       opcional.
    publisher       opcional.
    is_new_release  opcional. sim/nao, true/false, 1/0.
    platforms       opcional. varias separadas por ";" ou "|".
                    ex.: "PC; PlayStation 5".

COMPORTAMENTO

  - A carga e IDEMPOTENTE: o jogo e identificado pelo slug, entao rodar o mesmo
    arquivo duas vezes atualiza em vez de duplicar.
  - Plataformas sao criadas automaticamente quando ainda nao existem.
  - Capas remotas sao baixadas para o servidor (JPG, PNG ou WebP, ate 5 MB).
  - Linhas com problema entram no relatorio no final; as linhas validas do mesmo
    arquivo continuam sendo gravadas.
  - Use --dry-run para validar o arquivo sem gravar nada (nem baixar capas).

USO

    alembic upgrade head
    python -m app.import_catalog catalog_exemplo.csv --dry-run
    python -m app.import_catalog catalog_exemplo.csv
    python -m app.import_catalog jogos.csv --skip-covers
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR
from app.db.session import SessionLocal
from app.models import Game, GamePlatform, Platform

COVER_DIRECTORY = Path(BASE_DIR) / "app" / "static" / "img" / "games"
MAX_COVER_BYTES = 5 * 1024 * 1024
COVER_TIMEOUT_SECONDS = 20
USER_AGENT = "DetoNOTE-catalog-importer/1.0"

# Separadores aceitos na coluna `platforms`.
PLATFORM_SEPARATORS = re.compile(r"[;|]")
# Valores lidos como True na coluna `is_new_release`.
TRUE_VALUES = {"1", "true", "sim", "s", "yes", "y", "verdadeiro"}

DB_HINT = (
    "Banco de dados nao inicializado. Rode as migrations primeiro:\n"
    "    alembic upgrade head\n\n"
    "Detalhe: {exc}"
)


class RowError(Exception):
    """Linha invalida do CSV (reportada no relatorio final, sem abortar a carga)."""


@dataclass
class GameRow:
    """Uma linha do CSV ja validada e normalizada."""

    title: str
    slug: str
    genre: str | None
    description: str | None
    cover_url: str | None
    release_date: date | None
    developer: str | None
    publisher: str | None
    is_new_release: bool
    platforms: list[str]


@dataclass
class Result:
    """Resumo da carga exibido no final."""

    created: int = 0
    updated: int = 0
    unchanged: int = 0
    covers: int = 0
    platforms: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


# ---------------------------------------------------------------------------
# Parsing do CSV
# ---------------------------------------------------------------------------


def _slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "jogo"


def _parse_date(value: str) -> date:
    """Aceita AAAA-MM-DD (ISO) e DD/MM/AAAA."""
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if match is None:
        raise ValueError(value)
    day, month, year = (int(part) for part in match.groups())
    return date(year, month, day)


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in TRUE_VALUES


def _parse_platforms(value: str) -> list[str]:
    return [name.strip() for name in PLATFORM_SEPARATORS.split(value) if name.strip()]


def _read_rows(path: Path) -> tuple[list[str], list[dict]]:
    """Le o CSV, detecta o separador (virgula, ponto e virgula ou tab) e normaliza o cabecalho."""
    text = path.read_text(encoding="utf-8-sig")
    sample = next((line for line in text.splitlines() if line.strip()), "")
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel

    reader = csv.reader(io.StringIO(text), dialect=dialect)
    header: list[str] = []
    records: list[dict] = []
    for line_no, values in enumerate(reader, start=1):
        if not header:
            header = [name.strip().lower() for name in values]
            continue
        if not any(value.strip() for value in values):
            continue  # ignora linhas em branco
        record = {header[i]: (values[i] if i < len(values) else "") for i in range(len(header))}
        record["__line__"] = line_no
        records.append(record)
    return header, records


def _build_row(record: dict, seen_slugs: set[str]) -> GameRow:
    """Valida uma linha; levanta RowError com uma mensagem curta quando invalida."""
    title = (record.get("title") or "").strip()
    if not title:
        raise RowError("coluna 'title' vazia")

    slug = (record.get("slug") or "").strip() or _slugify(title)
    if slug in seen_slugs:
        raise RowError(f"slug repetido no arquivo: {slug}")
    seen_slugs.add(slug)

    raw_date = (record.get("release_date") or "").strip()
    release = None
    if raw_date:
        try:
            release = _parse_date(raw_date)
        except ValueError:
            raise RowError(f"data invalida: {raw_date!r} (use AAAA-MM-DD ou DD/MM/AAAA)")

    return GameRow(
        title=title,
        slug=slug,
        genre=(record.get("genre") or "").strip() or None,
        description=(record.get("description") or "").strip() or None,
        cover_url=(record.get("cover_url") or "").strip() or None,
        release_date=release,
        developer=(record.get("developer") or "").strip() or None,
        publisher=(record.get("publisher") or "").strip() or None,
        is_new_release=_parse_bool(record.get("is_new_release") or ""),
        platforms=_parse_platforms(record.get("platforms") or ""),
    )


# ---------------------------------------------------------------------------
# Capas
# ---------------------------------------------------------------------------


def _fetch_cover(url: str) -> tuple[bytes, str]:
    """Baixa a imagem e descobre a extensao pela assinatura do arquivo."""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=COVER_TIMEOUT_SECONDS) as response:
        content = response.read(MAX_COVER_BYTES + 1)
    if len(content) > MAX_COVER_BYTES:
        raise ValueError("imagem maior que 5 MB")

    if content.startswith(b"\xff\xd8\xff"):
        extension = "jpg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = "png"
    elif len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        extension = "webp"
    else:
        raise ValueError("formato nao suportado (use JPG, PNG ou WebP)")
    return content, extension


def _resolve_cover(value: str, *, download: bool) -> str:
    """Resolve a capa: baixa URL remota para o servidor ou aceita caminho local.

    Retorna o `cover_url` a gravar. Levanta ValueError em falha (a linha continua
    sem capa e o problema entra no relatorio).
    """
    value = value.strip()
    if not value.startswith(("/static/", "http://", "https://")):
        raise ValueError("cover_url deve ser uma URL http(s) ou um caminho /static/...")
    if value.startswith("/static/"):
        return value
    if not download:
        return value

    content, extension = _fetch_cover(value)
    COVER_DIRECTORY.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.{extension}"
    (COVER_DIRECTORY / filename).write_bytes(content)
    return f"/static/img/games/{filename}"


# ---------------------------------------------------------------------------
# Gravação
# ---------------------------------------------------------------------------


def _platform_index(db: Session) -> dict[str, Platform]:
    """Indice de plataformas por nome em minusculas (evita colisao com o unique)."""
    return {platform.name.lower(): platform for platform in db.scalars(select(Platform)).all()}


def _get_or_create_platform(db: Session, index: dict[str, Platform], name: str) -> Platform:
    platform = index.get(name.lower())
    if platform is None:
        platform = Platform(name=name)
        db.add(platform)
        db.flush()
        index[name.lower()] = platform
    return platform


def _sync_platforms(
    db: Session, game: Game, names: list[str], index: dict[str, Platform]
) -> int:
    """Garante que o jogo tenha as plataformas do CSV. Retorna quantas associacoes criou."""
    current = {link.platform.name.lower() for link in game.platforms}
    added = 0
    for name in names:
        if name.lower() in current:
            continue
        platform = _get_or_create_platform(db, index, name)
        game.platforms.append(GamePlatform(platform=platform))
        current.add(name.lower())
        added += 1
    if added:
        db.flush()
    return added


def _apply_fields(game: Game, row: GameRow, cover_url: str | None) -> bool:
    """Aplica os campos do CSV ao jogo. Retorna True quando algum valor mudou."""
    values: dict[str, object] = {
        "title": row.title,
        "genre": row.genre,
        "description": row.description,
        "release_date": row.release_date,
        "developer": row.developer,
        "publisher": row.publisher,
        "is_new_release": row.is_new_release,
    }
    if cover_url is not None:
        values["cover_url"] = cover_url

    changed = False
    for key, value in values.items():
        if getattr(game, key) != value:
            setattr(game, key, value)
            changed = True
    return changed


def import_catalog(
    db: Session,
    path: Path,
    *,
    dry_run: bool = False,
    download_covers: bool = True,
) -> Result:
    """Importa o CSV informado. Com `dry_run`, nao grava nem baixa nada."""
    result = Result()
    header, records = _read_rows(path)

    if "title" not in header:
        result.errors.append("cabecalho sem a coluna obrigatoria 'title'.")
        return result
    if not records:
        result.errors.append("arquivo sem linhas de dados.")
        return result

    platforms = _platform_index(db)
    seen_slugs: set[str] = set()

    with db.no_autoflush:
        for record in records:
            line = record["__line__"]
            try:
                row = _build_row(record, seen_slugs)
            except RowError as error:
                result.errors.append(f"linha {line}: {error}")
                continue

            cover_url = row.cover_url
            if cover_url is not None and cover_url.startswith(("http://", "https://")):
                try:
                    cover_url = _resolve_cover(cover_url, download=download_covers and not dry_run)
                except (ValueError, OSError) as error:
                    result.errors.append(f"linha {line}: capa ignorada ({error})")
                    cover_url = None

            game = db.scalar(select(Game).where(Game.slug == row.slug))
            is_new = game is None
            if is_new:
                game = Game(slug=row.slug, title=row.title)
                db.add(game)

            changed = _apply_fields(game, row, cover_url)
            if not is_new and not changed:
                result.unchanged += 1
                continue

            if not dry_run:
                db.flush()
                result.platforms += _sync_platforms(db, game, row.platforms, platforms)
                if cover_url is not None and cover_url != row.cover_url:
                    result.covers += 1

            if is_new:
                result.created += 1
            else:
                result.updated += 1

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print_report(result: Result, *, dry_run: bool) -> None:
    prefix = "[dry-run] " if dry_run else ""
    print(f"{prefix}Criados         : {result.created}")
    print(f"{prefix}Atualizados     : {result.updated}")
    print(f"{prefix}Sem mudancas    : {result.unchanged}")
    if not dry_run:
        print(f"{prefix}Capas baixadas  : {result.covers}")
        print(f"{prefix}Plataformas novas: {result.platforms}")
    if result.errors:
        print(f"\n{len(result.errors)} linha(s) com problema:")
        for error in result.errors:
            print(f"  - {error}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Importa jogos em massa para o catalogo (CSV).")
    parser.add_argument("csv", type=Path, help="caminho do arquivo CSV")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="valida e mostra o que mudaria, sem gravar nem baixar capas",
    )
    parser.add_argument("--skip-covers", action="store_true", help="nao baixa capas remotas")
    args = parser.parse_args(argv)

    if not args.csv.is_file():
        print(f"Arquivo nao encontrado: {args.csv}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        try:
            result = import_catalog(
                db,
                args.csv,
                dry_run=args.dry_run,
                download_covers=not args.skip_covers,
            )
            if args.dry_run:
                db.rollback()
            else:
                db.commit()
        except OperationalError as exc:
            db.rollback()
            print(DB_HINT.format(exc=exc), file=sys.stderr)
            return 1

    _print_report(result, dry_run=args.dry_run)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
