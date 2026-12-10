from __future__ import annotations

import csv
import re
from io import BytesIO, StringIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin import routes as admin_routes
from app.core import cover_automation as cover_automation_core
from app.core.security import hash_password
from app.core.steamgriddb import SteamGridDBError
from app.models import (
    CoverAutomationItem,
    CoverAutomationJob,
    Game,
    GamePlatform,
    Platform,
    User,
)

ADMIN_EMAIL = "cover-admin@example.com"
ADMIN_PASSWORD = "safe-admin-password"


def _image_bytes(width: int = 600, height: int = 900) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (width, height), color=(30, 80, 120)).save(buffer, format="JPEG")
    return buffer.getvalue()


class _FakeSteamGridDBClient:
    search_results: dict[str, list[dict]] = {}
    grid_results: dict[int, dict[str | None, list[dict]]] = {}
    grid_requests: list[tuple[int, str | None]] = []
    failures: set[str] = set()
    downloads: int = 0
    download_content: bytes | None = None

    def __init__(self, api_key: str | None) -> None:
        self.api_key = api_key

    def __enter__(self) -> _FakeSteamGridDBClient:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def close(self) -> None:
        return None

    def search_games(self, title: str) -> list[dict]:
        if title in self.failures:
            raise SteamGridDBError("Falha simulada da API.")
        return self.search_results.get(title, [{"id": 101, "name": title}])

    def get_grids(
        self,
        game_id: int,
        *,
        dimensions: str | None = "600x900",
    ) -> list[dict]:
        type(self).grid_requests.append((game_id, dimensions))
        if game_id in type(self).grid_results:
            return type(self).grid_results[game_id].get(dimensions, [])
        return [
            {
                "id": game_id + 1000,
                "url": f"https://cdn.steamgriddb.com/grid/{game_id}.jpg",
                "thumb": f"https://cdn.steamgriddb.com/thumb/{game_id}.jpg",
                "width": 600,
                "height": 900,
            }
        ]

    def download_image(self, url: str) -> bytes:
        type(self).downloads += 1
        return type(self).download_content or _image_bytes()


def _patch_steamgriddb(monkeypatch, tmp_path) -> None:
    _FakeSteamGridDBClient.search_results = {}
    _FakeSteamGridDBClient.grid_results = {}
    _FakeSteamGridDBClient.grid_requests = []
    _FakeSteamGridDBClient.failures = set()
    _FakeSteamGridDBClient.downloads = 0
    _FakeSteamGridDBClient.download_content = None
    monkeypatch.setattr(admin_routes.settings, "steamgriddb_api_key", "test-key")
    monkeypatch.setattr(admin_routes, "COVER_DIRECTORY", tmp_path / "games")
    monkeypatch.setattr(admin_routes, "SteamGridDBClient", _FakeSteamGridDBClient)
    monkeypatch.setattr(
        cover_automation_core,
        "SteamGridDBClient",
        _FakeSteamGridDBClient,
    )


def _login_admin(client: TestClient, db: Session) -> None:
    db.add(
        User(
            name="Admin de Capas",
            email=ADMIN_EMAIL,
            password_hash=hash_password(ADMIN_PASSWORD),
            is_admin=True,
        )
    )
    db.commit()
    response = client.post(
        "/admin/login",
        data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 303


def _create_game(
    db: Session,
    title: str,
    *,
    cover_url: str | None = None,
    platform: Platform | None = None,
) -> Game:
    game = Game(title=title, slug=title.lower().replace(" ", "-"), cover_url=cover_url)
    if platform is not None:
        game.platforms.append(GamePlatform(platform=platform))
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def _job_id(response) -> int:
    location = response.headers["location"]
    return int(location.split("job_id=")[1].split("&")[0])


def _preview_and_finish_search(client: TestClient, job_id: int) -> dict:
    response = client.post(f"/admin/capas-automaticas/jobs/{job_id}/lote")
    assert response.status_code == 200
    return response.json()


def test_automatic_cover_page_requires_admin(client: TestClient) -> None:
    response = client.get("/admin/capas-automaticas", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_preview_does_not_download_or_change_game(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Hollow Knight")

    response = client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    job_id = _job_id(response)
    progress = _preview_and_finish_search(client, job_id)

    db_session.refresh(game)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert response.status_code == 303
    assert progress["status"] == "preview_complete"
    assert item is not None and item.preview_status == "exact"
    assert game.cover_url is None
    assert _FakeSteamGridDBClient.downloads == 0
    assert not admin_routes.COVER_DIRECTORY.exists()


def test_failure_in_one_game_does_not_stop_the_batch(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    _create_game(db_session, "Broken Search")
    _create_game(db_session, "Good Search")
    _FakeSteamGridDBClient.failures = {"Broken Search"}

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    progress = _preview_and_finish_search(client, job_id)
    items = list(
        db_session.scalars(
            select(CoverAutomationItem)
            .where(CoverAutomationItem.job_id == job_id)
            .order_by(CoverAutomationItem.id)
        ).all()
    )

    assert progress["status"] == "preview_complete"
    assert [item.preview_status for item in items] == ["error", "exact"]


def test_admin_can_run_test_and_persist_associated_cover(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Celeste")

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None

    response = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/teste",
        data={"item_ids": [str(item.id)]},
        follow_redirects=False,
    )
    assert response.status_code == 303
    applied = client.post(f"/admin/capas-automaticas/jobs/{job_id}/lote").json()

    db_session.refresh(game)
    db_session.refresh(item)
    assert applied["status"] == "preview_complete"
    assert applied["applied"] == 1
    assert game.cover_url is not None
    assert game.cover_url.startswith("/static/img/games/")
    stored_file = admin_routes.COVER_DIRECTORY / game.cover_url.rsplit("/", 1)[-1]
    assert stored_file.is_file()
    assert stored_file.read_bytes() == _image_bytes()
    assert item.application_status == "applied"


def test_applied_batch_releases_review_payload(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Celeste")

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None and item.candidates and item.grid_options

    client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/teste",
        data={"item_ids": [str(item.id)]},
        follow_redirects=False,
    )
    progress = client.post(f"/admin/capas-automaticas/jobs/{job_id}/lote").json()

    db_session.refresh(item)
    assert progress["applied"] == 1
    assert progress["released"] == 1
    # A capa usada continua registrada, mas as listas de revisão são descartadas.
    assert item.candidates == []
    assert item.grid_options == []
    assert item.selected_grid_url is not None
    assert item.local_cover_url is not None


def test_completed_full_job_releases_all_review_payload(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    _create_game(db_session, "Celeste")
    _create_game(db_session, "Hades")

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)

    started = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/completo",
        follow_redirects=False,
    )
    assert started.status_code == 303
    result = client.post(f"/admin/capas-automaticas/jobs/{job_id}/lote").json()

    job = db_session.scalar(
        select(CoverAutomationJob).where(CoverAutomationJob.id == job_id)
    )
    items = db_session.scalars(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    ).all()

    assert result["status"] == "completed"
    assert result["applied"] == 2
    assert result["released"] == 2
    assert job is not None and job.status == "completed"
    assert all(item.candidates == [] and item.grid_options == [] for item in items)


def test_completed_job_page_releases_leftover_payload(
    client: TestClient,
    db_session: Session,
) -> None:
    _login_admin(client, db_session)
    game = _create_game(db_session, "Celeste")
    job = CoverAutomationJob(
        mode="full",
        status="completed",
        include_existing=False,
        replace_existing=False,
        total=1,
        processed=1,
    )
    db_session.add(job)
    db_session.flush()
    item = CoverAutomationItem(
        job_id=job.id,
        game_id=game.id,
        preview_status="exact",
        application_status="applied",
        candidates=[{"id": 10, "name": "Celeste", "grids": []}],
        grid_options=[{"id": 1010, "url": "https://cdn.steamgriddb.com/grid/x.jpg"}],
        selected_grid_url="https://cdn.steamgriddb.com/grid/x.jpg",
        local_cover_url="/static/img/games/x.jpg",
    )
    db_session.add(item)
    db_session.commit()

    page = client.get(f"/admin/capas-automaticas?job_id={job.id}")

    assert page.status_code == 200
    db_session.refresh(item)
    assert item.candidates == []
    assert item.grid_options == []
    assert item.selected_grid_url == "https://cdn.steamgriddb.com/grid/x.jpg"
    assert item.local_cover_url == "/static/img/games/x.jpg"


def test_invalid_download_is_rejected_without_associating_cover(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Invalid Cover")
    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None
    client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/teste",
        data={"item_ids": [str(item.id)]},
        follow_redirects=False,
    )
    _FakeSteamGridDBClient.download_content = b"\xff\xd8\xff not a valid image"

    progress = client.post(f"/admin/capas-automaticas/jobs/{job_id}/lote").json()

    db_session.refresh(game)
    db_session.refresh(item)
    assert progress["status"] == "preview_complete"
    assert item.application_status == "error"
    assert game.cover_url is None
    assert not admin_routes.COVER_DIRECTORY.exists()


def test_manual_review_can_inspect_and_approve_vertical_cover(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Celeste")
    _FakeSteamGridDBClient.search_results["Celeste"] = [
        {"id": 10, "name": "Celeste"},
        {"id": 11, "name": "Celeste"},
    ]

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None and item.preview_status == "review"

    inspected = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/inspecionar",
        data={"candidate_id": 10},
        follow_redirects=False,
    )
    assert inspected.status_code == 303
    db_session.refresh(item)
    candidate = next(candidate for candidate in item.candidates if candidate["id"] == 10)
    grid = candidate["grids"][0]

    approved = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/aprovar",
        data={"candidate_id": 10, "grid_id": grid["id"]},
        follow_redirects=False,
    )
    db_session.refresh(item)
    db_session.refresh(game)
    assert approved.status_code == 303
    assert item.preview_status == "approved"
    assert item.match_status == "manual"
    assert game.cover_url is None

    page = client.get(f"/admin/capas-automaticas?job_id={job_id}")
    assert "/admin/capas-automaticas/imagem?url=" in page.text


def test_manual_review_falls_back_to_other_vertical_dimensions_and_keeps_page(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    _create_game(db_session, "Civilization VII")
    _FakeSteamGridDBClient.search_results["Civilization VII"] = [
        {"id": 10, "name": "Civilization VII"},
        {"id": 11, "name": "Civilization VII"},
    ]
    alternate_grid = {
        "id": 1010,
        "url": "https://cdn.steamgriddb.com/grid/civ-vii.jpg",
        "thumb": "https://cdn.steamgriddb.com/thumb/civ-vii.jpg",
        "width": 620,
        "height": 930,
    }
    _FakeSteamGridDBClient.grid_results = {
        10: {"600x900": [], None: [alternate_grid]}
    }

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None and item.preview_status == "review"

    response = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/inspecionar",
        data={"candidate_id": 10, "result_page": 2},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert "result_page=2" in response.headers["location"]
    # A âncora devolve o admin à lista de capas do jogo, sem voltar ao topo.
    assert response.headers["location"].endswith(f"#opcoes-{item.id}-10")
    assert _FakeSteamGridDBClient.grid_requests == [
        (10, "600x900"),
        (10, None),
    ]
    db_session.refresh(item)
    candidate = next(candidate for candidate in item.candidates if candidate["id"] == 10)
    assert candidate["grids"][0]["id"] == alternate_grid["id"]
    assert candidate["grids"][0]["width"] == alternate_grid["width"]
    assert item.reason is None

    page = client.get(response.headers["location"])
    assert "620" in page.text and "930" in page.text
    assert "Atenção" not in page.text
    # Oculta o conteúdo até rolar até a âncora, evitando o "pulo" ao topo.
    assert "pre-scroll" in page.text


def test_exact_match_shows_preselected_cover_and_allows_an_alternative(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Cyberpunk 2077: Phantom Liberty")
    _FakeSteamGridDBClient.search_results[game.title] = [
        {"id": 10, "name": game.title}
    ]
    selected_grid = {
        "id": 1010,
        "url": "https://cdn.steamgriddb.com/grid/cyberpunk-default.jpg",
        "thumb": "https://cdn.steamgriddb.com/thumb/cyberpunk-default.jpg",
        "width": 600,
        "height": 900,
    }
    alternate_grid = {
        "id": 1011,
        "url": "https://cdn.steamgriddb.com/grid/cyberpunk-alternate.jpg",
        "thumb": "https://cdn.steamgriddb.com/thumb/cyberpunk-alternate.jpg",
        "width": 620,
        "height": 930,
    }
    _FakeSteamGridDBClient.grid_results = {
        10: {"600x900": [selected_grid], None: [selected_grid, alternate_grid]}
    }

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None
    assert item.preview_status == "exact"
    assert item.selected_grid_id == selected_grid["id"]

    initial_page = client.get(f"/admin/capas-automaticas?job_id={job_id}")
    assert "confiança 100%" in initial_page.text
    assert "Pré-selecionada" in initial_page.text
    assert "Ver opções de capa" in initial_page.text
    assert not re.search(r"<details[^>]*\bopen\b", initial_page.text)

    inspected = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/inspecionar",
        data={"candidate_id": 10, "result_page": 1},
        follow_redirects=False,
    )
    assert inspected.status_code == 303
    assert "expanded_item_id=" in inspected.headers["location"]
    assert inspected.headers["location"].endswith(f"#opcoes-{item.id}-10")
    inspected_page = client.get(inspected.headers["location"])
    assert re.search(r"<details[^>]*\bopen\b", inspected_page.text)
    db_session.refresh(item)
    candidate = next(candidate for candidate in item.candidates if candidate["id"] == 10)
    assert {grid["id"] for grid in candidate["grids"]} == {1010, 1011}

    approved = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/aprovar",
        data={"candidate_id": 10, "grid_id": alternate_grid["id"], "result_page": 1},
        follow_redirects=False,
    )
    db_session.refresh(item)
    assert approved.status_code == 303
    assert approved.headers["location"].endswith(f"#item-{item.id}")
    assert item.preview_status == "approved"
    assert item.match_status == "manual"
    assert item.selected_grid_id == alternate_grid["id"]
    assert item.selected_grid_url == alternate_grid["url"]


def test_manual_review_shows_warning_when_candidate_has_no_vertical_covers(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    _create_game(db_session, "Civilization VII")
    _FakeSteamGridDBClient.search_results["Civilization VII"] = [
        {"id": 10, "name": "Civilization VII"},
        {"id": 11, "name": "Civilization VII"},
    ]
    _FakeSteamGridDBClient.grid_results = {10: {"600x900": [], None: []}}

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None

    response = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/inspecionar",
        data={"candidate_id": 10},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert "level=warning" in response.headers["location"]
    # Sem imagens, a âncora cai no próprio item (não há bloco de opções).
    assert response.headers["location"].endswith(f"#item-{item.id}")
    page = client.get(response.headers["location"])
    assert "Nenhuma imagem de capa foi encontrada" in page.text
    assert "Atenção" in page.text


def test_manual_review_lists_images_outside_vertical_standard(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Civilization VII")
    _FakeSteamGridDBClient.search_results["Civilization VII"] = [
        {"id": 10, "name": "Civilization VII"},
        {"id": 11, "name": "Civilization VII"},
    ]
    wide_grid = {
        "id": 2010,
        "url": "https://cdn.steamgriddb.com/grid/civilization-wide.jpg",
        "thumb": "https://cdn.steamgriddb.com/thumb/civilization-wide.jpg",
        "width": 920,
        "height": 430,
    }
    _FakeSteamGridDBClient.grid_results = {10: {"600x900": [], None: [wide_grid]}}

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None

    inspected = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/inspecionar",
        data={"candidate_id": 10, "result_page": 1},
        follow_redirects=False,
    )

    assert inspected.status_code == 303
    assert "level=warning" not in inspected.headers["location"]
    page = client.get(inspected.headers["location"])
    assert "fora do padrão" in page.text
    db_session.refresh(item)
    candidate = next(entry for entry in item.candidates if entry["id"] == 10)
    assert [grid["id"] for grid in candidate["grids"]] == [wide_grid["id"]]
    assert candidate["grids"][0]["recommended"] is False

    approved = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/itens/{item.id}/aprovar",
        data={"candidate_id": 10, "grid_id": wide_grid["id"], "result_page": 1},
        follow_redirects=False,
    )
    assert approved.status_code == 303
    db_session.refresh(item)
    assert item.preview_status == "approved"

    _FakeSteamGridDBClient.download_content = _image_bytes(920, 430)
    client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/teste",
        data={"item_ids": [str(item.id)]},
        follow_redirects=False,
    )
    progress = client.post(f"/admin/capas-automaticas/jobs/{job_id}/lote").json()

    db_session.refresh(game)
    db_session.refresh(item)
    assert progress["applied"] == 1
    assert item.application_status == "applied"
    assert game.cover_url is not None
    assert game.cover_url.startswith("/static/img/games/")
    stored_file = admin_routes.COVER_DIRECTORY / game.cover_url.rsplit("/", 1)[-1]
    assert stored_file.is_file()
    assert stored_file.read_bytes() == _image_bytes(920, 430)


def test_cover_with_existing_is_preserved_unless_explicitly_replaced(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Existing Cover", cover_url="/static/img/games/original.jpg")

    default_job = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    assert db_session.scalar(
        select(CoverAutomationItem.id).where(CoverAutomationItem.job_id == default_job)
    ) is None

    job_id = _job_id(
        client.post(
            "/admin/capas-automaticas/preview",
            data={"game_id": str(game.id), "include_existing": "true"},
            follow_redirects=False,
        )
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None

    response = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/teste",
        data={"item_ids": [str(item.id)]},
        follow_redirects=False,
    )
    assert response.status_code == 303
    db_session.refresh(game)
    assert game.cover_url == "/static/img/games/original.jpg"
    assert _FakeSteamGridDBClient.downloads == 0

    response = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/completo",
        data={"replace_existing": "true"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    applied = client.post(f"/admin/capas-automaticas/jobs/{job_id}/lote").json()
    db_session.refresh(game)
    assert applied["status"] == "completed"
    assert game.cover_url != "/static/img/games/original.jpg"
    assert _FakeSteamGridDBClient.downloads == 1


def test_preview_batch_processes_one_hundred_and_can_resume(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    db_session.add_all(
        Game(title=f"Game {index:03d}", slug=f"game-{index:03d}")
        for index in range(101)
    )
    db_session.commit()

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    first = _preview_and_finish_search(client, job_id)
    second = _preview_and_finish_search(client, job_id)

    assert first["status"] == "running"
    assert first["processed"] == 100
    assert second["status"] == "preview_complete"
    assert second["processed"] == 101


def test_retry_searches_games_with_no_result_again(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    game = _create_game(db_session, "Unknown Game")
    _FakeSteamGridDBClient.search_results["Unknown Game"] = []

    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None and item.preview_status == "not_found"

    _FakeSteamGridDBClient.search_results["Unknown Game"] = [
        {"id": 91, "name": "Unknown Game"}
    ]
    response = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/repetir",
        follow_redirects=False,
    )
    assert response.status_code == 303
    retried = _preview_and_finish_search(client, job_id)

    db_session.refresh(item)
    assert retried["mode"] == "retry"
    assert item.preview_status == "exact"
    assert db_session.get(Game, game.id).cover_url is None


def test_csv_report_contains_match_and_local_path(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    _create_game(db_session, "Celeste")
    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)

    response = client.get(
        f"/admin/capas-automaticas/jobs/{job_id}/relatorio.csv"
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(StringIO(response.text.lstrip("\ufeff"))))
    assert rows[0] == [
        "título",
        "plataforma",
        "capa encontrada",
        "caminho local",
        "status da correspondência",
        "motivo",
    ]
    assert rows[1][0] == "Celeste"
    assert rows[1][4] == "exact"


def test_test_batch_rejects_more_than_thirty_selections(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    _create_game(db_session, "Celeste")
    job_id = _job_id(
        client.post("/admin/capas-automaticas/preview", follow_redirects=False)
    )
    _preview_and_finish_search(client, job_id)
    item = db_session.scalar(
        select(CoverAutomationItem).where(CoverAutomationItem.job_id == job_id)
    )
    assert item is not None

    response = client.post(
        f"/admin/capas-automaticas/jobs/{job_id}/teste",
        data={"item_ids": [str(item_id) for item_id in range(1, 32)]},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "1+a+30" in response.headers["location"]


def test_admin_can_open_cover_dashboard_and_export_csv(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    _patch_steamgriddb(monkeypatch, tmp_path)
    _login_admin(client, db_session)
    platform = Platform(name="PC")
    db_session.add(platform)
    db_session.commit()
    _create_game(db_session, "Hades", platform=platform)

    response = client.get("/admin/capas-automaticas")

    assert response.status_code == 200
    assert "Capas automáticas" in response.text
    assert "Hades" in response.text
    assert "Jogos sem capa" in response.text
