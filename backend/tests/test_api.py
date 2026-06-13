from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create a test client with mocked database initialization."""
    with patch("app.main.init_db", new_callable=AsyncMock):
        from app.api.deps import _rate_limit_store
        from app.main import app

        _rate_limit_store.clear()
        with TestClient(app) as c:
            yield c


def test_read_root(client):
    """Verifies that the root endpoint is online and returns correct metadata."""
    response = client.get("/")
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["status"] == "online"
    assert "project" in json_data
    assert json_data["docs_url"] == "/docs"


def test_upload_document_invalid_type(client):
    """Verifies that uploading a non-PDF file results in a 400 Bad Request."""
    files = {"file": ("test.txt", b"some plain text content", "text/plain")}
    response = client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "Only PDF files are supported."


def test_api_key_required_when_configured(client, monkeypatch):
    """Verifies that protected API routes reject missing API keys."""
    from app.config import settings

    monkeypatch.setattr(settings, "API_KEY", "test-secret")

    files = {"file": ("test.pdf", b"%PDF-1.4", "application/pdf")}
    response = client.post("/api/v1/documents/upload", files=files)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key."


def test_rate_limit_rejects_excess_requests(client, monkeypatch):
    """Verifies that repeated requests over the configured limit are rejected."""
    from app.api.deps import _rate_limit_store
    from app.config import settings

    _rate_limit_store.clear()
    monkeypatch.setattr(settings, "API_KEY", "")
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS", 1)
    monkeypatch.setattr(settings, "RATE_LIMIT_WINDOW_SECONDS", 60)

    files = {"file": ("test.txt", b"some plain text content", "text/plain")}

    first_response = client.post("/api/v1/documents/upload", files=files)
    second_response = client.post("/api/v1/documents/upload", files=files)

    assert first_response.status_code == 400
    assert second_response.status_code == 429
    assert (
        second_response.json()["detail"]
        == "Rate limit exceeded. Please try again later."
    )
