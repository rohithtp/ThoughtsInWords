# Open-Weight Models: Architecture, Licensing Boundaries, and Self-Hosted Sovereignty

**Date:** December 30, 2026
**Last Updated:** December 31, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/ai/open-weight-models-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

Downloadable **open-weight models** let teams run, inspect, pin, and fine-tune machine learning inference on their own hardware—removing runtime vendor lock-in, enabling air-gapped deployment, and keeping sensitive prompts inside an owned trust boundary. Yet "open-weight" is **not** synonymous with **Open Source AI** under the Open Source Initiative's **Open Source AI Definition (OSAID 1.0)**: releasing trained numerical parameters grants execution sovereignty, not full training reproducibility.

Building a durable self-hosted stack separates three independent layers: **checkpoint license terms** (verifying OSI-approved grants per revision), **pure open-source artifact and serving pipelines** (safe formats, offline-verifiable signing, and right-sized runtimes), and **realistic operational ownership** (hardware capacity, evaluation rigor, security boundaries, and ongoing maintenance). This essay pairs an allegorical fable about Ashvale's weavers with a practical reference architecture, security threat model, and adoption boundary.

## Key Points

* **Open Weights Are Not Automatically Open-Source AI:** Under **OSAID 1.0**, true Open Source AI requires inference code, trained weights, and *data information*—not necessarily raw copyrighted or personal data. Most open-weight releases still omit full curation recipes.
* **Verify Licenses Per Checkpoint, Never by Brand:** Families often mix permissive weights with custom source-available licenses imposing monthly active user (MAU) caps or acceptable-use restrictions; inspect the exact checkpoint's `LICENSE` file and SPDX (Software Package Data Exchange) identifier before adoption.
* **Standardize on Pure-OSS Formats and Runtimes:** Pair safe tensor containers (`Safetensors`, `GGUF`) with OSI-approved local or cluster runtimes, `PEFT`/`LoRA` adapters, and reproducible evaluation harnesses—checking dev/prod parity on structured outputs and tool calls.
* **Harden Beyond Tensor Deserialization:** `Safetensors` and `GGUF` block Python `pickle` remote code execution (RCE) in tensor payloads, **not** unsandboxed Jinja2 `chat_template` Server-Side Template Injection (SSTI), native parser flaws, or GPU driver bugs. Pin digests, verify mirrors, and size VRAM for dynamic **KV-cache** growth—not weights alone.
* **Shift Gatekeeper Risk Into Engineering Stewardship:** Downloaded weights trade per-token API rent for GPU CapEx, power, driver patching, evaluation-suite upkeep, and on-call reliability.

![Calm editorial illustration showing a closed curtained stone pavilion on a twilight left hillside connected by a stone bridge to an airy sunlit terracotta community workshop on the right, where artisans inspect and tune a visible brass-and-iron mechanical pattern-loom weaving teal-and-amber threads beside open shelves of ledgers.](../../assets/images/ai/open-weight-models.png)

*From a sealed, curtained endpoint to an inspectable community loom where weights, adapters, and ledgers stay under your own roof.*

---

## The Fable

### The Weavers of Ashvale and the Cast-Iron Loom

In the valley town of Ashvale, the weavers depended on the **Curtained Loom-House** atop the ridge. They never stepped inside. Each morning, they slipped raw thread and pattern notes through a narrow brass slot, paid coins by the inch, and waited for finished cloth to slide back beneath the locked door.

For a while, the arrangement felt effortless. Then, over a single winter, the Loom-House changed its thread tension without telling anyone, breaking every tapestry Ashvale had calibrated. Tolls doubled the following month, and when the town council brought sensitive civic banners to be woven privately, the shutters dropped shut.

Relieved by a gift from a cooperative foundry, Ashvale installed a **Cast-Iron Pattern-Loom** in its own sunlit hall. For the first time, the loom ran completely offline, driven by the river beside the village. The gears were visible in plain daylight. Skilled apprentices carved **lighter brass gear sets** so smaller hillside cottages could weave slightly simpler cloth without building massive stone halls, while others bolted **auxiliary pattern cams** onto the side shaft to weave Ashvale's local motifs without recasting the whole iron frame.

Yet sobering surprises awaited the weavers.

First, a visiting merchant offered them a gleaming second loom for free—until the guild leader read the **restrictive brass plaque** riveted beneath its frame. It forbade large neighboring towns from operating the loom, barred apprentices from studying its weave to build newer looms, and let the donor revoke rights if the cloth displeased them. The metal sat in Ashvale's hall, yet it still belonged to a landlord.

Second, even on the genuinely free Cast-Iron Pattern-Loom, the elders realized that holding the finished gears was not the same as possessing the **original wool-blending ledger**—the exact notes recording which fleeces, dyes, and river washes had been combined to cast and tune the pattern.

Third, owning cast iron never meant the cloth wove itself. Each season, Ashvale's crew had to clear river silt from the waterwheel, oil every axle, inspect worn teeth after spring storms, and keep spare brass gears calibrated on the shelf.

Still, when dusk fell over the valley, the council preferred the hum of their own sunlit hall to knocking on a locked door on the ridge.

---

### The Moral of the Story

1. **Possessing the tool beats renting through a keyhole.** Running the loom under your own roof prevents silent tension swaps, overnight toll hikes, and shut slots on sensitive work.
2. **Read the plaque—and check for the ledger.** Free-to-download iron with restrictive terms is still rented power, and holding finished gears is not the same as holding the recipe that shaped them.
3. **Sovereignty shifts accountability; it never erases upkeep.** Moving to community iron removes gatekeepers while placing waterwheel maintenance, gear inspection, and cloth quality squarely in your own hands.

---

## Architectural Breakdown: From Rented Endpoints to Sovereign Weights

The story of Ashvale mirrors the real trade-off behind self-hosted AI—trading a metered boundary for control, pinning, and data residency while absorbing legal diligence, security, and Day-2 upkeep.

### Decoding the Fable: Where Sovereignty, Licensing, and Toil Diverge

| Fable Element | Real-World Equivalent | Mechanism & Failure Mode |
| :--- | :--- | :--- |
| **Curtained Loom-House** | Closed, API-only model endpoint | Inference crosses a metered external boundary; silent upstream weight drift, pricing hikes, or policy refusals break calibrated downstream workflows. |
| **Cast-Iron Pattern-Loom** | Self-hostable open-weight model checkpoint | Published parameter files execute offline or air-gapped on pure open-source runtimes, preserving version pinning, auditability, and data residency. |
| **Lighter Brass Gear Sets & Auxiliary Cams** | Quantized weights (`FP8`, `INT8`, `INT4`, `GGUF` K-quants) & `LoRA`/`QLoRA` adapters | Shrink memory footprint and specialize behavior without recasting base weights; aggressive compression degrades accuracy/formatting, and adapters stay tightly coupled to exact base digests and chat templates. |
| **Restrictive Brass Plaque** | Custom source-available / non-OSI weight licenses | Impose MAU thresholds, field-of-use bans, or output-training restrictions; downloadable metal with revocable or gated terms remains landlord-controlled. |
| **Missing Wool-Blending Ledger** | Omitted training-data & curation recipes (`OSAID 1.0` gap) | Most open-weight releases exclude full datasets and curation pipelines, preserving execution freedom without full training reproducibility or provenance transparency. |
| **River-Silt Clearing & Axle Upkeep** | Day-2 MLOps / SRE operational ownership | Eliminating per-token gatekeepers never erases human labor—teams own GPU capital costs, power, driver patching, evaluation harnesses, and on-call reliability. |

**Simplification Caveat:** *Where the fable compresses reality*—a mechanical loom is deterministic, so inspecting visible gears lets artisans predict every stitch, and swapping a cam or gear behaves cleanly in isolation. Real open-weight models are high-dimensional statistical matrices whose learned interactions cannot be hand-inspected to guarantee factual accuracy or eliminate hallucinations; moreover, quantization and `LoRA` adapters interact non-linearly with tokenizers, chat templates, and domain prompts, requiring continuous empirical evaluation, red-teaming, and governance review even with open weights and an open training ledger.

---

### 1. The Openness Spectrum: Closed Endpoints vs. Open Weights vs. Open-Source AI

Engineering discussions frequently collapse every downloadable model under the label "open source." In practice, model openness spans four distinct legal and technical tiers—and software/weight SPDX licenses (`Apache-2.0`, `MIT`, `BSD-3-Clause`) must not be confused with **open-data licenses** such as `ODC-By-1.0` (an open-data grant rather than an OSI software license):

| Tier | Released Artifacts | Typical License | Reproducibility & Governance Reality |
| :--- | :--- | :--- | :--- |
| **1. Closed API-Only Models** | Hosted inference endpoint only *(abstract contrast category)* | Proprietary Terms of Service | Zero local inspection, zero offline operation, silent upstream weight drift, and full dependency on vendor pricing, retention, and availability. |
| **2. Restricted / Custom-Licensed Open-Weight ("Source-Available Weights")** | Downloadable weights (often with partial code); no training data | Source-available / non-OSI terms (e.g., `BSL-1.1`, `SSPL-1.0`, `ELv2`, `RAIL`/`OpenRAIL` use-restricted licenses, or custom MAU thresholds and anti-competition bans) | **Non-OSI and excluded from pure-OSS stacks.** Permits local execution inside narrow conditions, yet retains unilateral legal or field-of-use restrictions incompatible with unrestricted freedom. |
| **3. Permissive OSI Open-Weight Models** | Downloadable weights + inference code; training corpus partial or undisclosed | OSI-approved (`Apache-2.0`, `MIT`, `BSD-3-Clause`) | Eliminates runtime and commercial gatekeeping; enables sovereign, air-gapped hosting and fine-tuning. Cannot be independently retrained from scratch without the missing data recipe. |
| **4. Open-Source AI Exemplars (OSAID 1.0–Aligned)** | Weights + training/inference code + `OSAID 1.0` *Data Information* (detailed dataset descriptions/listings under OSI-approved terms or linked open datasets) | OSI-approved software/weights (`Apache-2.0`, `MIT`) paired with open-data grants (e.g., `ODC-By-1.0`) | Close-fit exemplars—not formal OSI certifications—span **OSI validation-phase / early pioneers** (`AI2 OLMo / OLMo 2` + `Dolma`, `EleutherAI Pythia`, `LLM360`) and **OSAID-aligned releases** (`Hugging Face SmolLM / SmolLM2` trained on `FineWeb`). |

> **Dataset Provenance Caveat:** Even Tier 4 open-data releases carry copyright and lifecycle risk—`EleutherAI Pythia`'s original corpus (*The Pile*) experienced `Books3` copyright takedowns, affecting third-party redistribution and exact retrainability.

**Practical Rule:** Never infer licensing from a project's marketing page or assume every checkpoint inside a model family shares the same grant. Always inspect the exact checkpoint's `LICENSE` file, notice files, and SPDX identifier—remembering that **`Apache-2.0` includes an explicit patent grant, whereas `MIT` and `BSD-3-Clause` do not**. Just as dual-asset repositories separate prose and code grants ([Dual-Asset Licensing](../licensing/dual-asset-licensing-digital-gardens-cc-by-mit.md)), AI stacks must track code, weight, adapter, and dataset licenses independently—and decide whether compliance requires **Tier 3** (execution freedom) or **Tier 4** (training-data transparency).

---

### 2. Inside an Open-Weight Artifact & Pure-OSS Inference Pipeline

Before wiring open-weight models into applications, six foundational concepts clarify what actually lives on disk and consumes memory at runtime:

* **Weights (Parameters) & Companion Artifacts:** Learned floating-point numbers representing the model's neural connections, stored as tensor archives plus tokenizer definitions and chat-template metadata. Rough uncompressed weight footprints scale as ~**2 bytes/param** (`BF16`/`FP16`), ~**1 byte/param** (`FP8`/`INT8`), and ~**0.5 bytes/param** (`INT4`, plus scale/zero-point overhead)—so an 8B model occupies ~16 GB in `BF16` versus ~4.5–5.5 GB in 4-bit quantization. Multimodal releases add companion artifacts (e.g., `GGUF` `mmproj` vision projectors or audio encoders) that must be pinned, scanned, and audited alongside base weights.
* **Dense vs. Mixture-of-Experts (MoE):** A *dense* model activates every parameter per generated token; an *MoE* model routes each token through a small subset of specialized "expert" layers. MoE cuts per-token compute, though **all** parameters normally reside in memory. **MoE expert offloading** (CPU/NVMe/unified-memory hybrid execution) lets smaller nodes run large sparse MoEs at lower tokens/second, while multi-GPU deployments incur expert-parallel routing and load-imbalance overhead.
* **Quantization & Precision Modes:** Compressing parameters from `BF16`/`FP16` down to 8-bit or 4-bit cuts memory bandwidth dramatically—the dominant bottleneck in LLM decoding. Distinguish **weight-only** quantization (`W4A16` / `GGUF` K-quants, ideal for memory-bandwidth-bound local/low-batch inference) from **weight-activation** quantization (`W8A8` / `FP8`, exploiting native GPU tensor cores for high-batch throughput). Post-training quantization (PTQ) is sensitive to **calibration-dataset mismatch** (general web calibration can degrade specialized code, medical, or non-English tasks); for small models (`<8B`), importance-matrix (`imatrix`) calibration noticeably preserves quality.
* **KV Cache (Key-Value Cache):** Runtime memory holding attention states for prior tokens so decoding avoids recomputing the prompt at every step. Memory grows linearly with context length and concurrency on classic multi-head attention (`MHA`) models; modern architectures—**Grouped-Query Attention (`GQA`)**, **Multi-Head Latent Attention (`MLA`)**, sliding-window attention, and hybrid state-space/attention (SSM) models—substantially reduce or partially bound KV growth. **KV-cache quantization** (`FP8`/`INT8`) trims footprint further, though reasoning models that emit long `<think>` chains inflate both KV memory and generation latency.
* **TTFT, TPOT & Serving Primitives:** **Time to First Token (TTFT)** measures prefill responsiveness; **Time Per Output Token (TPOT)** measures steady decoding speed. In high-concurrency serving, **`PagedAttention`** reports **2–4×** throughput gains over naive contiguous KV allocation by curbing memory fragmentation. Complementary primitives include **chunked prefill** (interleaving prompt prefill with active decodes to stop long prompts from blocking short ones), **constrained grammar decoding** (JSON-schema finite-state machines in `vLLM`/`SGLang`), and **speculative decoding** (pairing a small draft model with the target model—trading extra VRAM and draft tuning for lower TPOT).
* **LoRA / QLoRA (Low-Rank Adaptation):** Trains tiny low-rank adapter matrices alongside frozen base weights to specialize behavior without duplicating full checkpoints. Distinguish **`merge-then-quantize`** (fine-tuning and merging into a `BF16`/`FP16` base *before* quantizing, avoiding compounding error) from **`QLoRA`** (backpropagating into adapters through a frozen 4-bit NF4 base). Merging `LoRA` deltas directly into already-quantized weights introduces **merge drift**, and serving dozens of concurrent **multi-LoRA** adapters adds VRAM and adapter-swap latency.

#### Pure-OSS Open-Weight Lifecycle & Serving Architecture

The diagram below traces a self-hostable open-weight pipeline using strictly OSI-approved artifacts, verification gates, admission controls, and runtimes:

```mermaid
flowchart LR
    subgraph Source["1. Artifact Sourcing & Audit"]
        CHK["OSI-Approved Checkpoint<br/>(Apache-2.0 / MIT / BSD-3-Clause)"]
        FMT["Safe Tensor Formats<br/>(Safetensors / GGUF + mmproj)"]
        SIG["SHA-256 Digest &<br/>Cosign Attestation"]
        CHK --> FMT --> SIG
    end

    subgraph Adapt["2. Adaptation & Compression"]
        LORA["PyTorch + PEFT<br/>(LoRA -> Merge in BF16)"]
        QLORA["QLoRA Path<br/>(Frozen 4-bit Base + Adapter)"]
        QUANT["PTQ / imatrix Pass<br/>(BF16 -> FP8 / INT8 / INT4)"]
        EVAL["lm-evaluation-harness<br/>(Task, Format & Regression Gate)"]
        LORA --> QUANT
        QUANT --> EVAL
        QLORA --> EVAL
    end

    subgraph Mirror["3. Atomic Bundle & Control Plane"]
        BND["Pinned Bundle Mirror<br/>(Weights + Quant + Adapter + Template)"]
        GW["API Gateway & Admission Control<br/>(authN/Z, Token Caps, 429s, Bulkheads)"]
    end

    subgraph Serve["4. Pure-OSS Serving Runtimes"]
        LOCAL["Local / Edge Single-Node<br/>(llama.cpp / Ollama)"]
        PROD["Multi-User GPU Cluster<br/>(vLLM PagedAttention /<br/>SGLang RadixAttention)"]
    end

    subgraph Operate["5. Sovereign Consumption & Telemetry"]
        APPS["Air-Gapped & Local Apps<br/>(OpenAI-Style REST Endpoints)"]
        OTEL["Self-Hosted OpenTelemetry<br/>(TTFT, TPOT, KV-Cache Pressure)"]
    end

    SIG --> LORA
    SIG --> QLORA
    SIG --> QUANT
    EVAL -->|"Fail: Reject / Retune"| Adapt
    EVAL -->|"Pass: Promote Digest"| BND
    BND --> LOCAL
    BND --> PROD
    APPS --> GW
    GW --> LOCAL
    GW --> PROD
    LOCAL -.-> OTEL
    PROD -.-> OTEL
    OTEL -.->|"Sizing & Regression Feedback"| EVAL
```

> **Dev/Prod Parity Warning:** An OpenAI-style REST endpoint across `llama.cpp`, `vLLM`, and `SGLang` does **not** ensure identical behavior—structured-output grammars, streaming tool-call deltas, stop tokens, and sampling defaults diverge. Run contract tests against the *exact* target runtime before cutover.

#### Traced Lifecycle Example: Promoting One Quantized 8B Model

1. **Pin:** Archive the `BF16` master (~16 GB), verify its SHA-256 digest, and sign with an internal key.
2. **Compress:** Derive a calibrated `W4A16` / `GGUF` `Q4_K_M` artifact (~5 GB), leaving the `BF16` master untouched.
3. **Gate:** Run `lm-evaluation-harness` plus 200 golden domain prompts; reject back to Step 2 if JSON tool-call validity drops below threshold.
4. **Size:** Reserve ~5.5 GB weights + ~1.5 GB runtime overhead + peak KV headroom (e.g., 16 concurrent 8K-token `GQA`/`FP8` sessions) behind `max_tokens` caps.
5. **Promote / Roll Back:** Ship `(base_digest, quant_spec, adapter_digest, chat_template, eval_report)` atomically; on canary breach, flip the gateway route back to the prior pinned bundle.

#### Pure-OSS Component Inventory

| Layer | Pure-OSS System | License (SPDX) | Core Responsibility |
| :--- | :--- | :--- | :--- |
| **Safe Tensor Storage** | **Safetensors** | `Apache-2.0` | Zero-copy, memory-mapped tensor format blocking pickle deserialization (100 MB header cap). |
| **Edge Quantized Format** | **GGUF** *(spec)* | `MIT` *(in `ggml-org/ggml`)* | Single-file format spec inside `ggml-org/ggml` bundling weights, quant metadata, tokenizer, and chat template. |
| **CPU/GPU Local Runtime** | **llama.cpp** | `MIT` | Minimal C/C++ engine for CPU, Vulkan, and ROCm/HIP—plus proprietary SDK backends (`CUDA`, `Metal`). |
| **Local Model Lifecycle** | **Ollama** | `MIT` *(engine only)* | Local daemon on a forked GGML backend (`llama-server` compatibility + Apple MLX); day-zero lag vs. upstream. Only `ollama/ollama` is `MIT`, distinct from commercial `Ollama Cloud` and `registry.ollama.ai` weight terms. |
| **High-Throughput Serving** | **vLLM** | `Apache-2.0` | Multi-user serving engine with **PagedAttention**, chunked prefill, multi-LoRA, and built-in JSON-schema finite-state machine (FSM) constrained decoding. |
| **Structured / Prefix Serving** | **SGLang** | `Apache-2.0` | Serving runtime using **RadixAttention** for prefix caching and fast FSM-constrained structured generation. |
| **Core Tensor Framework** | **PyTorch** | `BSD-3-Clause` *(+ bundled notices)* | GPU/CPU tensor computation, training loops, and distributed collectives (`NCCL` / `RCCL`). |
| **Model & Tokenizer Library** | **Transformers** | `Apache-2.0` | Reference architecture implementations, tokenizers, and `Safetensors` loaders. |
| **Adapter Composition** | **PEFT** | `Apache-2.0` | Modular `LoRA` and `QLoRA` parameter-efficient fine-tuning and adapter merging. |
| **Evaluation Harness** | **EleutherAI lm-evaluation-harness** | `MIT` | Reproducible offline benchmark suite for task accuracy, quantization loss, and regression gating. |
| **Artifact Signing** | **Sigstore Cosign** | `Apache-2.0` | Cryptographic signing for images, bundles, and air-gapped mirrors (supports offline keys and `--trusted-root`). |
| **Runtime Observability** | **OpenTelemetry** | `Apache-2.0` | Telemetry export via **GenAI SemConv** (`gen_ai.server.time_to_first_token`, `gen_ai.server.time_per_output_token`). |

*Note:* External public model registries and their weight terms lie outside this table's pure-OSS guarantee.

---

### 3. Security Boundaries, Operational Failure Modes, and Hidden Costs

Running downloaded weights inside your own perimeter eliminates third-party API egress, yet introduces six concrete operational and security failure modes:

1. **Deserialization RCE, Template Injection & Mirror Integrity:**
   * **Risk:** Legacy `.bin`/`.pt` `pickle` files and `--trust-remote-code` execute arbitrary code on load. `Safetensors`/`GGUF` protect only *tensors*—unsandboxed Jinja2 `chat_template` strings triggered critical SSTI RCEs (`CVE-2024-34359` in `llama-cpp-python` `< 0.2.72`; `CVE-2026-5760` in `SGLang`'s `/v1/rerank`). Native parser/tokenizer CVEs, driver bugs, and poisoned upstream weights remain live risks.
   * **Mitigation:** Ban `.bin`/`.pt` and `--trust-remote-code`; use `Safetensors`/`GGUF`, `jinja2.sandbox.SandboxedEnvironment`, `mmproj` audits, pinned SHAs, and **Sigstore Cosign** (proves *mirror integrity and provenance*, not backdoor-free weights). Behind an air gap, replace online Fulcio/Rekor/TUF with offline static keys (`cosign.key`/`cosign.pub`) or bundles + `--trusted-root` (`SIGSTORE_ROOT_FILE`); for `Ollama`, set `OLLAMA_NO_CLOUD=1` and stage `models/blobs/` and `models/manifests/`.
2. **Silent Quantization & Adapter Degradation:**
   * **Risk:** Aggressive compression or calibration skew looks fluent in chat while breaking JSON schemas, tool calls, arithmetic, or long-context recall; quantized `LoRA` merges accumulate drift.
   * **Mitigation:** Gate every precision step with `lm-evaluation-harness` plus domain golden suites, pairing evaluation with FSM constrained decoding (never as a substitute for accuracy tests).
3. **KV-Cache Exhaustion, Multi-Tenant Side Channels & Daemon Exposure:**
   * **Risk:** Unbounded prompts, `<think>` chains, and high concurrency trigger OOMs or "sponge" DoS. Shared `vLLM`/`SGLang` prefix caches leak timing/prompt signals across tenants. Misconfigured `0.0.0.0:11434` binds expose unauthenticated daemons.
   * **Mitigation:** Size VRAM for peak KV cache ([Estimating GPU](estimating-gpu-for-ai-requirements.md); [CPU to GPU](cpu-to-gpu-transition-strategy.md)); bind local daemons to `127.0.0.1` or authenticated RBAC proxies; enforce `max_tokens` caps, queue timeouts, `429` load shedding, interactive-vs-batch bulkheads, and tenant-salted/disabled prefix sharing.
4. **Rollback Asymmetry, GPU Non-Determinism & Swap Blast Radius:**
   * **Risk:** Continuous batching, floating-point reduction order, tensor-parallel degree, and driver versions make inference non-deterministic—pinned rollbacks restore *immutable artifacts and statistical parity*, not bit-exact text. Blue/green swaps need ~**2× VRAM** (or cold-reload downtime), drop in-flight streams, wipe prefix caches, break embedding vectors, and cannot undo executed tool calls or purge memorized PII (right-to-be-forgotten limits).
   * **Mitigation:** Version `(base_digest, quant_spec, adapter_digest, chat_template, system_prompt, driver_tag)` atomically ([Local LLM Lifecycle](local-llm-lifecycle-ollama-model-management.md)), drain streams on swap, decouple embedding-index versions, and make agent tool calls idempotent.
5. **Telemetry Leakage, Training-Data Opacity & Compliance (*As of December 2026*):**
   * **Risk:** Unredacted `OpenTelemetry` logs leak PII/secrets. Under **EU AI Act Article 53(2)** (GPAI Guidelines), the partial open-source exemption waives Annex XI/XII docs only below the systemic-risk threshold—EU copyright compliance (`Art. 53(1)(c)`) and a public training-data summary (`Art. 53(1)(d)`) still apply, and above **`10^25` FLOPs** (`Art. 51(2)`) the exemption vanishes entirely (full Art. 53 + Art. 55).
   * **Mitigation:** Route `OpenTelemetry` strictly to a self-hosted collector with PII/secret redaction and bounded retention; check GPAI compute thresholds; prefer Tier 4 models when policy demands deeper lineage.
6. **Air-Gapped Day-2 Drift:**
   * **Risk:** Disconnected mirrors accumulate unpatched CVEs, expired keys, driver mismatches, and EOL model families.
   * **Mitigation:** Pin a container + driver/`CUDA`/`ROCm` matrix, scan staged imports, regression-test CVE patches for numerical drift, rotate/revoke `Cosign` keys, and track EOL horizons.

---

### 4. Architectural Trade-Offs & When NOT to Self-Host

Owning model weights does not make self-hosting the optimal answer for every workload. Compare the three canonical deployment topologies against your non-functional requirements (NFRs):

| NFR / Dimension | 1. Closed API-Only Endpoint *(Contrast)* | 2. Local / Edge Single-Node OSS (`llama.cpp` / `Ollama`) | 3. Self-Hosted Production Cluster (`vLLM` / `SGLang`) |
| :--- | :--- | :--- | :--- |
| **Latency & Throughput** | Variable network RTT; elastic vendor batching | Predictable single-user latency; limited concurrency | Low internal TTFT & high batch throughput with `PagedAttention` / `RadixAttention` |
| **Data Sovereignty & Air-Gapped Operation** | Prompts cross external trust boundary | Full offline isolation when `OLLAMA_NO_CLOUD=1` & local mirrors are enforced | Complete VPC / [air-gapped isolation](../cloud-native/air-gapped-environment-development-deployment.md); mitigates [Shadow AI](shadow-ai.md) |
| **Cost Structure** | Pure OpEx per token; zero idle cost, spikes at volume | Sunk workstation hardware + electricity | High fixed GPU CapEx/reserved lease; lowest marginal cost at high sustained utilization |
| **Customization & Version Pinning** | Limited fine-tuning; silent model deprecations | Total pin control, custom `Modelfile`s, fast prototyping (mind forked GGML day-zero lag) | Atomic digest pinning, multi-LoRA serving, custom decoding constraints |
| **Supply-Chain & Security Ownership** | Delegated to vendor contract & SLA | Local file integrity, loopback binding & OS patching | Full ownership of `Safetensors`/`Cosign` mirrors, RBAC, driver CVEs, tenant cache isolation & ingress redaction |
| **Day-2 Ops Toil** | Minimal operational toil; high lock-in friction | Low (periodic pulls, storage pruning & local updates) | High (GPU scheduling, KV-cache tuning, autoscaling, observability, on-call) |

#### Scaling-Tier Boundaries & NFR Heuristics

| Tier | Typical Hardware & Interconnect | Dominant Bottleneck & Signal | Operational Reality |
| :--- | :--- | :--- | :--- |
| **(a) Single-GPU** | 1 workstation/server GPU (or unified memory) | Memory bandwidth & VRAM ceiling; quantize weights (`W4A16`/K-quants) first | Lowest operational complexity; zero inter-GPU fabric failures; ideal up to ~32B quantized or small MoE models. |
| **(b) Single-Node Multi-GPU** | 2–8 GPUs linked via PCIe or NVLink/xGMI | Intra-node all-reduce bandwidth; tensor parallelism (`TP`) sensitivity | Watch `NCCL`/`RCCL` topology and PCIe bottlenecks; `FP8`/`W8A8` shines for high batch sizes. |
| **(c) Multi-Node Cluster** | Multiple GPU hosts over high-speed fabric | Inter-node latency/bandwidth; pipeline parallelism (`PP`) & disaggregated prefill/decode | Full SRE territory: scheduler fairness, partial-node failure recovery, and rolling kernel upgrades dominate toil. |

* **Cold-Start & Autoscaling:** Loading weights takes tens of seconds to minutes (ruling out naive scale-to-zero); autoscale on **KV-cache saturation** and **waiting-queue depth**, not raw CPU%/GPU%.
* **Break-Even Lens:** Steady `24×7` baseline load amortizes fixed GPU CapEx within P95/P99 TTFT/TPOT budgets; high peak-to-average spikes leave reserved fleets idle.

#### Guarding Against the "Engineer's Philosophy" Pitfall

*"Download the weights once, and AI is free"* hides four recurring socio-technical failure modes:

1. **Eval-Dataset Rot:** Golden suites and red-team corpora require recurring domain-expert upkeep or drift from live prompts.
2. **Shadow AI UX Rebound:** Lagging latency or capability pushes staff silently back to external services.
3. **Noisy-Neighbor Contention:** Shared fine-tuning, batch, and serving pools trigger latency spikes and chargeback friction.
4. **Intra-OSS Switching Cost:** Changing open-weight families still incurs tokenizer, prompt, `LoRA` re-training, and re-evaluation costs.

> **Intra-OSS Exit Hygiene:** Retain canonical `BF16`/`FP16` `Safetensors` masters (quantized derivatives are lossy for re-quantization), budget for runtime migration friction (`llama.cpp` ↔ `vLLM` ↔ `SGLang`), and archive datasets checksummed locally where legally permitted.

#### Open-Weight Adoption & Topology Decision Gate

```mermaid
flowchart TD
    Q1{"Checkpoint carries verified<br/>OSI-approved license<br/>(Apache-2.0 / MIT / BSD-3-Clause)?"}
    Q1 -->|"No"| R1["Reject for Pure-OSS Stack<br/>(Select OSI Tier 3 or OSAID-Aligned Tier 4)"]
    Q1 -->|"Yes"| Q1b{"Mandatory full training-data<br/>lineage required by policy?"}
    Q1b -->|"Yes, Tier 3 only"| R1b["Require Tier 4 OSAID 1.0–Aligned<br/>Model or Non-LLM Alternative"]
    Q1b -->|"No / Tier 4 met"| Q2{"Need air-gapped sovereignty,<br/>immutable version pinning,<br/>or high sustained token volume?"}
    Q2 -->|"No"| R2["Re-evaluate Workload Scope<br/>(Avoid Premature GPU Fleet CapEx)"]
    Q2 -->|"Yes"| Q3{"Single-user / edge /<br/>low-concurrency workload?"}
    Q3 -->|"Yes"| R3["Topology 2: Local Single-Node OSS<br/>(llama.cpp / Ollama + GGUF / Safetensors)"]
    Q3 -->|"No"| Q4{"Dedicated GPU budget +<br/>SRE / MLOps on-call capacity?"}
    Q4 -->|"No"| R4["Right-Size Scope to Smaller<br/>Quantized Node or Batch Queue<br/>(Do Not Operate Fragile HA Cluster)"]
    Q4 -->|"Yes"| R5["Topology 3: Self-Hosted Cluster<br/>(vLLM / SGLang + Cosign + OpenTelemetry)"]
```

#### When NOT to Self-Host Open-Weight Models

* **Sporadic, Spiky Workloads:** Low-duty inference leaves reserved GPUs idle and costs more per token than metered capacity.
* **Strict-SLA Scale-to-Zero:** Weight-load cold starts defeat instant elasticity unless warm replicas stay resident.
* **Unbounded Agentic Loops:** Uncapped tool loops multiply prefill cost and saturate shared KV caches.
* **Deterministic Non-LLM Tasks:** Classifiers, SQL, regex, and small encoders beat generative LLMs on latency, determinism, and cost.
* **Unstaffed GPU Operations:** Multi-node HA clusters fail silently without dedicated SRE/MLOps capacity.
* **Unmet Accuracy Ceilings:** When audited OSI checkpoints still fall short after `LoRA` and RAG, weaker models shift error costs onto users.
* **Mandatory Full Data Lineage:** Disqualify Tier 3 weights whenever policy requires verifiable training-corpus provenance.

---

### 5. Practical Adoption & Governance Checklist

> **Minimal Day-1 Starting Path:** Start with the smallest safe footprint—pull **one** verified OSI-licensed checkpoint locally via `Ollama` (`OLLAMA_NO_CLOUD=1`) or `llama.cpp` bound to `127.0.0.1`, run a small task-specific evaluation gate on real prompts, and graduate to a multi-user `vLLM`/`SGLang` cluster *only* when sustained concurrency, sovereignty requirements, and on-call staffing justify it.

- [ ] **Audit License & Regulatory Tier:** Log SPDX, patent grant, companion `mmproj` files, Tier 3/4 status, and EU AI Act exposure (see Section 1 & Section 3.5) — or automate digest, SPDX, Tier 3/4, and EU AI Act checks with the companion [Model Allowlist Gate CLI](../../utils/model-allowlist-gate/README.md).
- [ ] **Enforce Safe Loading & Offline Signing:** Keep `BF16`/`FP16` masters, block pickle/`--trust-remote-code`, sandbox templates, and verify offline `Cosign` / `Ollama` mirrors (Section 3.1).
- [ ] **Harden Network & Admission Control:** Enforce loopback/RBAC proxies, `max_tokens` caps, `429` shedding, bulkheads, and tenant-isolated prefix caches (Section 3.3).
- [ ] **Gate Quantization & Runtime Parity:** Run `lm-evaluation-harness` + domain golden suites against the exact target serving runtime (Sections 2 & 3.2).
- [ ] **Size KV Cache & Redact Telemetry:** Autoscale on KV saturation/queue depth and export GenAI SemConv metrics strictly to a redacted internal collector (Sections 2, 3.5 & 4).
- [ ] **Roll Out Progressively with Atomic Bundles:** Advance offline eval → shadow/dark launch → canary with auto-abort thresholds (schema failure, P99 TTFT/TPOT, preemption, OOM) on pinned bundles (Section 3.4).
- [ ] **Maintain Air-Gapped Day-2 Hygiene:** Scan imports, regression-test CVE/driver patches, rotate keys, refresh evals, and track EOL models (Section 3.6).

---

## Related Articles

- [Local LLM Lifecycle: Mastering Model Management and Updates in Ollama](local-llm-lifecycle-ollama-model-management.md) — covers day-to-day tagging, hash-based pulls, custom `Modelfile` rebuilds, and storage hygiene for local open-weight models.
- [Estimating GPU for AI Requirements: VRAM Formulas, Quantization, and Hardware Selection](estimating-gpu-for-ai-requirements.md) — breaks down the weight, precision, and KV-cache memory math required to size self-hosted inference and fine-tuning hardware.
- [The Day the Observatory Went Dark: A Fable About Vendor Lock-in](../philosophy/vendor-lock-in-fable.md) — explores the companion allegory for escaping closed proprietary SaaS silos through open protocols and community-owned tooling.

## References

1. [Open Source Initiative (OSI) — The Open Source AI Definition (OSAID) v1.0](https://opensource.org/ai/open-source-ai-definition)
2. [Open Source Initiative (OSI) — The Open Source Definition](https://opensource.org/osd)
3. [Hugging Face — Safetensors Specification & Security Model](https://huggingface.co/docs/safetensors/index)
4. [GGML / llama.cpp — GGUF Format Specification](https://github.com/ggml-org/ggml/blob/master/docs/gguf.md)
5. [Kwon et al. — Efficient Memory Management for Large Language Model Serving with PagedAttention (vLLM, SOSP 2023)](https://arxiv.org/abs/2309.06180)
6. [Zheng et al. — SGLang: Efficient Execution of Structured Language Model Programs (RadixAttention, NeurIPS 2024)](https://arxiv.org/abs/2312.07104)
7. [Hu et al. — LoRA: Low-Rank Adaptation of Large Language Models (ICLR 2022)](https://arxiv.org/abs/2106.09685)
8. [Allen Institute for AI (AI2) — OLMo: Accelerating the Science of Language Models](https://allenai.org/olmo)
9. [Dettmers et al. — QLoRA: Efficient Finetuning of Quantized LLMs (NeurIPS 2023)](https://arxiv.org/abs/2305.14314)
10. [Sigstore Cosign — Offline Verification & Trusted Root Documentation](https://docs.sigstore.dev/)
11. [EleutherAI — lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness)
12. [OpenTelemetry — Generative AI Semantic Conventions](https://github.com/open-telemetry/semantic-conventions-genai)
13. [NVD — CVE-2024-34359 (`llama-cpp-python` Unsandboxed Jinja2 SSTI)](https://nvd.nist.gov/vuln/detail/CVE-2024-34359)
14. [NVD — CVE-2026-5760 (`SGLang` Unsandboxed Jinja2 SSTI)](https://nvd.nist.gov/vuln/detail/CVE-2026-5760)
15. [European Commission — Guidelines on the Scope of Obligations for General-Purpose AI Models (EU AI Act, Article 53(2))](https://digital-strategy.ec.europa.eu/en/policies/guidelines-general-purpose-ai)

## Changelog

- **Dec 31, 2026:** Linked the pure-OSS companion [Model Allowlist Gate CLI](../../utils/model-allowlist-gate/README.md) in Section 5 for automated digest, SPDX, Tier 3/4, and EU AI Act Art. 53(2) checks.
- **Dec 30, 2026:** Completed Rubric v2.0 multi-role review (Reader Mode, Subject Expert, Technical Architect & Security, OSS Licensing Auditor); applied improvements ([Review Report](../../reviews/ai/open-weight-models-review.md)).
- **Dec 30, 2026:** Initial publication.
