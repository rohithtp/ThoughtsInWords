# Article Lifecycle Triage & Supersession Queue

Welcome to the existing-article maintenance & supersession ledger for **ThoughtsInWords** ([Root Overview](../README.md) | [Full Article Index](../articles/README.md) | [Idea Backlog](../ideas/README.md) | [Review Reports](../reviews/README.md) | [Archive Ledger](../archive/README.md) | [Plan 06 — Lifecycle Triage Plan](../plan/06-article-lifecycle-triage-and-supersession-plan.md) | [Triage Articles Skill](../.agent/skills/triage_articles/SKILL.md)).

> **File-Over-App & Isolation Notice:** [`queue.json`](queue.json) is the canonical source of truth for all existing-article lifecycle triage findings; this dashboard is deterministically rendered from `queue.json` and must never be edited manually. Entries here remain strictly outside `articles/` counts, `[NEW]`/`[UPDATED]` badges, and `articles/CHANGELOG.md`, and no article is retired, rewritten, or deleted without an explicit human `pick`.

---

## Queue Summary (Synced `2026-12-06` | 50 Findings + 69 `## Related Articles` Backfill Targets)

### Status Breakdown

| Lifecycle Status | Count | Meaning |
| :--- | :---: | :--- |
| **Detected (`detected`)** | 0 | Flagged by static pre-scanner, awaiting read-only semantic analysis |
| **Triaged (`triaged`)** | 5 | Scored below critical auto-queue threshold or awaiting review |
| **Queued (`queued`)** | 39 | Verified findings awaiting explicit human `pick` into an execution skill |
| **In Progress (`in_progress`)** | 0 | Explicitly picked and currently executing (`retire` / `review` / `update`) |
| **Resolved (`resolved`)** | 3 | Completed and verified via `reconcile_indexes.py` + `verify_links.sh` |
| **Exempt (`exempt`)** | 3 | Valid false-positive / intentional format locked via `content_sha256` |
| **Deferred (`deferred`)** | 0 | Intentionally parked for a later maintenance wave |

### Disposition Bucket Progress

| Bucket | Total | Resolved | Open | Exempt | Target Execution Skill |
| :--- | :---: | :---: | :---: | :---: | :--- |
| [1. Supersede (Pure-OSS Replacement)](#1-supersede-pure-oss-replacement) | 4 | 0 | 4 | 0 | `retire_article` (`mode="supersede"`) |
| [2. Archive Outright (Retire Without Replacement)](#2-archive-outright-retire-without-replacement) | 0 | 0 | 0 | 0 | `retire_article` (`mode="archive"`) |
| [3. Consolidate / Merge & Supersede](#3-consolidate--merge--supersede) | 3 | 0 | 3 | 0 | `update_article` + `retire_article` |
| [4. Deep Rewrite / Remediation (Keep Slug)](#4-deep-rewrite--remediation-keep-slug) | 23 | 3 | 20 | 0 | `review_article` |
| [5. Batch Metadata & Format Hygiene](#5-batch-metadata--format-hygiene) | 17 | 0 | 17 | 0 | `update_article` / `simplify_article` |
| [Exemption Registry](#exemption-registry) | 3 | 0 | 0 | 3 | — |
| [Batch `## Related Articles` Backfill](#batch-related-articles-backfill-tracker-3--69-complete) | 69 | 3 | 66 | 0 | `update_article` |

---

## 1. Supersede (Pure-OSS Replacement)

Core premise depends on proprietary, SaaS, or closed-source systems; replace with pure open-source equivalents under Invariant 1 & Invariant 5. *(Default skill: `retire_article` (`mode="supersede"`))*

| ID | Article | Category | Words | Urgency | Status | Target Skill | Verified Evidence & Recommended Action |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `TRIAGE-001` | [Antigravity with Stitch: The AI-Powered Development Workflow](../articles/ai/antigravity-with-stitch.md) | `ai` | 329 | `7.5` | `queued` | `retire_article` | Centered on proprietary Google Stitch and Antigravity IDE (Invariant 1 violation, mirroring archived vercel-sandbox.md); 329w same-day pair with 3 inbound links. **Next:** Supersede proprietary Google Stitch + Antigravity IDE pair with a single pure open-source agentic design-to-code architecture guide (retire_article mode='supersede'). |
| `TRIAGE-002` | [How to Connect Google Stitch to Your Workflow: A Step-by-Step Guide](../articles/ai/how-to-connect-google-stitch.md) | `ai` | 745 | `6.9` | `queued` | `retire_article` | Step-by-step guide strictly bound to proprietary Google Stitch, Google Cloud/AI Studio, Figma, and Antigravity IDE (Invariant 1 violation); same-day pair with TRIAGE-001. **Next:** Supersede proprietary Google Stitch + Figma + Antigravity integration tutorial alongside TRIAGE-001 into pure open-source replacement (retire_article mode='supersede'). |
| `TRIAGE-004` | [Replacing the On-Call Engineer: A Guide to Clopus-Watcher](../articles/devops/replacing-on-call-with-clopus-watcher.md) | `devops` | 319 | `6.6` | `queued` | `retire_article` | Centered on proprietary Claude AI / Claude Code (Invariant 1 violation), missing **Date:** and ## Related Articles, 319w, and contains literal LLM chat leaks at lines 3 & 50. **Next:** Supersede Claude-bound Clopus-Watcher summary with a pure open-source autonomous Kubernetes incident-triage architecture (retire_article mode='supersede'). |
| `TRIAGE-003` | [The GPM Anchor: Using Google Password Manager as a Cross-Device Sync Bridge](../articles/tools/google-password-manager-sync-strategy.md) | `tools` | 836 | `5.7` | `queued` | `retire_article` | Core thesis depends on proprietary Google Password Manager, Chrome Sync, and Safari/iCloud Keychain (Invariant 1 violation); also uses non-standard '## Related' heading. **Next:** Supersede proprietary Google Password Manager + Safari/Chrome workflow with a pure-OSS cross-device credential sync architecture (e.g., KeePassXC + Syncthing / Vaultwarden). |

---

## 2. Archive Outright (Retire Without Replacement)

Raw LLM chat pastes, ephemeral year-stamped commercial listicles, or non-evergreen content retired cleanly into `archive/`. *(Default skill: `retire_article` (`mode="archive"`))*

*No items currently in `archive` disposition.*

---

## 3. Consolidate / Merge & Supersede

Same-day redundant guides or overlapping arcs requiring consolidation into a single canonical article (or explicit `exempt` decision). *(Default skill: `update_article` + `retire_article`)*

| ID | Article | Category | Words | Urgency | Status | Target Skill | Verified Evidence & Recommended Action |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `TRIAGE-008` | [Adding Search to a Markdown-Backed GitHub Pages Site: Open Source & Free Libraries](../articles/frontend/github-pages-markdown-search.md) | `frontend` | 688 | `4.7` | `queued` | `update_article + retire_article` | Published same day (July 29, 2026) as static-site-search-open-source.md covering the same OSS search engines (Pagefind, Lunr.js, Fuse.js, Orama). **Next:** Fold Jekyll Liquid / GitHub Actions search recipes into static-site-search-open-source.md via update_article, then supersede this duplicate via retire_article. |
| `TRIAGE-009` | [Adding Search to Your Static Site: Open Source & Free Libraries](../articles/frontend/static-site-search-open-source.md) | `frontend` | 750 | `4.7` | `queued` | `update_article + retire_article` | Same-day companion to github-pages-markdown-search.md (750w); best kept as canonical static-site search guide once merged and audited. **Next:** Designate as canonical consolidation target: absorb Liquid/GitHub Actions patterns from TRIAGE-008, add Scope & Licensing Note, and run review_article. |
| `TRIAGE-010` | [Chasing the Phantom in Information Development](../articles/philosophy/chasing-the-phantom-in-information-development.md) | `philosophy` | 1129 | `3.4` | `queued` | `update_article + retire_article` | Published same day (March 3, 2026) as chasing-different-phantoms-in-information-development.md (1913w); requires explicit keep-as-arc (exempt) vs. consolidate decision. **Next:** Editorial decision: either exempt as an intentional 2-part arc with chasing-different-phantoms (adding ## Related Articles cross-links) or fold into the 1913w taxonomy. |

---

## 4. Deep Rewrite / Remediation (Keep Slug)

Substantive slugs degraded by partial Invariant 1 violations (paid/open-core tiers), LLM chat leaks, broken H1s, or thin `<450w` stubs. *(Default skill: `review_article`)*

| ID | Article | Category | Words | Urgency | Status | Target Skill | Verified Evidence & Recommended Action |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `TRIAGE-005` | [Open-Source Markdown Authoring and Portable Document Publishing Workflows](../articles/tools/markdown-editors-for-scribd-upload.md) | `tools` | 2449 | `6.8` | `resolved` | `review_article` | Editorial override: keep slug and remediate raw LLM paste + proprietary Typora/Scribd workflow into an evergreen pure open-source Markdown authoring & document publishing guide. **Resolved:** [markdown-editors-for-scribd-upload-review.md](../reviews/tools/markdown-editors-for-scribd-upload-review.md) |
| `TRIAGE-006` | [Understanding Indian Railways Waitlist Confirmation: Quota Mechanics, Prediction Models, and Practical Booking Strategies](../articles/travel/irctc-prediction-apps-2026.md) | `travel` | 3032 | `5.9` | `resolved` | `review_article` | Editorial override: keep slug and transform year-stamped 2026 commercial IRCTC app listicle into an evergreen Indian Railways waitlist quota mechanics and official booking strategies guide. **Resolved:** [irctc-prediction-apps-2026-review.md](../reviews/travel/irctc-prediction-apps-2026-review.md) |
| `TRIAGE-011` | [Compare Open source alternauves to taskade](../articles/tools/taskade-open-source-alternatives.md) | `tools` | 508 | `5.5` | `queued` | `review_article` | H1 contains typo 'alternauves', missing **Date:** and ## Related Articles, ends with literal LLM prompt at line 62, and mixes OpenAI/Anytype licensing nuances. **Next:** Deep remediation via review_article: fix H1 typo ('alternauves'), add **Date:** + Scope & Licensing Note, strip line 62 LLM chat leak, and verify pure-OSS alternatives. |
| `TRIAGE-049` | [From Source to Sandbox: Decoupling the Modern Open-Source Code Editor](../articles/tools/decoupling-modern-code-editor.md) | `tools` | 420 | `5.5` | `queued` | `review_article` | Titled around decoupling open-source code editors, yet recommends proprietary GitHub Codespaces alongside Gitpod and Coder, omits the mandatory Scope & Licensing Note, lacks Invariant 3 ## Related Articles and ## Changelog, and is a 420-word outline with zero external references. **Next:** Run review_article to replace GitHub Codespaces/commercial cloud mentions with pure-OSS self-hostable sandbox editors (e.g., Coder, DevPod, Eclipse Che, VSCodium/Neovim RPC), add the mandatory Scope & Licensing Note, deepen LSP/devcontainer architecture with citations, and add ## Related Articles and ## Changelog. |
| `TRIAGE-037` | [Shadow AI: The Hidden Risk Inside Your Organization](../articles/ai/shadow-ai.md) | `ai` | 854 | `5.0` | `queued` | `review_article` | While the core thesis is a valid AI data-governance risk analysis, the 'Enterprise AI Adoption' section explicitly recommends proprietary vendor agreements (Microsoft Copilot, Google Gemini for Workspace, Anthropic Claude for Enterprise) alongside self-hosted open-source models, lacks the mandatory Scope & Licensing Note, and is missing ## Related Articles, ## References, and ## Changelog. **Next:** Run review_article to replace proprietary vendor recommendations with pure open-source self-hosted AI model/gateway governance stacks, add the mandatory Scope & Licensing Note, add ## References, and add Invariant 3 ## Related Articles and ## Changelog. |
| `TRIAGE-019` | [Vercel AI SDK 6 Overview](../articles/ai/vercel-ai-sdk-6.md) | `ai` | 409 | `4.9` | `queued` | `review_article` | 409w thin release-note summary with 0 H2 headings, missing **Date:**, and unverified Invariant 1 adapter examples (note: core Vercel AI SDK is Apache-2.0). **Next:** Deep rewrite via review_article: add **Date:**, H2 architecture sections, Apache-2.0 Scope & Licensing Note, remove proprietary Cohere/Anthropic-centric examples in favor of OSS adapters. |
| `TRIAGE-013` | [Basecoat Alternatives: Framework-Agnostic Component Libraries](../articles/frontend/basecoat-alternatives.md) | `frontend` | 513 | `4.8` | `queued` | `review_article` | Invariant 1 partial violation: praises commercial Basecoat and promotes Preline Pro / Flowbite Pro paid tiers; 513w without Scope & Licensing Note or ## Related Articles. **Next:** Remediate via review_article: remove Preline Pro / Flowbite Pro paid-tier endorsements, retain pure-OSS libraries (DaisyUI, PicoCSS, Radix/Melt), add Scope & Licensing Note. |
| `TRIAGE-012` | [Burp Proxy Alternatives: Open Source and Free Libraries](../articles/tools/burp-proxy-alternatives.md) | `tools` | 597 | `4.7` | `queued` | `review_article` | Invariant 1 partial violation: recommends Caido (closed/freemium premium tiers) alongside pure-OSS proxies; lacks Scope & Licensing Note and ## Related Articles. **Next:** Remediate via review_article: remove paid/freemium Caido section, verify pure-OSS licenses (OWASP ZAP, mitmproxy, Hetty), add Scope & Licensing Note and ## Related Articles. |
| `TRIAGE-018` | [Microsoft Open Sources XAML Studio: Empowering Rapid Prototyping for the WinUI Community](../articles/frontend/xaml-studio-open-source-summary.md) | `frontend` | 371 | `4.6` | `queued` | `review_article` | 371w news summary with malformed '# ## Microsoft Open Sources XAML Studio...' H1, 0 H2s, missing **Date:** and ## Related Articles. **Next:** Remediate via review_article (or evaluate archive): fix malformed '# ##' H1, add **Date:**, verify MIT/.NET Foundation license scope, and deepen beyond release-note summary. |
| `TRIAGE-007` | [Singapore Tourist and Business Visa Guide for Indian Citizens: Process Architecture, Documentation, and Entry Requirements](../articles/travel/singapore-tourist-business-visa-guide-for-indian-citizens-2026.md) | `travel` | 3387 | `4.5` | `resolved` | `review_article` | Editorial override: keep slug and transform raw 264w 2026 chat paste into an evergreen Singapore tourist & business visa architecture guide separating durable ICA process rules from volatile fee/policy parameters. **Resolved:** [singapore-tourist-business-visa-guide-for-indian-citizens-2026-review.md](../reviews/travel/singapore-tourist-business-visa-guide-for-indian-citizens-2026-review.md) |
| `TRIAGE-015` | [Alternatives and Progression of NotePad in Windows Environment and Open Source Alternatives](../articles/tools/notepad-progression-and-alternatives.md) | `tools` | 435 | `4.5` | `queued` | `review_article` | 435w Jan 27, 2026 seedling focused on proprietary Windows Notepad + binary VS Code; lacks Scope & Licensing Note, citations, and ## Related Articles. **Next:** Deep rewrite via review_article: reframe around pure open-source plaintext/code editors (Notepad++, Kate, VSCodium, Neovim), add Scope & Licensing Note and architectural trade-offs. |
| `TRIAGE-042` | [Open-Source React Native Wallets for Verifiable Credentials](../articles/frontend/open-source-react-native-vc-wallets.md) | `frontend` | 1538 | `4.2` | `queued` | `review_article` | Explicitly focuses on open-source VC wallet SDKs (Bifold/Credo TS, Procivis One Core, Sphereon), but flags Procivis 'commercial services' and 'dual-licensed' status without verifying pure-OSS boundaries, lacks the mandatory Scope & Licensing Note, has zero clickable https:// reference URLs, and lacks ## Related Articles and ## Changelog. **Next:** Run review_article to verify Procivis One Core licensing compliance under Invariant 1, add the mandatory Scope & Licensing Note, add clickable GitHub/spec URLs under ## References, and add ## Related Articles (linking expo-dev-builds-for-vc-wallets.md) and ## Changelog. |
| `TRIAGE-014` | [Sarvam AI Models: A Comprehensive Guide to India's Sovereign AI Stack](../articles/ai/sarvam-ai-models-guide.md) | `ai` | 1991 | `4.1` | `queued` | `review_article` | Invariant 1 partial violation: 1991w technical guide mixes self-hostable open-weight models (Sarvam-105B/30B/Translate) with API-only closed Saaras V3, Bulbul V3, and Sarvam Vision. **Next:** Remediate via review_article: scope around open-weight self-hostable models (or explicitly isolate/omit API-only Saaras/Bulbul/Vision), verify OSI/open-weight licensing, add Scope & Licensing Note. |
| `TRIAGE-017` | [Git Worktree Vs Branches](../articles/devops/git-worktree-vs-branches.md) | `devops` | 550 | `4.1` | `queued` | `review_article` | Missing H1 and **Date:**, contains literal LLM chat leak at line 54 ('Would you like me to show you...'), missing ## Related Articles. **Next:** Remediate via review_article: add H1 title and **Date:**, remove line 54 LLM follow-up leak, add Scope & Licensing Note (Git GPL-2.0) and failure-mode/bare-repo trade-offs. |
| `TRIAGE-021` | [Cloud-Native Applications: Architecture, Resilience, and Migration](../articles/cloud-native/cloud-native-applications.md) | `cloud-native` | 408 | `4.1` | `queued` | `review_article` | 408w high-level stub missing **Date:** and ## Related Articles inside the otherwise deeply audited cloud-native category. **Next:** Deep rewrite via review_article: add **Date:**, Scope & Licensing Note, concrete CNCF/pure-OSS architecture patterns, and bidirectional links to cloud-native sibling essays. |
| `TRIAGE-040` | [Airgapped Production Font Deployment Guide](../articles/frontend/airgapped-production-font-deployment.md) | `frontend` | 1513 | `4.1` | `queued` | `review_article` | High-visibility 1513w Reading Trail guide (4 inbound links) includes a commercial NGINX Plus paid-subscription tier link at line 326 and lacks Scope & Licensing Note and ## Changelog; shares light companion overlap with airgapped-font-cdn-anti-pattern.md. **Next:** Remediate via review_article: remove paid NGINX Plus commercial tier endorsement at line 326, add mandatory Scope & Licensing Note, audit Service Worker CSS-vs-WOFF2 MIME interception edge case, and add ## Changelog while preserving companion Reading Trail structure. |
| `TRIAGE-016` | [Atmospheric Water Generation: Defense Against Air Pollution](../articles/environment/awg-pollution-defense-report-2026.md) | `environment` | 142 | `3.8` | `queued` | `review_article` | Shortest active article in repository (142w, 2 H2s, 0 URLs, 0 inbound links, missing **Date:** and ## Related Articles); strengthens thin environment category (2 essays). **Next:** Deep expansion or archive evaluation via review_article: expand 142w outline with primary environmental/engineering citations, add **Date:**, remove ephemeral 2026 slug dependency. |
| `TRIAGE-020` | [htmx - intro](../articles/frontend/htmx-manifesto-summary.md) | `frontend` | 435 | `3.5` | `queued` | `review_article` | 435w summary containing two top-level `#` H1 headings (lines 1 and 4), missing **Date:**, 0 URLs, and missing ## Related Articles. **Next:** Remediate via review_article: remove duplicate '# htmx - intro' H1, add **Date:**, Scope & Licensing Note (BSD-2-Clause), primary citations, and hypermedia architectural trade-offs. |
| `TRIAGE-039` | [OpenFeature API Specification: A Vendor-Agnostic Standard for Feature Flags](../articles/devops/openfeature-api-spec.md) | `devops` | 949 | `3.2` | `queued` | `review_article` | 949w spec guide references proprietary LaunchDarkly and open-core Flagsmith/Unleash at line 39 without Scope & Licensing Note, pure-OSS providers (flagd, GO Feature Flag), failure-mode trade-offs, ## Related Articles, or ## Changelog; linked by 2 audited architecture guides. **Next:** Remediate via review_article: replace LaunchDarkly/Flagsmith/Unleash examples at line 39 with pure-OSS CNCF providers (flagd, GO Feature Flag), add Scope & Licensing Note, evaluation-latency/flag-debt trade-offs, ## Related Articles, and ## Changelog. |
| `TRIAGE-036` | [Human in the Loop (HITL) AI](../articles/ai/human-in-the-loop.md) | `ai` | 372 | `3.1` | `queued` | `review_article` | Conceptual HITL AI overview contains no proprietary or commercial software recommendations (invariant1_oss_severity = 0.0; Scope & Licensing Note is not triggered without tooling coverage), but it is missing the Invariant 3 ## Changelog section and is a 372-word stub with zero external citations or failure-mode depth. **Next:** Run review_article to deepen HITL engineering mechanics, edge cases (e.g., automation bias), and primary citations, and add the missing Invariant 3 ## Changelog section. |
| `TRIAGE-041` | [Migrating our DOM to Zig](../articles/frontend/migrating-dom-to-zig.md) | `frontend` | 384 | `3.0` | `queued` | `review_article` | Covers open-source components (Lightpanda AGPL-3.0, Zig, html5ever, V8) with only a descriptive mention of Claude in the author's retrospective note, but lacks the Scope & Licensing Note, Invariant 3 ## Related Articles and ## Changelog, and is a thin 384-word orphan summary. **Next:** Run review_article to expand architectural analysis of zigdom memory/event layouts, add the Scope & Licensing Note, and add ## Related Articles (connecting to frontend/systems essays) and ## Changelog. |
| `TRIAGE-050` | [Glowmads & Wellness Retreats: The New Era of Travel](../articles/travel/glowmads-and-wellness-retreats.md) | `travel` | 286 | `2.8` | `queued` | `review_article` | 286w marketing-trend blurb citing a generic google.com/search?q=Glowmads URL, now linked by 2 evergreen travel/ guides yet missing ## Related Articles and ## Changelog. **Next:** Deepen via review_article into an evergreen slow-travel and restorative-travel essay (replacing the google.com/search source, adding critical trade-offs, ## Related Articles, and ## Changelog) to match the other 2 evergreen travel/ guides. |
| `TRIAGE-038` | [OpenAPI Specification v3.2.0: Highlights and Changes](../articles/devops/openapi-spec-v3-2-0-highlights.md) | `devops` | 427 | `2.5` | `queued` | `review_article` | Covers an open standard (OpenAPI Specification v3.2.0) with no proprietary tooling (invariant1_oss_severity = 1.0) and already satisfies Invariant 3 header, ## Related Articles, and ## Changelog rules; flagged solely for sub-450w depth (427 words) lacking concrete OpenAPI YAML examples and a dedicated ## References section. **Next:** Run review_article (low urgency) to add concrete OpenAPI v3.2.0 YAML examples (e.g., QUERY method, itemSchema, multipurpose tags) and a dedicated ## References section linking directly to OAS v3.2.0 specification documents. |

---

## 5. Batch Metadata & Format Hygiene

Remaining undated articles (`git log` creation date backfill), ISO dates, YAML frontmatter, and format standardization. *(Default skill: `update_article` / `simplify_article`)*

| ID | Article | Category | Words | Urgency | Status | Target Skill | Verified Evidence & Recommended Action |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `TRIAGE-023` | [Meet Ripple: The TypeScript UI Framework for the AI Era](../articles/frontend/ripple-framework-summary.md) | `frontend` | 283 | `3.0` | `queued` | `update_article` | Uses non-standard ISO date '2026-01-20' and '#tags' metadata line; also a 283w early summary missing ## Related Articles. **Next:** Normalize ISO **Date:** 2026-01-20 to January 20, 2026, strip inline #tags header, and add ## Related Articles (or queue for review_article expansion from 283w). |
| `TRIAGE-026` | [Why Neovim is the Future of Text Editing](../articles/tools/neovim-guide.md) | `tools` | 397 | `3.0` | `triaged` | `update_article` | 397w guide missing **Date:**, external citations, and ## Related Articles (2 inbound links). **Next:** Recover **Date:** from git history, add Scope & Licensing Note (Apache-2.0/Vim), concrete Lua/LSP workflow details, and ## Related Articles. |
| `TRIAGE-022` | [PodPDF: Free & Open Source PDF Generator](../articles/tools/podpdf-usage-guide.md) | `tools` | 548 | `2.8` | `queued` | `update_article` | Only active article using Jekyll YAML frontmatter (lines 1-5) instead of Invariant 3 '**Date:** Month Day, Year' header; missing ## Related Articles. **Next:** Strip YAML frontmatter block, insert **Date:** January 18, 2026 beneath H1, add Scope & Licensing Note and ## Related Articles via update_article. |
| `TRIAGE-024` | [JJ Usage and Git Comparison](../articles/devops/jj-usage-and-git-comparison.md) | `devops` | 708 | `2.8` | `queued` | `update_article` | Uses non-standard ISO date '2026-01-19' and legacy '#tags' line; missing ## Related Articles despite jj being central to ThoughtsInWords. **Next:** Normalize ISO **Date:** 2026-01-19 to January 19, 2026, replace '#tags' line, add Scope & Licensing Note (Apache-2.0 jj) and ## Related Articles. |
| `TRIAGE-025` | [The Purple Renaissance: Design Trends & Aesthetic Evolution (2025–2026)](../articles/design/purple-design-aesthetic-trends-2026.md) | `design` | 515 | `2.7` | `queued` | `update_article` | Missing **Date:** header and ## Related Articles; year-stamped 2026 title (515w). **Next:** Recover original creation **Date:** from git history, add ## Related Articles (connecting to evolution-of-ui-interactions-and-aesthetics.md), and assess year-stamped scope. |
| `TRIAGE-044` | [Mid-Career Pivot: From Old Hand to New Bee](../articles/philosophy/mid-career-pivot.md) | `philosophy` | 246 | `2.7` | `triaged` | `update_article` | Intentional concise Pillar 4 career-transition reflection on Shoshin with zero software tooling recommendations (invariant1_oss_severity = 0.0; Scope & Licensing Note N/A); missing Invariant 3 ## Related Articles and ## Changelog despite having 2 inbound links. **Next:** Run update_article to add Invariant 3 ## Related Articles (including reciprocal link to navigating-layoff-strategic-guide.md) and ## Changelog. |
| `TRIAGE-027` | [Implementing Self-Healing Test Scripts with Mocha and Chai](../articles/testing/self-healing-test-scripts-mocha-chai.md) | `testing` | 502 | `2.5` | `queued` | `update_article` | Missing **Date:**, citations, and ## Related Articles in the thin testing category (2 essays). **Next:** Recover **Date:** from git history, add Scope & Licensing Note (MIT Mocha/Chai), and add ## Related Articles (linking balancing-reuse-vs-functional-steps.md). |
| `TRIAGE-032` | [Kubernetes vClusters: Evolution and Key Changes (2024-2026)](../articles/devops/vclusters-evolution-and-changes.md) | `devops` | 617 | `2.5` | `queued` | `update_article` | 617w guide (1 inbound link) missing **Date:** and ## Related Articles. **Next:** Recover **Date:** from git history, verify Apache-2.0 vCluster framing + Scope & Licensing Note, and add ## Related Articles. |
| `TRIAGE-031` | [Understanding Third‑, Second‑, and First‑Party Providers: A Single‑Page Summary](../articles/devops/third-party-providers.md) | `devops` | 509 | `2.3` | `queued` | `update_article` | 509w reference summary (2 inbound links) missing **Date:** and ## Related Articles. **Next:** Recover **Date:** from git history and add ## Related Articles via update_article. |
| `TRIAGE-046` | [Postmortem: An Emotional Retrospective](../articles/philosophy/postmortem-emotional-retrospective.md) | `philosophy` | 415 | `2.3` | `triaged` | `update_article` | Core Pillar 1 emotional retrospective cited in root README.md with zero software tooling recommendations (invariant1_oss_severity = 0.0; intentional concise prose at 415 words); missing Invariant 3 ## Related Articles and ## Changelog. **Next:** Run update_article to add Invariant 3 ## Related Articles (linking critical-thinking-managing-emotions.md and the-split-inside-the-human-mind.md) and ## Changelog. |
| `TRIAGE-043` | [Job Sidequests vs. Hobbies: The Art of XP Management](../articles/philosophy/job-sidequests-vs-hobbies.md) | `philosophy` | 346 | `2.2` | `triaged` | `update_article` | Intentional concise Pillar 4 personal/career philosophy reflection with zero software tooling recommendations (invariant1_oss_severity = 0.0; Scope & Licensing Note N/A); flagged solely for missing Invariant 3 ## Related Articles and ## Changelog (and using ## Introduction instead of ## Summary). **Next:** Run update_article to add Invariant 3 ## Related Articles (linking navigating-layoff-strategic-guide.md, mid-career-pivot.md, and the-slow-navigator-framework.md) and ## Changelog, and normalize ## Introduction to ## Summary. |
| `TRIAGE-028` | [Balancing Reuse vs. Functional Script Steps: Arguments and Counter-Arguments](../articles/testing/balancing-reuse-vs-functional-steps.md) | `testing` | 823 | `2.1` | `queued` | `update_article` | 823w substantive testing essay missing **Date:** and ## Related Articles. **Next:** Recover **Date:** from git history and add ## Related Articles via update_article. |
| `TRIAGE-029` | [How to debug in Windows when git pull is not picking latest code](../articles/devops/debug-windows-git-pull-issues.md) | `devops` | 785 | `2.1` | `queued` | `update_article` | 785w practical troubleshooting note missing **Date:** and ## Related Articles. **Next:** Recover **Date:** from git history and add ## Related Articles (linking git-worktree-vs-branches.md and jj-usage-and-git-comparison.md). |
| `TRIAGE-033` | [The Hero's Journey in Tech: A Framework for Understanding Product Transformation](../articles/philosophy/heros-journey-tech-quest.md) | `philosophy` | 529 | `2.1` | `queued` | `update_article` | 529w philosophy essay missing **Date:** and ## Related Articles. **Next:** Recover **Date:** from git history and add ## Related Articles via update_article. |
| `TRIAGE-047` | [Random Acts of Kindness](../articles/philosophy/random-acts-of-kindness.md) | `philosophy` | 215 | `2.1` | `triaged` | `update_article` | Brief personal ethics reflection under articles/philosophy/ containing zero software tooling recommendations (invariant1_oss_severity = 0.0; Scope & Licensing Note N/A); missing Invariant 3 ## Related Articles and ## Changelog. **Next:** Run update_article to add Invariant 3 ## Related Articles and ## Changelog (and optionally enrich reflection depth during hygiene). |
| `TRIAGE-030` | [Scaling From 0 to a Million Users: A Comprehensive Guide](../articles/devops/scaling-from-0-to-million.md) | `devops` | 788 | `2.0` | `queued` | `update_article` | 788w scaling guide missing **Date:** and ## Related Articles. **Next:** Recover **Date:** from git history and add ## Related Articles via update_article. |
| `TRIAGE-034` | [The Day the Observatory Went Dark: A Fable About Vendor Lock-in](../articles/philosophy/vendor-lock-in-fable.md) | `philosophy` | 635 | `1.8` | `queued` | `update_article` | 635w intentional fable (4 inbound links) missing **Date:** and ## Related Articles; prose length is deliberate and exempt from deep rewrite. **Next:** Recover **Date:** from git history and add ## Related Articles via update_article; preserve concise fable prose intact (do not treat as thin stub). |

---

## Exemption Registry

Articles verified as intentional prose or valid lock-in critiques are locked by `content_sha256` so future scans do not re-flag them unless their file content changes.

| ID | Article | Category | Status | `content_sha256` (Prefix) | Exemption Rationale |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `TRIAGE-035` | [File Over App: A Manifesto for Digital Longevity](../articles/philosophy/file-over-app-manifesto.md) | `philosophy` | `exempt` | `3300542f7474` | References proprietary apps strictly to critique vendor lock-in and advocate durable plain-text files; aligned with ThoughtsInWords Pillar 4 & Reading Trail. |
| `TRIAGE-045` | [Navigating Layoff: A Strategic Guide](../articles/philosophy/navigating-layoff-strategic-guide.md) | `philosophy` | `exempt` | `5b02e60482ce` | False positive: Pillar 4 career-resilience guide under articles/philosophy/ containing no software tooling recommendations (single passing reference to updating a LinkedIn profile is practical job-search context, not tooling advocacy), and already holds complete Invariant 3 metadata (**Date:**, **Last Updated:**, ## Related Articles, and ## Changelog). |
| `TRIAGE-048` | [Wake Up Naturally Without Alarms](../articles/philosophy/wake-up-naturally.md) | `philosophy` | `exempt` | `ef6661608984` | False positive: paid_tier_mention triggered on explicit anti-proprietary phrasing ('without requiring apps or cloud subscriptions', 'no proprietary tracking apps or subscription wearables needed'). Already multi-persona reviewed on Dec 5, 2026 with full Invariant 3 compliance, 7 peer-reviewed citations, and zero software tooling violations. |

---

## Batch `## Related Articles` Backfill Tracker (3 / 69 Complete)

All **69** active articles tracked for `## Related Articles` backfill are listed below (`66` pending). Articles already queued in primary `TRIAGE-XXX` records reference their triage ID so cross-links are added during remediation.

<details>
<summary>View all 69 articles tracked for ## Related Articles (3 / 69 complete)</summary>

| # | Article | Category | Primary Triage ID | Status |
| :-: | :--- | :--- | :--- | :--- |
| 1 | [AI in Hiring: The Arms Race](../articles/ai/ai-in-hiring-the-arms-race.md) | `ai` | — | `pending` |
| 2 | [AI Microservices Architecture Explained](../articles/ai/ai-microservices-architecture-explained.md) | `ai` | — | `pending` |
| 3 | [API Capabilities for Platforms and AI](../articles/ai/api-capabilities-platforms-and-ai.md) | `ai` | — | `pending` |
| 4 | [Transitioning from CPU to GPU: A Scalable Deployment Strategy](../articles/ai/cpu-to-gpu-transition-strategy.md) | `ai` | — | `pending` |
| 5 | [Ever-Changing Roles: Navigating Shifts with Tools and AI](../articles/ai/ever-changing-roles-tools-and-ai.md) | `ai` | — | `pending` |
| 6 | [LLM Mindreading: Decoding Brains and Theory of Mind](../articles/ai/llm-mindreading.md) | `ai` | — | `pending` |
| 7 | [Sarvam AI Models: A Comprehensive Guide to India's Sovereign AI Stack](../articles/ai/sarvam-ai-models-guide.md) | `ai` | `TRIAGE-014` | `pending` |
| 8 | [Shadow AI: The Hidden Risk Inside Your Organization](../articles/ai/shadow-ai.md) | `ai` | `TRIAGE-037` | `pending` |
| 9 | [Vercel AI SDK 6 Overview](../articles/ai/vercel-ai-sdk-6.md) | `ai` | `TRIAGE-019` | `pending` |
| 10 | [Cloud-Native Applications: Architecture, Resilience, and Migration](../articles/cloud-native/cloud-native-applications.md) | `cloud-native` | `TRIAGE-021` | `pending` |
| 11 | [Augmented Reality and Applications](../articles/design/augmented-reality-and-applications.md) | `design` | — | `pending` |
| 12 | [The Evolution of UI Interactions and Aesthetics](../articles/design/evolution-of-ui-interactions-and-aesthetics.md) | `design` | — | `pending` |
| 13 | [The Purple Renaissance: Design Trends & Aesthetic Evolution (2025–2026)](../articles/design/purple-design-aesthetic-trends-2026.md) | `design` | `TRIAGE-025` | `pending` |
| 14 | [Varying Goals and Actualities in Design](../articles/design/varying-goals-and-actualities-in-design.md) | `design` | — | `pending` |
| 15 | [API Health and Future Capabilities: Non-Functional Requirements for APIs](../articles/devops/api-health-and-nfr.md) | `devops` | — | `pending` |
| 16 | [API History and Future](../articles/devops/api-history-and-future.md) | `devops` | — | `pending` |
| 17 | [How to debug in Windows when git pull is not picking latest code](../articles/devops/debug-windows-git-pull-issues.md) | `devops` | `TRIAGE-029` | `pending` |
| 18 | [From One Machine to Many: The Complete Guide to Learning Docker Compose and Kubernetes](../articles/devops/docker-compose-to-kubernetes-guide.md) | `devops` | — | `pending` |
| 19 | [Evolving Platforms and Future Landscapes](../articles/devops/evolving-platforms-and-future-landscapes.md) | `devops` | — | `pending` |
| 20 | [Git Worktree Vs Branches](../articles/devops/git-worktree-vs-branches.md) | `devops` | `TRIAGE-017` | `pending` |
| 21 | [Holy Grail: A Journey in Standardization of Strategies for Resource Bundle Consumption](../articles/devops/holy-grail-resource-bundle-standardization.md) | `devops` | — | `pending` |
| 22 | [JJ Usage and Git Comparison](../articles/devops/jj-usage-and-git-comparison.md) | `devops` | `TRIAGE-024` | `pending` |
| 23 | [Monorepo vs Polyrepo: Heterogeneous Projects and the Single Developer Journey](../articles/devops/monorepo-polyrepo-single-developer.md) | `devops` | — | `pending` |
| 24 | [OpenFeature API Specification: A Vendor-Agnostic Standard for Feature Flags](../articles/devops/openfeature-api-spec.md) | `devops` | `TRIAGE-039` | `pending` |
| 25 | [Replacing the On-Call Engineer: A Guide to Clopus-Watcher](../articles/devops/replacing-on-call-with-clopus-watcher.md) | `devops` | `TRIAGE-004` | `pending` |
| 26 | [Scaling From 0 to a Million Users: A Comprehensive Guide](../articles/devops/scaling-from-0-to-million.md) | `devops` | `TRIAGE-030` | `pending` |
| 27 | [Telemetry: Capturing the Usage](../articles/devops/telemetry-capturing-the-usage.md) | `devops` | — | `pending` |
| 28 | [Understanding Third‑, Second‑, and First‑Party Providers: A Single‑Page Summary](../articles/devops/third-party-providers.md) | `devops` | `TRIAGE-031` | `pending` |
| 29 | [Understanding Headless Delivery Models](../articles/devops/understanding-headless-delivery-models.md) | `devops` | — | `pending` |
| 30 | [Kubernetes vClusters: Evolution and Key Changes (2024-2026)](../articles/devops/vclusters-evolution-and-changes.md) | `devops` | `TRIAGE-032` | `pending` |
| 31 | [The Anatomy of a Distributed Lock and How it differs from Physical Clocks](../articles/distributed-systems/anatomy-of-distributed-lock.md) | `distributed-systems` | — | `pending` |
| 32 | [Lightweight Apache Kafka Alternatives](../articles/distributed-systems/lightweight-apache-kafka-alternatives.md) | `distributed-systems` | — | `pending` |
| 33 | [Atmospheric Water Generation: Defense Against Air Pollution](../articles/environment/awg-pollution-defense-report-2026.md) | `environment` | `TRIAGE-016` | `pending` |
| 34 | [The Dynamo Effect: How Celestial Engines Generate Magnetic Shields and Shape Planetary Habitability](../articles/environment/dynamo-effect-planetary-magnetic-engines.md) | `environment` | — | `pending` |
| 35 | [Basecoat Alternatives: Framework-Agnostic Component Libraries](../articles/frontend/basecoat-alternatives.md) | `frontend` | `TRIAGE-013` | `pending` |
| 36 | [Cross-Platform Mobile Frameworks: An Open-Source Comparison](../articles/frontend/cross-platform-mobile-frameworks-comparison.md) | `frontend` | — | `pending` |
| 37 | [Expo and Verifiable Credential Wallets: Why Dev Builds Replace Expo Go](../articles/frontend/expo-dev-builds-for-vc-wallets.md) | `frontend` | — | `pending` |
| 38 | [Building Production-Grade Video and Voice Systems with Expo Development Builds](../articles/frontend/expo-video-voice-production-builds.md) | `frontend` | — | `pending` |
| 39 | [htmx - intro](../articles/frontend/htmx-manifesto-summary.md) | `frontend` | `TRIAGE-020` | `pending` |
| 40 | [Migrating our DOM to Zig](../articles/frontend/migrating-dom-to-zig.md) | `frontend` | `TRIAGE-041` | `pending` |
| 41 | [Open-Source React Native Wallets for Verifiable Credentials](../articles/frontend/open-source-react-native-vc-wallets.md) | `frontend` | `TRIAGE-042` | `pending` |
| 42 | [Meet Ripple: The TypeScript UI Framework for the AI Era](../articles/frontend/ripple-framework-summary.md) | `frontend` | `TRIAGE-023` | `pending` |
| 43 | [Slint and Node.js: Building Native UIs with JavaScript](../articles/frontend/slint-and-nodejs.md) | `frontend` | — | `pending` |
| 44 | [TypeScript History, Features, and Timeline](../articles/frontend/typescript-history-features-timeline.md) | `frontend` | — | `pending` |
| 45 | [Microsoft Open Sources XAML Studio: Empowering Rapid Prototyping for the WinUI Community](../articles/frontend/xaml-studio-open-source-summary.md) | `frontend` | `TRIAGE-018` | `pending` |
| 46 | [Egoless Programming](../articles/philosophy/egoless-programming.md) | `philosophy` | — | `pending` |
| 47 | [The Hero's Journey in Tech: A Framework for Understanding Product Transformation](../articles/philosophy/heros-journey-tech-quest.md) | `philosophy` | `TRIAGE-033` | `pending` |
| 48 | [Job Sidequests vs. Hobbies: The Art of XP Management](../articles/philosophy/job-sidequests-vs-hobbies.md) | `philosophy` | `TRIAGE-043` | `pending` |
| 49 | [Mid-Career Pivot: From Old Hand to New Bee](../articles/philosophy/mid-career-pivot.md) | `philosophy` | `TRIAGE-044` | `pending` |
| 50 | [Nautical Task Organization for Exploration](../articles/philosophy/nautical-task-organization.md) | `philosophy` | — | `pending` |
| 51 | [Organizing Thoughts: Different Approaches](../articles/philosophy/organizing-thoughts-different-approaches.md) | `philosophy` | — | `pending` |
| 52 | [Postmortem: An Emotional Retrospective](../articles/philosophy/postmortem-emotional-retrospective.md) | `philosophy` | `TRIAGE-046` | `pending` |
| 53 | [Random Acts of Kindness](../articles/philosophy/random-acts-of-kindness.md) | `philosophy` | `TRIAGE-047` | `pending` |
| 54 | [The Domino Effect: From Physical Mechanics to Systems Architecture and Human Behavior](../articles/philosophy/the-domino-effect-mechanics-systems-behavior.md) | `philosophy` | — | `pending` |
| 55 | [The Day the Observatory Went Dark: A Fable About Vendor Lock-in](../articles/philosophy/vendor-lock-in-fable.md) | `philosophy` | `TRIAGE-034` | `pending` |
| 56 | [Balancing Reuse vs. Functional Script Steps: Arguments and Counter-Arguments](../articles/testing/balancing-reuse-vs-functional-steps.md) | `testing` | `TRIAGE-028` | `pending` |
| 57 | [Implementing Self-Healing Test Scripts with Mocha and Chai](../articles/testing/self-healing-test-scripts-mocha-chai.md) | `testing` | `TRIAGE-027` | `pending` |
| 58 | [Burp Proxy Alternatives: Open Source and Free Libraries](../articles/tools/burp-proxy-alternatives.md) | `tools` | `TRIAGE-012` | `pending` |
| 59 | [From Source to Sandbox: Decoupling the Modern Open-Source Code Editor](../articles/tools/decoupling-modern-code-editor.md) | `tools` | `TRIAGE-049` | `pending` |
| 60 | [The GPM Anchor: Using Google Password Manager as a Cross-Device Sync Bridge](../articles/tools/google-password-manager-sync-strategy.md) | `tools` | `TRIAGE-003` | `pending` |
| 61 | [Mac OS Shells: A Dive into Open Source Power](../articles/tools/mac-os-shells-open-source.md) | `tools` | — | `pending` |
| 62 | [Open-Source Markdown Authoring and Portable Document Publishing Workflows](../articles/tools/markdown-editors-for-scribd-upload.md) | `tools` | `TRIAGE-005` | `resolved` |
| 63 | [Why Neovim is the Future of Text Editing](../articles/tools/neovim-guide.md) | `tools` | `TRIAGE-026` | `pending` |
| 64 | [Alternatives and Progression of NotePad in Windows Environment and Open Source Alternatives](../articles/tools/notepad-progression-and-alternatives.md) | `tools` | `TRIAGE-015` | `pending` |
| 65 | [PodPDF: Free & Open Source PDF Generator](../articles/tools/podpdf-usage-guide.md) | `tools` | `TRIAGE-022` | `pending` |
| 66 | [Compare Open source alternauves to taskade](../articles/tools/taskade-open-source-alternatives.md) | `tools` | `TRIAGE-011` | `pending` |
| 67 | [Glowmads & Wellness Retreats: The New Era of Travel](../articles/travel/glowmads-and-wellness-retreats.md) | `travel` | `TRIAGE-050` | `pending` |
| 68 | [Understanding Indian Railways Waitlist Confirmation: Quota Mechanics, Prediction Models, and Practical Booking Strategies](../articles/travel/irctc-prediction-apps-2026.md) | `travel` | `TRIAGE-006` | `resolved` |
| 69 | [Singapore Tourist and Business Visa Guide for Indian Citizens: Process Architecture, Documentation, and Entry Requirements](../articles/travel/singapore-tourist-business-visa-guide-for-indian-citizens-2026.md) | `travel` | `TRIAGE-007` | `resolved` |

</details>
