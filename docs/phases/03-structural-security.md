# Structural Security Implementation

| Attribute | Value |
| --- | --- |
| Status | Implemented |
| Migration | `0005_structural_security` |
| Scope | Effective access assignments, branch-scoped authorization, governance codes, branch product policy, structured audit context |
| Legacy compatibility | `access_user_roles` and `identity_user_branches` retained temporarily as migration sources |

## 1. Security invariant

Authorization decisions retain the scope in which a permission was granted:

```text
actor + tenant + assignment + role + permission + branch = authorization scope
```

A permission granted to a user in one branch does not become available in another assigned branch. A null assignment branch represents company scope. Missing, expired, inactive, revoked, cross-tenant, or deleted-role context is denied.

## 2. Effective-dated assignments

`access_assignments` is the authorization authority and records:

- tenant, user, role, and optional branch;
- manager and primary-assignment context;
- active, inactive, or revoked status;
- `valid_from` and `valid_until`;
- assignment actor and timestamps.

Migration `0005_structural_security` backfills one active assignment for every legacy role assignment. Legacy tables remain during the compatibility period but are no longer read to authorize HTTP or WebSocket access.

Employee transfers close old effective assignments and create new records. They do not rewrite assignment history.

## 3. Request authorization

Authentication creates a principal containing immutable permission scopes. Permission dependencies narrow the principal to only branches where the requested permission is effective.

Example:

```text
Bengaluru -> branch_manager -> employees.manage
Hyderabad -> cashier -> sales.create
```

An `employees.manage` request receives Bengaluru scope only. The independent Hyderabad assignment cannot inherit that permission.

Company-scoped permissions explicitly authorize every branch for that permission. The global `branches.all` permission is not inferred from an unrelated branch role.

## 4. Real-time authorization

WebSocket authorization uses the same effective assignment source. Branch events are delivered only when the socket has an active assignment for that branch. Events can additionally declare `required_permission`, which is checked in the same branch scope.

## 5. Structured operational foundations

Phase 1 adds:

- `catalog_branch_product_policies` for availability, price, reorder, safety-stock, maximum-stock, lead-time, and handling overrides without duplicating company products;
- `governance_reason_codes` for reportable domain reason codes and evidence/approval requirements;
- branch and actor-assignment context on audit events;
- permission, policy version, reason, correlation, and before/after fields on audit events;
- a first-class branch field on outbox events.

Operational services now record structured branch, permission, assignment, and correlation context for inventory adjustments, sales, billing, and employee administration.

## 6. Data migration and rollback

The upgrade is transactional and additive. Existing role assignments are backfilled before authorization starts reading the new table. The migration does not delete legacy access data.

Downgrade removes the additive Phase 1 structures. It should be used only as a controlled development rollback because new effective-dated assignment history would otherwise be discarded.

## 7. Verification

The phase is accepted when:

1. Alembic upgrades from `0004_operations_completion` to `0005_structural_security`.
2. Alembic reports no model/schema drift.
3. Legacy role and backfilled assignment counts match immediately after migration.
4. A role permission in Branch A cannot be used in Branch B.
5. A company-scoped permission works across branches.
6. HTTP and WebSocket paths enforce the same scope.
7. Automated security, reporting, workforce, and real-time tests pass.

The next phase should build controlled approval workflows on these foundations rather than adding direct state-changing endpoints.
