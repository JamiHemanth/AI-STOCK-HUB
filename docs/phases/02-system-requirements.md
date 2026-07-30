# Phase 2: System Requirements

| Field | Value |
| --- | --- |
| Product | StockHub AI |
| Document status | Proposed — awaiting product-owner review |
| Phase gate | Approval required before Phase 3 |
| Depends on | Phase 1 Business Analysis and working decisions D-001 through D-006 |
| Last updated | 2026-07-22 |

## 1. Purpose

This document defines the complete verifiable requirements that the StockHub AI architecture and implementation must satisfy. It covers the product's behavior, quality attributes, security properties, data obligations, integrations, operational controls, and AI governance.

It intentionally does not select service boundaries, deployment topology, libraries beyond those mandated by the brief, database tables, API paths, or folder structure. Those decisions belong to later phases.

### 1.1 Requirement language

- **MUST** indicates a mandatory release or platform requirement.
- **SHOULD** indicates an important requirement that can be deferred only through an approved exception.
- **MAY** indicates an optional behavior or supported extension point.
- Each normative requirement has a stable identifier for design and test traceability.

### 1.2 Working product baseline

The requirements use the approved working decisions from Phase 1:

- Multi-company SaaS with strict tenant isolation
- Operational POS with external handling of sensitive payment data
- Moving weighted-average inventory valuation
- Online-first transactions with safe retries and limited read caching
- Explainable employee analytics with human review
- One country and base currency for the initial launch

## 2. System actors

| Actor | System scope |
| --- | --- |
| Super Admin / CEO | Company-wide executive, oversight, reporting, configuration, and authorized administrative actions |
| Branch Manager | Explicitly assigned branch operations, workforce views, approvals, reports, and insights |
| Staff | Individually permitted sales, receiving, scanning, stock, damage, and task actions within assigned branches |
| Security / Audit User | Read-only or controlled access to sessions, access decisions, audit evidence, exports, and investigations |
| Finance / Reporting User | Controlled access to approved operational financial measures, reconciliation, reports, and exports |
| Background Worker | Least-privilege execution of a named asynchronous job on behalf of the platform |
| AI Intelligence Service | Read-only consumption of authorized structured datasets and publication of governed analytical results |
| External Identity or OTP Provider | Delivery or validation involved in approved authentication flows |
| External Payment Provider | Handling of sensitive payment operations and return of references and statuses |
| Email / Notification Provider | Delivery of approved messages without access to unrelated business data |
| Platform Operator | Health, deployment, recovery, and incident operations without default access to tenant business data |

An employee can hold more than one role or branch assignment, but each request MUST be evaluated against the active tenant, branch, permissions, resource, and action.

## 3. Functional requirements

### 3.1 Tenant, company, and branch management

- **FR-ORG-001:** The system MUST isolate every tenant company's operational data, configuration, users, analytics, exports, events, caches, jobs, and AI context from every other tenant.
- **FR-ORG-002:** The system MUST support at least 40 concurrently operating branches within one tenant company.
- **FR-ORG-003:** A company administrator MUST be able to create, activate, suspend, and archive branches subject to authorization.
- **FR-ORG-004:** Each branch MUST have a unique company-scoped code, name, status, timezone, address, contact details, and business configuration.
- **FR-ORG-005:** Archiving a branch MUST preserve its transactional, inventory, reporting, and audit history.
- **FR-ORG-006:** The system MUST prevent a branch from being archived while unresolved stock, transfers, approvals, or other blocking obligations remain, unless an authorized closure workflow resolves them.
- **FR-ORG-007:** Company-wide settings MUST support controlled inheritance and explicit branch overrides where the setting permits it.
- **FR-ORG-008:** Changes to company or branch configuration MUST be versioned or auditable with actor, time, and before/after values.

### 3.2 Authentication and account lifecycle

- **FR-AUTHN-001:** Users MUST authenticate with an approved unique identifier and password before receiving an authenticated session.
- **FR-AUTHN-002:** Passwords MUST be hashed with Argon2id using centrally governed, upgradeable parameters.
- **FR-AUTHN-003:** Successful authentication MUST issue a short-lived JWT access token and a rotating refresh token through Secure, HttpOnly, appropriately scoped cookies.
- **FR-AUTHN-004:** Refresh-token rotation MUST detect reuse; suspected reuse MUST revoke the affected token family and create a security event.
- **FR-AUTHN-005:** Access and refresh token claims MUST include only the identifiers and security context required for validation and MUST NOT contain sensitive employee or business data.
- **FR-AUTHN-006:** The system MUST support verified email OTP enrollment and verification with expiration, attempt limits, single use, and replay prevention.
- **FR-AUTHN-007:** Each employee MUST have a unique security code governed as a sensitive credential and never stored or logged in plaintext.
- **FR-AUTHN-008:** Password reset MUST use a short-lived, single-use mechanism and MUST invalidate affected sessions according to policy.
- **FR-AUTHN-009:** Forgot-password behavior MUST not disclose whether an account exists.
- **FR-AUTHN-010:** Configurable failed-attempt thresholds MUST produce progressive throttling and account lockout without enabling simple denial-of-service against known users.
- **FR-AUTHN-011:** Users MUST be able to view their active sessions and revoke individual or all other sessions.
- **FR-AUTHN-012:** Authorized administrators MUST be able to revoke sessions for a user, branch, or company during an incident.
- **FR-AUTHN-013:** A session MUST capture a privacy-minimized device identifier, timestamps, coarse client details, and risk-relevant IP information.
- **FR-AUTHN-014:** Authentication, OTP, reset, refresh, lockout, revocation, and recovery actions MUST produce security audit events.
- **FR-AUTHN-015:** Disabled, suspended, or archived accounts MUST be denied new and refreshed access immediately after the status propagates.
- **FR-AUTHN-016:** Sensitive account and security changes MUST require recent authentication or another approved step-up check.

### 3.3 Authorization and permissions

- **FR-AUTHZ-001:** Every protected API request, WebSocket connection, subscription, background job, report, export, and AI query MUST be authorized server-side.
- **FR-AUTHZ-002:** Authorization MUST combine role-based defaults with fine-grained permission checks and tenant, branch, resource, and ownership scope.
- **FR-AUTHZ-003:** Denial MUST be the default when policy, identity, tenant, branch, or resource context is missing or ambiguous.
- **FR-AUTHZ-004:** The system MUST support roles and permissions managed within a tenant while protecting platform-reserved security controls.
- **FR-AUTHZ-005:** Permission changes MUST be auditable and MUST affect new authorization decisions without requiring the user to wait for a long-lived token to expire.
- **FR-AUTHZ-006:** The system MUST support separation-of-duty policies for purchases, transfers, stock adjustments, refunds, write-offs, exports, and other configured sensitive actions.
- **FR-AUTHZ-007:** When independent approval is required, a requester MUST NOT approve the same action.
- **FR-AUTHZ-008:** Branch managers MUST NOT access another branch unless explicitly assigned and permitted.
- **FR-AUTHZ-009:** Bulk actions and exports MUST apply the same row and field-level authorization rules as interactive views.
- **FR-AUTHZ-010:** Authorization denials MUST be logged with privacy-safe context suitable for monitoring and investigation.

### 3.4 Users, employees, and tasks

- **FR-EMP-001:** Authorized users MUST be able to create, invite, update, assign, suspend, reactivate, and archive employee accounts.
- **FR-EMP-002:** Employee identifiers and email addresses MUST be unique within their defined company scope.
- **FR-EMP-003:** An employee MUST support effective-dated branch assignments, roles, manager relationships, and employment status.
- **FR-EMP-004:** Deactivation MUST preserve transaction attribution and audit history.
- **FR-EMP-005:** Managers MUST see only employees within their authorized organizational scope.
- **FR-EMP-006:** The system MUST support assignable tasks with owner, creator, branch, priority, due time, status, notes, and completion evidence.
- **FR-EMP-007:** Task assignment and material status changes MUST notify relevant authorized users.
- **FR-EMP-008:** Sensitive employee fields MUST be field-level restricted and excluded from ordinary search, exports, logs, and AI inputs unless explicitly required and authorized.

### 3.5 Products and categories

- **FR-PROD-001:** Authorized users MUST be able to create, update, activate, deactivate, and archive products and product variants.
- **FR-PROD-002:** Products MUST support a company-scoped SKU, name, description, category, unit of measure, sale/purchase status, tax classification, shelf-life attributes, and audit fields.
- **FR-PROD-003:** Products MUST support one or more unique barcodes and QR identifiers with collision prevention in the applicable scope.
- **FR-PROD-004:** Scanning a known identifier MUST resolve the authorized product and relevant branch context without exposing other-tenant data.
- **FR-PROD-005:** The system MUST support hierarchical categories without allowing cycles.
- **FR-PROD-006:** Unit conversions MUST be explicit, positive, version-controlled where material, and restricted to compatible dimensions.
- **FR-PROD-007:** Product archival MUST be blocked or controlled when open transactions depend on the product and MUST preserve history.
- **FR-PROD-008:** Branch-specific product availability, price, reorder, and handling policies MUST be supported without duplicating the company product identity.
- **FR-PROD-009:** Lot, batch, serial, manufacture-date, and expiry tracking MUST be configurable by product.

### 3.6 Suppliers

- **FR-SUP-001:** Authorized users MUST be able to manage supplier identity, contacts, status, supplied products, lead times, commercial references, and branch/company availability.
- **FR-SUP-002:** Supplier records MUST support controlled duplicate detection and merge review without destroying historical references.
- **FR-SUP-003:** Supplier-product relationships MUST support supplier SKU, unit, minimum quantity, lead time, price history, and preferred status.
- **FR-SUP-004:** Supplier performance MUST be derived from approved measures including fulfillment, lead time, discrepancy, return, quality, and cost history.
- **FR-SUP-005:** Sensitive supplier banking or contractual data, if later included, MUST be separately permissioned and encrypted according to classification.

### 3.7 Warehouses and locations

- **FR-WH-001:** A branch MUST support one or more warehouses, including an explicitly identified default where required.
- **FR-WH-002:** Warehouses MUST support hierarchical or typed storage locations such as zone, aisle, rack, bin, quarantine, damage, and dispatch areas.
- **FR-WH-003:** Location codes MUST be unique within a warehouse and location hierarchies MUST reject cycles.
- **FR-WH-004:** Warehouse and location activation or archival MUST preserve inventory history and prevent unresolved stock from becoming orphaned.
- **FR-WH-005:** Product-location rules MUST support capacity, handling, quarantine, and product compatibility constraints where configured.
- **FR-WH-006:** Warehouse efficiency measures MUST disclose the source period and metric definitions.

### 3.8 Inventory and stock movements

- **FR-INV-001:** PostgreSQL MUST remain the authoritative source for inventory balances and movement history.
- **FR-INV-002:** Inventory MUST be distinguishable by tenant, branch, warehouse, location, product, and any configured lot, batch, serial, or condition dimensions.
- **FR-INV-003:** The system MUST distinguish at least on-hand, available, reserved, quarantined, damaged, expired, and in-transit quantities.
- **FR-INV-004:** Every inventory-affecting operation MUST create balanced, immutable movement entries linked to its business source and idempotency key.
- **FR-INV-005:** A movement MUST capture quantity, unit, source and destination inventory dimensions, reason, actor or system principal, timestamp, and transaction correlation.
- **FR-INV-006:** Committed movements MUST NOT be updated or deleted; correction MUST use an authorized compensating movement.
- **FR-INV-007:** The movement, resulting balance, audit evidence, and reliable event-publication intent MUST commit atomically.
- **FR-INV-008:** The system MUST prevent negative available stock by default under concurrent operations.
- **FR-INV-009:** Optimistic concurrency MUST detect conflicting updates and return a machine-readable conflict response.
- **FR-INV-010:** Repeated submission with the same scoped idempotency key MUST return the original outcome or a deterministic conflict and MUST NOT duplicate stock effects.
- **FR-INV-011:** Reservations MUST have a source, state, quantity, and optional expiration and MUST release deterministically.
- **FR-INV-012:** Stock counts MUST support scope, freeze or snapshot policy, expected and counted values, variance, recount, review, and approval.
- **FR-INV-013:** Approved count variances MUST create adjustment movements and retain count evidence.
- **FR-INV-014:** Damage and quarantine MUST remove quantity from availability without erasing physical on-hand traceability.
- **FR-INV-015:** Expiry-controlled stock MUST support FEFO operational recommendations independently of the selected valuation policy.
- **FR-INV-016:** Moving weighted-average cost MUST update through defined receipt and correction rules and remain explainable from source transactions.
- **FR-INV-017:** Backdated transactions MUST be prohibited by default or handled through an explicit, audited accounting policy.
- **FR-INV-018:** Authorized users MUST be able to trace a current balance to its contributing movements and source documents.
- **FR-INV-019:** Reorder policies MUST support thresholds, safety stock, lead time, order multiples, minimum quantities, and authorized overrides.
- **FR-INV-020:** Automatic reorder output MUST create a recommendation or draft workflow, not an approved purchase without human authorization.

### 3.9 Purchases and procurement

- **FR-PUR-001:** The system MUST support purchase request, draft order, submitted, approved, partially received, received, cancelled, and closed states with valid transitions.
- **FR-PUR-002:** Purchase documents MUST contain company, branch or destination, supplier, currency, dates, lines, quantities, units, prices, tax inputs, totals, status, and audit fields.
- **FR-PUR-003:** Approval policy MUST support amount, branch, category, supplier, risk, requester, and role conditions.
- **FR-PUR-004:** Purchase receipt MUST record accepted, damaged, rejected, quarantined, and outstanding quantities independently.
- **FR-PUR-005:** Partial and multiple receipts MUST be supported without exceeding authorized tolerances.
- **FR-PUR-006:** Receiving accepted stock MUST atomically create the relevant inventory and valuation effects.
- **FR-PUR-007:** Supplier returns MUST reference received quantities and create traceable stock effects.
- **FR-PUR-008:** Cancellation after receipt MUST be prohibited; reversal MUST occur through the defined return or correction workflow.
- **FR-PUR-009:** Price and quantity tolerance exceptions MUST require an authorized decision and reason.
- **FR-PUR-010:** Reorder recommendations MAY create purchase drafts only when the tenant policy permits and MUST retain the recommendation source.

### 3.10 Sales and operational POS

- **FR-SALE-001:** Staff MUST be able to create a sale using search, barcode, or QR scanning within an authorized branch.
- **FR-SALE-002:** A sale MUST support draft, pending payment, completed, partially returned, returned, voided, and cancelled states with controlled transitions.
- **FR-SALE-003:** Sale lines MUST preserve the sold product description, SKU, unit, quantity, unit price, authorized discount, tax inputs, cost basis, and totals used at completion.
- **FR-SALE-004:** Completion MUST deduct or consume reserved inventory exactly once and atomically record valuation and audit effects.
- **FR-SALE-005:** Price overrides and discounts MUST require explicit permission and MUST follow configured limits and approvals.
- **FR-SALE-006:** The system MUST record payment method category, external provider reference, amount, status, and reconciliation state without storing prohibited sensitive payment data.
- **FR-SALE-007:** External payment callbacks MUST be authenticated, idempotent, order-independent where necessary, and auditable.
- **FR-SALE-008:** A failed or abandoned payment MUST release inventory according to a deterministic reservation policy.
- **FR-SALE-009:** Receipt generation MUST use completed transaction data and expose a stable transaction reference.
- **FR-SALE-010:** Voids and corrections after completion MUST use an authorized reversal or return workflow rather than deletion.
- **FR-SALE-011:** Sales MUST operate in the branch timezone while retaining an unambiguous universal timestamp.

### 3.11 Returns, refunds, damage, and write-offs

- **FR-RET-001:** Sales returns SHOULD reference the originating sale and MUST prevent return quantities beyond eligible sold quantities unless an exception is authorized.
- **FR-RET-002:** Purchase returns SHOULD reference the originating receipt and supplier.
- **FR-RET-003:** Every return MUST capture reason, condition, disposition, lines, quantities, actor, time, and evidence required by policy.
- **FR-RET-004:** Return disposition MUST place stock into the correct available, quarantine, damage, supplier-return, or write-off state.
- **FR-RET-005:** Refund initiation and external payment outcome MUST be separately tracked and idempotent.
- **FR-RET-006:** Damage and write-off thresholds MUST support approval and independent review.
- **FR-RET-007:** Return, refund, damage, and write-off actions MUST retain their financial and inventory linkage.

### 3.12 Transfers

- **FR-TRN-001:** Transfers MUST support request, approval, allocation, picking, dispatch, in-transit, partial receipt, receipt, reconciliation, rejection, cancellation, and closure as applicable.
- **FR-TRN-002:** A transfer MUST identify source and destination branch, warehouse, and location scopes plus lines, quantities, states, reason, and responsible actors.
- **FR-TRN-003:** Approval policy MUST support inter-branch, value, quantity, product risk, and requester conditions.
- **FR-TRN-004:** Dispatch MUST reduce source availability and create explicit in-transit ownership without immediately increasing destination on-hand stock.
- **FR-TRN-005:** Receipt MUST reconcile shipped, received, damaged, rejected, lost, and outstanding quantities.
- **FR-TRN-006:** Partial dispatch and receipt MUST be supported with complete traceability.
- **FR-TRN-007:** Transfer cancellation MUST be allowed only from valid states and MUST create compensating stock effects when movement has begun.
- **FR-TRN-008:** In-transit loss or damage MUST require reason, evidence, and policy-based approval.
- **FR-TRN-009:** Concurrent transfer and sale operations MUST not allocate the same available quantity twice.

### 3.13 Notifications

- **FR-NOT-001:** The system MUST support in-app notifications and extensible email or other approved delivery channels.
- **FR-NOT-002:** Notification rules MUST support event, severity, tenant, branch, role, permission, user preference, and escalation conditions.
- **FR-NOT-003:** A notification MUST contain only data the recipient is authorized to receive at delivery time.
- **FR-NOT-004:** Notification delivery MUST be asynchronous, retryable, deduplicated where required, and observable.
- **FR-NOT-005:** Users MUST be able to view, mark read, and manage allowed preferences; mandatory security or compliance messages cannot be disabled.
- **FR-NOT-006:** Delivery state MUST distinguish queued, sent, delivered when supported, failed, and permanently failed.
- **FR-NOT-007:** Notification links MUST re-authorize access to the target resource and MUST NOT embed sensitive access grants.

### 3.14 Reports, dashboards, and analytics

- **FR-REP-001:** The CEO dashboard MUST present authorized company-wide revenue, profit, inventory, branch comparison, workforce, risk, and recommendation views.
- **FR-REP-002:** The manager dashboard MUST present only assigned-branch inventory, sales, warehouse, employee, approval, report, and insight data.
- **FR-REP-003:** Inventory dashboards MUST expose balances, status composition, movements, aging, stockouts, overstock, damage, expiry, and transfer state.
- **FR-REP-004:** Dashboard widgets MUST disclose metric definition, time range, timezone, currency, last successful refresh, and degraded or stale state.
- **FR-REP-005:** Transactional dashboard values affected by inventory events MUST update without a full browser refresh.
- **FR-REP-006:** Reports MUST support authorized filtering, sorting, pagination or streaming, and stable totals.
- **FR-REP-007:** Long-running reports MUST execute asynchronously with progress, expiry, authorization recheck, and controlled download.
- **FR-REP-008:** Exports MUST be auditable, tenant-scoped, protected from spreadsheet formula injection, and limited by policy.
- **FR-REP-009:** KPI formulas MUST be centrally defined and consistent between dashboards, reports, APIs, and AI datasets.
- **FR-REP-010:** Derived analytics MUST disclose data freshness and MUST NOT be presented as transactionally current when processed asynchronously.
- **FR-REP-011:** Branch and employee comparisons MUST include relevant normalization context and data-quality warnings.
- **FR-REP-012:** Every production dashboard MUST use working authorized APIs and live event updates; placeholder or fabricated production data is prohibited.

### 3.15 Audit and compliance evidence

- **FR-AUD-001:** The system MUST produce audit events for authentication, authorization, configuration, permissions, approvals, inventory changes, exports, sensitive reads, AI actions, and administrative operations.
- **FR-AUD-002:** Audit events MUST contain tenant, actor, action, resource, outcome, timestamp, request correlation, and privacy-safe context.
- **FR-AUD-003:** Audit history MUST be append-only to application users and protected by tamper-evident controls.
- **FR-AUD-004:** Authorized investigators MUST be able to search and export scoped audit evidence without altering it.
- **FR-AUD-005:** Audit access and export MUST itself be audited.
- **FR-AUD-006:** Retention and legal-hold policies MUST apply without allowing tenant users to destroy required evidence.
- **FR-AUD-007:** Secrets, credential material, OTPs, raw tokens, prohibited payment data, and unnecessary personal data MUST NOT appear in audit payloads.

### 3.16 Search

- **FR-SRCH-001:** Authorized users MUST be able to search supported products, identifiers, suppliers, documents, branches, employees, and inventory within their scope.
- **FR-SRCH-002:** Search results MUST apply tenant, branch, role, permission, and field restrictions before results are returned.
- **FR-SRCH-003:** Search MUST support typo-tolerant or partial matching where approved without weakening exact identifier lookup.
- **FR-SRCH-004:** Index updates MUST have a defined freshness target and reconciliation path to the authoritative datastore.
- **FR-SRCH-005:** Search queries and results MUST be protected from cross-tenant timing, count, suggestion, and cache leakage.

### 3.17 Settings and feature policy

- **FR-SET-001:** Authorized administrators MUST be able to manage company settings and permitted branch overrides.
- **FR-SET-002:** Settings MUST be typed, validated, versioned where material, and auditable.
- **FR-SET-003:** Security-critical defaults MUST fail closed and cannot be weakened below platform policy by a tenant.
- **FR-SET-004:** Feature rollout controls MUST be tenant-aware, auditable, safe by default, and separate from authorization.
- **FR-SET-005:** Effective configuration MUST be deterministically resolvable and visible to authorized support or administrative users.

### 3.18 AI intelligence

- **FR-AI-001:** AI functionality MUST operate through a dedicated service boundary and MUST NOT have direct database access or database credentials.
- **FR-AI-002:** AI inputs MUST be obtained from authorized application-owned data contracts containing only purpose-required structured data.
- **FR-AI-003:** Every AI request and result MUST record tenant, use case, data window, feature or prompt version, model version, execution time, status, and applicable quality metadata.
- **FR-AI-004:** Demand forecasting MUST provide horizon, granularity, point forecast, uncertainty where available, and evaluation against an approved baseline.
- **FR-AI-005:** Inventory forecasting MUST project stock position using approved demand, supply, reservation, lead-time, and policy inputs.
- **FR-AI-006:** Reorder recommendations MUST state suggested quantity and timing plus the primary factors and constraints.
- **FR-AI-007:** Inventory optimization MUST expose its objective, relevant constraints, assumptions, and trade-offs.
- **FR-AI-008:** Branch performance analysis MUST use centrally defined KPIs and disclose normalization and missing-data limitations.
- **FR-AI-009:** Employee performance scoring MUST provide explainable contributing measures, confidence or limitation indicators, access controls, correction or challenge workflow, and human review.
- **FR-AI-010:** Employee AI output MUST NOT autonomously trigger adverse employment action, access removal, pay change, or discipline.
- **FR-AI-011:** Fraud, anomaly, and business-risk detection MUST produce reviewable cases with severity, evidence, model version, status, reviewer feedback, and disposition.
- **FR-AI-012:** Executive summaries and KPI analysis MUST identify their reporting period, source metrics, freshness, and material uncertainty.
- **FR-AI-013:** The business copilot MUST answer only from authorized structured business data and approved knowledge, provide source references, and decline unsupported requests.
- **FR-AI-014:** The copilot MUST resist prompt injection from user input, retrieved content, product text, supplier text, and uploaded or external material.
- **FR-AI-015:** The copilot MUST NOT perform operational writes; a requested action MUST be converted into a normal user-visible workflow with independent validation and authorization.
- **FR-AI-016:** Inventory-health and warehouse-efficiency scores MUST expose versioned formulas or model explanations suitable for business review.
- **FR-AI-017:** Sales-trend and expiry prediction MUST expose period, scope, freshness, and observed outcome tracking.
- **FR-AI-018:** Product recommendations MUST respect availability, branch scope, configured business rules, and prohibited or incompatible product relationships.
- **FR-AI-019:** Supplier recommendations MUST use authorized supplier performance, product, lead-time, cost, and risk inputs and MUST disclose major drivers.
- **FR-AI-020:** Each AI use case MUST have an offline evaluation dataset, acceptance threshold, owner, fallback behavior, and production monitoring before release.
- **FR-AI-021:** Models that fail quality, drift, safety, latency, or cost thresholds MUST support disablement, rollback, or deterministic fallback.
- **FR-AI-022:** Training, evaluation, and inference datasets MUST preserve tenant isolation and documented retention.
- **FR-AI-023:** Tenant business data MUST NOT be used to train a third-party general model unless an explicitly approved contract and tenant policy permit it.
- **FR-AI-024:** Scheduled forecasts and analyses MUST be retryable, idempotent, observable, and safe when partial dependencies are unavailable.
- **FR-AI-025:** User feedback on AI results MUST be captured separately from ground truth and protected from manipulation.

### 3.19 Real-time synchronization

- **FR-RT-001:** Committed inventory events MUST update authorized CEO, manager, inventory, report-status, notification, and analytics consumers without a browser refresh where the consumer is designed for live data.
- **FR-RT-002:** WebSocket connections MUST authenticate at connection time and authorize every subscription and tenant/branch scope.
- **FR-RT-003:** Permission, session, account, or branch-assignment revocation MUST terminate or reduce affected live subscriptions promptly.
- **FR-RT-004:** Events MUST include a stable event identifier, tenant scope, aggregate or resource identifier, event type, schema version, occurrence time, and ordering or version information where required.
- **FR-RT-005:** Event delivery MUST tolerate duplicates; consumers MUST apply updates idempotently.
- **FR-RT-006:** Clients MUST detect gaps, stale versions, or reconnection and recover through an authoritative REST query.
- **FR-RT-007:** The server MUST enforce connection, subscription, message, and tenant quotas and backpressure.
- **FR-RT-008:** The system MUST not expose event existence, identifiers, counts, or payloads across authorization boundaries.
- **FR-RT-009:** Transactional state and asynchronous analytics freshness MUST be represented separately.
- **FR-RT-010:** AI model retraining is not required per transaction; committed events MUST update approved features or schedules according to the defined AI freshness policy.

### 3.20 API behavior

- **FR-API-001:** Business capabilities exposed to the frontend or integrations MUST use versioned REST APIs unless a later phase approves a different internal interface.
- **FR-API-002:** Every API MUST have generated and reviewable OpenAPI documentation with schemas, security, errors, and examples.
- **FR-API-003:** Input MUST be validated at the boundary and again where domain invariants require it.
- **FR-API-004:** Errors MUST use a consistent machine-readable envelope containing a stable code, safe message, correlation identifier, and field details where appropriate.
- **FR-API-005:** Collection APIs MUST use bounded pagination and approved filtering and sorting fields.
- **FR-API-006:** APIs MUST reject unbounded queries, unknown writable fields, invalid state transitions, and unauthorized relationships.
- **FR-API-007:** State-changing APIs subject to retry MUST support scoped idempotency.
- **FR-API-008:** Concurrency conflicts MUST return the current version or sufficient recovery direction without overwriting another user's work.
- **FR-API-009:** API deprecation MUST be announced, measured, and supported for a defined compatibility window.
- **FR-API-010:** Production frontend pages MUST call working APIs; mock responses MUST be restricted to isolated development and automated test environments.

## 4. Data requirements

- **DR-001:** PostgreSQL MUST be the only authoritative relational datastore for operational business state.
- **DR-002:** Persistent business entities MUST use UUID primary identifiers unless a documented exception is approved.
- **DR-003:** Tenant ownership MUST be explicit and enforceable for every tenant-owned relation, including indirect and child records.
- **DR-004:** Referential integrity MUST be enforced with foreign keys and domain-appropriate delete behavior.
- **DR-005:** Uniqueness, quantity, state, and invariant constraints MUST be enforced at the strongest practical layer, including the database where feasible.
- **DR-006:** Records MUST include created and updated timestamps plus actor and version fields where the business meaning requires them.
- **DR-007:** Optimistic-lock versions MUST be monotonic for mutable aggregates.
- **DR-008:** Soft deletion MUST be used only where recovery or historical reference is required and MUST not make uniqueness or authorization ambiguous.
- **DR-009:** Transactional and audit timestamps MUST use UTC; branch-local presentation MUST use an explicit IANA timezone.
- **DR-010:** Monetary amounts MUST use fixed precision, explicit currency, defined rounding, and immutable transaction snapshots.
- **DR-011:** Quantities MUST use fixed precision appropriate to the unit and MUST never use binary floating-point storage.
- **DR-012:** Database row-level security SHOULD provide defense in depth for selected tenant-sensitive relations, with application authorization remaining mandatory.
- **DR-013:** Schema changes MUST use version-controlled Alembic migrations with upgrade, deployment compatibility, and recovery consideration.
- **DR-014:** Seed data MUST be deterministic and separated from optional demo data; demo data MUST never be loaded into production accidentally.
- **DR-015:** Data classification MUST distinguish public, internal, confidential, restricted personal, credential, payment reference, and security/audit data.
- **DR-016:** Restricted values MUST be encrypted at rest at the platform or field level as defined by threat model and key-management policy.
- **DR-017:** Logs, caches, events, search indexes, analytics datasets, and vector representations MUST obey the same tenant and retention constraints as their source data.
- **DR-018:** Backup restoration MUST preserve referential integrity, tenant boundaries, audit evidence, and encryption/key dependencies.
- **DR-019:** Data import MUST validate identity, scope, units, referential integrity, duplicates, and reconciliation totals before commitment.
- **DR-020:** Data export MUST be authorized at request and download time, expire, and be auditable.

## 5. Quality requirements

### 5.1 Performance and capacity

The following values are initial verification targets, not claims about measured implementation. Phase 15 will convert confirmed business volume into deployment capacity.

- **NFR-PERF-001:** The platform MUST be load-tested with at least 40 active branches in one tenant and MUST support horizontal capacity growth without changing business contracts.
- **NFR-PERF-002:** Under the agreed normal load profile, ordinary cached or indexed reads SHOULD complete within 500 ms at the 95th percentile, measured at the API boundary excluding client network time.
- **NFR-PERF-003:** Ordinary transactional writes SHOULD complete within 750 ms at the 95th percentile when no external provider is on the critical path.
- **NFR-PERF-004:** A committed inventory update SHOULD reach connected authorized clients within 2 seconds at the 95th percentile under normal load.
- **NFR-PERF-005:** Exact barcode or QR lookup SHOULD complete within 300 ms at the 95th percentile under normal load.
- **NFR-PERF-006:** Interactive search SHOULD complete within 1.5 seconds at the 95th percentile for the approved dataset size.
- **NFR-PERF-007:** Dashboard initial rendering SHOULD show a useful authenticated shell within 2.5 seconds and primary data within 5 seconds on the supported network profile.
- **NFR-PERF-008:** Collection and export limits MUST prevent a single tenant or user from exhausting shared database, queue, memory, or network resources.
- **NFR-PERF-009:** Capacity tests MUST include peak sales, purchase receiving, transfers, report generation, forecast jobs, reconnect storms, and concurrent WebSocket delivery.

The Phase 2 gate requires confirmation or acceptance of working load assumptions for users, products, movements, transactions, WebSocket connections, report volume, and AI jobs.

### 5.2 Availability, continuity, and recovery

- **NFR-REL-001:** The transactional platform SHOULD target 99.9% monthly availability excluding approved maintenance until a stricter business SLO is approved.
- **NFR-REL-002:** Critical health signals MUST distinguish process liveness, service readiness, and dependency degradation.
- **NFR-REL-003:** Failure of email, notification, report, search, or AI providers MUST NOT corrupt committed operational transactions.
- **NFR-REL-004:** Retryable external and background operations MUST use bounded retries, backoff, idempotency, and dead-letter or equivalent failure handling.
- **NFR-REL-005:** The working recovery point objective is no more than 5 minutes for committed operational data; the working recovery time objective is no more than 60 minutes. Phase 15 MUST validate cost and feasibility.
- **NFR-REL-006:** Backups MUST be automated, encrypted, monitored, retained according to policy, and restored in scheduled recovery tests.
- **NFR-REL-007:** The application MUST degrade explicitly: unavailable derived capabilities show status and freshness while safe core operations remain available where dependencies permit.
- **NFR-REL-008:** No success response may be returned for an operation whose authoritative transaction did not commit.

### 5.3 Security and privacy

- **NFR-SEC-001:** The system MUST follow least privilege, zero-trust verification, secure defaults, and defense in depth.
- **NFR-SEC-002:** All production traffic MUST use approved modern TLS; plaintext external service access MUST be rejected.
- **NFR-SEC-003:** Secrets MUST be supplied through an approved secrets-management mechanism, rotated, scoped, and excluded from source control, images, logs, and error responses.
- **NFR-SEC-004:** Cookie-authenticated state changes MUST have effective CSRF protection; cross-origin access MUST use an explicit allowlist and credential policy.
- **NFR-SEC-005:** Untrusted output MUST be contextually encoded and governed by a restrictive Content Security Policy.
- **NFR-SEC-006:** Database access MUST use parameterized operations and least-privilege identities; user-controlled SQL fragments MUST be prohibited.
- **NFR-SEC-007:** APIs and authentication flows MUST apply user, IP/device, tenant, and operation-appropriate rate limits.
- **NFR-SEC-008:** Security headers MUST cover transport, content type, framing, referrer, browser capabilities, and cache behavior appropriate to each response.
- **NFR-SEC-009:** Sensitive responses MUST prevent shared or unintended caching.
- **NFR-SEC-010:** The platform MUST maintain threat models and tests covering applicable OWASP Top 10 classes and its WebSocket, queue, supply-chain, and AI-specific risks.
- **NFR-SEC-011:** Dependency and container scanning, static analysis, secret detection, dynamic security tests, and provenance checks MUST gate production delivery according to severity policy.
- **NFR-SEC-012:** Critical security events MUST be detectable and alertable with investigation-ready evidence.
- **NFR-SEC-013:** Personal and commercially sensitive data MUST be minimized by purpose and retained only for an approved period.
- **NFR-SEC-014:** Support and platform operators MUST not receive standing tenant-data access; exceptional access MUST be time-bound, approved, and audited.
- **NFR-SEC-015:** Production data MUST NOT be copied into development or test without approved de-identification and authorization.
- **NFR-SEC-016:** Security-sensitive comparisons and token operations MUST use appropriate constant-time or library-provided protections.

### 5.4 Accessibility and user experience

- **NFR-UX-001:** First-party web interfaces MUST target WCAG 2.2 AA conformance.
- **NFR-UX-002:** Core workflows MUST be keyboard operable with visible focus, correct semantics, understandable labels, and screen-reader-compatible status updates.
- **NFR-UX-003:** Color MUST NOT be the sole indicator of stock, risk, status, error, or approval state.
- **NFR-UX-004:** Dark and light themes MUST preserve contrast, focus visibility, chart distinction, and print/export legibility.
- **NFR-UX-005:** Responsive layouts MUST support approved desktop, tablet, and scanner-equipped branch device profiles.
- **NFR-UX-006:** Destructive or high-impact actions MUST clearly identify consequences and require appropriate confirmation or approval.
- **NFR-UX-007:** Errors MUST preserve safe user input where possible and provide recovery guidance without exposing internal details.
- **NFR-UX-008:** Live updates MUST not unexpectedly move focus, reset in-progress forms, or silently overwrite user edits.

### 5.5 Observability and supportability

- **NFR-OBS-001:** Services MUST emit structured logs, metrics, and traces with correlation across API, database, queue, external provider, WebSocket, and AI operations.
- **NFR-OBS-002:** Telemetry MUST include tenant-safe identifiers but MUST exclude secrets and unnecessary sensitive content.
- **NFR-OBS-003:** Dashboards and alerts MUST cover availability, latency, errors, saturation, queue depth/age, event lag, WebSocket connections, database health, job outcomes, provider health, backup status, and AI quality/drift.
- **NFR-OBS-004:** Business observability MUST cover stock-movement failures, reconciliation variances, stale dashboards, failed approvals, report failures, and notification failures.
- **NFR-OBS-005:** Alerts MUST be actionable, severity-classified, deduplicated, and linked to an owner and runbook.
- **NFR-OBS-006:** Correlation identifiers MUST be returned safely to clients for support without exposing internal topology.

### 5.6 Maintainability and delivery quality

- **NFR-MNT-001:** Module boundaries MUST be explicit, testable, and protected from uncontrolled cross-module persistence access.
- **NFR-MNT-002:** Business rules MUST be testable independently from web and infrastructure concerns.
- **NFR-MNT-003:** Public APIs, event schemas, migrations, and AI contracts MUST be versioned and compatibility-tested.
- **NFR-MNT-004:** Configuration MUST be validated at startup and fail safely when mandatory production settings are absent.
- **NFR-MNT-005:** The system MUST have automated unit, integration, API contract, migration, security, end-to-end, and load tests proportionate to risk.
- **NFR-MNT-006:** Inventory, authorization, money, tenancy, and audit invariants MUST have both positive and adversarial test coverage.
- **NFR-MNT-007:** CI/CD MUST prevent deployment when required tests, security gates, migrations, or artifact verification fail.
- **NFR-MNT-008:** Deployments and schema changes MUST support a documented rollback or forward-recovery strategy.
- **NFR-MNT-009:** Generated API documentation, architecture decisions, runbooks, and operational procedures MUST remain version-controlled with the implementation.
- **NFR-MNT-010:** Placeholder APIs, disconnected UI pages, fabricated production dashboards, and relations without migrations are prohibited from being marked complete.

## 6. Background processing requirements

- **BG-001:** Email, notifications, long reports, scheduled forecasts, retraining or evaluation, and other non-interactive work MUST execute through controlled background jobs where appropriate.
- **BG-002:** Jobs MUST declare tenant, job type, initiator, authorization context or service authority, idempotency identity, attempts, timestamps, and status.
- **BG-003:** Workers MUST execute with the minimum permissions needed for their job type.
- **BG-004:** A queued job MUST not be treated as authorization that never expires; sensitive execution MUST revalidate relevant state or use a narrowly scoped immutable authorization decision.
- **BG-005:** Job payloads MUST contain identifiers or minimal data rather than unnecessary sensitive record copies.
- **BG-006:** Job cancellation, retry, timeout, partial failure, and poison-message behavior MUST be defined.
- **BG-007:** Queue partitioning, quotas, and scheduling MUST prevent one tenant or expensive AI/report workload from starving critical operational notifications.

## 7. Environment and operational requirements

- **OPS-001:** Development, test, staging, and production MUST be logically separated with distinct secrets, data, provider credentials, and access controls.
- **OPS-002:** Local development MUST be reproducible with Docker and Docker Compose for supported services.
- **OPS-003:** Production workloads MUST use immutable versioned container images and non-root execution where supported.
- **OPS-004:** NGINX or the approved ingress layer MUST enforce request limits, timeouts, TLS policy, and WebSocket forwarding safely.
- **OPS-005:** GitHub Actions MUST provide controlled CI/CD with reviewed protected-environment promotion.
- **OPS-006:** Production configuration MUST be externalized, validated, auditable, and free of development defaults.
- **OPS-007:** Database migrations MUST be applied through a controlled deployment process with compatibility checks and exclusive-operation safeguards.
- **OPS-008:** Operational access MUST use named identities, least privilege, strong authentication, and audit trails.
- **OPS-009:** Incident response, backup restoration, tenant data incident, credential rotation, provider outage, and rollback MUST have tested runbooks.

## 8. Acceptance and verification model

No module or phase is complete based only on code presence. Verification MUST include:

1. Requirement-to-design traceability.
2. Requirement-to-test traceability for mandatory behavior.
3. Database constraints and migrations for all persistent relations.
4. Working backend behavior against PostgreSQL.
5. Working frontend workflows against documented APIs.
6. Authorization tests across tenant, branch, role, permission, and resource boundaries.
7. Live-update tests including disconnect, gap recovery, duplicate delivery, and permission revocation.
8. Audit evidence for sensitive success and failure paths.
9. Accessibility checks for core workflows.
10. Load and failure testing against the approved workload profile.
11. AI evaluation, safety, privacy, fallback, and monitoring evidence for each released use case.
12. Deployment, health, observability, backup, and restore validation.

## 9. Traceability to the product brief

| Brief area | Requirement groups |
| --- | --- |
| User hierarchy | FR-ORG, FR-AUTHZ, FR-EMP, FR-REP |
| Authentication | FR-AUTHN, FR-AUTHZ, NFR-SEC |
| PostgreSQL database | DR, FR-INV, NFR-MNT |
| Backend modules | FR-ORG through FR-SET, FR-API |
| Real-time updates | FR-RT, FR-REP, NFR-PERF, NFR-OBS |
| AI modules | FR-AI, BG, DR, NFR-SEC, NFR-OBS |
| Frontend | FR-REP, FR-API, NFR-UX, NFR-MNT |
| REST/OpenAPI | FR-API |
| Security | FR-AUTHN, FR-AUTHZ, FR-AUD, NFR-SEC |
| Background services | BG, NFR-REL, NFR-OBS |
| DevOps | OPS, NFR-REL, NFR-OBS, NFR-MNT |
| Testing | Section 8 and NFR-MNT |

## 10. Open inputs and working assumptions

Architecture can proceed using the working values below, but Phase 15 capacity and production launch require measured confirmation.

| Input | Working assumption | Impact if materially different |
| --- | --- | --- |
| Tenant count | Architecture supports multiple tenants; initial rollout may begin with one | Isolation, onboarding, operations, and capacity |
| Branches per tenant | 40 required; verify against a design envelope of 100 | Partitioning, dashboards, WebSocket fan-out |
| Active users per branch | 25 typical, 100 peak validation | Session, API, and connection capacity |
| Product catalog | 100,000 products per tenant validation target | Indexes, search, cache, imports |
| Stock movements | 10 million retained movements per tenant validation target | Partitioning, reports, archival, backup |
| Peak transaction rate | Validate sustained 100 and burst 300 inventory-affecting writes/second platform-wide | Database and event capacity |
| Live connections | Validate at least 5,000 concurrent WebSocket connections platform-wide | Gateway and fan-out capacity |
| Initial jurisdiction | India and INR are assumed from workspace context only; product owner must confirm | Tax, formatting, privacy, deployment region |
| Retention | Operational history 7 years; security logs at least 1 year as a working assumption | Storage, privacy, legal hold, cost |
| Availability | 99.9% monthly for transactional services | Deployment topology and cost |
| Recovery | RPO 5 minutes; RTO 60 minutes | Backup and disaster-recovery topology |
| Supported UI | Modern evergreen desktop/tablet browsers; exact matrix pending | Testing and frontend compatibility |
| External providers | No provider selected yet | Authentication, payment, messaging, AI, and regional compliance |

The jurisdiction inference is not an approved product fact. Phase 3 may remain provider- and region-neutral until it is confirmed.

## 11. Phase 2 acceptance gate

Phase 2 is approved when the product owner:

- Confirms that the functional groups cover every required module and user workflow;
- Accepts the security, real-time, audit, accessibility, AI-governance, and operational requirements;
- Accepts the performance and reliability targets as working architecture inputs or supplies replacements;
- Corrects the initial jurisdiction, currency, scale, retention, availability, RPO, and RTO assumptions where necessary;
- Confirms that all requested AI features remain in scope but are subject to per-use-case readiness and quality gates; and
- Explicitly authorizes Phase 3: Software Architecture.

Until that approval, Phase 3 will not be created and implementation will not begin.
