"""Testes do endpoint publico de doacoes (LivePix)."""

from fastapi.testclient import TestClient

from app.core.config import settings


def test_donations_returns_livepix_link(client: TestClient) -> None:
    response = client.get("/api/v1/donations")

    assert response.status_code == 200
    body = response.json()
    assert body["url"] == settings.donation_url
    assert body["widget_url"] == settings.donation_widget_url


def test_donations_is_public(client: TestClient) -> None:
    # Sem token: visitantes tambem podem doar.
    response = client.get("/api/v1/donations")

    assert response.status_code == 200
