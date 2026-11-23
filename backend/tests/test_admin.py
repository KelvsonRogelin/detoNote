"""Testes do backoffice: protecao por sessao e acesso restrito a admins."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models import User

ADMIN_EMAIL = "admin@gamehub.app"
ADMIN_PASSWORD = "adminSegura123"


def _create_user(db: Session, *, email: str, password: str, is_admin: bool) -> User:
    user = User(
        name="Admin" if is_admin else "Jogador",
        email=email,
        password_hash=hash_password(password),
        is_admin=is_admin,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_anonymous_is_redirected_to_login(client: TestClient) -> None:
    response = client.get("/admin", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_login_page_renders(client: TestClient) -> None:
    response = client.get("/admin/login")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_login_rejects_non_admin(client: TestClient, db_session: Session) -> None:
    _create_user(db_session, email="jogador@gamehub.app", password="jogadorSegura123", is_admin=False)

    response = client.post(
        "/admin/login",
        data={"email": "jogador@gamehub.app", "password": "jogadorSegura123"},
        follow_redirects=False,
    )

    assert response.status_code == 401


def test_login_rejects_wrong_password(client: TestClient, db_session: Session) -> None:
    _create_user(db_session, email=ADMIN_EMAIL, password=ADMIN_PASSWORD, is_admin=True)

    response = client.post(
        "/admin/login",
        data={"email": ADMIN_EMAIL, "password": "senhaErrada"},
        follow_redirects=False,
    )

    assert response.status_code == 401


def test_admin_login_grants_access_to_dashboard(client: TestClient, db_session: Session) -> None:
    _create_user(db_session, email=ADMIN_EMAIL, password=ADMIN_PASSWORD, is_admin=True)

    login = client.post(
        "/admin/login",
        data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )

    assert login.status_code == 303
    assert login.headers["location"] == "/admin"
    assert client.cookies.get(settings.session_cookie_name)

    dashboard = client.get("/admin")
    assert dashboard.status_code == 200


def test_logout_clears_session(client: TestClient, db_session: Session) -> None:
    _create_user(db_session, email=ADMIN_EMAIL, password=ADMIN_PASSWORD, is_admin=True)
    client.post(
        "/admin/login",
        data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )

    response = client.post("/admin/logout", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"

    after = client.get("/admin", follow_redirects=False)
    assert after.status_code == 303
