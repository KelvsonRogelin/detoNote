"""Agregador da API v1."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    catalog,
    challenges,
    donations,
    friends,
    guides,
    health,
    library,
    notifications,
    support,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(catalog.router)
api_router.include_router(guides.router)
api_router.include_router(library.router)
api_router.include_router(challenges.router)
api_router.include_router(challenges.checkins_router)
api_router.include_router(friends.router)
api_router.include_router(notifications.router)
api_router.include_router(support.router)
api_router.include_router(donations.router)
