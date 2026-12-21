"""Database connections with read/write split.

- Writes go to the current primary (target_session_attrs=read-write).
- Reads go to a random replica (target_session_attrs=standby).
  If no replica is reachable, reads fall back to the primary.

Each node is tried one by one, so after a failover the new primary
is found automatically on the next connection.
"""

import logging
import random
from collections.abc import Iterator

import psycopg
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import Node, settings

log = logging.getLogger(__name__)


def connect_node(node: Node, **extra) -> psycopg.Connection:
    """Open a raw connection to one node."""
    return psycopg.connect(
        host=node.host,
        port=node.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        connect_timeout=settings.connect_timeout,
        application_name="users-api",
        **extra,
    )


def _connect(nodes: list[Node], session_attrs: str) -> psycopg.Connection:
    """Try nodes in order and return the first one that matches session_attrs."""
    errors = []
    for node in nodes:
        try:
            return connect_node(node, target_session_attrs=session_attrs)
        except psycopg.OperationalError as exc:
            errors.append(f"{node.name}: {str(exc).strip()}")
    raise psycopg.OperationalError(f"No node matched '{session_attrs}'. " + " | ".join(errors))


def connect_primary() -> psycopg.Connection:
    """Connect to whichever node is the primary right now."""
    return _connect(settings.nodes, "read-write")


def connect_replica() -> psycopg.Connection:
    """Connect to a random replica, or to the primary if no replica is up."""
    nodes = random.sample(settings.nodes, len(settings.nodes))
    try:
        return _connect(nodes, "standby")
    except psycopg.OperationalError:
        log.warning("No replica reachable, reading from the primary")
        return connect_primary()


# Pooled connections to the primary. pre_ping drops connections to a node that died.
write_engine = create_engine(
    "postgresql+psycopg://",
    creator=connect_primary,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
)

# No pool for reads, so every request picks a random replica.
# This makes the load balancing easy to see. A real system would pool these.
read_engine = create_engine(
    "postgresql+psycopg://",
    creator=connect_replica,
    poolclass=NullPool,
)

WriteSession = sessionmaker(bind=write_engine, expire_on_commit=False)
ReadSession = sessionmaker(bind=read_engine)


def get_write_session() -> Iterator[Session]:
    """FastAPI dependency: a session on the primary, closed after the request."""
    with WriteSession() as session:
        yield session


def get_read_session() -> Iterator[Session]:
    """FastAPI dependency: a session on a replica, closed after the request."""
    with ReadSession() as session:
        yield session
