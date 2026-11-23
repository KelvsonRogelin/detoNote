"""Sessao do jogador no portal via cookie assinado (itsdangerous).

O portal usa um cookie httpOnly proprio, separado do backoffice (`gamehub_admin`)
e do JWT usado pelo app mobile. Assim o mesmo usuario pode estar logado nos dois
lugares, mas as sessoes nao se misturam.
"""

from itsdangerous import BadSignature, URLSafeSerializer

from app.core.config import settings

_serializer = URLSafeSerializer(settings.session_secret, salt="gamehub-player-session")


def create_player_cookie(user_id: int) -> str:
    return _serializer.dumps({"uid": user_id})


def read_player_cookie(token: str | None) -> int | None:
    if not token:
        return None
    try:
        data = _serializer.loads(token)
        return int(data["uid"])
    except (BadSignature, KeyError, TypeError, ValueError):
        return None
