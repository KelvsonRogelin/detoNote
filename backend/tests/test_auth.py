"""Testes das regras de cadastro, login e acesso ao perfil.

Contrato verificado:
- cadastro unico por e-mail (409 em duplicidade);
- senha minima de 8 caracteres e e-mail valido (422);
- login devolve token JWT e mensagem generica em credenciais invalidas (401);
- `/me` exige Bearer token valido (401 sem token / token invalido);
- troca de senha exige a senha atual e passa a valer no login seguinte.
"""

from fastapi.testclient import TestClient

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
        json={"name": name, "email": email, "password": password},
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
