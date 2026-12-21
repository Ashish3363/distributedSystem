"""/health and /cluster report the cluster correctly."""

from tests.utils import NODE_NAMES


def test_health_reports_one_primary_and_two_replicas(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["primary"] in NODE_NAMES
    assert len(body["replicas"]) == 2
    assert body["primary"] not in body["replicas"]
    assert all(node["up"] for node in body["nodes"].values())


def test_cluster_shows_leader_and_streaming_replicas(client):
    resp = client.get("/cluster")
    assert resp.status_code == 200
    members = resp.json()["members"]
    assert sorted(m["name"] for m in members) == sorted(NODE_NAMES)
    assert [m["role"] for m in members].count("leader") == 1
    assert all(m["state"] == "streaming" for m in members if m["role"] == "replica")


def test_cluster_and_health_agree_on_primary(client):
    leader = next(m["name"] for m in client.get("/cluster").json()["members"] if m["role"] == "leader")
    assert client.get("/health").json()["primary"] == leader
