# Replicated PostgreSQL with Patroni and FastAPI

## About this project

**What it is**

A hands-on project to learn how a **replicated database** works.

Instead of one database, the data lives on 3 copies. One copy takes the writes, the other two follow it and serve the reads. If the main copy dies, another one takes over on its own.

**Why it matters**

- **No single point of failure:** losing one database server does not stop the app.

- **More read capacity:** reads are shared by the replicas, so the primary is free for writes.

- **Real-world pattern:** this is how many production systems run PostgreSQL.

**What we built**

| Part | What it does |
|---|---|
| 3 PostgreSQL 19 nodes (Docker) | 1 primary for writes, 2 replicas that copy it in real time (async streaming replication) |
| Patroni + etcd (Docker) | Watch the nodes. If the primary dies, promote a replica in about 20s. The old primary rejoins as a replica |
| FastAPI backend (runs with `uv`) | The single endpoint. Sends writes to the primary and reads to a random replica. Falls back to the primary if no replica is up |
| `users` API | Create, read, update, delete users, with filters and paging |
| Cluster endpoints | `/cluster` and `/health` show who is primary, who is replica, and their lag |
| Replication info | Every response shows which node served it and how far behind the primary it is |
| Test data | 20 sample users at startup, plus a script that adds 20,000 more |

**What we tested**

- Reads spread across both replicas, and the primary gets no reads.

- One replica down: all reads move to the other replica.

- Both replicas down: reads fall back to the primary.

- Primary killed: a replica becomes the new primary in about 20s, and writes continue.

## Quick start

You need **Docker** and **uv** installed.

**1. Create the settings file (first time only)**

```bash
cp .env.example .env
```

**2. Start the databases**

```bash
docker compose up -d --build
```

Wait about 30 seconds.

**3. Start the backend (new terminal)**

```bash
cd backend
uv run uvicorn app.main:app --reload --port 8000
```

**4. Open the API**

http://localhost:8000/docs

**Stop everything**

```bash
# Backend: press Ctrl+C in its terminal
docker compose stop    # databases (data is kept)
```

More detail: see [How to start](#how-to-start).

```
                 Client (browser / curl / Postman)
                              |
      FastAPI :8000  (runs on your Mac with uv, not in Docker)
                     /                 \
                 writes               reads
                    |                    |
             current primary      random replica
                    |
     +--------------+--------------+
     |              |              |
    pg1            pg2            pg3      PostgreSQL 19 + Patroni
     |              |              |       (any node can become primary)
     +------ etcd (leader election) ------+

   Docker: etcd, pg1, pg2, pg3       Your terminal: FastAPI backend
```

## Parts

| Part | Runs in | Role |
|---|---|---|
| `etcd` | Docker | Stores which node is the leader |
| `pg1`, `pg2`, `pg3` | Docker | PostgreSQL managed by Patroni. One primary, two replicas |
| FastAPI backend (`backend/`) | Your terminal, with `uv` | The single endpoint on port 8000 |

Ports published by Docker (on `127.0.0.1` only):

| Node | PostgreSQL | Patroni REST API |
|---|---|---|
| `pg1` | `localhost:5441` | `localhost:8008` |
| `pg2` | `localhost:5442` | `localhost:8009` |
| `pg3` | `localhost:5443` | `localhost:8010` |

- Replication: PostgreSQL streaming replication, **async**.

- Failover: Patroni promotes a replica when the primary is gone.

## How to start

### Requirements

- Docker Desktop (or Docker Engine) with Docker Compose v2

- [uv](https://docs.astral.sh/uv/) (`brew install uv`)

- Free ports: `8000`, `5441`-`5443`, `8008`-`8010`

### Step 1. Go to the project folder

```bash
cd distributedSystem
```

### Step 2. Create the `.env` file (first time only)

```bash
cp .env.example .env
```

- Docker and the backend both read this one file. The backend loads it automatically.

- Change the passwords if you want.

- If you change passwords after the first start, run `docker compose down -v` first. Old passwords stay saved in the data volumes.

### Step 3. Start the databases (Docker)

```bash
docker compose up -d --build
```

- Starts `etcd`, `pg1`, `pg2`, `pg3`.

- First start takes about **30 seconds** while the replicas copy the primary.

### Step 4. Check the cluster

```bash
docker exec pg1 patronictl list
```

- Expected: 1 `Leader` (state `running`) and 2 `Replica` (state `streaming`).

- Any node can be the leader. It is not always `pg1`.

### Step 5. Start the backend (terminal, with uv)

```bash
cd backend
uv sync                                                    # first time only: installs dependencies
uv run uvicorn app.main:app --reload --port 8000          # starts the API on port 8000
```

- `--reload` restarts the API when you save a code file.

- Leave this terminal open. Press `Ctrl+C` to stop the backend.

- On first start the backend creates the `users` table and adds 20 sample users.

Check it in a new terminal:

```bash
curl -s localhost:8000/health
```

- Expected: `"status":"ok"`.

### Step 6. Load test data (optional)

From the `backend/` folder:

```bash
uv run python -m app.scripts.seed_bulk
```

- Adds 20,000 users. See [Bulk test data](#bulk-test-data).

### Step 7. Use the API

| Way | How |
|---|---|
| Browser | Open http://localhost:8000/docs and click "Try it out" |
| Terminal | `curl -s localhost:8000/users` |
| Postman | Send requests to `http://localhost:8000/users` |

### Daily commands

| Task | Command | Run from |
|---|---|---|
| Start databases | `docker compose up -d` | project root |
| Start backend | `uv run uvicorn app.main:app --reload --port 8000` | `backend/` |
| Stop backend | `Ctrl+C` in its terminal | |
| Stop databases (keeps data) | `docker compose stop` | project root |
| Node logs | `docker compose logs -f pg1` | project root |
| Cluster roles | `docker exec pg1 patronictl list` | anywhere |
| Connect with psql | `psql -h localhost -p 5441 -U app appdb` | anywhere |
| Delete everything and start fresh | `docker compose down -v` then `docker compose up -d --build` | project root |

### If something goes wrong

| Problem | Fix |
|---|---|
| Port already in use | Stop the other app, or change the port in `docker-compose.yml` and `DB_NODES` in `.env` |
| `KeyError: 'APP_DB_NAME'` | `.env` is missing in the project root. Run `cp .env.example .env` |
| Backend says "Waiting for primary" | Databases are not up yet. Run `docker compose up -d` |
| API returns 503 | A failover may be in progress. Wait about 20s and retry |
| `/health` shows `degraded` | Replicas are still starting. Wait and check `patronictl list` |
| Replica stuck in `creating replica` | Check `docker compose logs pg2` |
| Login or password errors | Run `docker compose down -v` and start again |

## Backend settings

`backend/app/core/config.py` loads the project root `.env` automatically at startup.

- A variable already set in your shell wins over the value in `.env`.

| Variable | Default | Meaning |
|---|---|---|
| `APP_DB_NAME` | (required) | Database name |
| `APP_DB_USER` | (required) | Database user |
| `APP_DB_PASSWORD` | (required) | Database password |
| `DB_NODES` | `pg1=localhost:5441:8008,...` | Nodes as `name=host:postgres_port:patroni_port`, comma separated |
| `DB_CONNECT_TIMEOUT` | `2` | Seconds to wait when connecting to a node |

## Endpoints

| Method | Path | Goes to | Purpose |
|---|---|---|---|
| `GET` | `/users` | Replica | List users. Filters: `city`, `is_active`, `limit`, `offset` |
| `GET` | `/users/{id}` | Replica | Get one user |
| `POST` | `/users` | Primary | Create user |
| `PUT` | `/users/{id}` | Primary | Update user (send only the fields to change) |
| `DELETE` | `/users/{id}` | Primary | Delete user |
| `GET` | `/cluster` | Patroni | Roles, state and lag of each node |
| `GET` | `/health` | All nodes | `ok`, `degraded` (no replica) or `down` (no primary, HTTP 503) |

Every user response has a `meta` block:

```json
"meta": { "served_by": "pg3", "role": "replica", "lag_bytes": 56, "lag_seconds": 0.013 }
```

| Field | Meaning |
|---|---|
| `served_by` | Node that answered |
| `role` | `primary` or `replica` |
| `lag_bytes` | WAL bytes the replica has not replayed yet |
| `lag_seconds` | Time since the replica last replayed a transaction. `0` when caught up |

## `users` table

| Column | Type | Rules |
|---|---|---|
| `id` | `BIGINT` | Primary key, identity |
| `name` | `VARCHAR(100)` | Not null |
| `email` | `VARCHAR(255)` | Not null, unique |
| `age` | `INTEGER` | Nullable, `age >= 0` |
| `city` | `VARCHAR(100)` | Nullable, indexed |
| `is_active` | `BOOLEAN` | Not null, default `true` |
| `created_at` | `TIMESTAMPTZ` | Not null, default `now()` |
| `updated_at` | `TIMESTAMPTZ` | Not null, default `now()`, set on every update |

- The API creates the table on the primary at startup and seeds 20 users if it is empty.

## Bulk test data

Insert 20,000 generated users (written to the primary, replicated to the replicas):

From the `backend/` folder:

```bash
uv run python -m app.scripts.seed_bulk
uv run python -m app.scripts.seed_bulk --count 50000
```

| Option | Default | Meaning |
|---|---|---|
| `--count` | `20000` | How many users to generate |
| `--batch-size` | `2000` | Rows per insert batch |
| `--seed` | `42` | Random seed, same seed gives the same data |

- Emails look like `ananya.sharma.000123@test.example.com`.

- Safe to run again: existing emails are skipped.

- `docker compose down -v` deletes this data. Run the command again after a fresh start.

## Tests

Integration tests run against the real cluster. Start the databases first (`docker compose up -d`).

From the `backend/` folder:

```bash
uv run pytest                    # all tests (about 30s)
uv run pytest -m "not failover"  # skip the tests that stop containers (about 1s)
uv run pytest -m failover        # only the failover tests
```

| File | What it checks |
|---|---|
| `test_users_api.py` | Create, read, update, delete, filters, paging, 404, 409, 422 |
| `test_cluster_api.py` | `/health` and `/cluster` show 1 primary and 2 streaming replicas |
| `test_replication.py` | Reads only hit replicas and spread across both. Writes hit the primary. New rows reach every replica |
| `test_seed.py` | Seed scripts give the same data every run and are safe to run again |
| `test_failover.py` | One replica down, both replicas down (reads fall back to primary), primary crash (replica promoted) |

- Test users get unique emails and are deleted afterwards.

- Failover tests stop and start containers, then always restore the cluster. The primary may be a different node afterwards.

## Try it

```bash
# Reads spread across replicas
for i in 1 2 3 4; do curl -s "localhost:8000/users?limit=1" | jq .meta; done

# Write goes to the primary
curl -s -X POST localhost:8000/users -H 'content-type: application/json' \
  -d '{"name":"Test User","email":"test@example.com","age":30,"city":"Goa"}' | jq

# Cluster view
docker exec pg1 patronictl list
curl -s localhost:8000/cluster | jq
```

## Failover demo

```bash
# 1. Find the leader
docker exec pg2 patronictl list

# 2. Crash it (replace pg1 with the current leader)
docker kill pg1

# 3. Keep writing. Writes fail with 503 for about 20 seconds, then succeed on the new primary
curl -s -X POST localhost:8000/users -H 'content-type: application/json' \
  -d '{"name":"After Failover","email":"after@example.com"}' | jq .meta

# 4. Bring the old node back. It rejoins as a replica
docker compose start pg1
docker exec pg2 patronictl list
```

| Stop type | Failover time | Why |
|---|---|---|
| `docker compose stop` (clean) | About 0s | Patroni gives up the leader key on shutdown |
| `docker kill` (crash) | About 20s | Others wait for the leader key to expire (`ttl: 20`) |

## How the read/write split works

- `backend/app/db/session.py` tries each node from `DB_NODES` in turn with a libpq setting:

  - Writes: `target_session_attrs=read-write`, so only the primary accepts.

  - Reads: `target_session_attrs=standby` in random order. Falls back to the primary if no replica is up.

- No hard-coded primary, so after a failover the new primary is found on the next connection.

- Reads open a new connection each time (no pool) to make load balancing visible.

## Things to know

- **Async replication:** a read right after a write can miss the new data for a few ms. This is "replication lag".

- **Possible data loss:** with async, writes not yet sent to a replica are lost if the primary crashes. Patroni will not promote a replica more than 1 MiB behind (`maximum_lag_on_failover`).

- **Single etcd:** fine for learning. Production uses 3 or 5 etcd nodes.

- **Reset everything:** `docker compose down -v`

## Project layout

Where to look:

| I want to change... | Open |
|---|---|
| Settings or node list | `backend/app/core/config.py` |
| How reads and writes are routed | `backend/app/db/session.py` |
| The table columns | `backend/app/models/user.py` |
| Request or response fields | `backend/app/schemas/` |
| An endpoint | `backend/app/routers/` |
| Test data | `backend/app/scripts/` |
| Tests | `backend/tests/` |
| Patroni or PostgreSQL settings | `patroni/patroni.yml` |

```
.
├── docker-compose.yml       etcd + pg1, pg2, pg3 (no backend)
├── .env.example             Passwords and backend settings
├── patroni/
│   ├── Dockerfile           PostgreSQL 19 + Patroni
│   ├── patroni.yml          Cluster config (shared by all nodes)
│   └── post_bootstrap.sh    Creates the app role and database once
└── backend/                 FastAPI backend, run with uv
    ├── pyproject.toml       Dependencies
    ├── uv.lock              Locked versions (made by uv sync)
    ├── tests/               Integration tests (pytest)
    └── app/
        ├── main.py              App entry point: startup, routers, error handling
        ├── core/
        │   └── config.py        Settings from .env (nodes, DB login)
        ├── db/
        │   ├── session.py       Connections and read/write routing
        │   ├── replication.py   served_by and lag info for responses
        │   └── init_db.py       Wait for primary, create tables
        ├── models/
        │   ├── base.py          SQLAlchemy declarative base
        │   └── user.py          users table
        ├── schemas/
        │   ├── user.py          Request and response models for /users
        │   └── meta.py          NodeMeta (served_by, role, lag)
        ├── routers/
        │   ├── users.py         /users CRUD endpoints
        │   └── cluster.py       /cluster and /health
        └── scripts/
            ├── seed.py          20 sample users (runs at startup if table is empty)
            └── seed_bulk.py     Bulk test data (20,000 users)
```
