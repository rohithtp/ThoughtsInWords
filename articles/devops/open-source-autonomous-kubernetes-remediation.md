# Open-Source Autonomous Kubernetes Remediation: Local Inference, Incident Memory, and GitOps Guardrails

**Date:** December 8, 2026
**Last Updated:** December 19, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/devops/open-source-autonomous-kubernetes-remediation-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

Traditional Kubernetes on-call rotations trap engineers in repetitive Tier-1 toil: waking up to an alert, pulling pod descriptions and container logs, correlating metrics, checking whether a similar `CrashLoopBackOff` happened last month, and applying a routine runbook fix. Early "autonomous watcher" scripts tried to remove that toil by wiring proprietary SaaS LLM CLIs inside privileged `CronJob` loops to hotfix live clusters directly—breaking data sovereignty, bypassing declarative source control, and turning probabilistic model mistakes into immediate production outages.

A resilient, pure open-source alternative separates **autonomous incident investigation** from **policy-gated remediation**. It pairs cluster-native observability signals and deterministic Kubernetes analyzers with self-hosted open-weight inference, a **dual-tier incident memory** (relational state plus semantic vector recall), and tiered operational trust modes. Teams start in read-only triage (`Mode 1: Watcher-Only`), graduate repeatable fixes into GitOps pull requests (`Mode 2: GitOps PR-Gated`), and reserve direct cluster mutations (`Mode 3: Bounded Autonomous`) for narrow, policy-validated blast radii with mandatory verification and rollback windows.

## Key Points

* **Replace Ad-Hoc Hotfixing with a Five-Stage Closed Loop:** Structure autonomous operations around `Detection -> Log & Metric Analysis -> Policy-Gated Remediation -> Verification / Soak Window & Rollback -> Tamper-Evident Audit Trail`, ensuring every hypothesis, state change, and post-change health check is traceable.
* **Keep Telemetry and Inference Inside Your Own Trust Boundary:** Route redacted logs, pod manifests, and stack traces exclusively to self-hosted open-weight models—separating OSI-approved inference runtimes from model-weight licenses that require independent review—to eliminate external data exfiltration and unpredictable token costs.
* **Separate Ephemeral Investigation State from Long-Term Pattern Memory:** Store active incident lifecycles, cooldown timers, and tamper-evident audit records in relational tables, while keeping postmortem embeddings in a rebuildable vector index fed by human-verified plain-text resolutions.
* **Enforce Tiered Operational Trust Modes Over Unchecked Autonomy:** Default to read-only `Mode 1: Watcher-Only` diagnosis first; graduate repeatable fixes to `Mode 2: GitOps PR-Gated` pull requests so Git remains the single source of truth, and reserve `Mode 3: Bounded Autonomous` mutations for narrow, schema-validated, circuit-breaker-capped blast radii.
* **Treat "Replacing On-Call" as Toil Elimination, Not Human Elimination:** Autonomous SRE agents excel at gathering evidence and drafting deterministic runbook fixes in seconds, yet human engineers remain indispensable for novel distributed-systems failures, irreversible stateful recovery, and architectural accountability.

![Isometric editorial illustration of a self-contained local compute boundary where cluster signals flow into a central local reasoning core supported by dual-tier relational and vector memory modules, then cross three tiered bridges—read-only observation, a prominent human-reviewed gate, and a policy-shielded archway—back to the cluster.](../../assets/images/devops/open-source-autonomous-kubernetes-remediation.png)

*Signals, local inference, and dual-tier memory feeding three trust paths anchored by human review.*

---

## 1. Why Naive Autonomous "On-Call" Scripts Fail in Production

The appeal of putting an LLM inside a Kubernetes `CronJob` is straightforward: human runbooks follow predictable patterns—inspect `kubectl describe`, fetch `--previous` logs, check resource quotas, patch a limit or roll back an image—so delegating that loop to an agent promises faster Mean Time to Resolution (MTTR) without 3:00 AM pages.

In practice, coupling an unguarded coding agent directly to a production cluster introduces four critical failure modes:

1. **Proprietary Telemetry Leakage & Lock-In:** Streaming production container logs, environment configurations, and stack traces to external SaaS LLM endpoints exposes internal topology and accidental secret leaks outside the cluster while coupling incident response to external API availability and rate limits.
2. **GitOps Drift ("Vibe-Ops" Hotfixing):** When an autonomous agent executes `kubectl patch` or `kubectl edit` directly on live Deployments, it creates silent configuration drift against Git. Minutes later, **Argo CD** or **Flux** reconciles the cluster back to the broken Git manifest—triggering an endless oscillation loop between the GitOps controller and the remediation agent.
3. **Unbounded Blast Radius from Probabilistic Reasoning:** LLMs occasionally misdiagnose symptoms (for example, treating downstream connection-pool exhaustion as an upstream CPU starvation issue) and emit destructive remediations such as deleting PersistentVolumeClaims, scaling stateful databases to zero, or loosening `NetworkPolicy` rules.
4. **Stateless Amnesia & Alert-Storm Amplification:** Without relational cooldown tracking and historical incident memory, a scheduled `CronJob` re-analyzes the exact same crashing pod every five minutes, burning GPU inference cycles and flooding operators with duplicate alerts.

Solving these problems does not mean abandoning autonomous Kubernetes triage. It means rebuilding the loop on pure open-source primitives with explicit **network boundaries**, **dual-tier memory**, **least-privilege RBAC** (Role-Based Access Control), and **declarative GitOps control**.

---

## 2. The Pure Open-Source Autonomous Remediation Stack

A sovereign, self-hosted remediation pipeline divides responsibilities across five decoupled open-source layers so no single component holds unchecked cluster authority:

```mermaid
flowchart LR
    subgraph Signals["1. Detection & Redacted Signal Plane"]
        PROM["Prometheus + Alertmanager<br/>+ kube-state-metrics"]
        OTEL["OTel Collector + Fluent Bit<br/>(Redacted Log Store)"]
        K8S["Kubernetes API & Events"]
    end

    subgraph Triage["2. Triage & Inference Plane"]
        AGENT["HolmesGPT / k8sgpt-operator"]
        LLM["Ollama / vLLM / llama.cpp"]
    end

    subgraph Memory["3. Dual-Tier Incident Memory"]
        REL["Tier 1: SQLite / PostgreSQL<br/>(Cooldowns, State, Audit)"]
        VEC["Tier 2: Qdrant / pgvector / sqlite-vec<br/>(Verified Postmortems)"]
    end

    subgraph Gate["4. Trust Mode & Policy Guardrails"]
        M1["Mode 1: Watcher-Only<br/>Read-Only RBAC + Advisory"]
        M2["Mode 2: GitOps PR-Gated<br/>OpenCode / Aider -> PR + Review"]
        M3["Mode 3: Bounded Autonomous<br/>Mutation CRD + Kyverno / OPA"]
    end

    subgraph Reconcile["5. Reconcile & Soak Verify"]
        CD["Argo CD / Flux"]
        SOAK["Soak Window + SLO Check<br/>(Auto-Revert / Escalate)"]
    end

    PAGER["Human Pager<br/>(Independent Fallback)"]

    PROM -->|"Direct Bypass Alert"| PAGER
    PROM -->|"Grouped Webhook"| AGENT
    OTEL -->|"Redacted Logs"| AGENT
    K8S -->|"Deterministic Watch"| AGENT
    AGENT <-->|"Local API"| LLM
    AGENT <-->|"State & Cooldown"| REL
    AGENT <-->|"Top-K Recall"| VEC
    AGENT --> M1
    AGENT --> M2
    AGENT --> M3
    M2 -->|"Approved PR"| CD
    CD -->|"Declarative Apply"| K8S
    M3 -->|"Policy-Verified Patch"| K8S
    M3 -.->|"Git-Sync Backport"| CD
    K8S -->|"Post-Change Health"| SOAK
    SOAK -.->|"Revert / Escalate"| M1
```

### Pure-OSS Component Inventory

| Architecture Layer | Pure-OSS System | License (SPDX) | Core Responsibility |
| :--- | :--- | :--- | :--- |
| **Metrics & Alert Routing** | **Prometheus** + **Alertmanager** + **`kube-state-metrics`** | `Apache-2.0` | Scrapes cluster/workload metrics, emits Kubernetes object-state metrics, groups alert storms, and dispatches authenticated webhooks while preserving direct human paging. |
| **Logs & Telemetry Pipeline** | **OpenTelemetry Collector** (`contrib`) + **Fluent Bit** | `Apache-2.0` | Normalizes logs, traces, and events into a redacted log store, scrubbing secrets and tokens before downstream analysis. |
| **Kubernetes Triage Agents** | **HolmesGPT** / **K8sGPT** + **`k8sgpt-operator`** | `Apache-2.0` | CNCF Sandbox agents that run deterministic Kubernetes analyzers, execute ReAct log/metric investigations, and follow Markdown runbooks or `SKILL.md` playbooks. |
| **Local Open-Weight Inference** | **Ollama** / **vLLM** / **llama.cpp** / **LocalAI** | `MIT` / `Apache-2.0` / `MIT` / `MIT` | Serves open-weight models locally inside the cluster or adjacent GPU node without external egress. |
| **Short-Term Relational Memory** | **SQLite** / **PostgreSQL** | `blessing`\* / `PostgreSQL` | Tracks active incident lifecycles, deduplication fingerprints, suppression windows, circuit breakers, and tamper-evident audit logs. |
| **Long-Term Vector Memory** | **Qdrant** core / **pgvector** / **sqlite-vec** | `Apache-2.0` / `PostgreSQL` / `MIT OR Apache-2.0` | Indexes anonymized, human-verified postmortem embeddings for recurring-failure recall across months of operations. |
| **Patch Authoring Agents** | **OpenCode** / **Aider** | `MIT` / `Apache-2.0` | Translates verified root-cause findings into minimal **Helm** (`Apache-2.0`), **Kustomize**, or application diffs inside an isolated sandbox. |
| **Schema, GitOps & Policy** | **`kubeconform`** + **Argo CD** / **Flux** + **Kyverno** / **OPA Gatekeeper** | `Apache-2.0` | Validates OpenAPI schemas, reconciles approved Git PRs declaratively, and enforces admission policies at the Kubernetes API boundary. |

*\*Note on SQLite licensing: `blessing` is the SPDX identifier for SQLite's public-domain dedication. It leaves the code completely unencumbered, though it is not formally listed on the OSI-approved license list because it waives rather than licenses copyright.*

*(Governance note: Only standalone `Apache-2.0` **HolmesGPT** CLI/server/operator distributions—not proprietary **Robusta** SaaS, enterprise UI, or managed gateway planes—and single-engine `Apache-2.0` **Qdrant** core including stateless `jwt_rbac: true`—not proprietary **Qdrant Cloud**, **Hybrid**, or **Private Cloud** control-plane RBAC, SSO, or managed operator layers—are included here. **K8sGPT**, **`k8sgpt-operator`**, and its MCP server are wholly `Apache-2.0`.)*

### Enforceable Trust-Boundary Primitives

Zero-egress autonomy is not a policy slide; it requires concrete enforcement inside the cluster:

* **Default-Deny `NetworkPolicy`:** Restrict egress from triage and coding-agent pods strictly to the Kubernetes API server, **Prometheus**, the redacted log backend, the internal inference service, and the incident memory database.
* **Internal Service Authentication:** Require mTLS or bearer-token authentication on internal **Ollama**, **vLLM**, **Qdrant**, and **PostgreSQL** endpoints, plus HMAC signature or bearer-token verification on **Alertmanager** webhooks.
* **Offline Supply-Chain Integrity:** Pin SHA-256 digests and verify signatures for container images, local open-weight checkpoints, and embedding models served from an internal air-gapped OCI mirror so zero-egress holds at install and upgrade time—not just runtime.

---

## 3. Kubernetes-Native Detection & Investigation Controllers

Rather than polling `kubectl get pods` blindly from an ad-hoc shell script, production Kubernetes remediation pairs **deterministic signal extraction** with **agentic root-cause correlation**.

### Event-Driven vs. Scheduled Controller Topologies

1. **Event-Driven Triage (`Alertmanager` Webhook -> `HolmesGPT`):**
   **`kube-state-metrics`** (commonly deployed via `kube-prometheus-stack` with Prometheus Operator `PrometheusRule` CRDs—Custom Resource Definitions) exposes Kubernetes object states so **Prometheus** can fire rules such as `KubePodCrashLooping`, `KubeContainerOOMKilled`, and `KubeDeploymentReplicasMismatch`. **Alertmanager** groups related alerts to suppress cascading noise and sends a single authenticated webhook to **HolmesGPT**. Using its ReAct (Reason + Act) loop, **HolmesGPT** activates modular **toolsets** (`kubernetes/logs`, `kubernetes/core`, `prometheus/metrics`) exposing individual tools (`kubectl_logs`, `kubectl_container_previous_logs`, `kubectl_describe`) to inspect failures against version-controlled runbooks. Recent **HolmesGPT** releases also support reusable `SKILL.md` playbooks (`custom_skill_paths`, combining YAML frontmatter with Markdown instructions) and **MCP (Model Context Protocol)** toolset extensibility for internal observability backends.
2. **Continuous In-Cluster Scanning (`k8sgpt-operator`):**
   Running as a Kubernetes controller, **`k8sgpt-operator`** continuously watches cluster objects (`Pod`, `Deployment`, `ReplicaSet`, `Service`, `Ingress`, `PersistentVolumeClaim`, `HorizontalPodAutoscaler`) using deterministic Go analyzers before invoking any LLM. Only failing resources are serialized into `Result` CRDs (`core.k8sgpt.ai/v1alpha1`) and enriched with plain-language diagnosis from local inference.

### Resolving the Redaction Path Before Inference

Direct `pods/log` reads bypass collector-layer scrubbing. To keep raw secrets out of LLM prompts and audit logs, pick one enforceable path:

* **Preferred Path (Redacted Backend Reads):** Disable direct `pods/log` access for triage agents and configure their log toolset to query the **OpenTelemetry Collector** / **Fluent Bit**-redacted log backend instead.
* **Fallback Path (Inline Pre-LLM Proxy):** When direct API log reads are unavoidable (for example, right after a node restart before logs flush), interpose an inline pre-LLM redaction proxy inside the agent pipeline that strips tokens, keys, and `env` blocks *before* prompt assembly.

Heuristic anonymization flags such as `k8sgpt`'s `--anonymize` (which masks names and IPs) remain useful **defense-in-depth**, never a complete redaction guarantee against arbitrary secret formats in application stack traces.

### Why Deterministic Analyzers Must Precede LLM Calls

Sending raw cluster dumps directly to an LLM wastes context window capacity and invites hallucinations. Deterministic pre-filtering ensures that:

* Healthy workloads never trigger inference compute.
* Known failure signatures (such as `ImagePullBackOff` due to a missing tag or `Unschedulable` pods with insufficient node memory) are extracted as compact, structured JSON findings before reasoning starts.
* **Alertmanager** `group_wait`, `group_interval`, and `inhibit_rules` prevent a single node failure from spawning 200 concurrent LLM investigations.

### Connecting Local Inference: Tool-Calling Reality & Weight Licenses

Both **K8sGPT** and **HolmesGPT** connect to self-hosted endpoints inside the cluster, though API path expectations differ between backends:

```yaml
# Example K8sGPT Custom Resource pointing to an in-cluster OpenAI-compatible endpoint
apiVersion: core.k8sgpt.ai/v1alpha1
kind: K8sGPT
metadata:
  name: cluster-triage-watcher
  namespace: k8sgpt-operator-system
spec:
  ai:
    enabled: true
    # Use "localai" (OpenAI-compatible) when baseUrl ends in /v1.
    # For native backend: ollama, omit the /v1 suffix (use http://...:11434).
    backend: localai
    # Illustrative 2024 checkpoint (Apache-2.0 weights); select current models
    # using verified tool-calling benchmarks (see prose caveat below).
    model: qwen2.5-coder:14b
    baseUrl: http://ollama.ai-inference.svc.cluster.local:11434/v1
    anonymized: true # Defense-in-depth only; pair with redacted log store/proxy
  noCache: false
  version: v0.4.27 # Pin a concrete release tag rather than a rolling placeholder
```

Model capability requirements diverge sharply between the two controllers:

* **Single-Pass Explanations (`K8sGPT`):** Quantized 7B–14B models handle structured analyzer output reliably because the task is single-turn summarization without tool-calling loops.
* **Multi-Step ReAct Loops (`HolmesGPT`):** Routed through **LiteLLM** provider prefixes (for example, `ollama_chat/<model>` or `openai/<model>`), multi-turn tool calling frequently suffers malformed JSON or hallucinated arguments below ~32B parameters unless backed by guided decoding (**vLLM** structured outputs). Under concurrent bursts, **vLLM** also faces KV-cache and prefill contention when multi-turn ReAct contexts carry multi-KB log tails—requiring continuous batching and strict per-turn truncation caps.
* **Runtime vs. Weight Licensing:** **Ollama**, **vLLM**, **llama.cpp**, and **LocalAI** use OSI-approved licenses (`MIT` or `Apache-2.0`), whereas open-weight checkpoints are governed separately. Although `qwen2.5-coder:14b` carries `Apache-2.0` weights, alternative open-weight families impose custom commercial, MAU, or field-of-use limits and generally do not satisfy full **OSI Open Source AI Definition (OSAID 1.0)** training-data transparency. For updating and pinning local weights cleanly, see [Local LLM Lifecycle: Mastering Model Management and Updates in Ollama](../ai/local-llm-lifecycle-ollama-model-management.md).
* **Inference & Hardware Portability:** **`llama.cpp`** GGUF builds run across CPU, Metal, and Vulkan hardware for small footprints, while **vLLM** targets AWQ, GPTQ, and FP8 quantization on CUDA/ROCm GPUs. Expect minor tool-calling payload divergence across de facto "OpenAI-compatible" endpoints compared to formal open standards like `OTLP` and `PromQL`.

### A Traced End-to-End Example (`OOMKilled` in Mode 2)

1. `kube-state-metrics` emits a container termination reason (`OOMKilled`) that fires **Prometheus** alert `KubeContainerOOMKilled`.
2. **Alertmanager** waits 30s (`group_wait`), deduplicates sibling pod restarts, and sends an authenticated webhook to **HolmesGPT**.
3. **HolmesGPT** checks Tier-1 **PostgreSQL** (no active cooldown), queries Tier-2 **Qdrant** for similar memory incidents, and pulls redacted `--previous` logs plus 1-hour memory trends.
4. Finding a confirmed steady spike after a recent chart upgrade (not an unbounded leak), **OpenCode** runs inside an ephemeral sandbox to draft a 4-line **Helm** patch bumping `requests`/`limits` and runs `kyverno apply` plus server-side dry-run checks.
5. An on-call engineer reviews the raw log snippet, diff, and historical match, then merges the PR; **Argo CD** reconciles declaratively.
6. A 15-minute soak window watches pod restart counts and neighbor memory pressure before marking the Tier-1 record resolved and indexing the verified postmortem into Tier 2.

---

## 4. Dual-Tier Incident Memory: Relational State + Vector Pattern Matching

A monitoring agent without memory treats every outage like its first day on the job—and repeats noisy or failed fixes endlessly. Splitting incident memory into **two complementary storage tiers** solves both operational control and institutional recall.

```mermaid
flowchart TB
    INC["New Alert / K8sGPT Result<br/>(Namespace, Workload, Error Signature)"] --> REL_CHK{"Tier 1: SQLite / PostgreSQL<br/>Active Incident or Cooldown?"}
    REL_CHK -->|"Active / Inside Cooldown"| SUPPRESS["Suppress Duplicate Run<br/>Append Observation Timestamp"]
    REL_CHK -->|"New or Cooldown Expired"| VEC_Q["Tier 2: Vector Similarity Search<br/>(Qdrant Core / pgvector / sqlite-vec)"]
    VEC_Q -->|"Top-K Past Postmortems<br/>(Similarity >= Threshold)"| CTX["Assemble Bounded Triage Context<br/>(Redacted Logs + Metrics + Runbook)"]
    CTX --> LLM_INF["Local LLM Diagnosis<br/>(Ollama / vLLM / llama.cpp)"]
    LLM_INF --> AUDIT["Write Tamper-Evident Audit Record<br/>(INSERT-only / WORM / Hash-Chained)"]
    AUDIT -->|"Human-Verified Resolution"| EMBED["Index Anonymized Postmortem<br/>into Disposable Tier 2 Index"]
```

### Tier 1: Short-Term Relational Memory (`SQLite` or `PostgreSQL`)

Relational state governs **correctness, deduplication, and accountability**:

* **Incident Lifecycle, Ownership & Deduplication:** Tracks `fingerprint` (hash of cluster, namespace, workload kind, and error class), `owner_controller` (preventing **HolmesGPT** and **`k8sgpt-operator`** from racing on the same crashing pod—pair this with namespace/label partitioning or a shared lock lease), `status` (`open`, `investigating`, `pr_opened`, `soaking`, `cooldown`, `resolved`), and `attempt_count`.
* **Cooldown & Circuit-Breaker State:** Stores per-workload backoff counters (e.g., `next_eligible_at`, max 1 automated PR per 2 hours), fail-closed global breaker state, and a manual kill-switch flag (exact thresholds and semantics in Section 5, Mode 3).
* **Tamper-Evident Audit Trail:** Records prompt context digests, retrieved memory IDs, tool calls executed, proposed patches, policy verdicts, soak-window results, and human approvals. A standard SQL table is *not* immutable by itself: enforce tamper-evidence using `INSERT`-only database roles (revoking `UPDATE`/`DELETE`), append-only external WORM log shipping, or cryptographic hash-chaining/signing.

For single-cluster edge or homelab setups, embedded **SQLite** (`blessing`) in **WAL mode** (Write-Ahead Logging—a journal format allowing concurrent reads alongside a single writer) minimizes footprint. Watch two sharp **SQLite** edge cases: POSIX shared-memory (`-shm`) locking requires a single local node filesystem, so running on `RWX` network storage (`NFS`/`EFS`) causes corruption; and overlapping replicas during a `RollingUpdate` on a `ReadWriteOnce` PVC trigger multi-attach deadlocks unless you switch to `strategy: Recreate`. For multi-replica HA controllers, use **PostgreSQL** (`PostgreSQL License`) with Kubernetes `Lease` leader election.

### Tier 2: Long-Term Vector Memory (`Qdrant` Core, `pgvector`, or `sqlite-vec`)

Vector search answers a different question: *"Have we seen this failure signature before, and what actually fixed it?"*

* **Embedded / Single-Node Footprint:** **`sqlite-vec`** (`MIT OR Apache-2.0`) stores embeddings inside the SQLite file for zero-network-hop retrieval. Note that it performs exact brute-force KNN (`O(N×D)` linear scan) with no native HNSW/ANN index—fast with SIMD quantization and FTS5 pre-filtering up to ~10k–100k vectors, but CPU-bound at multi-cluster scale.
* **Consolidated Relational + Vector Footprint:** **`pgvector`** (`PostgreSQL License`) keeps incident state, relational joins (`namespace`, `service_owner`, `severity`), and **HNSW/IVFFlat** (approximate nearest-neighbor vector index algorithms) inside one ACID **PostgreSQL** instance.
* **Dedicated High-Scale Vector Store:** Self-hosted **Qdrant** core (`Apache-2.0`) excels across tens of thousands of cross-cluster postmortems, Prometheus annotations, and **ADR** (Architecture Decision Record) notes with rich payload filtering (`cluster_tier`, `kubernetes_version`, `chart_name`).

### Data Portability, Embedding Pinning & Exit Cost

Treat every Tier-2 vector store as a **disposable, rebuildable derived index**. Store canonical postmortems as plain-text Markdown in Git or structured JSONL archives so swapping vector engines—or upgrading an embedding model—requires only a batch re-embedding pass rather than losing institutional memory. Pin the `embedding_model_id` and `dimension` on every record so mixed-space vectors never corrupt similarity scores, budget CPU/GPU time for full re-indexing on model upgrades, and standardize backups via `Qdrant` snapshots/scroll dumps, `pg_dump`, SQLite `.backup`, and JSONL/Parquet Tier-1 audit exports.

> **Critical Hygiene Rule:** Never auto-ingest raw LLM diagnoses into long-term vector memory without human confirmation. Indexing an unverified or wrong hypothesis causes **memory poisoning**, where the agent confidently repeats a bad remediation months later.

---

## 5. Tiered Operational Trust Modes & GitOps Guardrails

Replacing "Watcher-Only vs. Autonomous" with a **three-tier trust ladder**—operating inside a **five-stage closed loop** (`Detection -> Analysis -> Policy-Gated Remediation -> Verification / Soak Window & Rollback -> Tamper-Evident Audit`)—prevents accidental cluster corruption while still capturing real automation leverage.

```mermaid
flowchart TD
    Start["Root-Cause Diagnosis Verified"] --> Q1{"Low-risk, reversible,<br/>deterministic fix?"}
    Q1 -->|"No (Stateful, Data, Security, Novel)"| M1["Mode 1: Watcher-Only<br/>Read-Only RBAC + Advisory Report"]
    Q1 -->|"Yes"| Q2{"Cluster managed via<br/>GitOps (Argo CD / Flux)?"}
    Q2 -->|"Yes (GitOps-Managed Default)"| Q2B{"Emergency sub-minute<br/>ephemeral fix needed?"}
    Q2B -->|"No (Standard Path)"| M2["Mode 2: GitOps PR-Gated<br/>OpenCode / Aider -> PR + CI Policy -> Human Merge"]
    Q2B -->|"Yes (Temporary Override)"| Q3{"Allowlist + Policy Engine<br/>+ Ceiling Cap + Kill-Switch?"}
    Q2 -->|"No (Non-GitOps Cluster)"| Q3
    Q3 -->|"Yes"| M3["Mode 3: Bounded Autonomous<br/>Scoped RBAC + Audit + Soak / Auto-Revert"]
    Q3 -->|"No"| M1
    M2 --> SOAK["Stage 4: Soak Window & SLO Check<br/>(Revert / Escalate on Regression)"]
    M3 --> SOAK
```

### Mode 1: `Watcher-Only` (Read-Only Triage & Evidence Gathering)

Use **namespace-scoped `Role` and `RoleBinding` objects** rather than a blanket `ClusterRole`. Explicitly exclude `kube-system`, GitOps controllers, secrets-management namespaces, and the agent's own namespace, and avoid cluster-wide `configmaps` read access wherever possible:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: autonomous-triage-reader
  namespace: payments-prod # Repeat per opted-in application namespace
rules:
  - apiGroups: [""]
    resources: ["pods", "events", "services"] # Omit "secrets", "configmaps", and "pods/log" if reading redacted backend
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"] # Replaces deprecated core v1 "endpoints" (KEP-4974, K8s v1.33+)
    verbs: ["get", "list", "watch"]
  - apiGroups: ["events.k8s.io"]
    resources: ["events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps", "batch"]
    resources: ["deployments", "replicasets", "statefulsets", "daemonsets", "jobs", "cronjobs"]
    verbs: ["get", "list", "watch"]
  # If a separate minimal ClusterRole is added strictly for "nodes", keep it isolated and read-only.
```

In this mode, the agent can eliminate much of the repetitive initial investigation work: by the time an engineer opens their laptop, the incident thread already contains the crashing pod's redacted `--previous` log excerpt, the correlating Prometheus memory spike, similar verified postmortems, and a suggested diff.

### Mode 2: `GitOps PR-Gated` (Declarative Self-Healing Without Drift)

When a cluster runs **Argo CD** or **Flux**, live cluster hotfixing is an anti-pattern. Once **HolmesGPT** or **K8sGPT** identifies a deterministic manifest fix, an isolated coding agent (**OpenCode** or **Aider**) runs inside an ephemeral sandbox, applies the minimal YAML diff, validates it with `helm template`, `kubeconform`, `kyverno apply`, and server-side dry-runs, and opens a pull request containing the full evidence summary. A human reviews the focused PR and merges; **Argo CD** or **Flux** reconciles declaratively.

Treat the Mode 2 bot as a constrained **non-human identity**:

* **Scoped, Short-Lived Git Credentials:** Issue ephemeral branch-scoped tokens limited to opening PRs on dedicated remediation feature branches (no direct pushes to `main`).
* **Branch Protection & `CODEOWNERS`:** Require CI checks plus service-owner approval before merge.
* **Hard Path Deny-List:** Block agent PRs in CI from modifying CI/CD workflows, **Kyverno** / **OPA** policies, admission configs, or RBAC manifests.

### Mode 3: `Bounded Autonomous` (Policy-Guarded In-Cluster Mutation)

True touchless remediation should be narrow, boring, and governed by hard policy guardrails—never free-form LLM `kubectl` shell execution:

* **Experimental Alpha `Mutation` CRDs:** In **`k8sgpt-operator`**, auto-remediation (`spec.ai.autoRemediation.enabled`, `riskThreshold`) and `Mutation` CRDs (`core.k8sgpt.ai/v1alpha1`) are **alpha-stage, opt-in experimental features**. They construct semantic JSON patches constrained by similarity thresholds and API dry-runs so the LLM never holds direct cluster write credentials. Restrict resource allowlists strictly to stateless targets (e.g., opted-in `Pod`/`Deployment` workloads).
* **Admission Policy Guardrails:** Enforce hard invariants at the Kubernetes API boundary using **Kyverno**, **OPA Gatekeeper**, or native CEL policies—both **`ValidatingAdmissionPolicy`** (GA in Kubernetes `v1.30`) and **`MutatingAdmissionPolicy`** (GA in Kubernetes `v1.36`). Block privilege escalation, forbid `PersistentVolumeClaim` deletion, and reject images outside signed internal registries.
* **Circuit Breakers, Ceiling Caps & Kill-Switch:** Bound automated tuning with hard ceiling caps (e.g., max `2×` baseline memory or replicas) to halt symptom-chasing leak loops. Partition rollouts by canary namespace respecting `PodDisruptionBudget`s (`PDB`s), set a global circuit breaker (**fail-closed**, halting mutations if `>3` workloads degrade within a 15-minute causal attribution window after an automated patch while keeping alerts live), and expose an instant manual kill-switch (`paused: true` CRD/ConfigMap flag).
* **Mandatory Git-Sync Backport:** Every autonomous emergency mutation must immediately open a tracking PR or issue so declarative Git state catches up within SLA.

### Stage 4 Verification: Symmetric vs. Irreversible Rollbacks

Every Mode 2 merge and Mode 3 patch enters a **Verification / Soak Window** (e.g., 10–30 minutes monitoring error rate, latency, restart count, and neighbor node pressure) with an automated revert or escalation trigger. Do not assume every action rolls back cleanly:

* **Symmetric Stateless Rollbacks:** Reverting a `Deployment` container image tag, environment flag, or replica count restores prior state predictably.
* **Asymmetric or Irreversible Side Effects:** Pre-upgrade database schema migration `Job`s, `PersistentVolumeClaim`/volume resizes or edits, cache-miss thundering herds after mass pod restarts, node-cordon `PDB` stalls, and memory/replica bumps that shift OOM pressure onto neighbor pods **cannot** be undone by a simple YAML revert. Route these strictly to `Mode 1: Watcher-Only` or supervised human execution.

*Switching-cost note:* Alpha CRD schemas (`core.k8sgpt.ai/v1alpha1`), **HolmesGPT** runbooks, and admission policy languages (`OPA Gatekeeper` Rego, `Kyverno` YAML, and upstream Kubernetes CEL) carry real rewrite costs if you migrate engines later. Keeping canonical policy intent documented in vendor-neutral specs eases future transitions.

---

## 6. Non-Functional Requirements (NFR) Trade-Off Matrix

Different operational maturity levels balance MTTR, blast radius, GPU footprint, and Day-2 complexity differently.

| Architecture Pattern | MTTR Impact | Blast Radius Risk | Inference & Infra Cost | GitOps Compatibility | Ops Complexity | Best-Fit Scenario |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. `Mode 1: Watcher-Only` (`K8sGPT` + `Ollama` + `SQLite`/`sqlite-vec`)** | Fast triage (human applies fix) | Minimal (namespace `Role`) | Low (CPU or small GPU; 7B–14B single-pass) | Complete (no cluster writes) | Low | Small platform teams, Day-1 adoption, strict compliance |
| **2. Event-Driven Triage (`Alertmanager` + `HolmesGPT` + `vLLM` + `Qdrant`/`pgvector`)** | Very fast diagnosis (~45–120s) | Minimal (read-only + redacted logs) | Moderate–High (GPU for ~32B / guided decoding) | Complete (no cluster writes) | Moderate | Multi-service clusters with frequent alert bursts |
| **3. `Mode 2: GitOps PR-Gated` (`HolmesGPT` + `OpenCode`/`Aider` + `Flux`/`Argo CD` + `Kyverno`)** | Minutes (PR + human merge + soak) | Low (CI dry-run + `CODEOWNERS` + policy) | Moderate–High (`vLLM` + ephemeral sandbox) | Native & Zero-Drift | Moderate–High | Mature DevOps orgs with declarative GitOps workflows |
| **4. `Mode 3: Bounded Autonomous` (`k8sgpt-operator` `Mutation` + `OPA`/`Kyverno` + Audit DB)** | Seconds (patch + soak timer) | Moderate (needs caps & circuit breakers) | Moderate–High (continuous watch + policy) | Requires Git-sync backport | High | Non-prod or tightly scoped stateless recovery |

### Order-of-Magnitude Sizing Budgets & Day-2 Maintenance Tax

* **Alert-to-Diagnosis Latency:** ~45–120s end-to-end (`group_wait` 15–30s + webhook + 3–6 ReAct turns × TTFT/generation).
* **GPU VRAM Footprint:** ~6–12 GB + KV cache for quantized 7B–14B models; ~20–24 GB+ VRAM for ~32B tool-calling checkpoints under concurrent contexts.
* **Context & Throughput Caps:** Truncate log tails to 4–8 KB per container, cap ReAct turn history, and bound concurrency queues (e.g., 2–8 parallel investigations per GPU node, sized for steady-state bursts of 5–20 grouped alerts/minute).
* **Day-2 Maintenance Tax:** Self-hosting adds recurring work—GPU driver/CUDA/ROCm upgrades, model-weight drift re-evaluation against golden incident suites, Tier-2 embedding migrations/re-indexing, and tracking `v1alpha1` CRD churn.

---

## 7. Failure Modes, Security Edge Cases & Operational Pitfalls

Beyond the naive-script failure modes introduced in Section 1, operating autonomous LLM controllers inside Kubernetes exposes non-traditional security and reliability hazards:

### 1. First- and Second-Order Prompt Injection (`OWASP LLM01` / `LLM06`)
* **Risk:** An attacker injects adversarial instructions inside an HTTP `User-Agent` header or JSON body that gets logged by a crashing pod (**first-order injection**), steering agent tool calls (**excessive agency**). Even when write RBAC is removed, **second-order prompt injection** can manipulate fatigued human reviewers via persuasive, AI-authored PR summaries that downplay a risky YAML diff.
* **Mitigation:** Treat every container log, event message, and pod annotation as **untrusted data**. Strip control sequences, deny write verbs in triage roles, drive patches from structured schemas instead of shell strings, and train PR reviewers to inspect the raw diff and linked PromQL/log evidence rather than trusting prose summaries.

### 2. GitOps Reconciliation Oscillation ("Controller Tug-of-War")
* **Risk:** Patching a live Deployment while **Argo CD** (`selfHeal: true`) or **Flux** reverts it back to Git every few minutes triggers repeated `OOMKilled` crashes and endless LLM remediation loops.
* **Mitigation:** Route durable configuration changes through `Mode 2: GitOps PR-Gated` PRs; allow `Mode 3` mutations only with explicit annotations, `paused` switches, and immediate Git-sync backport PRs.

### 3. Secret & Credential Exfiltration via Context Assembly
* **Risk:** Omitting `secrets` from RBAC still leaks plaintext DSNs, API keys, and tokens exposed via `ConfigMap`s, `pod.spec.containers[].env`, or mounted `envFrom` metadata—flowing directly into prompts, Tier-1 audit logs, and Tier-2 embeddings.
* **Mitigation:** Follow the redaction path in Section 3 and strip `env`/`envFrom` values before prompt assembly. The OpenTelemetry `redaction` processor lives in **`opentelemetry-collector-contrib`** (not core) and targets string attributes via `blocked_values` regexes—pair it with the `transform` processor's `replace_pattern` for unstructured log bodies, and budget for added CPU overhead at high throughput.

### 4. Alert Storms, Label Mismatches & Symptom-Chasing Loops
* **Risk:** A single underlying **CNI** (Container Network Interface) or storage outage crashes 300 pods simultaneously, saturating GPU VRAM. Worse, **Alertmanager** `inhibit_rules` (such as `NodeNotReady` suppressing child pod alerts) silently fail unless `node`/`instance` labels match identically across rules. Separately, blindly bumping `resources.limits.memory` on `OOMKilled` can mask memory leaks, alter Kubernetes QoS classes if `requests.memory` lags, or fight with a Vertical Pod Autoscaler (`VPA`).
* **Mitigation:** Verify `inhibit_rules` label alignment in CI tests, lock Tier-1 cooldowns per fault domain, cap inference concurrency, and require leak/QoS/VPA checks before proposing memory-limit bumps.

### 5. Vector Memory Poisoning & Version Drift
* **Risk:** A remediation verified on Kubernetes `v1.31` (e.g., an older Ingress annotation or deprecated `v1 Endpoints` manifest) stays in **Qdrant** / **pgvector** and gets retrieved as top-1 guidance after upgrading to `v1.37`, causing invalid PR proposals.
* **Mitigation:** Filter Tier-2 retrieval by `k8s_minor_version`, `chart_version`, `embedding_model_id`, `verified_by_human: true`, and time decay. Crucially, `kubeconform` checks **OpenAPI schemas only**—it cannot evaluate CEL `ValidatingAdmissionPolicy`, **Kyverno**/**OPA** rules, or live immutable fields—so run `kyverno apply` or `kubectl apply --dry-run=server` before opening PRs.

### 6. Agent Execution Escape During Patch Generation
* **Risk:** When Mode 2 coding agents (**OpenCode** / **Aider**) run `helm template` or repository scripts, compromised chart hooks execute inside the triage pod.
* **Mitigation:** Execute patch synthesis and dry-run checks inside ephemeral microVMs or isolated sandboxes with default-deny egress and dropped capabilities (see [Open-Source Ephemeral Compute Sandboxes: MicroVMs, Isolation Boundaries, and Control Planes](../cloud-native/open-source-ephemeral-compute-sandboxes.md)).

### 7. Control-Plane Network, Auth & Supply-Chain Gaps
Without enforceable boundary controls, unauthenticated internal endpoints, spoofed webhooks, or unverified model weights let lateral attackers trigger phantom incidents or swap poisoned checkpoints. Apply every primitive in Section 2's **Enforceable Trust-Boundary Primitives** before moving beyond read-only trials.

---

## 8. When NOT to Automate, Progressive Adoption & Socio-Technical Caveats

Treating runbook automation as a replacement for 24/7 human on-call engineers confuses **repetitive diagnostic labor** with **operational accountability**.

### System-Level Disqualifiers: When NOT to Use This Stack

Skip deploying an LLM remediation stack altogether if:

* **Small Footprint (`<15–20` services):** Deterministic **Alertmanager** runbooks and manual CLI checks are faster, cheaper, and simpler to maintain than GPU nodes, **vLLM**, and **Qdrant**.
* **No GitOps or CI Dry-Run Pipeline:** Without automated schema/policy validation and declarative source control, autonomous PRs or mutations amplify drift rather than containing it.
* **Air-Gapped Sites Without Spare VRAM:** Running sub-capability models on starved CPU nodes creates slow, noisy hallucinations that slow responders down instead of helping.

### Workload-Level Exclusions: Keep Strictly Read-Only

* **Stateful Data Stores & Schema Migrations:** Split-brain recovery, `PersistentVolume` corruption, and failed migrations risk irreversible data loss if restarted or edited automatically.
* **Security Incidents & Intrusion Signals:** Unexpected exits paired with anomalous egress may reflect active compromise; automated "self-healing" destroys forensic evidence.
* **Multi-Service Cascading Degradation & Business Trade-Offs:** Shedding checkout traffic, failing over regions, or declaring an SLA breach are socio-technical decisions, not YAML patches.

### Minimal Day-1 Stack & Three-Stage Progressive Adoption

> **Minimal Day-1 Starting Stack:** Start with **`K8sGPT` + `k8sgpt-operator` + `Ollama` + `SQLite`** in **`Mode 1: Watcher-Only`** inside one non-critical namespace before adding **HolmesGPT**, **vLLM**, **Qdrant**, or patch agents.

1. **Stage 1 — `Mode 1: Watcher-Only` (30-Day Shadow Trial):** Measure agent output against human postmortems for 30 days using explicit **go/no-go graduation gates** before granting any write path:
   * Root-cause precision against verified postmortems meets team threshold (e.g., `≥80%`).
   * Duplicate-alert suppression and false-positive rate stay within noise budget.
   * **Zero** dangerous-fix proposals, **zero** secret-leakage audit findings, and low missed-alert rate.
2. **Stage 2 — Dual-Tier Memory + `Mode 2: GitOps PR-Gated`:** Enable anonymized human-confirmed postmortem indexing in **Qdrant** core, **pgvector**, or **`sqlite-vec`**, and wire **OpenCode** / **Aider** to open dry-run-validated PRs behind `CODEOWNERS` and path deny-lists.
3. **Stage 3 — Tightly Scoped `Mode 3: Bounded Autonomous`:** Permit automated mutations only for high-confidence, symmetric stateless recoveries behind **Kyverno** / **OPA Gatekeeper** / CEL admission policies, ceiling caps, soak timers, and fail-closed circuit breakers.

### Socio-Technical & Failure-Domain Caveats

* **Automation Bias & PR Review Fatigue:** When an AI summary looks authoritative 90% of the time *(illustrative ratio)*, fatigued engineers rubber-stamp the remaining 10%—including subtle bad limit bumps or second-order injected summaries. Always display raw evidence links (pod names, timestamps, PromQL queries) alongside synthesized claims.
* **Goodhart's Law & Toil Displacement:** Optimizing for "fewer `OOMKilled` alerts" encourages repetitive quota-bump PRs that mask genuine memory leaks and shift toil onto PR reviewers. Track underlying root-cause recurrence, not just MTTR.
* **Ambiguous Liability & Legacy Friction:** Define incident ownership clearly across platform, service, and runbook-author teams before enabling Stage 2/3, and expect migration friction when onboarding legacy non-GitOps clusters.
* **On-Call Skill Atrophy:** If junior engineers never debug `CrashLoopBackOff`, DNS failures, or OOM profiles manually, teams lose the mental models needed during a **Sev-1** (Severity-1, highest-urgency) outage when inference is unavailable. Treat triage reports as *learning artifacts* in postmortems.
* **Who Pages When the Watcher Breaks?** Co-locating inference, vector DBs, and operators inside the workload cluster creates circular failure when CNI, `etcd`, or GPU nodes fail. For production fleets, run triage out-of-band on a dedicated management/hub cluster, keep **Prometheus -> Alertmanager -> human pager** completely independent of the LLM stack, and wire a **`Watchdog` dead-man's switch** alerting humans whenever the watcher pipeline itself stops reporting.

---

## 9. Implementation Guardrails Checklist

Before running an autonomous open-source Kubernetes triage or remediation loop in production, verify every control below:

- [ ] **Pure-OSS & Local Trust Boundary:** Pin images and model weights by digest in an internal mirror; review weight licenses separately.
- [ ] **Network & Internal Auth:** Enforce default-deny egress `NetworkPolicy`, internal mTLS/bearer auth, and HMAC/bearer webhook verification.
- [ ] **Least-Privilege RBAC:** Scope triage to namespace `Role`s using `endpointslices`, omitting `secrets`, `configmaps`, and write verbs in Modes 1–2.
- [ ] **Redaction & Prompt Hygiene:** Serve redacted logs or sanitize `env`/`envFrom` pre-LLM; isolate untrusted log text and inspect raw PR diffs.
- [ ] **Memory Integrity & Portability:** Keep Tier-1 audit logs tamper-evident and Tier-2 vector indexes version-pinned and rebuildable from plain-text postmortems.
- [ ] **Mode 2 Bot Guardrails:** Enforce short-lived branch tokens, `CODEOWNERS`, CI/policy/RBAC path deny-lists, and policy-aware dry-runs.
- [ ] **Mode 3 Bounds & Soak Window:** Configure `2×` ceiling caps, fail-closed circuit breakers, a kill-switch, canary `PDB`s, and soak rollback checks.
- [ ] **Independent Pager & Dead-Man's Switch:** Keep **Alertmanager** paging off the LLM stack and monitor watcher liveness with **`Watchdog`**.

---

## Related Articles

- [Telemetry: Capturing the Usage](telemetry-capturing-the-usage.md) — understanding the four core observability signals (events, metrics, traces, and logs) that feed incident detection.
- [Human in the Loop (HITL) AI](../ai/human-in-the-loop.md) — designing tiered oversight and exception-handling loops where human judgment governs high-impact agent actions.
- [Open-Source Ephemeral Compute Sandboxes: MicroVMs, Isolation Boundaries, and Control Planes](../cloud-native/open-source-ephemeral-compute-sandboxes.md) — isolating autonomous agent tool execution and dry-run verification from production host infrastructure.

## References

- [HolmesGPT — Open-Source Agentic SRE Troubleshooting (CNCF Sandbox, Apache-2.0)](https://github.com/HolmesGPT/holmesgpt)
- [K8sGPT — Scanning Kubernetes Clusters & Diagnosing Issues in Plain English (CNCF Sandbox, Apache-2.0)](https://github.com/k8sgpt-ai/k8sgpt)
- [K8sGPT Operator — In-Cluster Continuous Triage & Mutation CRDs (Apache-2.0)](https://github.com/k8sgpt-ai/k8sgpt-operator)
- [Prometheus — Systems Monitoring & Alerting Toolkit (CNCF Graduated, Apache-2.0)](https://github.com/prometheus/prometheus)
- [Alertmanager — Alert Deduplication, Grouping & Routing (Apache-2.0)](https://github.com/prometheus/alertmanager)
- [OpenTelemetry — Vendor-Neutral Observability Framework (CNCF Graduated, Apache-2.0)](https://opentelemetry.io/docs/)
- [Fluent Bit — Fast Log & Metrics Processor and Forwarder (CNCF Graduated, Apache-2.0)](https://fluentbit.io/)
- [Ollama — Local Open-Weight Model Runner (MIT)](https://github.com/ollama/ollama)
- [vLLM — High-Throughput Open-Source LLM Inference Engine (Apache-2.0)](https://github.com/vllm-project/vllm)
- [llama.cpp — Open-Source LLM Inference in C/C++ (MIT)](https://github.com/ggml-org/llama.cpp)
- [Qdrant — Open-Source Vector Similarity Search Engine (Apache-2.0)](https://github.com/qdrant/qdrant)
- [pgvector — Open-Source Vector Similarity Search for PostgreSQL (PostgreSQL License)](https://github.com/pgvector/pgvector)
- [sqlite-vec — Lightweight Vector Search Extension for SQLite (MIT OR Apache-2.0)](https://github.com/asg017/sqlite-vec)
- [OpenCode — Open-Source Terminal AI Coding Agent (MIT)](https://github.com/anomalyco/opencode)
- [Aider — Open-Source AI Pair Programming in the Terminal (Apache-2.0)](https://github.com/Aider-AI/aider)
- [Argo CD — Declarative GitOps Continuous Delivery for Kubernetes (CNCF Graduated, Apache-2.0)](https://github.com/argoproj/argo-cd)
- [Flux — GitOps Toolkit for Kubernetes (CNCF Graduated, Apache-2.0)](https://github.com/fluxcd/flux2)
- [Kyverno — Kubernetes Native Policy Management (CNCF Graduated, Apache-2.0)](https://github.com/kyverno/kyverno)
- [Open Policy Agent (OPA) — Policy-Based Control for Cloud-Native Environments (CNCF Graduated, Apache-2.0)](https://github.com/open-policy-agent/opa)
- [OPA Gatekeeper — Policy Controller for Kubernetes (Apache-2.0)](https://github.com/open-policy-agent/gatekeeper)
- [Helm — The Kubernetes Package Manager (Apache-2.0)](https://github.com/helm/helm)
- [kubeconform — Fast Kubernetes Manifest Validator (Apache-2.0)](https://github.com/yannh/kubeconform)
- [Kubernetes — Container Orchestration System (Apache-2.0)](https://github.com/kubernetes/kubernetes)
- [LocalAI — Self-Hosted OpenAI-Compatible Inference Engine (MIT)](https://github.com/mudler/LocalAI)
- [kube-state-metrics — Kubernetes Object State Metrics Generator (Apache-2.0)](https://github.com/kubernetes/kube-state-metrics)
- [SQLite Copyright & Public-Domain Dedication (SPDX: blessing)](https://www.sqlite.org/copyright.html)
- [Kubernetes KEP-4974: Deprecate v1.Endpoints](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/4974-deprecate-endpoints/README.md)
- [Kubernetes ValidatingAdmissionPolicy Documentation (GA v1.30)](https://kubernetes.io/docs/reference/access-authn-authorization/validating-admission-policy/)
- [Kubernetes MutatingAdmissionPolicy Documentation (GA v1.36)](https://kubernetes.io/docs/reference/access-authn-authorization/mutating-admission-policy/)
- [K8sGPT Operator Auto-Remediation Design & Safety Guide](https://github.com/k8sgpt-ai/k8sgpt-operator/blob/main/AUTO_REMEDIATION.md)
- [HolmesGPT Built-In Toolsets Documentation](https://holmesgpt.dev/data-sources/builtin-toolsets/)
- [HolmesGPT Skills Documentation (`SKILL.md`)](https://holmesgpt.dev/reference/skills/)
- [HolmesGPT Ollama & LiteLLM Provider Configuration](https://holmesgpt.dev/latest/ai-providers/ollama/)
- [OpenTelemetry Collector Contrib — Redaction Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/redactionprocessor)
- [CNCF Announcement: Kyverno Graduates (March 2026)](https://www.cncf.io/announcements/2026/03/24/cloud-native-computing-foundation-announces-kyvernos-graduation/)
- [CNCF Announcement: OpenTelemetry Graduates (May 2026)](https://www.cncf.io/announcements/2026/05/21/cloud-native-computing-foundation-announces-opentelemetrys-graduation-solidifying-status-as-the-de-facto-observability-standard/)
- [OWASP LLM01: Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- [OWASP LLM06: Excessive Agency](https://genai.owasp.org/llmrisk/llm06-excessive-agency/)

## Changelog

- **Dec 19, 2026:** Completed Rubric v2.0 multi-role review (Reader Mode, Subject Expert, Technical Architect & Security, OSS Licensing Auditor); applied improvements ([Review Report](../../reviews/devops/open-source-autonomous-kubernetes-remediation-review.md)).
- **Dec 8, 2026:** Initial publication (conceptually supersedes archived [Replacing the On-Call Engineer: A Guide to Clopus-Watcher](../../archive/devops/replacing-on-call-with-clopus-watcher.md)).
