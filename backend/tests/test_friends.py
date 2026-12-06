"""Testes do recurso de Amigos + sino de Notificações (API e portal).

Contrato verificado:
- API: enviar pedido por username, listar pedidos/amigos, aceitar/recusar, remover;
- amizade confirmada dá acesso à biblioteca do outro (status + progresso, sem a
  nota privada) e nega acesso a quem não é amigo;
- sino: feed com não lidas, marcar uma / todas como lidas e aviso de jogo da
  lista de desejos que foi lançado;
- portal: páginas /amigos e /amigos/{id} e parcial do sino em /notificacoes/feed.
"""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Friendship,
    FriendshipStatus,
    Game,
    GameStatus,
    Notification,
    NotificationType,
    User,
    UserGame,
)

PASSWORD = "senha12345"


def _add_user(
    db: Session,
    *,
    name: str = "Ana Jogadora",
    email: str = "ana@example.com",
    username: str | None = None,
    password: str = PASSWORD,
) -> User:
    user = User(
        name=name,
        username=email.split("@")[0] if username is None else username,
        email=email,
        password_hash=hash_password(password),
        onboarding_seen_at=datetime.now(UTC),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _api_login(client: TestClient, *, email: str = "ana@example.com") -> dict[str, str]:
    token = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, *, email: str = "ana@example.com"):
    return client.post(
        "/entrar", data={"email": email, "password": PASSWORD}, follow_redirects=False
    )


def _add_game(db: Session, *, title: str = "Celeste", slug: str = "celeste") -> Game:
    game = Game(title=title, slug=slug)
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def _ask_friendship(db: Session, requester: User, addressee: User, *, status) -> Friendship:
    item = Friendship(requester_id=requester.id, addressee_id=addressee.id, status=status)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


# ---------------------------------------------------------------------------
# API: pedidos de amizade
# ---------------------------------------------------------------------------


def test_api_friends_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/friends").status_code == 401
    assert client.get("/api/v1/notifications").status_code == 401


def test_api_send_request_creates_friendship_and_notification(
    client: TestClient, db_session: Session
) -> None:
    ana = _add_user(db_session, email="ana@example.com", name="Ana")
    bruno = _add_user(db_session, email="bruno@example.com", name="Bruno")
    headers = _api_login(client, email="ana@example.com")

    response = client.post(
        "/api/v1/friends/requests", json={"username": "bruno"}, headers=headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert body["direction"] == "outgoing"
    assert body["user"]["name"] == "Bruno"

    friendship = db_session.scalar(select(Friendship))
    assert friendship is not None
    assert friendship.requester_id == ana.id
    assert friendship.addressee_id == bruno.id

    notification = db_session.scalar(
        select(Notification).where(Notification.type == NotificationType.FRIEND_REQUEST)
    )
    assert notification is not None
    assert notification.user_id == bruno.id


def test_api_send_request_unknown_email(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    headers = _api_login(client, email="ana@example.com")

    response = client.post(
        "/api/v1/friends/requests", json={"username": "ninguem"}, headers=headers
    )

    assert response.status_code == 404


def test_api_send_request_to_self_is_rejected(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    headers = _api_login(client, email="ana@example.com")

    response = client.post(
        "/api/v1/friends/requests", json={"username": "ana"}, headers=headers
    )

    assert response.status_code == 400


def test_api_duplicate_request_conflicts(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    _add_user(db_session, email="bruno@example.com", name="Bruno")
    headers = _api_login(client, email="ana@example.com")

    first = client.post(
        "/api/v1/friends/requests", json={"username": "bruno"}, headers=headers
    )
    second = client.post(
        "/api/v1/friends/requests", json={"username": "bruno"}, headers=headers
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_api_accept_request_creates_friendship(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    _add_user(db_session, email="bruno@example.com", name="Bruno")
    ana_headers = _api_login(client, email="ana@example.com")
    bruno_headers = _api_login(client, email="bruno@example.com")

    client.post(
        "/api/v1/friends/requests", json={"username": "bruno"}, headers=ana_headers
    )

    incoming = client.get("/api/v1/friends/requests", headers=bruno_headers).json()
    assert len(incoming) == 1
    assert incoming[0]["direction"] == "incoming"
    request_id = incoming[0]["id"]

    response = client.post(
        f"/api/v1/friends/requests/{request_id}/accept", headers=bruno_headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "accepted"

    friends = client.get("/api/v1/friends", headers=ana_headers).json()
    assert [friend["name"] for friend in friends] == ["Bruno"]

    accepted_notification = db_session.scalar(
        select(Notification).where(Notification.type == NotificationType.FRIEND_ACCEPTED)
    )
    assert accepted_notification is not None


def test_api_reject_then_resend_is_allowed(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    _add_user(db_session, email="bruno@example.com", name="Bruno")
    ana_headers = _api_login(client, email="ana@example.com")
    bruno_headers = _api_login(client, email="bruno@example.com")

    client.post(
        "/api/v1/friends/requests", json={"username": "bruno"}, headers=ana_headers
    )
    request_id = client.get("/api/v1/friends/requests", headers=bruno_headers).json()[0]["id"]
    client.post(f"/api/v1/friends/requests/{request_id}/reject", headers=bruno_headers)

    friendship = db_session.scalar(select(Friendship))
    db_session.refresh(friendship)
    assert friendship.status == FriendshipStatus.REJECTED

    resend = client.post(
        "/api/v1/friends/requests", json={"username": "bruno"}, headers=ana_headers
    )
    assert resend.status_code == 201
    assert resend.json()["status"] == "pending"


def test_api_remove_friend(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    bruno = _add_user(db_session, email="bruno@example.com", name="Bruno")
    ana_headers = _api_login(client, email="ana@example.com")
    bruno_headers = _api_login(client, email="bruno@example.com")

    client.post(
        "/api/v1/friends/requests", json={"username": "bruno"}, headers=ana_headers
    )
    request_id = client.get("/api/v1/friends/requests", headers=bruno_headers).json()[0]["id"]
    client.post(f"/api/v1/friends/requests/{request_id}/accept", headers=bruno_headers)

    response = client.delete(f"/api/v1/friends/{bruno.id}", headers=ana_headers)

    assert response.status_code == 204
    assert client.get("/api/v1/friends", headers=ana_headers).json() == []


# ---------------------------------------------------------------------------
# API: biblioteca do amigo
# ---------------------------------------------------------------------------


def test_api_friend_library_hides_private_note(
    client: TestClient, db_session: Session
) -> None:
    ana = _add_user(db_session, email="ana@example.com", name="Ana")
    bruno = _add_user(db_session, email="bruno@example.com", name="Bruno")
    game = _add_game(db_session)
    db_session.add(
        UserGame(
            user_id=bruno.id,
            game_id=game.id,
            status=GameStatus.PLAYING,
            progress=50,
            private_note="segredo do bruno",
        )
    )
    _ask_friendship(db_session, bruno, ana, status=FriendshipStatus.ACCEPTED)

    headers = _api_login(client, email="ana@example.com")
    response = client.get(f"/api/v1/friends/{bruno.id}/library", headers=headers)

    assert response.status_code == 200
    entries = response.json()
    assert len(entries) == 1
    assert entries[0]["status"] == "playing"
    assert entries[0]["progress"] == 50
    assert "private_note" not in entries[0]


def test_api_friend_library_denied_for_strangers(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    bruno = _add_user(db_session, email="bruno@example.com", name="Bruno")
    headers = _api_login(client, email="ana@example.com")

    response = client.get(f"/api/v1/friends/{bruno.id}/library", headers=headers)

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# API: sino de notificações
# ---------------------------------------------------------------------------


def test_api_notifications_feed_and_mark_read(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    _add_user(db_session, email="bruno@example.com", name="Bruno")
    headers = _api_login(client, email="ana@example.com")
    bruno_headers = _api_login(client, email="bruno@example.com")

    # Bruno envia pedido -> Ana recebe uma notificacao.
    client.post(
        "/api/v1/friends/requests", json={"username": "ana"}, headers=bruno_headers
    )

    feed = client.get("/api/v1/notifications", headers=headers).json()
    assert feed["unread"] == 1
    assert feed["items"][0]["type"] == "friend_request"
    assert feed["items"][0]["read"] is False

    notification_id = feed["items"][0]["id"]
    read = client.post(f"/api/v1/notifications/{notification_id}/read", headers=headers)
    assert read.status_code == 204

    feed_after = client.get("/api/v1/notifications", headers=headers).json()
    assert feed_after["unread"] == 0
    assert feed_after["items"][0]["read"] is True


def test_api_notifications_read_all(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    _add_user(db_session, email="bruno@example.com", name="Bruno")
    headers = _api_login(client, email="ana@example.com")
    bruno_headers = _api_login(client, email="bruno@example.com")
    client.post(
        "/api/v1/friends/requests", json={"username": "ana"}, headers=bruno_headers
    )

    assert client.post("/api/v1/notifications/read-all", headers=headers).status_code == 204
    assert client.get("/api/v1/notifications", headers=headers).json()["unread"] == 0


def test_api_notifications_sync_wishlist_release(
    client: TestClient, db_session: Session
) -> None:
    ana = _add_user(db_session, email="ana@example.com", name="Ana")
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    game.release_date = date.today() - timedelta(days=1)
    db_session.add(
        UserGame(user_id=ana.id, game_id=game.id, status=GameStatus.WANT_TO_PLAY)
    )
    db_session.commit()
    headers = _api_login(client, email="ana@example.com")

    feed = client.get("/api/v1/notifications", headers=headers).json()

    assert feed["unread"] == 1
    assert feed["items"][0]["type"] == "wishlist_released"

    # Abrir de novo nao duplica (dedupe pelo id do jogo).
    feed_again = client.get("/api/v1/notifications", headers=headers).json()
    assert feed_again["unread"] == 1


def test_api_notifications_ignore_releases_older_than_seven_days(
    client: TestClient, db_session: Session
) -> None:
    ana = _add_user(db_session, email="ana@example.com", name="Ana")
    today = date.today()
    releases = (
        ("Jogo no limite recente", today - timedelta(days=6)),
        ("Jogo antigo", today - timedelta(days=7)),
        ("Jogo futuro", today + timedelta(days=1)),
    )
    for index, (title, release_date) in enumerate(releases):
        game = _add_game(db_session, title=title, slug=f"release-window-{index}")
        game.release_date = release_date
        db_session.add(
            UserGame(user_id=ana.id, game_id=game.id, status=GameStatus.WANT_TO_PLAY)
        )
    db_session.commit()
    headers = _api_login(client, email="ana@example.com")

    feed = client.get("/api/v1/notifications", headers=headers).json()

    assert feed["unread"] == 1
    assert len(feed["items"]) == 1
    assert feed["items"][0]["body"] == (
        "Jogo no limite recente foi lançado! Que tal começar agora?"
    )


# ---------------------------------------------------------------------------
# Portal web
# ---------------------------------------------------------------------------


def test_web_friends_page_requires_login(client: TestClient) -> None:
    response = client.get("/amigos", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/entrar?next=")


def test_web_friends_page_renders_form(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/amigos")

    assert response.status_code == 200
    assert 'action="/amigos/adicionar"' in response.text
    assert "Enviar pedido" in response.text


def test_web_add_friend_and_accept(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    _add_user(db_session, email="bruno@example.com", name="Bruno")
    _login(client, email="ana@example.com")

    sent = client.post(
        "/amigos/adicionar", data={"username": "bruno"}, follow_redirects=False
    )
    assert sent.status_code == 303

    friendship = db_session.scalar(select(Friendship))
    assert friendship is not None
    assert friendship.status == FriendshipStatus.PENDING

    # Bruno ve o pedido e aceita.
    _login(client, email="bruno@example.com")
    page = client.get("/amigos")
    assert "ana" in page.text
    assert f'action="/amigos/{friendship.id}/aceitar"' in page.text
    client.post(f"/amigos/{friendship.id}/aceitar", follow_redirects=False)

    db_session.refresh(friendship)
    assert friendship.status == FriendshipStatus.ACCEPTED


def test_web_add_unknown_friend_shows_error(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.post("/amigos/adicionar", data={"username": "ninguem"})

    assert response.status_code == 404
    assert "não encontramos" in response.text.lower()


def test_web_friend_library_access_control(client: TestClient, db_session: Session) -> None:
    ana = _add_user(db_session, email="ana@example.com", name="Ana")
    bruno = _add_user(db_session, email="bruno@example.com", name="Bruno")
    game = _add_game(db_session)
    db_session.add(
        UserGame(
            user_id=bruno.id,
            game_id=game.id,
            status=GameStatus.COMPLETED,
            progress=100,
            private_note="nao deve aparecer",
        )
    )
    db_session.commit()
    _login(client, email="ana@example.com")

    # Sem amizade: 404.
    assert client.get(f"/amigos/{bruno.id}").status_code == 404

    # Com amizade: mostra status/progresso, mas nao a nota privada.
    _ask_friendship(db_session, ana, bruno, status=FriendshipStatus.ACCEPTED)

    response = client.get(f"/amigos/{bruno.id}")
    assert response.status_code == 200
    assert "Celeste" in response.text
    assert "Zerado" in response.text
    assert "nao deve aparecer" not in response.text


def test_web_notification_bell_feed(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, email="ana@example.com", name="Ana")
    _add_user(db_session, email="bruno@example.com", name="Bruno")
    bruno_headers = _api_login(client, email="bruno@example.com")
    _login(client, email="ana@example.com")
    client.post(
        "/api/v1/friends/requests", json={"username": "ana"}, headers=bruno_headers
    )

    response = client.get("/notificacoes/feed")

    assert response.status_code == 200
    assert "Novo pedido de amizade" in response.text
    assert "Pedido de amizade" in response.text
