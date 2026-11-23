"""Enumeracoes de dominio do DetoNOTE.

Todas as colunas de enum usam `native_enum=False` (VARCHAR + CHECK) para
funcionar igual em SQLite (dev) e PostgreSQL (producao).
"""

from enum import Enum

from sqlalchemy import Enum as SAEnum

# ---------------------------------------------------------------------------
# Biblioteca pessoal
# ---------------------------------------------------------------------------


class GameStatus(str, Enum):
    """Status principal de um jogo na biblioteca do usuario.

    Regra de negocio: um jogo NAO pode ocupar dois status principais ao mesmo tempo.
    MVP usa quatro status (want_to_play, playing, paused, completed); backlog e
    dropped ja existem no modelo para evitar migracao de dados depois.
    """

    WANT_TO_PLAY = "want_to_play"
    BACKLOG = "backlog"
    PLAYING = "playing"
    PAUSED = "paused"
    COMPLETED = "completed"
    DROPPED = "dropped"

    @property
    def label(self) -> str:
        return _STATUS_LABELS[self]


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @property
    def label(self) -> str:
        return _PRIORITY_LABELS[self]


# ---------------------------------------------------------------------------
# Avaliacoes
# ---------------------------------------------------------------------------


class ReviewVisibility(str, Enum):
    PRIVATE = "private"
    PUBLIC = "public"

    @property
    def label(self) -> str:
        return _VISIBILITY_LABELS[self]


# ---------------------------------------------------------------------------
# Guias / detonados
# ---------------------------------------------------------------------------


class GuideType(str, Enum):
    WALKTHROUGH = "walkthrough"
    MISSION = "mission"
    BOSS = "boss"
    COLLECTIBLES = "collectibles"
    SYSTEM = "system"
    MAP = "map"
    TIPS = "tips"

    @property
    def label(self) -> str:
        return _GUIDE_TYPE_LABELS[self]


class SpoilerLevel(str, Enum):
    NONE = "none"
    LIGHT = "light"
    FULL = "full"

    @property
    def label(self) -> str:
        return _SPOILER_LABELS[self]


class GuideStatus(str, Enum):
    DRAFT = "draft"
    REVIEW = "review"
    PUBLISHED = "published"
    ARCHIVED = "archived"

    @property
    def label(self) -> str:
        return _GUIDE_STATUS_LABELS[self]


# ---------------------------------------------------------------------------
# Rotulos em portugues (usados pela API, templates e app)
# ---------------------------------------------------------------------------

_STATUS_LABELS = {
    GameStatus.WANT_TO_PLAY: "Quero jogar",
    GameStatus.BACKLOG: "Na fila",
    GameStatus.PLAYING: "Jogando",
    GameStatus.PAUSED: "Pausado",
    GameStatus.COMPLETED: "Concluído",
    GameStatus.DROPPED: "Abandonado",
}

_PRIORITY_LABELS = {
    Priority.LOW: "Baixa",
    Priority.MEDIUM: "Média",
    Priority.HIGH: "Alta",
}

_VISIBILITY_LABELS = {
    ReviewVisibility.PRIVATE: "Privada",
    ReviewVisibility.PUBLIC: "Pública",
}

_GUIDE_TYPE_LABELS = {
    GuideType.WALKTHROUGH: "Detonado completo",
    GuideType.MISSION: "Guia de missão",
    GuideType.BOSS: "Guia de chefe",
    GuideType.COLLECTIBLES: "Guia de colecionáveis",
    GuideType.SYSTEM: "Guia de sistemas",
    GuideType.MAP: "Mapa",
    GuideType.TIPS: "Dicas rápidas",
}

_SPOILER_LABELS = {
    SpoilerLevel.NONE: "Sem spoilers",
    SpoilerLevel.LIGHT: "Spoilers leves",
    SpoilerLevel.FULL: "Spoilers completos",
}

_GUIDE_STATUS_LABELS = {
    GuideStatus.DRAFT: "Rascunho",
    GuideStatus.REVIEW: "Em revisão",
    GuideStatus.PUBLISHED: "Publicado",
    GuideStatus.ARCHIVED: "Arquivado",
}

# Status disponiveis no MVP (os demais ficam no modelo, fora da interface por ora).
MVP_GAME_STATUSES: tuple[GameStatus, ...] = (
    GameStatus.WANT_TO_PLAY,
    GameStatus.PLAYING,
    GameStatus.PAUSED,
    GameStatus.COMPLETED,
)


def enum_column(enum_cls: type[Enum]) -> SAEnum:
    """Coluna de enum portavel entre SQLite e PostgreSQL."""
    return SAEnum(
        enum_cls,
        native_enum=False,
        length=32,
        validate_strings=True,
        values_callable=lambda cls: [member.value for member in cls],
    )
