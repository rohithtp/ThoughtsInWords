# Expert & Architecture Review Reports

Welcome to the verification and continuous-improvement log for **ThoughtsInWords** ([Root Overview](../README.md) | [Full Article Index](../articles/README.md)).

Every report in `reviews/<category>/<slug>-review.md` documents a structured multi-persona audit executed via the [Review and Verify Article Skill](../.agent/skills/review_article/SKILL.md).

## Multi-Persona Review Architecture

New audits follow **[Rubric v2.0](../.agent/skills/review_article/references/rubric-and-repo-alignment.md)** (`12` `v2` reports on disk, backward-compatible with `27` legacy `v1` reports):

* **Stage 0 Deterministic Compliance Gate:** Binary `PASS / FAIL` check enforcing Invariant 2 naming/paths, Invariant 3 immutable metadata and bottom section ordering, Check 12 Liquid safety, Check 13 `trails.json` topology signals, and Invariant 1 `Scope & Licensing Note` applicability.
* **4 Canonical Archetypes & 9 Specialist Roles (`<= 4` Stage 1 Personas per Run):** Articles are routed into `systems-tooling`, `reflective-philosophical`, `practical-field-guide`, or `comparative-licensing`, selecting up to 4 independent read-only lenses from `Reader Mode`, `Subject Expert`, `Technical Architect & Security`, `OSS Licensing Auditor`, `Garden Cartographer`, `Human-Systems Reviewer`, `Devil's Advocate`, and `Evidence & Freshness Verifier` (with the 9th role serving post-remediation below).
* **Stage 3.5 Voice & Anti-Bloat Subtractor:** Audits the Before/After diff to catch checklist padding, repeated examples, and tone drift while protecting opt-in Reader Mode editorial illustrations and fable sections.
* **Legacy `v1` Reports (27 Reports):** Historical audits evaluated `Reader Mode`, `Subject Expert`, and `Technical Architect & Repo Concept Steward` across 12 fixed parameters (4 per persona) and remain valid via dual-format **Check 7**.

## `0–10` Before & After Scoring Scale

All active parameters are scored on a `0.0–10.0` scale **Before** applying recommendations and re-verified **After** remediation. Under **Rubric v2.0**, `compute_scorecard()` enforces **5 deterministic anti-inflation clamps** (deferred parameter hold, compliance-gate cap `<= 6.9`, subtractor bloat cap `<= 8.5`, adversarial resilience cap `<= 8.5`, and offline citation cap `<= 9.0` on Param `30`).

| Score Band | Tier | Recalibrated Meaning (`v2.0`) |
| :--- | :--- | :--- |
| **9.0 – 10.0** | **Evergreen / Exemplary** | Earned, never automatic: `Compliance Gate: PASS`, `0` unresolved `Critical`/`High` recs, `bloat_flag == false`, adversarial steelmanning survived, and original synthesis beyond textbook coverage. |
| **7.5 – 8.9** | **Strong / Production-Ready** | Expected landing zone for solid remediated articles—clear, accurate, well-linked, and genre-appropriate with only minor residual trade-off or offline-verification gaps. |
| **5.5 – 7.4** | **Seedling / Developing** | Core thesis visible, but lacks adversarial rigor, operational or lived-domain nuance, primary evidence grounding, or garden interconnectivity. |
| **0.0 – 5.4** | **Draft / Needs Rework** | Superficial, technically inaccurate, triggers Invariant 1 licensing violations, exhibits severe boilerplate/bloat, or misaligns with repository philosophy. |

---

## Review Reports Index

| Article | Category | Review Report | Before Score | After Score | Delta | Date |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| [Open-Source Agentic SDK Architecture: Bounded Tool Loops, Approval Gates, and Typed Streams](../articles/ai/open-source-agentic-sdk-architecture.md) | `ai` | [Review Report](ai/open-source-agentic-sdk-architecture-review.md) | `7.0` | `8.8` | `+1.8` | Dec 31, 2026 |
| [Shadow AI: The Hidden Risk Inside Your Organization](../articles/ai/shadow-ai.md) | `ai` | [Review Report](ai/shadow-ai-review.md) | `7.4` | `9.1` | `+1.7` | Dec 31, 2026 |
| [Local LLM Lifecycle: Mastering Model Management and Updates in Ollama](../articles/ai/local-llm-lifecycle-ollama-model-management.md) | `ai` | [Review Report](ai/local-llm-lifecycle-ollama-model-management-review.md) | `4.7` | `8.6` | `+3.9` | Dec 30, 2026 |
| [Open-Weight Models: Architecture, Licensing Boundaries, and Self-Hosted Sovereignty](../articles/ai/open-weight-models.md) | `ai` | [Review Report](ai/open-weight-models-review.md) | `7.4` | `8.9` | `+1.5` | Dec 30, 2026 |
| [Glowmads, Wellness Retreats, and Restorative Travel: A Practical Slow-Travel Field Guide](../articles/travel/glowmads-and-wellness-retreats.md) | `travel` | [Review Report](travel/glowmads-and-wellness-retreats-review.md) | `2.5` | `8.8` | `+6.3` | Dec 21, 2026 |
| [Platform Architecture — Part 1: CRUD and Data at Rest](../articles/devops/platform-architecture-crud-data-at-rest.md) | `devops` | [Review Report](devops/platform-architecture-crud-data-at-rest-review.md) | `6.6` | `8.5` | `+1.9` | Dec 20, 2026 |
| [Platform Architecture — Part 3: Workflow of Workflows and Meta-Orchestration](../articles/devops/platform-architecture-workflow-of-workflows-meta-orchestration.md) | `devops` | [Review Report](devops/platform-architecture-workflow-of-workflows-meta-orchestration-review.md) | `6.4` | `8.6` | `+2.2` | Dec 20, 2026 |
| [Platform Architecture — Part 2: Workflows and Data in Motion](../articles/devops/platform-architecture-workflows-data-in-motion.md) | `devops` | [Review Report](devops/platform-architecture-workflows-data-in-motion-review.md) | `6.4` | `8.6` | `+2.2` | Dec 20, 2026 |
| [Open-Source Autonomous Kubernetes Remediation: Local Inference, Incident Memory, and GitOps Guardrails](../articles/devops/open-source-autonomous-kubernetes-remediation.md) | `devops` | [Review Report](devops/open-source-autonomous-kubernetes-remediation-review.md) | `7.4` | `8.9` | `+1.5` | Dec 19, 2026 |
| [Energy Resolving into Stillness: State Transitions Within a Single Consciousness](../articles/philosophy/energy-resolving-into-stillness.md) | `philosophy` | [Review Report](philosophy/energy-resolving-into-stillness-review.md) | `4.7` | `8.7` | `+4.0` | Dec 19, 2026 |
| [The Split Inside the Human Mind](../articles/philosophy/the-split-inside-the-human-mind.md) | `philosophy` | [Review Report](philosophy/the-split-inside-the-human-mind-review.md) | `5.7` | `8.8` | `+3.1` | Dec 19, 2026 |
| [Postmortem: An Emotional Retrospective](../articles/philosophy/postmortem-emotional-retrospective.md) | `philosophy` | [Review Report](philosophy/postmortem-emotional-retrospective-review.md) | `4.7` | `8.8` | `+4.1` | Dec 18, 2026 |
| [Critical Thinking: Navigating Emotional Multitudes](../articles/philosophy/critical-thinking-emotional-multitudes.md) | `philosophy` | [Review Report](philosophy/critical-thinking-emotional-multitudes-review.md) | `5.2` | `8.7` | `+3.5` | Dec 17, 2026 |
| [Critical Thinking: Managing Emotions for Objective Results](../articles/philosophy/critical-thinking-managing-emotions.md) | `philosophy` | [Review Report](philosophy/critical-thinking-managing-emotions-review.md) | `5.1` | `8.9` | `+3.8` | Dec 16, 2026 |
| [Software Update Expectations and Drift: Why Products Oscillate Between Seamless Updates and High-Friction Downloads](../articles/design/software-update-expectations-and-download-friction-drift.md) | `design` | [Review Report](design/software-update-expectations-and-download-friction-drift-review.md) | `7.8` | `9.3` | `+1.5` | Dec 16, 2026 |
| [Adding Search to Your Static Site: Open Source & Free Libraries](../articles/frontend/static-site-search-open-source.md) | `frontend` | [Review Report](frontend/static-site-search-open-source-review.md) | `7.2` | `9.2` | `+2.0` | Dec 14, 2026 |
| [Pure Open-Source Lightweight Text Editors: Buffer Architecture, Encoding Fidelity, and Modern Alternatives](../articles/tools/notepad-progression-and-alternatives.md) | `tools` | [Review Report](tools/notepad-progression-and-alternatives-review.md) | `8.5` | `9.4` | `+0.9` | Dec 14, 2026 |
| [From Source to Sandbox: Decoupling the Modern Open-Source Code Editor](../articles/tools/decoupling-modern-code-editor.md) | `tools` | [Review Report](tools/decoupling-modern-code-editor-review.md) | `2.8` | `9.4` | `+6.6` | Dec 13, 2026 |
| [The Day the Observatory Went Dark: A Fable About Vendor Lock-in](../articles/philosophy/vendor-lock-in-fable.md) | `philosophy` | [Review Report](philosophy/vendor-lock-in-fable-review.md) | `2.7` | `9.4` | `+6.7` | Dec 13, 2026 |
| [File Over App: A Manifesto for Digital Longevity](../articles/philosophy/file-over-app-manifesto.md) | `philosophy` | [Review Report](philosophy/file-over-app-manifesto-review.md) | `5.1` | `9.2` | `+4.1` | Dec 13, 2026 |
| [Human in the Loop (HITL) AI](../articles/ai/human-in-the-loop.md) | `ai` | [Review Report](ai/human-in-the-loop-review.md) | `3.0` | `9.3` | `+6.3` | Dec 12, 2026 |
| [Deterministic Control Planes for Local-First Knowledge Gardens](../articles/ai/deterministic-control-planes-knowledge-gardens.md) | `ai` | [Review Report](ai/deterministic-control-planes-knowledge-gardens-review.md) | `8.8` | `9.4` | `+0.6` | Dec 12, 2026 |
| [Open-Source Alternatives to Taskade: Local-First Outliners, Self-Hosted Kanban, and Local AI Workspaces](../articles/tools/taskade-open-source-alternatives.md) | `tools` | [Review Report](tools/taskade-open-source-alternatives-review.md) | `1.7` | `9.3` | `+7.6` | Dec 9, 2026 |
| [Open-Source Agentic Design-to-Code Workflows: Penpot, MCP, and Local Coding Agents](../articles/ai/open-source-agentic-design-to-code-workflows.md) | `ai` | [Review Report](ai/open-source-agentic-design-to-code-workflows-review.md) | `8.1` | `9.5` | `+1.4` | Dec 6, 2026 |
| [Open-Source Markdown Authoring and Portable Document Publishing Workflows](../articles/tools/markdown-editors-for-scribd-upload.md) | `tools` | [Review Report](tools/markdown-editors-for-scribd-upload-review.md) | `8.2` | `9.3` | `+1.1` | Dec 7, 2026 |
| [Understanding Indian Railways Waitlist Confirmation: Quota Mechanics, Prediction Models, and Practical Booking Strategies](../articles/travel/irctc-prediction-apps-2026.md) | `travel` | [Review Report](travel/irctc-prediction-apps-2026-review.md) | `2.0` | `9.4` | `+7.4` | Dec 6, 2026 |
| [Singapore Tourist and Business Visa Guide for Indian Citizens: Process Architecture, Documentation, and Entry Requirements](../articles/travel/singapore-tourist-business-visa-guide-for-indian-citizens-2026.md) | `travel` | [Review Report](travel/singapore-tourist-business-visa-guide-for-indian-citizens-2026-review.md) | `1.8` | `9.4` | `+7.6` | Dec 6, 2026 |
| [Wake Up Naturally Without Alarms](../articles/philosophy/wake-up-naturally.md) | `philosophy` | [Review Report](philosophy/wake-up-naturally-review.md) | `3.9` | `9.0` | `+5.1` | Dec 5, 2026 |
| [Why We Migrated to Dual-Asset Licensing (CC BY 4.0 + MIT): Evaluating License Models for Digital Gardens and Hybrid Repositories](../articles/licensing/dual-asset-licensing-digital-gardens-cc-by-mit.md) | `licensing` | [Review Report](licensing/dual-asset-licensing-digital-gardens-cc-by-mit-review.md) | `8.5` | `9.5` | `+1.0` | Dec 3, 2026 |
| [The Unlicense vs. Creative Commons Zero (CC0 1.0): Choosing a Public-Domain Dedication for Code, Data, and Creative Works](../articles/licensing/unlicense-vs-cc0-comparison.md) | `licensing` | [Review Report](licensing/unlicense-vs-cc0-comparison-review.md) | `2.7` | `9.2` | `+6.5` | Dec 3, 2026 |
| [Open-Source Ephemeral Compute Sandboxes: MicroVMs, Isolation Boundaries, and Control Planes](../articles/cloud-native/open-source-ephemeral-compute-sandboxes.md) | `cloud-native` | [Review Report](cloud-native/open-source-ephemeral-compute-sandboxes-review.md) | `7.8` | `9.3` | `+1.5` | Dec 3, 2026 |
| [Data Isolation Strategies: Designing Multi-Tenant and Multi-Stage Boundaries](../articles/cloud-native/data-isolation-multi-tenant-multi-stage.md) | `cloud-native` | [Review Report](cloud-native/data-isolation-multi-tenant-multi-stage-review.md) | `5.5` | `9.1` | `+3.6` | Dec 3, 2026 |
| [The Three-Layer Cash Safety Net: Currency-Agnostic Architecture for Surviving an Emergency Cash Crunch](../articles/philosophy/three-layer-cash-safety-net-emergency-cash-crunch.md) | `philosophy` | [Review Report](philosophy/three-layer-cash-safety-net-emergency-cash-crunch-review.md) | `7.2` | `9.2` | `+2.0` | Dec 2, 2026 |
| [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](../articles/design/local-first-zero-backend-utility-design.md) | `design` | [Review Report](design/local-first-zero-backend-utility-design-review.md) | `7.8` | `9.5` | `+1.7` | Nov 29, 2026 |
| [East-West API Gateways and Hexagonal Architecture: Decoupling Mock-to-Live Traffic Graduation](../articles/devops/east-west-api-gateway-hexagonal-architecture-mock-to-live.md) | `devops` | [Review Report](devops/east-west-api-gateway-hexagonal-architecture-mock-to-live-review.md) | `7.6` | `9.4` | `+1.8` | Nov 28, 2026 |
| [Architecting High-Throughput API Gateways for Device Certification and Innovation Sandboxes](../articles/devops/high-throughput-api-gateways-device-certification-sandboxes.md) | `devops` | [Review Report](devops/high-throughput-api-gateways-device-certification-sandboxes-review.md) | `6.6` | `9.1` | `+2.5` | Nov 26, 2026 |
| [Java Evolution (JDK 1.0 to Java 27): Version Milestones, LTS Support, and Modern JVM Architecture](../articles/tools/java-evolution-versions-and-lts-timeline.md) | `tools` | [Review Report](tools/java-evolution-versions-and-lts-timeline-review.md) | `7.1` | `9.2` | `+2.1` | Nov 24, 2026 |
| [Why I Chose WezTerm over Alacritty and Kitty](../articles/tools/wezterm-choice.md) | `tools` | [Review Report](tools/wezterm-choice-review.md) | `2.8` | `8.9` | `+6.1` | Nov 24, 2026 |
| [Go 1.26: Key Changes and Features](../articles/tools/go-1-26-changes.md) | `tools` | [Review Report](tools/go-1-26-changes-review.md) | `5.5` | `9.2` | `+3.7` | Nov 23, 2026 |
| [CORS, CORB, and ORB: How Modern Browsers Enforce Cross-Origin Isolation](../articles/frontend/cors-corb-and-orb-browser-isolation.md) | `frontend` | [Review Report](frontend/cors-corb-and-orb-browser-isolation-review.md) | `8.0` | `9.2` | `+1.2` | Nov 22, 2026 |
| [Design-First Partner APIs: Treating Your OpenAPI Specification as an Independent Product](../articles/devops/design-first-partner-api-openapi-architecture.md) | `devops` | [Review Report](devops/design-first-partner-api-openapi-architecture-review.md) | `7.2` | `9.2` | `+2.0` | Nov 26, 2026 |
