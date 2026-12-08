"""Correspondencia conservadora entre o catalogo e os jogos da SteamGridDB."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from datetime import date
from typing import Any

AUTO_FUZZY_MIN_SCORE = 0.94
AUTO_MIN_MARGIN = 0.08
MAX_MANUAL_CANDIDATES = 5
MAX_DECORATION_PREFIX_TOKENS = 4
MIN_DECORATION_PREFIX_SCORE = 0.95
MAX_GRID_CHOICES = 5
MAX_RELAXED_GRID_CHOICES = 12
MIN_COVER_WIDTH = 300
MIN_COVER_HEIGHT = 450
MIN_COVER_ASPECT = 0.55
MAX_COVER_ASPECT = 0.82


def normalize_game_title(value: str) -> str:
    """Ignora caixa, acentos, pontuacao e espacos repetidos."""
    normalized = unicodedata.normalize("NFKD", value.casefold())
    ascii_text = "".join(char for char in normalized if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", ascii_text).split())


def _decoration_prefix_score(target: str, candidate: str) -> float:
    """Pontua titulos da SteamGridDB que apenas antecedem o titulo do catalogo.

    Casos como "Sid Meier's Civilization VII" para "Civilization VII" perdem
    pontuacao no ratio bruto por causa do prefixo decorativo (autor, artigo,
    marca). Quando as palavras finais do titulo da SteamGridDB coincidem
    exatamente com o titulo do catalogo e o excedente e apenas um prefixo curto,
    a pontuacao sobe. Sequencias/DLCs (excedente no fim) nao recebem bonus.
    """
    target_tokens = target.split()
    candidate_tokens = candidate.split()
    if not target_tokens or len(candidate_tokens) <= len(target_tokens):
        return 0.0
    if candidate_tokens[-len(target_tokens):] != target_tokens:
        return 0.0
    extra = len(candidate_tokens) - len(target_tokens)
    if extra > MAX_DECORATION_PREFIX_TOKENS:
        return 0.0
    return max(MIN_DECORATION_PREFIX_SCORE, 1.0 - 0.01 * extra)


def _candidate_year(candidate: dict[str, Any]) -> int | None:
    value = candidate.get("year") or candidate.get("release_year") or candidate.get("release_date")
    if isinstance(value, int) and 1900 <= value <= 2200:
        return value
    if isinstance(value, str):
        match = re.search(r"\b(19\d{2}|20\d{2}|21\d{2}|2200)\b", value)
        if match:
            return int(match.group(1))
    return None


def _candidate_platforms(candidate: dict[str, Any]) -> set[str]:
    raw = candidate.get("platforms") or candidate.get("platform")
    if isinstance(raw, str):
        values = [raw]
    elif isinstance(raw, list):
        values = [
            str(value.get("name", "")) if isinstance(value, dict) else str(value)
            for value in raw
        ]
    else:
        values = []
    return {normalize_game_title(value) for value in values if value.strip()}


@dataclass(frozen=True)
class MatchDecision:
    status: str
    selected: dict[str, Any] | None
    candidates: list[dict[str, Any]]
    reason: str


def evaluate_game_match(
    title: str,
    candidates: list[dict[str, Any]],
    *,
    release_date: date | None = None,
    platforms: list[str] | None = None,
) -> MatchDecision:
    """Marca correspondencia exata/alta confianca ou envia ambiguidades a revisao."""
    target = normalize_game_title(title)
    if not target:
        return MatchDecision("not_found", None, [], "Título vazio no catálogo.")

    local_platforms = {
        normalize_game_title(platform) for platform in (platforms or []) if platform.strip()
    }
    ranked: list[dict[str, Any]] = []
    for candidate in candidates:
        candidate_id = candidate.get("id")
        candidate_title = candidate.get("name")
        if not isinstance(candidate_id, int) or not isinstance(candidate_title, str):
            continue
        normalized_candidate = normalize_game_title(candidate_title)
        if not normalized_candidate:
            continue

        base_score = SequenceMatcher(None, target, normalized_candidate).ratio()
        decoration_score = _decoration_prefix_score(target, normalized_candidate)
        score = max(base_score, decoration_score)
        conflicts: list[str] = []
        evidence: list[str] = []

        local_year = release_date.year if release_date else None
        remote_year = _candidate_year(candidate)
        if local_year is not None and remote_year is not None:
            if local_year == remote_year:
                score += 0.04
                evidence.append(f"ano {local_year}")
            else:
                score -= 0.15
                conflicts.append(f"ano diferente ({remote_year})")

        remote_platforms = _candidate_platforms(candidate)
        if local_platforms and remote_platforms:
            if local_platforms & remote_platforms:
                score += 0.03
                evidence.append("plataforma compativel")
            else:
                score -= 0.15
                conflicts.append("plataforma diferente")

        ranked.append(
            {
                "id": candidate_id,
                "name": candidate_title,
                "score": round(min(1.0, max(0.0, score)), 4),
                "exact": normalized_candidate == target,
                "conflicts": conflicts,
                "evidence": evidence,
            }
        )

    ranked.sort(key=lambda item: (-item["score"], item["name"].casefold(), item["id"]))
    if not ranked:
        return MatchDecision("not_found", None, [], "A SteamGridDB não encontrou um jogo compatível.")

    top = ranked[0]
    next_score = ranked[1]["score"] if len(ranked) > 1 else 0.0
    margin = top["score"] - next_score
    top_has_conflict = bool(top["conflicts"])
    is_high_confidence = (
        top["score"] >= AUTO_FUZZY_MIN_SCORE and margin >= AUTO_MIN_MARGIN
    )
    # Título idêntico após normalização é decisivo: em franquias com títulos
    # parecidos (ex.: "Final Fantasy VI" x "Final Fantasy VII") o match exato
    # tem margem pequena e antes ia indevidamente para revisão manual.
    exact_matches = [entry for entry in ranked if entry["exact"]]

    selected: dict[str, Any] | None = None
    if len(exact_matches) == 1 and not exact_matches[0]["conflicts"]:
        selected = exact_matches[0]
        status = "exact"
        reason = "Título correspondente após normalização."
    elif not top_has_conflict and is_high_confidence:
        selected = top
        status = "high_confidence"
        reason = "Correspondência aproximada com alta confiança."
    else:
        status = "review"
        if top_has_conflict:
            reason = "Ano ou plataforma diverge; revisão manual necessária."
        elif margin < AUTO_MIN_MARGIN:
            reason = "Há resultados próximos; revisão manual necessária."
        elif top["score"] < AUTO_FUZZY_MIN_SCORE:
            reason = "Confiança insuficiente para associação automática."
        else:
            reason = "Revisão manual necessária."

    return MatchDecision(
        status,
        selected,
        ranked[:MAX_MANUAL_CANDIDATES],
        reason,
    )


def _recommended_sort_key(width: int, height: int) -> tuple[float, float, int] | None:
    """Prioridade de capa vertical adequada ao catalogo; None quando fora do padrao."""
    if width < MIN_COVER_WIDTH or height < MIN_COVER_HEIGHT or width >= height:
        return None
    aspect = width / height
    if not MIN_COVER_ASPECT <= aspect <= MAX_COVER_ASPECT:
        return None
    return (
        0.0 if (width, height) == (600, 900) else 1.0,
        abs(aspect - (2 / 3)),
        -width * height,
    )


def rank_vertical_grids(
    grids: list[dict[str, Any]],
    *,
    strict: bool = True,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Ordena capas do catalogo.

    Com ``strict`` (padrao) devolve apenas capas verticais adequadas, como exige a
    associacao automatica. No modo relaxado, usado na revisao manual, inclui tambem
    imagens fora do padrao 600x900, sempre depois das recomendadas e marcadas com
    ``recommended: False``.
    """
    recommended: list[tuple[tuple[float, float, int], dict[str, Any]]] = []
    others: list[tuple[tuple[float, int, int], dict[str, Any]]] = []
    for grid in grids:
        grid_id = grid.get("id")
        url = grid.get("url")
        width = grid.get("width")
        height = grid.get("height")
        try:
            width = int(width)
            height = int(height)
            grid_id = int(grid_id)
        except (TypeError, ValueError):
            continue
        if (
            grid_id <= 0
            or not isinstance(url, str)
            or not url.startswith("https://")
            or width <= 0
            or height <= 0
        ):
            continue

        ranked_grid = {
            "id": grid_id,
            "url": url,
            "thumb": grid.get("thumb") if isinstance(grid.get("thumb"), str) else url,
            "width": width,
            "height": height,
            "score": grid.get("score"),
        }
        sort_key = _recommended_sort_key(width, height)
        if sort_key is not None:
            recommended.append((sort_key, {**ranked_grid, "recommended": True}))
        elif not strict:
            others.append(
                (
                    (0.0 if width < height else 1.0, -width * height, grid_id),
                    {**ranked_grid, "recommended": False},
                )
            )

    recommended.sort(key=lambda item: item[0])
    others.sort(key=lambda item: item[0])
    ordered = [grid for _, grid in recommended] + [grid for _, grid in others]
    cap = limit if limit is not None else (
        MAX_GRID_CHOICES if strict else MAX_RELAXED_GRID_CHOICES
    )
    return ordered[:cap]
