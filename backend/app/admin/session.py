"""Sessao do backoffice via cookie assinado (itsdangerous).

O backoffice e uma aplicacao web separada da API mobile: ele usa cookie de
sessao httpOnly, enquanto o app mobile usa JWT no header Authorization.
"""

from itsdangerous import BadSignature, URLSafeSerializer

from app.core.config import settings

_serializer = URLSafeSerializer(settings.session_secret, salt="gamehub-admin-session")


def create_session_cookie(user_id: int) -> str:
    return _serializer.dumps({"uid": user_id})


def read_session_cookie(token: str | None) -> int | None:
    if not token:
        return None
    try:
        data = _serializer.loads(token)
        return int(data["uid"])
    except (BadSignature, KeyError, TypeError, ValueError):
        return None
