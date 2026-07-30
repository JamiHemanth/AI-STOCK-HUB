# StockHub AI — Unified System Architecture

| Field | Decision |
| --- | --- |
| Architecture status | Implementation baseline |
| Product model | Multi-company SaaS; branches are tenant-owned organizational scopes |
| Transactional style | Domain-oriented modular monolith with strict internal boundaries |
| AI style | Separately deployable intelligence service with application-owned data contracts |
| System of record | PostgreSQL |
| Live delivery | Transactional outbox, Redis fan-out, authenticated WebSockets |
| Background work | Celery workers with Redis broker and idempotent jobs |
| Frontend | Next.js application using REST for state and WebSockets for invalidation/events |

## 1. Architectural outcome

StockHub AI uses a domain-modular transactional core instead of immediately splitting inventory, sales, procurement, and transfers into independent microservices. These domains share strict consistency rules: a sale, receipt, return, transfer, or adjustment must atomically change its source document, inventory ledger, materialized balance, audit evidence, and event-publication intent. Keeping that transaction inside one PostgreSQL boundary reduces distributed failure modes and makes inventory correctness testable.

Module boundaries remain explicit in code and data ownership. A module can be extracted later through its application commands, queries, and versioned events if measured scaling or organizational ownership justifies it.

AI workloads run outside the transactional API because their dependencies, release cadence, compute profile, quality gates, and failure modes differ. The AI service never receives database credentials. It requests authorized, structured feature datasets from the core application and returns versioned results.

## 2. System context

```mermaid
C4Context
    title StockHub AI system context
    Person(ceo, "CEO / Super Admin", "Company-wide operations and intelligence")
    Person(manager, "Branch Manager", "Assigned branch operations and approvals")
    Person(staff, "Staff", "Sales, receiving, scanning, damage, and tasks")
    System(stockhub, "StockHub AI", "Multi-branch inventory and operations platform")
    System_Ext(identity, "Email / Identity Provider", "OTP and approved identity services")
    System_Ext(payment, "Payment Provider", "Sensitive payment processing and status")
    System_Ext(llm, "Approved LLM Provider", "Natural-language reasoning over filtered data")
    System_Ext(observability, "Observability Platform", "Metrics, logs, traces, and alerts")

    Rel(ceo, stockhub, "Uses", "HTTPS / WSS")
    Rel(manager, stockhub, "Uses", "HTTPS / WSS")
    Rel(staff, stockhub, "Uses", "HTTPS / WSS")
    Rel(stockhub, identity, "Sends or validates OTP", "TLS")
    Rel(stockhub, payment, "Creates payment intent / receives status", "TLS + signed webhook")
    Rel(stockhub, llm, "Sends authorized structured context", "TLS")
    Rel(stockhub, observability, "Emits sanitized telemetry", "TLS")
```

## 3. Runtime containers

```mermaid
flowchart TB
    Client[Next.js web client] -->|HTTPS REST| Edge[NGINX / ingress]
    Client -->|WSS| Edge
    Edge --> Web[Next.js server]
    Edge --> API[FastAPI transactional API]
    Edge --> WS[FastAPI WebSocket endpoints]

    API -->|transactions| PG[(PostgreSQL)]
    API -->|cache, limits, ephemeral state| Redis[(Redis)]
    API -->|enqueue| Redis
    WS -->|fan-out subscriptions| Redis

    Worker[Celery worker] -->|jobs and outbox relay| Redis
    Worker -->|owned application operations| PG
    Worker -->|authorized dataset request| AI[AI intelligence service]
    AI -->|versioned results| API
    AI --> Models[ML artifacts / approved LLM]

    API --> Telemetry[Logs, metrics, traces]
    Worker --> Telemetry
    AI --> Telemetry
```

The API and WebSocket endpoints begin in one deployable FastAPI application but are independently scalable processes in production. The outbox relay and general jobs run in workers. Search begins with PostgreSQL full-text and trigram capabilities; a separate search engine is introduced only after measured need.

## 4. Domain boundaries

| Domain | Owns | Publishes | Consumes |
| --- | --- | --- | --- |
| Identity | Credentials, OTP, sessions, devices, recovery | Session revoked, user authenticated, risk detected | Employee status, permission changes |
| Access Control | Roles, permissions, assignments, policy decisions | Permission changed, assignment changed | User, branch, employee lifecycle |
| Organization | Tenants, branches, company settings | Branch lifecycle, company configuration | Audit policy |
| Workforce | Employees, branch assignments, manager links, tasks | Employee changed, task changed | Identity and branch lifecycle |
| Catalog | Products, categories, identifiers, units | Product changed, identifier changed | Supplier and policy changes |
| Suppliers | Suppliers and supplier-product terms | Supplier changed, terms changed | Purchase outcomes |
| Warehousing | Warehouses, locations, handling constraints | Location changed | Branch and product lifecycle |
| Inventory | Ledger, balances, reservations, counts, cost state | Stock changed, count completed, reorder threshold crossed | Sales, purchases, returns, transfers |
| Procurement | Requests, purchase orders, approvals, receipts | Purchase approved, goods received | Supplier, catalog, inventory policies |
| Sales | Sales, price snapshots, payments, receipts | Sale completed, payment changed | Catalog, inventory, payment webhooks |
| Returns | Sales/purchase returns, refunds, dispositions | Return received, refund changed | Sales, procurement, inventory |
| Transfers | Requests, approvals, dispatch, transit, receipt | Transfer state changed | Inventory, warehouse, branch policy |
| Notifications | Templates, preferences, deliveries | Notification delivery changed | Approved domain events |
| Reporting | KPI definitions, projections, report jobs | Report ready, projection refreshed | Versioned domain events |
| Intelligence | Feature contracts, forecasts, scores, cases, recommendations | Insight produced, risk case raised | Authorized snapshots and events |
| Audit | Append-only security and business evidence | Critical audit signal | Every sensitive module action |
| Search | Authorized denormalized search documents | Index health changed | Entity lifecycle events |

Modules communicate synchronously through application interfaces inside the transactional core and asynchronously through versioned events after commit. A module cannot import another module's persistence repository or mutate its tables directly.

## 5. Backend layers

Each module follows the same dependency direction:

```text
transport (FastAPI routers / message handlers)
    -> application (commands, queries, DTOs, authorization orchestration)
        -> domain (entities, value objects, policies, events, repository ports)
            <- infrastructure (SQLAlchemy repositories, providers, Redis, Celery)
```

- Transport validates protocol input and maps stable errors.
- Application services establish the use-case transaction and call policy checks.
- Domain code enforces business invariants without importing FastAPI or SQLAlchemy.
- Infrastructure implements repositories and external adapters.
- SQLAlchemy models are persistence representations; public Pydantic schemas are explicit contracts.
- Queries may use optimized read projections but cannot bypass tenant and permission policy.

## 6. Multi-tenancy and authorization

Every tenant-owned aggregate carries an immutable `tenant_id`. Tenant context is derived from the validated session and selected company membership, never trusted from an arbitrary request field.

Defense layers are:

1. Edge and session validation.
2. Application policy using actor, tenant, branch, permission, action, and resource.
3. Repository queries requiring tenant scope.
4. PostgreSQL row-level security on the most sensitive tenant-owned tables.
5. Tenant-aware cache, event, job, search, export, object-storage, and AI dataset keys.

Roles are permission bundles. Permissions represent actions such as `inventory.adjust` or `purchase.approve`. Assignments connect a user to a role and an optional branch scope. Sensitive workflows additionally evaluate separation of duties, monetary thresholds, resource state, and actor relationship.

## 7. Inventory consistency model

Inventory uses an append-only double-sided movement journal plus materialized balances:

- Each command has a tenant-scoped idempotency key.
- The business document and stock effects are locked or version-checked in one database transaction.
- Movement lines move quantity between explicit states/locations or an external boundary.
- Balance rows are updated atomically and constrained from invalid negative availability.
- Moving weighted-average cost is updated from defined receipt and correction rules.
- The transaction writes audit evidence and an outbox event before commit.
- Corrections create compensating entries; committed ledger rows are immutable.

```mermaid
sequenceDiagram
    participant UI as Authorized client
    participant API as Application command
    participant DB as PostgreSQL
    participant Relay as Outbox relay
    participant Redis as Redis fan-out
    participant Live as WebSocket gateway

    UI->>API: Command + idempotency key + expected version
    API->>API: Authenticate, authorize, validate invariant
    API->>DB: Begin transaction
    API->>DB: Lock/version-check source and balance
    API->>DB: Write document, movement, balance, audit, outbox
    DB-->>API: Commit
    API-->>UI: Result + new version
    Relay->>DB: Claim committed outbox rows
    Relay->>Redis: Publish versioned event
    Redis->>Live: Tenant/branch-scoped event
    Live-->>UI: Invalidate/update authorized query
```

Transfers use explicit source, transit, and destination custody. Dispatch and receipt are separate transactions. This makes loss, partial receipt, and damage reconcilable without pretending the entire transfer is atomic across time.

## 8. Event and real-time architecture

The transactional outbox is the only source of externally published domain events. Events contain an ID, tenant, type, aggregate ID/version, schema version, occurrence time, correlation/causation IDs, and minimal non-sensitive payload.

Delivery is at least once. Consumers must be idempotent and tolerate duplicates. Aggregate versions provide ordering detection; clients refetch authoritative REST resources after gaps or reconnects. WebSocket messages are scoped invalidations or minimal projections, not unrestricted database records.

Permission changes and session revocations publish high-priority control messages that close or reduce affected subscriptions.

## 9. Data architecture

PostgreSQL is separated logically by schemas or table ownership conventions while remaining one transaction boundary initially:

- `identity`, `access`, `organization`, `workforce`
- `catalog`, `supplier`, `warehouse`, `inventory`
- `procurement`, `sales`, `returns`, `transfer`
- `notification`, `reporting`, `intelligence`, `audit`, `platform`

All primary identifiers are UUIDs. Money and quantity use fixed precision. Timestamps are UTC; branches store IANA timezones. Mutable aggregates use optimistic versions. Partial/covering indexes serve tenant-scoped access paths. High-volume ledgers and audit/outbox tables are designed for time-based partitioning once volume thresholds justify it.

Operational tables are normalized. Purpose-built reporting projections are rebuildable from authoritative records and events. Vector representations and model feature datasets are derived, tenant-isolated data with independent retention; they are never the source of business truth.

## 10. AI intelligence architecture

```mermaid
flowchart LR
    Core[Transactional application] -->|authorized feature contract| Dataset[Feature dataset endpoint]
    Scheduler[Celery schedules] --> Orchestrator[AI job orchestration]
    Orchestrator --> Dataset
    Dataset --> Pipeline[Validation and feature pipeline]
    Pipeline --> Models[Forecast, anomaly, ranking models]
    Pipeline --> Retrieval[Authorized semantic index]
    Models --> Eval[Evaluation and policy gate]
    Retrieval --> LLM[Approved LLM adapter]
    LLM --> Eval
    Eval -->|versioned result contract| Core
    Core --> Review[Human review workflow]
    Review --> Action[Normal authorized business command]
```

Each use case owns a dataset contract, offline baseline, evaluation suite, release threshold, model/prompt version, explanation format, monitoring, and fallback. AI writes only analytical results through authenticated application APIs. It cannot call inventory repositories or issue stock commands.

The copilot uses a semantic layer of approved metrics and bounded tools that return structured data already filtered by the caller's authority. Retrieved product or supplier text is untrusted input. Tool choice, inputs, outputs, citations, and model response are auditable with sensitive content minimized.

## 11. Frontend architecture

The Next.js application uses route groups for authentication and authenticated role experiences. It is one product UI, not separate duplicated CEO, manager, and staff applications.

- Server-rendered shell and initial safe session state.
- React Query owns remote data, cache invalidation, retries, and optimistic behavior only where business-safe.
- Zustand owns small ephemeral UI state such as selected branch and scanner mode; business records never live only in Zustand.
- REST commands include CSRF and idempotency protection.
- A single WebSocket client receives authorized events and invalidates specific query keys.
- Components are permission-aware for usability, while the API remains the authority.
- Forms preserve input on recoverable errors and include aggregate versions for conflict handling.
- Charts disclose scope, currency, time range, and freshness.
- Accessibility targets WCAG 2.2 AA with keyboard-complete critical workflows.

## 12. Security architecture

- Passwords use Argon2id; access tokens are short-lived; refresh tokens rotate with family-reuse detection.
- Cookies are Secure, HttpOnly, SameSite-governed, and narrowly scoped. State changes use CSRF tokens.
- Rate limits operate by endpoint sensitivity, actor, tenant, and privacy-safe network/device context.
- Security headers include strict CSP, HSTS in production, frame denial, nosniff, referrer, and permissions policies.
- Validation and contextual output encoding protect protocol boundaries; SQLAlchemy uses bound parameters.
- Secrets come from environment-backed development configuration and a production secret manager.
- Audit records are append-only to application principals and chained/signed or exported to immutable storage for tamper evidence.
- Support access is time-bound, approved, and audited.
- CI checks code, dependencies, containers, secrets, migrations, API compatibility, and infrastructure.
- Threat models cover tenant breakout, IDOR, token theft/replay, CSRF, WebSocket authorization, queue poisoning, export leakage, payment callbacks, prompt injection, model/data poisoning, and supply-chain compromise.

## 13. Deployment architecture

Production uses independently scalable containers behind managed ingress:

```mermaid
flowchart TB
    DNS[DNS + WAF/CDN] --> LB[Managed load balancer]
    LB --> Ingress[NGINX / ingress replicas]
    Ingress --> Web[Next.js replicas]
    Ingress --> API[FastAPI replicas]
    Ingress --> WSG[WebSocket-capable API replicas]
    API --> PG[(Managed PostgreSQL HA)]
    WSG --> Redis[(Managed Redis HA)]
    Worker[Celery worker pools] --> PG
    Worker --> Redis
    AI[AI service / job pool] --> API
    Backup[Encrypted backup + PITR] --> PG
    All[All workloads] --> Obs[Central telemetry and alerting]
```

Worker pools are separated by criticality: outbox/control, notifications, reports, and AI. Resource quotas prevent reports or models from starving transactional delivery. Development uses Docker Compose with the same logical services. Production relies on managed PostgreSQL and Redis where possible.

The working service objectives are 99.9% monthly availability, five-minute RPO, and 60-minute RTO until business targets are finalized. Backup restoration and regional recovery procedures are tested, not merely documented.

## 14. Failure behavior

| Failure | Required behavior |
| --- | --- |
| Redis unavailable | Authoritative REST writes continue when safe; events remain in outbox; rate limiting fails according to endpoint risk; live updates show degraded state |
| Worker unavailable | Jobs remain queued/outboxed; API does not claim asynchronous completion |
| AI/LLM unavailable | Operational workflows continue; insights show stale/unavailable status and deterministic fallback where defined |
| Payment provider unavailable | Sale remains in a recoverable pending state; no duplicate charge or stock effect |
| WebSocket disconnect | Client reconnects with backoff and refetches authoritative query state |
| Reporting projection delayed | Transactional data remains correct; reports disclose freshness |
| Database primary failure | Platform fails closed for writes and follows managed failover/recovery procedure |
| Duplicate command/event/webhook | Idempotency returns or preserves one business outcome |

## 15. Observability

Every request and job carries correlation and causation identifiers. Telemetry covers latency, error rate, saturation, database pools/locks, queue depth and age, outbox lag, event delivery, WebSocket connections, provider health, backup status, security events, business invariant failures, model quality, drift, latency, and cost.

Logs never contain raw credentials, tokens, OTPs, prohibited payment data, or unrestricted business payloads. Alerts are severity-classified, owned, and linked to tested runbooks.

## 16. Key architecture decisions

| Decision | Choice | Reason |
| --- | --- | --- |
| Core topology | Modular monolith | Preserves cross-domain inventory transactions and reduces premature distributed complexity |
| AI topology | Separate service | Independent dependencies, scaling, governance, and safe failure isolation |
| Messaging | PostgreSQL outbox + Redis delivery | No event can be lost between business commit and publication; Redis provides practical fan-out |
| Consistency | Ledger plus transactional balances | Full traceability with efficient current-state queries |
| Tenancy | Shared application and database with explicit tenant keys and selective RLS | Cost-efficient SaaS with layered isolation and a future dedicated-tenant path |
| Search | PostgreSQL first | Avoids another consistency boundary before scale proves it necessary |
| API | Versioned REST + OpenAPI, WebSocket events | Clear command/query contracts and efficient live invalidation |
| Authorization | RBAC + permissions + contextual policy | Roles alone cannot express branch scope, thresholds, or separation of duties |
| Offline | Online-first safe retry | Maintains authoritative consistency; full offline conflict resolution remains outside approved scope |

## 17. Implementation rules

1. A module is added only with real domain behavior, persistence, migration, authorization, API documentation, audit handling, and tests.
2. No frontend route is complete until connected to a working API and relevant live events.
3. No dashboard uses fabricated production data.
4. No relation exists only in documentation; every approved relation is migration-managed.
5. No AI use case ships without data, evaluation, human-review, and monitoring contracts.
6. Schema, API, event, and model-contract compatibility are verified in CI.
7. Inventory and tenant invariants receive adversarial concurrency and authorization tests.

This architecture is the consistent baseline for implementation. Material changes require an architecture decision record and impact analysis rather than ad hoc divergence.
