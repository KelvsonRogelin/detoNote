"""Schemas Pydantic da API."""

from app.schemas.catalog import GamePage, GamePlatformRead, GameRead, OfferRead, PlatformRead
from app.schemas.guide import GuideRead, GuideSectionRead, GuideSummaryRead
from app.schemas.library import LibraryEntryCreate, LibraryEntryRead, LibraryEntryUpdate
from app.schemas.user import (
    PasswordChange,
    Token,
    TokenWithUser,
    UserCreate,
    UserLogin,
    UserRead,
)

__all__ = [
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
    "PlatformRead",
    "Token",
    "TokenWithUser",
    "UserCreate",
    "UserLogin",
    "UserRead",
]
