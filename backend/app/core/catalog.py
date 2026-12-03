"""Regras do catalogo compartilhadas entre backoffice, portal e API do app.

A tag de "Lancamento" e derivada da data: um jogo recem-lancado continua sendo
um lancamento por `NEW_RELEASE_DAYS` dias e depois disso a tag some sozinha.
"""

from datetime import date, timedelta

# Dias em que um jogo lancado ainda recebe a tag "Lancamento".
NEW_RELEASE_DAYS = 30


def new_release_range(today: date | None = None) -> tuple[date, date]:
    """Janela [inicio, fim] em que um jogo lancado ainda conta como novo."""
    today = today or date.today()
    return today - timedelta(days=NEW_RELEASE_DAYS), today


def is_new_release(release_date: date | None, *, today: date | None = None) -> bool:
    """True quando o jogo foi lancado dentro da janela de lancamento recente."""
    if release_date is None:
        return False
    start, end = new_release_range(today)
    return start <= release_date <= end
