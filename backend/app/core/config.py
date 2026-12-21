"""Settings read from environment variables.

The project root .env file is loaded automatically, so a plain
`uv run uvicorn app.main:app` works. Variables already set in the shell win.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# backend/app/core/config.py -> parents: core, app, backend, project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = PROJECT_ROOT / ".env"
load_dotenv(ENV_FILE, override=False)


@dataclass(frozen=True)
class Node:
    """One PostgreSQL node of the cluster."""

    name: str          # Patroni member name, e.g. pg1
    host: str          # where to reach it from this machine
    db_port: int       # PostgreSQL port
    patroni_port: int  # Patroni REST API port


@dataclass(frozen=True)
class Settings:
    """All backend settings, built once at import time."""

    nodes: list[Node]
    db_name: str
    db_user: str
    db_password: str
    connect_timeout: int

    def node_name(self, host: str, port: int) -> str:
        """Map a (host, port) connection back to the node name."""
        for node in self.nodes:
            if node.host == host and node.db_port == int(port):
                return node.name
        return f"{host}:{port}"


# Used when DB_NODES is not set. Matches the ports in docker-compose.yml.
DEFAULT_NODES = "pg1=localhost:5441:8008,pg2=localhost:5442:8009,pg3=localhost:5443:8010"


def _parse_nodes(raw: str) -> list[Node]:
    """Format: name=host:db_port:patroni_port, comma separated."""
    nodes = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        name, address = item.split("=", 1)
        host, db_port, patroni_port = address.rsplit(":", 2)
        nodes.append(Node(name.strip(), host.strip(), int(db_port), int(patroni_port)))
    return nodes


def _load() -> Settings:
    """Build Settings from environment variables. DB login values are required."""
    return Settings(
        nodes=_parse_nodes(os.environ.get("DB_NODES", DEFAULT_NODES)),
        db_name=os.environ["APP_DB_NAME"],
        db_user=os.environ["APP_DB_USER"],
        db_password=os.environ["APP_DB_PASSWORD"],
        connect_timeout=int(os.environ.get("DB_CONNECT_TIMEOUT", "2")),
    )


settings = _load()
