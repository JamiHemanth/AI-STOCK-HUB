# Phase 1: Business Analysis

| Field | Value |
| --- | --- |
| Product | StockHub AI |
| Document status | Conditionally approved for progression — recommended options adopted as working decisions |
| Phase gate | Progression authorized by product-owner instruction on 2026-07-22; decisions remain change-controlled |
| Source | Product brief and project README |
| Last updated | 2026-07-22 |

## 1. Executive summary

StockHub AI will be a centralized inventory and operations platform for organizations with 40 or more branches. It will replace fragmented inventory records, delayed reporting, and manually coordinated workflows with controlled business processes and a near-real-time operational view.

The platform will serve three initial user groups: company executives, branch managers, and branch staff. It will connect product, warehouse, inventory, procurement, sales, return, transfer, workforce, notification, reporting, and analytics activities. A separate AI intelligence capability will turn authorized operational data into forecasts, risk signals, recommendations, and executive explanations.

The business value is expected to come from better stock accuracy, fewer stockouts and overstocks, faster branch coordination, stronger accountability, quicker management decisions, and earlier detection of operational risks. AI is an advisory capability; accountability for consequential business decisions remains with authorized people.

This phase defines what the business needs and why. It does not select the detailed architecture, database schema, API contracts, or implementation structure assigned to later phases.

## 2. Business problem

Multi-branch inventory operations commonly suffer from several related problems:

- Stock information is delayed, inconsistent, or fragmented across branches and warehouses.
- Managers cannot confidently determine available, reserved, damaged, in-transit, or expiring stock.
- Purchases, receipts, transfers, returns, and adjustments lack a consistent approval and audit process.
- Executives receive historical reports too late to intervene effectively.
- Staff repeat manual work and cannot reliably trace why a stock balance changed.
- Branch performance is difficult to compare because KPI definitions and source data vary.
- Demand and replenishment decisions depend too heavily on intuition.
- Suspicious sales, inventory shrinkage, or abnormal activity may remain undetected.
- Access is often broader than job responsibilities require, increasing privacy and fraud risk.

StockHub AI addresses these issues through a shared operational model, branch-scoped access, immutable movement history, explicit approvals, live authorized updates, standardized reporting, and governed analytics.

## 3. Product vision

Create the trusted operating system for multi-branch inventory businesses: every authorized person sees the right operational truth at the right time, every material action is traceable, and every recommendation is grounded in controlled business data.

### 3.1 Business objectives

1. Maintain one authoritative view of inventory across branches, warehouses, and locations.
2. Reduce avoidable stockouts, excess stock, expiry, damage, and inventory shrinkage.
3. Shorten the time required to purchase, receive, transfer, sell, and return products.
4. Give executives and managers current, comparable, drillable performance information.
5. Enforce separation of duties and least-privilege access across operational workflows.
6. Make every inventory-affecting action attributable, reviewable, and reversible through a compensating business action.
7. Improve planning with measurable forecasts and explainable recommendations.
8. Support growth beyond the initial 40 branches without changing the product's operating model.

### 3.2 Proposed success measures

The following are proposed product outcomes. Baselines and final targets must be confirmed with business owners before they become contractual requirements.

| Outcome | Proposed measure | Initial target for confirmation |
| --- | --- | --- |
| Inventory trust | Cycle-count accuracy by branch and product | At least 99.5% |
| Operational visibility | Time from committed stock movement to authorized dashboard visibility | 95% within 2 seconds |
| Availability | Reduction in avoidable stockout events | 20% from an agreed baseline within 12 months |
| Working capital | Reduction in excess or slow-moving stock value | 10% from an agreed baseline within 12 months |
| Expiry control | Reduction in written-off expired stock | 20% from an agreed baseline within 12 months |
| Process speed | Median purchase, receiving, and transfer cycle times | Measurable downward trend by quarter |
| Auditability | Inventory movements with actor, reason, source, and timestamp | 100% |
| Adoption | Active branch usage and completion of core workflows in StockHub | 100% of onboarded branches |
| Forecast quality | Error against a documented naive baseline | Model must outperform baseline before operational use |
| Recommendation quality | Accepted recommendations with beneficial measured outcomes | Tracked by use case and model version |

Targets must be segmented where product velocity differs materially—for example fast-moving versus intermittent-demand items. A single aggregate AI score must not hide poor performance in important segments.

## 4. Stakeholders and users

| Stakeholder | Primary needs | Business authority or concern |
| --- | --- | --- |
| Product owner / company sponsor | Scope, priorities, value realization, budget, and risk acceptance | Approves phase gates and product decisions |
| CEO / Super Admin | Company-wide revenue, profit, risk, comparison, and configuration | Company-wide visibility and executive actions |
| Branch Manager | Accurate branch operations, staff oversight, approvals, and local performance | Assigned branch only unless separately authorized |
| Staff member | Fast, clear sales, receiving, scanning, adjustment, damage, and task workflows | Only assigned duties and permitted resources |
| Procurement team | Supplier, purchase, cost, delivery, and reorder workflows | Purchase creation and controlled approvals |
| Warehouse team | Receiving, put-away, picking, counting, transfer, and location accuracy | Warehouse and location operations |
| Finance / audit | Trusted financial definitions, reconciliation, evidence, and retention | Read access and controlled exports; accounting ownership to be decided |
| HR / legal | Fair and lawful employee analytics and retention | Governance of employee data and scoring |
| Security / compliance | Identity, access, audit, incident, privacy, and third-party risk | Security policy and exception approval |
| Platform operations | Availability, observability, recovery, capacity, and supportability | Production operation and incident response |
| Data / AI team | Data quality, model evaluation, monitoring, and responsible use | Model lifecycle; no direct operational authority |
| Suppliers and integration partners | Accurate orders, status exchange, and stable interfaces | External access only if explicitly added and scoped |

## 5. Business capability map

### 5.1 Organization and workforce

- Company configuration
- Branch, warehouse, and storage-location management
- Employee identity, branch assignment, status, and responsibilities
- Roles, permissions, approvals, and separation of duties
- Assigned tasks and staff activity evidence

### 5.2 Product and supplier management

- Products, variants, units, categories, barcodes, and QR identifiers
- Supplier profiles, supplied products, lead times, and performance history
- Product status, reorder policy, shelf-life attributes, and search

### 5.3 Inventory control

- On-hand, available, reserved, damaged, quarantined, and in-transit quantities
- Immutable movements with business source, actor, location, quantity, and reason
- Receiving, put-away, picking, adjustments, counts, damage, and expiry handling
- Branch and warehouse transfers with dispatch and receipt reconciliation
- Thresholds, reorder proposals, and inventory-health views

### 5.4 Commercial operations

- Purchase requests, purchase orders, approvals, receipts, and supplier returns
- Sales creation, line items, fulfillment, returns, and stock effects
- Revenue, cost, margin, discount, tax, and payment status subject to Decision D-002

### 5.5 Oversight and intelligence

- Operational notifications and escalations
- Standard and configurable reports with controlled exports
- Executive and branch dashboards
- Branch, warehouse, supplier, product, and employee performance analysis
- Forecasting, optimization, recommendations, anomaly detection, and business copilot
- Audit review, session review, and security monitoring

## 6. In-scope business workflows

### 6.1 Product onboarding

An authorized user creates or updates a product, assigns identifiers and category information, configures supplier and inventory attributes, and makes it available to permitted branches. Duplicate identifiers and invalid units must be prevented. Material changes remain auditable.

### 6.2 Purchase to receipt

A permitted user raises a purchase request or order. Required approvals are determined from business policy. On delivery, staff record actual quantities, discrepancies, damaged or quarantined items, lots and expiry data where relevant, and storage placement. Only accepted quantities become available inventory.

### 6.3 Sale to stock deduction

Staff identify items by search, barcode, or QR code, create a sale, apply only permitted price or discount changes, and complete the transaction. Stock is reduced exactly once when the defined completion event occurs. Cancellation and return use explicit compensating flows rather than deleting history.

### 6.4 Inter-location and inter-branch transfer

A transfer is requested, approved where required, picked, dispatched, placed in transit, received, and reconciled. The source, transit, and destination states remain distinguishable. Short shipment, over shipment, rejection, loss, and damage require reasoned exception workflows.

### 6.5 Return and damage handling

Returns reference the originating sale or purchase when available. Staff classify condition and reason. Business rules decide whether returned stock becomes available, quarantined, damaged, returned to supplier, or written off. Evidence may be required for sensitive adjustments.

### 6.6 Stock count and correction

Authorized staff conduct scheduled or ad hoc counts. Variances are reviewed according to thresholds. Approved corrections create auditable adjustment movements linked to the count; historical movements are never edited to conceal the variance.

### 6.7 Real-time operational awareness

After a business transaction is committed, every connected and authorized view receives a scoped update. Users who reconnect or miss an update recover from authoritative current data. Notifications and reports show their effective time and data freshness.

### 6.8 Intelligence to action

Approved operational data is prepared for analysis. Models generate forecasts, scores, anomalies, or recommendations with version and evidence. Authorized users review the output. Any accepted recommendation enters a normal controlled workflow; the AI service cannot write directly to operational records.

## 7. Initial business rules

These rules follow directly from the brief or are necessary to preserve its intent. Detailed rules and exceptions will be specified in later phases.

1. A branch manager can operate only within explicitly assigned branches.
2. A staff member can perform only actions allowed by both role and fine-grained permission.
3. Company-wide information is restricted to explicitly authorized executive or oversight roles.
4. Every inventory change must create an immutable stock movement with actor, time, reason, source document, and before/after context sufficient for audit.
5. Corrections use compensating movements; committed inventory history is not silently rewritten or deleted.
6. A transaction that changes stock, its audit evidence, and its publication intent succeeds or fails as one business operation.
7. Approval limits and separation-of-duty rules apply to sensitive purchases, transfers, discounts, write-offs, refunds, and manual adjustments.
8. Users cannot approve their own action when policy requires independent approval.
9. Quantity units and conversions must be explicit; incompatible units cannot be combined.
10. Available stock cannot include damaged, quarantined, expired, reserved, or in-transit quantities.
11. Negative stock is prohibited by default. Any exception requires a separately approved policy and audit treatment.
12. Repeated submission of the same business command must not create duplicate stock or financial effects.
13. Reports and dashboards use common KPI definitions and disclose time range, currency, timezone, and freshness.
14. Employee performance output cannot be the sole basis for an adverse employment action.
15. AI output is advisory, traceable to a model or prompt version, and subject to authorization.
16. The language model receives only filtered, structured information supplied by authorized application services and never receives database credentials or direct database access.
17. Access changes, authentication events, approvals, exports, and sensitive record access are auditable according to retention policy.

## 8. Scope boundaries

### 8.1 Included in the product vision

- The modules and AI capabilities explicitly listed in the approved project brief
- Web experiences for CEO, branch manager, and staff roles
- Centralized, branch-aware operations for 40+ concurrent branches
- Real-time inventory-related dashboard updates
- Operational reports, alerts, tasks, approvals, and audit history
- APIs needed by first-party web clients and approved integrations
- Production deployment, monitoring, backup, recovery, and testing capabilities

### 8.2 Not currently approved as product scope

The following would be new features and require an options-first product decision before inclusion:

- Native mobile applications
- Full offline transaction processing and later conflict reconciliation
- Payroll, recruitment, attendance, or broader HR management
- General ledger, accounts payable/receivable, or statutory accounting
- E-commerce storefront, marketplace, or customer loyalty program
- Delivery fleet and route management
- Customer relationship management beyond data needed for sales and returns
- Supplier self-service portal or customer self-service portal
- Custom hardware procurement or device-management services
- Autonomous AI actions that bypass human review or normal permissions

### 8.3 Explicit non-goals

- Direct database access by an LLM or external analytics provider
- Destructive editing of committed stock-movement history
- Client-side-only authorization
- Production decisions based on an unevaluated AI model
- Claiming financial, legal, or employment conclusions from AI output without accountable human review

## 9. AI capability rollout

All AI features in the brief remain in the product vision, but they cannot become reliable at the same time because they depend on sufficient clean historical data and validated definitions.

| Wave | Capabilities | Entry condition |
| --- | --- | --- |
| Foundation | KPI definitions, inventory health, warehouse efficiency, branch analysis, controlled executive summaries | Trusted operational data, access filtering, and reporting definitions |
| Predictive | Demand and inventory forecasts, sales trends, expiry prediction, reorder and inventory optimization | Sufficient historical coverage and a forecast baseline |
| Detection | Anomaly, fraud, and business-risk signals | Labeled incidents or reviewed anomaly feedback and agreed response process |
| Recommendation | Product and supplier recommendations | Quality, availability, cost, lead-time, and acceptance outcome data |
| Copilot | Natural-language questions and executive synthesis over authorized structured data | Stable semantic layer, prompt-injection controls, evaluation suite, and source attribution |
| Advanced optimization | Cross-branch optimization and scenario planning | Proven earlier models, constraint definitions, and human approval workflow |

Release order is based on readiness and risk, not novelty. The implementation plan will still cover every approved feature.

## 10. Reporting and KPI glossary candidates

Final formulas belong in the system-requirements and data-design phases. The business must nominate an owner and approve the meaning of at least:

- Gross and net revenue
- Cost of goods sold and gross profit
- On-hand, available, reserved, quarantined, damaged, expired, and in-transit stock
- Inventory valuation and aging
- Stockout, overstock, dead-stock, and slow-moving status
- Inventory turnover and days of inventory
- Shrinkage and adjustment rate
- Purchase lead time and supplier fulfillment rate
- Transfer cycle time and reconciliation variance
- Return and damage rates
- Branch contribution and comparable branch performance
- Employee productivity, quality, error, and policy-compliance measures
- Forecast error, bias, confidence, and recommendation acceptance

Employee and branch comparisons must include appropriate context such as role, branch size, operating hours, product mix, and data completeness.

## 11. Assumptions and constraints

### 11.1 Confirmed constraints

- PostgreSQL is the only operational relational database.
- The backend uses Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic v2, and Alembic.
- The frontend uses Next.js, React, TypeScript, Tailwind CSS, React Query, Zustand, and Framer Motion.
- Redis and Celery provide approved background-processing capabilities.
- WebSockets provide live client updates.
- The product must support at least 40 branches operating simultaneously.
- Security must align with zero-trust principles, least privilege, and OWASP Top 10 protections.
- Implementation begins only after the 17 design phases and architecture approval.

### 11.2 Working assumptions requiring validation

- Each product belongs to one company catalog but can have branch-specific availability and policy.
- Warehouses and storage locations belong to a branch unless a central warehouse is explicitly modeled.
- Users may require access to more than one branch, but access is explicit rather than inherited informally.
- Internet connectivity is normally available at each branch.
- English is the first interface language; localization is not yet specified.
- AI features can begin in shadow or advisory mode while their quality is established.
- External accounting, payment, identity, messaging, and hardware integrations are not yet selected.

## 12. Key business risks and responses

| Risk | Impact | Initial response |
| --- | --- | --- |
| Unclear tenant boundary | Data exposure and expensive redesign | Resolve Decision D-001 before Phase 2 |
| Inconsistent stock-opening data | Users lose trust in the platform | Define cleansing, migration, reconciliation, and sign-off process |
| Undefined KPI and profit formulas | Conflicting executive reports | Assign finance owners and approve a KPI dictionary |
| Overly broad staff permissions | Fraud, privacy, and operational risk | Define a permission matrix and separation-of-duty policy |
| Unreliable branch connectivity | Interrupted sales and receiving | Resolve Decision D-004 and define degraded-mode policy |
| AI introduced before data is ready | Misleading recommendations | Use readiness gates, baselines, shadow mode, and human review |
| Employee scoring creates unfair outcomes | Legal, ethical, and employee-relations harm | Resolve Decision D-005; require transparency and contestability |
| Scope attempts to replace ERP, POS, HR, and CRM at once | Cost, delay, and low quality | Enforce boundaries and options-first change control |
| Real-time expectations applied to batch analytics | Misleading freshness claims | Distinguish transactional events from derived-data refresh |
| Branch adoption varies | Incomplete data and unreliable analytics | Provide onboarding, workflow ownership, and adoption measures |

## 13. Product prioritization

This prioritization controls sequence, not the final inclusion of features already required by the brief.

### Must establish first

- Organization, branch, warehouse, location, user, role, and permission foundations
- Product, category, supplier, and product-identifier foundations
- Inventory ledger, balances, receiving, sales effects, transfers, returns, damage, and counts
- Authentication, authorization, audit, notification, and approval foundations
- Connected dashboards, reporting definitions, and real-time inventory updates
- Production operations, testing, backup, recovery, and observability foundations

### Should follow the trusted transaction foundation

- Procurement optimization and supplier performance
- Advanced reports, executive comparison, exports, and scheduled reports
- Forecasting, reorder recommendations, health scores, and trend prediction
- Detection, recommendation, and copilot capabilities as data-readiness gates are met

### Could be proposed later through change control

- Native mobile clients
- Full offline-first operations
- External supplier/customer portals
- Broader ERP, HR, CRM, and e-commerce capabilities

## 14. Decisions requiring product-owner selection

Recommendations below are proposals, not silent scope additions. Reply with the option code for each decision—for example, `D-001 A`.

### D-001 — Customer and tenant model

- **A — Multi-company SaaS (recommended):** One platform can serve multiple independent companies; every company contains branches, and data isolation is enforced throughout. This best matches the word “SaaS” and supports future commercial growth, but adds design and security work from the beginning.
- **B — Single-company, multi-branch platform:** Build for one enterprise and its branches. This is simpler and faster, but conversion to multi-company SaaS later would be a major redesign.
- **C — Dedicated deployment per company:** Use the same product with a separate application and database deployment for each customer. Isolation is strongest, while infrastructure cost and operational overhead are much higher.

### D-002 — Sales and payment boundary

- **A — Operational POS with external payment handling (recommended):** StockHub creates sales, discounts, taxes, receipts, returns, and payment status, while approved providers handle sensitive payment data. This supports the required “sell products” workflow without making StockHub a card-data platform.
- **B — Full payment platform:** StockHub directly owns till, settlement, tender, reconciliation, and deeper payment processing. This provides maximum control but greatly expands compliance, finance, and integration scope.
- **C — Sales import only:** An external POS owns transactions and sends completed sales to StockHub. This reduces scope but weakens the required first-party staff sales experience and real-time control.

### D-003 — Inventory valuation policy

- **A — Moving weighted-average valuation (recommended):** Commonly understandable for centralized inventory, efficient to calculate, and suitable for operational gross-margin reporting. Physical picking can still use FIFO or FEFO rules.
- **B — FIFO valuation:** Values issues from the oldest cost layers. It preserves cost layers but adds complexity to returns, transfers, corrections, and backdated transactions.
- **C — Company-configurable valuation:** Support weighted average and FIFO per company from the first release. This is flexible but materially increases design, testing, reconciliation, and reporting complexity.

### D-004 — Branch connectivity and offline behavior

- **A — Online-first with safe retries and limited read cache (recommended):** Transactions require service confirmation; the UI preserves unsent form input and safely retries, while selected recently viewed data may remain readable. This protects consistency without claiming full offline operation.
- **B — Full offline transaction mode:** Sales, receipts, and counts can commit locally and synchronize later. This improves outage continuity but introduces complex conflict, oversell, identity, device-security, and reconciliation rules.
- **C — Strictly online:** No cached operational data and no transaction queue. This is simplest but creates the greatest business disruption during connectivity problems.

### D-005 — Employee performance intelligence

- **A — Explainable decision support with human review (recommended):** Provide contextual metrics and a transparent score to authorized managers, allow correction or challenge, and prohibit automated employment decisions. This preserves the requested feature with safer governance.
- **B — Executive and manager ranking:** Rank individual employees across branches. This is simpler to consume but is more likely to be misleading, unfair, or legally sensitive without extensive normalization.
- **C — Team-level intelligence initially:** Deliver branch and team analysis first, enabling individual scoring only after HR/legal policy and sufficient evidence are approved. This is safest but delays part of the requested AI scope.

### D-006 — Currency and tax launch scope

- **A — One operating country and base currency at launch (recommended):** Store currency and tax configuration correctly but validate the first release against one jurisdiction. This limits regulatory risk while preserving a path to expansion.
- **B — Multi-currency and multi-jurisdiction from launch:** Support branch currencies, exchange rates, multiple tax regimes, and consolidated reporting immediately. This is appropriate only if the initial rollout truly spans jurisdictions.
- **C — External financial authority:** StockHub records operational amounts while an accounting or ERP platform owns tax, currency conversion, and official profit. This reduces financial scope but requires a named integration.

## 15. Information required during Phase 2

### 15.1 Working decision record

The product owner's instruction to proceed with the complete architecture is treated as authorization to continue using the recommended defaults. These decisions are now the working baseline unless the product owner explicitly changes a code:

| Decision | Selected option | Working outcome |
| --- | --- | --- |
| D-001 | A | Multi-company SaaS with branches inside each tenant company |
| D-002 | A | Operational POS with external handling of sensitive payment data |
| D-003 | A | Moving weighted-average valuation; physical picking policy remains separately configurable |
| D-004 | A | Online-first transactions with safe retries and a limited read cache |
| D-005 | A | Explainable employee decision support with human review and contestability |
| D-006 | A | One operating country and base currency at initial launch, with an extensible data model |

Changing one of these decisions later requires an impact review across all approved phase artifacts.

After the decisions above are approved, System Requirements will need business-provided or explicitly assumed values for:

- Initial number of companies, branches, warehouses, users, products, suppliers, and daily transactions
- Peak concurrent users and scanners per branch
- Countries, currencies, tax regimes, timezones, languages, and data-residency constraints
- Business hours, planned maintenance windows, availability expectations, RTO, and RPO
- Purchase, transfer, return, adjustment, discount, refund, and write-off approval thresholds
- Lot, serial number, batch, manufacturing-date, and expiry requirements by product type
- Supported barcode/QR formats and branch device types
- Existing data sources and migration quality
- Required email, SMS, push, payment, accounting, identity, and reporting integrations
- Data retention and deletion policies, audit obligations, and applicable regulations
- Historical data available for each AI use case and who will validate model output

Unknown values will be recorded as explicit assumptions with validation owners; they will not be silently invented.

## 16. Phase 1 acceptance gate

Phase 1 is approved when the product owner:

- Confirms the product vision, users, scope boundaries, and core workflows;
- Selects one option for Decisions D-001 through D-006;
- Accepts the proposed business rules or lists required changes;
- Confirms that AI features may be delivered in readiness-based waves while remaining in the overall scope;
- Accepts the proposed success measures as provisional, pending baseline data; and
- Explicitly authorizes the start of Phase 2: System Requirements.

Until that approval, this document remains a proposal and no later phase or implementation work begins.
