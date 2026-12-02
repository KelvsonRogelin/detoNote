"""Testes da publicacao do APK de release pelo backoffice.

Contrato verificado:
- as rotas exigem sessao de admin;
- um upload valido grava o arquivo, registra a versao e alimenta /baixar;
- arquivo que nao e APK ou versao vazia sao recusados sem publicar nada;
- um novo upload atualiza o registro unico em vez de duplicar.
"""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import releases as core_releases
from app.core.security import hash_password
from app.models import AppRelease, User

ADMIN_EMAIL = "admin@gamehub.app"
ADMIN_PASSWORD = "adminSegura123"

# Todo APK e um ZIP: os primeiros bytes precisam ser a assinatura "PK".
FAKE_APK = b"PK\x03\x04" + b"detonote" * 8
APK_MIME = "application/vnd.android.package-archive"


def _login_admin(client: TestClient, db_session: Session) -> None:
    user = User(
        name="Admin",
        email=ADMIN_EMAIL,
        password_hash=hash_password(ADMIN_PASSWORD),
        is_admin=True,
    )
    db_session.add(user)
    db_session.commit()
    response = client.post(
        "/admin/login",
        data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 303


def _only_release(db: Session) -> AppRelease | None:
    return db.scalars(select(AppRelease)).first()


def _post_apk(client: TestClient, version: str, content: bytes = FAKE_APK, filename: str = "app.apk"):
    return client.post(
        "/admin/app",
        data={"version": version},
        files={"apk_file": (filename, content, APK_MIME)},
        follow_redirects=False,
    )


def test_app_page_requires_admin(client: TestClient) -> None:
    response = client.get("/admin/app", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_upload_publishes_apk(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(core_releases, "APK_DIRECTORY", tmp_path)

    response = _post_apk(client, "0.1.6")

    assert response.status_code == 303
    assert (tmp_path / "detonote.apk").read_bytes() == FAKE_APK

    release = _only_release(db_session)
    assert release is not None
    assert release.version == "0.1.6"
    assert release.size_bytes == len(FAKE_APK)
    assert release.uploaded_by == "Admin"
    assert len(release.sha256) == 64

    # A pagina publica passa a apontar para a versao recem-publicada.
    assert "/static/downloads/detonote.apk?v=0.1.6" in client.get("/baixar").text

    # E a propria tela do backoffice exibe o APK publicado.
    page = client.get("/admin/app")
    assert page.status_code == 200
    assert "0.1.6" in page.text


def test_upload_rejects_non_apk(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(core_releases, "APK_DIRECTORY", tmp_path)

    response = _post_apk(client, "0.1.6", content=b"isto nao e um apk")

    assert response.status_code == 400
    assert "APK válido" in response.text
    assert _only_release(db_session) is None
    assert not (tmp_path / "detonote.apk").exists()


def test_upload_requires_version(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(core_releases, "APK_DIRECTORY", tmp_path)

    response = _post_apk(client, "   ")

    assert response.status_code == 400
    assert "versão" in response.text
    assert _only_release(db_session) is None


def test_second_upload_updates_single_release(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(core_releases, "APK_DIRECTORY", tmp_path)

    _post_apk(client, "0.1.6")
    _post_apk(client, "0.1.7")

    releases = db_session.scalars(select(AppRelease)).all()
    assert len(releases) == 1
    assert releases[0].version == "0.1.7"
