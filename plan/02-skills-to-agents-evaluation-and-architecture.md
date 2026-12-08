# 02 — Skills-to-Agents Evaluation & Target Architecture

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [01 — Capability & Scale Assessment](./01-skills-capability-and-scale-assessment.md)
**Assessment Role:** Technical / AI Architect

---

## 1. Paradigm Distinction: Skills vs. Isolated Agents

In the Antigravity customization architecture, converting a **Skill** into an **Agent** is not a cosmetic rename—it alters execution isolation, token economics, tool permissions, and concurrency behavior:

| Architectural Dimension | Workspace Skill (`skills/<name>/SKILL.md`) | Isolated Agent (`define_subagent` / `invoke_subagent` / `run_workflow`) |
| :--- | :--- | :--- |
| **Context Window** | Loaded into the active parent conversation via progressive disclosure. | Runs in an isolated conversation context; only final output returns to parent. |
| **Tool Permissions** | Inherits all parent write, shell, and network capabilities. | Enforces least-privilege boundaries (`EnableWriteTools: false` for read-only reviewers). |
| **Concurrency & Workspace** | Sequential execution in the parent turn. | Parallel fan-out via `parallel()` or `invoke_subagent` using `inherit`, `share`, or `branch`. |
| **Model Tiering** | Fixed to the parent session model. | Assignable per role (`pro` / `inherit` for architecture, `flash` / `flash_lite` for reconciliation/scanning). |
| **Output Validation** | Free-form prose and manual checklist adherence. | Supports strict JSON Schema enforcement (`run_workflow` `schema=`) via `finish`. |

**Core Architectural Principle:** Do **not** perform a naive 1-to-1 conversion of every skill into a standalone write-enabled agent. Converting skills that mutate global singleton files ([`README.md`](../README.md), [`articles/README.md`](../articles/README.md), [`articles/CHANGELOG.md`](../articles/CHANGELOG.md), [`reviews/README.md`](../reviews/README.md)) without separating responsibilities causes write contention and badge-rotation race conditions.

---

## 2. Skill-to-Agent Conversion Evaluation Rubric & Scorecard (`0–10`)

> **Metric Scope & Standardized Formula:** This section scores **Agent-Conversion ROI (`0–10`)** — how much architectural value a skill gains from subagent isolation, parallel fan-out, model tiering, and schema contracts — **not** code quality or maturity (see [Plan 01](./01-skills-capability-and-scale-assessment.md) and [`.agent/skills/README.md`](../.agent/skills/README.md), where all 10 live skills score `9.4–9.9`). A lower ROI simply means agent isolation adds less leverage for that workload. **Conversion ROI** is the exact equal-weighted mean of all 6 parameters (rounded to 1 decimal place), with `Shared-State Safety` evaluated uniformly under the target single-writer / disjoint-target architecture (pre-Option-A4 contention baselines noted in parentheses where applicable).

Each skill is evaluated across 6 architectural conversion parameters (`0.0–10.0`):

1. **Context Isolation Gain (`0–10`):** Reduction of intermediate token bloat (URL ingestion, 122-article scans, 3-persona critiques) from the primary conversation.
2. **Parallel Fan-Out Potential (`0–10`):** Suitability for concurrent execution across personas or multi-article batches (`run_workflow` `parallel()`).
3. **Least-Privilege Benefit (`0–10`):** Security and correctness gained from restricting write permissions (`EnableWriteTools: false` or single-file scope).
4. **Shared-State Safety (Target Architecture) (`0–10`):** Safety under the target single-writer or disjoint-target architecture *(pre-Option-A4 contention baselines noted in parentheses where applicable)*.
5. **Model Tiering Efficiency (`0–10`):** Opportunity to offload deterministic checks/scans to `flash` / `flash_lite` while reserving higher reasoning tiers for deep synthesis.
6. **Schema Contract Determinism (`0–10`):** Amenability to strict JSON Schema validation (`SCORECARD_SCHEMA` / handoff payloads) before disk mutations occur.

### 2.1 Converted & Hybrid Agent-Backed Skills (9 Skills — Sorted Descending by Conversion ROI)

| Current Skill | Context Isolation | Parallel Fan-Out | Least-Privilege | Shared-State Safety | Model Tiering | Schema Contract | **Conversion ROI (`0–10`)** | Target Architectural Role |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| [`review_article`](../.agent/skills/review_article/SKILL.md) | `9.5` | `10.0` | `9.5` | `9.0` *(pre-A4: `6.0`)* | `8.5` | `9.5` | **`9.3`** | **Implemented (Options B4 + H3):** 3 stateful read-only Reviewer handles + `run_review_workflow.py` orchestrator. |
| [`curate_ideas`](../.agent/skills/curate_ideas/SKILL.md) | `9.0` | `9.0` | `9.5` | `9.5` *(Single Writer)* | `8.5` | `9.5` | **`9.2`** | **Implemented (Phase 7A–7C — Option C3):** Internal-only parallel read-only scouts/enrichers (`run_curation_workflow.py`) + single-writer `manage_ideas.py` + Check 10 *(Phase 7D web scouting deferred)*. |
| [`triage_articles`](../.agent/skills/triage_articles/SKILL.md) | `9.0` | `8.5` | `9.5` | `9.5` *(Single Writer)* | `8.5` | `9.5` | **`9.1`** | **Implemented (Phase 8A–8C — Option T3):** Deterministic static pre-scanner & single-writer `manage_triage.py` + 2 parallel read-only semantic analysts (`run_triage_workflow.py`) + Check 11. |
| [`retire_article`](../.agent/skills/retire_article/SKILL.md) | `9.0` | `7.5` | `9.5` | `8.5` *(Single Writer)* | `8.5` | `9.5` | **`8.8`** | **Implemented (Phase 5 — Invariant 5):** 4-stage read-only Auditor + optional Replacement Author + scoped Archival Remediator (`run_retire_workflow.py`) + `verify_retirement_mutation()`. |
| [`create_article`](../.agent/skills/create_article/SKILL.md) | `8.5` | `8.0` | `7.5` | `8.5` *(pre-A4: `3.5`)* | `7.5` | `8.5` | **`8.1`** | **Implemented (Option H3 + Phase 7C):** Scoped authoring via `run_content_workflow.py` (`mode="create"`) writing only `articles/<cat>/<slug>.md`, accepting closed-loop `idea_id`/`idea_brief` handoffs. |
| [`simplify_article`](../.agent/skills/simplify_article/SKILL.md) | `7.5` | `8.5` | `7.0` | `8.5` *(pre-A4: `4.0`)* | `8.5` | `8.0` | **`8.0`** | **Implemented (Option H3):** Scoped single/batch (`workspace: "inherit"` over disjoint targets) refactoring via `run_content_workflow.py` (`mode="simplify"`). |
| [`organize_readme`](../.agent/skills/organize_readme/SKILL.md) | `9.0` | `3.0` | `7.5` | `9.5` *(Single Writer)* | `9.0` | `9.5` | **`7.9`** | **Implemented (Options A4 + H3 + Phase 5):** Deterministic single-writer `reconcile_indexes.py` owning all index, badge, review, archive, and changelog writes. |
| [`revaluate_garden`](../.agent/skills/revaluate_garden/SKILL.md) | `7.5` | `4.5` | `8.5` | `7.5` *(Single Writer)* | `7.5` | `8.5` | **`7.3`** | **Implemented (Phase 6 — Plan 04):** Hybrid Skill + read-only `scan_garden_drift.py` telemetry + `<details>` baseline preservation + `reconcile_indexes.py --dry-run` / `verify_links.sh` gate. |
| [`update_article`](../.agent/skills/update_article/SKILL.md) | `6.0` | `6.5` | `6.5` | `8.0` *(pre-A4: `3.5`)* | `7.0` | `7.5` | **`6.9`** | **Implemented (Option H3):** Hybrid Skill + `run_content_workflow.py` (`mode="update"`) with reciprocal sibling backfill sync. |

### 2.2 Retain as Procedural Skill (1 Skill — Low Agent-Conversion ROI; Do NOT Convert)

Low **Conversion ROI (`1.9 / 10`)** reflects that strictly serial VCS publication on singleton `@`/bookmark state gains nothing from subagent isolation or fan-out—in contrast to its **`9.5 / 10`** operational maturity on its 4-dimension atomic scorecard in [Plan 01](./01-skills-capability-and-scale-assessment.md) and [`.agent/skills/README.md`](../.agent/skills/README.md).

| Current Skill | Context Isolation | Parallel Fan-Out | Least-Privilege | Shared-State Safety | Model Tiering | Schema Contract | **Conversion ROI (`0–10`)** | Target Architectural Role |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| [`commit_and_push`](../.agent/skills/commit_and_push/SKILL.md) | `1.5` | `1.0` | `2.0` | `2.0` | `2.0` | `3.0` | **`1.9`** | **Do NOT convert to an agent.** Retained as a guarded procedural Skill with [`prepare_commit.sh`](../.agent/skills/commit_and_push/scripts/prepare_commit.sh) (`--verify-only`/`--skip-verify` sandbox split, repo-root resolution, `@`/bookmark guards, `verify_links.sh` Checks 1–11 gate) *(Implemented)*. |

---

## 3. Eleven Architectural Changes Implemented for the Pure Hybrid Control Plane

### Change 1 — Decouple Content Mutation from Index Mutation (Single-Writer Pattern) *(Implemented — Option A4)*
* **Problem:** Previously, `create_article`, `update_article`, `simplify_article`, and `review_article` all edited [`README.md`](../README.md), [`articles/README.md`](../articles/README.md), and [`articles/CHANGELOG.md`](../articles/CHANGELOG.md) directly. Running two authoring or review agents concurrently risked clobbering `[NEW]` / `[UPDATED]` cohorts and article totals.
* **Options Evaluated (`0–10` Architectural Matrix):**

| Required Attribute (`0–10`) | Weight | Option A1: Status Quo (Shared Skill) | Option A2: `branch` Clone + VCS Merge | Option A3: Pure-LLM `index-reconciler` | **Option A4: Scoped Writers + Script-Backed `reconcile_indexes.py` (Implemented)** |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Concurrency & Contention Safety** | `25%` | `2.0` | `5.0` | `8.5` | **`9.8`** |
| **Determinism & Invariant Fidelity (Checks 5–7)** | `20%` | `6.5` | `6.0` | `7.5` | **`9.8`** |
| **Blast-Radius Isolation & Least Privilege** | `15%` | `3.5` | `7.0` | `8.5` | **`9.5`** |
| **Token & Latency Efficiency** | `15%` | `5.0` | `4.0` | `6.5` | **`9.5`** |
| **Idempotency & Failure Recovery** | `15%` | `6.0` | `4.5` | `7.5` | **`9.5`** |
| **Operational Maintainability** | `10%` | `7.0` | `4.0` | `8.0` | **`9.0`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`4.7`** | **`5.2`** | **`7.8`** | **`9.6`** |

* **Why Option A4 and Not Others:**
  * *Why not A1 (`4.7`):* Zero concurrency safety; every content run wastes context re-reading 114+ entries in `articles/README.md`.
  * *Why not A2 (`5.2`):* Parallel `branch` workers editing the exact same header counters and 5-line badge blocks in `README.md` guarantee line-level merge conflicts at fan-in.
  * *Why not A3 (`7.8`):* Pure-LLM multi-file string editing across 114 files and 12 categories is slower, token-heavy, and vulnerable to off-by-one badge eviction errors.
  * *Why A4 (`9.6`):* Content workflows (`create_article`, `update_article`, `simplify_article`, and `review_article`'s `Article Remediator`) mutate **only** target article files and pass `INDEX_HANDOFF_SCHEMA` payloads to [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py), which deterministically computes Hybrid Window `[NEW]` / `[UPDATED]` cohorts, updates all 4 singleton index files atomically, and executes `bash verify_links.sh`. *(Implemented in [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) and all 4 content skills.)*

### Change 2 — Extract Shared Governance Invariants into `.agent/rules/AGENTS.md` *(Implemented — Option 4)*
* **Problem:** Repository-wide rules (Pure Open-Source Systems Mandate, `Scope & Licensing Note`, `kebab-case.md` naming, immutable `**Date:**`, Hybrid Window `[NEW]` / `[UPDATED]` exclusivity) and procedural trail updates were previously duplicated across 4 `SKILL.md` files and not automatically inherited by subagents unless manually pasted into prompts.
* **Solution:** Centralized all declarative invariants inside [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md) so Antigravity automatically loads them into workspace conversations and subagents, and consolidated procedural `README.md` / `articles/README.md` / `articles/CHANGELOG.md` trail sync into [`organize_readme/SKILL.md`](../.agent/skills/organize_readme/SKILL.md), removing governance boilerplate across [`create_article`](../.agent/skills/create_article/SKILL.md), [`update_article`](../.agent/skills/update_article/SKILL.md), [`simplify_article`](../.agent/skills/simplify_article/SKILL.md), and [`review_article`](../.agent/skills/review_article/SKILL.md). *(Completed via Option 4.)*

### Change 3 — Formalize `review_article` into Stateful Multi-Turn Read-Only Agents + `run_workflow` *(Implemented — Option B4)*
* **Problem:** [`review_article/SKILL.md`](../.agent/skills/review_article/SKILL.md) previously constructed ad-hoc subagent prompts in prose and relied on manual score extraction and Delta arithmetic.
* **Options Evaluated (`0–10` Architectural Matrix):**

| Required Attribute (`0–10`) | Weight | Option B1: Markdown Prompt Templates | Option B2: Regex Scraper on Free Text | Option B3: Stateless `run_workflow` + JSON Schema | **Option B4: Stateful Multi-Turn `run_workflow` + Dual Schema + Python Renderer (Implemented)** |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Contract Enforcement & Type Safety** | `25%` | `3.0` | `5.0` | `9.0` | **`9.8`** |
| **Arithmetic & Scorecard Accuracy** | `20%` | `5.0` | `8.0` | `9.5` | **`10.0`** |
| **Before→After Audit Continuity (Anti-Inflation)** | `20%` | `6.0` | `5.5` | `6.0` | **`9.6`** |
| **Least-Privilege Enforcement (`Read-Only` Reviewers)** | `15%` | `6.5` | `6.5` | `9.5` | **`9.5`** |
| **Check 7 Compliance & Template Fidelity** | `10%` | `6.5` | `7.5` | `8.5` | **`9.8`** |
| **Context Window & Latency Efficiency** | `10%` | `6.0` | `6.0` | `7.5` | **`9.0`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`5.1`** | **`6.3`** | **`8.4`** | **`9.7`** |

* **Why Option B4 and Not Others:**
  * *Why not B1 (`5.1`):* Free-text prompts cannot fail-fast when a subagent omits a parameter or miscalculates sub-averages.
  * *Why not B2 (`6.3`):* Fragile regex scraping over prose shifts schema errors downstream instead of enforcing contracts at `finish`.
  * *Why not B3 (`8.4`):* Spawning fresh stateless reviewers in Stage 4 drops memory of Stage 1 deductions and duplicates input context tokens across 6 startups instead of 3 persistent sessions.
  * *Why B4 (`9.7`):* [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) instantiates 3 persistent read-only handles (`r_reader`, `r_sme`, `r_arch`) across Stage 1 (`BEFORE_SCORECARD_SCHEMA`) and Stage 4 (`AFTER_SCORECARD_SCHEMA`) via `parallel()`, while [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) enforces anti-inflation clamping (holding `After <= Before` if all linked recommendations remain `Deferred`), computes exact Python means/deltas (`compute_scorecard()`), and renders Check 7 compliant Markdown (`render_review_report()`). *(Live schemas & contracts defined in [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py).)*

### Change 4 — Standardize Structured JSON Handoff Contracts *(Implemented — Option A4)*
* **Problem:** Content workflows previously relied on prose reminders to pass evicted badge information and revision summaries to `articles/CHANGELOG.md`.
* **Solution:** Standardized `INDEX_HANDOFF_SCHEMA` in [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) and wired [`create_article`](../.agent/skills/create_article/SKILL.md), [`update_article`](../.agent/skills/update_article/SKILL.md), [`simplify_article`](../.agent/skills/simplify_article/SKILL.md), and [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) to invoke [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) with validated payloads:

```json
{
  "action": "Reviewed & Updated",
  "article_path": "articles/devops/example-slug.md",
  "title": "Example Title",
  "date": "November 18, 2026",
  "last_updated": "November 19, 2026",
  "changelog_summary": "Applied multi-persona review and pure open-source comparison matrix.",
  "review_move": {
    "report_path": "reviews/devops/example-slug-review.md",
    "before_score": 7.5,
    "after_score": 9.0,
    "delta": "+1.5",
    "review_date": "Nov 19, 2026"
  },
  "reciprocal_articles_touched": ["articles/devops/sibling-article.md"]
}
```

### Change 5 — Explicit Workspace Isolation Policies (`inherit` Over Disjoint Targets)
* **Single-Article & Read-Only Operations (`workspace: "inherit"`):** All 3 read-only reviewer agents, triage/curation scouts, and single-article runs operate directly in `inherit` mode without cloning overhead.
* **Batch Multi-Article Operations (`workspace: "inherit"` over disjoint targets):** [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) explicitly rejects `workspace: "share"` (raising `ValueError`) to prevent parallel clone divergence; instead, parallel batch `simplify_article` and `review_article` runs operate with `workspace: "inherit"` over strictly disjoint target paths, validated by `verify_article_mutation()` before single-writer [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) and [`verify_links.sh`](../verify_links.sh).

### Change 6 — Keep `commit_and_push` as a Guarded Procedural Skill (`Pre-Push Gate & Tool-Agnostic Cleanup Implemented`)
* **Problem:** [`commit_and_push/SKILL.md`](../.agent/skills/commit_and_push/SKILL.md) previously ran `jj describe`, `jj bookmark set main -r @`, and `jj git push` without validating repository health, and [`simplify_article/SKILL.md`](../.agent/skills/simplify_article/SKILL.md) referenced a legacy `view_file` tool name.
* **Solution:** Retain `commit_and_push` as a Skill (lowest ROI for an autonomous agent at `1.9 / 10`, vs. `9.5 / 10` operational maturity on its 4-dimension atomic scorecard), enforce a guarded publication workflow via [`prepare_commit.sh`](../.agent/skills/commit_and_push/scripts/prepare_commit.sh) (`--verify-only` sandboxed `verify_links.sh` Checks 1–11 gate, `--skip-verify` `jj` staging with repo-root resolution and empty/conflict `@` & bookmark guards before `jj describe` / `jj bookmark set <bookmark> -r @`, then `jj git push --bookmark <bookmark>`), and make [`simplify_article/SKILL.md`](../.agent/skills/simplify_article/SKILL.md) tool-agnostic. *(Both [`prepare_commit.sh`](../.agent/skills/commit_and_push/scripts/prepare_commit.sh) and the `simplify_article` `view_file` cleanup are now **Implemented**.)*

### Change 7 — Grow to a Pure Hybrid Control Plane (`run_content_workflow.py` + `verify_article_mutation()` + Reciprocal Auto-Expansion) *(Implemented — Option H3)*
* **Problem:** After Options 4, A4, and B4, `review_article` and `organize_readme` operated as schema-validated Python/workflow engines, while `create_article`, `update_article`, and `simplify_article` remained prompt-only runbooks without pre/post link-retention checks, `reconcile_indexes.py` ignored `reciprocal_articles_touched`, and `run_review_workflow.py` lacked batch `article_paths`, configurable read-only `reviewer_type`, and Stage 3 invariant gating.
* **Options Evaluated (`0–10` Architectural Matrix):**

| Evaluation Dimension (`0–10`) | Weight | Option H1: Script Patches Only | Option H2: Full Subagent Spawning for Every Skill | **Option H3: Pure Hybrid Control Plane (Thin Skills + `run_content_workflow.py` + `verify_article_mutation()` + Enhanced `reconcile_indexes.py` & Batch `run_review_workflow.py`) (Implemented)** |
| :--- | :---: | :---: | :---: | :---: |
| **Determinism & Invariant Enforcement** | `25%` | `8.5` | `7.5` | **`9.8`** |
| **Context Window Isolation & Batch Scalability** | `20%` | `6.5` | `9.0` | **`9.7`** |
| **Least-Privilege & Single-Writer Safety** | `20%` | `8.0` | `6.5` | **`9.7`** |
| **100% Link/Citation Retention Guarantee** | `15%` | `7.0` | `7.0` | **`9.8`** |
| **Token & Model-Tiering Efficiency** | `10%` | `8.0` | `6.0` | **`9.4`** |
| **Maintainability & Verification Gate (Check 8)** | `10%` | `8.5` | `7.0` | **`9.6`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`7.7`** | **`7.3`** | **`9.7`** |

* **Why Option H3 (`9.7`):**
  * **Pre/Post Article Mutation & Link-Retention Gate:** Added `CONTENT_MUTATION_RESULT_SCHEMA`, `extract_markdown_links()`, and `verify_article_mutation()` to [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) so every `"Updated"`, `"Simplified"`, and `"Reviewed & Updated"` edit is deterministically validated for immutable `**Date:**`, `**Last Updated:**`, bottom section ordering (`## Related Articles` → `## References` → `## Changelog`), and **zero dropped links** before handoff.
  * **Unified Hybrid Content Workflow:** Deployed [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) supporting `mode: "create" | "update" | "simplify"`, single `article_path` (`inherit`) or parallel batch `article_paths` (`inherit` over disjoint targets), `verify_article_mutation()` gating, optional `chain_review=True`, and `--self-test`.
  * **Reciprocal Auto-Expansion & Least-Privilege Batch Reviews:** Wired `expand_reciprocal_handoffs()` + `--self-test` into [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py), and upgraded [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) with configurable `reviewer_type` (`"research"` / `"self"`), model tiering (`reviewer_model` / `remediator_model`), Stage 3 `verify_article_mutation()`, and batch `article_paths`.

### Change 8 — Governed Article Retirement & Archival Lifecycle (`retire_article` + Invariant 5 + Check 9) *(Implemented — Phase 5)*
* **Problem:** Retiring or superseding legacy articles (such as proprietary-vendor articles violating Invariant 1) lacked a dedicated archive layout, broken-link migration protocol, Reading Trail rewiring, historical `articles/CHANGELOG.md` link protection, and automated archive verification.
* **Solution:**
  * **Invariant 5 ([`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md)):** Defines `archive/<category>/<kebab-case-slug>.md`, [`archive/README.md`](../archive/README.md), mandatory archival header metadata (`**Date:**`, `**Status:** Retired (Superseded|Archived)`, `**Retired:**`, optional `**Superseded By:**`, `> **Archived:**` callout, bottom `## Changelog`), zero-broken-link migration, and `archive/reviews/` handling for paired review reports.
  * **Schemas & Pre-Handoff Gate ([`schemas.py`](../.agent/skills/review_article/scripts/schemas.py)):** Added `RETIREMENT_AUDIT_SCHEMA`, `RETIREMENT_RESULT_SCHEMA`, `"Retired"` in `INDEX_HANDOFF_SCHEMA`, and `verify_retirement_mutation()`.
  * **4-Stage Retirement Orchestrator ([`run_retire_workflow.py`](../.agent/skills/retire_article/scripts/run_retire_workflow.py)):** Executes Stage 1 Read-Only `Retirement Auditor` → Stage 2 optional pure-OSS `Replacement Author` → Stage 3 scoped `Retirement Remediator` (archiving target + rewiring inbound siblings) + `verify_retirement_mutation()` → Stage 4 single-writer [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) handoff (removing retired entries, rewiring Reading Trails, maintaining `archive/README.md`, rewriting historical `CHANGELOG.md` links, sanitizing article-local `.md` links in changelog summaries) + optional `chain_review=True`.
  * **Check 9 ([`verify_links.sh`](../verify_links.sh)):** Validates `archive/README.md`, `kebab-case.md`, zero duplicate active/archived copies, mandatory Invariant 5 metadata, zero broken links in archived articles/reviews, and runs `run_retire_workflow.py --self-test` in Check 8.

### Change 9 — Periodic Garden Identity Revaluation & Drift Detection (`revaluate_garden` + `scan_garden_drift.py`) *(Implemented — Phase 6)*
* **Problem:** Over time, root [`README.md`](../README.md) philosophy prose, topic focus descriptions, [`articles/README.md`](../articles/README.md) Reading Trails, and [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) drift away from actual essays, lack a documented deviations log, and risk overwriting historical baselines without preservation.
* **Solution:**
  * **4-Stage Revaluation Skill ([`revaluate_garden/SKILL.md`](../.agent/skills/revaluate_garden/SKILL.md)):** Runs deterministic telemetry (`scan_garden_drift.py`) → thematic/deviation synthesis against [`revaluation-checklist.md`](../.agent/skills/revaluate_garden/references/revaluation-checklist.md) → governed narrative updates preserving superseded root baselines verbatim inside collapsible `<details>` snapshots in `README.md` `## History & Archival Record` (keeping `archive/` strictly Invariant-5 compliant) → `reconcile_indexes.py --dry-run` + `verify_links.sh` Checks 1–9.
  * **Read-Only Telemetry & Check 8 Gate ([`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py)):** Computes active/updated/reviewed/archived/Invariant-1 counts, checks `README.md` structural/archival completeness, detects false `[NEW]`/`[UPDATED]` regex collisions outside active cohort blocks, surfaces oldest unreviewed seedling backlog candidates, and executes its synthetic `--self-test` as the 6th Python engine in [`verify_links.sh`](../verify_links.sh) Check 8 (governed by [Plan 04](./04-garden-identity-evolution-and-revaluation-plan.md)).

### Change 10 — Upstream Idea Curation & Closed-Loop Pick Handoff (`curate_ideas` + `manage_ideas.py` + Check 10) *(Implemented — Phase 7A–7C; Phase 7D Deferred)*
* **Problem:** Everything upstream of [`create_article`](../.agent/skills/create_article/SKILL.md) lacked structured storage, deduplication against active `articles/` and `archive/`, Invariant 1 pre-screening, and deterministic `0–10` readiness scoring without leaking drafts into active garden metrics.
* **Solution (Option C3 — `9.5 / 10` in [Plan 05](./05-idea-curation-agent-and-skill-plan.md)):**
  * **Schemas & Deterministic Scoring ([`schemas.py`](../.agent/skills/review_article/scripts/schemas.py)):** Extended `validate_against_schema()` for nullable Draft-07 unions and `minLength`, and added `IDEA_ITEM_SCHEMA`, `IDEA_BACKLOG_SCHEMA`, `IDEA_CANDIDATE_SCHEMA`, `IDEA_SCOUT_RESULT_SCHEMA`, `IDEA_PICK_HANDOFF_SCHEMA` (12 live schemas total), `compute_idea_score()`, and `validate_idea_item_invariants()`.
  * **Single-Writer Backlog Store ([`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py)):** Manages [`ideas/backlog.json`](../ideas/backlog.json), deduplicates against `articles/` and `archive/`, enforces the soft `ready` queue cap (`15`) and Invariant 1 early gate, deterministically renders [`ideas/README.md`](../ideas/README.md) with zero clock-drift (`updated_date`-pure; `>60d` staleness computed only in `--list`/`--triage-report`), and verifies Check 10 integrity (`--verify`, `--self-test`).
  * **Internal-Only Parallel Scouting & Closed-Loop Handoff:** [`run_curation_workflow.py`](../.agent/skills/curate_ideas/scripts/run_curation_workflow.py) runs internal-only read-only scouts (`Garden Gap Analyst` + `Audit & Archive Miner`) and enrichers (rejecting Phase 7D `include_web_scout=True`), while [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) transitions explicitly picked `ready` ideas (`in_progress` → `published`) only after `reconcile_indexes.py` + [`verify_links.sh`](../verify_links.sh) Checks 1–10 exit `0`.

### Change 11 — Existing-Article Lifecycle Triage & Supersession Queue (`triage_articles` + `manage_triage.py` + `triage/` + Check 11) *(Implemented — Phase 8A–8C)*
* **Problem:** Picking which *existing* articles in `articles/` need supersession, archival, consolidation, deep rewrite, or metadata hygiene had been ad-hoc; [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) buried 22 undated and 2 ISO-dated articles via `(pub_date or date.max)` sorting and lacked Invariant 1, LLM-leak, H1/frontmatter, or duplicate-pair checks.
* **Implemented Solution (Option T3 — `9.5 / 10` in [Plan 06](./06-article-lifecycle-triage-and-supersession-plan.md)):**
  * **Schemas & Deterministic Scoring ([`schemas.py`](../.agent/skills/review_article/scripts/schemas.py)):** Added `TRIAGE_ITEM_SCHEMA`, `TRIAGE_QUEUE_SCHEMA`, `TRIAGE_VERDICT_SCHEMA`, `TRIAGE_ANALYSIS_RESULT_SCHEMA`, `TRIAGE_PICK_HANDOFF_SCHEMA` (**17 live schemas total**), `compute_triage_score()`, and `validate_triage_item_invariants()`.
  * **Deterministic Pre-Scanner, Public `triage/` Ledger & Drift Fix:** Fixed `(pub_date or date.max)` sorting in [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py); deployed [`manage_triage.py`](../.agent/skills/triage_articles/scripts/manage_triage.py) (`--scan`, `--list`, `--pick`, `--exempt`, `--defer`, `--resolve`, `--verify`, `--self-test`) managing public top-level [`triage/queue.json`](../triage/queue.json) + zero-clock [`triage/README.md`](../triage/README.md) with `content_sha256` exemption memory, isolated from `articles/` counts and validated by **Check 11** in [`verify_links.sh`](../verify_links.sh).
  * **Read-Only Parallel Analysts & Closed-Loop Maintenance Handoff:** Deployed [`triage_articles/SKILL.md`](../.agent/skills/triage_articles/SKILL.md) (Skill #10) + [`run_triage_workflow.py`](../.agent/skills/triage_articles/scripts/run_triage_workflow.py) (`Sovereignty & Invariant Auditor` + `Overlap, Depth & Rewrite Analyst` over only the statically flagged shortlist) and wired `triage_id` resolution callbacks into [`run_retire_workflow.py`](../.agent/skills/retire_article/scripts/run_retire_workflow.py), [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py), and [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) strictly behind explicit human `pick`.

---

## 4. Target Pure Hybrid Architecture Topology & File Layout

```mermaid
flowchart TD
    User["User Request"] --> Coord["Main Coordinator Agent (Reads Thin Routing Skills)"]

    subgraph Rules[".agent/rules/AGENTS.md (Always-On Invariants 1-5)"]
        Inv["Pure Open-Source Mandate | kebab-case.md | Immutable Date | Badge Rules | Archival Lifecycle"]
    end

    Coord -->|"Capture / Scout / Triage Ideas"| CurateWorkflow["curate_ideas: run_curation_workflow.py + manage_ideas.py"]
    Coord -->|"Triage existing articles"| TriageWorkflow["triage_articles: run_triage_workflow.py + manage_triage.py"]
    Coord -->|"Create / Expand / Simplify"| ContentWorkflow["run_workflow: run_content_workflow.py"]
    Coord -->|"Review & Rate (0-10)"| ReviewWorkflow["run_workflow: run_review_workflow.py"]
    Coord -->|"Retire / Supersede"| RetireWorkflow["run_workflow: run_retire_workflow.py"]
    Coord -->|"Revaluate identity & drift"| RevalSkill["Skill: revaluate_garden (scan_garden_drift.py + narrative/history sync)"]

    subgraph CurateWorkflow["Upstream Idea Curation (Option C3, Phases 7A-7C)"]
        CScouts["Read-Only Internal Scouts & Enrichers (run_curation_workflow.py)"]
        CStore["Single-Writer Engine (manage_ideas.py -> ideas/backlog.json + ideas/README.md)"]
        CScouts -->|"IDEA_SCOUT_RESULT_SCHEMA"| CStore
    end

    subgraph TriageWorkflow["Existing-Article Triage (Option T3, Phases 8A-8C)"]
        TAnalysts["Read-Only Semantic Analysts (run_triage_workflow.py)"]
        TStore["Single-Writer Engine (manage_triage.py -> triage/queue.json + triage/README.md)"]
        TAnalysts -->|"TRIAGE_VERDICT_SCHEMA"| TStore
    end

    CStore -->|"Explicit Human pick: IDEA_PICK_HANDOFF_SCHEMA"| ContentWorkflow
    TStore -->|"Explicit Human pick: TRIAGE_PICK_HANDOFF_SCHEMA"| RetireWorkflow & ReviewWorkflow & ContentWorkflow

    subgraph ContentWorkflow["Hybrid Content Workflow (create / update / simplify)"]
        Snap["Stage 1: Baseline Snapshot (Date, Links)"]
        ContentAgents["Stage 2: Scoped Content Subagents (inherit over disjoint targets)"]
        ArtGate["Stage 3: verify_article_mutation() (100% Link Retention + Invariants 1-3)"]
        Snap --> ContentAgents --> ArtGate
    end

    subgraph ReviewWorkflow["Multi-Turn Review Workflow (Single or Batch article_paths)"]
        R1["r_reader (Read-Only, Params 1-4)"]
        R2["r_sme (Read-Only, Params 5-8)"]
        R3["r_arch (Read-Only, Params 9-12)"]
        Remediator["Article Remediator + Stage 3 verify_article_mutation()"]
        R1 & R2 & R3 -->|"BEFORE_SCORECARD_SCHEMA"| Remediator
        Remediator -->|"Updated Article -> AFTER_SCORECARD_SCHEMA + Python Report"| R1 & R2 & R3
    end

    subgraph RetireWorkflow["Governed Retirement Workflow (archive / supersede)"]
        RAudit["Stage 1: Read-Only Retirement Auditor (RETIREMENT_AUDIT_SCHEMA)"]
        RReplace["Stage 2: Optional Pure-OSS Replacement Author"]
        RMove["Stage 3: Scoped Archival & Sibling Link Rewiring + verify_retirement_mutation()"]
        RAudit --> RReplace --> RMove
    end

    ArtGate -->|"INDEX_HANDOFF_SCHEMA (+ reciprocal_articles_touched)"| Reconciler
    ArtGate -.->|"Mark picked idea published"| CStore
    ReviewWorkflow -->|"INDEX_HANDOFF_SCHEMA (Single or Batch)"| Reconciler
    RMove -->|"INDEX_HANDOFF_SCHEMA (Retired + Added + reciprocal_articles_touched)"| Reconciler
    RetireWorkflow -.->|"Optional chain_review=True"| ReviewWorkflow
    RevalSkill -->|"scan_garden_drift.py + <details> baseline sync"| Gate
    CStore --> Gate
    TStore --> Gate

    subgraph Reconciler["Single-Writer Reconciler (reconcile_indexes.py)"]
        Recip["expand_reciprocal_handoffs() (Auto-Update Sibling Trail)"]
        Org["Single-Writer Engine (README.md, articles/README.md, reviews/README.md, archive/README.md, CHANGELOG.md)"]
        Gate["bash verify_links.sh (Checks 1-11 == Exit 0)"]
        Recip --> Org --> Gate
    end

    Gate -->|"Verified Clean Working Copy"| JJSkill["Skill: commit_and_push (prepare_commit.sh -> jj git push --bookmark)"]
```

### `.agent/`, `ideas/` & `triage/` Directory Structure (Live Pure Hybrid Control Plane)

```text
.gitignore                                             # Python bytecode, venv & uv/linter cache ignore rules [Live]
pyproject.toml                                         # uv project manifest, PEP 621 deps & pyright settings [Live]
requirements.txt                                       # pip/uv fallback dependency requirements list [Live]
pyrightconfig.json                                     # Static extraPaths (7 script dirs) & basic type-checking [Live]
ideas/
├── backlog.json                                       # Canonical schema-validated upstream idea backlog [Live]
└── README.md                                          # Deterministically rendered public queue dashboard [Live]
triage/
├── queue.json                                         # Canonical schema-validated existing-article triage ledger [Live]
└── README.md                                          # Deterministically rendered public triage queue dashboard [Live]
.agent/
├── rules/
│   └── AGENTS.md                                      # Shared invariants 1-5 (OS-only, layout, metadata, badges, archival) [Live]
└── skills/
    ├── README.md                                      # Control plane overview & 10-skill capability directory [Live]
    ├── commit_and_push/
    │   ├── SKILL.md                                   # Guarded publication jj workflow [Live]
    │   └── scripts/
    │       └── prepare_commit.sh                      # Guarded pre-push verify_links.sh (Checks 1-11), @/bookmark guards & jj stager [Live]
    ├── create_article/
    │   ├── SKILL.md                                   # Thin router -> run_content_workflow.py (create) & reconcile_indexes.py [Live]
    │   └── scripts/
    │       └── run_content_workflow.py                # Unified single/batch hybrid content orchestrator + --self-test [Live]
    ├── curate_ideas/
    │   ├── SKILL.md                                   # Thin router -> manage_ideas.py & run_curation_workflow.py (Phases 7A-7C) [Live]
    │   ├── references/curation-rubric.md              # Weighted 0-10 idea rubric, 5-pillar tags & Invariant 1 gate [Live]
    │   └── scripts/
    │       ├── manage_ideas.py                        # Single-writer File-Over-App backlog engine & Check 10 verifier [Live]
    │       └── run_curation_workflow.py               # Internal-only parallel read-only scouts & enrichers + --self-test [Live]
    ├── organize_readme/
    │   ├── SKILL.md                                   # Single-writer reconciler trigger & link-healing fallback [Live]
    │   └── scripts/
    │       ├── run_python.sh                          # uv-first / pip-fallback dependency & Python runner [Live]
    │       └── reconcile_indexes.py                   # Deterministic single-writer index, archive, reciprocal & --self-test engine [Live]
    ├── retire_article/
    │   ├── SKILL.md                                   # Thin router -> run_retire_workflow.py (archive/supersede) & Invariant 5 [Live]
    │   └── scripts/
    │       └── run_retire_workflow.py                 # 4-stage retirement/archival orchestrator + offline mock --self-test [Live]
    ├── revaluate_garden/
    │   ├── SKILL.md                                   # 4-stage periodic garden identity, deviation & archival revaluation [Live]
    │   ├── references/revaluation-checklist.md        # Drift, archival & companion parity checklist [Live]
    │   └── scripts/scan_garden_drift.py               # Read-only telemetry & drift scanner + synthetic --self-test [Live]
    ├── review_article/
    │   ├── SKILL.md                                   # Thin trigger -> runpy.run_path('...run_review_workflow.py') [Live]
    │   ├── scripts/
    │   │   ├── schemas.py                             # 17 schemas, Invariant 3/5 & Phase 7/8 gates, uv/pip helpers & Check 7 renderer [Live]
    │   │   └── run_review_workflow.py                 # Standard-Python single/batch run_pipeline() + offline mock --self-test [Live]
    │   ├── references/rubric-and-repo-alignment.md    # 12-parameter 0-10 rubric & philosophy checks [Live]
    │   └── resources/report-template.md               # Canonical review report template [Live]
    ├── simplify_article/SKILL.md                      # Thin router -> run_content_workflow.py (simplify, workspace="inherit") [Live]
    ├── triage_articles/
    │   ├── SKILL.md                                   # Thin router -> manage_triage.py & run_triage_workflow.py (Phases 8A-8C) [Live]
    │   ├── references/triage-rubric.md                # Weighted 0-10 triage urgency rubric & content_sha256 exemptions [Live]
    │   └── scripts/
    │       ├── manage_triage.py                       # Static pre-scanner, File-Over-App triage engine & Check 11 verifier [Live]
    │       └── run_triage_workflow.py                 # 2 parallel read-only semantic triage analysts + --self-test [Live]
    └── update_article/SKILL.md                        # Thin router -> run_content_workflow.py (update) & reciprocal handoff [Live]
```

**Next Document:** [03 — Phased Migration Execution Plan](./03-phased-migration-execution-plan.md)
