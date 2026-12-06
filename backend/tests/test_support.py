"""Testes do recurso de Suporte (API, portal e backoffice).

Contrato verificado:
- API: usuario autenticado abre e lista os proprios chamados (bug/pedido/duvida);
- Portal: /suporte abre chamado com validacao e aceita um anexo de imagem;
- Backoffice: caixa de entrada com filtros, detalhe e mudanca de status.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import uploads
from app.core.security import hash_password
from app.models import SupportRequest, SupportRequestStatus, SupportRequestType, User

PASSWORD = "senha12345"
ADMIN_EMAIL = "admin@gamehub.app"
ADMIN_PASSWORD = "adminSegura123"


def _auth_headers(
    client: TestClient, *, email: str = "ana@gamehub.app", name: str = "Ana Jogadora"
) -> dict[str, str]:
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


def _add_user(
    db: Session,
    *,
    email: str = "ana@example.com",
    name: str = "Ana Jogadora",
    username: str | None = None,
    password: str = PASSWORD,
    is_admin: bool = False,
) -> User:
    user = User(
        name=name,
        username=email.split("@")[0] if username is None else username,
        email=email,
        password_hash=hash_password(password),
        is_admin=is_admin,
        # Marca o onboarding como visto para o jogador nao ser redirecionado
        # a /bem-vindo nas paginas autenticadas (testes focam no suporte).
        onboarding_seen_at=datetime.now(UTC),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _player_login(client: TestClient, *, email: str = "ana@example.com", password: str = PASSWORD):
    return client.post(
        "/entrar", data={"email": email, "password": password}, follow_redirects=False
    )


def _add_ticket(db: Session, user: User, **kwargs) -> SupportRequest:
    data = {
        "type": SupportRequestType.BUG,
        "subject": "Assunto do chamado",
        "message": "Descricao detalhada do chamado.",
    }
    data.update(kwargs)
    ticket = SupportRequest(user_id=user.id, **data)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@pytest.fixture()
def attachment_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Isola os anexos de suporte em uma pasta temporaria por teste."""
    monkeypatch.setattr(uploads, "SUPPORT_ATTACHMENT_DIRECTORY", tmp_path)
    return tmp_path


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


def test_api_list_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/support").status_code == 401


def test_api_create_bug_request(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/support",
        data={
            "type": "bug",
            "subject": "Erro ao salvar progresso",
            "message": "A tela quebra sempre que tento salvar o progresso.",
        },
        headers=headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["type"] == "bug"
    assert body["type_label"] == "Relatar bug"
    assert body["status"] == "open"
    assert body["status_label"] == "Aberto"
    assert body["attachment_url"] is None
    assert body["admin_note"] is None


def test_api_create_game_request(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/support",
        data={
            "type": "game_request",
            "subject": "Incluir Celeste",
            "message": "Gostaria de ver Celeste no catalogo do app.",
        },
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["type_label"] == "Inclusão de jogo"


def test_api_create_question_request(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/support",
        data={
            "type": "question",
            "subject": "Dúvida sobre o progresso",
            "message": "O progresso sincroniza entre o app e o portal?",
        },
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["type_label"] == "Dúvidas ou sugestões"


def test_api_create_bug_request_with_attachment(
    client: TestClient, attachment_dir: Path
) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/support",
        data={
            "type": "bug",
            "subject": "Print do erro",
            "message": "Segue o print da tela de erro.",
        },
        files={"attachment": ("print.png", b"\x89PNG\r\n\x1a\nconteudo-fake", "image/png")},
        headers=headers,
    )

    assert response.status_code == 201
    attachment_url = response.json()["attachment_url"]
    assert attachment_url is not None
    assert attachment_url.startswith("/static/img/support/")
    assert attachment_url.endswith(".png")
    assert len(list(attachment_dir.iterdir())) == 1


def test_api_rejects_invalid_attachment(client: TestClient, attachment_dir: Path) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/support",
        data={
            "type": "bug",
            "subject": "Arquivo estranho",
            "message": "Anexei um arquivo que nao e imagem.",
        },
        files={"attachment": ("nota.txt", b"apenas texto", "text/plain")},
        headers=headers,
    )

    assert response.status_code == 400
    assert "JPG" in response.json()["detail"]


def test_api_rejects_short_fields(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/support",
        data={"type": "bug", "subject": "ab", "message": "curto"},
        headers=headers,
    )

    assert response.status_code == 422


def test_api_rejects_unknown_type(client: TestClient) -> None:
    headers = _auth_headers(client)

    response = client.post(
        "/api/v1/support",
        data={
            "type": "outro",
            "subject": "Assunto valido",
            "message": "Descricao com tamanho suficiente.",
        },
        headers=headers,
    )

    assert response.status_code == 422


def test_api_list_only_returns_own_requests(client: TestClient) -> None:
    headers_a = _auth_headers(client, email="ana@gamehub.app", name="Ana")
    headers_b = _auth_headers(client, email="bruno@gamehub.app", name="Bruno")

    client.post(
        "/api/v1/support",
        data={"type": "bug", "subject": "Bug da Ana", "message": "Descricao detalhada do bug."},
        headers=headers_a,
    )
    client.post(
        "/api/v1/support",
        data={
            "type": "game_request",
            "subject": "Pedido do Bruno",
            "message": "Descricao detalhada do pedido.",
        },
        headers=headers_b,
    )

    mine = client.get("/api/v1/support", headers=headers_a).json()

    assert len(mine) == 1
    assert mine[0]["subject"] == "Bug da Ana"


# ---------------------------------------------------------------------------
# Portal
# ---------------------------------------------------------------------------


def test_support_page_requires_login(client: TestClient) -> None:
    response = client.get("/suporte", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/entrar?next=")


def test_profile_shows_support_shortcuts(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _player_login(client)

    response = client.get("/perfil")

    assert response.status_code == 200
    assert "/suporte?tipo=bug" in response.text
    assert "/suporte?tipo=game_request" in response.text
    assert "/suporte?tipo=question" in response.text


def test_support_page_renders_form(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _player_login(client)

    response = client.get("/suporte")

    assert response.status_code == 200
    assert 'action="/suporte"' in response.text
    assert 'enctype="multipart/form-data"' in response.text
    assert 'name="attachment"' in response.text
    assert "Relatar bug" in response.text
    assert "Inclusão de jogo" in response.text
    assert "Dúvidas ou sugestões" in response.text


def test_support_page_prefills_game_request(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _player_login(client)

    response = client.get(
        "/suporte",
        params={"tipo": "game_request", "jogo": "Super Mario World"},
    )

    assert response.status_code == 200
    assert '<option value="game_request" selected>' in response.text
    assert 'value="Incluir jogo: Super Mario World"' in response.text
    assert (
        "Gostaria de solicitar a inclusão do jogo Super Mario World "
        "no catálogo do DetoNOTE."
    ) in response.text


def test_support_submit_creates_ticket(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    _player_login(client)

    response = client.post(
        "/suporte",
        data={"type": "bug", "subject": "Erro no login", "message": "Nao consigo entrar no app."},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/suporte?enviado=ok"

    ticket = db_session.scalar(
        select(SupportRequest).where(SupportRequest.user_id == user.id)
    )
    assert ticket is not None
    assert ticket.type == SupportRequestType.BUG
    assert ticket.status == SupportRequestStatus.OPEN
    assert ticket.attachment_url is None


def test_support_submit_keeps_attachment(
    client: TestClient, db_session: Session, attachment_dir: Path
) -> None:
    user = _add_user(db_session)
    _player_login(client)

    response = client.post(
        "/suporte",
        data={"type": "bug", "subject": "Bug com print", "message": "Segue o print do erro."},
        files={"attachment": ("print.jpg", b"\xff\xd8\xff\xd9", "image/jpeg")},
        follow_redirects=False,
    )

    assert response.status_code == 303

    ticket = db_session.scalar(
        select(SupportRequest).where(SupportRequest.user_id == user.id)
    )
    assert ticket is not None
    assert ticket.attachment_url is not None
    assert ticket.attachment_url.endswith(".jpg")
    assert len(list(attachment_dir.iterdir())) == 1


def test_support_submit_rejects_invalid_attachment(
    client: TestClient, db_session: Session, attachment_dir: Path
) -> None:
    _add_user(db_session)
    _player_login(client)

    response = client.post(
        "/suporte",
        data={"type": "bug", "subject": "Arquivo estranho", "message": "Anexo que nao e imagem."},
        files={"attachment": ("nota.txt", b"apenas texto", "text/plain")},
    )

    assert response.status_code == 400
    assert "JPG" in response.text


def test_support_submit_validates_subject(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _player_login(client)

    response = client.post(
        "/suporte",
        data={"type": "bug", "subject": "ab", "message": "Descricao detalhada o suficiente."},
    )

    assert response.status_code == 400
    assert "Descreva o assunto" in response.text


def test_support_submit_validates_message(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _player_login(client)

    response = client.post(
        "/suporte",
        data={"type": "game_request", "subject": "Pedido valido", "message": "curto"},
    )

    assert response.status_code == 400
    assert "Detalhe sua solicitação" in response.text


# ---------------------------------------------------------------------------
# Backoffice
# ---------------------------------------------------------------------------


def _admin_login(client: TestClient, db: Session):
    _add_user(db, email=ADMIN_EMAIL, name="Admin", password=ADMIN_PASSWORD, is_admin=True)
    return client.post(
        "/admin/login",
        data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )


def test_admin_support_requires_login(client: TestClient) -> None:
    response = client.get("/admin/suporte", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_admin_support_lists_tickets(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    _add_ticket(db_session, user, subject="Chamado visivel no backoffice")
    _admin_login(client, db_session)

    response = client.get("/admin/suporte")

    assert response.status_code == 200
    assert "Chamado visivel no backoffice" in response.text
    assert "ana@example.com" in response.text


def test_admin_support_filters_by_type(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    _add_ticket(db_session, user, type=SupportRequestType.BUG, subject="Um bug reportado")
    _add_ticket(
        db_session, user, type=SupportRequestType.GAME_REQUEST, subject="Um pedido de jogo"
    )
    _admin_login(client, db_session)

    response = client.get("/admin/suporte", params={"support_type": "game_request"})

    assert response.status_code == 200
    assert "Um pedido de jogo" in response.text
    assert "Um bug reportado" not in response.text


def test_admin_support_detail_shows_message(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    ticket = _add_ticket(db_session, user, message="Mensagem completa do jogador.")
    _admin_login(client, db_session)

    response = client.get(f"/admin/suporte/{ticket.id}")

    assert response.status_code == 200
    assert "Mensagem completa do jogador." in response.text


def test_admin_support_detail_shows_attachment(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    ticket = _add_ticket(db_session, user, attachment_url="/static/img/support/print.png")
    _admin_login(client, db_session)

    response = client.get(f"/admin/suporte/{ticket.id}")

    assert response.status_code == 200
    assert "/static/img/support/print.png" in response.text


def test_admin_support_update_status_and_note(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    ticket = _add_ticket(db_session, user)
    _admin_login(client, db_session)

    response = client.post(
        f"/admin/suporte/{ticket.id}",
        data={"status": "in_review", "admin_note": "Verificando com o time."},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].startswith(f"/admin/suporte/{ticket.id}")

    db_session.refresh(ticket)
    assert ticket.status == SupportRequestStatus.IN_REVIEW
    assert ticket.admin_note == "Verificando com o time."


def test_admin_support_update_to_in_progress(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    ticket = _add_ticket(db_session, user)
    _admin_login(client, db_session)

    response = client.post(
        f"/admin/suporte/{ticket.id}",
        data={"status": "in_progress", "admin_note": "Time trabalhando no chamado."},
        follow_redirects=False,
    )

    assert response.status_code == 303
    db_session.refresh(ticket)
    assert ticket.status == SupportRequestStatus.IN_PROGRESS
    assert ticket.status.label == "Em andamento"
