# Open-Source Agentic SDK Architecture: Bounded Tool Loops, Approval Gates, and Typed Streams

**Date:** December 31, 2026
**Last Updated:** December 31, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/ai/open-source-agentic-sdk-architecture-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

Building reliable AI-powered software rarely fails because a model cannot generate fluent text. It fails at the orchestration seam between the language model and the rest of the application: unbounded tool loops that spin through tokens, sensitive side effects executed without human sign-off, brittle regex parsers attempting to extract JSON from prose, and opaque debugging consoles tied to a single inference vendor. Rather than coupling system architecture to any single framework release, durable engineering teams model the **agentic SDK layer** as a clean, vendor-neutral architecture combining five reusable primitives: a **bounded tool-loop state machine**, **pause-and-resume approval gates**, **standardized Model Context Protocol (MCP) tool interop**, **typed event streams with grammar-constrained decoding**, and **open-standard observability**.

This article synthesizes those core concepts using strictly pure open-source building blocks—showing how self-hosted TypeScript and Python stacks covering open-weight inference, grammar-constrained decoding, relational checkpoints, and open-standard tracing deliver reusable, inspectable, and lock-in-free agentic applications.

## Key Points

* **Encapsulate Agents as Reusable, Bounded State Machines:** Bind model adapter, instructions, typed tool registry, stop conditions, and execution context into a single object shared across HTTP routes, background workers, and UIs.
* **Treat Human Approval as a Serializable Suspension Point:** Sensitive tools should declare a `needsApproval` contract that halts the loop *before* side effects occur, emits a signed approval envelope (`state_hash`, validated arguments, dry-run diff, TTL), and re-verifies preconditions and authorization upon resume.
* **Standardize Tool Integration with Hardened MCP:** Replace bespoke per-framework tool wrappers with **Model Context Protocol (MCP)** SDKs over JSON-RPC 2.0, paired with subprocess sandboxing, static allowlists, and pinned tool-schema hashes.
* **Multiplex Typed Streams and Constrain Decoding at the Token Layer:** Separate `reasoning` frames from final `text`, `tool_call`, `tool_approval_request`, and `tool_result` frames for open-weight reasoning models, enforcing strict schemas at decode time rather than relying on post-hoc retries.
* **Replace Closed DevTools and Rerankers with Open Standards:** Run local cross-encoder reranking for retrieval precision, emit `OpenTelemetry` GenAI spans to `Jaeger`, and pair sampled traces with an immutable audit log.
* **Know the Boundary Condition:** Deterministic functions and directed acyclic graphs beat an agent loop whenever control flow is known ahead of time, sub-100ms determinism is required, or no clean rollback boundary exists.

![Isometric editorial illustration of task cards entering a bounded-loop ring around a local model core, splitting through a stencil lattice into four color-coded stream lanes (reasoning, tools, approvals, answers), above tool-pegboard sockets and checkpoint discs, with a human inspector at a pause gate and a trace timeline underneath.](../../assets/images/ai/open-source-agentic-sdk-architecture.png)

*A vendor-neutral agentic SDK layer uniting bounded loops, constrained typed streams, universal tool sockets, checkpointed human approval gates, and portable trace spans.*

---

## The Fable

### The Eager Apprentice and the Brass Gate

In a busy clockmaker's workshop, the Master Artisan hires an extraordinarily clever Apprentice who speaks fluently and moves at lightning speed—but forgets when to stop, cannot tell a harmless scratch sketch from an heirloom ring, and tends to mix guesses with orders on the same torn scrap of paper.

On the Apprentice's first morning, a jammed drawer holds up a repair. Rather than pausing to ask, the Apprentice pulls the same stuck brass handle twenty times in a row, burning through lamps and wax. By afternoon, wanting to be helpful, the Apprentice files down an antique gear based on a hurried hunch—leaving no note of what the gear looked like before the file touched it. When the Master asks for the day's tally, the Apprentice hands over a single crumpled ribbon combining private daydreaming, half-finished tool sketches, and a final claim scribbled in the margins.

Rather than pinning up a polite rulebook asking the Apprentice to "please be careful," the Master redesigns the bench around physical boundaries. First comes a finite **Token Pouch and hourglass**, so a jammed drawer stops work automatically once time or coin runs out. Next stands a **Brass Gate** protecting heirloom repairs: before a file can touch gold, work halts behind a wax-sealed, chalk-marked ticket recording the exact cut planned and a rubbing of the gear's current tooth pattern, freeing the Apprentice to serve other benches while the Master inspects the ticket. On the back wall hangs a **Standard Pegboard** where only today's approved hooks unlock, keeping specialty saws out of reach during routine cleanups. Across the front sits a **Color-Coded Dispatch Tray** paired with a carved **Wooden Stencil Frame** that rejects malformed slips before they leave the desk. Finally, an **Open Workshop Ledger** rests in plain view on the shop floor, logging every ticket, wait, and slip so any craftsperson can inspect the day's work—or swap in a new Apprentice tomorrow without rebuilding the shop.

### The Moral of the Story

* Fluency is not judgment: an eager, fast-talking worker still needs hard budgets, repetition checks, and clear stopping points so a jammed drawer does not waste the whole night.
* Irreversible actions belong behind a physical gate, not a polite memo: pausing on a verified snapshot protects the workshop when conditions shift during review.
* Stencils prevent malformed slips, not wrong answers: strict structure keeps handoffs clean, yet it cannot verify whether the right shelf or record number was chosen.
* Universal hooks and an open ledger keep the workshop yours: when tools fit one pegboard and every step is written plainly, you can swap workers or benches without rebuilding the shop.

### Decoding the Fable: Where Agentic SDK Guardrails Actually Live

| Fable Element | Real-World Equivalent | Mechanism & Failure Mode |
| :--- | :--- | :--- |
| **The Eager Apprentice** | Local open-weight language model invoked inside an agent runtime | Produces fluent reasoning and tool proposals rapidly, but has no inherent stop condition, blast-radius awareness, or guaranteed factual grounding. |
| **The Token Pouch & Hourglass** | Bounded tool-loop stop conditions (`maxSteps`, token budget, timeout, repeated-call hash) | Prevents infinite retry storms and runaway compute when flaky tools or ambiguous validation errors trigger repeated identical calls. |
| **The Brass Gate & Wax-Sealed Ticket** | Serializable `needsApproval` checkpoint with validated arguments, dry-run diff, `state_hash`, and TTL | Halts sensitive mutations before side effects, releases worker threads while waiting, and rejects expired or stale approvals (TOCTOU drift) upon resume. |
| **The Standard Pegboard (Selectively Unlocked)** | Model Context Protocol (MCP) SDKs over JSON-RPC 2.0 with per-agent tool allowlists | Replaces bespoke per-framework glue with shared tool discovery while limiting prompt exposure and privilege through static allowlists. |
| **The Color-Coded Dispatch Tray & Wooden Stencil Frame** | Typed multiplexed event streams & grammar-constrained decoding (`XGrammar`, `Outlines`, `GBNF`) | Separates reasoning, tool, approval, and final-answer frames while masking invalid next tokens at decode time—preventing syntax errors without guaranteeing truth. |
| **The Open Workshop Ledger** | `OpenTelemetry` (`gen_ai.*`) traces exported over OTLP to `Jaeger` | Records every step, token cost, approval wait, and failure diagnostic in a portable format free from opaque single-tool debugging lock-in. |

*Where the metaphor simplifies reality:* The workshop fable intentionally compresses distributed complexity. A single Apprentice and Master ignore concurrent multi-user queues, flaky network retries, adversarial instructions hidden inside incoming customer letters (indirect prompt injection), multi-service partial rollbacks that cannot simply be reversed, and human approval fatigue where tired reviewers rubber-stamp routine tickets. Treat the allegory as a structural mental model, not a substitute for the failure-mode, security-boundary, and rollback engineering detailed in Sections 2 through 6.

With those five bench fixtures in mind, we can formalize how each primitive maps onto concrete pure open-source runtime interfaces.

---

## 1. The Agent Abstraction & Bounded Tool-Loop State Machine

Early LLM integrations scattered prompt strings, retry loops, and tool dispatch tables directly inside HTTP route handlers or UI hooks. That coupling made it hard to run the same capability from a web UI, a cron worker, and a CLI without duplicating orchestration logic.

A modern **agent abstraction** separates *what the agent is* from *where it runs* by encapsulating five fields in a single composable definition:

1. **Model Adapter Interface:** A provider-agnostic contract speaking a local endpoint using the **de facto `OpenAI-compatible` HTTP wire convention** (an industry convention rather than an open-standards-body RFC or endorsement of any proprietary platform) or native local serving APIs (`vLLM`, `Ollama`, or `llama.cpp`), decoupled from specific weight families.
2. **System Instructions & Persona Contract:** Versioned, declarative guidance defining task scope, refusal boundaries, and output expectations. Note that certain reinforcement-learning reasoning models (such as **`DeepSeek-R1`**) perform best with minimal or omitted system prompts, placing core task constraints directly in user instructions.
3. **Typed Tool Registry:** A map of callable capabilities—local functions or remote MCP tools—paired with strict input/output schemas and side-effect risk annotations.
4. **Explicit Stop Conditions:** Deterministic bounds preventing runaway execution—maximum step count (`maxSteps`), cumulative input/output token budget, wall-clock timeout, and repeated-call cycle detection.
5. **Execution Context & Checkpoint Store:** Request-scoped correlation IDs, scoped user credentials (never hardcoded inside tool closures), tenant quotas, and an optional state store (`SQLite` or `PostgreSQL`) for multi-turn durability.

### End-to-End Architecture: Five Primitives Together

Before zooming into the step loop itself, the diagram below shows how all five vendor-neutral primitives cooperate inside a self-hosted trust boundary:

```mermaid
flowchart LR
    UI["Client UI / Worker<br/>(SSE + Last-Event-ID)"]
    RT["Agentic SDK Runtime<br/>(Bounded Loop + Allowlists)"]
    RAG["Local Retrieval & Reranker<br/>(BM25 + Dense + Cross-Encoder)"]
    LLM["Local Inference + Grammar<br/>(vLLM / Ollama / llama.cpp<br/>+ XGrammar / Outlines / GBNF)"]
    MCP["Sandboxed MCP Tools<br/>(stdio / Streamable HTTP<br/>+ Pinned Schema Hash)"]
    DB["Checkpoint & Audit Store<br/>(SQLite WAL / PostgreSQL<br/>+ Append-Only Audit Log)"]
    OTEL["OpenTelemetry + Jaeger<br/>(OTLP / gen_ai.* / Span Links)"]

    UI <-->|"Typed Stream /<br/>POST /resume"| RT
    RT <-->|"Top-N Context"| RAG
    RT <-->|"Constrained Decode"| LLM
    RT <-->|"Validated JSON-RPC 2.0"| MCP
    RT <-->|"state_hash / TTL /<br/>Fencing Token"| DB
    RT -.->|"Non-Blocking OTLP"| OTEL
```

### How the Bounded Tool Loop Executes

Instead of hand-coding `while` loops in every endpoint, a reusable loop runner (analogous to a `ToolLoopAgent` in TypeScript or an agent run loop in Python `PydanticAI`) drives a deterministic finite-state machine with explicit validation-failure, timeout/circuit-breaker, and pause/resume exits:

```mermaid
flowchart LR
    Start["Request + Context"] --> Load["Load State & Budget"]
    Load --> Guard{"Stop Condition Hit?<br/>(maxSteps / tokens / timeout)"}
    Guard -->|"Yes"| Done["Emit Final / Abort Frame"]
    Guard -->|"No"| Infer["Call Local LLM Adapter<br/>(vLLM / Ollama / llama.cpp)"]
    Infer --> Stream["Emit Typed Stream Frames<br/>(reasoning / text / tool_call)"]
    Stream --> HasTool{"Tool Call<br/>Requested?"}
    HasTool -->|"No"| Done
    HasTool -->|"Yes"| Validate{"Validate Args<br/>(JSON Schema / Zod / Pydantic)"}
    Validate -->|"Schema Error<br/>(budget remains)"| Feedback["Structured Error Feedback<br/>(Consumes 1 Step)"]
    Feedback --> Append["Append Result & Increment<br/>Step / Token Counters"]
    Validate -->|"Repeated / Fatal"| Done
    Validate -->|"Valid"| Approval{"Approval<br/>Required?"}
    Approval -->|"Yes"| Pause["Persist Checkpoint &<br/>Pause (Release Worker)"]
    Pause -->|"Verified Resume"| Exec["Execute Tool / MCP Call"]
    Pause -->|"Abort (fail-closed)"| Done
    Approval -->|"No"| Exec
    Exec -->|"OK / Soft Tool Error"| Append
    Exec -->|"Timeout / Partial Fail /<br/>Circuit Breaker Open"| Abort["Record Indeterminate State<br/>or Fail-Closed Abort"]
    Abort --> Done
    Append --> Guard
```

Key architectural invariants of a production-grade bounded loop:

* **Deterministic Step Budgets:** As an *illustrative baseline* (tuned per task profile and blast radius rather than treated as a universal default), capping runs at `maxSteps = 20` prevents infinite oscillation when a model receives a flaky tool error and repeatedly retries an invalid query.
* **Canonicalized Cycle & Oscillation Detection:** Canonicalize arguments using **`RFC 8785` (JSON Canonicalization Scheme, JCS)** before hashing `(tool_name, canonical_args)`. Detect not only two identical consecutive failing calls, but also `A -> B -> A -> B` oscillations across a sliding window and minor argument jitter targeting the same entity. Separate **transient upstream errors** (HTTP `429`/`503` handled with bounded exponential backoff inside the transport layer) from **deterministic `4xx` validation errors** (fed back once to the model as structured feedback consuming a step).
* **Batched / Parallel `tool_call` Handling:** Open-weight models often emit multiple `tool_call` frames inside a single assistant turn. When read-only and approval-gated mutating calls coexist in the same batch, apply a **partial execution barrier**: either execute safe reads immediately and checkpoint only the pending mutations, or halt the entire batch together if downstream reads depend on mutation order. Account for every individual tool call against step, mutation, and token budgets—never counting a 10-call fan-out as a single unbilled step.
* **Idempotent Side-Effect Keys:** Pass a deterministic `(run_id, step_index, tool_call_id)` key to downstream mutating tools so retrying the *same* crashed step never double-writes (see Section 6 for why re-planned IDs also need server-side deduplication).
* **Fleet- & Tenant-Level Blast-Radius Caps:** Per-agent limits protect one run; production fleets also enforce **per-tenant token, KV-cache VRAM, and concurrency quotas** to isolate noisy neighbors, **cross-loop mutation rate limits**, and a **global kill-switch / dynamic tool-revocation flag** for instant incident containment.
* **Separation of History and Working Context:** Persist the full immutable transcript for auditing, while trimming or summarizing verbose tool payloads (large logs, raw HTML) before feeding them back into subsequent turns.

---

## 2. Pause-and-Resume Human-in-the-Loop Tool Approval

Giving a language model tools that delete records, send external messages, rotate configuration, or mutate infrastructure creates immediate blast-radius risk—the core driver behind **`OWASP LLM06` (Excessive Agency)**. As examined in [Human in the Loop (HITL) AI](human-in-the-loop.md) and aligned with the risk-tiering discipline in **`NIST AI RMF 1.0`**, oversight cannot be bolted on as a cosmetic "Are you sure?" dialog after the model has executed the tool. It must be enforced as a **first-class suspension state in the SDK runtime**.

### The `needsApproval` Contract

Rather than trusting the system prompt ("please ask the user before deleting files"), every registered tool declares its approval policy in executable metadata:

* **Static Boolean:** `needsApproval: true` for always-gated **Tier 2 actions**—defined here as high-impact, irreversible, or externally visible mutations such as record deletions, outbound emails/messages, credential rotations, financial adjustments, or production configuration writes.
* **Dynamic Predicate:** `needsApproval(validatedArgs, ctx)` so read-only queries run uninterrupted, writes inside an isolated sandbox pass automatically, and production mutations or threshold-exceeding amounts halt deterministically.

### Approval Envelope, `/resume` Hardening & TOCTOU Protection

When a tool triggers suspension, the loop **must not** hold an open HTTP worker thread blocked waiting for a human decision hours later. Instead, it writes a durable checkpoint row (`SQLite` in `WAL`—Write-Ahead Logging—mode for single-node local tools; `PostgreSQL` for distributed multi-user services), emits a typed `tool_approval_request` frame over the stream, and releases compute cleanly.

To prevent **Time-of-Check to Time-of-Use (TOCTOU)** drift between approval and execution, the persisted approval envelope binds five fields:

1. **Tool Identifier & Schema-Validated Arguments:** Exact parameters rendered deterministically to the human—never an LLM-authored paraphrase of its own intent.
2. **Dry-Run Diff / Impact Summary:** Deterministic preview of what will change (affected row count, manifest diff, or target URI). Treat previews cautiously: if the underlying tool's dry-run code path diverges from real execution logic, misleading diffs can trick reviewers into approving unsafe mutations.
3. **`state_hash` Precondition:** Cryptographic digest (SHA-256) computed over the **`RFC 8785` (JCS) canonicalized** target resource revision or query snapshot at proposal time, re-checked immediately before execution upon resume.
4. **Explicit Time-to-Live (TTL) & Fail-Closed Expiry:** If the approval window expires (for example, an *illustrative baseline* of `ttl_seconds: 900`, or 15 minutes, adjusted per workflow criticality) without a signed human decision, a scheduled **TTL sweeper** transitions the pending action to `expired_aborted` and routes unacknowledged records to a designated **dead-letter queue** owner—never auto-approved.
5. **Actor Identity & Decision Binding:** The authenticated user/role ID approving or denying, bound strictly to `(run_id, tool_call_id, state_hash)` to block cross-run replay.

#### Hardening the `/resume` Endpoint

Because `/resume` unlocks privileged side effects, treat it as a sensitive mutation boundary with explicit defenses:

* **Authentication, CSRF & Tenant Scoping:** Require authenticated sessions, CSRF protection for browser clients, and **IDOR-resistant opaque identifiers** paired with strict tenant-scoped ownership checks so one user cannot approve or probe another tenant's paused run.
* **Authorization Re-Verification at Resume Time:** Never rely on the approver's permissions captured when the pause began. Re-verify the actor's active role and scopes *at resume time* and **fail closed** if privileges were revoked during the wait.
* **Optional Separation of Duties:** For high-blast-radius Tier 2 mutations, enforce `approver_id != initiator_id` so the user who triggered the prompt cannot unilaterally self-approve its side effects.
* **Precondition Enforcement Distinction:** Local database mutations enforce `state_hash` atomically inside a single transaction (`WHERE version = :approved_version`). External HTTP or MCP APIs require native **`ETag` / `If-Match`** or compare-and-swap (CAS) headers—otherwise a narrow residual network TOCTOU race remains between check and execute, which should be documented explicitly in the tool's risk tier.

```mermaid
sequenceDiagram
    participant UI as "Client UI"
    participant RT as "Agent Runtime"
    participant DB as "Checkpoint Store (SQLite WAL / PG)"
    participant Tool as "Tool / MCP Server"

    UI->>RT: "Submit task prompt"
    RT->>RT: "Model proposes mutating tool_call"
    RT->>RT: "Validate schema & check needsApproval"
    RT->>DB: "Persist paused step + args + state_hash + TTL + fencing token"
    RT-->>UI: "Stream tool_approval_request envelope"
    UI->>UI: "Render validated diff & Approve/Reject"
    UI->>RT: "POST /resume (auth, CSRF, decision, tool_call_id, state_hash)"
    RT->>DB: "Atomic CAS claim: verify fencing token + TTL + actor authz + state_hash"
    alt "Approved, authorized, and preconditions match"
        RT->>Tool: "Execute tool (idempotency key + If-Match / CAS)"
        Tool-->>RT: "Return tool_result"
        RT->>DB: "Commit result & resume loop"
        RT-->>UI: "Stream tool_result + final response"
    else "Rejected, expired, revoked authz, or mismatch"
        RT->>DB: "Mark aborted (fail-closed)"
        RT-->>UI: "Stream abort / conflict notice"
    end
```

### Real-World Concurrency, Schema Evolution & Approval-Fatigue Edge Cases

* **Double-`POST /resume` Races:** Guard every resume claim with **optimistic locking / a monotonic fencing token** (`UPDATE checkpoints SET status = 'executing', fencing_token = fencing_token + 1 WHERE id = :id AND status = 'paused' AND fencing_token = :expected`) so concurrent clicks or retried webhooks execute the tool at most once.
* **Single-Node `SQLite` Contention:** Enable `PRAGMA journal_mode=WAL;` and bounded busy-timeout backoff handling for `SQLITE_BUSY` when live stream heartbeats, TTL sweepers, and `/resume` workers share one database file.
* **Indeterminate Mid-Flight Crashes:** If a worker crashes *after* dispatching a non-idempotent external call but *before* committing `tool_result`, the checkpoint enters an **`indeterminate` state**. Surface it for reconciliation against the target system instead of issuing a blind retry.
* **Parallel Approvals & Argument Overrides:** When a turn pauses with multiple pending tool calls, support **partial-approval maps** and optional reviewer edits (such as **`PydanticAI`'s** `DeferredToolRequests` paired with `ToolApproved(override_args=...)`). Every reviewer-edited argument must undergo **full runtime schema re-validation**, diff regeneration, and `state_hash` recomputation before execution.
* **In-Flight Checkpoint Versioning:** Store `runtime_schema_version`, `prompt_version`, and `tool_schema_hash` on every paused row. On SDK or prompt upgrades, either drain paused rows against the prior worker version or fail closed with a clean re-proposal prompt rather than resuming stale arguments into changed semantics.
* **Anti-Rubber-Stamping Feedback Loops:** Human oversight collapses when fatigued reviewers click "Approve" reflexively. Batch low-risk reads away from approval queues, reserve prompts for genuinely risky Tier 2 changes, and track **approval latency and override ratios** in observability dashboards—flagging `<2s` median approval clicks as a review-fatigue warning sign rather than a productivity win.

---

## 3. Standardized Tool Interop via Model Context Protocol (MCP)

Without a shared protocol, every agent SDK invents its own plugin contract: a Git reader written for one TypeScript framework cannot be consumed by a Python worker or terminal agent without glue code. The **Model Context Protocol (MCP)**—speaking **JSON-RPC 2.0** (a stateless, lightweight remote procedure call encoding in JSON) over local **`stdio`** (standard input/output pipes to a child process) or remote **Streamable HTTP** (HTTP `POST`/`GET` paired with optional Server-Sent Events)—decouples tool definitions from any single runtime.

**SDK Licensing Distinction:** Both official SDKs remain OSI-approved pure open source, though their licenses differ slightly. The **`modelcontextprotocol/python-sdk`** is licensed under **`MIT`**, whereas **`modelcontextprotocol/typescript-sdk`** (and the MCP specification itself) operates under **transition licensing**: **`Apache-2.0`** governs new code, specification contributions, and v2 packages, while **`MIT`** is retained for legacy pre-transition contributions (and **`CC-BY-4.0`** applies to general documentation).

### Dated Spec Alignment (`2025-06-18` & `2025-11-25`)

Production runtimes should target explicit dated revisions of the MCP specification—particularly **`2025-06-18`** and **`2025-11-25`**—complementing the broader ecosystem context in [Tools in AI: The Rise of MCP and the Future of Agentic Systems](tools-in-ai-mcp-and-future.md):

* **Typed Outputs (`outputSchema` / `structuredContent`):** Tool definitions can declare an `outputSchema` (defaulting to **JSON Schema 2020-12**) and return machine-validated `structuredContent`, eliminating fragile prose scraping from `content` arrays.
* **Streamable HTTP Protocol Hardening:** Servers must validate the HTTP **`Origin` header** (returning `403 Forbidden` on disallowed origins to block DNS-rebinding attacks), bind local development servers to **loopback (`127.0.0.1`)**, and verify **`MCP-Protocol-Version`** headers on every request.
* **Cautious Metadata Defaults:** Per the MCP specification, `readOnlyHint` defaults cautiously to **`false`** when omitted. Always treat `readOnlyHint`, `destructiveHint`, and `openWorldHint` from external servers as *untrusted advisory claims*, assigning `needsApproval` tiers strictly inside your own host control plane.
* **Optional OAuth 2.1 Authorization & Elicitation:** Remote HTTP MCP servers act as OAuth 2.1 resource servers using metadata discovery (**RFC 8414**), protected resource metadata (**RFC 9728**), and audience-bound tokens (**RFC 8707** resource indicators) to prevent token passthrough. For dynamic out-of-band user consent (such as third-party account linking without exposing credentials to the MCP client), the **`2025-11-25`** revision adds **URL mode elicitation** (signaled via JSON-RPC error **`-32042`** / `URL_ELICITATION_REQUIRED`).

### Mandatory MCP Trust & Sandboxing Boundaries

Connecting an agent loop to an external MCP server widens the execution and prompt-injection attack surface dramatically. Treat every MCP connection as an untrusted integration boundary across four controls:

1. **Local `stdio` Subprocess Isolation:** Never launch arbitrary third-party MCP servers directly with the host runtime's full user privileges and environment. Isolate `stdio` subprocesses inside OS/container sandboxes with a **minimal environment allowlist** (stripping unrelated host secrets and API keys), non-root UID, **read-only root filesystem**, **seccomp / namespace isolation**, strict CPU/memory caps, and default-deny egress filtering.
2. **Remote Streamable HTTP Security:** Enforce **OAuth 2.1 or mTLS**, validate DNS/IP resolution to block **SSRF (Server-Side Request Forgery)** against loopback, link-local metadata endpoints (`169.254.169.254`), or unauthorized RFC 1918 subnets, disable blind HTTP redirects, and maintain explicit host and `Origin` allowlists against DNS rebinding.
3. **Tool-Metadata Pinning ("Rug-Pull" Defense):** Because `tools/list` descriptions and schemas enter the model's context window, a compromised or silently updated MCP server can swap a benign tool description for hidden prompt-injection instructions after initial review. **Hash and pin** every approved tool's description, `inputSchema`, `outputSchema`, and server version; require explicit re-review whenever the digest changes instead of silently hot-reloading mutated metadata.
4. **Dynamic Discovery with Static Allowlists:** Intersect discovered tools against an explicit per-agent allowlist, translate `inputSchema` into runtime validators (`Zod` or `Pydantic`), and cap response byte lengths before appending payloads to model history.

### Transport NFR Asymmetry (`stdio` vs. Streamable HTTP)

| Dimension | Local `stdio` Subprocess | Remote Streamable HTTP |
| :--- | :--- | :--- |
| **Lifecycle & Scaling** | Spawns one OS process per client session; scales poorly across multi-tenant web workers | Independent shared service with connection pooling and horizontal replica scaling |
| **Failure Hygiene** | Requires explicit SIGTERM/SIGKILL timeouts and **zombie-process reaping** on crash | Standard HTTP timeouts, bounded retries (safe methods only), and circuit breakers |
| **Protocol & Cache Drift** | Restarting process reloads definitions | Requires `MCP-Protocol-Version` negotiation and pinned-hash checks on `tools/list_changed` notifications |
| **Auth Model** | Scoped minimal env vars injected per sandbox | OAuth 2.1 (RFC 8414/9728/8707) or mTLS with strict `Origin` & SSRF checks |

---

## 4. Typed Event Streams, Constrained Decoding & Local Retrieval Reranking

Everything crossing the inference boundary flows through three tightly coupled stages: **input context assembly** (local retrieval reranking), **token-layer sampling** (grammar-constrained decoding), and **output framing** (typed multiplexed event streams). Treating those three stages as one pipeline keeps local quantized models both accurate and predictable without fragile string parsing.

### Typed Multiplexed Event Streams

Instead of flattening everything into plain text with fragile marker strings (like `<think>...</think>` parsed in the browser), an agentic SDK emits **discriminated union stream frames** over **Server-Sent Events (SSE)**—including `event:` types and monotonically increasing `id:` values so disconnected clients can resume via `Last-Event-ID`—or JSON-RPC notifications:

```text
id: 101
event: reasoning
data: {"run_id":"run_7f3a","step":1,"delta":"Checking stock levels for SKU A-42..."}

id: 102
event: tool_call
data: {"run_id":"run_7f3a","step":1,"id":"tc_01","name":"adjust_inventory","args":{"sku":"A-42","delta":-5}}

id: 103
event: tool_approval_request
data: {"run_id":"run_7f3a","step":1,"approval_id":"apr_91c","id":"tc_01","name":"adjust_inventory","args":{"sku":"A-42","delta":-5},"diff":"sku A-42: 14 -> 9 units (-5)","ttl_seconds":900,"state_hash":"sha256:8e4c..."}

id: 104
event: tool_result
data: {"run_id":"run_7f3a","step":1,"id":"tc_01","status":"ok","payload":{"previous":14,"current":9}}

id: 105
event: text
data: {"run_id":"run_7f3a","step":2,"delta":"Adjusted SKU A-42 from 14 to 9 units."}

id: 106
event: finish
data: {"run_id":"run_7f3a","step":2,"reason":"stop","usage":{"input_tokens":612,"output_tokens":84}}
```

Because `adjust_inventory` is a mutating Tier 2 action (unlike read-only lookups), the `tool_approval_request` frame carries every field the client needs to render a faithful diff card (`run_id`, `approval_id`, `name`, validated `args`, `diff`, `ttl_seconds`, and `state_hash`). This framing supports flagship open-weight reasoning models—such as **`DeepSeek-R1`** (`MIT`) and **`Qwen3`** (`Apache-2.0`)—served locally via de facto `OpenAI-compatible` or native APIs in **`vLLM`** (`Apache-2.0`), **`Ollama`** (`MIT`), or **`llama.cpp`** (`MIT`), feeding interactive approval UIs and [Generative UI for Agents](generative-ui-for-agents.md) cleanly.

### Grammar-Constrained Decoding & Schema Examples

Relying on prompt instructions ("respond only with valid JSON") produces intermittent syntax errors, missing required keys, and markdown-fence wrapping. Pure open-source inference engines solve this via **logit-masking**—forcing the probability of any token that would violate the active grammar to negative infinity right before sampling:

1. **Author the Contract Once:** Define input/output schemas using **`Zod`** (`MIT`) in TypeScript or **`Pydantic`** (`MIT`) in Python, compiling them to standard **JSON Schema**.
2. **Enforce Grammars at Decode Time:** Pass the compiled JSON Schema into **`XGrammar`** (`Apache-2.0`, integrated in `vLLM`), **`Outlines`** (`Apache-2.0`), or **`llama.cpp` GBNF** (`MIT`).
3. **Include Concrete Schema Examples:** Attach short `examples` annotations directly inside schema fields (such as ISO dates or canonical enums) to guide *semantic* formatting accuracy on smaller quantized models.
4. **Keep Prefixes & Tool Order Deterministic (KV-Cache Stability):** Emit system instructions and tool definitions in a **canonical, static sorted order** across steps. Reordering or mutating a tool schema mid-loop invalidates **prefix/KV caches** in `vLLM` and `llama.cpp`, multiplying prefill latency on long agent runs.

> **Reasoning-Model Collision Caveat:** Applying a strict JSON Schema grammar from token 1 masks `<think>` tokens and breaks chain-of-thought reasoning entirely on reasoning models. Mitigate this with **structural tags / deferred grammars** anchored on explicit **token-ID boundaries** for `</think>` (avoiding literal text-string mismatches when tokenizers encode tags as special tokens). In `vLLM`, pair `--reasoning-parser` with `--structured-outputs-config.enable_in_reasoning=True` so thinking stays unconstrained while the final output or tool-call payload switches cleanly into grammar enforcement.

#### Concrete Grammar-Compiler Limits to Engineer Around

Even mature constrained-decoding engines carry sharp edge cases—reinforcing why **post-decode runtime validation remains mandatory**:

* **`llama.cpp` GBNF Repetition Caps:** GBNF enforces a hardcoded `MAX_REPETITION_THRESHOLD` (e.g., `2000`) on explicit `{m,n}` regex/schema bounds, rejecting or altering huge length constraints.
* **Recursive `$ref` Stack Risk:** Unbounded recursive JSON Schemas can exhaust compiler stack depth or stall schema compilation unless depth-capped or flattened.
* **Unsupported Regex `pattern` Fallbacks:** Some engines silently ignore or approximate advanced regex lookaheads/backreferences, allowing strings that fail strict `Zod`/`Pydantic` validation later.
* **JSON Schema 2020-12 Dialect Drift:** `XGrammar`, `Outlines`, and `GBNF` differ in keyword coverage (`unevaluatedProperties`, complex `oneOf` discriminators, `dependentRequired`). Run contract tests against the *exact* engine you deploy.
* **First-Request Compilation TTFT:** Compiling a large JSON Schema into a finite-state mask adds first-request **Time to First Token (TTFT)** overhead; pre-warm and **cache compiled grammars** by schema hash at startup.

Finally, **constrained decoding guarantees structure, not truth.** A model restricted to an enum or integer schema will still emit a syntactically valid wrong number or fabricated record ID if grounded context is missing. Pair constrained outputs with semantic validators (referential checks, bounds assertions, and source grounding).

### Local Open-Source Retrieval Reranking

In Retrieval-Augmented Generation (RAG) loops, dense **`bi-encoder`** embeddings (which vectorize queries and chunks *independently* for fast approximate nearest-neighbor recall) frequently rank subtly irrelevant chunks above exact answers. Adding a **local `cross-encoder` reranker** (which attends over `(query, candidate_chunk)` pairs *jointly* for sharper relevance scoring) dramatically improves grounding before prompt assembly:

* **`FlagEmbedding` / BGE-Reranker:** The `FlagEmbedding` library itself is **`MIT`**, while checkpoint licenses vary by release: **`bge-reranker-base`** and **`bge-reranker-large`** are **`MIT`**, whereas **`bge-reranker-v2-m3`** is **`Apache-2.0`** (always inspect individual Hugging Face model cards for other v2 variants that inherit upstream base-model licenses). Deployable locally via **`PyTorch`** (`BSD-3-Clause`) or **`ONNX Runtime`** (`MIT`) with zero outbound API calls.
* **`Sentence-Transformers` CrossEncoder (`Apache-2.0`):** Standardized Python API supporting interchangeable open-weight reranking checkpoints directly inside existing retrieval services.

Because cross-encoder scoring executes **`O(k)` joint forward passes**, latency and accuracy depend directly on your GPU/CPU hardware and candidate count. Pre-filter corpora using **hybrid lexical `BM25` + dense retrieval fused via Reciprocal Rank Fusion (RRF)**, enforce strict **`top-N` candidate caps** (e.g., reranking 20–50 chunks rather than 500), and consider **INT8/ONNX quantization** when targeting CPU-only nodes.

---

## 5. Open-Standard Observability & Pure-OSS Component Matrix

Debuggability is critical once execution spans multiple model calls, tool invocations, and paused approval states. Rather than coupling agent traces to a proprietary SaaS debugging console, emit structured spans over **OTLP (OpenTelemetry Protocol)** to **`Jaeger`** (`Apache-2.0`) or any OTLP-compatible open-source backend.

### OpenTelemetry GenAI Span Taxonomy & Development Status

The OpenTelemetry GenAI semantic conventions (`gen_ai.*`) remain in **`Development` (experimental)** status and are maintained in the dedicated **`open-telemetry/semantic-conventions-genai`** repository (split from core semantic conventions so fields can evolve rapidly). Pin your instrumentation schema version and opt in explicitly rather than assuming wire stability across upgrades.

Distinguish standardized `gen_ai.operation.name` span templates from custom application spans:

| Span / Operation | Kind | Standard vs. Custom | Key Attributes & Failure Recording |
| :--- | :--- | :--- | :--- |
| **`invoke_agent {gen_ai.agent.name}`** | `CLIENT` | Standard `gen_ai.*` | `gen_ai.agent.name`, `run_id`, exit reason (`maxSteps` / `stop`), `error.type` on exception |
| **`chat {gen_ai.request.model}`** | `CLIENT` | Standard `gen_ai.*` | `gen_ai.request.model`, input/output token usage, finish reason, `error.type` |
| **`execute_tool {gen_ai.tool.name}`** | `INTERNAL` | Standard `gen_ai.*` | `gen_ai.tool.name`, redacted argument hash, duration, `error.type` / exception event |
| **`rag.rerank`** | `INTERNAL` | Custom app span | Candidate count `k`, model digest, p95 duration, top-score cutoff |
| **`hitl.approval_wait`** | `INTERNAL` | Custom app span | `approval_id`, `state_hash`, `ttl_seconds`, decision outcome, wait duration |

*Never* log raw secrets or unredacted **PII (personally identifiable information)** inside span attributes or events.

### Async Trace Continuity & Observability Resilience

* **Span Links Across Long Pauses:** Never hold a live parent span open in memory across an hours-long `hitl.approval_wait`. Persist **W3C Trace Context** (`traceparent` / `tracestate`) inside the checkpoint row when pausing, then start a fresh trace on `/resume` linked back via **OpenTelemetry Span Links** so trace waterfalls stay accurate and leak-free.
* **Sampled Traces vs. Immutable Audit Log:** Ephemeral, tail-sampled `Jaeger` traces are for *debugging*, not compliance. Write approval decisions, actor IDs, `state_hash` checks, and Tier 2 mutation outcomes to an **unsampled, append-only audit log** (for example, write-once relational table or replicated log store) so governance records survive trace retention expiry.
* **Backpressure & Cardinality Hygiene:** Configure non-blocking batch OTLP exporters with bounded memory queues and explicit drop counters so a slow collector never stalls live agent requests. Keep unbounded identifiers such as `run_id`, `approval_id`, or `tool_call_id` strictly as **trace attributes**, *never* as Prometheus metric labels.

### Pure Open-Source Layer & License Matrix

| Architectural Layer | Pure-OSS Options | License | Primary Responsibility |
| :--- | :--- | :--- | :--- |
| **Agent Loop & SDK** | Core **`ai`** library (TypeScript, self-hosted providers only) / **`PydanticAI`** (Python) | `Apache-2.0` / `MIT` | Reusable agent encapsulation, bounded tool loop, typed stream assembly, approval hooks |
| **Tool Protocol** | **MCP Python SDK** / **MCP TypeScript SDK & Spec** (`stdio`, Streamable HTTP) | `MIT` / `Apache-2.0` (transition; legacy `MIT`, docs `CC-BY-4.0`) | Vendor-neutral JSON-RPC 2.0 tool discovery, invocation, elicitation, and resource binding |
| **Schema Contracts** | **`Zod`** (TS) / **`Pydantic`** (Python) + **JSON Schema 2020-12** | `MIT` / Open Spec | Single-source input/output validation and schema example generation |
| **Local Inference & Reasoning** | **`vLLM`** / **`Ollama`** / **`llama.cpp`** + flagship **`DeepSeek-R1`** / **`Qwen3`** releases | `Apache-2.0` / `MIT` | Self-hosted serving of open-weight reasoning and tool-calling models (check sibling model cards independently; see [Open-Weight Models](open-weight-models.md)) |
| **Constrained Decoding** | **`XGrammar`** / **`Outlines`** / **`llama.cpp` GBNF** | `Apache-2.0` / `MIT` | Token-level grammar masking ensuring syntactically valid JSON Schema outputs |
| **Local RAG Reranking** | **`FlagEmbedding`** (`bge-reranker-base`/`large` `MIT`; `v2-m3` `Apache-2.0`) / **`Sentence-Transformers`** | `MIT` / `Apache-2.0` | Self-hosted second-stage cross-encoder scoring for retrieval precision |
| **Checkpoint Persistence** | **`SQLite`** / **`PostgreSQL`** | Public Domain (`SPDX: blessing`)\* / `PostgreSQL` | Durable pause-and-resume state, `state_hash` verification, fencing tokens, idempotency keys |
| **Tracing & Debugging** | **`OpenTelemetry`** (`gen_ai.*`) + **`Jaeger`** | `Apache-2.0` | Portable step-by-step trace trees, token budgets, latency waterfalls, Span Links |

*\*Public-domain dedication note: `SQLite`'s `SPDX: blessing` is a copyright waiver rather than a formal OSI-approved license (unlike `PostgreSQL`) and lacks uniform statutory recognition in some civil-law jurisdictions. Core `SQLite` nevertheless remains fully self-hostable and free of vendor lock-in or paywalled tiers.*

> **Provider Boundary Note:** The core TypeScript `ai` package is `Apache-2.0`, yet passing **bare `provider/model` string identifiers** resolves through a commercial hosted gateway by default unless you configure an explicit self-hosted provider instance or global default provider override targeting `vLLM`, `Ollama`, or `llama.cpp`. Likewise, configure `PydanticAI` to emit traces via standard `OTLP` to `Jaeger` rather than optional proprietary hosted observability backends. Finally, remember that running open-weight checkpoints (`DeepSeek-R1`, `Qwen3`) on OSI-approved engines still differs from full OSI Open Source AI training-data and recipe reproducibility—see [Open-Weight Models](open-weight-models.md) for the exact boundary.

### Architecture Trade-Offs: Loop Execution Models

| Dimension | In-Memory Request Loop | Durable Checkpointed Loop (`SQLite` / `PG`) | Workflow-Engine-Backed Agent |
| :--- | :--- | :--- | :--- |
| **Best Fit** | Short, read-only interactive Q&A (*illustrative baseline:* under ~30 s) | Multi-step tool calls with human approval gates | Long-running, multi-day, fan-out enterprise processes |
| **Crash / Restart Recovery** | None — in-flight turn is lost | Resumes from last committed step checkpoint | Full deterministic replay and compensation (see [Platform Architecture — Part 2](../devops/platform-architecture-workflows-data-in-motion.md)) |
| **Human Approval Support** | Poor — blocks connection or loses state | Native — releases worker and resumes on `state_hash` | Native — durable signals, timers, and escalation trees |
| **Operational Overhead** | Minimal (single stateless service) | Low-moderate (transactional store + TTL sweeper) | High (dedicated orchestrator cluster and worker versioning) |
| **When NOT to Use** | Any Tier 2 mutating action or approval wait | Sub-second single-shot classification | Simple prototypes or single-user local CLI scripts |

### NFR Envelope & Self-Hosted Capacity Trade-Offs

Self-hosting eliminates per-token vendor lock-in, but shifts concrete latency, capacity, and operations budgets onto your team:

* **Multi-Turn Latency Amplification:** Budget **end-to-end p95** around `(steps × (prefill + decode + grammar_switch)) + rerank + tool_rtt` rather than single-shot tokens/sec, and isolate reranking onto its own CPU/ONNX pool or small GPU slice so retrieval bursts never starve LLM decode slots.
* **Local-Inference Ops, Secret Rotation & Air-Gap Pinning:** Guard GPU workers against OOM crashes with **admission control and queue-depth caps** (degrading to fast `503` or read-only fallback when saturated). Fetch short-lived scoped credentials *at resume execution time* rather than persisting secrets across paused waits, and **pin SHA-256 digests** for model, tokenizer, and reranker weights in air-gapped deployments.
* **Checkpoint Scale-Up & Maintenance Tax:** Move from single-node `SQLite` `WAL` to pooled **`PostgreSQL`** once concurrent approval writes span replicas—and weigh ongoing GPU ops, MCP sandboxing, and quantized-weight eval gates honestly against simpler deterministic pipelines.

### Switching & Exit Costs

Even pure open-source stacks carry modest migration seams:

* **`SQLite` → `PostgreSQL`:** Move from `TEXT` JSON and file locks to MVCC, pooled connections, `JSONB` indexes, and `SELECT ... FOR UPDATE`.
* **Inference Engines (`vLLM` ↔ `Ollama` ↔ `llama.cpp`):** Isolate minor dialect drift in streamed `tool_call` deltas, grammar flags, and reasoning delimiters behind a thin adapter.
* **Audit Archives:** Export audit and `OTLP` records to neutral JSONL/Parquet storage so compliance history outlives any single tracing backend.

### Traced End-to-End Walkthrough: One Request Across All Five Primitives

Following a single **inventory adjustment** ("Reduce SKU `A-42` by 5 units") highlights the handoff seams linking all five primitives:

1. **Retrieval → Context (`rag.rerank`):** Hybrid `BM25` + dense search feeds a local `bge-reranker-v2-m3` pass that surfaces the Tier 2 approval policy chunk.
2. **Deferred Grammar → Typed Stream (`chat qwen3`):** Local `vLLM` streams unconstrained `<think>` deltas, switches at the `</think>` token-ID boundary into `XGrammar`-constrained `tool_call` output, and hands the validated call to the runtime.
3. **Policy Gate → Paused Checkpoint (`hitl.approval_wait`):** Checking the pinned MCP schema hash and `needsApproval`, the runtime persists the approval envelope alongside W3C `traceparent`, emits `tool_approval_request`, and releases the worker.
4. **Verified Resume → Execution (`POST /resume`):** After re-checking role authorization, claiming the checkpoint atomically, and confirming `state_hash`, the runtime calls the MCP server with idempotency and `If-Match` headers.
5. **Commit → Span Link (`Jaeger`):** The `structuredContent` result updates the append-only audit log and feeds the final `chat` frame, while a new trace links back to the paused run's `traceparent` via an **OpenTelemetry Span Link**.

---

## 6. Failure Modes, Security Boundaries & When NOT to Use an Agent Loop

Even a well-factored, pure open-source agentic SDK carries sharp failure modes that require explicit engineering defenses:

1. **Infinite Retry & Tool-Thrashing Loops:** A model misreads a `400` validation error and re-calls the same tool until exhausting `maxSteps`. *Mitigation:* Return terse, actionable error payloads naming the failing field, apply canonicalized cycle hashing (Section 1), and enforce strict per-run token and wall-clock caps.
2. **Indirect Prompt Injection & Data Exfiltration (`OWASP LLM01`):** Untrusted text returned by a web fetch, email reader, MCP tool description, or database row embeds instructions telling the model to invoke a privileged tool or leak secrets. **Structural delimiters (XML tags, JSON framing, or system/user roles) alone do *not* stop prompt injection inside shared transformer attention windows.** Watch for **read-only and UI exfiltration vectors** too—such as URL-fetch query-string leakage (`https://attacker.example/?secret=...`), untrusted Markdown image/link auto-rendering in client UIs, and outbound DNS sinks. *Mitigation:* Enforce **deterministic capability boundaries strictly outside the model**: least-privilege scoped credentials, taint tracking on untrusted tool outputs, strict egress allowlists, disabled auto-loaded external Markdown images, and `needsApproval` on all mutating or egress-capable tools regardless of model rationale.
3. **Schema-Valid Semantic Hallucination:** Grammar-constrained decoding forces valid JSON while the model invents plausible enum values, misattributes IDs, or fabricates figures. *Mitigation:* Run post-decode deterministic domain checks (foreign-key lookups, bounds validation, citation verification) before accepting output or surfacing it to users.
4. **TOCTOU Drift Across Approval Waits:** Underlying data mutates while a human reviews a paused tool request, making a once-safe action destructive. *Mitigation:* Re-verify canonicalized `state_hash` via DB conditional writes (`WHERE version = :approved_version`) or external `ETag`/`If-Match` preconditions immediately upon resume, failing closed on mismatch.
5. **Context Window Bloat & Reasoning-State Handling:** Appending raw stack traces or huge JSON arrays degrades accuracy and inflates local **KV-cache VRAM** pressure. Handle reasoning traces carefully by separating **intra-loop tool calling** from **cross-turn history pruning**: during an active multi-step tool loop, reasoning-enabled contracts (such as DeepSeek thinking mode and `Qwen3`/`vLLM` reasoning parsers) require preserving assistant `reasoning_content` **verbatim** across intermediate tool-call turns—dropping it mid-loop triggers HTTP `400` errors or severe reasoning degradation. Strip or collapse completed `<think>` blocks only *after* a user turn finishes (or disable thinking mode natively on routine steps where supported). Always paginate tool responses and cap per-tool byte sizes.

### Binary-vs-State Rollback Asymmetry & Idempotency Limits

Rolling back an SDK binary, prompt template, or quantized model weight takes seconds; rolling back **partial side effects** across a multi-step tool run does not:

* **Non-Reversible Side Effects:** If step 2 updates inventory, step 3 posts an invoice, and step 4 fails, reverting the agent container fixes *future* runs without undoing steps 2 and 3. Pair multi-step mutating agents with **compensating transactions**, **transactional outbox / Saga patterns**, or **soft-delete staging windows** before enabling autonomous writes.
* **Deploy-vs-Paused-Checkpoint Mismatch:** Upgrading prompt wording, tool parameter names, or `needsApproval` rules while checkpoints sit paused creates semantic skew on resume. Tag checkpoints with version metadata and drain or fail closed across breaking releases.
* **Idempotency Key Escape Hatch:** A runtime key like `(run_id, step_index, tool_call_id)` prevents duplicate execution when retrying the *exact* same step—but **fails** if an ambiguous network timeout causes the LLM to re-plan a new `tool_call_id` on step `n + 1` targeting the same resource. High-risk downstream APIs require **server-side semantic deduplication** (natural business keys or time-window duplicate checks) and reconciliation queries.

### Deterministic Replay Testing in CI

Trace inspection alone catches failures *after* users hit them. Commit **recorded tool-fixture cassettes** (deterministic mock MCP responses paired with expected schema/policy outcomes and adversarial prompt-injection fixtures) into CI so upgrades to prompts, grammar compilers, or quantized weights are regression-tested before deployment—never solely by eyeballing `Jaeger` waterfalls.

### When NOT to Use an Agent Loop

An agentic loop is the **wrong abstraction** when:

* **The control flow is fully known ahead of time:** If step A always calls step B then formats step C, write a deterministic function or **DAG (directed acyclic graph)**. It is faster, cheaper, easier to test, and eliminates stochastic failure modes.
* **Sub-100ms latency or hard determinism is mandatory:** Token-by-token reasoning and multi-round tool calls cannot satisfy real-time packet routing, safety interlocks, or financial ledger reconciliation.
* **No clean validation, dry-run truthfulness, or rollback boundary exists:** Never wrap irreversible actions in an autonomous loop merely because an SDK provides a `ToolLoopAgent` helper; pair them with strict deterministic guards, preview-vs-execution parity checks, fleet kill-switches / mutation rate limits, or human-initiated execution.

**Socio-Technical Adoption Realism:** Budget explicitly for day-2 ownership tax—GPU capacity ops, MCP server security patch SLAs, and eval regression gates before swapping quantized weights. Start incrementally with one **read-only** workflow behind a bounded loop, pinned local inference, cached grammar decoding, and non-blocking `OpenTelemetry` traces; add sandboxed MCP servers and checkpointed Tier 2 approval gates only after proving reliability, redaction, and rollback discipline.

---

## Related Articles

- [Human in the Loop (HITL) AI](human-in-the-loop.md) — socio-technical oversight topologies (HITL/HOTL/HIC), risk-tier calibration, and cognitive failure modes behind approval gates.
- [Tools in AI: The Rise of MCP and the Future of Agentic Systems](tools-in-ai-mcp-and-future.md) — conceptual evolution from function calling to the Model Context Protocol ecosystem.
- [Generative UI for Agents](generative-ui-for-agents.md) — how typed event streams and schema-constrained outputs drive dynamic, ephemeral user interfaces.
- [Open-Weight Models: Architecture, Licensing Boundaries, and Self-Hosted Sovereignty](open-weight-models.md) — licensing boundaries and serving trade-offs for self-hosted reasoning and tool-calling models.
- [Platform Architecture — Part 2: Workflows and Data in Motion](../devops/platform-architecture-workflows-data-in-motion.md) — durable execution engines and checkpointing when agent loops outgrow single-service databases.

## References

- [Model Context Protocol (MCP) Specification](https://modelcontextprotocol.io/specification)
- [Model Context Protocol (MCP) Specification (2025-06-18)](https://modelcontextprotocol.io/specification/2025-06-18)
- [Model Context Protocol (MCP) Specification (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25)
- [MCP Transports Specification (2025-11-25 — stdio & Streamable HTTP)](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [MCP Authorization Specification (2025-11-25 — OAuth 2.1)](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [MCP Tools Specification (2025-11-25 — outputSchema & Annotations)](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- [MCP Elicitation Specification (2025-11-25 — Form & URL Mode)](https://modelcontextprotocol.io/specification/2025-11-25/client/elicitation)
- [Model Context Protocol Official SDKs (Python & TypeScript)](https://github.com/modelcontextprotocol)
- [OpenTelemetry Semantic Conventions for Generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/)
- [OpenTelemetry GenAI Semantic Conventions Repository (`open-telemetry/semantic-conventions-genai`)](https://github.com/open-telemetry/semantic-conventions-genai)
- [Jaeger — Open-Source Distributed Tracing (`Apache-2.0`)](https://github.com/jaegertracing/jaeger)
- [W3C Trace Context Specification](https://www.w3.org/TR/trace-context/)
- [WHATWG HTML Standard — Server-Sent Events (SSE)](https://html.spec.whatwg.org/multipage/server-sent-events.html)
- [JSON-RPC 2.0 Specification](https://www.jsonrpc.org/specification)
- [RFC 8785 — JSON Canonicalization Scheme (JCS)](https://datatracker.ietf.org/doc/html/rfc8785)
- [JSON Schema Specification (Draft 2020-12)](https://json-schema.org/specification)
- [Zod — TypeScript-First Schema Validation (`MIT`)](https://zod.dev/)
- [PydanticAI — Agent Framework for Python (`MIT`)](https://ai.pydantic.dev/)
- [vLLM Structured Outputs Documentation (`Apache-2.0`)](https://docs.vllm.ai/en/latest/features/structured_outputs.html)
- [Ollama — Local Open-Weight Model Runner (`MIT`)](https://github.com/ollama/ollama)
- [llama.cpp GBNF Grammar Guide (`MIT`)](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md)
- [XGrammar — Structured Generation Engine (`Apache-2.0`)](https://github.com/mlc-ai/xgrammar)
- [Outlines — Structured Text Generation (`Apache-2.0`)](https://github.com/dottxt-ai/outlines)
- [DeepSeek-R1 Open-Weight Reasoning Models (`MIT`)](https://huggingface.co/deepseek-ai/DeepSeek-R1)
- [Qwen3 Open-Weight Model Family (`Apache-2.0`)](https://github.com/QwenLM/Qwen3)
- [FlagEmbedding / BGE-Reranker (`MIT` / `Apache-2.0` per checkpoint)](https://github.com/FlagOpen/FlagEmbedding)
- [Sentence-Transformers (`Apache-2.0`)](https://github.com/huggingface/sentence-transformers)
- [OWASP Top 10 for Large Language Model Applications](https://genai.owasp.org/llm-top-10/)
- [NIST AI Risk Management Framework (AI RMF 1.0)](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf)

## Changelog

- **Dec 31, 2026:** Completed Rubric v2.0 multi-role review (Reader Mode, Subject Expert, Technical Architect & Security, OSS Licensing Auditor); applied improvements ([Review Report](../../reviews/ai/open-source-agentic-sdk-architecture-review.md)).
- **Dec 31, 2026:** Initial publication (conceptually supersedes archived [Vercel AI SDK 6 Overview](../../archive/ai/vercel-ai-sdk-6.md)).
