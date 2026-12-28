"""HTTP tests for the health endpoint."""

from fastapi.testclient import TestClient


def test_health_returns_ok_when_database_is_reachable(client: TestClient) -> None:
    """Health endpoint reports ok when PostgreSQL accepts a connection."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
