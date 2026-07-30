# StockHub local operations runbook

This runbook covers the implemented application: PostgreSQL, Redis, FastAPI, Celery worker
and scheduler, Next.js, NGINX, branch reporting, and the LangGraph business assistant.

## Configuration

Copy `.env.example` to `.env` and replace every development secret. Never commit `.env`.
The development seed refuses to run in production.

Required local versions:

- Python 3.12 or newer
- Node.js 24
- PostgreSQL 16 or newer
- Redis 7 or a compatible local server

## First-time database setup

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe scripts\seed.py
```

The seed is idempotent at tenant level. Demo passwords come from the
`STOCKHUB_SEED_*` variables in `.env`; passwords are stored only as Argon2id hashes.

## Run with Docker

```powershell
docker compose up --build
```

This starts:

- PostgreSQL on `localhost:5432`
- Redis on `localhost:6379`
- FastAPI on `http://localhost:8000`
- Next.js on `http://localhost:3000`
- NGINX edge on `http://localhost:8080`
- Celery worker and Celery beat

API documentation is available at `http://localhost:8000/docs`. Health endpoints are
`http://localhost:8000/health/live` and `http://localhost:8000/health/ready`.

## Run without Docker

Start PostgreSQL and Redis first, then use separate terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn stockhub.main:app --host 0.0.0.0 --port 8000
.\.venv\Scripts\python.exe -m celery -A stockhub.worker:celery_app worker --loglevel=info --pool=solo
.\.venv\Scripts\python.exe -m celery -A stockhub.worker:celery_app beat --loglevel=info
cd apps\web
npm run dev
```

Use `--pool=solo` for the local Celery worker on Windows. Linux containers use Celery's
default worker pool.

## LangGraph business intelligence

The assistant executes a controlled graph:

```mermaid
flowchart LR
    A[Authorize tenant, permission, and branch scope] --> B[Calculate verified sales snapshot]
    B --> C{Configured provider?}
    C -->|OpenAI or Ollama| D[Analyze the server-owned snapshot]
    C -->|Verified mode or provider unavailable| E[Deterministic answer]
    D --> F[Evidence guard]
    E --> F
    F --> G[Persist scope-bound conversation]
```

The model never receives database credentials or direct database access. Company-wide graphs
are available only to all-branch principals. Branch conversations are scope-bound and cannot be
reused for another branch.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check apps\api scripts
.\.venv\Scripts\python.exe -m mypy apps\api\src scripts
cd apps\web
npm run lint
npm run typecheck
npm run build
npm audit --omit=dev --audit-level=high
```

Do not run `npm audit fix --force`; review framework and toolchain major upgrades explicitly.
