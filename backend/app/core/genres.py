"""Generos do catalogo: agrupa grafias equivalentes vindas de fontes diferentes.

O catalogo recebeu dados de mais de uma fonte, entao o mesmo genero aparece
gravado com e sem acento ("Simulacao" e "Simulação"), o que duplicava as opcoes
do filtro no portal e no app.
"""

import unicodedata

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Game


def genre_key(value: str | None) -> str:
    """Chave que agrupa grafias equivalentes de genero (ignora acento e caixa)."""
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.split()).lower()


def catalog_genres(db: Session) -> list[str]:
    """Generos do catalogo sem repetir grafias equivalentes, em ordem alfabetica.

    De cada grupo (mesma `genre_key`) devolve a grafia usada pela maioria dos
    jogos, que e a que o jogador reconhece.
    """
    rows = db.execute(
        select(Game.genre, func.count()).where(Game.genre.is_not(None)).group_by(Game.genre)
    ).all()
    best: dict[str, tuple[int, str]] = {}
    for genre, total in rows:
        if not genre:
            continue
        key = genre_key(genre)
        current = best.get(key)
        if current is None or total > current[0] or (total == current[0] and genre < current[1]):
            best[key] = (int(total), genre)
    return [best[key][1] for key in sorted(best)]


def genre_variants(db: Session, genre: str) -> list[str]:
    """Grafias do banco equivalentes ao genero informado (mesma `genre_key`).

    Faz o filtro por "Simulação" trazer tambem os jogos gravados como
    "Simulacao".
    """
    key = genre_key(genre)
    if not key:
        return []
    rows = db.scalars(select(Game.genre).where(Game.genre.is_not(None)).distinct()).all()
    return [row for row in rows if row and genre_key(row) == key]
