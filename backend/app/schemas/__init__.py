"""Schemas Pydantic da API."""

from app.schemas.catalog import GamePage, GamePlatformRead, GameRead, OfferRead, PlatformRead
from app.schemas.challenge import (
    ChallengeCreate,
    ChallengeInviteRead,
    ChallengeParticipantRead,
    ChallengeRead,
    ChallengeShareCreate,
    ChallengeShareRead,
    ChallengeUpdate,
    CheckinRead,
)
from app.schemas.friend import FriendRead, FriendRequestCreate, FriendRequestRead
from app.schemas.guide import GuideRead, GuideSectionRead, GuideSummaryRead
from app.schemas.library import (
    FriendLibraryEntryRead,
    LibraryEntryCreate,
    LibraryEntryRead,
    LibraryEntryUpdate,
)
from app.schemas.notification import NotificationFeed, NotificationRead
from app.schemas.support import SupportRequestRead, SupportRequestUpdate
from app.schemas.user import (
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetRequestResult,
    Token,
    TokenWithUser,
    UserCreate,
    UserLogin,
    UserRead,
    UsernameAvailability,
    UsernameSet,
)

__all__ = [
    "ChallengeCreate",
    "ChallengeInviteRead",
    "ChallengeParticipantRead",
    "ChallengeRead",
    "ChallengeShareCreate",
    "ChallengeShareRead",
    "ChallengeUpdate",
    "CheckinRead",
    "FriendLibraryEntryRead",
    "FriendRead",
    "FriendRequestCreate",
    "FriendRequestRead",
    "GamePage",
    "GamePlatformRead",
    "GameRead",
    "GuideRead",
    "GuideSectionRead",
    "GuideSummaryRead",
    "LibraryEntryCreate",
    "LibraryEntryRead",
    "LibraryEntryUpdate",
    "NotificationFeed",
    "NotificationRead",
    "OfferRead",
    "PasswordChange",
    "PasswordResetConfirm",
    "PasswordResetRequest",
    "PasswordResetRequestResult",
    "PlatformRead",
    "SupportRequestRead",
    "SupportRequestUpdate",
    "Token",
    "TokenWithUser",
    "UserCreate",
    "UserLogin",
    "UserRead",
    "UsernameAvailability",
    "UsernameSet",
]
