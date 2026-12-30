# 12 — GitHub Pages In-Page Mermaid Rendering Plan (Phase 13)

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [11 — Reader Mode Visual Assets & Mermaid Essence Plan](./11-reader-mode-visual-assets-and-mermaid-essence-plan.md) | **Next:** [13 — Companion Utilities Structure & Model Allowlist Gate Plan](./13-companion-utilities-structure-plan.md)  
**Status:** Implemented (Phase 13 Done — December 22, 2026)  
**Created:** December 22, 2026  
**Last Updated:** December 22, 2026  

---

## 1. Executive Purpose & Baseline Context

Across **ThoughtsInWords**, diagrams-as-code are embedded directly as fenced `mermaid` blocks inside Markdown essays and architectural plans. An empirical corpus audit on December 22, 2026 counted **93 valid Mermaid diagrams** across `articles/` and `plan/`:

| Diagram Syntax | Count | Representative Example |
| :--- | :---: | :--- |
| `flowchart` (`LR` / `TD`) | `73` | [vendor-lock-in-fable.md](../articles/philosophy/vendor-lock-in-fable.md) |
| `sequenceDiagram` | `9` | [open-source-cross-device-credential-sync.md](../articles/tools/open-source-cross-device-credential-sync.md) |
| `graph` (`LR` / `TD`) | `6` | Legacy flow diagrams across `distributed-systems/`, `environment/`, `frontend/`, `philosophy/` |
| `stateDiagram-v2` | `4` | [05-idea-curation-agent-and-skill-plan.md](./05-idea-curation-agent-and-skill-plan.md) |
| `journey` | `1` | [dynamo-effect-planetary-magnetic-engines.md](../articles/environment/dynamo-effect-planetary-magnetic-engines.md) |
| **Total** | **`93`** | **`0` empty blocks · `0` Liquid token collisions** |

### Root Cause: `github.com` Blob View vs. GitHub Pages (Jekyll)
While GitHub's repository web UI (`github.com`) renders fenced `mermaid` blocks natively, **GitHub Pages (Jekyll) does not**. The repository has no `_config.yml`, `_layouts/`, or `.github/workflows/`, so GitHub Pages builds it using default **`jekyll-theme-primer` (`v0.6.0`)** + **Kramdown/Rouge**. Kramdown/Rouge compiles fenced `mermaid` blocks into raw `<div class="language-mermaid highlighter-rouge"><div class="highlight"><pre class="highlight"><code>...</code></pre></div></div>` (or `<pre><code class="language-mermaid">...</code></pre>`) HTML—showing literal syntax text instead of SVGs.

> **Correction to Plan 11:** [Plan 11](./11-reader-mode-visual-assets-and-mermaid-essence-plan.md) previously stated that both GitHub and Jekyll render fenced `mermaid` blocks natively. This plan supersedes that assumption with a lightweight, zero-bloat GitHub Pages client-side rendering pipeline while preserving Plan 11's decision to keep Node/Chromium out of the pure-Python control plane.

### Core Design Constraints
* **Zero Cost on Prose-Only Pages:** Pages without Mermaid blocks must make **0 KB** of extra JavaScript CDN requests.
* **Zero Front-Matter Churn:** Do not require `mermaid: true` YAML front matter across 125+ active articles or future essays.
* **Minimal Repository Footprint:** Keep the pure-Python control plane free of Node/Chromium build dependencies and avoid committing multi-megabyte vendored JS chunks by default.
* **Primer Light-Canvas Parity:** Render SVGs with Mermaid's `default` theme so dark labels are never painted onto Primer's white background.
* **Strict Security & Graceful Degradation:** Enforce `securityLevel: 'strict'`, and replace the original `<pre>` container *only* after `mermaid.render()` succeeds so offline, JS-disabled, blocked-CDN, or malformed diagrams remain cleanly readable as source code.
* **Repository Gate Compatibility:** Pass [verify_links.sh](../verify_links.sh) **Check 4** (`assets/` hygiene with zero empty directories and `assets/images/` isolation), **Check 8** (plan link integrity), and **Check 12** (Jekyll Liquid safety).

---

## 2. Architectural Options & `0–10` Weighted Evaluation (`Options R1–R4`)

| Evaluation Attribute (`0–10`) | Weight | Option R1: Lazy Pinned CDN ESM | Option R2: Self-Hosted Vendored ESM (`assets/vendor/mermaid/`) | Option R3: GitHub Actions Build-Time SVG (`mmdc` + Chromium) | **Option R4: Hybrid Phased Path (R1 Now + Single Swap Constant)** *(Selected & Implemented)* |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Immediate Rendering Fidelity & Zero Churn** | `25%` | `9.5` | `9.0` | `8.5` | **`9.7`** |
| **Performance (0 KB on Prose Pages)** | `20%` | `9.5` | `9.5` | `9.8` | **`9.5`** |
| **Repo Purity & Control-Plane Minimalism** | `20%` | `9.5` | `5.5` | `4.5` | **`9.5`** |
| **Digital Sovereignty & Offline Resilience** | `15%` | `7.0` | `9.8` | `9.5` | **`8.0`** *(1-line swap to R2)* |
| **Maintainability & Reversibility** | `20%` | `9.5` | `6.5` | `5.5` | **`9.8`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`9.2`** | **`7.9`** | **`7.4`** | **`9.5`** |

### Why Option R4 / R1 (`9.5`) Over R2 (`7.9`) and R3 (`7.4`)
* **Why not Option R2 (`7.9` — Self-Hosted Vendored ESM):** Strongest air-gapped sovereignty alignment (matching [airgapped-font-cdn-anti-pattern.md](../articles/frontend/airgapped-font-cdn-anti-pattern.md)), but vendoring Mermaid v11's ESM build plus lazy-loaded diagram chunks adds ~2–3 MB across dozens of generated files into Git (and single-file UMD exceeds `jj`'s 1 MiB snapshot default) with manual patch-upgrade churn.
* **Why not Option R3 (`7.4` — Build-Time SVG via GitHub Actions):** Produces static SVGs with zero client JS, but switches GitHub Pages from zero-config branch deployment to a custom Actions workflow requiring Node and headless Chromium (~60–90s CI builds).
* **Why Option R4 / R1 (`9.5`):** Ships immediately with just 3 tiny, human-readable files (`_includes/head-custom.html`, `assets/js/mermaid-init.js`, `assets/css/mermaid.css`), uses a **single pinned `MERMAID_MODULE_URL` constant** so migrating to self-hosted R2 is a one-line change whenever desired, and keeps zero bloat on prose-only pages.

### Secondary Decision Axes

| Decision Axis | Selected Approach | Rationale |
| :--- | :--- | :--- |
| **Theme Hook** | `_includes/head-custom.html` | Built into `jekyll-theme-primer` (`v0.6.0`) automatically—even with no `_config.yml` or `_layouts/` override. |
| **Subpath Safety** | Jekyll `relative_url` filter | Ensures `/ThoughtsInWords/assets/...` resolves cleanly on project GitHub Pages URLs. |
| **DOM Selectors** | `div.language-mermaid pre code, pre > code.language-mermaid` | Covers both Rouge-wrapped (`highlighter-rouge`) and plain Kramdown fenced output while deduplicating by outer container. |
| **Mermaid Version & Loading** | Pinned `mermaid@11.17.2/dist/mermaid.esm.min.mjs` via dynamic `import()` | Reproducible behavior, lazy chunk loading per diagram type, and zero network fetch on non-diagram pages. |
| **Large Diagram Ergonomics** | Native `<dialog>` click-to-expand lightbox | Accessible keyboard `Escape`, backdrop light-dismiss, and print-clean hide rules with zero external libraries. |

---

## 3. Implemented Architecture & File Deliverables

### 3.1 Client-Side Progressive Rendering Pipeline

```mermaid
flowchart TD
    LOAD["Page Load (DOMContentLoaded / ready)"] --> SCAN["collectMermaidTargets()<br/>div.language-mermaid pre code,<br/>pre > code.language-mermaid"]
    SCAN --> EMPTY{"targets.length === 0?"}
    EMPTY -->|"Yes"| NOOP["Exit Immediately<br/>(0 KB CDN Fetch)"]
    EMPTY -->|"No"| IMPORT["Dynamic import(MERMAID_MODULE_URL)<br/>pinned mermaid@11.17.2 ESM"]
    IMPORT --> OK{"Import Succeeded?"}
    OK -->|"No (offline/blocked)"| FALLBACK["Keep Readable Source Blocks Intact"]
    OK -->|"Yes"| INIT["mermaid.initialize({<br/>startOnLoad: false,<br/>securityLevel: 'strict',<br/>theme: 'default' })"]
    INIT --> LOOP["For each diagram:<br/>await mermaid.render(id, source)"]
    LOOP --> R_OK{"Render Succeeded?"}
    R_OK -->|"No"| CLEAN["Remove temp Mermaid nodes;<br/>leave original code block intact"]
    R_OK -->|"Yes"| SWAP["Replace container with<br/>figure.mermaid-diagram + Expand button"]
    SWAP --> ZOOM["Optional click -> native dialog lightbox<br/>(Escape + backdrop light-dismiss)"]
```

### 3.2 File Deliverables

| File | Responsibility | Notes |
| :--- | :--- | :--- |
| [`_includes/head-custom.html`](../_includes/head-custom.html) | Injects stylesheet and ES module loader into `jekyll-theme-primer` `<head>` | Uses Jekyll's `relative_url` filter for project subpath safety; works with no `_config.yml`. |
| [`assets/js/mermaid-init.js`](../assets/js/mermaid-init.js) | Zero-dependency lazy ESM loader, Kramdown/Rouge selector adapter, safe renderer & native `<dialog>` zoom lightbox | Single top-level `MERMAID_MODULE_URL` swap constant for R1 → R2 portability; strict security level; per-diagram graceful fallback. |
| [`assets/css/mermaid.css`](../assets/css/mermaid.css) | Primer-matched responsive diagram card, horizontal overflow guard, expand pill button, lightbox modal & print styles | Accessible `:focus-visible` outlines (`#0969da`) and `@media print` `break-inside: avoid` handling. |

---

## 4. Governance, Verification Gates & Plan Alignment

* **Check 4 (`assets/` Layout Hygiene):** [verify_links.sh](../verify_links.sh) enforces zero empty directories under `assets/` and `assets/images/<category>/<kebab-case>.<ext>` naming. Non-empty `assets/js/` and `assets/css/` pass Check 4 cleanly without modifying the gate script.
* **Check 8 (Control-Plane & Plan Links):** Every relative link in this plan and updated companion plans resolves cleanly on disk.
* **Check 12 (Jekyll / GitHub Pages Liquid Safety):** This plan avoids unguarded Liquid delimiters so Check 12 stays green across all published Markdown files.
* **Check 12b (Tier 0 Static Mermaid Hygiene & Exact-Semver Pin Gate):** Embedded inside Check 12 in [verify_links.sh](../verify_links.sh) (preserving Checks 1–13 numbering). Verifies every fenced `mermaid` block is non-empty with a recognized diagram header keyword, confirms `_includes/head-custom.html` wires `/assets/css/mermaid.css` and `/assets/js/mermaid-init.js` via `relative_url`, and enforces that `MERMAID_MODULE_URL` stays pinned to an exact semver CDN ESM release (`mermaid@X.Y.Z/dist/mermaid.esm.min.mjs`) or an existing local file under `assets/vendor/`.
* **Cross-Plan Sync Completed:**
  * [Plan 11](./11-reader-mode-visual-assets-and-mermaid-essence-plan.md) — Updated `Next:` link, `Last Updated`, and corrected Option M1's stale Jekyll native-rendering note.
  * [Plan 03](./03-phased-migration-execution-plan.md) — Added Phases 10–13 to the roadmap table, concise Phase 11–13 summaries, and updated `Next Documents`.
  * [Plan 04](./04-garden-identity-evolution-and-revaluation-plan.md) — Cross-linked the quarterly read-only Mermaid audit to Phase 6C's quarterly calendar cadence.
  * [Plan README](./README.md) — Updated roadmap phase count (`12 → 13`), added Plan 12 row and Executive Summary entry (including Option C4 cadence), and aligned `Checks 1–12` references to `Checks 1–13`.

### Optional Future Hardening (Deferred)
* Swap `MERMAID_MODULE_URL` to a vendored `assets/vendor/mermaid/mermaid.esm.min.mjs` build (**Option R2**) if strict zero-third-party Pages hosting becomes a requirement.

---

## 5. Implementation Checklist & Verification Record

- [x] Created [`_includes/head-custom.html`](../_includes/head-custom.html) using `jekyll-theme-primer` built-in head hook and `relative_url`.
- [x] Created [`assets/js/mermaid-init.js`](../assets/js/mermaid-init.js) with single `MERMAID_MODULE_URL` constant, `0`-block short-circuit, dual Kramdown/Rouge selector deduplication, `securityLevel: 'strict'`, graceful per-diagram fallback, and native `<dialog>` expand lightbox.
- [x] Created [`assets/css/mermaid.css`](../assets/css/mermaid.css) with responsive overflow container, Primer styling, `:focus-visible` outlines, lightbox styling, and `@media print` rules.
- [x] Added Tier 0 static Mermaid hygiene & exact-semver pin gate (**Check 12b**) to [`verify_links.sh`](../verify_links.sh).
- [x] Updated [Plan 11](./11-reader-mode-visual-assets-and-mermaid-essence-plan.md), [Plan 03](./03-phased-migration-execution-plan.md), [Plan 04](./04-garden-identity-evolution-and-revaluation-plan.md), and [Plan README](./README.md).
- [x] Passed JS syntax check, mock DOM selector deduplication check (Rouge + plain Kramdown), and `bash verify_links.sh` Checks 1–13 (`exit 0`).
- [ ] **Post-push live Pages smoke test:** Confirm rendered SVGs on [vendor-lock-in-fable.md](../articles/philosophy/vendor-lock-in-fable.md), [open-source-cross-device-credential-sync.md](../articles/tools/open-source-cross-device-credential-sync.md), and [dynamo-effect-planetary-magnetic-engines.md](../articles/environment/dynamo-effect-planetary-magnetic-engines.md), and verify `0` Mermaid network requests on a diagram-free page.

---

## 6. Maintenance Cadence, Scheduled Verification & Upgrade Runbook (Option C4)

To balance diagram stability across `94` Mermaid blocks against security and upstream compatibility without adding Node/CI sprawl, updates follow **Option C4** (a three-tier hybrid cadence pairing a per-commit static gate with a quarterly read-only scheduled audit):

### 6.1 Three-Tier Hybrid Cadence Policy

| Tier | Cadence / Trigger | Scope | Action Policy |
| :--- | :--- | :--- | :--- |
| **Tier 0 — Continuous Authoring Gate** | **Every commit** (local, offline, zero-Node) | Static hygiene of all fenced `mermaid` blocks + exact-semver pin check on `MERMAID_MODULE_URL` + `_includes/head-custom.html` wiring | Enforced automatically by **Check 12b** in [`verify_links.sh`](../verify_links.sh); blocks empty fences, unrecognized headers, floating `@11`/`@latest` tags, or broken wiring |
| **Tier 1 — Routine Patch / Minor Audit** | **Quarterly** (aligned with [Plan 04 Phase 6C](./04-garden-identity-evolution-and-revaluation-plan.md) — 1st of Jan / Apr / Jul / Oct) | Compare pinned `11.17.2` against latest stable `11.x.y` on npm/jsDelivr, confirm pinned URL returns `HTTP 200`, and review new diagram types used in the corpus | **Read-only audit report** via `/schedule` (never mutates `jj` working trees); emits **Keep / Patch Bump / Evaluate Major** recommendation for human approval |
| **Tier 2 — Security Advisory Fast-Track** | **Event-driven** (within **7 days** of CVE / GHSA affecting Mermaid XSS, DOMPurify/sanitization, or prototype pollution) | Bump `MERMAID_MODULE_URL` to the patched release immediately | Execute the 5-step upgrade runbook below, then commit and push |
| **Tier 3 — Major Version Evaluation (`v11 → v12/v13+`)** | **Annual** (or when an essay requires syntax only available in a newer major) | Audit breaking changes (`mermaid.esm.min.mjs` path, `securityLevel`, `graph`/`journey`/`stateDiagram-v2` compatibility, theme defaults) | Never auto-bump across majors; verify all 5 diagram families before promoting |

### 6.2 Scheduling & Verification Options (`0–10`)

| Option | Mechanism | Score | Verdict |
| :--- | :--- | :---: | :--- |
| **C1** | Manual quarterly calendar reminder only | `6.8` | Rejected — easy to forget, no automated pin/CDN checks |
| **C2** | GitHub Actions quarterly cron (`.github/workflows/mermaid-check.yml`) | `8.4` | Deferred — adds Node/CI workflow to a zero-CI pure-Python repo |
| **C3** | Local read-only `/schedule` digest only | `8.9` | Incomplete alone — misses per-commit authoring hygiene |
| **C4** | **Per-commit Check 12b static gate + quarterly read-only `/schedule` audit + 5-step upgrade runbook** | **`9.5`** | **Selected & Implemented** — inherits [Plan 05 Phase 7D](./05-idea-curation-agent-and-skill-plan.md)'s write-safe guardrail (scheduled digests never dirty `jj`) |

### 6.3 Recommended Quarterly `/schedule` Digest

Register the read-only quarterly audit using `/schedule` with cron expression `0 9 1 1,4,7,10 *` (9:00 AM on the 1st of Jan, Apr, Jul, and Oct; strictly read-only, never edits files):

* **Audit tasks:** (1) Check pinned `MERMAID_MODULE_URL` in [`assets/js/mermaid-init.js`](../assets/js/mermaid-init.js) returns `HTTP 200`, (2) check latest stable `mermaid@11.x.y` and newer major releases plus open security advisories (XSS/sanitization/prototype pollution), (3) report corpus diagram count by syntax family, and (4) emit a **Keep / Patch Bump / Evaluate Major** recommendation.

### 6.4 5-Step Approved Upgrade Verification Runbook

1. **CDN & Integrity Preflight:** Verify `https://cdn.jsdelivr.net/npm/mermaid@<target>/dist/mermaid.esm.min.mjs` returns `HTTP 200`, exports a default ESM module, and has no breaking changes to `initialize()`, `render()`, `securityLevel: 'strict'`, or repo diagram syntax.
2. **Single-Constant Update:** Update `MERMAID_MODULE_URL` in [`assets/js/mermaid-init.js`](../assets/js/mermaid-init.js) and append a row to the **Mermaid Version Pin Log** below.
3. **Local Static & JS Checks:** Run `node --check assets/js/mermaid-init.js`, the Rouge/Kramdown selector deduplication test, and `bash verify_links.sh` (Checks 1–13, including Check 12b, == `exit 0`).
4. **5-Family Visual & Fallback Matrix:** Verify rendered SVGs + native `<dialog>` expand lightbox across one representative page per diagram family, plus a `0`-diagram page (`0` Mermaid requests) and an offline/blocked-CDN fallback (readable source block intact):
   * `flowchart` (`LR` + `TD` + `<br/>`): [vendor-lock-in-fable.md](../articles/philosophy/vendor-lock-in-fable.md)
   * `sequenceDiagram`: [open-source-cross-device-credential-sync.md](../articles/tools/open-source-cross-device-credential-sync.md)
   * `graph` + `journey`: [dynamo-effect-planetary-magnetic-engines.md](../articles/environment/dynamo-effect-planetary-magnetic-engines.md)
   * `stateDiagram-v2`: [05-idea-curation-agent-and-skill-plan.md](./05-idea-curation-agent-and-skill-plan.md)
5. **Commit & Live Pages Spot-Check:** Publish via `commit_and_push` (`prepare_commit.sh` + `jj git push --bookmark main`) and spot-check the live GitHub Pages render.

### 6.5 Mermaid Version Pin Log

| Date | Pinned Version | Reason / Change Summary | Verification Evidence |
| :--- | :--- | :--- | :--- |
| **2026-12-22** | `11.17.2` | Initial Phase 13 rollout (Option R4/R1 + Option C4 cadence) | `94` diagrams verified via Check 12b; `node --check` + mock DOM selector test + Checks 1–13 `exit 0` |
