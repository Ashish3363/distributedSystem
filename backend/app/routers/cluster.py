"""Cluster status endpoints: /cluster (from Patroni) and /health (direct DB check)."""

import httpx
import psycopg
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db.session import connect_node

router = APIRouter(tags=["cluster"])

# Fields of each Patroni member that we return.
MEMBER_FIELDS = ("name", "role", "state", "host", "timeline", "lag", "receive_lag", "replay_lag")


@router.get("/cluster")
def cluster():
    """Ask Patroni (first node that answers) for roles, state and lag of each node."""
    errors = []
    for node in settings.nodes:
        try:
            resp = httpx.get(f"http://{node.host}:{node.patroni_port}/cluster", timeout=2)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            errors.append(f"{node.name}: {exc}")
            continue
        members = [
            {k: v for k, v in m.items() if k in MEMBER_FIELDS}
            for m in resp.json().get("members", [])
        ]
        return {"source": node.name, "members": members}
    raise HTTPException(status_code=503, detail={"error": "No Patroni node reachable", "details": errors})


@router.get("/health")
def health():
    """Connect to each node and report its role.

    ok = primary and replicas up, degraded = no replica, down = no primary (503).
    """
    nodes = {}
    for node in settings.nodes:
        try:
            with connect_node(node) as conn:
                in_recovery = conn.execute("SELECT pg_is_in_recovery()").fetchone()[0]
            nodes[node.name] = {"up": True, "role": "replica" if in_recovery else "primary"}
        except psycopg.OperationalError:
            nodes[node.name] = {"up": False, "role": None}

    primaries = [h for h, n in nodes.items() if n["role"] == "primary"]
    replicas = [h for h, n in nodes.items() if n["role"] == "replica"]

    if not primaries:
        status = "down"
    elif not replicas:
        status = "degraded"
    else:
        status = "ok"

    body = {"status": status, "primary": primaries[0] if primaries else None, "replicas": replicas, "nodes": nodes}
    return JSONResponse(body, status_code=503 if status == "down" else 200)
