"""Testes do portal web.

W1: landing e pagina de download.
W2: catalogo de jogos (lista, busca/filtros e detalhe).
W3: detonados publicos (lista e leitura por secoes).
W4: conta do jogador (cadastro, login, perfil).
W5: Minha Biblioteca (paridade com o app mobile).
W6: Desafios e check-in diario (paridade com o app mobile).
W7: Doacoes (LivePix) - QR Code, link e widget.
"""

import json
import re
from datetime import UTC, date, datetime, timedelta
from xml.etree import ElementTree

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models import (
    Challenge,
    ChallengeGame,
    ChallengeShare,
    ChallengeShareStatus,
    ChallengeStatus,
    Friendship,
    FriendshipStatus,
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
from app.web.routes import CATALOG_PAGE_SIZE


def _add_game(
    db: Session,
    *,
    title: str = "Celeste",
    slug: str = "celeste",
    release_date: date | None = None,
) -> Game:
    game = Game(title=title, slug=slug, genre="Plataforma", release_date=release_date)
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


def _schema_json(response_text: str) -> dict:
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>',
        response_text,
        flags=re.DOTALL,
    )
    assert match is not None
    return json.loads(match.group(1))


def test_robots_txt_allows_public_assets_and_blocks_private_areas(client: TestClient) -> None:
    response = client.get("/robots.txt")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "Allow: /" in response.text
    assert "Allow: /static/" in response.text
    assert "Disallow: /admin" in response.text
    assert "Disallow: /api/" in response.text
    assert "Disallow: /minha-biblioteca" in response.text
    assert "Disallow: /perfil" in response.text
    assert "Disallow: /static" not in response.text
    assert "Sitemap: https://detonote.com.br/sitemap.xml" in response.text


def test_sitemap_contains_only_public_existing_urls_without_duplicates(
    client: TestClient,
    db_session: Session,
) -> None:
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_guide(db_session, game, title="Guia publicado", slug="guia-publicado")
    _add_guide(
        db_session,
        game,
        title="Rascunho privado",
        slug="guia-rascunho",
        status=GuideStatus.DRAFT,
    )
    user = User(name="Pessoa", email="privado@example.com", password_hash="nao-usado")
    db_session.add(user)
    db_session.flush()
    db_session.add(
        UserGame(
            user_id=user.id,
            game_id=game.id,
            status=GameStatus.PLAYING,
            private_note="anotacao que nao deve ir ao sitemap",
        )
    )
    db_session.commit()

    response = client.get("/sitemap.xml")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    root = ElementTree.fromstring(response.content)
    namespace = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locations = [node.text for node in root.findall("sm:url/sm:loc", namespace)]

    assert "https://detonote.com.br/" in locations
    assert "https://detonote.com.br/baixar" in locations
    assert "https://detonote.com.br/jogos" in locations
    assert "https://detonote.com.br/guias" in locations
    assert "https://detonote.com.br/doacoes" in locations
    assert "https://detonote.com.br/jogos/hollow-knight" in locations
    assert "https://detonote.com.br/guias/guia-publicado" in locations
    assert "https://detonote.com.br/guias/guia-rascunho" not in locations
    assert len(locations) == len(set(locations))
    assert all(location.startswith("https://detonote.com.br/") for location in locations)
    assert not any(
        excluded in location
        for location in locations
        for excluded in ("/admin", "/api/", "/entrar", "/perfil", "/minha-biblioteca")
    )
    assert "privado@example.com" not in response.text
    assert "anotacao que nao deve ir ao sitemap" not in response.text
    assert b"lastmod" not in response.content


def test_landing_has_canonical_metadata_and_website_schema(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.text.count('rel="canonical"') == 1
    assert 'rel="canonical" href="https://detonote.com.br/"' in response.text
    assert 'property="og:url" content="https://detonote.com.br/"' in response.text
    assert 'property="og:type" content="website"' in response.text
    schema = _schema_json(response.text)
    assert schema["@type"] == "WebSite"
    assert schema["url"] == "https://detonote.com.br/"
    assert schema["inLanguage"] == "pt-BR"


def test_catalog_canonical_omits_search_parameters(client: TestClient) -> None:
    response = client.get("/jogos", params={"q": "Hades"})

    assert response.status_code == 200
    assert 'rel="canonical" href="https://detonote.com.br/jogos"' in response.text
    assert 'property="og:url" content="https://detonote.com.br/jogos"' in response.text
    assert 'property="og:title" content="Catálogo de jogos — DetoNOTE"' in response.text
    assert 'name="robots" content="index, follow"' in response.text


def test_public_download_and_donation_pages_have_distinct_metadata(client: TestClient) -> None:
    pages = (
        ("/baixar", "Baixar o app — DetoNOTE"),
        ("/doacoes", "Doações — DetoNOTE"),
    )
    for path, title in pages:
        response = client.get(path)

        assert response.status_code == 200
        assert f"<title>{title}</title>" in response.text
        assert f'property="og:title" content="{title}"' in response.text
        assert response.text.count('name="description"') == 1
        assert response.text.count('property="og:description"') == 1
        assert response.text.count('rel="canonical"') == 1
        assert f'property="og:url" content="https://detonote.com.br{path}"' in response.text


def test_game_detail_has_specific_open_graph_and_video_game_schema(
    client: TestClient,
    db_session: Session,
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    game.description = "A plataforma de Madeline."
    game.cover_url = "/static/img/games/celeste.jpg"
    game.release_date = date(2018, 1, 25)
    platform = Platform(name="PC", manufacturer="Multiplataforma")
    db_session.add(platform)
    db_session.flush()
    game.platforms.append(GamePlatform(platform_id=platform.id))
    db_session.commit()

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    assert 'rel="canonical" href="https://detonote.com.br/jogos/celeste"' in response.text
    assert 'property="og:title" content="Celeste — DetoNOTE"' in response.text
    assert 'property="og:description" content="A plataforma de Madeline."' in response.text
    assert (
        'property="og:image" content="https://detonote.com.br/static/img/games/celeste.jpg"'
        in response.text
    )
    schema = _schema_json(response.text)
    assert schema["@type"] == "VideoGame"
    assert schema["name"] == "Celeste"
    assert schema["genre"] == "Plataforma"
    assert schema["datePublished"] == "2018-01-25"
    assert schema["gamePlatform"] == ["PC"]
    assert schema["image"] == "https://detonote.com.br/static/img/games/celeste.jpg"


def test_published_guide_has_article_schema_and_private_pages_are_noindex(
    client: TestClient,
    db_session: Session,
) -> None:
    game = _add_game(db_session, title="Hades", slug="hades")
    guide = _add_guide(db_session, game, title="Guia de Hades", slug="guia-hades")
    guide.summary = "Caminho para concluir o jogo."
    db_session.commit()

    response = client.get("/guias/guia-hades")

    assert response.status_code == 200
    assert 'property="og:type" content="article"' in response.text
    assert 'rel="canonical" href="https://detonote.com.br/guias/guia-hades"' in response.text
    assert 'property="og:description" content="Caminho para concluir o jogo."' in response.text
    schema = _schema_json(response.text)
    assert schema["@type"] == "Article"
    assert schema["headline"] == "Guia de Hades"
    assert schema["about"]["url"] == "https://detonote.com.br/jogos/hades"
    assert "datePublished" not in schema
    assert "dateModified" not in schema
    assert "author" not in schema

    private_page = client.get("/redefinir-senha?token=nao-indexar")
    assert private_page.status_code == 200
    assert 'name="robots" content="noindex, nofollow"' in private_page.text
    assert (
        'rel="canonical" href="https://detonote.com.br/redefinir-senha"'
        in private_page.text
    )
    assert 'property="og:url" content="https://detonote.com.br/redefinir-senha"' in private_page.text


def test_landing_renders_without_games(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "DetoNOTE" in response.text
    assert "O catálogo está recebendo novos jogos" in response.text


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


def test_landing_explains_shared_library_and_features_published_guides(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session)
    _add_guide(db_session, game, title="Guia de Celeste", slug="guia-de-celeste")

    response = client.get("/")

    assert response.status_code == 200
    assert "sincronizada entre" in response.text
    assert "portal e o app" in response.text
    assert "Guia de Celeste" in response.text
    assert "Sua biblioteca, sempre em ordem." in response.text
    assert "Detonados por etapas" in response.text
    assert response.text.count('aria-roledescription="slide"') == 3
    assert "data-feature-prev" in response.text
    assert "data-feature-next" in response.text
    assert "Como funciona" in response.text
    assert "Organize seu backlog" in response.text
    assert "Acompanhe o progresso" in response.text
    assert "Detonados passo a passo" in response.text
    assert "Leve o DetoNOTE no bolso" in response.text


def test_download_page_explains_same_account_without_repeating_credentials(
    client: TestClient,
) -> None:
    response = client.get("/baixar")

    assert response.status_code == 200
    assert "salvos na mesma conta e sincronizados" in response.text
    assert "sem precisar cadastrar tudo de novo" in response.text
    assert "mesmo e-mail e senha" not in response.text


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
    assert 'class="grid grid-cols-1 gap-3 sm:grid-cols-2"' in response.text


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
    assert "/static/downloads/detonote.apk" in response.text


def test_download_page_shows_absolute_url(client: TestClient) -> None:
    response = client.get("/baixar")

    assert response.status_code == 200
    # O QR Code precisa apontar para uma URL absoluta (ex.: http://testserver/...).
    assert "http://testserver/static/downloads/detonote.apk" in response.text


def test_static_apk_route_is_mounted(client: TestClient) -> None:
    # Confirma que o mount /static esta ativo. O APK e gitignored, entao em alguns
    # ambientes ele pode nao existir: aceitamos 200 (arquivo presente) ou 404,
    # mas nunca 500.
    response = client.get("/static/downloads/detonote.apk")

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
    assert 'class="mt-8 grid grid-cols-1 gap-3 sm:grid-cols-[1fr_auto_auto_auto_auto_auto]"' in response.text
    assert 'class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3"' in response.text


def test_games_page_search_filters_by_title(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/jogos", params={"q": "hollow"})

    assert response.status_code == 200
    assert "Hollow Knight" in response.text
    assert "Celeste" not in response.text


def test_catalog_empty_search_offers_game_request(client: TestClient) -> None:
    response = client.get("/jogos", params={"q": "Super Mario World"})

    assert response.status_code == 200
    assert "Esse jogo ainda não está no catálogo" in response.text
    assert "Deseja solicitar a inclusão?" in response.text
    assert "Solicitar inclusão do jogo" in response.text
    assert "/suporte?tipo=game_request" in response.text
    assert "jogo=" in response.text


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


def test_games_page_filters_by_multiple_genres(client: TestClient, db_session: Session) -> None:
    db_session.add(Game(title="Hades", slug="hades", genre="Roguelike"))
    db_session.add(Game(title="Devil May Cry", slug="devil-may-cry", genre="Acao"))
    db_session.add(Game(title="Celeste", slug="celeste", genre="Plataforma"))
    db_session.commit()

    # Varios generos combinam por OU logico.
    response = client.get("/jogos", params=[("genre", "Roguelike"), ("genre", "Acao")])

    assert response.status_code == 200
    assert "Hades" in response.text
    assert "Devil May Cry" in response.text
    assert "Celeste" not in response.text


def test_games_page_shows_accented_genre_labels(
    client: TestClient, db_session: Session
) -> None:
    # O catalogo guarda "Acao" (ASCII); a exibicao deve trazer a grafia correta.
    db_session.add(Game(title="Devil May Cry", slug="devil-may-cry", genre="Acao"))
    db_session.commit()

    response = client.get("/jogos")

    assert response.status_code == 200
    assert "Ação" in response.text


def test_games_page_combines_launch_and_platform_filters(
    client: TestClient,
    db_session: Session,
) -> None:
    switch = Platform(name="Nintendo Switch", manufacturer="Nintendo")
    pc = Platform(name="PC", manufacturer="Multiplataforma")
    db_session.add_all([switch, pc])
    db_session.flush()
    launched = _add_game(db_session, title="Celeste", slug="celeste", release_date=date.today())
    launched.platforms.append(GamePlatform(platform_id=switch.id))
    old_game = _add_game(
        db_session, title="Hollow Knight", slug="hollow-knight", release_date=date(2017, 2, 24)
    )
    old_game.platforms.append(GamePlatform(platform_id=switch.id))
    other_platform = _add_game(
        db_session,
        title="Novo no PC",
        slug="novo-no-pc",
        release_date=date.today(),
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


def test_games_page_filters_by_multiple_platforms(
    client: TestClient, db_session: Session
) -> None:
    switch = Platform(name="Nintendo Switch", manufacturer="Nintendo")
    switch2 = Platform(name="Nintendo Switch 2", manufacturer="Nintendo")
    pc = Platform(name="PC", manufacturer="Multiplataforma")
    db_session.add_all([switch, switch2, pc])
    db_session.flush()

    zelda = _add_game(db_session, title="Zelda", slug="zelda")
    zelda.platforms.append(GamePlatform(platform_id=switch.id))
    mario = _add_game(db_session, title="Mario", slug="mario")
    mario.platforms.append(GamePlatform(platform_id=switch2.id))
    counter = _add_game(db_session, title="Counter-Strike", slug="counter-strike")
    counter.platforms.append(GamePlatform(platform_id=pc.id))
    db_session.commit()

    # Duas plataformas marcadas combinam no mesmo filtro (OU logico).
    response = client.get(
        "/jogos",
        params=[("platform_id", switch.id), ("platform_id", switch2.id)],
    )

    assert response.status_code == 200
    assert "Zelda" in response.text
    assert "Mario" in response.text
    assert "Counter-Strike" not in response.text


def test_games_page_sorts_titles_descending(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Celeste", slug="celeste")
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")

    response = client.get("/jogos", params={"sort": "desc"})

    assert response.status_code == 200
    assert response.text.index("Hollow Knight") < response.text.index("Celeste")


def test_games_page_htmx_returns_partial(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")

    response = client.get("/jogos", headers={"HX-Request": "true"})

    assert response.status_code == 200
    # Requisicao parcial: devolve apenas a grade, sem o layout completo.
    assert "<html" not in response.text
    assert 'id="game-grid"' in response.text
    assert "Hollow Knight" in response.text


def test_games_page_paginates_results(client: TestClient, db_session: Session) -> None:
    for index in range(CATALOG_PAGE_SIZE + 1):
        _add_game(db_session, title=f"Jogo {index:02d}", slug=f"jogo-{index:02d}")

    first = client.get("/jogos")

    assert first.status_code == 200
    assert 'rel="canonical" href="https://detonote.com.br/jogos"' in first.text
    assert f"{CATALOG_PAGE_SIZE + 1} jogos" in first.text
    assert "Jogo 00" in first.text
    assert "Jogo 24" not in first.text  # A ultima entrada fica na pagina 2.
    assert "page=2" in first.text
    assert 'id="catalog-pagination"' in first.text
    assert 'hx-swap="outerHTML show:top"' in first.text
    assert "col-start-2 row-start-1 justify-self-end" in first.text

    second = client.get("/jogos", params={"page": 2})

    assert second.status_code == 200
    assert 'rel="canonical" href="https://detonote.com.br/jogos?page=2"' in second.text
    assert "Jogo 24" in second.text
    assert "Jogo 00" not in second.text
    assert 'hx-swap="outerHTML show:top"' in second.text
    assert "col-start-2 row-start-1 justify-self-end" in second.text


def test_games_page_clamps_page_out_of_range(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")

    response = client.get("/jogos", params={"page": 99})

    assert response.status_code == 200
    assert "Hollow Knight" in response.text


def test_games_page_pagination_keeps_filters_in_links(
    client: TestClient, db_session: Session
) -> None:
    for index in range(CATALOG_PAGE_SIZE + 1):
        _add_game(db_session, title=f"Jogo {index:02d}", slug=f"jogo-{index:02d}")

    response = client.get("/jogos", params={"q": "Jogo"})

    assert response.status_code == 200
    # O link da proxima pagina preserva o filtro de busca.
    assert "q=Jogo" in response.text
    assert "page=2" in response.text


def test_catalog_card_links_carry_current_filters_to_detail(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/jogos", params={"q": "celeste"})

    assert response.status_code == 200
    # O card leva o estado atual do catalogo para o detalhe (volta ao mesmo ponto).
    assert "/jogos/celeste?next=" in response.text


def test_catalog_card_links_are_clean_without_filters(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/jogos")

    assert response.status_code == 200
    # Sem estado no catalogo, o link do detalhe fica limpo (sem "next").
    assert 'href="/jogos/celeste"' in response.text
    assert "/jogos/celeste?next=" not in response.text


def test_game_detail_back_link_returns_to_catalog_state(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/jogos/celeste", params={"next": "/jogos?page=3&q=celeste"})

    assert response.status_code == 200
    # "Voltar ao catalogo" aponta para a mesma pagina/filtros de origem.
    assert 'href="/jogos?page=3&amp;q=celeste"' in response.text


def test_game_detail_back_link_ignores_external_or_foreign_targets(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Celeste", slug="celeste")

    external = client.get("/jogos/celeste", params={"next": "https://evil.example"})
    foreign = client.get("/jogos/celeste", params={"next": "/biblioteca"})

    # Alvos externos ou fora do catalogo caem no catalogo limpo.
    assert 'href="/jogos"' in external.text
    assert "evil.example" not in external.text
    assert 'href="/jogos"' in foreign.text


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
    assert 'name="robots" content="noindex, nofollow"' in response.text


def _add_offer(
    db: Session,
    game: Game,
    *,
    store: str,
    url: str,
    price_cents: int | None = 19990,
    is_active: bool = True,
    position: int = 0,
    platform: Platform | None = None,
) -> GameOffer:
    offer = GameOffer(
        game=game,
        store=store,
        url=url,
        price_cents=price_cents,
        position=position,
        is_active=is_active,
        platform=platform,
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


def test_game_detail_shows_offer_platform(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    ps5 = Platform(name="PlayStation 5", manufacturer="Sony")
    switch = Platform(name="Nintendo Switch 2", manufacturer="Nintendo")
    db_session.add_all([ps5, switch])
    db_session.commit()
    _add_offer(
        db_session,
        game,
        store="Loja PS5",
        url="https://ps5.example.com/hk",
        platform=ps5,
    )
    _add_offer(
        db_session,
        game,
        store="Loja Switch",
        url="https://switch.example.com/hk",
        platform=switch,
    )

    response = client.get("/jogos/hollow-knight")

    assert response.status_code == 200
    # Cada oferta exibe o console vendido, sem precisar abrir o link.
    assert "PlayStation 5" in response.text
    assert "Nintendo Switch 2" in response.text
    assert response.text.index("Loja PS5") < response.text.index("PlayStation 5")
    assert response.text.index("Loja Switch") < response.text.index(
        "Nintendo Switch 2"
    )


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


def test_guide_detail_renders_formatted_content(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session)
    _add_guide(
        db_session,
        game,
        slug="guia-formatado",
        sections=(("Passo", "Use **força** e <script>alert(1)</script>"),),
    )

    response = client.get("/guias/guia-formatado")

    assert response.status_code == 200
    assert "<strong>força</strong>" in response.text
    assert "<script>alert(1)</script>" not in response.text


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
    username: str | None = None,
    password: str = PASSWORD,
    onboarded: bool = True,
) -> User:
    """Cria um jogador de teste.

    Por padrao ja marcamos o onboarding como visto, para os testes tratarem o
    jogador como conta recorrente. Passe `onboarded=False` para simular um
    usuario novo (que deve receber o tutorial no primeiro acesso). O username
    ja vem preenchido (parte local do e-mail) para nao disparar a tela
    bloqueante de escolha de username.
    """
    user = User(
        name=name,
        username=email.split("@")[0] if username is None else username,
        email=email,
        password_hash=hash_password(password),
        onboarding_seen_at=datetime.now(UTC) if onboarded else None,
    )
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
    assert 'href="/esqueci-senha"' in response.text


def test_forgot_password_web_flow_resets_password_and_consumes_link(
    client: TestClient,
    db_session: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "password_reset_show_link", True)
    _add_user(db_session)
    _login(client)
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.web.routes.send_password_reset_email",
        lambda email, token: sent.append((email, token)),
    )

    known = client.post(
        "/esqueci-senha",
        data={"email": "ana@example.com"},
    )
    unknown = client.post(
        "/esqueci-senha",
        data={"email": "nao-existe@example.com"},
    )
    assert known.status_code == unknown.status_code == 200
    assert "Se o e-mail estiver cadastrado" in known.text
    assert "Se o e-mail estiver cadastrado" in unknown.text
    assert len(sent) == 1

    token = sent[0][1]
    # Em desenvolvimento o link aparece na pagina para a conta cadastrada...
    assert f'href="/redefinir-senha?token={token}"' in known.text
    # ...e nao aparece quando o e-mail nao existe.
    assert "/redefinir-senha?token=" not in unknown.text
    reset_page = client.get(f"/redefinir-senha?token={token}")
    assert reset_page.status_code == 200
    assert 'name="new_password"' in reset_page.text
    assert reset_page.headers["cache-control"] == "no-store"
    assert reset_page.headers["referrer-policy"] == "no-referrer"

    mismatch = client.post(
        "/redefinir-senha",
        data={
            "token": token,
            "new_password": "senhaNova456",
            "confirm_password": "senhaDiferente789",
        },
    )
    assert mismatch.status_code == 200
    assert "A confirmação não corresponde" in mismatch.text

    reset = client.post(
        "/redefinir-senha",
        data={
            "token": token,
            "new_password": "senhaNova456",
            "confirm_password": "senhaNova456",
        },
        follow_redirects=False,
    )
    assert reset.status_code == 303
    assert reset.headers["location"] == "/entrar?senha=alterada"
    client.post("/sair", follow_redirects=False)
    assert "Senha redefinida com sucesso" in client.get(reset.headers["location"]).text
    assert _login(client, password="senhaNova456").status_code == 303
    client.post("/sair", follow_redirects=False)
    assert _login(client, password=PASSWORD).status_code == 401


def test_register_form_renders(client: TestClient) -> None:
    response = client.get("/criar-conta")

    assert response.status_code == 200
    assert "Criar sua conta" in response.text


def test_register_creates_user_and_starts_session(
    client: TestClient, db_session: Session
) -> None:
    response = client.post(
        "/criar-conta",
        data={
            "name": "Ana Jogadora",
            "username": "ana",
            "email": "ana@example.com",
            "password": PASSWORD,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    # Conta recem-criada e um usuario novo: vai para o tutorial, guardando o
    # destino original para retomar depois de concluir.
    assert response.headers["location"] == "/bem-vindo?next=/minha-biblioteca"

    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    assert user is not None
    assert user.onboarding_seen_at is None
    # O cadastro ja inicia a sessao: o perfil fica acessivel.
    assert client.get("/perfil").status_code == 200


def test_register_rejects_duplicate_email(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)

    response = client.post(
        "/criar-conta",
        data={
            "name": "Outra Pessoa",
            "username": "outra",
            "email": "ana@example.com",
            "password": PASSWORD,
        },
    )

    assert response.status_code == 409
    assert "já está cadastrado" in response.text


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post(
        "/criar-conta",
        data={
            "name": "Ana Jogadora",
            "username": "ana",
            "email": "ana@example.com",
            "password": "curta",
        },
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


def test_support_nav_link_visible_only_when_logged_in(client: TestClient, db_session: Session) -> None:
    # Visitante nao ve o atalho de Suporte no menu.
    assert 'href="/suporte"' not in client.get("/jogos").text

    _add_user(db_session)
    _login(client)

    # Jogador logado ve Suporte ao lado de Minha Biblioteca.
    assert 'href="/suporte"' in client.get("/jogos").text


def test_profile_shows_player_data(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/perfil")

    assert response.status_code == 200
    assert "Ana Jogadora" in response.text
    assert "ana@example.com" in response.text
    assert "Sair da conta" in response.text


def test_profile_delete_account_confirms_and_ends_web_session(
    client: TestClient, db_session: Session
) -> None:
    player = _add_user(db_session)
    _login(client)

    profile = client.get("/perfil")
    assert profile.status_code == 200
    assert "Excluir minha conta" in profile.text
    assert "Excluir conta permanentemente?" in profile.text
    assert "Cancelar" in profile.text
    assert "Confirmar exclusão" in profile.text

    response = client.post("/perfil/excluir-conta", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/entrar?conta=excluida"
    assert db_session.scalar(select(User.id).where(User.id == player.id)) is None
    assert client.get("/perfil", follow_redirects=False).status_code == 303
    assert "Conta excluída permanentemente" in client.get(
        "/entrar?conta=excluida"
    ).text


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


def test_library_status_shortcuts_include_backlog_and_dropped(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session)
    backlog = _add_game(db_session, title="Hades", slug="hades")
    dropped = _add_game(db_session, title="Celeste", slug="celeste")
    db_session.add(
        UserGame(user_id=user.id, game_id=backlog.id, status=GameStatus.BACKLOG)
    )
    db_session.add(
        UserGame(user_id=user.id, game_id=dropped.id, status=GameStatus.DROPPED)
    )
    db_session.commit()
    _login(client)

    listing = client.get("/minha-biblioteca")

    assert listing.status_code == 200
    assert "Na fila" in listing.text
    assert "Abandonado" in listing.text
    assert 'href="/minha-biblioteca?status=backlog"' in listing.text
    assert 'href="/minha-biblioteca?status=dropped"' in listing.text

    backlog_response = client.get("/minha-biblioteca?status=backlog")
    assert "Hades" in backlog_response.text
    assert "Celeste" not in backlog_response.text

    dropped_response = client.get("/minha-biblioteca?status=dropped")
    assert "Celeste" in dropped_response.text
    assert "Hades" not in dropped_response.text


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


# ---------------------------------------------------------------------------
# W5 - Paridade com o app: check "Comprado" e acoes nos cards do catalogo
# ---------------------------------------------------------------------------


def test_game_detail_shows_bought_checkbox_for_player(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    _add_offer(db_session, game, store="Loja Parceira", url="https://loja.example.com/celeste")
    _add_user(db_session)
    _login(client)

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    assert 'action="/jogos/celeste/comprado"' in response.text
    assert "Comprado" in response.text


def test_game_detail_hides_bought_checkbox_when_anonymous(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    _add_offer(db_session, game, store="Loja Parceira", url="https://loja.example.com/celeste")

    response = client.get("/jogos/celeste")

    assert response.status_code == 200
    assert "/comprado" not in response.text


def test_marking_purchased_on_detail_adds_to_library(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    _add_offer(db_session, game, store="Loja", url="https://loja.example.com/celeste")
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/jogos/celeste/comprado", data={"purchased": "on"}, follow_redirects=False
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/jogos/celeste"

    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    assert entry is not None
    assert entry.purchased is True
    # Comprado e ainda na lista de desejo entra na fila da biblioteca.
    assert entry.status == GameStatus.BACKLOG

    page = client.get("/jogos/celeste")
    assert "Você marcou este jogo como comprado" in page.text
    # Com o jogo marcado, os links de compra saem da tela.
    assert 'href="https://loja.example.com/celeste"' not in page.text


def test_marking_purchased_queues_wishlist_entry(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    user = _add_user(db_session)
    db_session.add(
        UserGame(
            user_id=user.id,
            game_id=game.id,
            status=GameStatus.WANT_TO_PLAY,
            purchased=False,
        )
    )
    db_session.commit()
    _login(client)

    client.post("/jogos/celeste/comprado", data={"purchased": "on"}, follow_redirects=False)

    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    db_session.refresh(entry)
    assert entry.purchased is True
    assert entry.status == GameStatus.BACKLOG


def test_marking_purchased_keeps_started_status(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    user = _add_user(db_session)
    db_session.add(
        UserGame(user_id=user.id, game_id=game.id, status=GameStatus.PLAYING, purchased=False)
    )
    db_session.commit()
    _login(client)

    client.post("/jogos/celeste/comprado", data={"purchased": "on"}, follow_redirects=False)

    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    db_session.refresh(entry)
    assert entry.purchased is True
    assert entry.status == GameStatus.PLAYING


def test_clearing_purchased_on_detail_keeps_entry(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    user = _add_user(db_session)
    db_session.add(
        UserGame(
            user_id=user.id, game_id=game.id, status=GameStatus.PLAYING, purchased=True
        )
    )
    db_session.commit()
    _login(client)

    response = client.post("/jogos/celeste/comprado", data={}, follow_redirects=False)

    assert response.status_code == 303
    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    db_session.refresh(entry)
    assert entry.purchased is False
    assert entry.status == GameStatus.PLAYING


def test_unmarking_purchased_on_detail_never_creates_entry(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Celeste", slug="celeste")
    _add_user(db_session)
    _login(client)

    client.post("/jogos/celeste/comprado", data={}, follow_redirects=False)

    assert db_session.scalar(select(UserGame)) is None


def test_library_entry_page_shows_buy_section(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_offer(db_session, game, store="Loja Parceira", url="https://loja.example.com/hk")
    db_session.add(UserGame(user_id=user.id, game_id=game.id, status=GameStatus.PLAYING))
    db_session.commit()
    _login(client)

    response = client.get(f"/minha-biblioteca/{game.id}")

    assert response.status_code == 200
    assert "Onde comprar" in response.text
    assert "Loja Parceira" in response.text
    assert 'name="purchased"' in response.text


def test_update_library_entry_persists_purchased(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session)
    db_session.add(UserGame(user_id=user.id, game_id=game.id))
    db_session.commit()
    _login(client)

    client.post(f"/minha-biblioteca/{game.id}", data={"status": "playing", "purchased": "on"})

    entry = db_session.scalar(select(UserGame).where(UserGame.game_id == game.id))
    db_session.refresh(entry)
    assert entry.purchased is True

    client.post(f"/minha-biblioteca/{game.id}", data={"status": "playing"})

    db_session.refresh(entry)
    assert entry.purchased is False


def test_catalog_cards_show_add_action_when_logged_in(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_user(db_session)
    _login(client)

    response = client.get("/jogos")

    assert response.status_code == 200
    assert 'action="/minha-biblioteca/adicionar"' in response.text
    assert "Fora da biblioteca" in response.text


def test_catalog_cards_mark_games_already_in_library(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    user = _add_user(db_session)
    db_session.add(UserGame(user_id=user.id, game_id=game.id))
    db_session.commit()
    _login(client)

    response = client.get("/jogos")

    assert response.status_code == 200
    assert "Na biblioteca" in response.text
    assert f'action="/minha-biblioteca/{game.id}/remover"' in response.text


def test_catalog_cards_hide_library_action_when_anonymous(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")

    response = client.get("/jogos")

    assert response.status_code == 200
    assert 'action="/minha-biblioteca/adicionar"' not in response.text
    assert "Na biblioteca" not in response.text


def test_catalog_search_keeps_add_action(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_user(db_session)
    _login(client)

    # A grade parcial (HTMX) tambem traz as acoes da biblioteca.
    response = client.get("/jogos", params={"q": "hollow"}, headers={"HX-Request": "true"})

    assert response.status_code == 200
    assert 'action="/minha-biblioteca/adicionar"' in response.text
    assert 'name="next"' in response.text


def test_add_from_catalog_returns_to_catalog(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/minha-biblioteca/adicionar",
        data={"game_id": game.id, "next": "/jogos?q=hollow"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/jogos?q=hollow"


def test_remove_from_catalog_returns_to_catalog(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session)
    db_session.add(UserGame(user_id=user.id, game_id=game.id))
    db_session.commit()
    _login(client)

    response = client.post(
        f"/minha-biblioteca/{game.id}/remover",
        data={"next": "/jogos"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/jogos"
    assert db_session.scalar(select(UserGame).where(UserGame.game_id == game.id)) is None


def test_add_from_catalog_ignores_external_next(
    client: TestClient, db_session: Session
) -> None:
    game = _add_game(db_session)
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/minha-biblioteca/adicionar",
        data={"game_id": game.id, "next": "https://evil.example"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    # Redirecionamento aberto bloqueado: cai na biblioteca.
    assert response.headers["location"] == "/minha-biblioteca"


# ---------------------------------------------------------------------------
# W6 - Desafios e check-in diario
# ---------------------------------------------------------------------------


def test_challenges_requires_login(client: TestClient) -> None:
    response = client.get("/desafios", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/entrar?next=")


def test_challenges_link_visible_for_logged_player(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/")

    assert response.status_code == 200
    # Um link na navegacao larga e outro no menu compacto do header.
    assert response.text.count('href="/desafios"') == 2
    assert "Desafios" in response.text
    assert "Desenvolvido pela RPK Sistemas." in response.text


def test_challenges_link_hidden_from_visitor(client: TestClient) -> None:
    response = client.get("/jogos")

    assert response.status_code == 200
    assert 'href="/desafios"' not in response.text


def test_challenges_empty_state(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/desafios")

    assert response.status_code == 200
    assert "Você ainda não tem desafios." in response.text
    assert "Você jogou hoje?" in response.text


def test_create_challenge_from_form(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/desafios",
        data={"target_count": "4", "duration_value": "1", "duration_unit": "months"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/desafios"

    challenge = db_session.scalar(select(Challenge))
    assert challenge is not None
    assert challenge.target_count == 4
    assert challenge.status is ChallengeStatus.ACTIVE

    listing = client.get("/desafios")
    assert challenge.title in listing.text


def test_create_challenge_rejects_invalid_form(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.post(
        "/desafios",
        data={"target_count": "0", "duration_value": "1", "duration_unit": "months"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/desafios?erro=dados"
    assert db_session.scalar(select(Challenge)) is None


def test_create_challenge_with_pinned_games_from_form(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session)
    game = _add_game(db_session, title="The Last of Us", slug="the-last-of-us")
    db_session.add(
        UserGame(user_id=user.id, game_id=game.id, status=GameStatus.WANT_TO_PLAY)
    )
    db_session.commit()
    _login(client)

    response = client.post(
        "/desafios",
        data={
            "target_count": "2",
            "duration_value": "1",
            "duration_unit": "months",
            "game_ids": [str(game.id)],
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/desafios"

    challenge = db_session.scalar(select(Challenge))
    assert challenge is not None
    pinned = db_session.scalar(select(ChallengeGame))
    assert pinned is not None
    assert pinned.challenge_id == challenge.id
    assert pinned.game_id == game.id

    listing = client.get("/desafios")
    assert "The Last of Us" in listing.text


def test_create_challenge_rejects_games_not_in_library(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session)
    # Jogo existe no catalogo, mas nao esta na biblioteca do jogador.
    game = _add_game(db_session, title="Hades", slug="hades")
    _login(client)

    response = client.post(
        "/desafios",
        data={
            "target_count": "2",
            "duration_value": "1",
            "duration_unit": "months",
            "game_ids": [str(game.id)],
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/desafios?erro=jogos"
    assert db_session.scalar(select(Challenge)) is None


def test_cancel_and_remove_challenge(client: TestClient, db_session: Session) -> None:
    user = _add_user(db_session)
    challenge = Challenge(
        user_id=user.id,
        title="Zerar 2 jogos em 1 semana",
        target_count=2,
        start_date=date.today(),
        end_date=date.today() + timedelta(days=6),
    )
    db_session.add(challenge)
    db_session.commit()
    db_session.refresh(challenge)
    _login(client)

    cancelled = client.post(f"/desafios/{challenge.id}/cancelar", follow_redirects=False)
    assert cancelled.status_code == 303
    db_session.refresh(challenge)
    assert challenge.status is ChallengeStatus.CANCELLED

    removed = client.post(f"/desafios/{challenge.id}/remover", follow_redirects=False)
    assert removed.status_code == 303
    assert db_session.scalar(select(Challenge)) is None


def test_checkin_flow_on_page(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    before = client.get("/desafios")
    assert "Marcar que joguei hoje" in before.text
    assert "Joguei hoje" not in before.text

    response = client.post("/desafios/check-in", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/desafios"

    after = client.get("/desafios")
    assert "Joguei hoje" in after.text
    assert "Marcar que joguei hoje" not in after.text


# --- Desafios compartilhados (W6) ---


def _befriend_web(db: Session, user_a: User, user_b: User) -> None:
    """Cria uma amizade confirmada (para permitir convidar no desafio)."""
    db.add(
        Friendship(
            requester_id=user_a.id,
            addressee_id=user_b.id,
            status=FriendshipStatus.ACCEPTED,
        )
    )
    db.commit()


def _make_challenge(db: Session, user: User, *, target_count: int = 2) -> Challenge:
    challenge = Challenge(
        user_id=user.id,
        title="Zerar 2 jogos em 1 semana",
        target_count=target_count,
        start_date=date.today(),
        end_date=date.today() + timedelta(days=6),
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return challenge


def test_share_challenge_from_page(client: TestClient, db_session: Session) -> None:
    ana = _add_user(db_session)
    bruno = _add_user(db_session, name="Bruno", email="bruno@example.com")
    _befriend_web(db_session, ana, bruno)
    challenge = _make_challenge(db_session, ana)
    _login(client)

    response = client.post(
        f"/desafios/{challenge.id}/compartilhar",
        data={"username": "bruno"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/desafios"
    share = db_session.scalar(select(ChallengeShare))
    assert share is not None
    assert share.user_id == bruno.id
    assert share.status is ChallengeShareStatus.PENDING
    # O dono ve o amigo e o status do convite na lista.
    db_session.expire_all()
    listing = client.get("/desafios")
    assert "bruno" in listing.text
    assert "Convite pendente" in listing.text


def test_challenge_share_uses_styled_friend_suggestions(
    client: TestClient, db_session: Session
) -> None:
    ana = _add_user(db_session)
    bruno = _add_user(
        db_session,
        name="Bruno Jogador",
        email="bruno@example.com",
        username="jogador_com_nome_muito_longo",
    )
    _befriend_web(db_session, ana, bruno)
    _make_challenge(db_session, ana)
    _login(client)

    response = client.get("/desafios")

    assert response.status_code == 200
    assert 'role="listbox"' in response.text
    assert 'data-username="jogador_com_nome_muito_longo"' in response.text
    assert 'class="brand-mark chamfer-sm h-9 w-9 shrink-0 text-xs"' in response.text
    assert "jogador_com_nome_muito_longo" in response.text
    assert "whitespace-normal break-all" in response.text
    assert "input.value = '';" in response.text
    assert 'event.target.closest(\'button[type="submit"]\')' in response.text
    assert "<datalist" not in response.text


def test_share_challenge_rejects_non_friend_on_page(
    client: TestClient, db_session: Session
) -> None:
    ana = _add_user(db_session)
    _add_user(db_session, name="Bruno", email="bruno@example.com")
    challenge = _make_challenge(db_session, ana)
    _login(client)

    response = client.post(
        f"/desafios/{challenge.id}/compartilhar",
        data={"username": "bruno"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].startswith("/desafios?msg=")
    assert "amigos" in response.headers["location"]
    assert db_session.scalar(select(ChallengeShare)) is None


def test_accept_challenge_invite_on_page(client: TestClient, db_session: Session) -> None:
    ana = _add_user(db_session)
    bruno = _add_user(db_session, name="Bruno", email="bruno@example.com")
    _befriend_web(db_session, ana, bruno)
    challenge = _make_challenge(db_session, ana)
    share = ChallengeShare(
        challenge_id=challenge.id, user_id=bruno.id, status=ChallengeShareStatus.PENDING
    )
    db_session.add(share)
    db_session.commit()
    db_session.refresh(share)
    _login(client, email="bruno@example.com")

    invite_page = client.get("/desafios")
    assert "Convites de desafio" in invite_page.text
    assert "ana" in invite_page.text

    response = client.post(
        f"/desafios/convites/{share.id}/aceitar", follow_redirects=False
    )

    assert response.status_code == 303
    db_session.refresh(share)
    assert share.status is ChallengeShareStatus.ACCEPTED

    # Passa a ver o desafio como participante, com o placar.
    db_session.expire_all()
    listing = client.get("/desafios")
    assert "Compartilhado por" in listing.text
    assert "Placar do desafio" in listing.text
    assert "1º" in listing.text
    assert "2º" in listing.text
    assert "Sair do desafio" in listing.text


def test_decline_challenge_invite_on_page(client: TestClient, db_session: Session) -> None:
    ana = _add_user(db_session)
    bruno = _add_user(db_session, name="Bruno", email="bruno@example.com")
    _befriend_web(db_session, ana, bruno)
    challenge = _make_challenge(db_session, ana)
    share = ChallengeShare(
        challenge_id=challenge.id, user_id=bruno.id, status=ChallengeShareStatus.PENDING
    )
    db_session.add(share)
    db_session.commit()
    db_session.refresh(share)
    _login(client, email="bruno@example.com")

    response = client.post(
        f"/desafios/convites/{share.id}/recusar", follow_redirects=False
    )

    assert response.status_code == 303
    db_session.refresh(share)
    assert share.status is ChallengeShareStatus.DECLINED
    listing = client.get("/desafios")
    assert "Convites de desafio" not in listing.text
    assert "Você ainda não tem desafios." in listing.text


def test_leave_shared_challenge_on_page(client: TestClient, db_session: Session) -> None:
    ana = _add_user(db_session)
    bruno = _add_user(db_session, name="Bruno", email="bruno@example.com")
    _befriend_web(db_session, ana, bruno)
    challenge = _make_challenge(db_session, ana)
    share = ChallengeShare(
        challenge_id=challenge.id, user_id=bruno.id, status=ChallengeShareStatus.ACCEPTED
    )
    db_session.add(share)
    db_session.commit()
    db_session.refresh(share)
    _login(client, email="bruno@example.com")

    response = client.post(f"/desafios/{challenge.id}/sair", follow_redirects=False)

    assert response.status_code == 303
    assert db_session.scalar(select(ChallengeShare)) is None
    listing = client.get("/desafios")
    assert "Você ainda não tem desafios." in listing.text


# ---------------------------------------------------------------------------
# W7 - Doacoes (LivePix)
# ---------------------------------------------------------------------------


def test_donations_page_renders_qr_and_link(client: TestClient) -> None:
    response = client.get("/doacoes")

    assert response.status_code == 200
    assert "Apoie o DetoNOTE" in response.text
    assert "<svg" in response.text
    assert response.text.count(f'href="{settings.donation_url}"') == 1
    assert settings.donation_url not in response.text.replace(
        f'href="{settings.donation_url}"', ""
    )
    assert settings.donation_widget_url not in response.text
    assert "<iframe" not in response.text


def test_donations_page_visible_in_nav(client: TestClient) -> None:
    response = client.get("/doacoes")

    assert response.status_code == 200
    # Um link na navegacao larga e outro no menu compacto; nenhum no rodape.
    assert response.text.count('href="/doacoes"') == 2
    assert "/doacoes" in response.text
    assert "Doações" in response.text


# ---------------------------------------------------------------------------
# W8 - Onboarding (tutorial do primeiro acesso, disponivel no Perfil)
# ---------------------------------------------------------------------------


def test_first_login_redirects_new_player_to_onboarding(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session, onboarded=False)

    response = _login(client)

    assert response.status_code == 303
    assert response.headers["location"] == "/bem-vindo?next=/minha-biblioteca"


def test_new_player_keeps_destination_in_onboarding_link(
    client: TestClient, db_session: Session
) -> None:
    _add_user(db_session, onboarded=False)

    response = client.post(
        "/entrar",
        data={"email": "ana@example.com", "password": PASSWORD, "next": "/jogos"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/bem-vindo?next=/jogos"


def test_recurring_login_skips_onboarding(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)

    response = _login(client)

    assert response.status_code == 303
    assert response.headers["location"] == "/minha-biblioteca"


def test_onboarding_page_renders_all_steps(client: TestClient, db_session: Session) -> None:
    _add_user(db_session, onboarded=False)
    _login(client)

    response = client.get("/bem-vindo")

    assert response.status_code == 200
    assert "Bem-vindo ao DetoNOTE" in response.text
    assert "Coloque um jogo na biblioteca" in response.text
    assert "Mude o status de um jogo" in response.text
    assert "Compre pelo nosso link" in response.text
    assert "Como funciona o desafio" in response.text
    assert "<svg" in response.text


def test_onboarding_requires_login(client: TestClient) -> None:
    response = client.get("/bem-vindo", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/entrar?next=")


def test_onboarding_complete_marks_seen_and_redirects(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session, onboarded=False)
    _login(client)

    response = client.post(
        "/bem-vindo/concluir",
        data={"next": "/jogos", "action": "start"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/jogos"
    db_session.refresh(user)
    assert user.onboarding_seen_at is not None

    # Depois de concluir, o próximo login não repete o tutorial.
    client.post("/sair", follow_redirects=False)
    assert _login(client).headers["location"] == "/minha-biblioteca"


def test_onboarding_skip_marks_seen_and_goes_home(
    client: TestClient, db_session: Session
) -> None:
    user = _add_user(db_session, onboarded=False)
    _login(client)

    response = client.post(
        "/bem-vindo/concluir",
        data={"next": "/jogos", "action": "skip"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    # "Pular" leva ao início, mas ainda registra que o tutorial foi visto.
    assert response.headers["location"] == "/"
    db_session.refresh(user)
    assert user.onboarding_seen_at is not None


def test_profile_offers_to_replay_onboarding(client: TestClient, db_session: Session) -> None:
    _add_user(db_session)
    _login(client)

    response = client.get("/perfil")

    assert response.status_code == 200
    assert 'href="/bem-vindo"' in response.text
    assert "Ver tutorial novamente" in response.text
