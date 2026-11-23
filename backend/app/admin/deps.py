"""Dependencias do backoffice."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.admin.session import read_session_cookie
from app.core.config import settings
from app.db.session import get_db
from app.models import User


class AdminAuthRequired(Exception):
    """Sinaliza que o backoffice deve redirecionar para /admin/login."""


def get_current_admin(request: Request, db: Annotated[Session, Depends(get_db)]) -> User:
    user_id = read_session_cookie(request.cookies.get(settings.session_cookie_name))
    if user_id is None:
        raise AdminAuthRequired

    user = db.get(User, user_id)
    if user is None or not user.is_admin:
        raise AdminAuthRequired
    return user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]
