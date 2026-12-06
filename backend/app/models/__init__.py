"""Pacote de modelos ORM.

Importar tudo aqui garante que o Alembic (autogenerate) e o SQLAlchemy
conheçam todas as tabelas registradas no metadata.
"""

from app.db.base import Base
from app.models.catalog import Edition, Game, GameOffer, GamePlatform, Genre, Platform
from app.models.challenge import Challenge, ChallengeGame, ChallengeShare, PlayCheckin
from app.models.cover_automation import (
    CoverAutomationItem,
    CoverAutomationJob,
    CoverAutomationLock,
)
from app.models.enums import (
    MVP_GAME_STATUSES,
    ChallengeShareStatus,
    ChallengeStatus,
    ChallengeUnit,
    FriendshipStatus,
    GameStatus,
    GuideStatus,
    GuideType,
    NotificationType,
    Priority,
    ReviewVisibility,
    SpoilerLevel,
    SupportRequestStatus,
    SupportRequestType,
)
from app.models.friendship import Friendship
from app.models.guide import Guide, GuideProgress, GuideSection
from app.models.library import PRIORITY_ORDER, UserGame
from app.models.notification import Notification
from app.models.password_reset import PasswordResetToken
from app.models.release import AppRelease
from app.models.review import SCORE_MAX, SCORE_MIN, Review
from app.models.support import SupportRequest
from app.models.user import User

__all__ = [
    "AppRelease",
    "Base",
    "Challenge",
    "ChallengeGame",
    "ChallengeShare",
    "ChallengeShareStatus",
    "ChallengeStatus",
    "ChallengeUnit",
    "CoverAutomationItem",
    "CoverAutomationJob",
    "CoverAutomationLock",
    "Edition",
    "Friendship",
    "FriendshipStatus",
    "Game",
    "GameOffer",
    "GamePlatform",
    "GameStatus",
    "Genre",
    "Guide",
    "GuideProgress",
    "GuideSection",
    "GuideStatus",
    "GuideType",
    "MVP_GAME_STATUSES",
    "Notification",
    "NotificationType",
    "PRIORITY_ORDER",
    "Platform",
    "PasswordResetToken",
    "PlayCheckin",
    "Priority",
    "Review",
    "ReviewVisibility",
    "SCORE_MAX",
    "SCORE_MIN",
    "SpoilerLevel",
    "SupportRequest",
    "SupportRequestStatus",
    "SupportRequestType",
    "User",
    "UserGame",
]
