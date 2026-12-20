# Platform Architecture — Part 1: CRUD and Data at Rest

**Date:** December 20, 2026
**Last Updated:** December 20, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/devops/platform-architecture-crud-data-at-rest-review.md)

<!-- BEGIN:ARC_NAV -->
> **Arc:** [Platform Architecture: From CRUD to Workflow of Workflows](../README.md#narrative--technical-arcs) *(Part 1 of 3)* · **Next:** [Platform Architecture — Part 2: Workflows and Data in Motion](platform-architecture-workflows-data-in-motion.md)
<!-- END:ARC_NAV -->

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

As a software platform scales from simple task tracking to enterprise automation, the fundamental journey of data shifts across three distinct architectural stages: **static records** (CRUD), **stateful transitions** (Workflows), and **distributed coordination** (Workflow of Workflows). This three-part arc examines each stage—how data enters the system, how state evolves, how failures are handled, and how users observe progress.

Part 1 focuses on the foundation: **CRUD (Create, Read, Update, Delete)**, where data lives at rest as rows or documents in a primary database and moves only when a client explicitly requests a change—including choosing between hard deletion and soft-delete tombstones when records end. Every mature platform retains a CRUD layer for user-facing entity management; understanding its strengths, operational guardrails, and structural ceiling clarifies exactly when to keep things simple and when to introduce orchestration in [Part 2: Workflows and Data in Motion](platform-architecture-workflows-data-in-motion.md).

## Key Points

* **Static Records at Rest:** Each task is one mutable row or document; nothing moves without an explicit client request.
* **Synchronous, Request-Driven Loop:** Validated HTTP calls read or commit directly within one round trip, returning an outcome or conflict status.
* **In-Place State & Deletion:** `PATCH`, `PUT`, and `DELETE` (hard or soft tombstones) keep reads simple while trading away transition history unless audited.
* **Read Freshness vs. Complexity:** Polling, **SSE**, **GraphQL** subscriptions, and **WebSockets** trade ops overhead for immediacy; reserve **Optimistic UI** for reversible actions.
* **Clear Inflection Point:** Multi-step side effects, human approvals, and transient failures outgrow synchronous timeouts and local rollbacks.

---

## Creation (Ingestion) and the Synchronous Request Lifecycle

In a pure CRUD architecture, ingestion begins when a user submits a form or an external client calls `POST /tasks`. The API validates the payload against a contract—such as the **OpenAPI Specification** (`Apache-2.0`; v3.2 adds native streaming media-type descriptions for `text/event-stream` via `itemSchema`)—generates a unique `task_id`, and assigns an initial state (for example, `status: "OPEN"`).

It then persists the record to a primary datastore: **PostgreSQL** (`PostgreSQL`), **SQLite** (`blessing`\*), **Apache CouchDB** (`Apache-2.0`), or **FerretDB** v2.x (`Apache-2.0`). Released as GA on March 5, 2025, FerretDB v2.x is a MongoDB wire-protocol compatibility layer running exclusively on PostgreSQL with the **DocumentDB** extension (`pg_documentdb`, `MIT`) for native BSON—dropping the legacy SQLite backend used in FerretDB 1.x.

```mermaid
flowchart LR
    subgraph Untrusted["Client Boundary"]
        Client["Client (Web / Mobile / CLI)"]
    end

    subgraph Edge["API Trust Boundary"]
        Gateway["API Gateway<br/>(TLS, AuthN, Rate Limit, Size Caps)"]
        Logic["Validation & Business Logic<br/>(AuthZ / BOLA, Field Allow-List)"]
    end

    subgraph Data["Primary Data Boundary"]
        DB["Primary DB<br/>(PostgreSQL / CouchDB / FerretDB)"]
        Push["Ephemeral Push Layer<br/>(LISTEN/NOTIFY or Valkey Pub/Sub)"]
    end

    subgraph External["Outside HTTP / ACID Round Trip"]
        SideFX["External Side Effects<br/>(Email, Billing, Provisioning)"]
    end

    Client -->|"GET / POST / PATCH / DELETE"| Gateway
    Gateway --> Logic
    Logic -->|"SELECT (Read Path)"| DB
    Logic -->|"Multi-row ACID (PG/SQLite)<br/>Single-doc MVCC (CouchDB)"| DB
    DB -->|"Rows / Committed Doc"| Logic
    DB -.->|"After COMMIT (best-effort)"| Push
    Push -.->|"SSE / WebSockets"| Client
    Logic -->|"201 / 200 OK"| Gateway
    Logic -.->|"404 / 409 / 412 / ROLLBACK"| Gateway
    Gateway --> Client
    Logic -.->|"Dual-write hazard (see Inflection Point)"| SideFX
```

Notice what does *not* happen inside the core CRUD loop: there is no durable execution graph waiting to run, no persistent event broker, and no scheduled retry timer. The database row *is* the entire lifecycle state of the task.

The example below uses **PostgreSQL-specific SQL**. Note that `NOW()` returns `transaction_timestamp()` (the start of the current transaction, not wall-clock `clock_timestamp()`). PostgreSQL 18 adds native `uuidv7()` ([RFC 9562](https://www.rfc-editor.org/rfc/rfc9562.html)) as a time-ordered, B-tree-friendly alternative to random `gen_random_uuid()` (UUIDv4):

```sql
-- PostgreSQL-specific: prefer uuidv7() on PostgreSQL 18+ for sequential B-tree inserts.
INSERT INTO tasks (task_id, tenant_id, title, assignee_id, status, version, created_at, updated_at)
VALUES (
    gen_random_uuid(),
    'tenant-07',
    'Rotate staging TLS certificates',
    'eng-42',
    'OPEN',
    1,
    NOW(),
    NOW()
)
RETURNING task_id;
-- Suppose this returns 'a9c4e120-7b1f-4f2d-9f4e-2e6f8c01ab12' (used in the UPDATE below).
```

---

## The Data Journey: In-Place Mutation and ACID Boundaries

Because mutations stay within the single synchronous request path shown above, each HTTP verb carries distinct write semantics:

* **In-Place Overwrites (`PUT` vs. `PATCH`):** `PUT /tasks/{id}` performs an idempotent full-representation replacement—omitting optional fields risks clearing them unless validation rejects incomplete payloads. `PATCH /tasks/{id}` ([RFC 5789](https://www.rfc-editor.org/rfc/rfc5789.html)) applies partial updates, typically formatted as JSON Merge Patch ([RFC 7396](https://www.rfc-editor.org/rfc/rfc7396.html)) or JSON Patch ([RFC 6902](https://www.rfc-editor.org/rfc/rfc6902.html)). Changing `status` from `"OPEN"` to `"IN_PROGRESS"` and later to `"DONE"` leaves only the final value visible in `tasks`.
* **Local ACID Guarantees & Engine Boundaries:** Multi-row **ACID** transactions and `ROLLBACK` apply strictly to relational engines (**PostgreSQL**, **SQLite**). Even there, PostgreSQL's default [`READ COMMITTED` isolation](https://www.postgresql.org/docs/current/transaction-iso.html) still permits write skew across concurrent transactions unless guarded by optimistic concurrency, explicit row locking (`SELECT ... FOR UPDATE`), or `SERIALIZABLE`. By contrast, **Apache CouchDB** guarantees single-document atomicity using MVCC `_rev` conflict trees rather than multi-document transactions.
* **Optimistic Concurrency Control (OCC):** To prevent lost updates when two users edit the same record, distinguish **body-level versioning** from **HTTP conditional requests** (using `ETag` / `If-Match`—HTTP version-check headers defined in [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) Sections 13.1.1 and 15.5.13):

```sql
-- PostgreSQL-specific OCC update referencing the task_id returned above.
UPDATE tasks
SET status = 'IN_PROGRESS', version = version + 1, updated_at = NOW()
WHERE task_id = 'a9c4e120-7b1f-4f2d-9f4e-2e6f8c01ab12'
  AND tenant_id = 'tenant-07'
  AND version = 1;
```

If zero rows are affected, the SQL statement alone is ambiguous: the record may be missing/deleted or simply stale. Check existence to return `404 Not Found` when absent, `409 Conflict` when a body-level `version` field mismatches, or `412 Precondition Failed` when an `If-Match` header fails its `ETag` check.

### Lost Transition History

In-place updates answer *"What is the current state?"* effortlessly, but cannot answer *"Who moved this task from `REVIEW` back to `OPEN`, and how long did it sit there?"* Teams needing basic auditability typically append an `audit_log` row inside the same relational transaction—an early precursor to the append-only transition logs used in [Part 2](platform-architecture-workflows-data-in-motion.md).

### Deletes and Creation Idempotency

Production CRUD services must also govern the **"D" in CRUD** and network-retried creation:

* **Hard Delete vs. Soft Delete:** `DELETE /tasks/{id}` can permanently remove rows (**hard delete**)—aligning cleanly with GDPR erasure requests, though careless `ON DELETE CASCADE` foreign keys widen blast radius if parent rows are removed accidentally. **Soft delete** sets a `deleted_at` timestamp tombstone to preserve auditability and undo capability, but requires **partial unique indexes** (`WHERE deleted_at IS NULL`) so freed names/slugs remain reusable, risks silent data leaks whenever a query forgets the `deleted_at IS NULL` predicate, and demands periodic cleanup to control table bloat. Retaining immutable `audit_log` records alongside erasure obligations creates a deliberate policy tension: keep raw PII out of audit payloads or tokenize subject references.
* **Write Idempotency (`Idempotency-Key`):** If a client's `POST /tasks` request times out *after* the database executes `COMMIT`, a blind retry creates a duplicate task. Accept a client-generated `Idempotency-Key` header backed by a unique constraint (`tenant_id, idempotency_key`), storing and replaying the original response payload on retry within a bounded TTL window.

### Day-2 Resilience Guardrails

Single-primary CRUD tiers stay predictable in production when paired with six baseline guardrails:

* **Connection Pooling:** Place a pooler (such as **PgBouncer** (`ISC`) for PostgreSQL) between stateless API workers and the database so bursty HTTP traffic does not exhaust backend connections.
* **Defensive Database Timeouts:** Set `statement_timeout`, `lock_timeout`, and `idle_in_transaction_session_timeout` so a single runaway query or stalled client cannot pile up locks and starve normal CRUD writes.
* **Safe Schema Changes & Blast Radius:** Use expand-and-contract migrations to avoid irreversible drops or DDL `ACCESS EXCLUSIVE` locks, and guard against missing-`WHERE` bulk writes and noisy-neighbor reporting queries on the primary.
* **Point-in-Time Recovery (PITR):** Archive Write-Ahead Logs (WAL) off-host and run periodic restore drills—noting that PITR restores discard valid concurrent writes made after the recovery point.
* **Degraded-Mode Expectations:** Core synchronous reads and writes must continue operating if **Valkey**, WebSocket hubs, or SSE streams go down, trading live push freshness for availability.
* **Minimum Observability Signals:** Track p99 endpoint latency, connection-pool saturation, lock-wait counts, read-replica lag, and PostgreSQL autovacuum dead-tuple lag.

---

## Visualization and Read Freshness

In a CRUD system, visualization maps direct read queries (`SELECT`) to familiar entity views: **tables**, **lists**, **calendars**, and **Kanban boards**. The UI renders the current snapshot of rows grouped by attributes such as `status`, `due_date`, or `assignee_id`.

Keeping multiple connected clients fresh requires choosing a transport matched to update frequency and operational budget:

| Freshness Strategy | Transport / Mechanism | Server Load & Complexity | Best Fit in CRUD Systems |
| :--- | :--- | :--- | :--- |
| **Short Polling** | Periodic `GET /tasks?updated_since=...` | Simple; wastes requests when idle; risks missing late-committing rows with earlier `updated_at` timestamps | Low-frequency admin consoles and internal tools |
| **Server-Sent Events (SSE)** | Unidirectional HTTP stream (`text/event-stream`, [WHATWG HTML Standard](https://html.spec.whatwg.org/multipage/server-sent-events.html)) | Low overhead; automatic reconnect with `Last-Event-ID`; HTTP/1.1 6-connection/origin browser cap (mitigated by HTTP/2) | Live status feeds, Kanban updates, read-only dashboards |
| **GraphQL Subscriptions** | Persistent push channel over WebSocket or SSE | Moderate; schema-coupled event filters | Clients needing typed, filtered entity projections |
| **WebSockets + Pub/Sub** | Full-duplex [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455.html) backed by PostgreSQL [`LISTEN`/`NOTIFY`](https://www.postgresql.org/docs/current/sql-notify.html) or **Valkey** (`BSD-3-Clause`) | Higher complexity; requires **sticky/brokered fan-out** (routing updates across multiple server instances) | Collaborative boards, live cursors, bi-directional sync |

Operational caveats shape these choices in practice:

* **PostgreSQL `LISTEN`/`NOTIFY`:** Payloads are capped at **8,000 bytes**, emitted only on `COMMIT`, scoped to a single database, and **non-durable** (missed events vanish on disconnect). Send lightweight ID pings and trigger a client refetch rather than treating `NOTIFY` as a durable queue, and note that `LISTEN` requires session-level connections incompatible with transaction-mode pooling.
* **SSE Proxy Hygiene:** Disable response buffering on reverse proxies (`X-Accel-Buffering: no`) so events flush immediately instead of stalling until buffer fill.
* **Read-Side Pagination & Replica Lag:** Prefer **keyset/cursor pagination** over `OFFSET`—deep `OFFSET` scans degrade linearly and drift when rows are inserted or deleted mid-scroll. When offloading reads to replicas, route immediate post-write refreshes to the primary to avoid read-after-write lag.

### NFR & "When NOT to Use" Matrix

Evaluate CRUD patterns against explicit non-functional targets and exit thresholds:

| Pattern / Choice | Target Profile & Trade-Off | When NOT to Use |
| :--- | :--- | :--- |
| **Pure Synchronous CRUD** | Tens-of-ms p99; strong single-primary consistency | Multi-step external calls or long-lived human approvals |
| **Read Replicas / Cache** | High read throughput; eventual consistency | Immediate read-after-write decisions |
| **Persistent Push (WS)** | Sub-second bi-directional sync across instances | Infrequent updates where polling or SSE suffices |
| **Apache CouchDB** | Offline-capable multi-master document sync | Cross-entity joins or multi-row ACID locking |
| **Workflow Engine** | Durable retries and wait states (higher ops TCO) | Simple entity CRUD with optional `audit_log` |

### Optimistic UI and Rollback

To make synchronous writes feel instantaneous across variable network latency, CRUD frontends often apply **Optimistic UI**: updating the rendered table or dragging a Kanban card into `"DONE"` *before* the database confirms the write.

1. The client snapshots the prior local state and applies the expected change immediately.
2. The request (`PATCH /tasks/{id}`) executes asynchronously in the background.
3. On `200 OK`, the client reconciles the authoritative server response (such as the incremented `version` and `updated_at` timestamp).
4. On `409 Conflict`, `412 Precondition Failed`, `422 Unprocessable Content` ([RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) Section 15.5.21), or network failure, the client rolls back the local view and surfaces an inline recovery prompt.

Optimistic UI improves perceived responsiveness only when failure rates are low and actions are safely reversible—it should never mask irreversible side effects like billing charges or external notifications. Remember the asymmetry: reverting a UI view or stateless API binary takes seconds, while database state changes are irreversible and post-`COMMIT` cache invalidation or push failures can leave UIs stale until TTL expiry or refetch.

---

## Pure Open-Source CRUD Reference Stack

The table below consolidates the open-source systems, specifications, and licensing boundaries referenced across this synchronous architecture:

| Architectural Layer | Pure Open-Source Systems | License / SPDX / Standard | Role in CRUD Architecture | Key Constraint |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Relational DB** | **PostgreSQL**, **SQLite** | `PostgreSQL`, `blessing`\* | Authoritative ACID records, indexes, `version` OCC, `LISTEN`/`NOTIFY` | PG: autovacuum bloat tuning on frequent `UPDATE`s; SQLite: single-writer (`SQLITE_BUSY`) on local disk. |
| **Document-Oriented DB** | **Apache CouchDB**, **FerretDB** v2.x | `Apache-2.0` (`pg_documentdb`: `MIT`) | JSON document storage and MongoDB wire-protocol compatibility | CouchDB: eventual consistency; FerretDB v2.x: wire-protocol layer over PG + `pg_documentdb`. |
| **API Contract Layer** | **OpenAPI Specification** v3.2, **GraphQL** | `Apache-2.0`; Spec: `OWFa 1.0` (e.g., `graphql-js`: `MIT`) | Typed CRUD endpoint contracts, validation schemas, and subscription specs | Spec license (`OWFa 1.0`) is separate from implementation licenses (`MIT`). |
| **Cache & Ephemeral Pub/Sub** | **Valkey** | `BSD-3-Clause` | Hot-read caching and multi-instance WebSocket/SSE fan-out | Stale reads, invalidation races, and thundering herd on hot-key expiry. |
| **Realtime Transport** | **WebSockets**, **SSE** (`EventSource`) | [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455.html) (IETF); [WHATWG HTML Standard](https://html.spec.whatwg.org/multipage/server-sent-events.html) (`CC-BY-4.0`) | Low-latency UI freshness without heavy polling | Stateful connections and proxy idle timeouts. |

*\*Note on SQLite licensing: `blessing` is the SPDX identifier for SQLite's public-domain dedication, leaving the code unencumbered though it is not formally listed as an OSI-approved license because it waives rather than licenses copyright.*

### Security & Trust-Boundary Baseline

* **AuthN, BOLA/IDOR & Field Allow-Listing:** Verify caller identity at the gateway and enforce tenant/principal scoping on every `GET`, `PATCH`, and `DELETE /tasks/{id}` query (with optional PostgreSQL Row-Level Security beneath app checks). Allow-list client-mutable fields (`title`, `due_date`, `assignee_id`) separately from server-controlled columns (`status`, `version`, `tenant_id`, audit timestamps).
* **Query, Payload & Abuse Caps:** Use parameterized SQL and strict inbound/outbound schema validation; enforce per-tenant rate limits, HTTP payload size caps, and **GraphQL** query depth/complexity limits.
* **Encryption, Secrets & DB Privileges:** Mandate TLS in transit, storage/volume encryption at rest (including WAL archives and backups), and a secret manager for credentials. Separate normal app CRUD roles from append-only `audit_log` privileges (`INSERT`/`SELECT` only, no `UPDATE`/`DELETE`).
* **Realtime Channel Authorization:** Browser `EventSource` cannot attach custom `Authorization` headers—avoid query-string tokens that leak into proxy logs, preferring `HttpOnly`/`SameSite` session cookies or short-lived single-use tickets. Validate WebSocket `Origin` headers against Cross-Site WebSocket Hijacking (CSWSH), and enforce tenant-scoped authorization before subscribing to `LISTEN`/`NOTIFY` or **Valkey** pub/sub channels.

### Portability & Exit Costs

* **Data Export:** **SQLite** (single file) and **PostgreSQL** (`pg_dump`, `COPY` CSV/JSONL) export cleanly; **CouchDB** JSON (`_all_docs`) and **FerretDB**/`pg_documentdb` BSON require explicit reshaping to migrate into plain relational tables.
* **Protocol Coupling:** **OpenAPI** REST contracts maximize multi-language codegen and standard HTTP caching portability, while **GraphQL** subscriptions couple clients more tightly to one schema.
* **Self-Hosting Ownership:** Single-node **SQLite** keeps ops minimal; HA **PostgreSQL**, **Valkey** (`RDB`/`AOF` persists cache keys, not pub/sub messages), and TLS-terminated realtime proxies add ongoing upgrades, patching, and TLS management compared to managed hosting.

---

## When CRUD Breaks Down: The Inflection Point to Workflows

CRUD excels as long as changes fit within a single database transaction and meet the synchronous latency and consistency bounds in the NFR matrix above. It begins to fracture when tasks acquire *process*:

* **HTTP Timeout Coupling:** Hanging an open `POST` request while calling external email, billing, or provisioning APIs ties up worker threads and leaves callers guessing whether the request succeeded after a `504 Gateway Timeout`.
* **Dual-Write Bugs:** Updating a PostgreSQL row and firing a side-effect API call outside a single transaction creates silent inconsistency whenever the process crashes between the two steps.
* **Long-Lived Human Approvals:** A record waiting three days for security sign-off cannot sit inside an open request thread, and ad-hoc cron jobs polling `WHERE status = 'PENDING_APPROVAL'` quickly turn into brittle, undocumented state machines.
* **Retry Storms and Duplicate Side Effects:** Without per-step checkpointing, retrying a failed 5-step operation risks sending the welcome email or charging a card twice.
* **Opaque In-Flight State:** A single `status` column (`"PROCESSING"`) hides *which* step ran, *what* failed, *how many* retries remain, and *who* is currently blocking progress.

Even when these cracks appear, bolting flags (`email_sent`, `legal_approved`) and cron sweeps onto CRUD tables is often a rational local trade-off under delivery pressure, small-team ops budgets, or Conway's Law. Preserve user drafts with field-level reconciliation when whole-row `409 Conflict` errors hit unrelated edits, and migrate entity by entity via a **strangler pattern** so legacy BI SQL queries and pinned mobile clients stay intact.

**Stay CRUD vs. Move to Workflows:**
* **Stay CRUD** when every mutation touches one database boundary, external side effects are absent (or fire-and-forget non-critical pings), and an in-transaction `audit_log` row satisfies traceability.
* **Move to Workflows** when a single user action triggers retries across external APIs, pauses for hours or days awaiting human sign-off, or requires inspecting *which* step failed and resuming from that checkpoint.

Once a platform crosses that threshold, it is ready for **Part 2**, where data moves into durable, event-driven state machines: [Platform Architecture — Part 2: Workflows and Data in Motion](platform-architecture-workflows-data-in-motion.md).

---

## Related Articles

- [Platform Architecture — Part 2: Workflows and Data in Motion](platform-architecture-workflows-data-in-motion.md) — continues this arc into event-driven execution instances, checkpointing, and human-in-the-loop wait states.
- [Scaling From 0 to a Million Users: A Comprehensive Guide](scaling-from-0-to-million.md) — covers database replication, caching, and read-scaling primitives that keep CRUD tiers responsive.
- [API Health and Future Capabilities: Non-Functional Requirements for APIs](api-health-and-nfr.md) — outlines timeout, latency, idempotency, and observability NFRs for request-driven APIs.

## References

- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL Documentation — `NOTIFY` / `LISTEN`](https://www.postgresql.org/docs/current/sql-notify.html)
- [PostgreSQL Documentation — UUID Functions (`gen_random_uuid`, `uuidv7`)](https://www.postgresql.org/docs/current/functions-uuid.html)
- [SQLite Documentation](https://www.sqlite.org/docs.html) & [SQLite Public Domain Copyright (`blessing`)](https://www.sqlite.org/copyright.html) ([SPDX `blessing`](https://spdx.org/licenses/blessing.html))
- [Apache CouchDB Official Documentation](https://docs.couchdb.org/)
- [FerretDB Documentation](https://docs.ferretdb.io/) & [`documentdb` PostgreSQL Extension (`MIT`)](https://github.com/documentdb/documentdb)
- [OpenAPI Specification (including v3.2 streaming media types)](https://spec.openapis.org/oas/latest.html)
- [GraphQL Specification (`OWFa 1.0`)](https://spec.graphql.org/)
- [Valkey — High-Performance Key/Value Datastore](https://valkey.io/)
- [RFC 9110 — HTTP Semantics (`ETag`, `If-Match`, `412`, `422`)](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 5789 — `PATCH` Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html), and [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [RFC 9562 — Universally Unique IDentifiers (UUIDs, incl. UUIDv7)](https://www.rfc-editor.org/rfc/rfc9562.html)
- [WHATWG HTML Living Standard — Server-Sent Events (`CC-BY-4.0`)](https://html.spec.whatwg.org/multipage/server-sent-events.html)

## Changelog

- **Dec 20, 2026:** Completed Rubric v2.0 multi-role review (Reader Mode, Subject Expert, Technical Architect & Security, OSS Licensing Auditor); applied improvements ([Review Report](../../reviews/devops/platform-architecture-crud-data-at-rest-review.md)).
- **Dec 20, 2026:** Initial publication.
