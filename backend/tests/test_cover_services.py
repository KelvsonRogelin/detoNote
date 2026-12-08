from __future__ import annotations

from datetime import date
from io import BytesIO

import httpx
import pytest
from PIL import Image

from app.core.cover_matching import evaluate_game_match, normalize_game_title, rank_vertical_grids
from app.core.game_covers import GameCoverStore, InvalidGameCover, MAX_COVER_BYTES
from app.core.steamgriddb import (
    API_BASE_URL,
    SteamGridDBAuthenticationError,
    SteamGridDBClient,
    SteamGridDBError,
    SteamGridDBNotConfigured,
    SteamGridDBRateLimitError,
)


def _image_bytes(image_format: str = "JPEG", size: tuple[int, int] = (600, 900)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color=(30, 80, 120)).save(buffer, format=image_format)
    return buffer.getvalue()


def _client(
    handler,
    *,
    image_handler=None,
    api_key: str = "test-secret-key",
    sleeps: list[float] | None = None,
) -> tuple[SteamGridDBClient, httpx.Client, httpx.Client]:
    api_http = httpx.Client(
        base_url=API_BASE_URL,
        transport=httpx.MockTransport(handler),
    )
    image_http = httpx.Client(
        transport=httpx.MockTransport(image_handler or handler),
    )
    client = SteamGridDBClient(
        api_key,
        api_client=api_http,
        image_client=image_http,
        minimum_interval=0,
        sleep=(sleeps.append if sleeps is not None else lambda _: None),
    )
    return client, api_http, image_http


def test_steamgriddb_search_uses_bearer_and_encodes_title() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-secret-key"
        assert b"/search/autocomplete/Pok%C3%A9mon%20Cafe" in request.url.raw_path
        return httpx.Response(
            200,
            json={"success": True, "data": [{"id": 12, "name": "Pokémon Café"}]},
        )

    client, api_http, image_http = _client(handler)
    try:
        assert client.search_games("Pokémon Cafe") == [{"id": 12, "name": "Pokémon Café"}]
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_grid_search_supports_exact_then_unrestricted_dimensions() -> None:
    requests: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url)
        return httpx.Response(200, json={"success": True, "data": []})

    client, api_http, image_http = _client(handler)
    try:
        client.get_grids(42)
        client.get_grids(42, dimensions=None)
        assert dict(requests[0].params) == {"dimensions": "600x900"}
        assert dict(requests[1].params) == {}
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_steamgriddb_authentication_failure_does_not_expose_key() -> None:
    client, api_http, image_http = _client(
        lambda _: httpx.Response(403),
        api_key="private-test-key",
    )
    try:
        with pytest.raises(SteamGridDBAuthenticationError) as error:
            client.search_games("Celeste")
        assert "private-test-key" not in str(error.value)
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_steamgriddb_requires_a_configured_key() -> None:
    client, api_http, image_http = _client(lambda _: httpx.Response(500), api_key="")
    try:
        with pytest.raises(SteamGridDBNotConfigured):
            client.search_games("Celeste")
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_steamgriddb_retries_rate_limit_with_bounded_wait() -> None:
    attempts = 0
    sleeps: list[float] = []

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json={"success": True, "data": []})

    client, api_http, image_http = _client(handler, sleeps=sleeps)
    try:
        assert client.search_games("Celeste") == []
        assert attempts == 2
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_steamgriddb_stops_after_repeated_rate_limit() -> None:
    client, api_http, image_http = _client(lambda _: httpx.Response(429))
    try:
        with pytest.raises(SteamGridDBRateLimitError):
            client.search_games("Celeste")
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_cover_download_does_not_send_api_key_to_cdn() -> None:
    content = _image_bytes()

    def image_handler(request: httpx.Request) -> httpx.Response:
        assert "Authorization" not in request.headers
        return httpx.Response(200, content=content)

    client, api_http, image_http = _client(
        lambda _: httpx.Response(200, json={"success": True, "data": []}),
        image_handler=image_handler,
    )
    try:
        assert client.download_image(
            "https://cdn2.steamgriddb.com/grid/cover.jpg"
        ) == content
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_cover_download_rejects_untrusted_hosts() -> None:
    client, api_http, image_http = _client(lambda _: httpx.Response(200))
    try:
        with pytest.raises(SteamGridDBError, match="URL da capa"):
            client.download_image("https://example.com/cover.jpg")
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_cover_download_retries_temporary_server_error() -> None:
    attempts = 0
    content = _image_bytes()

    def image_handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503)
        return httpx.Response(200, content=content)

    client, api_http, image_http = _client(
        lambda _: httpx.Response(200),
        image_handler=image_handler,
    )
    try:
        assert client.download_image(
            "https://cdn.steamgriddb.com/grid/cover.jpg"
        ) == content
        assert attempts == 2
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_cover_download_rejects_oversized_content_length() -> None:
    client, api_http, image_http = _client(
        lambda _: httpx.Response(200, headers={"Content-Length": str(MAX_COVER_BYTES + 1)}),
    )
    try:
        with pytest.raises(SteamGridDBError, match="5 MB"):
            client.download_image("https://cdn.steamgriddb.com/grid/large.jpg")
    finally:
        client.close()
        api_http.close()
        image_http.close()


def test_title_normalization_ignores_accents_case_punctuation_and_spaces() -> None:
    assert normalize_game_title("  Pokémon: Café   ReMix ") == "pokemon cafe remix"


def test_exact_title_match_is_automatic_after_normalization() -> None:
    result = evaluate_game_match(
        "Pokémon Café ReMix",
        [{"id": 1, "name": "Pokemon Cafe Remix"}],
    )
    assert result.status == "exact"
    assert result.selected is not None
    assert result.selected["id"] == 1


def test_high_confidence_title_match_is_automatic() -> None:
    result = evaluate_game_match(
        "Hollow Knight",
        [{"id": 1, "name": "Hollow Knights"}],
    )
    assert result.status == "high_confidence"
    assert result.selected is not None


def test_decorated_prefix_title_matches_the_core_game() -> None:
    result = evaluate_game_match(
        "Civilization VII",
        [
            {"id": 5454366, "name": "Sid Meier's Civilization® VII"},
            {"id": 5523669, "name": "Civilization Idle"},
            {"id": 5482958, "name": "Civilization Builder"},
        ],
    )
    assert result.status == "high_confidence"
    assert result.selected is not None
    assert result.selected["id"] == 5454366


def test_sequential_title_is_not_prioritized_over_exact_match() -> None:
    result = evaluate_game_match(
        "Hollow Knight",
        [
            {"id": 1, "name": "Hollow Knight"},
            {"id": 2, "name": "Hollow Knight: Silksong"},
        ],
    )
    assert result.status == "exact"
    assert result.selected is not None
    assert result.selected["id"] == 1


def test_exact_title_wins_over_near_duplicate_in_same_franchise() -> None:
    result = evaluate_game_match(
        "Final Fantasy VI",
        [
            {"id": 1, "name": "Final Fantasy VI"},
            {"id": 2, "name": "Final Fantasy VII"},
            {"id": 3, "name": "Final Fantasy VI Advance"},
        ],
    )
    assert result.status == "exact"
    assert result.selected is not None
    assert result.selected["id"] == 1


def test_duplicate_exact_results_require_manual_review() -> None:
    result = evaluate_game_match(
        "Celeste",
        [{"id": 1, "name": "Celeste"}, {"id": 2, "name": "Celeste"}],
    )
    assert result.status == "review"
    assert result.selected is None
    assert len(result.candidates) == 2


def test_metadata_conflict_requires_manual_review() -> None:
    result = evaluate_game_match(
        "Celeste",
        [{"id": 1, "name": "Celeste", "year": 2020}],
        release_date=date(2018, 1, 25),
        platforms=["PC"],
    )
    assert result.status == "review"
    assert result.selected is None


def test_no_candidate_is_reported_as_not_found() -> None:
    result = evaluate_game_match("Celeste", [])
    assert result.status == "not_found"
    assert result.selected is None


def test_vertical_grids_prioritize_600_by_900_and_reject_landscape() -> None:
    result = rank_vertical_grids(
        [
            {"id": 1, "url": "https://cdn.steamgriddb.com/other.jpg", "width": 640, "height": 960},
            {"id": 2, "url": "https://cdn.steamgriddb.com/exact.jpg", "width": 600, "height": 900},
            {"id": 3, "url": "https://cdn.steamgriddb.com/landscape.jpg", "width": 900, "height": 600},
        ]
    )
    assert [grid["id"] for grid in result] == [2, 1]
    assert all(grid["recommended"] is True for grid in result)


def test_relaxed_grid_listing_accepts_images_outside_vertical_standard() -> None:
    grids = [
        {"id": 1, "url": "https://cdn.steamgriddb.com/landscape.jpg", "width": 920, "height": 430},
        {"id": 2, "url": "https://cdn.steamgriddb.com/small.jpg", "width": 200, "height": 300},
    ]
    assert rank_vertical_grids(grids) == []

    relaxed = rank_vertical_grids(grids, strict=False)

    assert [grid["id"] for grid in relaxed] == [2, 1]
    assert all(grid["recommended"] is False for grid in relaxed)


def test_relaxed_grid_listing_keeps_recommended_covers_first() -> None:
    relaxed = rank_vertical_grids(
        [
            {"id": 1, "url": "https://cdn.steamgriddb.com/landscape.jpg", "width": 920, "height": 430},
            {"id": 2, "url": "https://cdn.steamgriddb.com/exact.jpg", "width": 600, "height": 900},
        ],
        strict=False,
    )
    assert [grid["id"] for grid in relaxed] == [2, 1]
    assert [grid["recommended"] for grid in relaxed] == [True, False]


def test_cover_store_validates_image_and_reuses_file_after_restart(tmp_path) -> None:
    content = _image_bytes()
    first = GameCoverStore(tmp_path).save(content)
    second = GameCoverStore(tmp_path).save(content)

    assert first.url.startswith("/static/img/games/")
    assert len(first.path.stem) == 32
    assert first.path.is_file()
    assert second.reused is True
    assert second.path == first.path
    assert len(list(tmp_path.iterdir())) == 1


def test_cover_store_rejects_invalid_or_oversized_download(tmp_path) -> None:
    store = GameCoverStore(tmp_path)
    with pytest.raises(InvalidGameCover):
        store.save(b"\xff\xd8\xff\xd9")
    with pytest.raises(InvalidGameCover, match="5 MB"):
        store.save(b"x" * (MAX_COVER_BYTES + 1))
    assert list(tmp_path.iterdir()) == []
