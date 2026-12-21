"""Find out which node served a request and how far behind the primary it is."""

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import write_engine
from app.schemas import NodeMeta


def _bytes_behind_primary(replay_lsn: str) -> int | None:
    """Compare the replica's replayed WAL position with the primary's current one."""
    try:
        with write_engine.connect() as conn:
            return conn.execute(
                text("SELECT pg_wal_lsn_diff(pg_current_wal_lsn(), CAST(:lsn AS pg_lsn))::bigint"),
                {"lsn": replay_lsn},
            ).scalar_one()
    except DBAPIError:
        return None  # primary not reachable, lag unknown


def node_info(session: Session) -> NodeMeta:
    """Return the node behind this session, its role and its lag.

    lag_seconds is 0 when the replica has replayed everything (lag_bytes == 0).
    """
    conn = session.connection()
    info = conn.connection.dbapi_connection.info
    host = settings.node_name(info.host, info.port)

    in_recovery = conn.execute(text("SELECT pg_is_in_recovery()")).scalar_one()
    if not in_recovery:
        return NodeMeta(served_by=host, role="primary", lag_bytes=0, lag_seconds=0.0)

    replay_lsn, seconds_since_replay = conn.execute(
        text(
            "SELECT pg_last_wal_replay_lsn()::text, "
            "EXTRACT(EPOCH FROM clock_timestamp() - pg_last_xact_replay_timestamp())::float8"
        )
    ).one()

    lag_bytes = _bytes_behind_primary(replay_lsn) if replay_lsn else None
    if lag_bytes is not None and lag_bytes <= 0:
        lag_bytes, lag_seconds = 0, 0.0  # fully caught up
    else:
        lag_seconds = round(seconds_since_replay, 3) if seconds_since_replay is not None else None

    return NodeMeta(served_by=host, role="replica", lag_bytes=lag_bytes, lag_seconds=lag_seconds)
