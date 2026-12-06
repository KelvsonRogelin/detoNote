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
# Suporte
# ---------------------------------------------------------------------------


class SupportRequestType(str, Enum):
    """Tipo de solicitacao aberta pelo jogador no app ou no portal."""

    BUG = "bug"
    GAME_REQUEST = "game_request"
    QUESTION = "question"

    @property
    def label(self) -> str:
        return _SUPPORT_TYPE_LABELS[self]


class SupportRequestStatus(str, Enum):
    """Etapa de triagem de um chamado de suporte (gerenciada no backoffice)."""

    OPEN = "open"
    IN_REVIEW = "in_review"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"

    @property
    def label(self) -> str:
        return _SUPPORT_STATUS_LABELS[self]


# ---------------------------------------------------------------------------
# Desafios (metas de jogos zerados em um periodo)
# ---------------------------------------------------------------------------


class ChallengeStatus(str, Enum):
    """Situacao de um desafio. `failed`/`completed` sao avaliados pelo periodo."""

    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        return _CHALLENGE_STATUS_LABELS[self]


class ChallengeUnit(str, Enum):
    """Unidade de tempo do desafio (ex.: 4 jogos em 1 mes)."""

    DAYS = "days"
    WEEKS = "weeks"
    MONTHS = "months"
    YEARS = "years"

    @property
    def label(self) -> str:
        return _CHALLENGE_UNIT_LABELS[self]

    @property
    def singular(self) -> str:
        """Rotulo no singular (ex.: 'mês'), usado quando o valor e 1."""
        return _CHALLENGE_UNIT_SINGULAR[self]


class ChallengeShareStatus(str, Enum):
    """Situacao de um convite para um desafio compartilhado.

    O desafio continua do dono; cada convite (`ChallengeShare`) e ``PENDING``
    ate o amigo aceitar (``ACCEPTED``) ou recusar (``DECLINED``). Aceito, o
    amigo passa a acompanhar o desafio com o proprio progresso.
    """

    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"

    @property
    def label(self) -> str:
        return _CHALLENGE_SHARE_STATUS_LABELS[self]


# ---------------------------------------------------------------------------
# Amizade
# ---------------------------------------------------------------------------


class FriendshipStatus(str, Enum):
    """Situacao de um pedido de amizade.

    Um pedido nasce ``PENDING`` e so vira ``ACCEPTED`` com a resposta do
    destinatario; ``REJECTED`` encerra o pedido sem criar amizade.
    """

    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"

    @property
    def label(self) -> str:
        return _FRIENDSHIP_STATUS_LABELS[self]


# ---------------------------------------------------------------------------
# Notificacoes (sino no portal e no app)
# ---------------------------------------------------------------------------


class NotificationType(str, Enum):
    """Motivo de uma notificacao exibida no sino."""

    FRIEND_REQUEST = "friend_request"
    FRIEND_ACCEPTED = "friend_accepted"
    CHALLENGE_INVITE = "challenge_invite"
    CHALLENGE_ACCEPTED = "challenge_accepted"
    SUPPORT_RESOLVED = "support_resolved"
    WISHLIST_RELEASED = "wishlist_released"

    @property
    def label(self) -> str:
        return _NOTIFICATION_TYPE_LABELS[self]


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

_SUPPORT_TYPE_LABELS = {
    SupportRequestType.BUG: "Relatar bug",
    SupportRequestType.GAME_REQUEST: "Inclusão de jogo",
    SupportRequestType.QUESTION: "Dúvidas ou sugestões",
}

_SUPPORT_STATUS_LABELS = {
    SupportRequestStatus.OPEN: "Aberto",
    SupportRequestStatus.IN_REVIEW: "Em análise",
    SupportRequestStatus.IN_PROGRESS: "Em andamento",
    SupportRequestStatus.RESOLVED: "Resolvido",
    SupportRequestStatus.CLOSED: "Fechado",
}

_CHALLENGE_STATUS_LABELS = {
    ChallengeStatus.ACTIVE: "Em andamento",
    ChallengeStatus.COMPLETED: "Concluído",
    ChallengeStatus.FAILED: "Não cumprido",
    ChallengeStatus.CANCELLED: "Cancelado",
}

_CHALLENGE_UNIT_LABELS = {
    ChallengeUnit.DAYS: "dias",
    ChallengeUnit.WEEKS: "semanas",
    ChallengeUnit.MONTHS: "meses",
    ChallengeUnit.YEARS: "anos",
}

_CHALLENGE_UNIT_SINGULAR = {
    ChallengeUnit.DAYS: "dia",
    ChallengeUnit.WEEKS: "semana",
    ChallengeUnit.MONTHS: "mês",
    ChallengeUnit.YEARS: "ano",
}

_CHALLENGE_SHARE_STATUS_LABELS = {
    ChallengeShareStatus.PENDING: "Convite pendente",
    ChallengeShareStatus.ACCEPTED: "Participando",
    ChallengeShareStatus.DECLINED: "Recusado",
}

_FRIENDSHIP_STATUS_LABELS = {
    FriendshipStatus.PENDING: "Pendente",
    FriendshipStatus.ACCEPTED: "Aceito",
    FriendshipStatus.REJECTED: "Recusado",
}

_NOTIFICATION_TYPE_LABELS = {
    NotificationType.FRIEND_REQUEST: "Pedido de amizade",
    NotificationType.FRIEND_ACCEPTED: "Amizade aceita",
    NotificationType.CHALLENGE_INVITE: "Convite de desafio",
    NotificationType.CHALLENGE_ACCEPTED: "Desafio aceito",
    NotificationType.SUPPORT_RESOLVED: "Chamado resolvido",
    NotificationType.WISHLIST_RELEASED: "Jogo lançado",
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
