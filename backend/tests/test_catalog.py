"""Testes da API publica do catalogo (jogos, plataformas e generos).

Contrato verificado:
- busca por titulo sem diferenciar maiusculas/minusculas (`q`);
- filtros por genero (`genre`) e por plataforma (`platform_id`);
- paginacao com `page`/`page_size` e metadados `total`;
- detalhe do jogo com plataformas aninhadas e 404 quando nao existir;
- detalhe do jogo expoe apenas as ofertas ativas (links de afiliado);
- plataformas ordenadas por nome e generos distintos/ordenados;
- catalogo e publico: nenhuma rota exige autenticacao.
"""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Game, GameOffer, GamePlatform, Platform


def _add_platform(db: Session, name: str, manufacturer: str | None = None) -> Platform:
    platform = Platform(name=name, manufacturer=manufacturer)
    db.add(platform)
    db.commit()
    db.refresh(platform)
    return platform


def _add_game(
    db: Session,
    *,
    title: str,
    slug: str,
    genre: str | None = None,
    release_date: date | None = None,
    platforms: list[Platform] | None = None,
) -> Game:
    game = Game(
        title=title,
        slug=slug,
        genre=genre,
        release_date=release_date,
    )
    db.add(game)
    db.flush()
    for platform in platforms or []:
        db.add(GamePlatform(game_id=game.id, platform_id=platform.id))
    db.commit()
    db.refresh(game)
    return game


def test_list_games_returns_all_by_default(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight", genre="Metroidvania")
    _add_game(db_session, title="Celeste", slug="celeste", genre="Plataforma")

    response = client.get("/api/v1/games")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert [item["title"] for item in body["items"]] == ["Celeste", "Hollow Knight"]


def test_list_games_search_is_case_insensitive(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/api/v1/games", params={"q": "HOLLOW"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["slug"] == "hollow-knight"


def test_list_games_search_matches_partial_title(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="The Legend of Zelda", slug="zelda")
    _add_game(db_session, title="Super Mario Odyssey", slug="mario")

    response = client.get("/api/v1/games", params={"q": "legend"})

    assert response.status_code == 200
    assert [item["slug"] for item in response.json()["items"]] == ["zelda"]


def test_list_games_filters_by_genre(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight", genre="Metroidvania")
    _add_game(db_session, title="Elden Ring", slug="elden-ring", genre="RPG de ação")

    response = client.get("/api/v1/games", params={"genre": "metroidvania"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["genre"] == "Metroidvania"


def test_list_games_filters_by_platform(client: TestClient, db_session: Session) -> None:
    switch = _add_platform(db_session, "Nintendo Switch", "Nintendo")
    pc = _add_platform(db_session, "PC", None)
    _add_game(db_session, title="Zelda", slug="zelda", platforms=[switch])
    _add_game(db_session, title="Counter-Strike", slug="counter-strike", platforms=[pc])

    response = client.get("/api/v1/games", params={"platform_id": switch.id})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["slug"] == "zelda"


def test_list_games_combines_new_release_and_platform_filters(
    client: TestClient,
    db_session: Session,
) -> None:
    switch = _add_platform(db_session, "Nintendo Switch")
    pc = _add_platform(db_session, "PC")
    _add_game(
        db_session,
        title="Celeste",
        slug="celeste",
        genre="Plataforma",
        release_date=date.today(),
        platforms=[switch],
    )
    _add_game(
        db_session,
        title="Hollow Knight",
        slug="hollow-knight",
        genre="Metroidvania",
        release_date=date(2017, 2, 24),
        platforms=[switch],
    )
    _add_game(
        db_session,
        title="Jogo Novo no PC",
        slug="jogo-novo-pc",
        release_date=date.today(),
        platforms=[pc],
    )

    response = client.get(
        "/api/v1/games",
        params={"new_releases": "true", "platform_id": switch.id},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["slug"] == "celeste"
    assert body["items"][0]["is_new_release"] is True


def test_list_games_filters_by_multiple_platforms(
    client: TestClient, db_session: Session
) -> None:
    switch = _add_platform(db_session, "Nintendo Switch", "Nintendo")
    switch2 = _add_platform(db_session, "Nintendo Switch 2", "Nintendo")
    pc = _add_platform(db_session, "PC", None)
    _add_game(db_session, title="Zelda", slug="zelda", platforms=[switch])
    _add_game(db_session, title="Mario", slug="mario", platforms=[switch2])
    _add_game(db_session, title="Counter-Strike", slug="counter-strike", platforms=[pc])

    response = client.get(
        "/api/v1/games",
        params=[("platform_id", switch.id), ("platform_id", switch2.id)],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [item["slug"] for item in body["items"]] == ["mario", "zelda"]


def test_list_games_sorts_titles_descending(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_game(db_session, title="Celeste", slug="celeste")

    response = client.get("/api/v1/games", params={"sort": "desc"})

    assert response.status_code == 200
    body = response.json()
    assert [item["title"] for item in body["items"]] == ["Hollow Knight", "Celeste"]


def test_list_games_rejects_invalid_sort(client: TestClient) -> None:
    response = client.get("/api/v1/games", params={"sort": "banana"})

    assert response.status_code == 422


def test_list_games_paginates(client: TestClient, db_session: Session) -> None:
    for index in range(3):
        _add_game(db_session, title=f"Jogo {index}", slug=f"jogo-{index}")

    first = client.get("/api/v1/games", params={"page": 1, "page_size": 2}).json()
    second = client.get("/api/v1/games", params={"page": 2, "page_size": 2}).json()

    assert first["total"] == 3
    assert len(first["items"]) == 2
    assert len(second["items"]) == 1
    assert first["items"][0]["title"] == "Jogo 0"


def test_list_games_rejects_invalid_page_size(client: TestClient) -> None:
    response = client.get("/api/v1/games", params={"page_size": 999})

    assert response.status_code == 422


def test_get_game_returns_detail_with_platforms(client: TestClient, db_session: Session) -> None:
    switch = _add_platform(db_session, "Nintendo Switch", "Nintendo")
    game = _add_game(
        db_session,
        title="Hollow Knight",
        slug="hollow-knight",
        genre="Metroidvania",
        release_date=date(2017, 2, 24),
        platforms=[switch],
    )

    response = client.get(f"/api/v1/games/{game.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Hollow Knight"
    assert body["release_date"] == "2017-02-24"
    assert body["platforms"][0]["platform"]["name"] == "Nintendo Switch"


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


def test_get_game_exposes_active_offers(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session, title="Hollow Knight", slug="hollow-knight")
    _add_offer(db_session, game, store="Loja A", url="https://a.example.com/hk")

    response = client.get(f"/api/v1/games/{game.id}")

    assert response.status_code == 200
    offers = response.json()["offers"]
    assert len(offers) == 1
    assert offers[0]["store"] == "Loja A"
    assert offers[0]["url"] == "https://a.example.com/hk"
    assert offers[0]["price_cents"] == 19990
    assert offers[0]["currency"] == "BRL"
    assert offers[0]["platform"] is None


def test_get_game_exposes_offer_platform(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session, title="Elden Ring", slug="elden-ring")
    switch = _add_platform(db_session, "Nintendo Switch 2", "Nintendo")
    _add_offer(
        db_session,
        game,
        store="Loja A",
        url="https://a.example.com/elden-ring",
        platform=switch,
    )

    response = client.get(f"/api/v1/games/{game.id}")

    assert response.status_code == 200
    offers = response.json()["offers"]
    assert offers[0]["platform"]["name"] == "Nintendo Switch 2"
    assert offers[0]["platform"]["manufacturer"] == "Nintendo"


def test_get_game_excludes_inactive_offers(client: TestClient, db_session: Session) -> None:
    game = _add_game(db_session, title="Celeste", slug="celeste")
    _add_offer(db_session, game, store="Loja A", url="https://a.example.com/celeste")
    _add_offer(
        db_session,
        game,
        store="Loja Desativada",
        url="https://b.example.com/celeste",
        is_active=False,
    )

    response = client.get(f"/api/v1/games/{game.id}")

    assert response.status_code == 200
    stores = [offer["store"] for offer in response.json()["offers"]]
    assert stores == ["Loja A"]


def test_get_unknown_game_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/games/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Jogo não encontrado."


def test_list_platforms_is_ordered_by_name(client: TestClient, db_session: Session) -> None:
    _add_platform(db_session, "PlayStation 5", "Sony")
    _add_platform(db_session, "Nintendo Switch", "Nintendo")

    response = client.get("/api/v1/platforms")

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Nintendo Switch", "PlayStation 5"]


def test_list_genres_is_distinct_and_sorted(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="A", slug="a", genre="RPG")
    _add_game(db_session, title="B", slug="b", genre="Aventura")
    _add_game(db_session, title="C", slug="c", genre="RPG")
    _add_game(db_session, title="D", slug="d", genre=None)

    response = client.get("/api/v1/genres")

    assert response.status_code == 200
    assert response.json() == ["Aventura", "RPG"]


def test_list_genres_merges_accent_variants(client: TestClient, db_session: Session) -> None:
    # O mesmo genero pode estar gravado com e sem acento; a opcao nao deve duplicar.
    _add_game(db_session, title="A", slug="a", genre="Simulacao")
    _add_game(db_session, title="B", slug="b", genre="Simulação")
    _add_game(db_session, title="C", slug="c", genre="Simulação")

    response = client.get("/api/v1/genres")

    assert response.status_code == 200
    # Vence a grafia usada pela maioria dos jogos.
    assert response.json() == ["Simulação"]


def test_list_games_genre_filter_matches_accent_variants(
    client: TestClient, db_session: Session
) -> None:
    _add_game(db_session, title="A", slug="a", genre="Simulacao")
    _add_game(db_session, title="B", slug="b", genre="Simulação")
    _add_game(db_session, title="C", slug="c", genre="Aventura")

    response = client.get("/api/v1/games", params={"genre": "Simulação"})

    assert response.status_code == 200
    # Filtrar por uma grafia tambem traz os jogos gravados com a outra.
    assert sorted(item["slug"] for item in response.json()["items"]) == ["a", "b"]


def test_list_games_filters_by_multiple_genres(client: TestClient, db_session: Session) -> None:
    _add_game(db_session, title="Hades", slug="hades", genre="Roguelike")
    _add_game(db_session, title="Devil May Cry", slug="devil-may-cry", genre="Acao")
    _add_game(db_session, title="Celeste", slug="celeste", genre="Plataforma")

    # Varios generos combinam por OU logico.
    response = client.get(
        "/api/v1/games",
        params=[("genre", "Roguelike"), ("genre", "Acao")],
    )

    assert response.status_code == 200
    assert sorted(item["slug"] for item in response.json()["items"]) == [
        "devil-may-cry",
        "hades",
    ]
