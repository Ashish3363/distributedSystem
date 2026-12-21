"""Replication info added to every response."""

from pydantic import BaseModel


class NodeMeta(BaseModel):
    """Which node answered, and how far behind the primary it is."""

    served_by: str              # node name, e.g. pg2
    role: str                   # "primary" or "replica"
    lag_bytes: int | None       # WAL bytes not yet replayed (None if unknown)
    lag_seconds: float | None   # seconds behind the primary (None if unknown)
