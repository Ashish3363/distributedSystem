"""FastAPI entry point: startup tasks, error handling and routers."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.db.init_db import create_tables, wait_for_primary
from app.routers import cluster, users
from app.scripts.seed import seed_sample_users

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """On startup: wait for the primary, create tables, add sample users."""
    # Blocking DB work runs in a thread so the event loop is not blocked.
    await run_in_threadpool(wait_for_primary)
    await run_in_threadpool(create_tables)
    await run_in_threadpool(seed_sample_users)
    yield


app = FastAPI(
    title="Replicated Users API",
    description="Writes go to the PostgreSQL primary, reads go to replicas.",
    lifespan=lifespan,
)


@app.exception_handler(OperationalError)
async def db_unavailable(request: Request, exc: OperationalError):
    """Return 503 when no database node can be reached (e.g. during failover)."""
    return JSONResponse(
        status_code=503,
        content={"detail": "Database temporarily unavailable", "error": str(exc.orig).strip()},
    )


app.include_router(users.router)
app.include_router(cluster.router)
