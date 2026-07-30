# StockHub AI

StockHub AI is a multi-branch inventory, sales, billing, workforce, and reporting
platform. It combines a Next.js web application with a tenant-aware FastAPI backend,
PostgreSQL, Redis, Celery, and real-time WebSocket updates.

The project is under active development. Its transactional workflows are implemented
and tested, while advanced predictive machine-learning features remain a proposed
extension. AI-generated output is advisory and must never bypass authorization or
normal approval workflows.

## Contents

- [Current capabilities](#current-capabilities)
- [Working application preview](#working-application-preview)
- [Architecture](#architecture)
- [Technology](#technology)
- [Repository structure](#repository-structure)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Development workflow](#development-workflow)
- [API and application URLs](#api-and-application-urls)
- [Machine-learning integration proposal](#machine-learning-integration-proposal)
- [Security principles](#security-principles)
- [Documentation](#documentation)

## Working application preview

The following images were captured from the running Next.js and FastAPI applications
using the seeded local PostgreSQL data. They are working application screens, not design
mockups. Select any image to open it at full resolution.

### Executive overview

[![StockHub executive dashboard showing live company, inventory, sales, and margin metrics](docs/media/stockhub-dashboard.png)](docs/media/stockhub-dashboard.png)

### Complete workflow gallery

| Authentication | Inventory control |
| --- | --- |
| [![StockHub secure login screen](docs/media/stockhub-login.png)](docs/media/stockhub-login.png) | [![StockHub branch inventory balances and low-stock status](docs/media/stockhub-inventory.png)](docs/media/stockhub-inventory.png) |
| **Product catalog** | **Sales workspace** |
| [![StockHub product catalog and pricing workspace](docs/media/stockhub-products.png)](docs/media/stockhub-products.png) | [![StockHub sales transaction workspace](docs/media/stockhub-sales.png)](docs/media/stockhub-sales.png) |
| **Billing** | **Workforce** |
| [![StockHub billing, invoice, and payment workspace](docs/media/stockhub-billing.png)](docs/media/stockhub-billing.png) | [![StockHub team and performance workspace](docs/media/stockhub-team.png)](docs/media/stockhub-team.png) |
| **Executive reports** | **Live overview** |
| [![StockHub company and branch reports](docs/media/stockhub-reports.png)](docs/media/stockhub-reports.png) | [![StockHub live executive overview](docs/media/stockhub-dashboard.png)](docs/media/stockhub-dashboard.png) |

To view the running application directly in Chrome:

1. Complete the [Quick start](#quick-start).
2. Open `http://localhost:3000/login`.
3. Sign in with a local development account configured through `.env`.
4. Use the left navigation to open Overview, Products, Inventory, Sales, Billing, Team,
   and Reports.

Never place development or production passwords in this README or in screenshot files.

## Current capabilities

### Implemented

- Tenant, role, permission, and branch-scoped authorization
- Short-lived access tokens and rotating refresh-token sessions
- Product catalog, identifiers, categories, pricing, and branch product policies
- Warehouses, storage locations, inventory balances, and stock movements
- Controlled inventory adjustments and product-request approval workflows
- Sales creation, completion, receipts, invoices, credit notes, and payment records
- Branch and employee performance reporting
- Employee targets and manager/employee dashboards
- Scope-aware business copilot with OpenAI, Ollama, or deterministic fallback modes
- Conversation history and voice-transcription endpoints
- Transactional outbox delivery through Celery and Redis
- Authorized WebSocket events for live client refresh
- Alembic migrations, deterministic development data, tests, Docker images, and CI

### Planned or incomplete

- Production deployment and managed cloud infrastructure
- Full procurement, supplier, transfer, return, and notification workflows
- Production observability, backup automation, and disaster-recovery verification
- Predictive demand forecasting, anomaly detection, and reorder recommendations
- Formal model registry, model monitoring, drift detection, and ML feedback loops

The existing copilot is an LLM-assisted analytics feature. It is not the proposed
forecasting or anomaly-detection ML system described later in this document.

## Users and access model

| Role | Data scope | Typical responsibilities |
| --- | --- | --- |
| Super Admin / CEO | All authorized company branches | Company reporting, product governance, approvals, and cross-branch analysis |
| Branch Manager | Assigned branches | Inventory, staff, sales, approvals, targets, and branch performance |
| Staff | Assigned branch and permitted resources | Sales, receiving, inventory actions, and personal performance |

The API is the authorization authority. Hiding a control in the web interface does not
grant or revoke access.

## Architecture

```mermaid
flowchart LR
    Browser[Next.js web client] --> Edge[NGINX edge]
    Edge --> API[FastAPI API]
    Browser <-->|Authorized events| WS[FastAPI WebSocket]
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis)]
    API --> Outbox[Transactional outbox]
    Worker[Celery worker and beat] --> DB
    Worker --> Redis
    Outbox --> Worker
    API --> Copilot[LangGraph copilot]
    Copilot --> Provider[OpenAI / Ollama / verified fallback]
```

The backend is a modular monolith. PostgreSQL is the source of operational truth.
Commands commit business data and an outbox event together; background workers publish
committed events to Redis, and connected clients refetch authoritative data when needed.

The copilot receives only application-prepared, permission-filtered reporting snapshots.
It has no database credentials and cannot directly execute stock, sales, or billing
commands.

## Technology

| Layer | Main technology |
| --- | --- |
| Web | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Client data and state | TanStack Query, Zustand |
| API | Python 3.12+, FastAPI, Pydantic |
| Persistence | PostgreSQL 16, SQLAlchemy 2, Alembic |
| Background and real time | Redis 7, Celery, WebSockets |
| AI orchestration | LangGraph with provider adapters and deterministic fallback |
| Edge and packaging | NGINX, Docker, Docker Compose |
| Quality | Pytest, Ruff, MyPy, ESLint, TypeScript, GitHub Actions |

## Repository structure

```text
StockHub/
|-- apps/
|   |-- api/
|   |   |-- alembic/            # Database migrations
|   |   |-- src/stockhub/
|   |   |   |-- core/           # Configuration, database, security, middleware
|   |   |   |-- modules/        # Business modules and API routers
|   |   |   |-- main.py         # FastAPI application
|   |   |   `-- worker.py       # Celery outbox publisher
|   |   `-- tests/              # Backend tests
|   `-- web/
|       `-- src/
|           |-- app/            # Next.js routes
|           |-- components/     # Shared UI and assistants
|           |-- lib/            # API client, types, internationalization
|           `-- store/          # Small client-only UI state
|-- docs/
|   |-- architecture/           # Approved architecture baseline
|   |-- operations/             # Local operations runbook
|   `-- phases/                 # Analysis and requirements artifacts
|-- infra/nginx/                # Local edge configuration
|-- scripts/                    # Seed, backfill, and local maintenance tools
|-- .env.example                # Safe configuration template
|-- alembic.ini
|-- docker-compose.yml
`-- pyproject.toml
```

Generated directories such as `.venv`, `node_modules`, `.next`, `.run`, Python caches,
and package metadata are intentionally excluded from source control. Recreate them from
the checked-in manifests rather than sharing them.

## Quick start

### Prerequisites

- Python 3.12 or newer
- Node.js 24
- PostgreSQL 16
- Redis 7 or a compatible local server
- Docker Desktop, if using Docker Compose

### 1. Configure the application

PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS or Linux:

```bash
cp .env.example .env
```

Replace every development password and secret in `.env`. Never commit this file.

### 2. Install backend and frontend dependencies

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
npm ci --prefix apps/web
```

macOS or Linux:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -e ".[dev]"
npm ci --prefix apps/web
```

### 3. Start PostgreSQL and Redis

The simplest development option is:

```powershell
docker compose up -d postgres redis
```

You may instead use compatible local services matching the URLs in `.env`.

### 4. Prepare the database

PowerShell:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe scripts\seed.py
```

macOS or Linux:

```bash
./.venv/bin/alembic upgrade head
./.venv/bin/python scripts/seed.py
```

Seed credentials come from the `STOCKHUB_SEED_*` variables in `.env`. The seed refuses
to run in production.

### 5. Run the application

Open separate terminals from the repository root.

API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn stockhub.main:app --reload --port 8000
```

Celery worker on Windows:

```powershell
.\.venv\Scripts\python.exe -m celery -A stockhub.worker:celery_app worker --loglevel=info --pool=solo
```

Celery scheduler:

```powershell
.\.venv\Scripts\python.exe -m celery -A stockhub.worker:celery_app beat --loglevel=info
```

Web application:

```powershell
npm run dev --prefix apps/web
```

For a containerized full stack after database initialization:

```powershell
docker compose up --build
```

## Configuration

All backend variables use the `STOCKHUB_` prefix. Important settings include:

| Variable | Purpose |
| --- | --- |
| `STOCKHUB_DATABASE_URL` | Async PostgreSQL connection URL |
| `STOCKHUB_REDIS_URL` | Redis broker, cache, and pub/sub URL |
| `STOCKHUB_JWT_SECRET` | Token-signing secret; use at least 32 strong bytes |
| `STOCKHUB_ALLOWED_ORIGINS` | JSON list of credentialed browser origins |
| `STOCKHUB_AI_PROVIDER` | `auto`, `openai`, `ollama`, or `verified` |
| `STOCKHUB_OPENAI_API_KEY` | Optional OpenAI provider credential |
| `STOCKHUB_OPENAI_MODEL` | Configured OpenAI response model |
| `STOCKHUB_OLLAMA_URL` | Optional local Ollama endpoint |
| `STOCKHUB_OLLAMA_MODEL` | Configured local Ollama model |
| `STOCKHUB_NOTIFICATION_EMAIL_ENABLED` | Enables durable product-request approval emails |
| `STOCKHUB_NOTIFICATION_APPROVAL_EMAIL` | Administrator notification mailbox |
| `STOCKHUB_PUBLIC_WEB_URL` | Public web origin used for secure review links |
| `STOCKHUB_SMTP_HOST`, `STOCKHUB_SMTP_PORT` | SMTP delivery endpoint |
| `STOCKHUB_SMTP_USERNAME`, `STOCKHUB_SMTP_PASSWORD` | SMTP credentials; use a provider app password or secret |
| `STOCKHUB_SMTP_FROM_EMAIL` | Verified sender address |
| `STOCKHUB_APPROVAL_TOKEN_MINUTES` | Lifetime of a single-use email review token |
| `STOCKHUB_LOW_STOCK_THRESHOLD` | Available branch/product quantity that triggers an alert; default `10` |
| `NEXT_PUBLIC_API_URL` | Browser-visible REST base URL |

### Secure product-request email approvals

When enabled, a manager's committed product request creates a notification delivery in
the same database transaction. Celery beat finds pending deliveries, and the worker sends
a responsive HTML email containing branch, requester, product, quantity, priority, and
reason. SMTP failure is retried in the background and never rolls back the product request.

The email contains one short-lived, single-use review link. Opening it does not approve
the request. The recipient must sign in to StockHub with an administrator account, and
the final POST decision is protected by the normal session, `inventory.adjust` permission,
all-branch administrator scope, and CSRF validation. Approval calls the existing
idempotent inventory service, so the database is updated through the same audited stock
movement used by the in-app workflow.

Every minute, the notification worker also calculates total available stock for each
product in every active branch. A quantity at or below
`STOCKHUB_LOW_STOCK_THRESHOLD` creates a durable low-stock alert. New alerts are combined
into one responsive HTML digest to avoid mailbox flooding. The alert remains active while
stock is low, suppressing duplicate emails; it is resolved after recovery, allowing a new
email if the product later becomes low again.

For Gmail or another hosted mailbox, use the provider's SMTP host and a dedicated app
password or SMTP credential. Do not place a normal account password in the repository.
Production review links must use HTTPS.
| `NEXT_PUBLIC_WS_URL` | Browser-visible WebSocket URL |

Use `.env.example` as the complete template. Production secrets belong in a secret
manager, not in an image, repository, log, or frontend variable.

## API and application URLs

| Service | Local URL |
| --- | --- |
| Web application | `http://localhost:3000` |
| NGINX edge | `http://localhost:8080` |
| REST API base | `http://localhost:8000/api/v1` |
| Swagger UI | `http://localhost:8000/api/v1/docs` |
| OpenAPI document | `http://localhost:8000/api/v1/openapi.json` |
| Liveness | `http://localhost:8000/health/live` |
| Readiness | `http://localhost:8000/health/ready` |
| WebSocket | `ws://localhost:8000/api/v1/realtime/ws` |

The main API areas are `/auth`, `/products`, `/inventory`, `/branches`,
`/warehouses`, `/sales`, `/billing`, `/workforce`, and `/reports`.

## Development workflow

Run backend checks from the repository root:

```powershell
.\.venv\Scripts\python.exe -m ruff check apps\api\src apps\api\tests scripts
.\.venv\Scripts\python.exe -m mypy apps\api\src
.\.venv\Scripts\python.exe -m pytest -q
```

Run frontend checks:

```powershell
npm run lint --prefix apps/web
npm run typecheck --prefix apps/web
npm run build --prefix apps/web
```

Apply migrations before starting work that depends on a new schema:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

Create schema changes through a new Alembic revision. Do not edit an already-applied
production migration.

## Machine-learning integration proposal

This section is a design recommendation only. No ML dependency, model, table, endpoint,
or background task is added by this README.

### Recommended first use case: demand forecasting

Start with branch-product demand forecasting and reorder recommendations. StockHub
already owns the most useful inputs: completed sale lines, stock movements, current
balances, products, branches, and timestamps. This use case has measurable business
value and can run in advisory mode without changing transactional behavior.

For each branch and product, predict demand for the next 7, 14, and 30 days. Convert the
forecast into a suggested reorder quantity using current availability, pending inbound
stock when that workflow exists, lead time, safety stock, pack size, and minimum order
rules. A manager must approve any resulting purchase or transfer through an ordinary
authorized command.

### Proposed data flow

```mermaid
flowchart LR
    Sales[Sales and stock movements] --> Snapshot[Versioned feature snapshot]
    Snapshot --> Train[Scheduled training and backtest]
    Train --> Registry[Approved model version]
    Registry --> Predict[Batch forecast job]
    Predict --> Results[(Forecast and recommendation tables)]
    Results --> API[Intelligence API]
    API --> UI[Manager dashboard]
    UI --> Review[Human review]
    Review --> Command[Existing authorized workflow]
    Outcome[Actual demand and decision] --> Monitor[Quality and drift monitoring]
    Monitor --> Snapshot
```

The training and prediction jobs should run in a separate Celery queue and container so
that model workloads cannot delay API requests or outbox delivery. Keep an explicit
`IntelligenceService` interface in the application; the implementation can remain in
this repository initially and move to an independent service only when scaling or
dependency isolation requires it.

### Suggested module boundary

```text
apps/api/src/stockhub/modules/intelligence/
|-- models.py          # Forecast, recommendation, feedback, model-version records
|-- schemas.py         # Stable API and job contracts
|-- service.py         # Authorization, policy, and result orchestration
|-- router.py          # Read/review endpoints
|-- features.py        # Point-in-time-correct feature definitions
|-- inference.py       # Approved model adapter
`-- tasks.py           # Training, backtest, and batch prediction jobs
```

Place heavy ML libraries in a separate optional dependency group or worker image instead
of adding them to the transactional API image.

### Data contracts

Add migration-managed records only after the feature contract is approved:

| Record | Purpose |
| --- | --- |
| `intelligence_model_versions` | Model type, artifact URI, feature version, training window, metrics, and approval state |
| `intelligence_forecast_runs` | Tenant, scope, cutoff time, horizon, status, and model version |
| `intelligence_demand_forecasts` | Branch/product/date prediction with intervals and drivers |
| `intelligence_recommendations` | Suggested action, evidence, status, reviewer, and expiry |
| `intelligence_feedback` | Accepted, rejected, changed, and realized outcomes |

Every row must carry `tenant_id`; branch-owned rows must also carry `branch_id`.
Training features must use only information available at the historical prediction
cutoff to prevent data leakage.

### Model strategy

1. Build a seasonal-naive or moving-average baseline.
2. Backtest with rolling time windows by branch and product.
3. Compare a tree-based model using lag, rolling demand, price, calendar, and stock
   availability features.
4. Use specialized time-series models only where history and seasonality justify their
   operational cost.
5. Keep the simple baseline as the fallback when a model is missing, stale, or unhealthy.

Useful evaluation measures include weighted absolute percentage error, mean absolute
error, forecast bias, prediction-interval coverage, stockout reduction, excess-stock
change, and manager acceptance rate. Accuracy should be reported by branch, product
segment, and forecast horizon rather than as one company-wide number.

### Safe rollout

1. **Data readiness:** validate history, timezone, cancellations, returns, missing days,
   price changes, and stockout-censored demand.
2. **Offline evaluation:** define a baseline and minimum release thresholds.
3. **Shadow mode:** generate forecasts without showing or acting on them.
4. **Advisory pilot:** show recommendations to a few managers with evidence and feedback.
5. **Controlled rollout:** expand by branch after quality and operational review.
6. **Continuous monitoring:** track drift, stale models, failures, latency, and business
   outcomes; automatically fall back when thresholds fail.

After forecasting is stable, the same boundary can support inventory anomaly detection,
supplier lead-time risk, product segmentation, and sales-risk alerts. LLM summaries may
explain approved ML results, but the LLM should not calculate the forecast or invent
evidence.

## Security principles

- Derive tenant and branch scope from the authenticated session, never from an
  untrusted request field alone.
- Enforce permissions on REST requests, WebSocket subscriptions, background jobs,
  exports, reporting datasets, and ML inputs.
- Keep inventory movements append-only; correct committed entries with compensating
  records.
- Use idempotency for commands, jobs, events, and external callbacks.
- Never put credentials, tokens, OTPs, raw sensitive payloads, or unrestricted model
  prompts in logs.
- Treat retrieved text and model output as untrusted input.
- Keep AI and ML advisory; consequential changes require validation, authorization,
  audit evidence, and human approval.

## Documentation

- [System architecture](docs/architecture/system-architecture.md)
- [Local operations runbook](docs/operations/local-runbook.md)
- [Business analysis](docs/phases/01-business-analysis.md)
- [System requirements](docs/phases/02-system-requirements.md)
- [Structural security](docs/phases/03-structural-security.md)

## License

No license has been selected. All rights are reserved until the project owner adds an
explicit license.
U p d a t e d   b y   J a m i H e m a n t h  
 