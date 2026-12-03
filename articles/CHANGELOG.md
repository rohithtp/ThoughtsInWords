# Garden Activity Log & Changelog

This log permanently records additions, substantive updates, simplifications, and `[NEW]` / `[UPDATED]` index rotations across the **ThoughtsInWords** digital garden. While the root [README.md](../README.md) highlights only the most recent active cohorts, this changelog preserves the full revision trail over time.

## How the Revision Trail Works

1. **Article-Level Trail:** Every article preserves its immutable creation `**Date:**`. When revised, it sets/updates `**Last Updated:** Month Day, Year` in the header and appends a summary bullet to its in-article `## Changelog` section.
2. **Index Badges (`[NEW]` & `[UPDATED]`):** Newly published articles appear under **Recent Additions** (7-day Hybrid Window, min 3 / max 5). Substantively updated articles appear under **Recently Updated** (max 5) with an `[UPDATED]` badge.
3. **Permanent Archive:** Every creation, update, simplification, and badge rotation is recorded chronologically below so historical context is never lost.

---

## December 2026



### December 3, 2026
* **Reviewed & Updated:** [Data Isolation Strategies: Keeping Multi-Tenant and Multi-Stage Data in a Data Silo](cloud-native/data-isolation-multi-tenant-multi-stage.md) — Completed multi-persona review (Reader, SME, Technical Architect); replaced all non-OSI/proprietary tools with pure open-source equivalents, added the mandatory Scope & Licensing Note, hardened PostgreSQL RLS and PgBouncer transaction-pooling mechanics, added NFR/blast-radius trade-off matrix, 'When NOT to Use' guidance, non-relational stateful isolation surfaces, authenticated context propagation, envelope encryption/ALE trade-offs, anonymization failure modes, socio-technical break-glass reality check, zero-downtime tier graduation, crypto-shredding, continuous CI verification, Mermaid diagrams, authoritative references, and full Invariant 3 lifecycle headers/sections ([Review Report](../reviews/cloud-native/data-isolation-multi-tenant-multi-stage-review.md)).
### December 2, 2026
* **Reviewed & Updated:** [The Three-Layer Cash Safety Net: Currency-Agnostic Architecture for Surviving an Emergency Cash Crunch](philosophy/three-layer-cash-safety-net-emergency-cash-crunch.md) — Completed multi-persona review (Reader, SME, Technical Architect); applied all 19 prioritized recommendations covering Key Points, Notation Key & `k = 4` plug-in, corrected lump-sum vs. recurring runway math (Core Protected vs. Total Exhaustion), monthlyized sinking funds & deductible floors, Pool/Bridge/Silo NFR trade-off matrix, 2026 instant-payment rail friction & IADI deposit safety, high-APR debt/freelancer/high-inflation/S ≤ 0 adaptations, household/relational balance, cross-category Digital Garden link, and 9 primary references ([Review Report](../reviews/philosophy/three-layer-cash-safety-net-emergency-cash-crunch-review.md)). *(Retains active `[NEW]` badge.)*
* **Added:** [The Three-Layer Cash Safety Net: Currency-Agnostic Architecture for Surviving an Emergency Cash Crunch](philosophy/three-layer-cash-safety-net-emergency-cash-crunch.md) — Three-layer liquidity safety net architecture (Cashflow Buffer, Friction Buffer, Core Emergency Fund), currency-agnostic sizing formulas, normalized 1,000-unit worked examples, and a four-phase emergency cash crunch drawdown and replenishment playbook.
* **Updated:** [Navigating Layoff: A Strategic Guide](philosophy/navigating-layoff-strategic-guide.md) — Added `## Related Articles` cross-links to the three-layer cash safety net guide, mid-career pivot guide, and emotional critical-thinking framework, plus revision tracking.
* **Rotated (`[NEW]`):** [Java Evolution (JDK 1.0 to Java 27): Version Milestones, LTS Support, and Modern JVM Architecture](tools/java-evolution-versions-and-lts-timeline.md) rotated out of the 5-article `Recent Additions` cap.
## November 2026







### November 29, 2026
* **Reviewed & Updated:** [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](design/local-first-zero-backend-utility-design.md) — Completed multi-persona review (Reader, SME, Technical Architect); applied all 21 prioritized recommendations covering dual document/Service Worker CSP headers, bounded decompression-bomb defense & DOMPurify/Trusted Types XSS mitigation, shared-origin blast radius, IndexedDB lifecycle/quota accuracy, Focus Timer/Habit Tracker/Scratchpad edge cases, SW rollout lifecycle, portable JSON backup envelope, pure-OSS CRDT graduation path, balanced socio-technical trade-offs, and cross-category Digital Garden links ([Review Report](../reviews/design/local-first-zero-backend-utility-design-review.md)). *(Retains active `[NEW]` badge.)*
* **Added:** [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](design/local-first-zero-backend-utility-design.md) — Three-tier browser persistence architecture (URL fragments, localStorage, IndexedDB), reference blueprints for timers, habit trackers, and Markdown scratchpads, offline Service Workers, multi-tab coordination, and CSP-enforced zero telemetry.
* **Updated:** [File Over App: A Manifesto for Digital Longevity](philosophy/file-over-app-manifesto.md) — Added `## Related Articles` cross-links to the Local-First & Zero-Backend Utility Design guide and Vendor Lock-in fable, plus revision tracking.
* **Rotated (`[NEW]`):** [CORS, CORB, and ORB: How Modern Browsers Enforce Cross-Origin Isolation](frontend/cors-corb-and-orb-browser-isolation.md) rotated out of the 5-article `Recent Additions` cap.
* **Added:** [Calm Technology and Ambient Progress Indicators: Designing Glanceable Time Perception](design/calm-technology-ambient-progress-indicators.md) — Explored glanceable time perception, Calm Technology peripheral visual cues (glass gradients, breathing borders, horizon hairlines), GPU-composited open web standards, WCAG/ARIA motion safety, and trade-offs vs. chronometric precision.
### November 28, 2026
* **Reviewed & Updated:** [East-West API Gateways and Hexagonal Architecture: Decoupling Mock-to-Live Traffic Graduation](devops/east-west-api-gateway-hexagonal-architecture-mock-to-live.md) — Completed multi-persona review (Reader, SME, Technical Architect); applied all 21 prioritized recommendations covering centralized Gateway vs. GAMMA mesh disambiguation, hardened GatewayPaymentAdapter, cohort-pinned Stage 2 & sampled Stage 1 RequestMirror manifests, gRPC/HTTP2 and shadow production mechanics, latency calibration, Risk->Control->Tooling guardrails, stage promotion checklist, FinOps/socio-technical trade-offs, brownfield migration path, and cross-category Digital Garden links ([Review Report](../reviews/devops/east-west-api-gateway-hexagonal-architecture-mock-to-live-review.md)). *(Retains active `[NEW]` badge.)*
* **Added:** [East-West API Gateways and Hexagonal Architecture: Decoupling Mock-to-Live Traffic Graduation](devops/east-west-api-gateway-hexagonal-architecture-mock-to-live.md) — Hexagonal outbound ports/adapters paired with pure open-source East-West API Gateways (Envoy Proxy, Apache APISIX, Kubernetes Gateway API), contract-driven mocking (Microcks, Prism), 4-stage mock-to-live traffic graduation, and operational guardrails.
* **Updated:** [Architecting High-Throughput API Gateways for Device Certification and Innovation Sandboxes](devops/high-throughput-api-gateways-device-certification-sandboxes.md) — Added reciprocal cross-link to the East-West API Gateways and Hexagonal Architecture guide.
### November 26, 2026
* **Reviewed & Updated:** [Design-First Partner APIs: Treating Your OpenAPI Specification as an Independent Product](devops/design-first-partner-api-openapi-architecture.md) — Completed multi-persona review (Reader, SME, Technical Architect); removed open-core tools (Bruno, WireMock, GitLab CI) for pure-OSS equivalents, fixed offline Cosign v2 verification and Pagefind SPA indexing/CSP, clarified bundled vs. dereferenced OpenAPI 3.1.1 artifacts, added Built On Envoy edge blast-radius guardrails, RFC 9745/8594 deprecation telemetry, NFR Trade-Off Matrix, and phased adoption checklist ([Review Report](../reviews/devops/design-first-partner-api-openapi-architecture-review.md)).
* **Reviewed & Updated:** [Architecting High-Throughput API Gateways for Device Certification and Innovation Sandboxes](devops/high-throughput-api-gateways-device-certification-sandboxes.md) — Completed multi-persona review (Reader, SME, Technical Architect); resolved zero-copy vs. L7 inspection with Claim-Check object storage, clarified gRPC HTTP/2 vs. Cilium eBPF layering and UDS vs. remote pools, hardened edge authN/quota/PKI/async failure modes, added pure-OSS NFR comparison matrices, When-NOT-to-Use/3-stage rollout/socio-technical section, Mermaid diagrams, readiness checklist, and primary RFC/CNCF references ([Review Report](../reviews/devops/high-throughput-api-gateways-device-certification-sandboxes-review.md)). *(Retains active `[NEW]` badge.)*
* **Added:** [Architecting High-Throughput API Gateways for Device Certification and Innovation Sandboxes](devops/high-throughput-api-gateways-device-certification-sandboxes.md) — North-south vs. east-west traffic boundaries, tenant/sandbox tiering, cryptographic offloading, API-level decoupling buffers, zero-trust east-west meshes, and implementation guardrails on pure open-source stacks.
* **Updated:** [Design-First Partner APIs: Treating Your OpenAPI Specification as an Independent Product](devops/design-first-partner-api-openapi-architecture.md) — Added reciprocal cross-link to the High-Throughput API Gateways for Device Certification and Innovation Sandboxes architecture guide.
* **Rotated (`[NEW]`):** [Energy Resolving into Stillness: State Transitions Within a Single Consciousness](philosophy/energy-resolving-into-stillness.md) rotated out of the 5-article `Recent Additions` cap.
### November 24, 2026
* **Reviewed & Updated:** [Java Evolution (JDK 1.0 to Java 27): Version Milestones, LTS Support, and Modern JVM Architecture](tools/java-evolution-versions-and-lts-timeline.md) — Completed multi-persona review (Reader, SME, Technical Architect); re-anchored LTS support horizons strictly to pure open-source Eclipse Temurin / OpenJDK Updates timelines with a security blast-radius warning, added Java 6 and Java 22–24 runtime milestones, corrected technical precision across Generational ZGC, JEP 491 unpinning, JEP 512/511 example, JEP 534 benchmarks, and JEP 536 naming, added an architectural trade-offs and GC NFR section, expanded upgrade diagnostics/decision visuals/socio-technical context, and added primary-source JEP and RFC references ([Review Report](../reviews/tools/java-evolution-versions-and-lts-timeline-review.md)). *(Retains active `[NEW]` badge.)*
* **Added:** [Java Evolution (JDK 1.0 to Java 27): Version Milestones, LTS Support, and Modern JVM Architecture](tools/java-evolution-versions-and-lts-timeline.md) — Three-decade evolution of OpenJDK from JDK 1.0 to Java 27 covering release milestones, 6-month vs. LTS support horizons, Virtual Threads, Scoped Values, Compact Object Headers, HTTP/3, AOT object caching, post-quantum TLS 1.3, and upgrade strategy.
* **Rotated (`[NEW]`):** [Local LLM Lifecycle: Mastering Model Management and Updates in Ollama](ai/local-llm-lifecycle-ollama-model-management.md) rotated out of the 5-article `Recent Additions` cap.
* **Rotated (`[NEW]`):** [Design-First Partner APIs: Treating Your OpenAPI Specification as an Independent Product](devops/design-first-partner-api-openapi-architecture.md) rotated out of the 5-article `Recent Additions` cap.
* **Rotated (`[NEW]`):** [The Quick-Commerce Architecture Divide: When Physical Delivery Outpaces Eventual Consistency](distributed-systems/quick-commerce-eventual-consistency-architecture-gap.md) rotated out of the 5-article `Recent Additions` cap.
* **Reviewed & Updated:** [Why I Chose WezTerm over Alacritty and Kitty](tools/wezterm-choice.md) — Completed multi-persona review (Reader, SME, Technical Architect); added Invariant 1 Scope & Licensing Note and OSI license accuracy, corrected Alacritty/Kitty/GPU technical claims, added multiplexing failure-domain architecture with Mermaid diagram, NFR comparison tables, protocols/security boundaries, 2026 nightly packaging and starter ~/.wezterm.lua, anti-use-cases, human constraints, decision checklist, Related Articles, References, and Changelog ([Review Report](../reviews/tools/wezterm-choice-review.md)).
### November 23, 2026
* **Reviewed & Updated:** [Go 1.26: Key Changes and Features](tools/go-1-26-changes.md) — Completed multi-persona review; expanded new(expr) escape analysis, Green Tea GC locality pipeline, RFC 9180 / FIPS 203 cryptography, architectural trade-offs, and upgrade checklist ([Review Report](../reviews/tools/go-1-26-changes-review.md)).
### November 22, 2026
* **Reviewed & Updated:** [CORS, CORB, and ORB: How Modern Browsers Enforce Cross-Origin Isolation](frontend/cors-corb-and-orb-browser-isolation.md) — Added credentialed CORS/Vary: Origin rules, ORB 206/nosniff edge cases, CORP/COOP/COEP & Site Isolation, DevTools triage matrix, NGINX Open Source headers, and architectural trade-offs ([Review Report](../reviews/frontend/cors-corb-and-orb-browser-isolation-review.md)). *(Retains active `[NEW]` badge.)*
* **Simplified:** [CORS, CORB, and ORB: How Modern Browsers Enforce Cross-Origin Isolation](frontend/cors-corb-and-orb-browser-isolation.md) — Simplified structure and readability while preserving all references.
* **Added:** [CORS, CORB, and ORB: How Modern Browsers Enforce Cross-Origin Isolation](frontend/cors-corb-and-orb-browser-isolation.md) — how the Same-Origin Policy (SOP), CORS, CORB, and Opaque Response Blocking (ORB) defend against unauthorized cross-origin reads and Spectre side-channel memory leaks across the browser stack.
* **Rotated (`[NEW]`):** [The Split Inside the Human Mind](philosophy/the-split-inside-the-human-mind.md) rotated out of the 5-article `Recent Additions` cap.
### November 18, 2026
* **Added:** [Energy Resolving into Stillness: State Transitions Within a Single Consciousness](philosophy/energy-resolving-into-stillness.md) — internal mechanics of kinetic force vs. unshakable stillness, the illusion of duality, and transmutation into effortless potency (*Shanta*).
* **Rotated (`[NEW]`):** [The Slow Navigator: Guardrails Against Stalls, Swerves, and Cognitive Sabotage](philosophy/the-slow-navigator-framework.md) rotated out of the 5-article `Recent Additions` cap.

### November 17, 2026
* **Reviewed & Updated:** [Design-First Partner APIs: Treating Your OpenAPI Specification as an Independent Product](devops/design-first-partner-api-openapi-architecture.md) — re-architected all four distribution channels, edge validation, and staging testing onto pure `Apache-2.0`/`MIT`/`BSD-2-Clause` open-source foundations; added airgap provenance (`Syft` + offline `Cosign`), zero-egress portal flags, `0–10` architectural re-evaluation (`8.2` → `9.0`), and cross-links ([Review Report](../reviews/devops/design-first-partner-api-openapi-architecture-review.md)). *(Retains active `[NEW]` badge.)*

### November 16, 2026
* **Added:** [Design-First Partner APIs: Treating Your OpenAPI Specification as an Independent Product](devops/design-first-partner-api-openapi-architecture.md) — decoupled OpenAPI 3.1 repository architecture, automated PR gates, multi-channel partner distribution, and edge/staging contract verification.
* **Updated:** [OpenAPI Specification v3.2.0: Highlights and Changes](devops/openapi-spec-v3-2-0-highlights.md) — added reciprocal cross-links to the Design-First Partner API architecture and API NFR articles, plus `**Last Updated:**` and `## Changelog` revision tracking.
* **Rotated (`[NEW]`):** [The Silent Architecture of Utility Modules: Designing Small Helpers That Don’t Break Large Systems](design/silent-architecture-of-utility-modules.md) rotated out of the 5-article `Recent Additions` cap.
* **Infrastructure:** Introduced two-layer article & repository revision tracking (`**Last Updated:**`, in-article `## Changelog`, `[UPDATED]` badges, `articles/CHANGELOG.md`, `update_article` skill, and `verify_links.sh` Check 6).

### November 15, 2026
* **Added:** [Local LLM Lifecycle: Mastering Model Management and Updates in Ollama](ai/local-llm-lifecycle-ollama-model-management.md)
* **Added:** [The Quick-Commerce Architecture Divide: When Physical Delivery Outpaces Eventual Consistency](distributed-systems/quick-commerce-eventual-consistency-architecture-gap.md)

### November 14, 2026
* **Added:** [The Split Inside the Human Mind](philosophy/the-split-inside-the-human-mind.md)
* **Added:** [The Slow Navigator: Guardrails Against Stalls, Swerves, and Cognitive Sabotage](philosophy/the-slow-navigator-framework.md)

### November 13, 2026
* **Added:** [The Silent Architecture of Utility Modules: Designing Small Helpers That Don’t Break Large Systems](design/silent-architecture-of-utility-modules.md)

### November 12, 2026
* **Added:** [Architectural Risk Assessment: Public Font CDNs in Airgapped Environments](frontend/airgapped-font-cdn-anti-pattern.md)
* **Added:** [From One Machine to Many: The Complete Guide to Learning Docker Compose and Kubernetes](devops/docker-compose-to-kubernetes-guide.md)

### November 11, 2026
* **Added:** [Airgapped Production Font Deployment Guide](frontend/airgapped-production-font-deployment.md)
