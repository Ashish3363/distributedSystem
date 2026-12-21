"""Failure tests: stop replicas or crash the primary while the API keeps working.

These stop and start Docker containers. The cluster is always restored after each test.
Skip them with: uv run pytest -m "not failover"
"""

import pytest

from app.core.config import settings
from app.db.session import connect_node
from tests.utils import NODE_NAMES, compose, docker_kill, read_meta, roles, unique_email, wait_healthy, wait_until

pytestmark = pytest.mark.failover


@pytest.fixture(autouse=True)
def restore_cluster(client):
    """Start healthy, and always bring every node back afterwards."""
    wait_healthy(client)
    yield
    compose("start", *NODE_NAMES)
    wait_healthy(client)


def row_on_node(node_name: str, email: str):
    node = next(n for n in settings.nodes if n.name == node_name)
    with connect_node(node) as conn:
        return conn.execute("SELECT 1 FROM users WHERE email = %s", (email,)).fetchone()


def test_one_replica_down_reads_use_the_other(client):
    _, (down, up), _ = roles(client)

    compose("stop", down)
    metas = read_meta(client, 15)
    assert {m["served_by"] for m in metas} == {up}

    compose("start", down)
    wait_healthy(client)
    served = {m["served_by"] for m in read_meta(client, 40)}
    assert served == {down, up}


def test_both_replicas_down_reads_fall_back_to_primary(client, make_user):
    primary, replicas, _ = roles(client)

    compose("stop", *replicas)
    body = client.get("/health").json()
    assert body["status"] == "degraded" and body["replicas"] == []

    metas = read_meta(client, 10)
    assert all(m["served_by"] == primary and m["role"] == "primary" for m in metas)

    # Writes still work, and replicas catch up after they return.
    email = make_user()["data"]["email"]
    compose("start", *replicas)
    wait_healthy(client)
    for replica in replicas:
        wait_until(lambda r=replica: row_on_node(r, email), timeout=15, message=f"catch-up on {replica}")


def test_primary_crash_promotes_a_replica(client):
    old_primary, replicas, _ = roles(client)

    docker_kill(old_primary)

    # Reads keep working from the replicas during the failover.
    assert all(m["role"] == "replica" for m in read_meta(client, 5))

    # Writes fail until a replica is promoted (about 20s), then succeed.
    email = unique_email("failover")

    def write():
        resp = client.post("/users", json={"name": "Failover", "email": email})
        return resp if resp.status_code == 201 else None

    resp = wait_until(write, timeout=90, interval=1, message="a new primary")
    new_primary = resp.json()["meta"]["served_by"]
    assert new_primary in replicas

    # The old primary comes back as a replica and gets the write made while it was down.
    compose("start", old_primary)
    primary, now_replicas = wait_healthy(client)
    assert primary == new_primary and old_primary in now_replicas
    wait_until(lambda: row_on_node(old_primary, email), timeout=15, message="catch-up on old primary")

    client.delete(f"/users/{resp.json()['data']['id']}")
