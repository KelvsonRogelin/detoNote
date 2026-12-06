"""Testes do CRUD do catalogo no backoffice (jogos e plataformas).

Contrato verificado:
- as rotas exigem sessao de admin;
- criar/editar/excluir jogo persiste os campos e sincroniza plataformas;
- titulo e obrigatorio e slugs sao unicos (sufixo -2 em duplicidade);
- criar/editar/excluir oferta de afiliado (preco digitado convertido em centavos);
- criar/excluir plataforma, com nome obrigatorio e sem duplicidade (409).
"""

from datetime import date
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin import routes as admin_routes
from app.core.security import hash_password
from app.models import Game, GameOffer, Guide, Platform, User

ADMIN_EMAIL = "admin@gamehub.app"
ADMIN_PASSWORD = "adminSegura123"


def _image_bytes(image_format: str) -> bytes:
    image = Image.new("RGB", (60, 90), color=(30, 80, 120))
    buffer = BytesIO()
    image.save(buffer, format=image_format)
    return buffer.getvalue()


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


def _add_platform(db: Session, name: str) -> Platform:
    platform = Platform(name=name)
    db.add(platform)
    db.commit()
    db.refresh(platform)
    return platform


def _get_game(db: Session, slug: str) -> Game | None:
    return db.scalar(select(Game).where(Game.slug == slug))


def _add_games(db: Session, count: int, prefix: str = "Jogo") -> None:
    for index in range(1, count + 1):
        db.add(Game(title=f"{prefix} {index:03d}", slug=f"{prefix.lower()}-{index:03d}"))
    db.commit()


# ---------------------------------------------------------------------------
# Protecao por sessao
# ---------------------------------------------------------------------------


def test_games_page_requires_login(client: TestClient) -> None:
    response = client.get("/admin/jogos", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_game_delete_requires_login(client: TestClient, db_session: Session) -> None:
    game = Game(title="Celeste", slug="celeste")
    db_session.add(game)
    db_session.commit()

    response = client.post(f"/admin/jogos/{game.id}/excluir", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"
    assert db_session.get(Game, game.id) is not None


def test_platforms_page_requires_login(client: TestClient) -> None:
    response = client.get("/admin/plataformas", follow_redirects=False)

    assert response.status_code == 303


# ---------------------------------------------------------------------------
# Jogos
# ---------------------------------------------------------------------------


def test_create_game_persists_and_redirects(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)

    response = client.post(
        "/admin/jogos/novo",
        data={
            "title": "Hollow Knight",
            "genre": "Metroidvania",
            "developer": "Team Cherry",
            "release_date": "2017-02-24",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/admin/jogos?")
    assert "flash=" in location
    game = _get_game(db_session, "hollow-knight")
    assert game is not None
    assert game.title == "Hollow Knight"
    assert game.genre == "Metroidvania"
    assert game.developer == "Team Cherry"
    assert game.release_date.isoformat() == "2017-02-24"


def test_create_game_uploads_cover_and_marks_new_release(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", tmp_path)

    response = client.post(
        "/admin/jogos/novo",
        data={"title": "Jogo Novo", "release_date": date.today().isoformat()},
        files={"cover_file": ("capa.jpg", _image_bytes("JPEG"), "image/jpeg")},
        follow_redirects=False,
    )

    assert response.status_code == 303
    game = _get_game(db_session, "jogo-novo")
    assert game is not None
    assert game.is_new_release is True
    assert game.cover_url is not None
    assert game.cover_url.startswith("/static/img/games/")
    assert (tmp_path / game.cover_url.rsplit("/", 1)[-1]).is_file()


def test_create_game_rejects_non_image_upload(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", tmp_path)

    response = client.post(
        "/admin/jogos/novo",
        data={"title": "Jogo Novo"},
        files={"cover_file": ("capa.jpg", b"not an image", "image/jpeg")},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert "JPG, PNG ou WebP" in response.text
    assert _get_game(db_session, "jogo-novo") is None


def test_create_game_creates_cover_directory_when_missing(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _login_admin(client, db_session)
    covers = tmp_path / "games" / "capas"
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", covers)
    assert not covers.exists()

    response = client.post(
        "/admin/jogos/novo",
        data={"title": "Jogo Novo"},
        files={"cover_file": ("capa.png", _image_bytes("PNG"), "image/png")},
        follow_redirects=False,
    )

    assert response.status_code == 303
    game = _get_game(db_session, "jogo-novo")
    assert game is not None
    assert game.cover_url is not None
    assert covers.is_dir()
    assert (covers / game.cover_url.rsplit("/", 1)[-1]).is_file()


def test_edit_game_replaces_cover_file(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", tmp_path)

    client.post(
        "/admin/jogos/novo",
        data={"title": "Jogo Novo"},
        files={"cover_file": ("capa.jpg", _image_bytes("JPEG"), "image/jpeg")},
        follow_redirects=False,
    )
    game = _get_game(db_session, "jogo-novo")
    assert game is not None
    assert game.cover_url is not None
    old_cover = game.cover_url
    old_file = tmp_path / old_cover.rsplit("/", 1)[-1]
    assert old_file.is_file()

    response = client.post(
        f"/admin/jogos/{game.id}/editar",
        data={"title": "Jogo Novo"},
        files={"cover_file": ("nova.png", _image_bytes("PNG"), "image/png")},
        follow_redirects=False,
    )

    assert response.status_code == 303
    db_session.expire_all()
    updated = _get_game(db_session, "jogo-novo")
    assert updated is not None
    assert updated.cover_url is not None
    assert updated.cover_url != old_cover
    assert (tmp_path / updated.cover_url.rsplit("/", 1)[-1]).is_file()
    # A capa antiga sai do disco junto com a troca.
    assert not old_file.exists()


def test_delete_game_removes_uploaded_cover_file(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", tmp_path)

    client.post(
        "/admin/jogos/novo",
        data={"title": "Jogo Novo"},
        files={"cover_file": ("capa.jpg", _image_bytes("JPEG"), "image/jpeg")},
        follow_redirects=False,
    )
    game = _get_game(db_session, "jogo-novo")
    assert game is not None
    assert game.cover_url is not None
    cover_file = tmp_path / game.cover_url.rsplit("/", 1)[-1]
    assert cover_file.is_file()

    response = client.post(f"/admin/jogos/{game.id}/excluir", follow_redirects=False)

    assert response.status_code == 303
    assert not cover_file.exists()


def test_delete_game_keeps_cover_used_by_another_game(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", tmp_path)

    client.post(
        "/admin/jogos/novo",
        data={"title": "Jogo A"},
        files={"cover_file": ("capa.jpg", _image_bytes("JPEG"), "image/jpeg")},
        follow_redirects=False,
    )
    game = _get_game(db_session, "jogo-a")
    assert game is not None
    assert game.cover_url is not None
    cover_file = tmp_path / game.cover_url.rsplit("/", 1)[-1]
    assert cover_file.is_file()

    # Outro jogo reaproveita a mesma capa: o arquivo nao pode ser apagado.
    db_session.add(Game(title="Jogo B", slug="jogo-b", cover_url=game.cover_url))
    db_session.commit()

    client.post(f"/admin/jogos/{game.id}/excluir", follow_redirects=False)

    assert cover_file.is_file()


def test_delete_game_keeps_seed_cover_file(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _login_admin(client, db_session)
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", tmp_path)

    # Capa de exemplo versionada no repositorio (nome fora do padrao de upload).
    seeded = tmp_path / "hollow-knight.jpg"
    seeded.write_bytes(b"\xff\xd8\xff\xd9")
    game = Game(
        title="Hollow Knight",
        slug="hollow-knight",
        cover_url="/static/img/games/hollow-knight.jpg",
    )
    db_session.add(game)
    db_session.commit()

    client.post(f"/admin/jogos/{game.id}/excluir", follow_redirects=False)

    assert seeded.is_file()


def test_create_game_requires_title(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)

    response = client.post("/admin/jogos/novo", data={"title": "   "}, follow_redirects=False)

    assert response.status_code == 400
    assert db_session.scalar(select(Game.id)) is None


def test_create_game_generates_unique_slug(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)

    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)

    assert _get_game(db_session, "celeste") is not None
    assert _get_game(db_session, "celeste-2") is not None


def test_create_game_links_platforms(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    switch = _add_platform(db_session, "Nintendo Switch")
    pc = _add_platform(db_session, "PC")

    client.post(
        "/admin/jogos/novo",
        data={"title": "Zelda", "platform_ids": [switch.id, pc.id]},
        follow_redirects=False,
    )

    game = _get_game(db_session, "zelda")
    assert game is not None
    assert {gp.platform_id for gp in game.platforms} == {switch.id, pc.id}


def test_edit_game_updates_fields_and_platforms(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    switch = _add_platform(db_session, "Nintendo Switch")
    pc = _add_platform(db_session, "PC")
    client.post(
        "/admin/jogos/novo",
        data={"title": "Zelda", "genre": "Aventura", "platform_ids": [switch.id]},
        follow_redirects=False,
    )
    game = _get_game(db_session, "zelda")
    assert game is not None

    response = client.post(
        f"/admin/jogos/{game.id}/editar",
        data={"title": "Zelda BOTW", "genre": "Aventura", "platform_ids": [pc.id]},
        follow_redirects=False,
    )

    assert response.status_code == 303
    db_session.expire_all()
    updated = _get_game(db_session, "zelda-botw")
    assert updated is not None
    assert updated.title == "Zelda BOTW"
    assert {gp.platform_id for gp in updated.platforms} == {pc.id}


def test_edit_game_requires_title(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None

    response = client.post(
        f"/admin/jogos/{game.id}/editar",
        data={"title": "   "},
        follow_redirects=False,
    )

    assert response.status_code == 400


def test_delete_game_removes_it(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None

    response = client.post(f"/admin/jogos/{game.id}/excluir", follow_redirects=False)

    assert response.status_code == 303
    db_session.expire_all()
    assert db_session.get(Game, game.id) is None


def test_games_search_filters_by_title(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Zelda"}, follow_redirects=False)
    client.post("/admin/jogos/novo", data={"title": "Mario"}, follow_redirects=False)

    response = client.get("/admin/jogos", params={"q": "zel"})

    assert response.status_code == 200
    assert "Zelda" in response.text
    assert "Mario" not in response.text


def test_games_page_paginates_results(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    total = admin_routes.GAMES_PAGE_SIZE + 5
    _add_games(db_session, total)

    first = client.get("/admin/jogos")

    assert first.status_code == 200
    assert f"{total} jogos" in first.text
    assert "página 1 de 2" in first.text
    assert "Jogo 001" in first.text
    assert f"Jogo {admin_routes.GAMES_PAGE_SIZE:03d}" in first.text
    assert f"Jogo {admin_routes.GAMES_PAGE_SIZE + 1:03d}" not in first.text

    second = client.get("/admin/jogos", params={"page": 2})

    assert f"Jogo {admin_routes.GAMES_PAGE_SIZE + 1:03d}" in second.text
    assert "página 2 de 2" in second.text
    assert "Jogo 001" not in second.text


def test_games_page_clamps_page_out_of_range(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    _add_games(db_session, admin_routes.GAMES_PAGE_SIZE + 5)

    too_high = client.get("/admin/jogos", params={"page": 99})
    assert "página 2 de 2" in too_high.text

    too_low = client.get("/admin/jogos", params={"page": 0})
    assert "página 1 de 2" in too_low.text


def test_games_page_pagination_keeps_search_filter(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    _add_games(db_session, admin_routes.GAMES_PAGE_SIZE + 5, prefix="Zelda")
    _add_games(db_session, 3, prefix="Mario")

    response = client.get("/admin/jogos", params={"q": "zel"})

    assert "Zelda 001" in response.text
    assert "Mario 001" not in response.text
    assert "página 1 de 2" in response.text
    assert "q=zel" in response.text


# ---------------------------------------------------------------------------
# Ofertas de afiliado
# ---------------------------------------------------------------------------


def _add_offer(
    db: Session,
    game: Game,
    *,
    store: str = "Loja Parceira",
    url: str = "https://loja.example.com/jogo",
    price_cents: int | None = 19990,
) -> GameOffer:
    offer = GameOffer(game=game, store=store, url=url, price_cents=price_cents)
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return offer


def test_create_offer_persists_and_parses_price(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Hollow Knight"}, follow_redirects=False)
    game = _get_game(db_session, "hollow-knight")
    assert game is not None

    response = client.post(
        f"/admin/jogos/{game.id}/ofertas",
        data={
            "store": "Loja Parceira",
            "url": "https://loja.example.com/hk",
            "price": "199,90",
            "currency": "BRL",
            "edition": "Deluxe",
            "position": "1",
            "is_active": "on",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].startswith(f"/admin/jogos/{game.id}/editar")
    db_session.expire_all()
    offer = db_session.scalar(select(GameOffer).where(GameOffer.game_id == game.id))
    assert offer is not None
    assert offer.store == "Loja Parceira"
    assert offer.price_cents == 19990
    assert offer.edition == "Deluxe"
    assert offer.is_active is True


def test_create_offer_requires_store_and_url(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None

    response = client.post(
        f"/admin/jogos/{game.id}/ofertas",
        data={"store": "   ", "url": "   "},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert db_session.scalar(select(GameOffer.id)) is None


def test_update_offer_persists_changes(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None
    offer = _add_offer(db_session, game)

    response = client.post(
        f"/admin/ofertas/{offer.id}/editar",
        data={
            "store": "Loja Nova",
            "url": "https://nova.example.com/celeste",
            "price": "99,50",
            "currency": "brl",
            "position": "2",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    db_session.expire_all()
    updated = db_session.get(GameOffer, offer.id)
    assert updated is not None
    assert updated.store == "Loja Nova"
    assert updated.price_cents == 9950
    assert updated.currency == "BRL"
    # Checkbox ausente desativa a oferta.
    assert updated.is_active is False


def test_delete_offer_removes_it(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None
    offer = _add_offer(db_session, game)

    response = client.post(f"/admin/ofertas/{offer.id}/excluir", follow_redirects=False)

    assert response.status_code == 303
    db_session.expire_all()
    assert db_session.get(GameOffer, offer.id) is None


def test_edit_game_form_lists_offers(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None
    _add_offer(db_session, game, store="Loja Editável")

    response = client.get(f"/admin/jogos/{game.id}/editar")

    assert response.status_code == 200
    assert "Loja Editável" in response.text
    assert "Ofertas de afiliado" in response.text


# ---------------------------------------------------------------------------
# Plataformas
# ---------------------------------------------------------------------------


def test_create_platform_persists(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)

    response = client.post(
        "/admin/plataformas",
        data={"name": "PlayStation 5", "manufacturer": "Sony"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    platform = db_session.scalar(select(Platform).where(Platform.name == "PlayStation 5"))
    assert platform is not None
    assert platform.manufacturer == "Sony"


def test_create_platform_requires_name(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)

    response = client.post("/admin/plataformas", data={"name": "  "}, follow_redirects=False)

    assert response.status_code == 400
    assert db_session.scalar(select(Platform.id)) is None


def test_create_platform_rejects_duplicate(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    _add_platform(db_session, "Nintendo Switch")

    response = client.post(
        "/admin/plataformas",
        data={"name": "nintendo switch"},
        follow_redirects=False,
    )

    assert response.status_code == 409


def test_delete_platform_removes_it(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    platform = _add_platform(db_session, "PC")

    response = client.post(f"/admin/plataformas/{platform.id}/excluir", follow_redirects=False)

    assert response.status_code == 303
    db_session.expire_all()
    assert db_session.get(Platform, platform.id) is None


# ---------------------------------------------------------------------------
# Feedback das acoes (aviso de sucesso e confirmacao de exclusao)
# ---------------------------------------------------------------------------


def _follow(client: TestClient, response) -> str:
    """Abre a pagina de destino do redirecionamento e devolve o HTML."""
    page = client.get(response.headers["location"])
    assert page.status_code == 200
    return page.text


def test_create_game_shows_success_message(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)

    response = client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)

    assert "Jogo cadastrado com sucesso." in _follow(client, response)


def test_edit_game_shows_success_message(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None

    response = client.post(
        f"/admin/jogos/{game.id}/editar",
        data={"title": "Celeste 2"},
        follow_redirects=False,
    )

    assert "Alterações do jogo salvas com sucesso." in _follow(client, response)


def test_delete_game_shows_success_message(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    client.post("/admin/jogos/novo", data={"title": "Celeste"}, follow_redirects=False)
    game = _get_game(db_session, "celeste")
    assert game is not None

    response = client.post(f"/admin/jogos/{game.id}/excluir", follow_redirects=False)

    assert "Jogo excluído." in _follow(client, response)


def test_create_platform_shows_success_message(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)

    response = client.post("/admin/plataformas", data={"name": "PC"}, follow_redirects=False)

    assert "Plataforma cadastrada com sucesso." in _follow(client, response)


def test_invalid_section_submission_shows_error_message(
    client: TestClient,
    db_session: Session,
) -> None:
    _login_admin(client, db_session)
    game = Game(title="Celeste", slug="celeste")
    db_session.add(game)
    db_session.commit()
    guide = Guide(game_id=game.id, title="Detonado", slug="detonado")
    db_session.add(guide)
    db_session.commit()

    response = client.post(
        f"/admin/guias/{guide.id}/secoes",
        data={"title": "  ", "content": "  "},
        follow_redirects=False,
    )

    assert "Informe o título e o conteúdo da seção." in _follow(client, response)


def test_delete_forms_require_permanent_confirmation(client: TestClient, db_session: Session) -> None:
    _login_admin(client, db_session)
    db_session.add(Game(title="Celeste", slug="celeste"))
    db_session.add(Platform(name="PC"))
    db_session.commit()

    games_page = client.get("/admin/jogos").text
    platforms_page = client.get("/admin/plataformas").text

    # O formulario abre o dialogo proprio e o layout avisa que a acao e permanente.
    assert "data-confirm=" in games_page
    assert "onsubmit=" not in games_page
    assert "Esta ação é permanente e não pode ser desfeita." in games_page
    assert "data-confirm=" in platforms_page
    assert "onsubmit=" not in platforms_page
