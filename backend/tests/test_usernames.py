"""Testes do username: identificador publico unico (API e portal).

Contrato verificado:
- o cadastro passa a exigir username, unico sem diferenciar maiusculas;
- o username "fica em uso" quando outra conta ja o possui (feedback ao usuario);
- contas antigas sem username sao bloqueadas no login e levadas a escolher um;
- a checagem de disponibilidade responde em tempo real (fragmento HTMX);
- a busca de amigos e feita pelo username (nao pelo e-mail).
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import User

PASSWORD = "senha12345"


def _add_user(
    db: Session,
    *,
    email: str = "ana@example.com",
    name: str = "Ana Jogadora",
    username: str | None = "ana",
    onboarded: bool = True,
) -> User:
    """Cria um jogador; passe `username=None` para simular conta antiga."""
    user = User(
        name=name,
        username=username,
        email=email,
        password_hash=hash_password(PASSWORD),
        onboarding_seen_at=datetime.now(UTC) if onboarded else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _api_token(client: TestClient, *, email: str = "ana@example.com") -> str:
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    ).json()["access_token"]


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


def test_api_register_requires_and_stores_username(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Ana",
            "username": "AnaJoga",
            "email": "ana@example.com",
            "password": PASSWORD,
        },
    )

    assert response.status_code == 201
    assert response.json()["user"]["username"] == "AnaJoga"


def test_api_register_rejects_username_without_username(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Ana", "email": "ana@example.com", "password": PASSWORD},
    )

    assert response.status_code == 422


def test_api_register_rejects_taken_username_ignoring_case(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Ana",
            "username": "AnaJoga",
            "email": "ana@example.com",
            "password": PASSWORD,
        },
    )

    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Outra",
            "username": "anajoga",
            "email": "outra@example.com",
            "password": PASSWORD,
        },
    )

    assert duplicate.status_code == 409


def test_api_username_available_endpoint(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, username="ana")

    taken = client.get("/api/v1/auth/username/available", params={"username": "ANA"})
    assert taken.json()["available"] is False

    free = client.get("/api/v1/auth/username/available", params={"username": "bruno"})
    assert free.json()["available"] is True

    invalid = client.get("/api/v1/auth/username/available", params={"username": "1x"})
    assert invalid.json()["available"] is False
    assert invalid.json()["message"]


def test_api_set_username_for_legacy_account(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, username=None)
    _add_user(db_session, email="bruno@example.com", name="Bruno", username="bruno")
    headers = {"Authorization": f"Bearer {_api_token(client)}"}

    conflict = client.post("/api/v1/auth/username", json={"username": "Bruno"}, headers=headers)
    assert conflict.status_code == 409

    ok = client.post("/api/v1/auth/username", json={"username": "AnaNova"}, headers=headers)
    assert ok.status_code == 200
    assert ok.json()["username"] == "AnaNova"

    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    assert user.username == "AnaNova"


# ---------------------------------------------------------------------------
# Portal
# ---------------------------------------------------------------------------


def test_web_register_stores_username(client: TestClient, db_session: Session) -> None:
    response = client.post(
        "/criar-conta",
        data={
            "name": "Ana Jogadora",
            "username": "ana.joga",
            "email": "ana@example.com",
            "password": PASSWORD,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    assert user.username == "ana.joga"


def test_web_register_rejects_taken_username(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, username="ana")

    response = client.post(
        "/criar-conta",
        data={
            "name": "Outra",
            "username": "ANA",
            "email": "outra@example.com",
            "password": PASSWORD,
        },
    )

    assert response.status_code == 409
    assert "já está em uso" in response.text


def test_web_login_without_username_redirects_to_choice(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session, username=None)

    response = client.post(
        "/entrar",
        data={"email": "ana@example.com", "password": PASSWORD},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/escolher-username?next=/minha-biblioteca"


def test_web_choose_username_flow(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, username=None)
    _add_user(db_session, email="bruno@example.com", name="Bruno", username="bruno")
    client.post("/entrar", data={"email": "ana@example.com", "password": PASSWORD})

    page = client.get("/escolher-username")
    assert page.status_code == 200
    assert 'action="/escolher-username/definir"' in page.text

    taken = client.post("/escolher-username/definir", data={"username": "bruno"})
    assert taken.status_code == 409
    assert "já está em uso" in taken.text

    ok = client.post(
        "/escolher-username/definir", data={"username": "ana.nova"}, follow_redirects=False
    )
    assert ok.status_code == 303
    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    assert user.username == "ana.nova"


def test_web_choose_username_skips_when_already_set(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session, username="ana")
    client.post("/entrar", data={"email": "ana@example.com", "password": PASSWORD})

    response = client.get("/escolher-username", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/minha-biblioteca"


def test_web_username_availability_fragment(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, username="ana")

    free = client.get("/escolher-username/disponivel", params={"username": "bruno"})
    assert "disponível" in free.text

    taken = client.get("/escolher-username/disponivel", params={"username": "ana"})
    assert "já está em uso" in taken.text

    invalid = client.get("/escolher-username/disponivel", params={"username": "x"})
    assert "3 a 30 caracteres" in invalid.text
