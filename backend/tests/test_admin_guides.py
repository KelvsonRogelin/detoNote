"""Testes do CRUD de guias e secoes no backoffice."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Game,
    Guide,
    GuideSection,
    GuideStatus,
    GuideType,
    SpoilerLevel,
    User,
)

ADMIN_EMAIL = "guide-admin@detonote.test"
ADMIN_PASSWORD = "adminSegura123"


def _login_admin(client: TestClient, db_session: Session) -> None:
    db_session.add(
        User(
            name="Admin",
            email=ADMIN_EMAIL,
            password_hash=hash_password(ADMIN_PASSWORD),
            is_admin=True,
        )
    )
    db_session.commit()
    response = client.post(
        "/admin/login",
        data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 303


def _add_game(db_session: Session) -> Game:
    game = Game(title="Celeste", slug="celeste")
    db_session.add(game)
    db_session.commit()
    db_session.refresh(game)
    return game


def test_guides_page_requires_admin(client: TestClient) -> None:
    response = client.get("/admin/guias", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_create_guide_persists_metadata(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    game = _add_game(db_session)

    response = client.post(
        "/admin/guias/novo",
        data={
            "game_id": str(game.id),
            "title": "Guia de Celeste",
            "type": GuideType.WALKTHROUGH.value,
            "summary": "Resumo",
            "spoiler_level": SpoilerLevel.LIGHT.value,
            "guide_status": GuideStatus.DRAFT.value,
            "source": "Equipe DetoNOTE",
            "license": "Conteúdo próprio",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    guide = db_session.scalar(select(Guide).where(Guide.slug == "guia-de-celeste"))
    assert guide is not None
    assert guide.game_id == game.id
    assert guide.type is GuideType.WALKTHROUGH
    assert guide.spoiler_level is SpoilerLevel.LIGHT
    assert guide.status is GuideStatus.DRAFT
    assert guide.source == "Equipe DetoNOTE"


def test_guide_form_and_list_show_edit_actions(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    game = _add_game(db_session)
    guide = Guide(game_id=game.id, title="Detonado", slug="detonado")
    db_session.add(guide)
    db_session.commit()

    form = client.get(f"/admin/guias/{guide.id}/editar")
    listing = client.get("/admin/guias")

    assert form.status_code == 200
    assert "Adicionar seção" in form.text
    assert listing.status_code == 200
    assert f"/admin/guias/{guide.id}/editar" in listing.text


def test_sections_can_be_created_updated_reordered_and_deleted(
    client: TestClient,
    db_session: Session,
) -> None:
    _login_admin(client, db_session)
    game = _add_game(db_session)
    guide = Guide(game_id=game.id, title="Detonado", slug="detonado")
    guide.sections.extend(
        [
            GuideSection(title="Primeira", position=1, content="Conteúdo 1"),
            GuideSection(title="Segunda", position=2, content="Conteúdo 2"),
        ]
    )
    db_session.add(guide)
    db_session.commit()
    first, second = guide.sections

    created = client.post(
        f"/admin/guias/{guide.id}/secoes",
        data={"title": "Nova no início", "content": "Conteúdo novo", "position": "1"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    db_session.expire_all()
    sections = list(
        db_session.scalars(
            select(GuideSection)
            .where(GuideSection.guide_id == guide.id)
            .order_by(GuideSection.position)
        ).all()
    )
    inserted = sections[0]
    assert [section.title for section in sections] == ["Nova no início", "Primeira", "Segunda"]

    updated = client.post(
        f"/admin/guias/{guide.id}/secoes/{inserted.id}/editar",
        data={"title": "Nova no fim", "content": "Conteúdo editado", "position": "3"},
        follow_redirects=False,
    )
    assert updated.status_code == 303
    db_session.expire_all()
    sections = list(
        db_session.scalars(
            select(GuideSection)
            .where(GuideSection.guide_id == guide.id)
            .order_by(GuideSection.position)
        ).all()
    )
    assert [section.title for section in sections] == ["Primeira", "Segunda", "Nova no fim"]
    assert sections[-1].content == "Conteúdo editado"

    deleted = client.post(
        f"/admin/guias/{guide.id}/secoes/{second.id}/excluir",
        follow_redirects=False,
    )
    assert deleted.status_code == 303
    db_session.expire_all()
    remaining = list(
        db_session.scalars(
            select(GuideSection)
            .where(GuideSection.guide_id == guide.id)
            .order_by(GuideSection.position)
        ).all()
    )
    assert [section.title for section in remaining] == ["Primeira", "Nova no fim"]
    assert [section.position for section in remaining] == [1, 2]
    assert db_session.get(GuideSection, first.id) is not None


def test_guide_can_be_updated_and_deleted(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    game = _add_game(db_session)
    guide = Guide(game_id=game.id, title="Rascunho", slug="rascunho")
    db_session.add(guide)
    db_session.commit()

    response = client.post(
        f"/admin/guias/{guide.id}/editar",
        data={
            "game_id": str(game.id),
            "title": "Guia publicado",
            "guide_type": GuideType.BOSS.value,
            "spoiler_level": SpoilerLevel.FULL.value,
            "guide_status": GuideStatus.PUBLISHED.value,
            "summary": "Atualizado",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    db_session.expire_all()
    updated = db_session.scalar(select(Guide).where(Guide.slug == "guia-publicado"))
    assert updated is not None
    assert updated.status is GuideStatus.PUBLISHED
    assert updated.type is GuideType.BOSS
    assert updated.spoiler_level is SpoilerLevel.FULL

    deleted = client.post(f"/admin/guias/{updated.id}/excluir", follow_redirects=False)
    assert deleted.status_code == 303
    db_session.expire_all()
    assert db_session.get(Guide, updated.id) is None


def test_guide_save_and_delete_show_feedback(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    game = _add_game(db_session)

    created = client.post(
        "/admin/guias/novo",
        data={"game_id": str(game.id), "title": "Detonado de Celeste"},
        follow_redirects=False,
    )
    assert "Guia criado com sucesso." in client.get(created.headers["location"]).text

    guide = db_session.scalar(select(Guide).where(Guide.slug == "detonado-de-celeste"))
    assert guide is not None

    updated = client.post(
        f"/admin/guias/{guide.id}/editar",
        data={"game_id": str(game.id), "title": "Detonado de Celeste 2"},
        follow_redirects=False,
    )
    assert "Guia atualizado com sucesso." in client.get(updated.headers["location"]).text

    deleted = client.post(f"/admin/guias/{guide.id}/excluir", follow_redirects=False)
    assert "Guia excluído." in client.get(deleted.headers["location"]).text
