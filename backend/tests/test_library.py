"""Testes da biblioteca pessoal (`/api/v1/library`).

Contrato verificado:
- exige autenticacao (401 sem token);
- regra de 1 registro por usuario/jogo (409 ao duplicar);
- cada usuario so enxerga e altera a propria biblioteca (404 para terceiros);
- filtro por status e ordenacao por atualizacao;
- datas de inicio/conclusao preenchidas apenas uma vez;
- marcar "Comprado" coloca na fila quem ainda estava na lista de desejo;
- validacao de progresso (0-100) e de plataforma/jogo inexistentes.
"""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Game, Platform

EMAIL = "ana@gamehub.app"
PASSWORD = "senhaSegura123"
NAME = "Ana Jogadora"

OTHER_EMAIL = "bruno@gamehub.app"


def _auth_headers(client: TestClient, *, email: str = EMAIL, name: str = NAME) -> dict[str, str]:
    token = client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "username": email.split("@")[0],
            "email": email,
            "password": PASSWORD,
        },
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _add_game(db: Session, *, title: str = "Celeste", slug: str = "celeste") -> Game:
    game = Game(title=title, slug=slug, genre="Plataforma")
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def _add_platform(db: Session, *, name: str = "Nintendo Switch") -> Platform:
    platform = Platform(name=name, manufacturer="Nintendo")
    db.add(platform)
    db.commit()
    db.refresh(platform)
    return platform


def test_list_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/library")

    assert response.status_code == 401


def test_add_game_returns_entry_with_game_and_label(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    response = client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    assert response.status_code == 201
    body = response.json()
    assert body["game"]["id"] == game.id
    assert body["status"] == "want_to_play"
    assert body["status_label"] == "Quero jogar"
    assert body["progress"] == 0


def test_add_unknown_game_returns_404(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post("/api/v1/library", json={"game_id": 999}, headers=headers)

    assert response.status_code == 404


def test_add_unknown_platform_returns_404(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/library",
        json={"game_id": game.id, "platform_id": 999},
        headers=headers,
    )

    assert response.status_code == 404


def test_add_duplicate_returns_409(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    assert client.post("/api/v1/library", json={"game_id": game.id}, headers=headers).status_code == 201
    response = client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    assert response.status_code == 409


def test_add_rejects_progress_above_100(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/library",
        json={"game_id": game.id, "progress": 150},
        headers=headers,
    )

    assert response.status_code == 422


def test_list_only_returns_current_users_entries(client: TestClient, db_session: Session) -> None:
    game_a = _add_game(db_session, title="Celeste", slug="celeste")
    game_b = _add_game(db_session, title="Hades", slug="hades")

    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")

    client.post("/api/v1/library", json={"game_id": game_a.id}, headers=headers_a)
    client.post("/api/v1/library", json={"game_id": game_b.id}, headers=headers_b)

    response = client.get("/api/v1/library", headers=headers_a)

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["game"]["id"] == game_a.id


def test_other_user_cannot_read_entry(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")

    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers_a)

    response = client.get(f"/api/v1/library/{game.id}", headers=headers_b)

    assert response.status_code == 404


def test_filter_by_status(client: TestClient, db_session: Session) -> None:
    playing = _add_game(db_session, title="Celeste", slug="celeste")
    backlog = _add_game(db_session, title="Hades", slug="hades")
    headers = _auth_headers(client)

    client.post(
        "/api/v1/library",
        json={"game_id": playing.id, "status": "playing"},
        headers=headers,
    )
    client.post("/api/v1/library", json={"game_id": backlog.id}, headers=headers)

    response = client.get("/api/v1/library", params={"status": "playing"}, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["game"]["id"] == playing.id
    assert body[0]["status"] == "playing"


def test_list_orders_by_priority_high_to_low(client: TestClient, db_session: Session) -> None:
    low = _add_game(db_session, title="Celeste", slug="celeste")
    high = _add_game(db_session, title="Hades", slug="hades")
    no_priority = _add_game(db_session, title="Stardew Valley", slug="stardew-valley")
    headers = _auth_headers(client)

    client.post("/api/v1/library", json={"game_id": low.id, "priority": "low"}, headers=headers)
    client.post("/api/v1/library", json={"game_id": no_priority.id}, headers=headers)
    client.post("/api/v1/library", json={"game_id": high.id, "priority": "high"}, headers=headers)

    response = client.get("/api/v1/library", headers=headers)

    assert response.status_code == 200
    # Alta primeiro, depois baixa; sem prioridade por ultimo.
    assert [item["game"]["id"] for item in response.json()] == [high.id, low.id, no_priority.id]


def test_filter_want_to_play_returns_only_wishlist(
    client: TestClient, db_session: Session
) -> None:
    wish = _add_game(db_session, title="Celeste", slug="celeste")
    playing = _add_game(db_session, title="Hades", slug="hades")
    headers = _auth_headers(client)

    client.post("/api/v1/library", json={"game_id": wish.id}, headers=headers)
    client.post("/api/v1/library", json={"game_id": playing.id, "status": "playing"}, headers=headers)

    response = client.get("/api/v1/library", params={"status": "want_to_play"}, headers=headers)

    assert response.status_code == 200
    assert [item["game"]["id"] for item in response.json()] == [wish.id]


def test_playing_sets_started_at_once(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    created = client.post(
        "/api/v1/library",
        json={"game_id": game.id, "status": "playing"},
        headers=headers,
    ).json()
    assert created["started_at"] is not None
    assert created["completed_at"] is None

    first_started = created["started_at"]
    updated = client.patch(
        f"/api/v1/library/{game.id}",
        json={"progress": 50},
        headers=headers,
    ).json()

    assert updated["started_at"] == first_started


def test_completing_sets_completed_at(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    client.post(
        "/api/v1/library",
        json={"game_id": game.id, "status": "playing"},
        headers=headers,
    )
    response = client.patch(
        f"/api/v1/library/{game.id}",
        json={"status": "completed", "progress": 100},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["status_label"] == "Concluído"
    assert body["completed_at"] is not None


def test_partial_update_keeps_other_fields(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    platform = _add_platform(db_session)
    headers = _auth_headers(client)

    client.post(
        "/api/v1/library",
        json={
            "game_id": game.id,
            "platform_id": platform.id,
            "priority": "high",
            "private_note": "nota original",
        },
        headers=headers,
    )

    response = client.patch(
        f"/api/v1/library/{game.id}",
        json={"progress": 42},
        headers=headers,
    )

    body = response.json()
    assert body["progress"] == 42
    assert body["priority"] == "high"
    assert body["private_note"] == "nota original"
    assert body["platform"]["id"] == platform.id


def test_add_defaults_to_not_purchased(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    response = client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    assert response.json()["purchased"] is False


def test_add_can_start_marked_as_purchased(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/library",
        json={"game_id": game.id, "purchased": True},
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["purchased"] is True

    listed = client.get("/api/v1/library", headers=headers).json()
    assert listed[0]["purchased"] is True


def test_purchased_marker_can_be_toggled(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)
    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    marked = client.patch(
        f"/api/v1/library/{game.id}",
        json={"purchased": True},
        headers=headers,
    )
    assert marked.json()["purchased"] is True

    cleared = client.patch(
        f"/api/v1/library/{game.id}",
        json={"purchased": False},
        headers=headers,
    )
    assert cleared.json()["purchased"] is False


def test_add_marked_as_purchased_enters_library_queue(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/library",
        json={"game_id": game.id, "purchased": True},
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["purchased"] is True
    assert response.json()["status"] == "backlog"


def test_patch_purchased_queues_wishlist_entry(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)
    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    marked = client.patch(
        f"/api/v1/library/{game.id}",
        json={"purchased": True},
        headers=headers,
    )

    assert marked.json()["purchased"] is True
    assert marked.json()["status"] == "backlog"


def test_patch_purchased_keeps_status_chosen_in_same_action(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)
    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    response = client.patch(
        f"/api/v1/library/{game.id}",
        json={"status": "want_to_play", "purchased": True},
        headers=headers,
    )

    assert response.json()["purchased"] is True
    assert response.json()["status"] == "want_to_play"


def test_patch_purchased_keeps_started_status(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)
    client.post(
        "/api/v1/library", json={"game_id": game.id, "status": "playing"}, headers=headers
    )

    marked = client.patch(
        f"/api/v1/library/{game.id}",
        json={"purchased": True},
        headers=headers,
    )

    assert marked.json()["status"] == "playing"


def test_update_with_unknown_platform_returns_404(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)
    response = client.patch(
        f"/api/v1/library/{game.id}",
        json={"platform_id": 999},
        headers=headers,
    )

    assert response.status_code == 404


def test_update_missing_entry_returns_404(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.patch("/api/v1/library/999", json={"progress": 10}, headers=headers)

    assert response.status_code == 404


def test_delete_removes_entry(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    headers = _auth_headers(client)

    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    response = client.delete(f"/api/v1/library/{game.id}", headers=headers)

    assert response.status_code == 204
    assert client.get(f"/api/v1/library/{game.id}", headers=headers).status_code == 404


def test_delete_missing_entry_returns_404(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.delete("/api/v1/library/999", headers=headers)

    assert response.status_code == 404
