"""Read/write split and replication: reads hit replicas, writes hit the primary."""

from app.core.config import settings
from app.db.session import connect_node
from tests.utils import read_meta, roles, wait_until


def test_reads_only_hit_replicas(client):
    _, replicas, _ = roles(client)
    metas = read_meta(client, 30)
    assert all(m["role"] == "replica" for m in metas)
    assert {m["served_by"] for m in metas} <= set(replicas)


def test_reads_spread_across_both_replicas(client):
    _, replicas, _ = roles(client)
    served = [m["served_by"] for m in read_meta(client, 40)]
    # Random choice: the chance of missing one replica in 40 reads is about 1 in 500 billion.
    assert set(served) == set(replicas)


def test_writes_hit_the_primary(client, make_user):
    primary, _, _ = roles(client)
    for _ in range(3):
        assert make_user()["meta"]["served_by"] == primary


def test_write_reaches_every_replica(client, make_user):
    _, replicas, _ = roles(client)
    email = make_user()["data"]["email"]

    for node in (n for n in settings.nodes if n.name in replicas):
        def on_node(node=node):
            with connect_node(node) as conn:
                return conn.execute("SELECT 1 FROM users WHERE email = %s", (email,)).fetchone()

        wait_until(on_node, timeout=10, message=f"row on {node.name}")


def test_meta_has_lag_info(client):
    for meta in read_meta(client, 5):
        assert isinstance(meta["lag_bytes"], int) and meta["lag_bytes"] >= 0
        assert isinstance(meta["lag_seconds"], float) and meta["lag_seconds"] >= 0
