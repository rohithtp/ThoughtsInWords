# 11 — Reader Mode Visual Assets & Mermaid Essence Plan (Phase 12)

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [10 — Review Rubric & Multi-Persona Role Evolution Plan](./10-review-rubric-and-role-evolution-plan.md) | **Next:** [12 — GitHub Pages In-Page Mermaid Rendering Plan](./12-github-pages-mermaid-rendering-plan.md)  
**Status:** Implemented (Phase 12 Done — December 19, 2026)  
**Created:** December 19, 2026  
**Last Updated:** December 22, 2026  

---

## 1. Executive Purpose & Baseline Context

Following Phase 11 ([Plan 10](./10-review-rubric-and-role-evolution-plan.md)), `Rubric v2.0` introduced archetype-routed Stage 1 personas, a deterministic Stage 0 compliance gate, and a Stage 3.5 *Voice & Anti-Bloat Subtractor*. One capability remained implicit in `Reader Mode` (`Param 3: Genre-Fit Visuals & Scannability`): generating a content-grounded **editorial illustration** on demand while pairing it with a crisp, **essence-capturing Mermaid chart**.

This plan documents the Phase 12 implementation—benchmarked on [Open-Source Autonomous Kubernetes Remediation: Local Inference, Incident Memory, and GitOps Guardrails](../articles/devops/open-source-autonomous-kubernetes-remediation.md)—along with the evaluated architectural alternatives and live pilot verification record.

### Core Design Constraints Preserved
* **Read-Only Stage 1 Isolation:** `Reader Mode` must stay strictly read-only and emit structured briefs (`VISUAL_BRIEF_SCHEMA`), never writing binary assets directly.
* **Single-Writer Partitioning (Option A4):** Binary PNG creation (`Stage 2.5`) is isolated from Markdown editing (`Stage 3`) and singleton index reconciliation (`Stage 5`).
* **Invariant 1 Pure-OSS Visual Hygiene:** When `requires_oss_mandate=True`, generated illustrations and Mermaid labels must exclude proprietary vendor logos, SaaS trademarks, and commercial cloud brand marks.
* **Invariant 2 Pure-Markdown `articles/` Layout:** Active articles remain purely Markdown; optional generated images live in `assets/images/<category>/<kebab-case-slug>.png` with relative embeds (`../../assets/images/<category>/<kebab-case-slug>.png`) and zero empty directories under `assets/`.
* **Genre Fidelity & Anti-Bloat (Stage 3.5):** Mermaid essence charts are recommended by default for technical/process/comparative archetypes and never forced onto fables or short meditations; opt-in content images (`generate_image=True`) are explicitly protected from false-positive bloat flags.
* **Check 12 Jekyll / GitHub Pages Liquid Safety:** All Mermaid diagrams, captions, reports, and plan documents must contain zero unguarded Liquid delimiters.

---

## 2. Architectural Options, Alternatives & `0–10` Trade-Off Evaluation

Evaluated against repository purity, single-writer isolation, toolchain minimalism, Git binary discipline, and genre fidelity:

| Evaluation Attribute (`0–10`) | Weight | Option M1: Static Mermaid-to-PNG/SVG Export Only (`mmdc` / Chromium) | Option M2: Always-On Image Gen Inside Stage 1 or Stage 3 | Option M3: Flat `assets/` or Co-Located `articles/<category>/assets/` | **Option M4: Opt-In Stage 2.5 Scoped Producer + `assets/images/<category>/<slug>.png` + Archetype-Aware Mermaid Essence** *(Selected & Implemented)* |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Visual Essence & Editorial Clarity** | `25%` | `5.5` | `8.5` | `8.5` | **`9.5`** |
| **Single-Writer & Read-Only Isolation** | `20%` | `8.5` | `4.0` | `8.0` | **`9.7`** |
| **Toolchain Minimalism (No Heavy Node/Browser Dep)** | `15%` | `3.5` | `9.0` | `9.0` | **`9.4`** |
| **Pure-Markdown `articles/` & Repo Hygiene** | `15%` | `8.0` | `7.5` | `4.5` | **`9.6`** |
| **Git Binary Footprint & Opt-In Discipline** | `15%` | `7.5` | `3.5` | `7.5` | **`9.5`** |
| **Genre Fidelity (Fable / Meditation Safety)** | `10%` | `6.0` | `4.0` | `8.0` | **`9.5`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`6.4`** | **`6.1`** | **`7.6`** | **`9.5`** |

### Why Option M4 (`9.5`) Over M1 (`6.4`), M2 (`6.1`), and M3 (`7.6`)
* **Why not Option M1 (`6.4` — Static Mermaid Export Only):** GitHub renders fenced `mermaid` blocks natively in repository blob views, while GitHub Pages (Jekyll `jekyll-theme-primer`) renders them cleanly client-side via [Plan 12](./12-github-pages-mermaid-rendering-plan.md) (`_includes/head-custom.html` + lazy-loaded pinned Mermaid v11 ESM). Adding `@mermaid-js/mermaid-cli` (`mmdc`) plus headless Chromium would introduce a heavy Node/browser dependency to a pure-Python control plane while providing no conceptual editorial illustration beyond the inline diagram.
* **Why not Option M2 (`6.1` — Always-On Inside Stage 1 or Stage 3):** Generating images inside Stage 1 breaks the read-only auditor invariant; generating them inside Stage 3 mixes binary asset creation with Markdown remediation in a single retry loop. Running unconditionally on every review also bloats Git binary history and risks imposing visuals on quiet fables or short meditations.
* **Why not Option M3 (`7.6` — Flat or Co-Located Asset Folders):** A flat `assets/` directory loses category namespacing and collides visually at scale; co-locating `articles/<category>/assets/` mixes binary PNGs into `articles/`, weakening pure-Markdown scans and Check 2/4 boundaries.
* **Why Option M4 (`9.5`):** Preserves strict read-only Stage 1 briefs (`VISUAL_BRIEF_SCHEMA`), isolates PNG creation in a dedicated single-writer **Stage 2.5** (`Visual Asset Producer` → `image-generator`), enforces deterministic PNG signature and alt-text verification via `verify_image_asset()` and `verify_links.sh` Checks 3/4/9, mirrors category folders cleanly under `assets/images/`, and keeps image generation strictly opt-in (`generate_image=False` default).

### Secondary Decision Axes Evaluated

| Decision Axis | Selected Approach | Alternatives Considered & Rejected | Rationale |
| :--- | :--- | :--- | :--- |
| **Image Type** | AI-generated conceptual/editorial illustration (via `image-generator`) **+** inline Mermaid essence chart | (a) Mermaid PNG/SVG export only; (b) Dual AI illustration + rendered Mermaid PNG export | Inline Mermaid stays editable/diffable as text; AI illustration adds high-level conceptual framing without duplicating the diagram. |
| **Asset Storage Layout** | `assets/images/<category>/<kebab-case-slug>.png` | (a) `articles/<category>/assets/<slug>.png`; (b) flat `assets/<slug>.png` | Keeps `articles/` purely Markdown while preserving 1-to-1 category mirroring with `articles/` and `reviews/`. |
| **Archetype & Opt-In Trigger** | `generate_image=False` default (opt-in on **any** archetype); Mermaid essence recommended by default for `systems-tooling`, `comparative-licensing`, and `practical-field-guide`, opt-in (`mermaid_essence` override) for `reflective-philosophical` | (a) Dual mandatory manual flags (`generate_image` + `require_essence_mermaid`); (b) Default-on image generation across all archetypes | Protects Git history from unrequested binaries and prevents forced diagrams on fables/short meditations while giving technical guides consistent architectural clarity. |

---

## 3. Implemented Architecture, Workflow Topology & Schema Contracts

### 3.1 Extended Rubric v2.0 Pipeline (`Stage 2.5` Added)

```mermaid
flowchart TD
    S0["Stage 0: Pre-Flight Gate<br/>(schemas.py: run_preflight_gate)<br/>mermaid_count + local_image_links + archetype"] --> S1["Stage 1: Read-Only Before Audit<br/>(Reader Mode evaluates Mermaid essence;<br/>emits visual_brief when generate_image=True)"]
    S1 --> QIMG{"generate_image<br/>enabled?"}
    QIMG -->|"Yes"| S25["Stage 2.5: Visual Asset Producer<br/>(invoke image-generator -> sips PNG if needed<br/>-> verify_image_asset magic bytes)"]
    QIMG -->|"No"| S3
    S25 -->|"Verified PNG at<br/>assets/images/category/slug.png"| S3["Stage 2 & 3: Article Remediator<br/>(Embed image + italic caption;<br/>sharpen essence Mermaid chart)"]
    S3 --> S35["Stage 3.5: Subtractor Diff Audit<br/>(Protects opt-in image from bloat flag;<br/>trims caption/prose redundancy)"]
    S35 --> GATE["Post-Remediation Pre-Flight Gate<br/>(expected_image_path + non-empty alt text)"]
    GATE --> S4["Stage 4: After Re-Verification & Report<br/>(Reader Mode verifies image + Mermaid;<br/>render_review_report_v2 summary bullet)"]
    S4 --> S5["Stage 5: Single-Writer Reconciliation<br/>(reconcile_indexes.py + verify_links.sh Checks 1-13)"]
```

### 3.2 New & Updated Contracts (`23` Total Schemas)

| File | Contract / Helper Added or Updated | Responsibility |
| :--- | :--- | :--- |
| [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | `VISUAL_BRIEF_SCHEMA` | Strict schema (`additionalProperties: False`) emitted read-only by Stage 1 `Reader Mode`: `target_image_path`, `image_prompt`, `visual_style`, `alt_text`, `caption`, `placement_section`, `essence_alignment`. |
| [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | `VISUAL_ASSET_RESULT_SCHEMA` | Strict output contract returned by Stage 2.5 `Visual Asset Producer`: `article_path`, `image_path`, `markdown_embed`, `alt_text`, `caption`, `placement_section`, `prompt_summary`. |
| [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | `BEFORE_SCORECARD_SCHEMA.visual_brief` / `REMEDIATION_RESULT_SCHEMA.generated_image_path` | Optional fields preserving full backward compatibility when `generate_image=False`. |
| [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | `PREFLIGHT_GATE_SCHEMA.static_signals` | Adds `mermaid_count`, `local_image_links`, and `has_generated_image`. |
| [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | `_extract_local_image_links()` & `verify_image_asset()` | Strips fenced/inline multi-backtick code spans, checks repo-relative path safety (`safe_repo_path`), file existence, non-zero byte size, and PNG magic bytes (`\x89PNG\r\n\x1a\n`). |
| [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | `run_preflight_gate(..., expected_image_path=...)` | Fails Stage 0/4 Compliance Gate if a local image link is broken, links into `scratch/`, escapes the repo, fails PNG validation, or lacks non-empty alt text. |
| [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | `render_review_report_v2(..., visual_asset=..., post_mermaid_count=...)` | Adds `* **Visual Assets (Reader Mode):**` line in Section 1 linking the verified PNG and post-review Mermaid diagram count. |
| [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) | Workflow `Args`: `generate_image`, `mermaid_essence`, `image_style` | Opt-in image generation (`False` default), optional Mermaid essence override (`None` = archetype default), and optional style hint forwarded to `visual_brief`. |
| [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) | Stage 2.5 `Visual Asset Producer` + max-1 bounded repair retry | Invokes `image-generator` subagent, writes/converts PNG (`sips -s format png` fallback if non-PNG), runs `verify_image_asset()`, and wires into Stages 3, 3.5, and 4. |

---

## 4. Governance, Verification Gates & Bugfixes

* **Invariant 2 Governance Update ([`AGENTS.md`](../.agent/rules/AGENTS.md)):** Codified `assets/images/<category>/<kebab-case-slug>.png` (zero empty directories under `assets/`, relative embed `../../assets/images/<category>/<kebab-case-slug>.png`) while keeping `articles/` purely Markdown.
* **Rubric & Skill Docs Synced:**
  * [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) — Documented Stage 0 local image checks, archetype Mermaid essence defaults, `Param 3` benchmark referencing [`open-source-autonomous-kubernetes-remediation.md`](../articles/devops/open-source-autonomous-kubernetes-remediation.md), and the opt-in `generate_image=True` contract.
  * [`SKILL.md`](../.agent/skills/review_article/SKILL.md) — Updated schema count (`23`), `Args` example (`generate_image`, `mermaid_essence`, `image_style`), and Stage 2.5 documentation.
  * [`report-template.md`](../.agent/skills/review_article/resources/report-template.md) — Added optional `* **Visual Assets (Reader Mode):**` line in Section 1.
* **`verify_links.sh` Enhancements:**
  * Added `extract_image_links()` (skips `http://`, `https://`, `data:`, and code blocks).
  * **Check 3 & Check 9:** Validate relative local image embeds across active and archived articles (blocking broken and `scratch/` targets).
  * **Check 4:** Enforces zero empty directories under `assets/` and `assets/images/<category>/<kebab-case>.<ext>` naming.
  * **Multi-Backtick Inline Code Span Fix:** Upgraded `strip_code()` (and `_extract_local_image_links()` in `schemas.py`) to match balanced multi-backtick spans (`` `` `code` `` ``), resolving a false-positive `![alt](img)` match in [`deterministic-control-planes-knowledge-gardens.md`](../articles/ai/deterministic-control-planes-knowledge-gardens.md).

---

## 5. Implementation Checklist, Live Benchmark Pilot & Verification Record

- [x] Extended [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) (`23` schemas, PNG validation, Stage 0 `expected_image_path` checks, `render_review_report_v2()` visual bullet, and self-test coverage).
- [x] Updated [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) (opt-in `generate_image`, `mermaid_essence`, `image_style`, Stage 2.5 `Visual Asset Producer`, Mermaid essence guidance, Stage 3/3.5/4 wiring, and self-test #9 covering the 7-phase run).
- [x] Updated [`verify_links.sh`](../verify_links.sh) (`extract_image_links()`, Checks 3/4/9, and multi-backtick `strip_code()` fix).
- [x] Updated [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md), [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md), [`SKILL.md`](../.agent/skills/review_article/SKILL.md), and [`report-template.md`](../.agent/skills/review_article/resources/report-template.md).
- [x] Executed live Rubric v2.0 pilot with `generate_image=True` on [`articles/devops/open-source-autonomous-kubernetes-remediation.md`](../articles/devops/open-source-autonomous-kubernetes-remediation.md).

### Live Benchmark Pilot Results (December 19, 2026)

| Artifact / Metric | Verified Result |
| :--- | :--- |
| **Target Article** | [`articles/devops/open-source-autonomous-kubernetes-remediation.md`](../articles/devops/open-source-autonomous-kubernetes-remediation.md) (`**Date:** December 8, 2026` preserved; `**Last Updated:** December 19, 2026`; `3` Mermaid diagrams upgraded with `<br/>` and independent pager bypass; `38` references) |
| **Generated Editorial PNG** | [`assets/images/devops/open-source-autonomous-kubernetes-remediation.png`](../assets/images/devops/open-source-autonomous-kubernetes-remediation.png) (`906,056` bytes, `1100×618`, resampled from `1,323,669` bytes to stay `< 1 MiB` for `jj` snapshot safety; valid PNG, visually inspected — clean isometric editorial illustration, zero garbled text, zero proprietary vendor logos) |
| **Review Report** | [`reviews/devops/open-source-autonomous-kubernetes-remediation-review.md`](../reviews/devops/open-source-autonomous-kubernetes-remediation-review.md) (`Rubric Version: v2`, `Archetype: systems-tooling`, `Compliance Gate: PASS`) |
| **Before → After Composite** | `7.4 / 10` → **`8.9 / 10`** (`+1.5`) — `Reader Mode`: `7.8 → 8.8` (`Param 3`: `7.5 → 9.0`), `Subject Expert`: `7.0 → 9.0`, `Technical Architect & Security`: `6.7 → 8.5`, `OSS Licensing Auditor`: `8.3 → 9.2` |
| **Stage 3.5 Anti-Bloat Audit** | `bloat_flag: false`, `genre_fit_ok: true`, `voice_preservation_score: 9.3 / 10` after 1 bounded trim turn (`6,198 → 5,947` words, removing ~251 redundant words while retaining the opt-in illustration) |

### Deterministic Verification Summary (December 19, 2026)
* `schemas.py --self-test` passed (`23` schemas, visual validation, Stage 0 `expected_image_path` pass/fail checks, report rendering).
* `run_review_workflow.py --self-test` passed (all `9` scenarios, including 7-phase `generate_image=True` Stage 2.5 execution).
* `bash verify_links.sh` exited `0` — all **Checks 1–13** passed (`122` articles, `448` internal cross-links, `1` local image embed, `assets/images/` layout valid, `33` review reports, `179` Markdown files Liquid-safe, `13` arcs / `9` reading trails).

---

## 6. Deferred Alternatives & Future Evolution Paths

1. **Optional Offline Mermaid-to-SVG/PNG Export (Orthogonal to Editorial Illustrations):** If the garden later builds static PDF/EPUB bundles, add an optional export script (e.g. local container or build-only step) without coupling Node/Chromium to core `verify_links.sh` Checks 1–13.
2. **Binary Asset Size Budget & Compression (`WebP` / Optimization / Git LFS):** Current single PNG is `906,056` bytes (`~885 KB`, kept `< 1 MiB` for `jj` default `snapshot.max-new-file-size`); if `assets/images/` grows beyond `~50` generated illustrations, evaluate lossless PNG optimization, WebP conversion, or Git LFS tracking before repository clone size degrades.
3. **`retire_article` Image Archival Policy:** Check 9 already verifies local image embeds inside archived articles; when the first illustrated article is retired, extend `run_retire_workflow.py` to move paired PNGs to `archive/assets/images/<category>/<slug>.png` (or preserve a relative link under `assets/images/`).
