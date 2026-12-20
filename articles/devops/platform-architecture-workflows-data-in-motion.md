# Platform Architecture — Part 2: Workflows and Data in Motion

**Date:** December 20, 2026
**Last Updated:** December 20, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/devops/platform-architecture-workflows-data-in-motion-review.md)

<!-- BEGIN:ARC_NAV -->
> **Arc:** [Platform Architecture: From CRUD to Workflow of Workflows](../README.md#narrative--technical-arcs) *(Part 2 of 3)* · **Prev:** [Platform Architecture — Part 1: CRUD and Data at Rest](platform-architecture-crud-data-at-rest.md) · **Next:** [Platform Architecture — Part 3: Workflow of Workflows and Meta-Orchestration](platform-architecture-workflow-of-workflows-meta-orchestration.md)
<!-- END:ARC_NAV -->

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

In [Part 1: CRUD and Data at Rest](platform-architecture-crud-data-at-rest.md), a task is a static row overwritten in place by synchronous HTTP calls. That model breaks down the moment a request spans time and failure boundaries—for instance, a production cloud-access request submitted Friday afternoon that must wait on manager approval over the weekend and still survive a downstream IAM API outage on Monday morning.

In **Part 2**, creating a task does more than persist a record—it starts a durable **execution instance** managed by a pure open-source workflow engine such as **Temporal** (`MIT`), **Apache Airflow** (`Apache-2.0`, 3.x), **Argo Workflows** (`Apache-2.0`), or **Cadence** (`Apache-2.0`). Instead of data sitting passively at rest, a cyclic **state machine** (supporting retries and iterative loops) or a **Directed Acyclic Graph (DAG)** (no loops, suited to batch or CI pipelines) drives **data in motion**, recording every transition as an auditable, replayable sequence of steps.

## Key Points

* **Execution Instance Over Static Row:** Triggering a workflow binds the incoming task payload into an initial **context** (state object) carried from step to step inside a durable orchestrator.
* **Append-Only State Transitions:** Rather than overwriting a single `status` column, workflow engines record state history (often using **Event Sourcing**—storing every state change as an immutable event rather than mutating a row in place) so failures can be diagnosed, replayed, and audited without guesswork.
* **Compute-Free Human Wait States:** Workflows pause cleanly at **Human-in-the-Loop (HITL)** gates without holding worker threads or memory, resuming days later when an external signal arrives.
* **Per-Step Checkpointing:** Every completed stage boundary persists its output, letting the engine resume from the exact point of failure instead of re-executing already completed side effects.
* **Visualization Shifts to Progress & Bottlenecks:** Users move from asking *"what is the data?"* (tables and lists) to *"where is the data?"* (node-edge graphs, SLA timers, and active-step highlights).

---

## Creation (Triggering) and Initial Execution Context

In a workflow-driven platform, task creation still writes the canonical entity record for CRUD visibility, while emitting a trigger event (for example, `task.created`) onto a message broker—such as **Apache Kafka** (`Apache-2.0`), **NATS JetStream** (`Apache-2.0`), or **RabbitMQ** (`MPL-2.0`)—or invoking the workflow engine directly.

To avoid the dual-write failure introduced in [Part 1](platform-architecture-crud-data-at-rest.md), reliable systems persist the entity row and an `outbox_events` record inside the same local **PostgreSQL** (`PostgreSQL`) ACID transaction (the **Transactional Outbox Pattern**). A **Change Data Capture (CDC)** relay—streaming committed database changes from the write-ahead log (WAL)—such as **Debezium** (`Apache-2.0`) then publishes `task.created` onto the broker via its [Outbox Event Router SMT](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html) with **at-least-once** delivery.

Because at-least-once delivery means duplicate `task.created` events *will* occur during network retries or relay restarts, the workflow start must be **idempotent**: derive a deterministic `workflow_id` from the canonical `task_id` (for example, `task-lifecycle-a9c4e120`) and enforce a start-deduplication / ID-reuse policy (rejecting duplicates while an execution is active or already completed) so replays never spawn twin executions.

When the orchestrator accepts `task.created`, it spawns a single **execution instance** seeded with an initial **context object**:

```json
{
  "workflow_id": "task-lifecycle-a9c4e120",
  "run_id": "0195c8d2-4f10-7b2a-9e01-6a2b3c4d5e6f",
  "task_id": "a9c4e120-7b1f-4f2d-9f4e-2e6f8c01ab12",
  "priority": "HIGH",
  "cost_estimate": 7500,
  "requester": "platform-team",
  "requires_approval": true,
  "payload_ref": "s3://platform-artifacts/tasks/a9c4e120/spec.json",
  "workflow_attempt": 1
}
```

Here, `workflow_attempt` tracks the top-level workflow execution run (reset only on a manual restart or explicit retry of the whole workflow), whereas individual step retries are tracked separately per activity in the event history. To make "data in motion" concrete, each transition appends an immutable record rather than overwriting the JSON above:

```jsonl
{"seq":1,"ts":"2026-12-20T14:00:00Z","type":"WorkflowExecutionStarted","workflow_id":"task-lifecycle-a9c4e120"}
{"seq":2,"ts":"2026-12-20T14:00:01Z","type":"ActivityTaskCompleted","step":"evaluate_rules","result":{"route":"approval_required"}}
{"seq":3,"ts":"2026-12-20T14:00:02Z","type":"ActivityTaskCompleted","step":"enrich_metadata","attempt":2,"result":{"owner_group":"cloud-sec"}}
{"seq":4,"ts":"2026-12-20T14:00:02Z","type":"TimerStarted","step":"approval_sla","duration":"72h"}
{"seq":5,"ts":"2026-12-21T09:15:11Z","type":"SignalReceived","name":"approval_decision","actor":"alice@org","decision":"APPROVED"}
```

### Triggering & Payload Hygiene Guardrails

* **WAL Slot Bloat:** A stalled Debezium relay retains PostgreSQL WAL indefinitely; cap it with `max_slot_wal_keep_size` and alert on slot lag.
* **Claim-Check Payloads:** Store multi-MB blobs in self-hosted, S3-compatible open-source object storage and pass only a URI (`payload_ref`) and checksum in the context.
* **Secret References Only:** Never embed tokens, passwords, or private keys in contexts, checkpoints, streams, or DLQs—pass vault references resolved just-in-time by workers.
* **Crypto-Shredding for PII:** Envelope-encrypt sensitive fields client-side with per-tenant KMS keys so GDPR erasure destroys the key rather than rewriting append-only histories.

---

## The Data Journey: Event-Driven State Transitions

Once started, the workflow moves asynchronously through evaluation, action/enrichment, and optional human wait states—checkpointing state into an append-only history or metadata store at **every** stage boundary rather than only at the end.

```mermaid
flowchart LR
    subgraph Trigger["Trigger & Outbox Plane"]
        DB[("PostgreSQL + Outbox")] --> CDC["Debezium CDC"]
        CDC --> Broker["Kafka / NATS JetStream / RabbitMQ"]
    end

    subgraph Exec["Durable Execution Loop"]
        Eval["1. Evaluation"] --> Enrich["2. Enrichment & Action"]
        Enrich --> HITL["3. HITL Wait + SLA Timer"]
        Store[("Append-Only Event History / Per-Step Checkpoint")]
        Eval -.->|"persist"| Store
        Enrich -.->|"persist"| Store
        HITL -.->|"persist / resume"| Store
    end

    subgraph Outcomes["Recovery & Outcomes"]
        Done["Completed"]
        Retry["Retry / Backoff"]
        DLQ["Escalation / DLQ"]
    end

    Broker -->|"task.created (idempotent start)"| Eval
    HITL -->|"Approved / Resumed"| Done
    Enrich -->|"Transient Error (503)"| Retry
    Retry -->|"Same Idempotency Key"| Enrich
    HITL -.->|"SLA Timeout"| DLQ
    Enrich -.->|"Retries Exhausted / 4xx"| DLQ
```

### 1. Evaluation

A decision step inspects the validated task context—for example, `priority == "HIGH" && requires_approval == true && cost_estimate > 5000`—and selects the next branch of the state machine or DAG. Before evaluating any branching logic, validate incoming trigger and webhook payloads against strict schemas (such as JSON Schema) and avoid dynamic code evaluation (`eval`-style expressions) over untrusted fields to eliminate input-injection flaws. Keeping routing rules deterministic ensures that if the workflow engine replays its event history after a worker restart, it always follows the exact same branch.

### 2. Enrichment & Action

Automated worker nodes perform concrete side effects: fetching metadata from internal services, assigning owners, provisioning sandboxes, or dispatching notifications. Because brokers and orchestrators guarantee *at-least-once* activity execution, every mutating action must adhere to two distinct failure boundaries:

* **Idempotency (Same-Step Retries):** Scopes deduplication to prevent a retried step from mutating external state twice. A naive `workflow_id + step_id` key collides inside loops, repeated approval cycles, or reused workflow IDs. Scope keys using execution and iteration identity—for example, `workflow_id + run_id + step_id + iteration`—and **never** include the retry `attempt` counter (which changes on each retry and breaks deduplication). When a downstream API lacks native idempotency-key support, fall back to a read-before-write reconciliation check or a transactional receiver table on the target side.
* **Compensation & Cleanup (Later-Step Failures):** Idempotency only stops duplicates of the *same* step; it cannot undo an already-succeeded step (such as a provisioned sandbox or dispatched email) when a *subsequent* step in the same workflow fails permanently. Register compensating/cleanup handlers for reversible resources and explicitly treat irreversible actions (emails, webhooks) as post-commit steps where possible.

### 3. Human-in-the-Loop (HITL) Wait States

Unlike short-lived HTTP handlers, real business processes routinely stall waiting for people. At a wait state such as `"Pending Approval"`, the workflow engine persists its current state and releases all CPU and memory resources immediately—parking for minutes, days, or months at near-zero compute cost. Pairing every wait state with a durable **SLA timer** triggers automatic reminders, escalation branches, or safe expiration if no decision arrives in time.

Production wait states must handle concurrency and interaction semantics explicitly:

* **Signals vs. Updates:** Use asynchronous, fire-and-forget **Signals** when an external system simply notifies the workflow of an event. Use synchronously validated **Updates** (supported in Temporal and similar engines) when a reviewer UI needs immediate confirmation—or immediate rejection—because a decision is invalid, unauthorized, or already resolved.
* **Timer Races & Duplicate/Late Signals:** An approval callback arriving at the exact second an SLA timer fires creates a classic race condition. Rely on the engine's atomic state-machine serialization (single-writer event log per `workflow_id`) so exactly one transition wins. Once the wait state closes, late or duplicate signals must be ignored as idempotent no-ops or rejected cleanly rather than reopening a completed branch.
* **Human-System Failure Modes:** Real approval workflows fail socially before they fail technically. Guard against *SLA reminder fatigue* (escalating quietly to a secondary queue instead of spamming the same inbox), missing *out-of-office delegation* (routing to role groups rather than individuals), *reviewer rubber-stamping* caused by overloaded context UIs (highlighting only the decision delta and risk summary), and *out-of-band manual DB overrides* that mutate the CRUD row directly and silently desync it from the append-only workflow history.

For deeper governance patterns around human review gates—especially when automated agents participate in decisions—see [Human in the Loop (HITL) AI](../ai/human-in-the-loop.md).

#### Security & Trust Boundaries (Signals and Webhooks)

Treat every incoming HITL callback as hostile until verified:

* **Callback Authentication & Replay Defense:** Verify signals and webhooks via **mTLS** or **HMAC signatures** with timestamp tolerances and nonce tracking.
* **Server-Side RBAC & Separation of Duties:** Gate approvals in the backend handler or workflow validator—never the UI alone—and prevent the `requester` from approving their own execution.
* **Tenant- & Actor-Scoped IDOR Defense:** Scope `workflow_id` lookups to the caller's tenant and actor permissions before delivering any signal.

### 4. Checkpointing and Failure Recovery

Every completed stage durably checkpoints its output before the engine advances. If step 2 (*Enrichment & Action*) crashes because a downstream IAM API returns `503 Service Unavailable`, the workflow resumes at step 2 using the checkpointed output of step 1—without re-running earlier side effects. Note the architectural split across engines: **event-sourced code replay** (Temporal, Cadence) reconstructs in-memory workflow variables by replaying an append-only event log, whereas **discrete task/node-state persistence** (Apache Airflow's metadata database, Argo Workflows' Custom Resource and optional offloaded SQL database) stores each task's terminal state and jumps directly to the pending node.

* **Retryable vs. Non-Retryable Errors:** Classify errors explicitly. Retry **transient failures** (`503`, timeouts, rate limits) with bounded, jittered exponential backoff; fail fast on **terminal errors** (`400`, `403`, schema violations, missing authorization) so workers never burn retry budgets on requests that cannot succeed.
* **Activity vs. Workflow Timeouts:** Individual network calls fail fast via short activity timeouts while the overall workflow stays alive within a broader business deadline.
* **Dead-Letter Queues (DLQs) & Broker-vs-Orchestrator Semantics:** DLQs are native to message brokers (Kafka, RabbitMQ). By contrast, durable orchestrators like Temporal and Cadence leave exhausted executions in a visible `Failed` state inside the orchestrator unless application logic explicitly emits the failure context to a dead-letter topic or compensation handler workflow.
* **Safe DLQ Replay Guardrails:** When replaying failed payloads after an outage or bug fix, enforce **(1) rate-limited, jittered batch replay** to prevent a thundering-herd secondary outage on the recovering dependency, and **(2) precondition/freshness checks** against authoritative CRUD state so a stale event does not execute against a task that was cancelled or superseded while sitting in the DLQ.

> **Deterministic Replay & Binary-vs-State Rollback Asymmetry:** Unlike stateless CRUD binaries—which you can roll back in seconds—deploying changed control flow or rolling back worker binaries can break replay for executions parked for days or months at HITL gates. Non-deterministic code inside workflow definitions (`time.Now()`, random UUIDs, unpatched external reads) or reordering activity calls triggers **non-determinism errors** on replay. Mitigate with engine **versioning/patching APIs** (such as `GetVersion`), **Worker Versioning** with old task-queue draining, **immutable DAG pinning** per run in Airflow/Argo, and **explicit `Continue-As-New`** rollover before hitting [Temporal's Event History limits](https://docs.temporal.io/evaluate/cluster-deployment/scalability-tuning#workflow-execution-limits) (see NFR Bounds below). Equally critical: keep activity **idempotency-key retention windows** at least as long as the maximum workflow retry/replay horizon.

#### Audit Integrity & Day-2 Resilience Guardrails

* **Replay & DLQ Access Control:** Restrict Time-Travel Replay UIs and DLQ browsers with least-privilege RBAC and log operator inspections and replays.
* **Tamper-Evident Provenance:** Mirror legally binding approval decisions into signed or WORM storage; mutable DB/event tables alone are only operationally auditable.
* **Noisy-Neighbor Isolation:** Separate critical approvals from bulk jobs using dedicated task queues, worker pools, and per-dependency concurrency/rate limits.
* **Container-Step Least Privilege:** In Argo Workflows, bind each step template to a minimal Kubernetes `ServiceAccount`, scoped RBAC, and isolated object-store credentials.

---

## Visualization: Shifting from What Data Is to Where Data Is

Because execution state is logged step by step, observability shifts from static row inspection to spatial and temporal tracking:

* **Node-Edge Flowcharts:** Interactive DAG or state-machine diagrams highlight completed nodes, currently running steps, skipped branches, and failed edges.
* **Append-Only Execution Logs:** Chronological event histories record exact timestamps, inputs, outputs, retry counts, and worker identities for every transition.
* **SLA Timers & Bottleneck Indicators:** Aging counters surface which approval queue or external API call dominates total cycle time, exposing systemic bottlenecks rather than individual slow tasks.
* **Time-Travel Replay:** Engineers can step backward through historical state transitions to see the exact context that produced a given branch decision.

| Dimension | Part 1: Data at Rest (CRUD Tables) | Part 2: Data in Motion (Workflow Observability) |
| :--- | :--- | :--- |
| **Primary Question** | *What is the current state of this record?* | *Where is this execution stuck, and how did it get here?* |
| **Core View** | Filterable rows, columns, and status badges | Node-edge execution graphs, step timelines, and SLA timers |
| **Failure Signal** | Stale `PENDING` row, silent `500`, or missing update | Failed node, exhausted retry count, or breached SLA edge |
| **Debugging Approach** | Correlate scattered app logs with current DB state | Time-travel replay over the append-only event history |

---

## Pure Open-Source Workflow Engines Compared

Translating the execution mechanics above into concrete infrastructure yields four distinct pure open-source archetypes. *License identifiers and project statuses audited as of December 2026.*

| Engine | OSI License | Execution Model | Durable Wait States & Signals | Checkpointing & Storage | Best-Fit Platform Workload |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Temporal** | `MIT` | Code-first durable execution (stateful workers; Protobuf/gRPC) | First-class Signals, Queries, Updates, and durable timers | Append-only Event History replay backed by PostgreSQL (`PostgreSQL`) or Apache Cassandra (`Apache-2.0`); SQLite strictly local dev/testing. Requires `Continue-As-New` before history ceilings (see NFR Bounds) | Long-running microservice workflows, multi-day approvals, resilient business processes |
| **Apache Airflow** | `Apache-2.0` | Airflow 3.x service-oriented Task Execution API (`airflow.sdk`), native DAG versioning, and Data Assets/event-driven scheduling | Deferrable sensors/triggerers; Airflow 3.1+ native HITL operators (`HITLOperator`, `ApprovalOperator`, `HITLBranchOperator`); Airflow 3.3+ scheduler-managed `awaiting_input` state (holds neither worker nor triggerer slot) | Metadata database task-instance states (PostgreSQL) | Scheduled data pipelines, ETL/ELT, and batch-adjacent pipelines needing built-in approval steps |
| **Argo Workflows** | `Apache-2.0` | Kubernetes (`Apache-2.0`) native CRD DAGs & container-per-step templates | `Suspend` templates pause DAG/step boundaries (resumed via API/CLI/webhook; does not checkpoint in-memory container state) | Kubernetes `etcd` (requiring `nodeStatusOffLoad` to PostgreSQL beyond object limits; see NFR Bounds); artifacts in self-hosted S3-compatible object storage | CI/CD pipelines, ML training jobs, and container-per-step Kubernetes automation |
| **Cadence** | `Apache-2.0` *(from May 2025, Issue #6883)* | Code-first durable execution (Thrift/TChannel lineage; native active-active multi-region replication & Shard Manager) | Signals, queries, and durable timers | Event-sourced execution history backed by Apache Cassandra / PostgreSQL | Vendor-neutral CNCF Sandbox governance; multi-region active-active durable workflows in Go/Java |

*Terminology Notes:* **Deferrable sensors/triggerers** let an Airflow task release its worker slot while a lightweight async `triggerer` process watches for external conditions (and Airflow 3.3+ `awaiting_input` removes even the triggerer slot for human waits). A **CRD (Custom Resource Definition)** extends Kubernetes' API with custom object types like Argo's `Workflow` YAML resource.

*Governance Note:* Temporal (originally forked from Cadence) stays `MIT`-licensed under Temporal Technologies' stewardship, whereas Cadence moved to `Apache-2.0` ([Issue #6883](https://github.com/cadence-workflow/cadence/issues/6883)) upon entering the CNCF Sandbox on May 22, 2025.

### Quick Selection Heuristic

* **Choose Temporal (or Cadence for CNCF-governed / native multi-region active-active needs)** when workflows are application-code business logic with frequent Signals/Updates, sub-second worker dispatch, and multi-day durable waits.
* **Choose Apache Airflow (3.x)** when pipelines are Python-authored batch/Data Asset workflows where Airflow 3.1+ HITL operators and `awaiting_input` cover occasional human sign-offs.
* **Choose Argo Workflows** when every step is an isolated container image, GPU job, or Kubernetes-native CI/CD task.
* **Stay on plain CRUD** when a request completes synchronously inside a single database transaction (see below).

### Portability, Governance & Self-Hosted Parity

* **Switching Costs Remain:** OSI licensing removes *vendor* lock-in, not *architectural* lock-in—parked event-sourced histories cannot be hot-migrated into DAG metadata or K8s CRDs. Wrap payloads in **JSON Schema / CloudEvents** envelopes and keep business logic outside orchestrator SDKs.
* **Stewardship & License Class:** ASF/CNCF foundations provide vendor-neutral governance, while some ecosystems (such as Temporal and RabbitMQ) rely on a primary single-company steward; permissive licenses (`MIT`, `Apache-2.0`, `PostgreSQL`) also differ from file-level weak copyleft (`MPL-2.0`).
* **Self-Hosted Auth Parity:** Core OSS distributions exclude commercial add-ons (for example, Tanzu extensions). Temporal's `MIT` UI (`temporalio/ui`) ships built-in OIDC login (`TEMPORAL_AUTH_TYPE=oidc`), while fine-grained namespace RBAC requires custom Claim Mappers/Authorizers or an OSS OIDC reverse proxy.

---

## When NOT to Use a Workflow Engine (and Key NFR Bounds)

Workflow engines trade simplicity for durability. Do **not** introduce one in these lower-bound scenarios:

* **Sub-100ms Synchronous Request/Response:** User-facing reads, autocomplete, and simple CRUD lookups belong on direct HTTP + indexed database queries, not queued orchestration hops.
* **Pure Single-Database ACID Writes:** If every mutation commits inside one PostgreSQL transaction with zero external APIs or human waits, the transactional boundary is already stronger than an eventual-consistency workflow.
* **Ephemeral Fire-and-Forget Jobs:** Best-effort cache warming or log shipping is simpler via a lightweight broker consumer or cron job.
* **Small-Team Operational Budget:** Running a stateful orchestrator *plus* PostgreSQL/Cassandra *plus* Debezium CDC *plus* Kafka adds real Day-2 operational weight; wait until retry/approval pain justifies it.

| NFR Dimension | Operational Reality & Bound | Mitigation |
| :--- | :--- | :--- |
| **CDC Read-After-Write Lag** | Outbox → Debezium → broker → worker start introduces eventual-consistency lag (typically tens to hundreds of ms, spiking under load) | Show optimistic *"Processing"* UI states backed by `task_id` rather than expecting immediate workflow state |
| **Persistence Write Amplification** | Event-sourced engines persist multiple history/task/visibility rows per step and timer | Batch coarse activities; tune shard/DB IOPS; offload bulk payloads |
| **History / Metadata Ceilings** | Temporal warns at 10,240 events / 10 MB and hard-stops at 51,200 events / 50 MB; Argo hits Kubernetes `etcd` ~1 MB recommended / 1.5 MB hard object limit | Use `Continue-As-New` (Temporal/Cadence) and `nodeStatusOffLoad` (Argo) |
| **Dispatch & Cold-Start Latency** | Argo spawns pods per step (seconds of scheduling/image-pull latency); Airflow schedules tasks via scheduler ticks vs. persistent Temporal/Cadence workers polling queues in milliseconds | Match engine to latency budget; keep hot images cached or use persistent worker pools |
| **Day-2 Operational / TCO Tax** | Schema migrations, replication-slot monitoring, worker versioning, backup/restore drills, and observability across 3–5 stateful subsystems | Start with the simplest durable stack (e.g., PostgreSQL-backed single engine) before adding Kafka/Cassandra |

---

## When a Single Workflow Becomes Too Rigid

A single workflow engine solves durability, retries, and visibility cleanly for one task or one team's domain. When adopting one from an existing CRUD system, prefer an **incremental strangler-pattern cutover**—routing newly created tasks through a feature flag into the workflow engine while draining legacy `PENDING_APPROVAL` rows—rather than attempting a risky big-bang rewrite.

Even after migration, organizations eventually outgrow monolithic single-engine workflows:

* **Cross-Team Deployment Coupling:** Bundling *Legal Review*, *Infrastructure Provisioning*, and *Billing Setup* into one giant DAG forces three independent teams to coordinate releases and share a single failure blast radius.
* **Divergent Cadences & Tooling:** A data team running **Apache Airflow** and a platform team running **Argo Workflows** or **Temporal** should not be forced to rewrite specialized domain logic inside one team's workflow file.
* **Partial Rollback Complexity:** When an enterprise onboarding spans five independent domains and the fourth fails, a single flat state machine becomes tangled with cross-domain undo branches.

Solving those cross-domain boundaries moves the architecture into **Part 3**: decomposing macro goals into autonomous child workflows under a coordinating parent—[Platform Architecture — Part 3: Workflow of Workflows and Meta-Orchestration](platform-architecture-workflow-of-workflows-meta-orchestration.md).

---

## Related Articles

- [Platform Architecture — Part 1: CRUD and Data at Rest](platform-architecture-crud-data-at-rest.md) — covers the synchronous record layer that triggers and displays workflow-managed tasks.
- [Platform Architecture — Part 3: Workflow of Workflows and Meta-Orchestration](platform-architecture-workflow-of-workflows-meta-orchestration.md) — scales independent workflows into distributed parent-child coordination and Saga rollbacks.
- [Human in the Loop (HITL) AI](../ai/human-in-the-loop.md) — explores durable approval gates, escalation loops, and accountability when humans steer automated systems.
- [Lightweight Apache Kafka Alternatives](../distributed-systems/lightweight-apache-kafka-alternatives.md) — compares pure open-source event brokers used to trigger and decouple workflow execution.

## References

- [Debezium — Outbox Event Router SMT Reference](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [Temporal — Workflow Execution Limits & Event History](https://docs.temporal.io/evaluate/cluster-deployment/scalability-tuning#workflow-execution-limits)
- [Temporal — Event History and Continue-As-New](https://docs.temporal.io/workflows#event-history)
- [Apache Airflow — Human-in-the-Loop (HITL) Operators & `awaiting_input`](https://airflow.apache.org/docs/apache-airflow/stable/) *(see standard provider HITL operators & Airflow 3.1/3.3+ documentation)*
- [Argo Workflows — Suspending Workflows Walk-Through](https://argo-workflows.readthedocs.io/en/latest/walk-through/suspending/)
- [Argo Workflows — Offloading Large Workflows (`nodeStatusOffLoad`)](https://argo-workflows.readthedocs.io/en/latest/offloading/)
- [CNCF — Cadence Workflow Sandbox Project Acceptance (May 22, 2025)](https://www.cncf.io/projects/cadence/)
- [Cadence Workflow — License Change to Apache-2.0 (Issue #6883)](https://github.com/cadence-workflow/cadence/issues/6883)
- [Cadence Workflow — Apache-2.0 LICENSE](https://github.com/cadence-workflow/cadence/blob/master/LICENSE)

## Changelog

- **Dec 20, 2026:** Completed Rubric v2.0 multi-role review (Reader Mode, Subject Expert, Technical Architect & Security, OSS Licensing Auditor); applied improvements ([Review Report](../../reviews/devops/platform-architecture-workflows-data-in-motion-review.md)).
- **Dec 20, 2026:** Initial publication.
