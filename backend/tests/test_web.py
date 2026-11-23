"""Testes do portal web.

W1: landing e pagina de download.
W2: catalogo de jogos (lista, busca/filtros e detalhe).
W3: detonados publicos (lista e leitura por secoes).
W4: conta do jogador (cadastro, login, perfil).
W5: Minha Biblioteca (paridade com o app mobile).
"""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Game,
    GameOffer,
    GamePlatform,
    GameStatus,
    Guide,
    GuideSection,
    GuideStatus,
    GuideType,
    Platform,
    Priority,
    SpoilerLevel,
    User,
    UserGame,
)


def _add_game(
    db: Session,
    *,
    title: str = "Celeste",
    slug: str = "celeste",
    is_new_release: bool = False,
) -> Game:
    game = Game(title=title, slug=slug, genre="Plataforma", is_new_release=is_new_release)
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def _add_guide(
    db: Session,
    game: Game,
    *,
    title: str = "Detonado de Celeste",
    slug: str = "detonado-celeste",
    status: GuideStatus = GuideStatus.PUBLISHED,
    spoiler_level: SpoilerLevel = SpoilerLevel.NONE,
    sections: tuple[tuple[str, str], ...] = (),
) -> Guide:
    guide = Guide(
        game_id=game.id,
        title=title,
        slug=slug,
        status=status,
        type=GuideType.WALKTHROUGH,
        spoiler_level=spoiler_level,
        summary="Resumo de demonstração.",
    )
    for position, (section_title, content) in enumerate(sections, start=1):
        guide.sections.append(
            GuideSection(title=section_title, position=position, content=content)
        )
    db.add(guide)
    db.commit()
    db.refresh(guide)
    return guide


def test_landing_renders_without_games(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "DetoNOTE" in response.text
    assert "Nenhum jogo cadastrado" in response.text


def test_landing_lists_featured_games(client: TestClient, db_session: Session) -> None:
    platform = Platform(name="Nintendo Switch", manufacturer="Nintendo")
    db_session.add(platform)
    db_session.flush()

    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    game.platforms.append(GamePlatform(platform_id=platform.id))
    db_session.commit()

    response = client.get("/")

    assert response.status_code == 200
    assert "Hollow Knight" in response.text
    assert "Nintendo Switch" in response.text


def test_landing_shows_personal_dashboard_for_logged_in_player(
    client: TestClient,
    db_session: Session,
) -> None:
    player = _add_user(db_session)
    playing = _add_game(db_session, title="Hades", slug="hades")
    wishlist = _add_game(db_session, title="Celeste", slug="celeste")
    unrelated = _add_game(db_session, title="Sekiro", slug="sekiro")
    db_session.add_all(
        [
            UserGame(user_id=player.id, game_id=playing.id, status=GameStatus.PLAYING, progress=50),
            UserGame(
                user_id=player.id,
                game_id=wishlist.id,
                status=GameStatus.WANT_TO_PLAY,
                progress=0,
            ),
        ]
    )
    db_session.commit()
    _add_guide(db_session, playing, title="Guia de Hades", slug="guia-hades")
    _add_guide(db_session, unrelated, title="Guia de Sekiro", slug="guia-sekiro")
    _login(client)

    response = client.get("/")

    assert response.status_code == 200
    assert "Olá, Ana." in response.text
    assert "Em andamento" in response.text
    assert "Hades" in response.text
    assert "Celeste" in response.text
    assert "Guia de Hades" in response.text
    assert "Guia de Sekiro" not in response.text
    assert "Destaques do catálogo" not in response.text


def test_landing_counts_published_guides(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    db_session.add(
        Guide(
            game_id=game.id,
            title="Detonado de Celeste",
            slug="detonado-celeste",
            status=GuideStatus.PUBLISHED,
        )
    )
    db_session.add(
        Guide(game_id=game.id, title="Rascunho", slug="rascunho", status=GuideStatus.DRAFT)
    )
    db_session.commit()

    response = client.get("/")

    assert response.status_code == 200
    # Apenas o guia publicado e contado (o rascunho nao).
    assert ">1</dt>" in response.text


def test_download_page_renders_with_qr(client: TestClient) -> None:
    response = client.get("/baixar")

    assert response.status_code == 200
    assert "Baixar o app" in response.text
    assert "<svg" in response.text
    assert "/static/downloads/gamehub.apk" in response.text


def test_download_page_shows_absolute_url(client: TestClient) -> None:
    response = client.get("/baixar")

    assert response.status_code == 200
    # O QR Code precisa apontar para uma URL absoluta (ex.: http://testserver/...).
    assert "http://testserver/static/downloads/gamehub.apk" in response.text


def test_static_apk_route_is_mounted(client: TestClient) -> None:
    # Confirma que o mount /static esta ativo. O APK e gitignored, entao em alguns
    # ambientes ele pode nao existir: aceitamos 200 (arquivo presente) ou 404,
    # mas nunca 500.
    response = client.get("/static/downloads/gamehub.apk")

    assert response.status_code in (200, 404)


# ---------------------------------------------------------------------------
# W2 - Catalogo de jogos
# ---------------------------------------------------------------------------


def test_games_page_lists_catalog(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")

    response = client.get("/jogos")

    assert response.status_code == 200
    assert "Hollow Knight" in response.text
    assert 'id="game-grid"' in response.text


def test_games_page_search_filters_by_title(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/jogos", params={"q": "hollow"})

    assert response.status_code == 200
    assert "Hollow Knight" in response.text
    assert "Celeste" not in response.text


def test_games_page_filters_by_platform(client: TestClient, db_session: Session) -> None:
    platform = Platform(name="Nintendo Switch", manufacturer="Nintendo")
    db_session.add(platform)
    db_session.flush()

    zelda = _add_game(db_session, title="Zelda", slug="zelda")
    zelda.platforms.append(GamePlatform(platform_id=platform.id))
    _add_game(db_session, title="Sekiro", slug="sekiro")
    db_session.commit()

    response = client.get("/jogos", params={"platform_id": platform.id})

    assert response.status_code == 200
    assert "Zelda" in response.text
    assert "Sekiro" not in response.text


def test_games_page_filters_by_genre(client: TestClient, db_session: Session) -> None:
    db_session.add(Game(title="Hades", slug="hades", genre="Roguelike"))
    db_session.add(Game(title="Celeste", slug="celeste", genre="Plataforma"))
    db_session.commit()

    response = client.get("/jogos", params={"genre": "Roguelike"})

    assert response.status_code == 200
    assert "Hades" in response.text
    assert "Celeste" not in response.text


def test_games_page_combines_launch_and_platform_filters(
    client: TestClient,
    db_session: Session,
) -> None:
    switch = Platform(name="Nintendo Switch", manufacturer="Nintendo")
    pc = Platform(name="PC", manufacturer="Multiplataforma")
    db_session.add_all([switch, pc])
    db_session.flush()
    launched = _add_game(db_session, title="Celeste", slug="celeste", is_new_release=True)
    launched.platforms.append(GamePlatform(platform_id=switch.id))
    old_game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    old_game.platforms.append(GamePlatform(platform_id=switch.id))
    other_platform = _add_game(
        db_session,
        title="Novo no PC",
        slug="novo-no-pc",
        is_new_release=True,
    )
    other_platform.platforms.append(GamePlatform(platform_id=pc.id))
    db_session.commit()

    response = client.get(
        "/jogos",
        params={"new_releases": "true", "platform_id": switch.id},
    )

    assert response.status_code == 200
    assert "Celeste" in response.text
    assert "Hollow Knight" not in response.text
    assert "Novo no PC" not in response.text
    assert "Lançamento" in response.text


def test_games_page_accepts_empty_platform_filter(client: TestClient, db_session: Session) -> None:
    _add_game(db_session)

    # O select envia string vazia quando nada esta escolhido; nao deve dar 422.
    response = client.get("/jogos", params={"platform_id": ""})

    assert response.status_code == 200


def test_games_page_htmx_returns_partial(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")

    response = client.get("/jogos", headers={"HX-Request": "true"})

    assert response.status_code == 200
    # Requisicao parcial: devolve apenas a grade, sem o layout completo.
    assert "<html" not in response.text
    assert 'id="game-grid"' in response.text
    assert "Hollow Knight" in response.text


def test_game_detail_lists_only_published_guides(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    _add_guide(db_session, game, title="Detonado completo", slug="detonado-completo")
    _add_guide(
        db_session,
        game,
        title="Rascunho secreto",
        slug="rascunho",
        status=GuideStatus.DRAFT,
    )

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    assert "Celeste" in response.text
    assert "Detonado completo" in response.text
    assert "Rascunho secreto" not in response.text


def test_game_detail_unknown_slug_returns_404(client: TestClient) -> None:
    response = client.get("/jogos/nao-existe")

    assert response.status_code == 404


def _add_offer(
    db: Session,
    game: Game,
    *,
    store: str,
    url: str,
    price_cents: int | None = 19990,
    is_active: bool = True,
    position: int = 0,
) -> GameOffer:
    offer = GameOffer(
        game=game,
        store=store,
        url=url,
        price_cents=price_cents,
        position=position,
        is_active=is_active,
    )
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return offer


def test_game_detail_shows_offers_with_affiliate_link(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_offer(db_session, game, store="Loja Parceira", url="https://loja.example.com/hk")

    response = client.get("/jogos/hollow-knight")

    assert response.status_code == 200
    assert "Onde comprar" in response.text
    assert "Loja Parceira" in response.text
    assert "R$ 199,90" in response.text
    # Link externo de afiliado: abre em nova aba com atributos de SEO corretos.
    assert 'href="https://loja.example.com/hk"' in response.text
    assert 'rel="sponsored nofollow noopener"' in response.text


def test_game_detail_marks_cheapest_offer_as_best_price(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    _add_offer(
        db_session,
        game,
        store="Loja Cara",
        url="https://cara.example.com/celeste",
        price_cents=29990,
    )
    _add_offer(
        db_session,
        game,
        store="Loja Barata",
        url="https://barata.example.com/celeste",
        price_cents=9990,
    )

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    # A loja mais barata aparece primeiro e recebe o selo "Melhor preço".
    assert response.text.index("Loja Barata") < response.text.index("Loja Cara")
    assert "Melhor preço" in response.text


def test_game_detail_hides_inactive_offers(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    _add_offer(
        db_session,
        game,
        store="Loja Desativada",
        url="https://off.example.com/celeste",
        is_active=False,
    )

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    assert "Loja Desativada" not in response.text
    assert "Onde comprar" not in response.text


# ---------------------------------------------------------------------------
# W3 - Detonados publicos
# ---------------------------------------------------------------------------


def test_guides_page_lists_only_published(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    _add_guide(db_session, game, title="Guia publicado", slug="publicado")
    _add_guide(
        db_session, game, title="Guia em rascunho", slug="rascunho", status=GuideStatus.DRAFT
    )

    response = client.get("/guias")

    assert response.status_code == 200
    assert "Guia publicado" in response.text
    assert "Guia em rascunho" not in response.text


def test_guides_page_search_matches_game_title(client: TestClient, db_session: Session) -> None:
    zelda = _add_game(db_session, title="Zelda", slug="zelda")
    other = _add_game(db_session, title="Celeste", slug="celeste")
    _add_guide(db_session, zelda, title="Guia de Hyrule", slug="guia-hyrule")
    _add_guide(db_session, other, title="Guia da Montanha", slug="guia-montanha")

    response = client.get("/guias", params={"q": "zelda"})

    assert response.status_code == 200
    assert "Guia de Hyrule" in response.text
    assert "Guia da Montanha" not in response.text


def test_guide_detail_renders_sections_in_order(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    _add_guide(
        db_session,
        game,
        slug="detonado-completo",
        sections=(("Primeiro passo", "Conteúdo um."), ("Segundo passo", "Conteúdo dois.")),
    )

    response = client.get("/guias/detonado-completo")

    assert response.status_code == 200
    assert "Primeiro passo" in response.text
    assert "Segundo passo" in response.text
    assert response.text.index("Primeiro passo") < response.text.index("Segundo passo")


def test_guide_detail_shows_spoiler_notice(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    _add_guide(
        db_session,
        game,
        slug="guia-com-spoiler",
        spoiler_level=SpoilerLevel.FULL,
        sections=(("A revelação", "Conteúdo com spoiler."),),
    )

    response = client.get("/guias/guia-com-spoiler")

    assert response.status_code == 200
    assert "contém spoilers completos" in response.text


def test_guide_detail_hides_draft(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    _add_guide(db_session, game, slug="rascunho", status=GuideStatus.DRAFT)

    response = client.get("/guias/rascunho")

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# W4 - Conta do jogador (cadastro, login, perfil)
# ---------------------------------------------------------------------------

PASSWORD = "senha12345"


def _add_user(
    db: Session,
    *,
    name: str = "Ana Jogadora",
    email: str = "ana@example.com",
    password: str = PASSWORD,
) -> User:
    user = User(name=name, email=email, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client: TestClient, *, email: str = "ana@example.com", password: str = PASSWORD):
    return client.post(
        "/entrar", data={"email": email, "password": password}, follow_redirects=False
    )


def test_login_form_renders(client: TestClient) -> None:
    response = client.get("/entrar")

    assert response.status_code == 200
    assert "Entrar na sua conta" in response.text


def test_register_form_renders(client: TestClient) -> None:
    response = client.get("/criar-conta")

    assert response.status_code == 200
    assert "Criar sua conta" in response.text


def test_register_creates_user_and_starts_session(
    client: TestClient, db_session: Session
) -> None:
    response = client.post(
        "/criar-conta",
        data={"name": "Ana Jogadora", "email": "ana@example.com", "password": PASSWORD},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/minha-biblioteca"

    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    assert user is not None
    # O cadastro ja inicia a sessao: o perfil fica acessivel.
    assert client.get("/perfil").status_code == 200


def test_register_rejects_duplicate_email(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)

    response = client.post(
        "/criar-conta",
        data={"name": "Outra Pessoa", "email": "ana@example.com", "password": PASSWORD},
    )

    assert response.status_code == 409
    assert "já está cadastrado" in response.text


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post(
        "/criar-conta",
        data={"name": "Ana Jogadora", "email": "ana@example.com", "password": "curta"},
    )

    assert response.status_code == 400
    assert "Confira os dados" in response.text


def test_login_with_valid_credentials(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)

    response = _login(client)

    assert response.status_code == 303
    assert response.headers["location"] == "/minha-biblioteca"
    assert client.get("/perfil").status_code == 200


def test_login_rejects_invalid_credentials(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)

    response = _login(client, password="senha-errada")

    assert response.status_code == 401
    assert "E-mail ou senha inválidos." in response.text


def test_login_redirects_to_internal_next(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)

    response = client.post(
        "/entrar",
        data={"email": "ana@example.com", "password": PASSWORD, "next": "/jogos/celeste"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/jogos/celeste"


def test_login_blocks_external_next(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)

    response = client.post(
        "/entrar",
        data={"email": "ana@example.com", "password": PASSWORD, "next": "https://evil.example"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    # Redirecionamento aberto bloqueado: cai no destino padrao.
    assert response.headers["location"] == "/minha-biblioteca"


def test_login_while_logged_in_redirects_to_library(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/entrar", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/minha-biblioteca"


def test_logout_clears_session(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)
    assert client.get("/perfil").status_code == 200

    response = client.post("/sair", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    # Sem sessao, o perfil volta a exigir login.
    assert client.get("/perfil", follow_redirects=False).status_code == 303


def test_profile_requires_login(client: TestClient) -> None:
    response = client.get("/perfil", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/entrar?next=")


def test_profile_shows_player_data(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/perfil")

    assert response.status_code == 200
    assert "Ana Jogadora" in response.text
    assert "ana@example.com" in response.text
    assert "Sair da conta" in response.text


def test_profile_shows_change_password_form(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/perfil")

    assert response.status_code == 200
    assert "Alterar senha" in response.text
    assert 'action="/perfil/senha"' in response.text


def test_profile_change_password_updates_credentials(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/perfil/senha",
        data={
            "current_password": PASSWORD,
            "new_password": "novaSenha456",
            "confirm_password": "novaSenha456",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/perfil?senha=ok"
    # A sessao do portal continua valida e o login passa a aceitar a senha nova.
    assert client.get("/perfil").status_code == 200
    client.post("/sair", follow_redirects=False)
    assert _login(client, password="novaSenha456").status_code == 303
    assert _login(client, password=PASSWORD).status_code == 401


def test_profile_change_password_rejects_wrong_current(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/perfil/senha",
        data={
            "current_password": "senhaErrada123",
            "new_password": "novaSenha456",
            "confirm_password": "novaSenha456",
        },
    )

    assert response.status_code == 400
    assert "A senha atual não confere." in response.text


def test_profile_change_password_rejects_mismatch(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/perfil/senha",
        data={
            "current_password": PASSWORD,
            "new_password": "novaSenha456",
            "confirm_password": "outraSenha456",
        },
    )

    assert response.status_code == 400
    assert "A confirmação não corresponde à nova senha." in response.text


# ---------------------------------------------------------------------------
# W5 - Minha Biblioteca
# ---------------------------------------------------------------------------


def test_library_requires_login(client: TestClient) -> None:
    response = client.get("/minha-biblioteca", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/entrar?next=")


def test_library_empty_state(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/minha-biblioteca")

    assert response.status_code == 200
    assert "Sua biblioteca está vazia." in response.text


def test_add_game_to_library(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/minha-biblioteca/adicionar", data={"game_id": game.id}, follow_redirects=False
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/minha-biblioteca"

    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    assert entry is not None
    assert entry.status == GameStatus.WANT_TO_PLAY

    listing = client.get("/minha-biblioteca")
    assert "Hollow Knight" in listing.text


def test_add_game_is_idempotent(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    _add_user(db_session)
    _login(client)

    client.post("/minha-biblioteca/adicionar", data={"game_id": game.id})
    client.post("/minha-biblioteca/adicionar", data={"game_id": game.id})

    total = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    count = len(db_session.scalars(select(UserGame).where(UserGame.game_id == game.id)).all())
    assert total is not None
    assert count == 1


def test_library_filters_by_status(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    jogando = _add_game(db_session, title="Hades", slug="hades")
    concluido = _add_game(db_session, title="Celeste", slug="celeste")
    db_session.add(UserGame(user_id=user.id, game_id=jogando.id, status=GameStatus.PLAYING))
    db_session.add(UserGame(user_id=user.id, game_id=concluido.id, status=GameStatus.COMPLETED))
    db_session.commit()
    _login(client)

    response = client.get("/minha-biblioteca", params={"status": "playing"})

    assert response.status_code == 200
    assert "Hades" in response.text
    assert "Celeste" not in response.text


def test_library_orders_by_priority_high_to_low(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    baixa = _add_game(db_session, title="Celeste", slug="celeste")
    alta = _add_game(db_session, title="Hades", slug="hades")
    db_session.add(UserGame(user_id=user.id, game_id=baixa.id, priority=Priority.LOW))
    db_session.add(UserGame(user_id=user.id, game_id=alta.id, priority=Priority.HIGH))
    db_session.commit()
    _login(client)

    response = client.get("/minha-biblioteca")

    assert response.status_code == 200
    assert response.text.index("Hades") < response.text.index("Celeste")


def test_library_shows_wishlist_shortcut(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    wish = _add_game(db_session, title="Celeste", slug="celeste")
    db_session.add(UserGame(user_id=user.id, game_id=wish.id, status=GameStatus.WANT_TO_PLAY))
    db_session.commit()
    _login(client)

    response = client.get("/minha-biblioteca")

    assert response.status_code == 200
    assert "Lista de desejo" in response.text
    assert 'href="/minha-biblioteca?status=want_to_play"' in response.text


def test_library_entry_page_renders_form(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    db_session.add(UserGame(user_id=user.id, game_id=game.id, status=GameStatus.PLAYING))
    db_session.commit()
    _login(client)

    response = client.get(f"/minha-biblioteca/{game.id}")

    assert response.status_code == 200
    assert "Hollow Knight" in response.text
    assert "Remover da biblioteca" in response.text


def test_library_entry_page_unknown_game_returns_404(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/minha-biblioteca/9999")

    assert response.status_code == 404


def test_update_library_entry(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session)
    platform = Platform(name="Nintendo Switch", manufacturer="Nintendo")
    db_session.add(platform)
    db_session.flush()
    db_session.add(UserGame(user_id=user.id, game_id=game.id))
    db_session.commit()
    _login(client)

    response = client.post(
        f"/minha-biblioteca/{game.id}",
        data={
            "status": "playing",
            "platform_id": str(platform.id),
            "priority": "high",
            "progress": "45",
            "private_note": "  Não esquecer o chefe final.  ",
            "platinum": "on",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303

    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    db_session.refresh(entry)
    assert entry.status == GameStatus.PLAYING
    assert entry.platform_id == platform.id
    assert entry.priority == Priority.HIGH
    assert entry.progress == 45
    assert entry.platinum_achieved is True
    assert entry.private_note == "Não esquecer o chefe final."
    # O status "Jogando" preenche a data de inicio automaticamente.
    assert entry.started_at is not None


def test_update_library_entry_clamps_progress(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session)
    db_session.add(UserGame(user_id=user.id, game_id=game.id))
    db_session.commit()
    _login(client)

    client.post(f"/minha-biblioteca/{game.id}", data={"status": "playing", "progress": "150"})

    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    db_session.refresh(entry)
    assert entry.progress == 100


def test_remove_library_entry(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session)
    db_session.add(UserGame(user_id=user.id, game_id=game.id))
    db_session.commit()
    _login(client)

    response = client.post(f"/minha-biblioteca/{game.id}/remover", follow_redirects=False)

    assert response.status_code == 303
    assert db_session.scalar(select(UserGame).where(UserGame.game_id == game.id)) is None


def test_game_detail_shows_library_cta_when_anonymous(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    assert "Criar conta" in response.text
    assert "Adicionar à minha biblioteca" not in response.text


def test_game_detail_shows_add_form_when_logged_in(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    user = _add_user(db_session)
    db_session.add(UserGame(user_id=user.id, game_id=game.id))
    db_session.commit()
    _login(client)

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    assert "Editar na biblioteca" in response.text
