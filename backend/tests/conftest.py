"""Shared fixtures. The app runs in-process with TestClient against the real cluster."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.utils import unique_email, wait_healthy


@pytest.fixture(scope="session")
def client():
    """One TestClient for the whole run. Startup (create tables, seed) runs once."""
    with TestClient(app) as c:
        try:
            wait_healthy(c, timeout=60)
        except AssertionError as exc:
            pytest.exit(f"Cluster is not healthy. Start it with `docker compose up -d`.\n{exc}", returncode=2)
        yield c


@pytest.fixture
def make_user(client):
    """Create users through the API and delete them after the test."""
    created = []

    def _make(**fields):
        body = {"name": "Pytest User", "email": unique_email(), "age": 30, "city": "Pytest City"}
        body.update(fields)
        resp = client.post("/users", json=body)
        assert resp.status_code == 201, resp.text
        created.append(resp.json()["data"]["id"])
        return resp.json()

    yield _make

    for user_id in created:
        client.delete(f"/users/{user_id}")
