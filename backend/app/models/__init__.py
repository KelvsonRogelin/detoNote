"""Pacote de modelos ORM.

Importar tudo aqui garante que o Alembic (autogenerate) e o SQLAlchemy
conheçam todas as tabelas registradas no metadata.
"""

from app.db.base import Base
from app.models.catalog import Game, GameOffer, GamePlatform, Platform
from app.models.enums import (
    MVP_GAME_STATUSES,
    GameStatus,
    GuideStatus,
    GuideType,
    Priority,
    ReviewVisibility,
    SpoilerLevel,
)
from app.models.guide import Guide, GuideProgress, GuideSection
from app.models.library import PRIORITY_ORDER, UserGame
from app.models.review import SCORE_MAX, SCORE_MIN, Review
from app.models.user import User

__all__ = [
    "Base",
    "Game",
    "GameOffer",
    "GamePlatform",
    "GameStatus",
    "Guide",
    "GuideProgress",
    "GuideSection",
    "GuideStatus",
    "GuideType",
    "MVP_GAME_STATUSES",
    "PRIORITY_ORDER",
    "Platform",
    "Priority",
    "Review",
    "ReviewVisibility",
    "SCORE_MAX",
    "SCORE_MIN",
    "SpoilerLevel",
    "User",
    "UserGame",
]
