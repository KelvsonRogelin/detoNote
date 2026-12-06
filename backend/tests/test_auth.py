"""Testes das regras de cadastro, login e acesso ao perfil.

Contrato verificado:
- cadastro unico por e-mail (409 em duplicidade);
- senha minima de 8 caracteres e e-mail valido (422);
- login devolve token JWT e mensagem generica em credenciais invalidas (401);
- `/me` exige Bearer token valido (401 sem token / token invalido);
- troca de senha exige a senha atual e passa a valer no login seguinte.
"""

import hashlib
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    Game,
    GameStatus,
    Guide,
    GuideProgress,
    GuideSection,
    PasswordResetToken,
    Review,
    SupportRequest,
    SupportRequestType,
    User,
    UserGame,
)

EMAIL = "ana@gamehub.app"
PASSWORD = "senhaSegura123"
NAME = "Ana Jogadora"


def _register(
    client: TestClient,
    *,
    name: str = NAME,
    email: str = EMAIL,
    password: str = PASSWORD,
):
    return client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "username": email.split("@")[0],
            "email": email,
            "password": password,
        },
    )


def _login(client: TestClient, *, email: str = EMAIL, password: str = PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_register_creates_account_and_returns_token(client: TestClient) -> None:
    response = _register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == EMAIL
    assert "password" not in body["user"]


def test_register_normalizes_email_case(client: TestClient) -> None:
    _register(client, email="Ana@GameHub.app")

    response = _login(client, email="ana@gamehub.app")
    assert response.status_code == 200


def test_register_rejects_duplicate_email(client: TestClient) -> None:
    assert _register(client).status_code == 201

    response = _register(client, name="Outra Pessoa")

    assert response.status_code == 409


def test_register_rejects_short_password(client: TestClient) -> None:
    response = _register(client, password="1234567")

    assert response.status_code == 422


def test_register_rejects_invalid_email(client: TestClient) -> None:
    response = _register(client, email="sem-arroba")

    assert response.status_code == 422


def test_login_success(client: TestClient) -> None:
    _register(client)

    response = _login(client)

    assert response.status_code == 200
    assert response.json()["access_token"]


def test_login_wrong_password_returns_401(client: TestClient) -> None:
    _register(client)

    response = _login(client, password="senhaErrada123")

    assert response.status_code == 401
    assert response.json()["detail"] == "E-mail ou senha inválidos."


def test_login_unknown_email_returns_401(client: TestClient) -> None:
    response = _login(client, email="ninguem@gamehub.app")

    assert response.status_code == 401


def test_oauth2_token_endpoint_accepts_form(client: TestClient) -> None:
    _register(client)

    response = client.post(
        "/api/v1/auth/token",
        data={"username": EMAIL, "password": PASSWORD},
    )

    assert response.status_code == 200
    assert response.json()["access_token"]


def test_me_without_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_me_with_invalid_token_returns_401(client: TestClient) -> None:
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer token-invalido"},
    )

    assert response.status_code == 401


def test_me_with_valid_token_returns_profile(client: TestClient) -> None:
    token = _register(client).json()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


def test_config_exposes_score_range(client: TestClient) -> None:
    response = client.get("/api/v1/auth/config")

    assert response.status_code == 200
    assert response.json()["score_min"] == 0
    assert response.json()["score_max"] == 10


# ---------------------------------------------------------------------------
# Troca de senha (usuario logado)
# ---------------------------------------------------------------------------

NEW_PASSWORD = "novaSenha456"


def _change_password(
    client: TestClient,
    token: str,
    *,
    current: str = PASSWORD,
    new: str = NEW_PASSWORD,
):
    return client.post(
        "/api/v1/auth/password",
        json={"current_password": current, "new_password": new},
        headers={"Authorization": f"Bearer {token}"},
    )


def _register_and_get_token(client: TestClient) -> str:
    return _register(client).json()["access_token"]


def test_change_password_without_token_returns_401(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 401


def test_change_password_rejects_wrong_current_password(client: TestClient) -> None:
    token = _register_and_get_token(client)

    response = _change_password(client, token, current="senhaErrada123")

    assert response.status_code == 400
    assert response.json()["detail"] == "A senha atual não confere."


def test_change_password_rejects_short_new_password(client: TestClient) -> None:
    token = _register_and_get_token(client)

    response = _change_password(client, token, new="1234567")

    assert response.status_code == 422


def test_change_password_rejects_same_password(client: TestClient) -> None:
    token = _register_and_get_token(client)

    response = _change_password(client, token, new=PASSWORD)

    assert response.status_code == 400
    assert response.json()["detail"] == "A nova senha precisa ser diferente da atual."


def test_change_password_updates_login_credentials(client: TestClient) -> None:
    token = _register_and_get_token(client)

    response = _change_password(client, token)

    assert response.status_code == 204
    assert _login(client, password=PASSWORD).status_code == 401
    assert _login(client, password=NEW_PASSWORD).status_code == 200


def test_delete_account_requires_token(client: TestClient) -> None:
    response = client.delete("/api/v1/auth/me")

    assert response.status_code == 401


def test_delete_account_removes_personal_data_and_support_attachment(
    client: TestClient,
    db_session: Session,
    tmp_path,
    monkeypatch,
) -> None:
    from app.core import uploads

    registration = _register(client)
    token = registration.json()["access_token"]
    user_id = registration.json()["user"]["id"]
    user = db_session.get(User, user_id)
    assert user is not None

    game = Game(title="Hades", slug="hades-account-delete")
    db_session.add(game)
    db_session.flush()

    guide = Guide(
        game_id=game.id,
        author_id=user.id,
        title="Guia do jogo",
        slug="guia-account-delete",
    )
    db_session.add(guide)
    db_session.flush()
    guide_id = guide.id
    section = GuideSection(
        guide_id=guide.id,
        title="Começo",
        position=1,
        content="Conteúdo",
    )
    db_session.add(section)
    db_session.flush()

    attachment_directory = tmp_path / "support"
    attachment_directory.mkdir()
    attachment = attachment_directory / "ticket.png"
    attachment.write_bytes(b"test-image")
    monkeypatch.setattr(uploads, "SUPPORT_ATTACHMENT_DIRECTORY", attachment_directory)

    db_session.add_all(
        [
            UserGame(user_id=user.id, game_id=game.id, status=GameStatus.PLAYING),
            Review(user_id=user.id, game_id=game.id, score=8),
            GuideProgress(user_id=user.id, guide_section_id=section.id),
            SupportRequest(
                user_id=user.id,
                type=SupportRequestType.BUG,
                subject="Erro no app",
                message="Descrição detalhada do problema.",
                attachment_url="/static/img/support/ticket.png",
            ),
        ]
    )
    db_session.commit()
    db_session.expire_all()

    response = client.delete(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 204
    assert response.content == b""
    assert not attachment.exists()
    assert db_session.scalar(select(User.id).where(User.id == user_id)) is None
    for model in (UserGame, Review, GuideProgress, SupportRequest):
        assert db_session.scalar(
            select(func.count()).select_from(model).where(model.user_id == user_id)
        ) == 0

    # Conteudo editorial continua publicado, sem vinculo com a conta removida.
    remaining_guide = db_session.get(Guide, guide_id)
    assert remaining_guide is not None
    assert remaining_guide.author_id is None

    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 401


def test_password_reset_request_is_generic_and_token_is_single_use(
    client: TestClient,
    db_session: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "password_reset_show_link", True)
    registration = _register(client)
    user_id = registration.json()["user"]["id"]
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.api.v1.auth.send_password_reset_email",
        lambda email, token: sent.append((email, token)),
    )

    known = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": EMAIL},
    )
    unknown = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": "ningueme@gamehub.app"},
    )

    assert known.status_code == unknown.status_code == 200
    # A mensagem e generica para nao revelar contas; com o atalho de dev ligado
    # o link tambem e devolvido para exibir na tela, sem depender de e-mail.
    assert known.json()["message"] == unknown.json()["message"]
    assert known.json()["reset_path"].startswith("/redefinir-senha?token=")
    assert unknown.json()["reset_path"] is None
    assert len(sent) == 1
    # Reenvio imediato e bloqueado: nao gera novo token nem novo link.
    assert (
        client.post(
            "/api/v1/auth/password/forgot",
            json={"email": EMAIL},
        ).json()["reset_path"]
        is None
    )
    assert len(sent) == 1
    raw_token = sent[0][1]
    stored_token = db_session.scalar(
        select(PasswordResetToken).where(PasswordResetToken.user_id == user_id)
    )
    assert stored_token is not None
    assert stored_token.token_hash != raw_token

    reset = client.post(
        "/api/v1/auth/password/reset",
        json={"token": raw_token, "new_password": "senhaNova456"},
    )
    assert reset.status_code == 204
    assert _login(client).status_code == 401
    assert _login(client, password="senhaNova456").status_code == 200
    assert client.post(
        "/api/v1/auth/password/reset",
        json={"token": raw_token, "new_password": "outraSenha789"},
    ).status_code == 400

    expired_token = "expired-" + ("x" * 40)
    db_session.add(
        PasswordResetToken(
            user_id=user_id,
            token_hash=hashlib.sha256(expired_token.encode()).hexdigest(),
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    db_session.commit()
    assert client.post(
        "/api/v1/auth/password/reset",
        json={"token": expired_token, "new_password": "senhaExpirada123"},
    ).status_code == 400
    assert _login(client, password="senhaNova456").status_code == 200


def test_password_reset_request_hides_link_when_show_link_disabled(
    client: TestClient,
    monkeypatch,
) -> None:
    """Com PASSWORD_RESET_SHOW_LINK desligado (producao) nada de link e exposto."""
    monkeypatch.setattr(settings, "password_reset_show_link", False)
    _register(client)
    monkeypatch.setattr(
        "app.api.v1.auth.send_password_reset_email",
        lambda email, token: None,
    )

    response = client.post("/api/v1/auth/password/forgot", json={"email": EMAIL})

    assert response.status_code == 200
    assert response.json()["reset_path"] is None


# ---------------------------------------------------------------------------
# Marcador de onboarding (na conta, compartilhado entre web e app)
# ---------------------------------------------------------------------------


def test_new_account_starts_without_onboarding_marker(client: TestClient) -> None:
    body = _register(client).json()

    assert body["user"]["onboarding_seen_at"] is None


def test_mark_onboarding_requires_token(client: TestClient) -> None:
    response = client.post("/api/v1/auth/onboarding")

    assert response.status_code == 401


def test_mark_onboarding_records_timestamp_and_is_idempotent(client: TestClient) -> None:
    token = _register(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    first = client.post("/api/v1/auth/onboarding", headers=headers)
    assert first.status_code == 204
    assert first.content == b""

    seen = client.get("/api/v1/auth/me", headers=headers).json()["onboarding_seen_at"]
    assert seen is not None

    # A segunda chamada nao reescreve a data original (idempotente).
    assert client.post("/api/v1/auth/onboarding", headers=headers).status_code == 204
    repeated = client.get("/api/v1/auth/me", headers=headers).json()["onboarding_seen_at"]
    assert repeated == seen
