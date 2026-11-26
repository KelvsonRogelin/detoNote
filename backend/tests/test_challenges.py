"""Testes dos desafios (`/api/v1/challenges`) e do check-in diario (`/api/v1/checkins`).

Contrato verificado:
- exige autenticacao (401 sem token);
- o desafio nasce hoje, com prazo calculado pela unidade escolhida;
- o progresso e derivado da biblioteca (jogos concluidos dentro do periodo);
- o status e recalculado a cada listagem (concluido / nao cumprido);
- cancelar e remover respeitam o dono do desafio (404 para terceiros);
- o check-in do dia e idempotente e alimenta a sequencia (streak).
"""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.challenges import compute_end_date, today
from app.models import ChallengeUnit, Game

EMAIL = "ana@gamehub.app"
PASSWORD = "senhaSegura123"
NAME = "Ana Jogadora"

OTHER_EMAIL = "bruno@gamehub.app"


def _auth_headers(client: TestClient, *, email: str = EMAIL, name: str = NAME) -> dict[str, str]:
    token = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": PASSWORD},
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
