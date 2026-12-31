# Shadow AI: The Hidden Risk Inside Your Organization

**Date:** February 21, 2026
**Last Updated:** December 31, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/ai/shadow-ai-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

**Shadow AI** has moved far beyond employees pasting text into public web chatbots. Today it encompasses embedded assistants inside already-approved SaaS suites, offline language-model runtimes on laptops, and autonomous tool-calling agents—all operating without IT, security, or governance approval. Blanket bans rarely stop it; they push workflows underground into harder-to-audit channels. Organizations reduce exposure most effectively by pairing fast-track risk intake and clear data boundaries with capable, sanctioned **pure open-source** tooling routed through a controllable gateway.

## Key Points

* **Read adoption as a signal:** Unsanctioned tools surface where approved workflows stall, not from malicious intent.
* **Look beyond public chatbots:** Exposure spans embedded SaaS assistants, transcription bots, local agents, personal knowledge connectors, and offline laptop models.
* **Separate three distinct trust boundaries:** Treat inbound prompt hijacking, unsafe tool execution, and outbound data leakage as separate controls rather than one filter.
* **Own the control and inference planes:** Route requests through a self-hosted pure open-source gateway enforcing identity, redaction, document access control, quotas, and metadata-first logging.
* **Scale enforcement by blast radius:** Graduated controls, shadow rollouts, and legal clarity outperform blanket blocking.

![Isometric split campus contrasting dim shadow-AI side doors with a sunlit pure-OSS redaction gateway, self-hosted server room, offline desk, checkpoint, and audit ledger.](../../assets/images/ai/shadow-ai.png)

*Making the governed pure-OSS gateway path wider, brighter, and faster than the unlit side doors.*

---

## The Fable

### The Hall of Slow Lamps and the Lantern Carts

In the busy Guildhouse of Lantern-Makers, skilled Builders worked under tight deadlines to turn raw sketches into finished blueprints. At the center stood the **Approved Drafting Hall**—safe and sturdy, yet lit by dim lamps behind a heavy brass lock that took six weeks of paper petitions to open. Watching over the perimeter stood the cautious **Gatekeeper**, armed with wooden planks to board up side doors whenever a draft drifted outside.

Along the misty alleys just beyond the courtyard waited glowing **Unlit Street Carts** promising finished drawings in four seconds. Soon, smaller shortcuts appeared closer to home: **Whispering Notebooks** tucked silently inside already-inspected supply crates, **Borrowed Mechanical Owls** fluttering overhead offering to carry **Spare Keys** across every guild cupboard, and **Pocket Furnaces** humming quietly inside builders' satchels, casting no smoke above the rooftops for the watchtower to spot.

The Builders did not seek out the alleys out of malice. Friday deadlines arrived faster than brass-lock petitions. When the Gatekeeper nailed planks over one alley window, work slid into the next dark corner—into the whispering notebooks already inside the wall, onto the owls carrying duplicate keys, and down into satchel furnaces nobody could count.

Everything changed only when the Guildhouse opened a wide, sunlit **Courtyard Workshop** with bright public lamps, clear **Glass Sorting Tables** that stripped private ink stamps before drafts crossed the doorway, a fast-latching intake door sorted by risk, and **Lightweight Ledger Tags** hanging beneath the eaves. Because the bright courtyard was finally faster than the alley, Builders walked through the open arch by choice—leaving the guild able to see what moved through its halls without hoarding every private sketch in a locked cellar.

### The Moral of the Story

1. **People follow the fastest bright lamp, not the thickest rulebook:** Unsanctioned adoption is almost always a signal of workflow friction, not malice.
2. **Hidden side doors multiply faster than you can board them up:** Blocking one obvious doorway nudges work into approved-crate toggles, borrowed-key helpers, and satchel furnaces you cannot see.
3. **A bright, honest courtyard beats a padlocked tower:** Fast-track intake paired with capable, glass-walled local workshops keeps work under your own roof where teams can verify what leaves.
4. **Record the tag on the crate, not every private ink stroke:** Lightweight metadata ledgers preserve accountability without turning your central log room into the richest target in town.

### Decoding the Fable: Where Shadow AI Actually Lives

| Fable Element | Real-World Equivalent | Mechanism & Failure Mode |
| :--- | :--- | :--- |
| **Approved Drafting Hall (dim lamps & six-week lock)** | Slow procurement, narrow approved internal tools, and lengthy governance intake queues | When sanctioned workflows lag behind task speed or sit behind multi-week queues, pragmatic teams bypass them simply to ship on time. |
| **Unlit Street Carts & Satchel Pocket Furnaces** | Unsanctioned hosted chatbots/wrappers (external) and offline, on-device quantized open-weight runtimes (local) | Hosted tools move sensitive prose, logs, and code outside the trust boundary (persisting in logs, memory, or shared links), while offline local runtimes create zero-egress inspection blind spots. |
| **Whispering Notebooks tucked in Approved Supply Crates** | Piggybacked AI features silently switched on inside already-sanctioned SaaS suites | Embedded assistants inherit pre-approved domain trust, evading URL-based discovery and fresh legal or privacy review. |
| **Borrowed Mechanical Owls carrying Spare Keys** | Unsanctioned browser extensions, local CLI/browser-use agents, and MCP servers holding broad OAuth scopes | Excessive agency and ambient authority turn prompt injection or misconfiguration into confused-deputy writes, reads, and exfiltration across connected systems. |
| **Boarding Up Every Alley Window** | Blanket blocking policies and hard-blocking regex filters run without sanctioned alternatives or shadow calibration | Blanket bans drive adoption onto personal hotspots, encoded bypasses, and unmonitored devices—destroying visibility without eliminating exposure. |
| **Open Courtyard Lamps, Glass Sorting Table & Lightweight Ledger Tags** | Fast-track risk-tiered intake, redaction/policy gateway, self-hosted pure open-source inference runtimes, and metadata-first audit logging | Makes the observable, sovereign path faster than the alley while avoiding the custody paradox of storing raw secrets in a central audit vault. |

> **Where the Metaphor Simplifies Reality:** This allegory isolates friction versus visibility, yet production teams also face binding statutory duties, irreversible leaks, cross-tenant RAG and parser risks, employee-monitoring labor limits, and real self-hosted MLOps costs—detailed under [The Risks](#the-risks) and [Sanctioned Pure-OSS Platform](#sanctioned-pure-oss-platform-and-reference-architecture).

---

## What Is Shadow AI?

Shadow AI covers any AI tool, model, or automated assistant used on work data outside formal organizational approval and oversight. To track where exposure actually lives, group the 2025–2026 surface area into three buckets:

* **External Hosted Tools**
  * **Consumer hosted chatbot SaaS services** used to draft strategy memos, emails, or incident summaries
  * **AI coding assistants and IDE extensions** reading internal repositories without security or license review
  * **AI image, audio, or video generators** processing unreleased product assets or confidential briefings
  * **AI meeting-transcription bots** invited to confidential calls and storing audio, transcripts, and action items off-platform
* **Embedded & Silent Surfaces**
  * **Browser extensions with embedded AI** that silently inspect **DOM** *(Document Object Model)* content across authenticated internal apps
  * **Embedded / piggybacked AI inside already-sanctioned SaaS** — assistants silently enabled inside existing CRM, office, or helpdesk suites, inheriting approved domains and trust status
  * **Personal RAG *(Retrieval-Augmented Generation)* and notebook connectors** indexing corporate cloud drives or ticketing systems into unsanctioned vector stores
* **Local & Agentic Runtimes**
  * **Autonomous agentic sprawl** — local CLI agents, browser-use agents, and unsanctioned **MCP** *(Model Context Protocol)* servers granted broad filesystem, shell, or OAuth permissions over email, drives, and code repositories (`OWASP LLM06:2025` Excessive Agency)
  * **Offline, on-device quantized open-weight inference** running directly on employee laptops via local runtimes or browser-local WebGPU engines, producing zero external API traffic

> **A Typical Workplace Scenario:** Late on a Friday before a customer release, an on-call engineer hits an unfamiliar concurrency failure. The internal documentation search returns nothing useful, and requesting a new tool approval takes six weeks. Under deadline pressure, the engineer copies 200 lines of application logs—containing customer IDs, internal hostnames, and an accidental session token—into a free web chatbot. The debugging answer arrives in four seconds; the operational exposure persists far longer.

Regardless of output quality, sensitive context processed through these channels sits **outside the organization's security, legal, and audit boundary**.

## Why Shadow AI Happens

Four practical pressures drive employees toward unapproved tools:

* **Speed:** Language models accelerate first-draft synthesis, log summarization, boilerplate coding, and translation over manual workflows.
* **Friction:** Approved enterprise tooling is often slower to procure, narrower in capability, or locked behind multi-month intake queues.
* **Awareness Gap:** Employees rarely realize that pasting internal notes into a hosted assistant—or enabling a "helpful" browser extension—creates data-residency, secrecy, or regulatory exposure.
* **Top-Down Disconnect:** Leadership urges teams to "become AI-native" without funding sanctioned, low-friction alternatives.

When a tool clears an immediate bottleneck, people adopt it—policy slide decks notwithstanding.

## Shadow AI vs. Shadow IT

Shadow IT took hold in the 2000s when employees adopted cloud file-sync and webmail ahead of IT approval. Shadow AI follows a similar arc, yet sharpens detection and blast-radius asymmetries—*not* simply because it uses HTTPS (Shadow IT used HTTPS/TLS too), but because of what rides inside the payload and where inference runs:

| Dimension | Traditional Shadow IT | Modern Shadow AI |
| :--- | :--- | :--- |
| **Exposed Payload** | Structured files, attachments, inbox messages | Unstructured prose, source code, logs, screenshots, audio, and tool outputs |
| **Adoption Friction** | Account creation and manual file syncing | Zero-install browser tabs, IDE plugins, piggybacked toggles on approved SaaS, and one-line local binaries |
| **Detection Asymmetry** | Domain/URL reputation and volume spikes over HTTPS | Semantic/multimodal payloads, approved-domain AI traffic, and zero-egress local inference (see [Detection and Monitoring](#detection-and-monitoring)) |
| **Regulatory Exposure** | Moderate to high (data location and access control) | Very high (data retention, automated decisioning, AI literacy duties, IP authorship, and privilege waiver) |
| **Blast Radius** | Passive storage or accidental link sharing | Confused-deputy *(privileged assistant tricked into acting on attacker instructions)* tool execution, cross-tenant RAG leakage, and silent memory persistence |

Lower integration friction paired with active agentic capabilities compresses adoption cycles while expanding what one misconfigured workflow can leak or mutate.

---

## The Risks

### Data Leakage

When employees paste internal memos, customer **PII** *(Personally Identifiable Information)*, source code, legal communications, or HR records into unsanctioned services, disclosure risk goes far beyond "does the vendor train on my data?" (`OWASP LLM02:2025` Sensitive Information Disclosure). External persistence occurs through five mechanisms:

1. **Training and Fine-Tuning Retention:** Prompts folded into future model updates risk subtle memorization or regurgitation across tenant boundaries.
2. **Inference, Safety, and Abuse-Monitoring Logs:** Even under "no-training" terms, external providers typically retain raw prompts and completions for safety reviews or debugging unless **Zero Data Retention (ZDR)** is contractually and technically enforced.
3. **Persistent Session History, Memory, and Prompt Caching:** Conversational memory features, workspace histories, and **KV** *(key-value)* / prompt caches retain context across turns and sessions.
4. **Accidentally Indexed Shared Links:** One-click "share conversation" URLs routinely expose internal architecture diagrams, customer tickets, or draft financials to public search indexes.
5. **Subprocessor and Data-Residency Chains:** Unvetted wrappers and SaaS add-ons frequently route payloads across third-party model APIs and jurisdictions without clear residency guarantees.

### Compliance and Regulatory Risk

*As of December 2026,* effective governance separates **binding statutory law** from **voluntary audit attestations** and sector-specific rules:

| Regime / Standard | Classification | Core Shadow AI Exposure & Key Deadlines |
| :--- | :--- | :--- |
| **GDPR** — Regulation (EU) 2016/679 | Binding statutory law | Unapproved processing can breach Art. 5 (purpose limitation / minimization), Art. 28 (missing Data Processing Agreement), Art. 32 (security), Art. 35 (missing DPIA), and Arts. 44–49 (cross-border transfers). Art. 17 erasure collides with retained provider logs and fine-tuned weights. |
| **HIPAA** — 45 CFR Part 164 | Binding statutory law | U.S. covered entities and business associates **must** execute a Business Associate Agreement (BAA) before transmitting Protected Health Information (PHI); consumer and unvetted tiers fail outright. |
| **EU AI Act** — Regulation (EU) 2024/1689, amended by **Regulation (EU) 2026/1744** (*Digital Omnibus on AI*, in force July 27, 2026) | Binding statutory law | Amended **Article 4** (in effect since Feb 2, 2025) is explicitly an **obligation of means**: providers and deployers must *"take measures to support the development of AI literacy"* and do **not** have to guarantee any specific individual proficiency level. General application and supervisory enforcement began **Aug 2, 2026** (with new Art. 5 prohibitions on CSAM and non-consensual intimate imagery from **Dec 2, 2026**), while high-risk compliance deadlines shifted to **Dec 2, 2027 (Annex III)** and **Aug 2, 2028 (Annex I)**. |
| **AICPA SOC 2** — Trust Services Criteria | Voluntary attestation | *Not* a statute—a voluntary assurance report covering controls such as CC9.2 (vendor risk management), Confidentiality, and Privacy. Unapproved AI vendors still break customer commitments and audit evidence trails. |
| **Sector Recordkeeping & Legal Privilege** | Regulatory / evidentiary rules | Financial services and other regulated sectors face strict communications-retention and eDiscovery mandates; pasting privileged analysis into third-party consumer tools risks waiving attorney-client privilege. |

### Intellectual Property Risk

* **Copyrightability vs. Training-Data Liability:** Under the U.S. Copyright Office's *Copyright and Artificial Intelligence, Part 2: Copyrightability* (January 29, 2025), purely AI-generated outputs and prompt-only creations lack human authorship and copyright protection; only human-authored selection, arrangement, or substantial modification qualifies. Separately, the Office's *Part 3: Generative AI Training* pre-publication report (May 2025) addresses upstream training-data ingestion, memorization, and fact-specific fair-use analysis—distinct from whether outputs can be copyrighted.
* **Trade-Secret Forfeiture:** Disclosing proprietary algorithms, pricing models, or unannounced roadmaps to an external tool without binding confidentiality or NDA obligations can undermine the "reasonable efforts" standard required to preserve trade-secret status.
* **Code-License Contamination:** Assistants trained on mixed public repositories can reproduce copyrighted or incompatible copyleft snippets inside permissively licensed codebases without attribution, creating downstream compliance defects.

### Auditability and Trust

* **Non-Determinism and Silent Model Drift:** Identical prompts yield different outputs across runs, and hosted providers silently update or deprecate model snapshots—breaking incident reproduction without pinned versions and digests.
* **eDiscovery and Legal-Hold Spoliation:** Ephemeral chats and deleted browser histories break litigation holds and regulatory recordkeeping obligations.
* **Automation Bias and Confabulation Accountability:** Plausible hallucinations can land in production code, contracts, or executive decisions without clear sign-off chains.
* **The Audit-Log Custody Paradox:** Capturing *every* raw prompt turns the audit store into the richest secondary breach target. Audit planes should default to **metadata, cryptographic hashes, policy verdicts, and redaction tags**, keeping raw payload capture strictly for encrypted, short-retention, **RBAC** *(Role-Based Access Control)*–gated incident investigations.
* **Tamper-Evidence & GDPR Art. 17 Reconciliation:** Enforce concrete immutability via **WORM** *(Write-Once, Read-Many)* / object-lock storage, **hash-chained** event records, and **separate KMS** *(Key Management Service)* key custody so compromised inference nodes cannot alter history. Reconcile immutable retention with **GDPR Article 17 erasure** through user-identifier **pseudonymization** or **per-subject crypto-shredding** (destroying the subject's encryption key while keeping structural audit hashes intact).

### Threat Model and Trust Boundaries

Treating shadow AI as a flat list of "risky chatbots" misses how compromises cross trust boundaries. Modern agentic workflows also map directly onto the **OWASP Top 10 for Agentic Applications (2026)** (`ASI01`–`ASI06`) alongside `OWASP Top 10 for LLM Applications (2025)` (`LLM01`–`LLM10`):

| Threat Vector | Trust Boundary & OWASP Mapping | Concrete Failure Mode | Primary Mitigation |
| :--- | :--- | :--- | :--- |
| **Ambient Authority & Agentic OAuth** | User identity → Extension / MCP server (`LLM06:2025`, `ASI01`–`ASI03`) | Prompt injection hijacks an agent's goal (`ASI01`), triggers unsafe tool misuse (`ASI02`), or abuses standing read/write OAuth scopes and session cookies (`ASI03`) across email, drives, and repos | Forbid forwarding raw long-lived user OAuth tokens or cluster keys to MCP/RAG tools; use **short-lived, audience-bound delegated token exchange**, periodic **IdP** *(Identity Provider)* consent audits, and human-in-the-loop (HITL) confirmation on writes |
| **Cross-Tenant / Internal RAG Leakage & Poisoning** | Knowledge base → Unauthorized internal role (`LLM08:2025`, `ASI06`) | Shared vector indices drop source **ACL** *(Access Control List)* tags—letting low-privilege users retrieve restricted HR/legal chunks—or ingest poisoned context (`ASI06`) that persists in future answers | Enforce **document-level ACL filtering at retrieval time** with **fail-closed** handling, **push invalidation or bounded TTLs** for ACL-sync revocation lag, and isolate indices by classification tier |
| **Inspection Blind Spots & Analog Hole** | Corporate endpoint → Out-of-band channel (`LLM02:2025`) | Unmonitored endpoints, offline browser-local WebGPU models, and smartphone photos of screens ("analog hole") bypass network controls | Pair endpoint/IdP hygiene and data-centric classification with low-friction sanctioned alternatives rather than network blocking alone |
| **Self-Hosted Supply Chain & Parser/Template RCE** | Public registry → Internal GPU cluster (`LLM03:2025`, `LLM04:2025`, `ASI04`–`ASI05`) | Unsafe Python `pickle` checkpoints, poisoned **`LoRA`** *(Low-Rank Adaptation)* adapters or RAG corpora, compromised containers, **GGUF binary-parser overflows** (`CVE-2024-23496`, `CVE-2026-27940`), and unsandboxed Jinja2 `tokenizer.chat_template` **SSTI** *(Server-Side Template Injection)* (`CVE-2024-34359`, `CVE-2026-5760`) trigger code execution inside the perimeter (`ASI05`) | Treat model artifacts as untrusted parser inputs: prefer `Safetensors` / `GGUF` over `pickle`, **pin patched runtimes**, render chat templates **strictly sandboxed**, verify SHA-256 digests and signatures, and enforce **mTLS** *(mutual TLS)* / workload identity with default-deny egress |
| **Denial-of-Wallet & Runaway Loops** | Agent loop → Compute/API budget (`LLM10:2025`) | Recursive agent calls or oversized contexts exhaust GPU VRAM, stall interactive queues, or trigger runaway external token spend | Enforce per-team budgets, hard context-length caps, rate limits, circuit breakers, and separate interactive vs. batch/agentic queues |

> **Artifact Integrity ≠ Model Safety or Freshness:** Pinned SHA-256 digests and signatures prove *provenance and integrity* (the bytes you approved are the bytes that loaded). They do **not** guarantee absence of parser CVEs, backdoors, or stale safety alignment. Pair digest pinning with a recurring **CVE patching cadence, runtime container scanning, and poisoning/eval reviews**.

---

## How Organizations Are Responding

> **Core Principle:** Make sanctioned AI easier than unsanctioned AI.

The sustainable response contrasts a reactive shadow loop with a closed, observable pure-OSS governance loop:

```mermaid
flowchart LR
    DEMAND["Employee Productivity<br/>Demand"]

    subgraph Shadow["Unsanctioned Shadow Path"]
        UNSANCTIONED["External SaaS /<br/>Local Agent"] --> RISK["Data Exposure, IP Ambiguity<br/>& Audit Blind Spot"]
    end

    subgraph Governed["Governed Pure-OSS Loop"]
        INTAKE["Discovery &<br/>Amnesty Intake"] --> REVIEW["Time-Boxed<br/>Risk-Tiered Review"]
        REVIEW --> GATEWAY["Policy & Redaction Gateway<br/>+ Pure-OSS Platform"]
        GATEWAY --> MONITOR["Metadata Audit,<br/>Eval & Feedback"]
        MONITOR -->|"Capability tuning"| INTAKE
    end

    DEMAND -->|"Blocked or slow tooling"| UNSANCTIONED
    DEMAND -->|"Fast, low-friction option"| INTAKE
```

### Detection and Monitoring

A frequent governance error is treating "prompt injection detection in outbound web traffic" as a single check. Effective monitoring separates **three distinct trust boundaries** and treats scanning SDKs honestly—as **probabilistic risk-reducers, never hard security boundaries**:

| Trust Boundary | Primary Threat | Pure-OSS Control (SPDX) | Operational Limit / Caveat |
| :--- | :--- | :--- | :--- |
| **1. Inbound / Retrieved Context** | Prompt injection & goal hijack (`OWASP LLM01:2025`, `ASI01`) hidden in web pages, emails, PDFs, or MCP tool outputs | Provenance tagging separating untrusted data from system instructions + **`NVIDIA NeMo Guardrails`** (`Apache-2.0`) | Classifiers reduce risk; they cannot mathematically prove immunity against novel indirect injections |
| **2. Tool Execution Boundary** | Confused-deputy execution & privilege abuse (`LLM06:2025`, `ASI02`–`ASI03`) | Short-lived, audience-bound delegated credentials + mandatory HITL approval on side-effecting writes | Requires disciplined scope design and anti-fatigue UX so reviewers do not rubber-stamp approvals |
| **3. Outbound Egress & DLP** | Sensitive data exfiltration (`LLM02:2025`) via prompts, URL parameters, image beacons, or unauthorized `POST` bodies | **Presidio** (`data-privacy-stack/presidio`, `MIT`) for PII/PHI **NER** *(Named Entity Recognition)* + **`Gitleaks`** (`MIT`) for high-entropy secrets/JWTs | Probabilistic only: misses paraphrased trade secrets, Base64/encoded strings, multi-turn splits, and pasted screenshots |

* **Presidio Tuning Caveat:** Its default spaCy models produce false positives and uncalibrated confidence scores unless tuned with context words, custom `PatternRecognizer` validators, or transformer NER—and as a programmatic SDK, it still requires pairing with `Gitleaks` for secret entropy checks.
* **Guardrail Maintenance Notice (`As of December 2026`):** Older guides commonly recommend **`protectai/llm-guard`** (`MIT`) for inbound prompt scanning. That repository was **archived read-only on July 9, 2026** (last release `v0.3.16`, May 2025; associated Hugging Face scanner models unmaintained). Because it no longer receives upstream security patches, use an actively maintained pure-OSS guardrail framework such as **`NVIDIA NeMo Guardrails`** (`Apache-2.0`) for new deployments—or treat any retained `llm-guard` usage strictly as historical context requiring self-managed fork maintenance.
* **DNS and Authorized Egress Inspection:** Track or block unauthorized AI API domains using **`Unbound`** (`BSD-3-Clause`), **`CoreDNS`** (`Apache-2.0`), or **`AdGuard Home`** (upstream `LICENSE.txt` carries **`GPL-3.0-or-later`** boilerplate; some Linux distributions package it as `GPL-3.0-only`). Inspect authorized corporate egress via **`mitmproxy`** (`MIT`) strictly on managed endpoints under documented legal authority.
* **Acknowledge Visibility Blind Spots & Employee-Monitoring Law:** Network DNS and regex DLP cannot see DNS-over-HTTPS (DoH), DNS-over-TLS (DoT), certificate-pinned desktop apps, personal hotspots/BYOD, or piggybacked AI inside approved SaaS domains. Before enabling endpoint or TLS payload inspection, verify regional labor and privacy requirements—especially EU privacy rules and works-council co-determination obligations.
* **Defense-in-Depth Discovery:** Pair network signals with IdP/OAuth consent auditing, endpoint inventory for IDE extensions and local binaries, pre-commit/CI **`Gitleaks`** scanning, and non-punitive discovery surveys.

### Policy and Training

* **Plain-Language AI Acceptable Use Policies (AUPs):** Define allowed vs. prohibited data classes with concrete examples ("public docs ok; customer emails never") instead of vague legalese.
* **AI Literacy Measures:** Map role-specific training—covering hallucinations, prompt injection, privilege waiver, and data handling—directly to amended EU AI Act Article 4 (see [Compliance and Regulatory Risk](#compliance-and-regulatory-risk)).
* **Standardized Governance Frameworks:** Anchor program design to **NIST AI RMF 1.0**, the **NIST AI 600-1 Generative AI Profile** (`Govern`–`Map`–`Measure`–`Manage`), and **ISO/IEC 42001:2023** for organizations maintaining an auditable AI Management System (AIMS).

### Sanctioned Pure-OSS Platform and Reference Architecture

Replacing shadow AI with sanctioned **proprietary SaaS suites** still places prompts, logs, and roadmap control inside an external vendor boundary. The highest-sovereignty architecture runs a **self-hosted, pure OSI-approved open-source stack** separating four numbered planes with explicit trust boundaries:

```mermaid
flowchart LR
    subgraph ClientPlane["1. Client & Untrusted Context Plane"]
        CLIENT["CLI / IDE / Internal Web UI"]
        LOCAL["Offline Workstation<br/>Ollama CLI (MIT) / llama.cpp (MIT)"]
        PROXY["Optional Local Proxy /<br/>Buffered Collector (when connected)"]
        DOCS["Corporate Docs, Mail<br/>& Source ACLs"]
        LOCAL -.->|"Zero egress offline;<br/>sync metadata online"| PROXY
    end

    subgraph ControlPlane["2. Gateway & Control Plane (mTLS + Default-Deny)"]
        GW["Agent Router (Apache-2.0)<br/>Auth/SSO + Tiered Policy"]
        INBOUND["Inbound / Return Guardrails<br/>NeMo Guardrails (Apache-2.0)"]
        REDACT["PII & Secret Inspection<br/>Presidio (MIT) + Gitleaks (MIT)"]
        QUOTA["Token Quotas &<br/>Circuit Breakers"]
        FAIL["Fail-Closed (Tier 2/3)<br/>Reject / Safe Fallback"]
    end

    subgraph DataPlane["3. Inference, RAG & Tool Plane"]
        INGEST["RAG Ingestion &<br/>ACL-Sync Pipeline"]
        RAG["ACL-Filtered RAG<br/>Retriever (TTL / Push Sync)"]
        SELF["Self-Hosted GPU Cluster<br/>vLLM (Apache-2.0) + OLMo 3 / 3.1 (Apache-2.0)"]
        TOOLGATE["MCP / Tool Execution Gate<br/>(Short-Lived Delegated Token)"]
        HITL["Tier-3 HITL Approval<br/>(Side-Effecting Writes)"]
        EXT["Optional Authorized Egress<br/>(ZDR + Redacted Tier-1 Only)"]
    end

    AUDIT["4. Append-Only Audit Plane<br/>WORM + Hash-Chained Metadata<br/>(Separate KMS Custody)"]

    CLIENT --> GW
    PROXY -.->|"Buffered events"| AUDIT
    GW --> INBOUND --> REDACT --> QUOTA
    REDACT -->|"Policy breach / down"| FAIL
    DOCS --> INGEST --> RAG
    GW <--> RAG
    QUOTA -->|"Public / Tier 1"| EXT
    QUOTA -->|"Internal / Tier 2-3"| SELF
    SELF -->|"Return-path inspect"| INBOUND
    SELF --> TOOLGATE
    TOOLGATE -->|"Read-only scoped"| DOCS
    TOOLGATE -->|"Write / exec"| HITL
    GW -.->|"Async mTLS events"| AUDIT
    RAG -.->|"Retrieval ACL events"| AUDIT
    TOOLGATE -.->|"Tool-call verdicts"| AUDIT
```

Two design choices explain the boundaries above (see [Threat Model and Trust Boundaries](#threat-model-and-trust-boundaries) for mTLS, delegated tokens, and RAG ACL-sync TTLs):

* **Offline Workstations Stay Outside `QUOTA`:** Air-gapped laptops running `Ollama CLI` or `llama.cpp` emit zero network traffic and bypass the central gateway; when reconnected, an optional local proxy forwards metadata events asynchronously.
* **Pure-OSS AI Gateway Criteria:** Require a single OSI-approved license with **zero proprietary `enterprise/` SSO/RBAC split**—e.g., **`Agent Router`** (`theagentrouter/agent-router`, formerly `envoyproxy/ai-gateway`, **`Apache-2.0`**), built on Envoy under the Agentic AI Foundation for unified LLM and MCP routing.

#### Core Pure-OSS Building Blocks

* **Inference Runtimes:** Serve multi-user GPU clusters with **`vLLM`** (`Apache-2.0`), and individual developer workstations or edge nodes with **`Ollama`** (`MIT`, strictly the self-hosted `ollama/ollama` CLI/engine) or **`llama.cpp`** (`MIT`).
  * *Ollama Cloud Scope Warning:* Do **not** enable or conflate the closed-source, subscription-based `Ollama Cloud` service (or proprietary wrapper components) with pure open source. Routing prompts to `Ollama Cloud` re-introduces external SaaS egress and breaks air-gapped sovereignty.
* **OSAID 1.0–Aligned Open Models:** For strict Open Source AI compliance—not just downloadable weights—prioritize releases meeting the Open Source Initiative's **Open Source AI Definition (OSAID 1.0)** (code, weights, *and* training-data recipes/provenance). **`OLMo 3` / `OLMo 3.1`** (`Apache-2.0`, succeeding `OLMo 2`) publishes the full open model flow across **Base, Instruct, and Think** variants (7B–32B), including the **`Dolma 3`** pretraining corpus (`ODC-By-1.0`), **`Dolci`** post-training datasets, and **`OLMoTrace`** attribution tooling.
* **Portable Weight & Container Formats:** Prefer **`Safetensors`** (`Apache-2.0`) and **`GGUF`** (`ggml-org/llama.cpp`, `MIT`) over Python `pickle`; see [Threat Model and Trust Boundaries](#threat-model-and-trust-boundaries) for parser/template RCE mitigations.
* **Inspection & Filtering Layer:** Uses the maintained pure-OSS stack in [Detection and Monitoring](#detection-and-monitoring).

> **Pure-OSS Licensing Pitfalls to Verify Before Adoption:** Do not assume every popular "self-hosted" AI project qualifies as pure OSI-approved open source. Verify the exact repository `LICENSE` file and every transitive dependency before rollout:
> * **Custom "open-weight" model licenses** often restrict commercial scale, downstream derivatives, or field of use—granting execution access rather than OSI open-source freedom.
> * **Source-available or branding-restricted UI licenses** impose seat caps or mandatory attribution/branding clauses that fail strict OSI approval.
> * **Open-core gateways** split security-critical SSO, RBAC, or audit features into a proprietary enterprise directory outside the open license.
> * **Non-OSI source-available database dependencies** (such as `SSPL-1.0`, formally rejected by OSI as non-open-source—*not* OSI copyleft) taint the backing data plane. Prefer pure-OSS datastores such as **`PostgreSQL`** (`PostgreSQL` license) or **`FerretDB`** (`Apache-2.0`, providing document-store wire-protocol compatibility atop PostgreSQL).

#### NFR & Operational Trade-off Matrix

| Architecture Option | Latency (**TTFT** / **tok/s** & Inspection Overhead) | VRAM, Contention & Failover Sizing | Capability Parity Risk | Availability / SLO | Day-2 Maintenance Tax |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Local Workstation Inference** (`Ollama CLI` / `llama.cpp`) | Minimal network latency; variable **tok/s** *(tokens per second)* on laptop CPU/GPU; offline devices skip gateway latency | Bounded per device (single user; quantized 7B–14B typical); zero shared noisy-neighbor contention | High — smaller local models widen gap vs. frontier options, re-triggering shadow AI | Device-dependent; fully offline capable | Low central ops; harder fleet runtime patching and audit consistency |
| **On-Prem / Private Self-Hosted** (`vLLM` + `OLMo 3 / 3.1`) | Fast LAN **TTFT** *(time to first token)*; high batched throughput. Regex/`Gitleaks`/light NER adds ~single-digit to tens of ms; transformer guardrail classifiers add ~tens to hundreds of ms synchronously | Explicit CapEx for weights + dynamic **KV cache** + peak concurrency. Isolate **interactive vs. batch/agentic queues** with hard context-length caps. Plan **GPU pod cold-start reload** times (tens of seconds from local NVMe mirror vs. minutes on cold pulls) and N+1 replica failover | Moderate — hinges on hardware budget, post-training, and eval harnesses | Owned HA cluster; air-gap survivable | High — GPU drivers, parser CVE patching, model upgrades, evals, and rule tuning |
| **Gateway-Mediated Hybrid** (Self-Hosted + Redacted Egress) | Balances friction for mixed workloads. **Streaming (SSE — Server-Sent Events) vs. buffered DLP:** buffering outbound replies catches cross-chunk leaks before delivery but spikes TTFT; chunked SSE preserves low TTFT at the cost of partial-leak exposure | Right-sized GPUs for sensitive traffic; elastic burst only for Tier 1 redacted tasks; same queue-isolation and reload bounds apply on sensitive pools | Lowest — matches sovereignty to task complexity | High (multi-backend fallback); degraded offline mode for sensitive tiers | Moderate to high — policy maintenance, classifier drift monitoring, ZDR verification |

#### Digital Sovereignty, Portability & Exit Costs

| Dimension | Self-Hosted Pure-OSS Stack | Third-Party Hosted Agreement |
| :--- | :--- | :--- |
| **Data Ownership, Audit Export & GDPR Art. 17** | Full custody; open **JSONL / Parquet** audit exports on demand (see [Auditability and Trust](#auditability-and-trust) for Art. 17 erasure handling) | Vendor-retained telemetry; constrained export schemas, retention windows, and deletion proof |
| **Wire, API & Weight Portability** | Portable weights (`Safetensors`, `GGUF`) and REST conventions reduce friction—though watch **subtle dialect drift** across "OpenAI-compatible" APIs (note: the `openai/openai-openapi` spec document itself is `MIT`-licensed, whereas hosted services are proprietary) | Proprietary SDKs, stateful assistants, and closed fine-tuning lock-in raise exit costs |
| **RAG, Embeddings & ACL Exit Cost** | Swapping embedding models forces full **vector-index re-indexing**; export normalized **RAG ACL metadata** alongside raw source docs so permissions survive migration | Proprietary vector stores and opaque chunking pipelines trap retrieval indices and ACL state |
| **Upstream Maintenance / Fork Exit Cost** | Archived pure-OSS security tools shift patch/CVE maintenance to an internal fork (see [Detection and Monitoring](#detection-and-monitoring))—budget migration time | Sudden model deprecation, per-token inflation, or commercial terms changes force unscheduled re-writes |
| **Air-Gapped Survivability** | Full offline operation for defense, clinical, or classified enclaves | Fails completely without external internet access |

### Blast Radius, Tiered Controls & Rollback Asymmetry

Map usage into three risk tiers paired with graduated enforcement (**`Observe → Warn/Coach → Isolate → Block`**):

* **Tier 1 — Low Risk (Public Data):** Public documentation drafting, non-sensitive translation, open-source syntax questions → *Observe & Coach*.
* **Tier 2 — Moderate Risk (Internal Code / Confidential Prose / PII):** Internal repos, customer tickets, architecture specs → *Route exclusively through redacted gateway or self-hosted runtime; Warn/Isolate direct external calls*.
* **Tier 3 — High Risk (Production-Credentialed Agents & Regulated Decisions):** Write/exec OAuth scopes, clinical PHI, financial execution → *Strict HITL gate, zero unsanctioned egress, hard Block on bypass*.

Teams must also design for **rollback asymmetry** across both access *and* derived state:

* **Reversible Access & Local-Cache Preconditions:** Revoking OAuth tokens, disabling extensions, or reverting policy configs restores boundaries in minutes. Fast model-digest rollback additionally requires **local artifact-cache preconditions**: a mirrored previous weight digest on fast storage, confirmed VRAM headroom, and tokenizer/schema compatibility with active clients.
* **Derived / Intermediate State Invalidations:** After ACL revocation or poisoned ingestion, rolling back a source document alone is insufficient—**tombstone and invalidate vector-index entries, semantic caches, and KV/prompt caches** so leaked or poisoned context stops serving.
* **Side-Effecting Agent/MCP Mutations:** External writes (pull requests, tickets, emails, config updates) cannot be undone by rolling back a model prompt. Enforce **staging queues, idempotency keys, and explicit compensating actions** on every mutating tool path.
* **Staged Fallback Policy Tiers (Not Binary Off):** During false-positive DLP outages, step down through **staged fallback tiers** (e.g., tightened rate limits, read-only tool mode, or routing exclusively to self-hosted models) rather than disabling DLP all-or-nothing.
* **Irreversible External Exposure:** Rolling back a DNS rule **cannot** erase PII or trade secrets that already left the perimeter or purge third-party abuse logs.

**Canary Before Blocking:** Always deploy new DLP, guardrail, or DNS rules in **shadow/audit-only mode** first to calibrate false-positive rates on real engineering and legal workflows before enabling hard blocks.

#### Day-2 Resilience & Post-Leak Containment

* **Degraded-Mode & Fail-Closed Behavior:**
  * *Policy/Redaction outage:* Fail closed on Tier 2/3 egress—never bypass inspection to protect latency.
  * *Unreachable IdP/SSO:* Block new sessions and Tier 2/3 writes; allow bounded-grace continuity only for verified local read-only sessions.
  * *Audit-sink backpressure:* Use a bounded, encrypted local ring buffer with alerting for Tier 1–2; halt fail-closed on Tier 3 when full.
* **Drift & Air-Gapped Bundle Promotion:** Continuously sample **false-positive and false-negative drift** in redaction/classifier rules as internal jargon evolves. For air-gapped clusters, promote model weights, guardrail rules, and runtime updates exclusively via **signed offline bundles** verified against offline hashes before rollout.
* **Four-Step Post-Leak Containment Sequence:**
  1. **Revoke:** Rotate compromised secrets and revoke implicated OAuth grants or session tokens immediately.
  2. **Scope (Assume Missing Gateway Logs):** When shadow traffic bypassed the gateway, gateway metadata will not exist. Correlate **endpoint, SaaS, and IdP logs** and preserve **non-punitive disclosure** so staff report exact payloads instead of deleting browser history (spoliation).
  3. **Remediate Externally (Low Consumer Assurance):** Issue formal deletion requests under enterprise contracts/DPAs where signed. On **consumer or free accounts without a DPA**, expect low deletion assurance—**assume permanent exposure** and prioritize credential rotation and data invalidation.
  4. **Notify:** Trigger statutory clocks—including **GDPR Article 33** *(72-hour supervisory authority notification; plus Article 34 data-subject notice for high-risk breaches)* and the **HIPAA Breach Notification Rule (45 CFR §§ 164.400–414)** *(60-day outer notification window)*—and record lessons in the governance register.

### When NOT to Use These Controls

Boundary conditions where common countermeasures cost more than they protect:

* **Skip DNS filtering as a primary boundary** if traffic rides shared API/CDN domains or breaks developer tooling—pair it with gateway and IdP controls instead.
* **Skip self-hosted clusters** without dedicated GPU/MLOps ownership or steady traffic volume, where idle CapEx and lag behind frontier task quality outweigh sovereignty gains.
* **Skip offline local workstation runtimes** when central auditability, eDiscovery, or enforceable DLP guarantees are mandatory, or when laptops lack RAM/VRAM headroom for capable quantized models.
* **Skip centralized RAG** on hyper-sensitive M&A, board, or privileged legal corpora where even brief ACL-sync lag is unacceptable.
* **Avoid routing high-throughput CI/batch or air-gapped workloads through one central interactive gateway**—isolate batch/agentic queues and dedicated enclaves so spikes never starve human users.
* **Skip hard-blocking regex DLP** when uncalibrated rules stall legitimate engineering work without shadow-mode tuning.
* **Skip fast-track review** for regulated clinical, hiring, or financial decisioning workflows requiring formal risk assessment.

---

## The Cultural Challenge & Practical Starter Path

Policy and gateways stall when AI curiosity is treated as misconduct. Closing the gap requires confronting real socio-technical friction:

* **Incentive & Liability Asymmetry:** Reward safe enablement speed alongside risk reduction—not just blocked-request counts—so business units and security share one goal.
* **Legacy Procurement & Works-Council Friction:** Route requests through **risk-tiered approval lanes** with time-boxed SLAs (e.g., 48 hours for Tier 1 public-data tools, 10 business days for Tier 2 internal integrations).
* **Dual-Running Costs & Punitive Chargebacks:** Expect overlapping transition bills while migrating off legacy tools. Avoid **punitive internal GPU chargebacks or brittle quotas** during rollout—they reliably trigger shadow AI relapse under deadline pressure.
* **Tier 3 HITL Approval Fatigue:** Overloading reviewers with routine low-context popups turns oversight into "rubber-stamping," re-creating excessive agency in practice (see [Human in the Loop (HITL) AI](human-in-the-loop.md)).
* **Bounded Safe-Harbor Amnesty & Equal Scope:** Separate penalty-free disclosure of low-risk trials from statutory breach reporting, and apply identical intake rules to **executive exceptions** and **contractors/vendors**.

### Phased 90-Day Starter Path *(Single-BU / Pilot-Team Wedge)*

Scope this 90-day sequence to **one pilot business unit or engineering team**—enterprise-wide GPU procurement, works-council negotiations, and organization-wide OAuth cleanup commonly take **2–4+ quarters**:

* **Week 1 — Discovery & Baseline** *(Owner: Security / IT Platform · Exit Signal: Inventory of external, SaaS-embedded, and local runtimes logged)*: Run a non-punitive discovery survey, audit IdP/OAuth consents and SaaS AI toggles, enable shadow-mode DNS/egress logging, and run **zero-egress endpoint discovery** (OS package/binary/process inventory and local model-cache checks for `Ollama`, `llama.cpp`, or `.gguf` files) so offline usage surfaces when DNS/TLS shows zero traffic.
* **Day 30 — Policy, Literacy & Fast Intake** *(Owner: Legal / Governance + Pilot Lead · Exit Signal: ≥90% pilot completion & first risk-tiered requests cleared within SLA)*: Ship a one-page Tier 1/2/3 AUP, launch role-based AI literacy training (per [Compliance and Regulatory Risk](#compliance-and-regulatory-risk)), and open the time-boxed intake queue.
* **Day 60–90 — Gateway Pilot & Exit Decision** *(Owner: Platform / MLOps + Security · Exit Signal: Measured latency, false-positive rate, and redaction benchmark met on pilot tasks)*: Benchmark the [Sanctioned Pure-OSS Platform](#sanctioned-pure-oss-platform-and-reference-architecture) pilot stack on real team tasks, validate audit retention/hash-chaining, schedule quarterly MCP/extension reviews, and decide go/no-go before enterprise rollout.

### Four-Question Pre-Paste Self-Check

Before pasting work context into *any* AI interface—internal or external—teams should check:

1. **Classification:** Does this contain customer PII, PHI, credentials, unreleased IP, or privileged legal analysis?
2. **Boundary & Retention:** Is this runtime inside our approved boundary (or governed by signed DPA/BAA/ZDR terms) with sharing disabled?
3. **Agency:** Does this assistant or MCP server hold read/write scopes broader than this single task requires?
4. **Verification:** If the output is subtly wrong or copied from external text, can I verify and take accountability for it before it ships?

If any answer is uncertain, stop and route the task through the sanctioned intake or redacted gateway.

---

## Conclusion

Shadow AI is already present across many knowledge organizations—not as an act of rebellion, but as an honest signal that existing workflows are too slow for the tasks teams face. The practical question is no longer whether employees use AI; it is whether organizations pair **visibility, enforceable trust boundaries, and pure open-source alternatives** with a culture that rewards transparency.

Teams that rely solely on restriction push risk into unmonitored browsers, personal devices, and local binaries. Teams that combine clear guardrails, fast-track intake, and capable self-hosted tooling turn shadow AI into a safe operational advantage.

Treat shadow AI as a signal—not a scandal.

## Related Articles

* [Open-Weight Models: Architecture, Licensing Boundaries, and Self-Hosted Sovereignty](open-weight-models.md) — Deep dive into OSAID 1.0 licensing boundaries, `Safetensors`/`GGUF` supply-chain hygiene, and owning self-hosted inference stacks.
* [Human in the Loop (HITL) AI](human-in-the-loop.md) — Architectural guide to HITL, HOTL, and HIC oversight topologies, risk-tiered gating, and preventing approval fatigue on agentic actions.
* [Estimating GPU for AI Requirements: VRAM Formulas, Quantization, and Hardware Selection](estimating-gpu-for-ai-requirements.md) — Practical VRAM, KV-cache, and quantization sizing math for planning self-hosted inference capacity.

## References

1. European Union. [*Regulation (EU) 2024/1689 — Artificial Intelligence Act* (Articles 4 and 113, EUR-Lex)](https://eur-lex.europa.eu/eli/reg/2024/1689/oj).
2. European Union. [*Regulation (EU) 2016/679 — General Data Protection Regulation (GDPR)* (EUR-Lex)](https://eur-lex.europa.eu/eli/reg/2016/679/oj).
3. U.S. Department of Health and Human Services. [*HIPAA Privacy, Security, and Breach Notification Rules (45 CFR Part 164)* (eCFR)](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164).
4. National Institute of Standards and Technology (NIST). [*Artificial Intelligence Risk Management Framework (AI RMF 1.0)*, NIST AI 100-1 (January 2023)](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf).
5. National Institute of Standards and Technology (NIST). [*AI RMF: Generative Artificial Intelligence Profile*, NIST AI 600-1 (July 2024)](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf).
6. OWASP GenAI Security Project. [*OWASP Top 10 for Large Language Model Applications (2025)* — LLM01 (Prompt Injection), LLM02 (Sensitive Information Disclosure), LLM06 (Excessive Agency)](https://genai.owasp.org/llm-top-10/).
7. International Organization for Standardization. [*ISO/IEC 42001:2023 — Information technology — Artificial intelligence — Management system*](https://www.iso.org/standard/81230.html).
8. U.S. Copyright Office. [*Copyright and Artificial Intelligence, Part 2: Copyrightability* (January 29, 2025)](https://www.copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-2-Copyrightability-Report.pdf).
9. Open Source Initiative (OSI). [*The Open Source AI Definition (OSAID) — Version 1.0* (October 2024)](https://opensource.org/ai/open-source-ai-definition).
10. AICPA & CIMA. [*SOC 2 — SOC for Service Organizations: Trust Services Criteria*](https://www.aicpa-cima.com/topic/audit-assurance/audit-and-assurance-greater-than-soc-2).
11. European Union. [*Regulation (EU) 2026/1744 — Digital Omnibus on AI* (amending Regulation (EU) 2024/1689, entered into force July 27, 2026, EUR-Lex)](https://eur-lex.europa.eu/eli/reg/2026/1744/oj).
12. OWASP GenAI Security Project. [*OWASP Top 10 for Agentic Applications (2026)* (`ASI01`–`ASI10`) and additional *LLM Top 10 (2025)* risks `LLM03` (Supply Chain), `LLM04` (Data and Model Poisoning), `LLM08` (Vector and Embedding Weaknesses), and `LLM10` (Unbounded Consumption)](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications/).
13. Pinpoint Breach-Notification Clauses — [*GDPR Articles 33–34* (Regulation (EU) 2016/679, EUR-Lex)](https://eur-lex.europa.eu/eli/reg/2016/679/oj) and [*HIPAA Breach Notification Rule (45 CFR §§ 164.400–414)* (eCFR)](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-D).
14. U.S. Copyright Office. [*Copyright and Artificial Intelligence, Part 3: Generative AI Training* (Pre-Publication Version, May 2025)](https://www.copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-3-Generative-AI-Training-Report-Pre-Publication-Version.pdf).
15. NVIDIA. [*NeMo Guardrails* (`Apache-2.0`)](https://github.com/NVIDIA-NeMo/Guardrails).
16. Data Privacy Stack. [*Presidio* (`MIT`, community-governed successor to Microsoft Presidio)](https://github.com/data-privacy-stack/presidio).
17. Gitleaks. [*Gitleaks Secret Scanner* (`MIT`)](https://github.com/gitleaks/gitleaks).
18. Agentic AI Foundation. [*Agent Router* (formerly `envoyproxy/ai-gateway`, `Apache-2.0`)](https://github.com/theagentrouter/agent-router).
19. Protect AI. [*LLM Guard* (`MIT`, **archived read-only July 9, 2026**)](https://github.com/protectai/llm-guard).
20. Allen Institute for AI (Ai2). [*Olmo 3* (`arXiv:2512.13961`, `Apache-2.0` weights/code; `Dolma 3` corpus under `ODC-By-1.0`)](https://arxiv.org/abs/2512.13961).
21. Hugging Face [*`safetensors`* (`Apache-2.0`)](https://github.com/huggingface/safetensors) and [*`ggml-org/llama.cpp`* / GGUF (`MIT`)](https://github.com/ggml-org/llama.cpp).
22. National Vulnerability Database (NVD) — Parser & Template RCE Advisories: [`CVE-2024-23496`](https://nvd.nist.gov/vuln/detail/CVE-2024-23496), [`CVE-2024-34359`](https://nvd.nist.gov/vuln/detail/CVE-2024-34359), [`CVE-2026-27940`](https://nvd.nist.gov/vuln/detail/CVE-2026-27940), and [`CVE-2026-5760`](https://nvd.nist.gov/vuln/detail/CVE-2026-5760).

## Changelog

- **Dec 31, 2026:** Completed Rubric v2.0 multi-role review (Reader Mode, Subject Expert, Technical Architect & Security, OSS Licensing Auditor); applied improvements ([Review Report](../../reviews/ai/shadow-ai-review.md)).
- **Feb 21, 2026:** Initial publication.
