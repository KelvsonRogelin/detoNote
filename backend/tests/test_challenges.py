"""Testes dos desafios (`/api/v1/challenges`) e do check-in diario (`/api/v1/checkins`).

Contrato verificado:
- exige autenticacao (401 sem token);
- o desafio nasce hoje, com prazo calculado pela unidade escolhida;
- o progresso e derivado da biblioteca (jogos concluidos dentro do periodo);
- o status e recalculado a cada listagem (concluido / nao cumprido);
- cancelar e remover respeitam o dono do desafio (404 para terceiros);
- o check-in do dia e idempotente e alimenta a sequencia (streak).
"""

from datetime import UTC, date, datetime, time, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.challenges import compute_end_date, today
from app.models import Challenge, ChallengeUnit, Game, UserGame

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


def _complete_game(
    client: TestClient, db: Session, headers: dict[str, str], *, slug: str = "celeste"
) -> Game:
    """Adiciona um jogo a biblioteca e o marca como concluido (zera hoje)."""
    game = _add_game(db, title=slug.title(), slug=slug)
    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)
    client.patch(
        f"/api/v1/library/{game.id}", json={"status": "completed"}, headers=headers
    )
    return game


# ---------------------------------------------------------------------------
# Regra de prazo (funcao pura)
# ---------------------------------------------------------------------------


def test_compute_end_date_for_each_unit() -> None:
    start = date(2026, 1, 15)

    assert compute_end_date(start, 3, ChallengeUnit.DAYS) == date(2026, 1, 17)
    assert compute_end_date(start, 1, ChallengeUnit.WEEKS) == date(2026, 1, 21)
    assert compute_end_date(start, 1, ChallengeUnit.MONTHS) == date(2026, 2, 14)
    assert compute_end_date(start, 1, ChallengeUnit.YEARS) == date(2027, 1, 14)


# ---------------------------------------------------------------------------
# Desafios
# ---------------------------------------------------------------------------


def test_list_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/challenges").status_code == 401


def test_create_challenge_builds_default_title_and_period(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/challenges",
        json={"target_count": 4, "duration_value": 1, "duration_unit": "months"},
        headers=headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Zerar 4 jogos em 1 mês"
    assert body["target_count"] == 4
    assert body["completed_count"] == 0
    assert body["progress_percent"] == 0
    assert body["status"] == "active"
    assert body["status_label"] == "Em andamento"

    # O desafio comeca hoje e termina no ultimo dia do periodo escolhido.
    start = date.fromisoformat(body["start_date"])
    assert start == today()
    assert body["end_date"] == compute_end_date(start, 1, ChallengeUnit.MONTHS).isoformat()
    assert body["period_days"] == (date.fromisoformat(body["end_date"]) - start).days + 1


def test_create_challenge_accepts_custom_title(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/challenges",
        json={
            "target_count": 2,
            "duration_value": 1,
            "duration_unit": "weeks",
            "title": "Semana de férias",
        },
        headers=headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Semana de férias"
    assert body["period_days"] == 7


def test_create_challenge_rejects_invalid_target(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/challenges",
        json={"target_count": 0, "duration_value": 1, "duration_unit": "days"},
        headers=headers,
    )

    assert response.status_code == 422


def test_list_only_returns_current_users_challenges(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")

    client.post(
        "/api/v1/challenges",
        json={"target_count": 1, "duration_value": 3, "duration_unit": "days"},
        headers=headers_a,
    )
    client.post(
        "/api/v1/challenges",
        json={"target_count": 5, "duration_value": 1, "duration_unit": "years"},
        headers=headers_b,
    )

    response = client.get("/api/v1/challenges", headers=headers_a)

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["target_count"] == 1


def test_game_completed_before_challenge_creation_does_not_count(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)
    game = _add_game(db_session, title="Celeste", slug="celeste")
    client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)
    client.patch(
        f"/api/v1/library/{game.id}", json={"status": "completed"}, headers=headers
    )

    # Zera hoje, mas antes de criar o desafio: nao pode avancar a meta.
    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    assert entry is not None
    entry.completed_at = datetime.now(UTC) - timedelta(minutes=5)
    db_session.commit()

    created = client.post(
        "/api/v1/challenges",
        json={"target_count": 1, "duration_value": 1, "duration_unit": "months"},
        headers=headers,
    ).json()

    body = client.get(f"/api/v1/challenges/{created['id']}", headers=headers).json()
    assert body["completed_count"] == 0
    assert body["status"] == "active"


def test_progress_counts_completed_games_in_period(client: TestClient, db_session: Session) -> None:
    headers = _auth_headers(client)
    created = client.post(
        "/api/v1/challenges",
        json={"target_count": 4, "duration_value": 1, "duration_unit": "months"},
        headers=headers,
    ).json()

    _complete_game(client, db_session, headers, slug="celeste")
    _complete_game(client, db_session, headers, slug="hades")

    body = client.get(f"/api/v1/challenges/{created['id']}", headers=headers).json()

    assert body["completed_count"] == 2
    assert body["remaining_count"] == 2
    assert body["progress_percent"] == 50
    assert body["status"] == "active"


def test_challenge_is_completed_when_target_is_reached(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)
    created = client.post(
        "/api/v1/challenges",
        json={"target_count": 2, "duration_value": 1, "duration_unit": "weeks"},
        headers=headers,
    ).json()

    _complete_game(client, db_session, headers, slug="celeste")
    _complete_game(client, db_session, headers, slug="hades")

    body = client.get(f"/api/v1/challenges/{created['id']}", headers=headers).json()

    assert body["status"] == "completed"
    assert body["status_label"] == "Concluído"
    assert body["progress_percent"] == 100
    assert body["days_left"] == 0


def test_create_challenge_pins_library_games(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)
    tlous = _add_game(db_session, title="The Last of Us", slug="the-last-of-us")
    client.post("/api/v1/library", json={"game_id": tlous.id}, headers=headers)

    response = client.post(
        "/api/v1/challenges",
        json={
            "target_count": 2,
            "duration_value": 1,
            "duration_unit": "months",
            "game_ids": [tlous.id],
        },
        headers=headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert len(body["games"]) == 1
    assert body["games"][0]["game_id"] == tlous.id
    assert body["games"][0]["title"] == "The Last of Us"
    assert body["games"][0]["completed"] is False


def test_create_challenge_rejects_games_outside_library(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)
    # Jogo existe no catalogo, mas nao esta na biblioteca do jogador.
    game = _add_game(db_session, title="Hades", slug="hades")

    response = client.post(
        "/api/v1/challenges",
        json={
            "target_count": 2,
            "duration_value": 1,
            "duration_unit": "months",
            "game_ids": [game.id],
        },
        headers=headers,
    )

    assert response.status_code == 422


def test_create_challenge_rejects_more_pinned_than_target(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)
    first = _add_game(db_session, title="A", slug="a")
    second = _add_game(db_session, title="B", slug="b")
    for game in (first, second):
        client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    response = client.post(
        "/api/v1/challenges",
        json={
            "target_count": 1,
            "duration_value": 1,
            "duration_unit": "months",
            "game_ids": [first.id, second.id],
        },
        headers=headers,
    )

    assert response.status_code == 422


def test_pinned_game_reserves_a_slot_from_random_progress(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)
    baldurs_gate = _add_game(
        db_session, title="Baldur's Gate 3", slug="baldurs-gate-3"
    )
    client.post(
        "/api/v1/library", json={"game_id": baldurs_gate.id}, headers=headers
    )
    created = client.post(
        "/api/v1/challenges",
        json={
            "target_count": 4,
            "duration_value": 1,
            "duration_unit": "months",
            "game_ids": [baldurs_gate.id],
        },
        headers=headers,
    ).json()

    for slug in ("random-1", "random-2", "random-3", "random-4"):
        _complete_game(client, db_session, headers, slug=slug)

    body = client.get(f"/api/v1/challenges/{created['id']}", headers=headers).json()
    assert body["completed_count"] == 3
    assert body["remaining_count"] == 1
    assert body["progress_percent"] == 75
    assert body["status"] == "active"
    assert body["games"][0]["completed"] is False

    client.patch(
        f"/api/v1/library/{baldurs_gate.id}",
        json={"status": "completed"},
        headers=headers,
    )
    body = client.get(f"/api/v1/challenges/{created['id']}", headers=headers).json()
    assert body["completed_count"] == 4
    assert body["remaining_count"] == 0
    assert body["progress_percent"] == 100
    assert body["status"] == "completed"
    assert body["games"][0]["completed"] is True


def test_challenge_requires_pinned_games_to_complete(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)
    tlous = _add_game(db_session, title="The Last of Us", slug="the-last-of-us")
    other = _add_game(db_session, title="Celeste", slug="celeste")
    for game in (tlous, other):
        client.post("/api/v1/library", json={"game_id": game.id}, headers=headers)

    created = client.post(
        "/api/v1/challenges",
        json={
            "target_count": 2,
            "duration_value": 1,
            "duration_unit": "months",
            "game_ids": [tlous.id],
        },
        headers=headers,
    ).json()

    # Zerar um jogo qualquer bate a contagem parcial, mas o fixado ainda falta.
    client.patch(
        f"/api/v1/library/{other.id}", json={"status": "completed"}, headers=headers
    )
    body = client.get(f"/api/v1/challenges/{created['id']}", headers=headers).json()
    assert body["completed_count"] == 1
    assert body["status"] == "active"
    assert body["games"][0]["completed"] is False

    # Zerar o The Last of Us conclui o desafio.
    client.patch(
        f"/api/v1/library/{tlous.id}", json={"status": "completed"}, headers=headers
    )
    body = client.get(f"/api/v1/challenges/{created['id']}", headers=headers).json()
    assert body["completed_count"] == 2
    assert body["status"] == "completed"
    assert body["games"][0]["completed"] is True


def test_cancel_challenge_keeps_status_cancelled(client: TestClient) -> None:
    headers = _auth_headers(client)
    created = client.post(
        "/api/v1/challenges",
        json={"target_count": 3, "duration_value": 1, "duration_unit": "months"},
        headers=headers,
    ).json()

    response = client.post(f"/api/v1/challenges/{created['id']}/cancel", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "cancelled"
    assert body["status_label"] == "Cancelado"

    # Cancelar tem prioridade: a listagem nao devolve o desafio para "active".
    listed = client.get("/api/v1/challenges", headers=headers).json()
    assert listed[0]["status"] == "cancelled"


def test_other_user_cannot_cancel_challenge(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    created = client.post(
        "/api/v1/challenges",
        json={"target_count": 1, "duration_value": 1, "duration_unit": "days"},
        headers=headers_a,
    ).json()

    response = client.post(f"/api/v1/challenges/{created['id']}/cancel", headers=headers_b)

    assert response.status_code == 404


def test_delete_challenge_removes_it(client: TestClient) -> None:
    headers = _auth_headers(client)
    created = client.post(
        "/api/v1/challenges",
        json={"target_count": 1, "duration_value": 1, "duration_unit": "days"},
        headers=headers,
    ).json()

    assert client.delete(f"/api/v1/challenges/{created['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/challenges/{created['id']}", headers=headers).status_code == 404


def test_delete_missing_challenge_returns_404(client: TestClient) -> None:
    headers = _auth_headers(client)

    assert client.delete("/api/v1/challenges/999", headers=headers).status_code == 404


# ---------------------------------------------------------------------------
# Check-in diario ("joguei hoje")
# ---------------------------------------------------------------------------


def test_checkin_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/checkins/today").status_code == 401


def test_checkin_starts_empty(client: TestClient) -> None:
    headers = _auth_headers(client)

    body = client.get("/api/v1/checkins/today", headers=headers).json()

    assert body == {
        "checked_today": False,
        "streak": 0,
        "total_days": 0,
        "last_checked_on": None,
    }


def test_checkin_registers_today_and_is_idempotent(client: TestClient) -> None:
    headers = _auth_headers(client)

    first = client.post("/api/v1/checkins/today", headers=headers)
    assert first.status_code == 201
    assert first.json()["checked_today"] is True
    assert first.json()["streak"] == 1
    assert first.json()["total_days"] == 1

    # Marcar de novo no mesmo dia nao duplica nem aumenta a sequencia.
    second = client.post("/api/v1/checkins/today", headers=headers).json()
    assert second["total_days"] == 1
    assert second["streak"] == 1
    assert second["checked_today"] is True


# ---------------------------------------------------------------------------
# Desafios compartilhados (convite por username, aceite/recusa e placar)
# ---------------------------------------------------------------------------

USERNAME_A = EMAIL.split("@")[0]  # "ana"
USERNAME_B = OTHER_EMAIL.split("@")[0]  # "bruno"


def _befriend(
    client: TestClient,
    headers_a: dict[str, str],
    headers_b: dict[str, str],
    *,
    username_a: str = USERNAME_A,
) -> None:
    """Bruno (headers_b) pede amizade a Ana (headers_a), que aceita."""
    request_id = client.post(
        "/api/v1/friends/requests", json={"username": username_a}, headers=headers_b
    ).json()["id"]
    client.post(f"/api/v1/friends/requests/{request_id}/accept", headers=headers_a)


def _create_challenge(
    client: TestClient,
    headers: dict[str, str],
    *,
    target_count: int = 2,
    game_ids: list[int] | None = None,
) -> dict:
    payload: dict = {
        "target_count": target_count,
        "duration_value": 1,
        "duration_unit": "months",
    }
    if game_ids:
        payload["game_ids"] = game_ids
    return client.post("/api/v1/challenges", json=payload, headers=headers).json()


def _share(
    client: TestClient,
    headers: dict[str, str],
    challenge_id: int,
    *,
    username: str = USERNAME_B,
):
    return client.post(
        f"/api/v1/challenges/{challenge_id}/share",
        json={"username": username},
        headers=headers,
    )


def test_shared_endpoints_require_authentication(client: TestClient) -> None:
    assert client.post("/api/v1/challenges/1/share", json={"username": "bruno"}).status_code == 401
    assert client.get("/api/v1/challenges/invites").status_code == 401
    assert client.post("/api/v1/challenges/invites/1/accept").status_code == 401


def test_share_rejects_non_friend(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    created = _create_challenge(client, headers_a)

    response = _share(client, headers_a, created["id"])

    assert response.status_code == 400
    assert "amigos" in response.json()["detail"]


def test_share_rejects_unknown_username(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    created = _create_challenge(client, headers_a)

    response = _share(client, headers_a, created["id"], username="ninguem")

    assert response.status_code == 404


def test_share_rejects_yourself(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    created = _create_challenge(client, headers_a)

    response = _share(client, headers_a, created["id"], username=USERNAME_A)

    assert response.status_code == 400
    assert "você mesmo" in response.json()["detail"].lower()


def test_share_creates_pending_invite_for_friend(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)

    response = _share(client, headers_a, created["id"])

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert body["status_label"] == "Convite pendente"
    assert body["name"] == USERNAME_B

    # O convidado ve o convite pendente, mas ainda nao o desafio na lista.
    invites = client.get("/api/v1/challenges/invites", headers=headers_b).json()
    assert len(invites) == 1
    assert invites[0]["challenge_id"] == created["id"]
    assert invites[0]["owner_name"] == USERNAME_A
    assert client.get("/api/v1/challenges", headers=headers_b).json() == []


def test_share_twice_returns_conflict(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)
    _share(client, headers_a, created["id"])

    assert _share(client, headers_a, created["id"]).status_code == 409


def test_share_to_existing_participant_returns_conflict(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)
    invite = _share(client, headers_a, created["id"]).json()
    client.post(f"/api/v1/challenges/invites/{invite['id']}/accept", headers=headers_b)

    assert _share(client, headers_a, created["id"]).status_code == 409


def test_only_owner_can_share(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)

    # Bruno, mesmo sendo amigo, nao pode convidar para o desafio de Ana.
    response = _share(client, headers_b, created["id"], username=USERNAME_A)

    assert response.status_code == 404


def test_accept_invite_adds_participant(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)
    invite = _share(client, headers_a, created["id"]).json()

    response = client.post(
        f"/api/v1/challenges/invites/{invite['id']}/accept", headers=headers_b
    )

    assert response.status_code == 200
    body = response.json()
    assert body["is_owner"] is False
    assert body["owner_name"] == USERNAME_A
    assert len(body["participants"]) == 2
    assert sum(1 for p in body["participants"] if p["is_owner"]) == 1
    assert sum(1 for p in body["participants"] if p["is_me"]) == 1

    # Passa a aparecer na lista do convidado e o convite deixa de estar pendente.
    assert len(client.get("/api/v1/challenges", headers=headers_b).json()) == 1
    assert client.get("/api/v1/challenges/invites", headers=headers_b).json() == []


def test_decline_invite_hides_challenge(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)
    invite = _share(client, headers_a, created["id"]).json()

    response = client.post(
        f"/api/v1/challenges/invites/{invite['id']}/decline", headers=headers_b
    )

    assert response.status_code == 200
    assert response.json()["status"] == "declined"
    assert client.get("/api/v1/challenges/invites", headers=headers_b).json() == []
    assert client.get("/api/v1/challenges", headers=headers_b).json() == []
    assert (
        client.get(f"/api/v1/challenges/{created['id']}", headers=headers_b).status_code
        == 404
    )


def test_reinvite_after_decline(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)
    invite = _share(client, headers_a, created["id"]).json()
    client.post(f"/api/v1/challenges/invites/{invite['id']}/decline", headers=headers_b)

    again = _share(client, headers_a, created["id"])

    assert again.status_code == 201
    assert again.json()["status"] == "pending"


def test_participants_keep_independent_progress(
    client: TestClient, db_session: Session
) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a, target_count=2)
    invite = _share(client, headers_a, created["id"]).json()
    client.post(f"/api/v1/challenges/invites/{invite['id']}/accept", headers=headers_b)

    # Cada um zera na propria biblioteca; a contagem nao se mistura.
    _complete_game(client, db_session, headers_a, slug="celeste")
    _complete_game(client, db_session, headers_b, slug="hades")
    _complete_game(client, db_session, headers_b, slug="nioh")

    owner_view = client.get(f"/api/v1/challenges/{created['id']}", headers=headers_a).json()
    viewer_view = client.get(f"/api/v1/challenges/{created['id']}", headers=headers_b).json()

    assert owner_view["completed_count"] == 1
    assert owner_view["status"] == "active"
    assert viewer_view["completed_count"] == 2
    assert viewer_view["status"] == "completed"

    scores = {p["is_owner"]: p for p in viewer_view["participants"]}
    assert scores[True]["completed_count"] == 1
    assert scores[False]["completed_count"] == 2
    assert scores[False]["status"] == "completed"


def test_participant_standings_rank_completion_then_progress(
    client: TestClient, db_session: Session
) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    headers_c = _auth_headers(
        client, email="charles@gamehub.app", name="Charles"
    )
    _befriend(client, headers_a, headers_b)
    _befriend(client, headers_a, headers_c)
    pinned_game = _add_game(db_session, title="Jogo fixado", slug="pinned-game")
    client.post(
        "/api/v1/library",
        json={"game_id": pinned_game.id},
        headers=headers_a,
    )
    created = _create_challenge(
        client,
        headers_a,
        target_count=1,
        game_ids=[pinned_game.id],
    )

    for username, headers in (
        (USERNAME_B, headers_b),
        ("charles", headers_c),
    ):
        invite = _share(
            client, headers_a, created["id"], username=username
        ).json()
        client.post(
            f"/api/v1/challenges/invites/{invite['id']}/accept",
            headers=headers,
        )

    owner_extra = _complete_game(client, db_session, headers_a, slug="ana-extra")
    friend_extra = _complete_game(client, db_session, headers_b, slug="bruno-extra")
    client.post(
        "/api/v1/library",
        json={"game_id": pinned_game.id},
        headers=headers_b,
    )
    for headers in (headers_a, headers_b):
        client.patch(
            f"/api/v1/library/{pinned_game.id}",
            json={"status": "completed"},
            headers=headers,
        )
    owner_id = client.get("/api/v1/auth/me", headers=headers_a).json()["id"]
    friend_id = client.get("/api/v1/auth/me", headers=headers_b).json()["id"]
    challenge = db_session.get(Challenge, created["id"])
    assert challenge is not None

    # Datas controladas deixam explícito quem atingiu a meta primeiro.
    challenge.start_date = today() - timedelta(days=1)
    day_start = datetime.combine(challenge.start_date, time.min, tzinfo=UTC)
    # O desafio passou a contar so a partir da criacao; aqui a criacao tambem e
    # recuada para que os jogos zerados no periodo continuem validos.
    challenge.created_at = day_start
    owner_extra_entry = db_session.scalar(
        select(UserGame).where(
            UserGame.user_id == owner_id, UserGame.game_id == owner_extra.id
        )
    )
    friend_extra_entry = db_session.scalar(
        select(UserGame).where(
            UserGame.user_id == friend_id, UserGame.game_id == friend_extra.id
        )
    )
    owner_pinned_entry = db_session.scalar(
        select(UserGame).where(
            UserGame.user_id == owner_id, UserGame.game_id == pinned_game.id
        )
    )
    friend_pinned_entry = db_session.scalar(
        select(UserGame).where(
            UserGame.user_id == friend_id, UserGame.game_id == pinned_game.id
        )
    )
    assert owner_extra_entry is not None
    assert friend_extra_entry is not None
    assert owner_pinned_entry is not None
    assert friend_pinned_entry is not None
    owner_extra_entry.completed_at = day_start + timedelta(hours=10)
    friend_extra_entry.completed_at = day_start + timedelta(hours=10, minutes=30)
    owner_pinned_entry.completed_at = day_start + timedelta(hours=12)
    friend_pinned_entry.completed_at = day_start + timedelta(hours=11)
    db_session.commit()

    board = client.get(
        f"/api/v1/challenges/{created['id']}", headers=headers_a
    ).json()["participants"]

    assert [(row["rank"], row["name"]) for row in board] == [
        (1, "bruno"),
        (2, "ana"),
        (3, "charles"),
    ]


def test_pinned_game_is_required_for_every_participant(
    client: TestClient, db_session: Session
) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    god_of_war = _add_game(db_session, title="God of War", slug="god-of-war")
    other = _add_game(db_session, title="Hades", slug="hades")
    client.post("/api/v1/library", json={"game_id": god_of_war.id}, headers=headers_a)
    created = _create_challenge(client, headers_a, target_count=1, game_ids=[god_of_war.id])
    invite = _share(client, headers_a, created["id"]).json()
    client.post(f"/api/v1/challenges/invites/{invite['id']}/accept", headers=headers_b)

    # O convidado tambem precisa zerar o jogo fixado, mesmo tendo o proprio progresso.
    for game in (god_of_war, other):
        client.post("/api/v1/library", json={"game_id": game.id}, headers=headers_b)
    client.patch(
        f"/api/v1/library/{other.id}", json={"status": "completed"}, headers=headers_b
    )
    viewer_view = client.get(f"/api/v1/challenges/{created['id']}", headers=headers_b).json()
    assert viewer_view["completed_count"] == 0
    assert viewer_view["status"] == "active"

    client.patch(
        f"/api/v1/library/{god_of_war.id}", json={"status": "completed"}, headers=headers_b
    )
    viewer_view = client.get(f"/api/v1/challenges/{created['id']}", headers=headers_b).json()
    assert viewer_view["completed_count"] == 1
    assert viewer_view["status"] == "completed"

    # O dono continua com o proprio progresso: tambem precisa zerar o fixado.
    owner_view = client.get(f"/api/v1/challenges/{created['id']}", headers=headers_a).json()
    assert owner_view["completed_count"] == 0
    assert owner_view["status"] == "active"


def test_leave_shared_challenge(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)
    invite = _share(client, headers_a, created["id"]).json()
    client.post(f"/api/v1/challenges/invites/{invite['id']}/accept", headers=headers_b)

    response = client.delete(
        f"/api/v1/challenges/{created['id']}/leave", headers=headers_b
    )

    assert response.status_code == 204
    assert client.get("/api/v1/challenges", headers=headers_b).json() == []
    assert (
        client.get(f"/api/v1/challenges/{created['id']}", headers=headers_b).status_code
        == 404
    )
    # O dono segue com o desafio e o placar volta a so ele.
    owner_view = client.get(f"/api/v1/challenges/{created['id']}", headers=headers_a).json()
    assert len(owner_view["participants"]) == 1


def test_leave_without_participating_returns_404(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    created = _create_challenge(client, headers_a)

    response = client.delete(
        f"/api/v1/challenges/{created['id']}/leave", headers=headers_b
    )

    assert response.status_code == 404


def test_owner_cancellation_propagates_to_participant(client: TestClient) -> None:
    headers_a = _auth_headers(client, email=EMAIL)
    headers_b = _auth_headers(client, email=OTHER_EMAIL, name="Bruno")
    _befriend(client, headers_a, headers_b)
    created = _create_challenge(client, headers_a)
    invite = _share(client, headers_a, created["id"]).json()
    client.post(f"/api/v1/challenges/invites/{invite['id']}/accept", headers=headers_b)

    client.post(f"/api/v1/challenges/{created['id']}/cancel", headers=headers_a)

    viewer_view = client.get(f"/api/v1/challenges/{created['id']}", headers=headers_b).json()
    assert viewer_view["status"] == "cancelled"
