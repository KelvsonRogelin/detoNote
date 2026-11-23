"""Testes de infraestrutura: a aplicacao sobe e responde."""

from fastapi.testclient import TestClient


def test_health_reports_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["connected"] is True


def test_root_serves_portal_landing(client: TestClient) -> None:
    # A raiz passou a ser o portal web publico (o backoffice fica em /admin).
    response = client.get("/")

    assert response.status_code == 200
    assert "DetoNOTE" in response.text


def test_openapi_lists_auth_routes(client: TestClient) -> None:
    response = client.get("/api/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/auth/register" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/me" in paths
