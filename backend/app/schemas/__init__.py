"""Schemas Pydantic da API."""

from app.schemas.catalog import GamePage, GamePlatformRead, GameRead, OfferRead, PlatformRead
from app.schemas.challenge import (
    ChallengeCreate,
    ChallengeRead,
    ChallengeUpdate,
    CheckinRead,
)
from app.schemas.guide import GuideRead, GuideSectionRead, GuideSummaryRead
from app.schemas.library import LibraryEntryCreate, LibraryEntryRead, LibraryEntryUpdate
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
)

__all__ = [
    "ChallengeCreate",
    "ChallengeRead",
    "ChallengeUpdate",
    "CheckinRead",
    "GamePage",
    "GamePlatformRead",
    "GameRead",
    "GuideRead",
    "GuideSectionRead",
    "GuideSummaryRead",
    "LibraryEntryCreate",
    "LibraryEntryRead",
    "LibraryEntryUpdate",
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
]
