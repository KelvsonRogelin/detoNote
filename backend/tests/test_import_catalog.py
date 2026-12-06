"""Testes do importador de catalogo em massa (app/import_catalog.py).

Contrato verificado:
- cria jogos e plataformas a partir do CSV, com slug gerado quando ausente;
- e idempotente (rodar duas vezes nao duplica) e atualiza jogos ja existentes;
- aceita separador ponto e virgula e datas DD/MM/AAAA;
- linhas invalidas entram no relatorio sem abortar as linhas validas;
- --dry-run nao grava nada no banco;
- capas remotas sao baixadas para o servidor com nome local.
"""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.import_catalog as importer
from app.import_catalog import import_catalog
from app.models import Game, Platform

HEADER = (
    "title,slug,genre,description,cover_url,release_date,developer,publisher,"
    "is_new_release,platforms"
)


def _write(tmp_path: Path, *rows: str, header: str = HEADER) -> Path:
    path = tmp_path / "jogos.csv"
    path.write_text("\n".join([header, *rows]), encoding="utf-8")
    return path


def _games(db: Session) -> list[Game]:
    return list(db.scalars(select(Game).order_by(Game.slug)).all())


def _platforms(db: Session) -> list[Platform]:
    return list(db.scalars(select(Platform).order_by(Platform.name)).all())


def _jpeg_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (60, 90), color=(30, 80, 120)).save(buffer, format="JPEG")
    return buffer.getvalue()


class _FakeResponse:
    """Substitui a resposta de urllib nos testes de download de capa."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self, size: int = -1) -> bytes:
        return self._data

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


# ---------------------------------------------------------------------------
# Criacao e plataformas
# ---------------------------------------------------------------------------


def test_import_creates_game_with_platforms(db_session: Session, tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "Hollow Knight,hollow-knight,Metroidvania,Um metroidvania.,,2017-02-24,"
        "Team Cherry,Team Cherry,nao,PC; Nintendo Switch",
    )

    result = import_catalog(db_session, path)

    assert result.created == 1
    assert result.unchanged == 0
    assert result.errors == []
    assert result.platforms == 2

    game = db_session.scalar(select(Game).where(Game.slug == "hollow-knight"))
    assert game is not None
    assert game.title == "Hollow Knight"
    assert game.genre == "Metroidvania"
    assert game.description == "Um metroidvania."
    assert game.release_date == date(2017, 2, 24)
    assert game.developer == "Team Cherry"
    assert game.is_new_release is False
    assert {link.platform.name for link in game.platforms} == {"PC", "Nintendo Switch"}


def test_import_generates_slug_from_title(db_session: Session, tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "Ori and the Blind Forest,,,Aventura metroidvania.,,,Moon Studios,,,PC",
    )

    result = import_catalog(db_session, path)

    assert result.created == 1
    game = db_session.scalar(select(Game))
    assert game is not None
    assert game.slug == "ori-and-the-blind-forest"
    assert game.genre is None
    assert game.publisher is None


def test_import_reuses_platform_across_games(db_session: Session, tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "Jogo A,a,Acao,,,,,,,PC",
        "Jogo B,b,Acao,,,,,,,PC",
    )

    result = import_catalog(db_session, path)

    assert result.created == 2
    assert result.platforms == 2  # uma associacao por jogo
    assert len(_platforms(db_session)) == 1


# ---------------------------------------------------------------------------
# Idempotencia e atualizacao
# ---------------------------------------------------------------------------


def test_import_is_idempotent(db_session: Session, tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "Celeste,celeste,Plataforma,,,2018-01-25,Maddy Makes Games,Maddy Makes Games,nao,PC",
    )

    first = import_catalog(db_session, path)
    second = import_catalog(db_session, path)

    assert first.created == 1
    assert second.created == 0
    assert second.updated == 0
    assert second.unchanged == 1
    assert len(_games(db_session)) == 1
    assert len(_platforms(db_session)) == 1


def test_import_updates_existing_game(db_session: Session, tmp_path: Path) -> None:
    db_session.add(Game(title="Celeste", slug="celeste", genre="Genero antigo"))
    db_session.commit()

    path = _write(tmp_path, "Celeste,celeste,Plataforma,,,2018-01-25,,,nao,PC")
    result = import_catalog(db_session, path)

    assert result.created == 0
    assert result.updated == 1
    game = db_session.scalar(select(Game).where(Game.slug == "celeste"))
    assert game is not None
    assert game.genre == "Plataforma"
    assert game.release_date == date(2018, 1, 25)


# ---------------------------------------------------------------------------
# Validacao
# ---------------------------------------------------------------------------


def test_import_reports_invalid_rows_but_keeps_valid_ones(db_session: Session, tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        ",sem-titulo,,,,,,,,",  # linha 2: sem title
        "Jogo Bom,,Acao,,,,,,,PC",  # linha 3: valida
        "Jogo Data Ruim,,Acao,,,31/13/2020,,,,PC",  # linha 4: data invalida
        "Jogo Bom,jogo-bom,Acao,,,,,,,PC",  # linha 5: slug repetido
    )

    result = import_catalog(db_session, path)

    assert result.created == 1
    assert len(result.errors) == 3
    assert "title" in result.errors[0]
    assert "data invalida" in result.errors[1]
    assert "slug repetido" in result.errors[2]
    assert len(_games(db_session)) == 1
    assert db_session.scalar(select(Game).where(Game.slug == "jogo-bom")) is not None


def test_import_rejects_header_without_title(db_session: Session, tmp_path: Path) -> None:
    path = _write(tmp_path, "Jogo,jogo,Acao", header="nome,slug,genre")

    result = import_catalog(db_session, path)

    assert result.created == 0
    assert result.errors and "title" in result.errors[0]
    assert _games(db_session) == []


def test_import_accepts_semicolon_and_brazilian_date(db_session: Session, tmp_path: Path) -> None:
    header = "title;slug;genre;description;cover_url;release_date;developer;publisher;is_new_release;platforms"
    path = _write(tmp_path, "Celeste;celeste;Plataforma;;;25/01/2018;;;nao;PC", header=header)

    result = import_catalog(db_session, path)

    assert result.created == 1
    game = db_session.scalar(select(Game).where(Game.slug == "celeste"))
    assert game is not None
    assert game.release_date == date(2018, 1, 25)


# ---------------------------------------------------------------------------
# Dry-run e capas
# ---------------------------------------------------------------------------


def test_dry_run_writes_nothing(db_session: Session, tmp_path: Path) -> None:
    path = _write(tmp_path, "Hades,hades,Roguelike,,,,Supergiant Games,Supergiant Games,nao,PC")

    result = import_catalog(db_session, path, dry_run=True)

    assert result.created == 1
    assert result.errors == []
    assert _games(db_session) == []
    assert _platforms(db_session) == []


def test_import_downloads_remote_cover(
    db_session: Session, tmp_path: Path, monkeypatch
) -> None:
    jpg = _jpeg_bytes()
    monkeypatch.setattr(importer, "urlopen", lambda request, timeout: _FakeResponse(jpg))
    covers = tmp_path / "covers"
    monkeypatch.setattr(importer, "COVER_DIRECTORY", covers)

    path = _write(
        tmp_path,
        "Hollow Knight,hollow-knight,,,https://example.com/hk.jpg,,,,nao,PC",
    )
    result = import_catalog(db_session, path)

    assert result.created == 1
    assert result.covers == 1
    game = db_session.scalar(select(Game).where(Game.slug == "hollow-knight"))
    assert game is not None
    assert game.cover_url is not None
    assert game.cover_url.startswith("/static/img/games/")
    assert game.cover_url.endswith(".jpg")
    assert len(list(covers.iterdir())) == 1


def test_import_keeps_remote_cover_when_download_disabled(
    db_session: Session, tmp_path: Path
) -> None:
    url = "https://example.com/hk.jpg"
    path = _write(
        tmp_path,
        f"Hollow Knight,hollow-knight,,,{url},,,,nao,PC",
    )

    result = import_catalog(db_session, path, download_covers=False)

    assert result.covers == 0
    game = db_session.scalar(select(Game).where(Game.slug == "hollow-knight"))
    assert game is not None
    assert game.cover_url == url
