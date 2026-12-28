from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_google_genai.embeddings import GoogleGenerativeAIError

from quizgecko.api.dependencies import get_current_workspace, get_store
from quizgecko.api.main import app
from quizgecko.api.routes import workspaces
from quizgecko.db import queries
from quizgecko.rag.vector_store import get_qdrant_client

WORKSPACE = {"id": uuid4(), "name": "Test", "created_at": datetime.now(timezone.utc)}


@pytest.fixture
def client():
    # Not used as a context manager, so startup does not look for PostgreSQL.
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def signed_in(client):
    app.dependency_overrides[get_current_workspace] = lambda: WORKSPACE
    app.dependency_overrides[get_store] = lambda: None
    app.dependency_overrides[get_qdrant_client] = lambda: None
    return client


@pytest.fixture
def delete_steps(monkeypatch):
    """Record the delete steps instead of running them."""
    steps = []
    monkeypatch.setattr(
        workspaces, "delete_vectors", lambda client, id: steps.append(("vectors", id))
    )
    monkeypatch.setattr(
        workspaces.storage, "delete_files", lambda prefix: steps.append(("files", prefix))
    )
    monkeypatch.setattr(workspaces, "forget", lambda id: steps.append(("memory", id)))
    monkeypatch.setattr(
        queries, "delete_workspace", lambda id: steps.append(("database", id))
    )
    return steps


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/workspaces/current"),
        ("DELETE", "/api/workspaces/current"),
        ("GET", "/api/sources"),
        ("GET", "/api/quiz"),
        ("GET", "/api/mind-map"),
        ("GET", "/api/chat/history"),
    ],
)
def test_a_token_is_required(client, method, path):
    assert client.request(method, path).status_code == 401


def test_delete_removes_everything_and_the_database_row_last(signed_in, delete_steps):
    response = signed_in.delete("/api/workspaces/current")
    id = str(WORKSPACE["id"])
    assert response.status_code == 204
    assert delete_steps == [
        ("vectors", id),
        ("files", f"{id}/"),
        ("memory", id),
        ("database", WORKSPACE["id"]),
    ]


def test_a_failed_delete_keeps_the_workspace(signed_in, delete_steps, monkeypatch):
    def fail(client, id):
        raise RuntimeError("Qdrant is down")

    monkeypatch.setattr(workspaces, "delete_vectors", fail)
    assert signed_in.delete("/api/workspaces/current").status_code == 502
    assert delete_steps == []


def test_upload_refuses_unsupported_and_empty_files(signed_in):
    def upload(name, data):
        return signed_in.post("/api/sources/upload", files={"file": (name, data)})

    assert upload("virus.exe", b"x").status_code == 415
    assert upload("empty.txt", b"").status_code == 400


def test_web_links_are_off_without_a_key(signed_in):
    response = signed_in.post("/api/sources/url", json={"url": "https://example.com"})
    assert response.status_code == 503


def test_a_reached_gemini_limit_is_explained(signed_in, monkeypatch):
    def limit(*args):
        raise GoogleGenerativeAIError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(queries, "list_sources", limit)
    response = signed_in.get("/api/sources")
    assert response.status_code == 429
    assert "usage limit" in response.json()["detail"]
