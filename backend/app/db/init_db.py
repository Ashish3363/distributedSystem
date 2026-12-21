"""Startup setup: wait for the primary, then create tables on it."""

import logging
import time

from sqlalchemy.exc import DBAPIError

from app.db.session import write_engine
from app.models import Base

log = logging.getLogger(__name__)


def wait_for_primary(timeout_s: int = 120) -> None:
    """Retry until a primary accepts connections, or give up after timeout_s."""
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            with write_engine.connect():
                log.info("Primary is reachable")
                return
        except DBAPIError as exc:
            if time.monotonic() > deadline:
                raise
            log.info("Waiting for primary: %s", exc.orig)
            time.sleep(2)


def create_tables() -> None:
    """Create missing tables on the primary. Replicas get them through replication."""
    Base.metadata.create_all(write_engine)
