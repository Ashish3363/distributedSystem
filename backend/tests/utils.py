"""Helpers shared by the tests: polling, cluster roles and Docker control."""

import subprocess
import time
import uuid
from collections.abc import Callable

from fastapi.testclient import TestClient

from app.core.config import PROJECT_ROOT, settings

COMPOSE = ["docker", "compose", "-f", str(PROJECT_ROOT / "docker-compose.yml")]
NODE_NAMES = [n.name for n in settings.nodes]


def unique_email(prefix: str = "test") -> str:
    """A fresh email so tests never clash with each other or with seed data."""
    return f"{prefix}.{uuid.uuid4().hex[:10]}@pytest.example.com"


def wait_until(check: Callable, timeout: float = 30, interval: float = 0.5, message: str = "condition"):
    """Call check() until it returns something truthy, then return that value."""
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except Exception as exc:  # keep polling, a node may be restarting
            last_error = exc
        time.sleep(interval)
    raise AssertionError(f"Timed out after {timeout}s waiting for {message}. Last error: {last_error}")


def roles(client: TestClient) -> tuple[str | None, list[str], dict]:
    """Return (primary, replicas, full /health body)."""
    body = client.get("/health").json()
    return body["primary"], sorted(body["replicas"]), body


def wait_healthy(client: TestClient, timeout: float = 120) -> tuple[str, list[str]]:
    """Wait until 1 primary + all other nodes are streaming replicas."""

    def check():
        primary, replicas, body = roles(client)
        if body["status"] != "ok" or len(replicas) != len(NODE_NAMES) - 1:
            return None
        members = client.get("/cluster").json()["members"]
        streaming = [m for m in members if m["role"] == "replica" and m["state"] == "streaming"]
        return (primary, replicas) if len(streaming) == len(NODE_NAMES) - 1 else None

    return wait_until(check, timeout=timeout, interval=1, message="a healthy cluster")


def read_meta(client: TestClient, count: int) -> list[dict]:
    """Send `count` GET /users requests and return the meta block of each."""
    metas = []
    for _ in range(count):
        resp = client.get("/users", params={"limit": 1})
        assert resp.status_code == 200, resp.text
        metas.append(resp.json()["meta"])
    return metas


def compose(*args: str) -> None:
    subprocess.run([*COMPOSE, *args], check=True, capture_output=True)


def docker_kill(container: str) -> None:
    """Hard crash a container (no clean shutdown)."""
    subprocess.run(["docker", "kill", container], check=True, capture_output=True)
