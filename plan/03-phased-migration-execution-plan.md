# 03 — Phased Migration Execution Plan

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [02 — Evaluation & Target Architecture](./02-skills-to-agents-evaluation-and-architecture.md)
**Assessment Role:** Technical / AI Architect

---

## Execution Roadmap Overview

| Phase | Priority & ROI | Scope | Primary Deliverables | Risk Level |
| :--- | :---: | :--- | :--- | :---: |
| **Phase 1** | `9.5 / 10` | Formalize [`review_article`](../.agent/skills/review_article/SKILL.md) multi-agent pipeline | [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) (`BEFORE_SCORECARD_SCHEMA` / `AFTER_SCORECARD_SCHEMA`) + [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) *(Implemented — Option B4)* | **Low** |
| **Phase 2** | `8.5 / 10` | Shared rules & single-writer reconciliation | [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md) + `SKILL.md` deduplication *(Completed — Option 4)*; [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) + `INDEX_HANDOFF_SCHEMA` *(Implemented — Option A4)* | **Low–Medium** |
| **Phase 3** | `8.0 / 10` | Scoped content agents & VCS verification gate | Single-writer content skill partitioning (`create_article`, `update_article`, `simplify_article`) + pre-push [`prepare_commit.sh`](../.agent/skills/commit_and_push/scripts/prepare_commit.sh) *(Implemented — Options 4 + A4)* | **Medium** |
| **Phase 4** | `9.7 / 10` | Grow to Pure Hybrid Control Plane | `verify_article_mutation()` + [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) + `reciprocal_articles_touched` expansion in `reconcile_indexes.py` + batch/least-privilege `run_review_workflow.py` + Check 8 4-engine gates *(Implemented — Option H3)* | **Low** |
| **Phase 5** | `9.0 / 10` | Governed Article Retirement & Archival | Invariant 5 in [`AGENTS.md`](../.agent/rules/AGENTS.md) + retirement schemas & `verify_retirement_mutation()` in `schemas.py` + [`retire_article`](../.agent/skills/retire_article/SKILL.md) / [`run_retire_workflow.py`](../.agent/skills/retire_article/scripts/run_retire_workflow.py) + `archive/` support in `reconcile_indexes.py` + Check 9 & 5th Check 8 engine *(Implemented)* | **Low** |
| **Phase 6** | `7.3 / 10` | Periodic Garden Identity Revaluation & Drift Detection | [`revaluate_garden`](../.agent/skills/revaluate_garden/SKILL.md) + [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) + [`revaluation-checklist.md`](../.agent/skills/revaluate_garden/references/revaluation-checklist.md) + `README.md` / `articles/README.md` / `rubric-and-repo-alignment.md` sync + Check 8 6th engine + [Plan 04](./04-garden-identity-evolution-and-revaluation-plan.md) *(Implemented Phases 6A–6B; 6C Ongoing)* | **Low** |
| **Phase 7** | `9.5 / 10` | Upstream Idea Curation & Closed-Loop `pick` Handoff | Idea schemas & `compute_idea_score()` in [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) + [`curate_ideas`](../.agent/skills/curate_ideas/SKILL.md) + [`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py) + [`run_curation_workflow.py`](../.agent/skills/curate_ideas/scripts/run_curation_workflow.py) + [`ideas/`](../ideas/README.md) + `run_content_workflow.py` `pick` handoff + Check 8 (7th/8th engines) & Check 10 + [Plan 05](./05-idea-curation-agent-and-skill-plan.md) *(Implemented Phases 7A–7C; 7D Deferred)* | **Low** |
| **Phase 8** | `9.5 / 10` | Existing-Article Lifecycle Triage & Supersession Queue | `TRIAGE_*` schemas & `compute_triage_score()` in `schemas.py` + `scan_garden_drift.py` date-sorting fix + Skill #10 `triage_articles` (`manage_triage.py`, `run_triage_workflow.py`) + public `triage/queue.json` & `triage/README.md` + closed-loop `triage_id` hooks + Check 8 (9th/10th engines) & **Check 11** + [Plan 06](./06-article-lifecycle-triage-and-supersession-plan.md) *(Implemented — Phases 8A–8C)* | **Low** |
| **Phase 9** | `9.3 / 10` | Control-Plane Hardening & Correctness (`P0`–`P2`) | `os.fsync()` + safe `atomic_write_text()`, `fcntl.flock` `repo_write_lock()`, `safe_repo_path()`, `sanitize_inline_markdown()`, strict Draft-07 subset validator, tilde-fence/title link parsing, `reconcile_changelog()` blank-line fix, bounded Stage 3 retries, `scratch/` policy & **Check 12** + [Plan 08](./08-control-plane-hardening-and-correctness-plan.md) *(Implemented — Waves 1 & 2 `P0`–`P2`)* | **Low** |
| **Phase 10** | `9.5 / 10` | Narrative Arcs & Cross-Cutting Reading Trails | [`articles/trails.json`](../articles/trails.json) + `TRAILS_MANIFEST_SCHEMA` + [`manage_trails.py`](../.agent/skills/organize_readme/scripts/manage_trails.py) (11th Check 8 engine) + `scan_garden_drift.py` graph telemetry + **Check 13** + [Plan 09](./09-arcs-and-cross-cutting-reading-trails-plan.md) *(Implemented Phases 10A–10B; 10C Progressive)* | **Low** |
| **Phase 11** | `9.5 / 10` | Review Rubric & Multi-Persona Role Evolution (`v2.0`) | Stage 0 deterministic compliance gate + `4`-archetype router + single-owner specialist roles + Stage 3.5 `Subtractor` + `5` ceiling clamps + Dual-Format Check 7 + [Plan 10](./10-review-rubric-and-role-evolution-plan.md) *(Implemented — Phases 11A–11D)* | **Low** |
| **Phase 12** | `9.5 / 10` | Reader Mode Visual Assets & Mermaid Essence | `VISUAL_BRIEF_SCHEMA` / `VISUAL_ASSET_RESULT_SCHEMA` (`23` schemas) + Stage 2.5 `Visual Asset Producer` + `verify_image_asset()` + Checks 3/4/9 local image checks + [Plan 11](./11-reader-mode-visual-assets-and-mermaid-essence-plan.md) *(Implemented — Option M4)* | **Low** |
| **Phase 13** | `9.5 / 10` | GitHub Pages In-Page Mermaid Rendering | [`_includes/head-custom.html`](../_includes/head-custom.html) + [`assets/js/mermaid-init.js`](../assets/js/mermaid-init.js) + [`assets/css/mermaid.css`](../assets/css/mermaid.css) (`mermaid@11.17.2` lazy ESM + native `<dialog>` zoom) + [Plan 12](./12-github-pages-mermaid-rendering-plan.md) *(Implemented — Option R4)* | **Low** |
| **Phase 14** | `9.5 / 10` | Companion Utilities Structure & Model Allowlist Gate Pilot | [`utils/README.md`](../utils/README.md) + [`utils/model-allowlist-gate/`](../utils/model-allowlist-gate/README.md) (`check_model.py`, `allowlist.example.json`) + **Check 14** + `MIT` (`LICENSE-CODE`) scope + [Plan 13](./13-companion-utilities-structure-plan.md) *(Implemented — Option U4)* | **Low** |

---

## Phase 1: Formalize `review_article` as a Deterministic Multi-Agent Workflow *(Implemented — Option B4)*

**Target Outcome:** Eliminate ad-hoc prompt synthesis and manual arithmetic in [`review_article`](../.agent/skills/review_article/SKILL.md) by orchestrating persistent read-only reviewer handles via `run_workflow` and schema-validated Python math/rendering.

### Step-by-Step Tasks

1. **Implement [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) *(Implemented)*:**
   * Defines Draft-07 compatible `BEFORE_SCORECARD_SCHEMA` (with `R-XX` / `S-XX` / `A-XX` recommendation IDs), `REMEDIATION_RESULT_SCHEMA`, `AFTER_SCORECARD_SCHEMA` (`Applied` vs. `Deferred`), and `INDEX_HANDOFF_SCHEMA`.
   * Implements `compute_scorecard()` with anti-inflation clamping (holding `After <= Before` if all linked Stage 1 recommendations remain `Deferred`), deterministic Python means/deltas, and `render_review_report()` generating Check 7 compliant Markdown from [`report-template.md`](../.agent/skills/review_article/resources/report-template.md).
2. **Implement [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) *(Implemented)*:**
   * **Stage 1 (`Before` Audit):** Instantiates 3 persistent read-only handles (`r_reader`, `r_sme`, `r_arch`) and executes `parallel()` with `BEFORE_SCORECARD_SCHEMA`.
   * **Stage 2 & 3 (Scoped Remediation):** Sorts prioritized findings and runs `Article Remediator` (`REMEDIATION_RESULT_SCHEMA`) scoped strictly to `articles/<category>/<slug>.md` (preserving `**Date:**`, adding `**Last Updated:**`, `**Review:**` link, `Scope & Licensing Note`, and bottom `## Changelog`).
   * **Stage 4 (`After` Re-Verification):** Reuses the **same 3 persistent handles** via `parallel()` against `AFTER_SCORECARD_SCHEMA`, computes exact scorecard math and renders `reviews/<category>/<slug>-review.md` in Python.
   * **Stage 5 (Single-Writer Handoff):** Emits `INDEX_HANDOFF_SCHEMA` to [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py).
3. **Update [`review_article/SKILL.md`](../.agent/skills/review_article/SKILL.md) *(Implemented)*:** Points the skill to `run_review_workflow.py` via `run_workflow`'s `runpy.run_path` bootstrapper (`async def run_pipeline(runtime_env)`), eliminating top-level `await` parser errors, with [`pyrightconfig.json`](../pyrightconfig.json) resolving `schemas` imports statically.

### Phase 1 Acceptance Criteria
* `python3 .agent/skills/review_article/scripts/schemas.py --self-test` and `python3 .agent/skills/review_article/scripts/run_review_workflow.py --self-test` verify schema contracts, anti-inflation clamping, arithmetic, 5-stage stateful execution, and Check 7 heading integrity (`exit 0`).
* `bash verify_links.sh` Checks 1–8 pass with exit code `0`.

---

## Phase 2: Centralize Rules & Deploy Single-Writer `reconcile_indexes.py` *(Implemented — Options 4 + A4)*

**Target Outcome:** Remove duplicated governance rules from individual skills and eliminate race conditions on singleton index/changelog files.

### Step-by-Step Tasks

1. **Create `.agent/rules/AGENTS.md` & Deduplicate `SKILL.md` Governance *(Completed — Option 4)*:**
   * Consolidated the **Pure Open-Source Systems Mandate** and exact `Scope & Licensing Note` callout, **`kebab-case.md` naming**, **immutable `**Date:**` / `**Last Updated:**` / bottom `## Changelog` ordering**, and **Hybrid Window `[NEW]` / `[UPDATED]` exclusivity** into [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md).
   * Consolidated procedural `README.md`, `articles/README.md`, and `articles/CHANGELOG.md` trail updates into [`organize_readme/SKILL.md`](../.agent/skills/organize_readme/SKILL.md) and deduplicated [`create_article`](../.agent/skills/create_article/SKILL.md), [`update_article`](../.agent/skills/update_article/SKILL.md), [`simplify_article`](../.agent/skills/simplify_article/SKILL.md), and [`review_article`](../.agent/skills/review_article/SKILL.md).
2. **Implement [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) *(Implemented — Option A4)*:**
   * Single-writer deterministic engine owning all edits to [`README.md`](../README.md), [`articles/README.md`](../articles/README.md), [`articles/CHANGELOG.md`](../articles/CHANGELOG.md), and [`reviews/README.md`](../reviews/README.md).
   * Accepts `--handoff` / `--handoff-file` (`INDEX_HANDOFF_SCHEMA` object or array) or runs standalone tree discovery.
   * Inserts unlisted articles alphabetically, self-heals uniquely moved paths, computes Hybrid Window `[NEW]` and top-5 `[UPDATED]` cohorts, updates all counts, records idempotent `articles/CHANGELOG.md` entries, and executes `bash verify_links.sh` as its completion gate.
3. **Update [`organize_readme/SKILL.md`](../.agent/skills/organize_readme/SKILL.md) *(Implemented)*:** Configured around `reconcile_indexes.py` handoff and standalone modes with LLM fallback for ambiguous broken cross-links.

### Phase 2 Acceptance Criteria
* `python3 .agent/skills/organize_readme/scripts/reconcile_indexes.py --dry-run` and live execution pass idempotently (`exit 0`) with zero unintended diffs and `verify_links.sh` Checks 1–8 == `0`.
* All subagents and workflows inherit repository invariants via `.agent/rules/AGENTS.md`.

---

## Phase 3: Scope Content Workflows & Guard `commit_and_push` *(Core Implemented — Options 4 + A4)*

**Target Outcome:** Partition content workflows so they mutate only target article files, hand off indexes via `INDEX_HANDOFF_SCHEMA`, and secure the Jujutsu (`jj`) publication path.

### Step-by-Step Tasks

1. **Scope [`create_article/SKILL.md`](../.agent/skills/create_article/SKILL.md) *(Implemented — Option A4)*:**
   * Restricted writes strictly to `articles/<category>/<kebab-case>.md` (and optional reciprocal cross-links) with `INDEX_HANDOFF_SCHEMA` (`"Added"`) handoff to `reconcile_indexes.py`. *(Optional future extension: `.agent/agents/article-author.md` wrapper.)*
2. **Scope [`simplify_article/SKILL.md`](../.agent/skills/simplify_article/SKILL.md) *(Implemented — Options 4 + A4)*:**
   * Tool-agnostic structural cleanup preserving 100% of links/citations, supporting parallel batches via `workspace: "inherit"` over disjoint targets merged at fan-in via `--handoff '[...]'` to `reconcile_indexes.py`. *(Optional future extension: `.agent/agents/article-refactor.md` wrapper.)*
3. **Scope [`update_article/SKILL.md`](../.agent/skills/update_article/SKILL.md) *(Implemented — Option A4)*:**
   * Restricted writes to target article edits with `INDEX_HANDOFF_SCHEMA` (`"Updated"`) handoff to `reconcile_indexes.py`.
4. **Add Pre-Push Gate to [`commit_and_push/SKILL.md`](../.agent/skills/commit_and_push/SKILL.md) *(Completed — Option 4)*:**
   * Kept `commit_and_push` as a Skill (`1.9 / 10` conversion ROI—no subagent needed).
   * Added atomic local staging script [`prepare_commit.sh`](../.agent/skills/commit_and_push/scripts/prepare_commit.sh) (`set -euo pipefail`) that enforces `bash verify_links.sh` (Checks 1–8 == exit `0`) **before** `jj describe -m` and `jj bookmark set <bookmark> -r @` (default `main`), isolating network access strictly to Phase 2 (`jj git push --bookmark <bookmark>`) and routing Check 1–8 failures to [`organize_readme`](../.agent/skills/organize_readme/SKILL.md).
5. **Sync Documentation & `uv`/`pip` Tooling *(Implemented)*:** Updated [`.agent/skills/README.md`](../.agent/skills/README.md) and [`plan/`](./README.md) for `.agent/rules/AGENTS.md`, [`.gitignore`](../.gitignore), [`pyproject.toml`](../pyproject.toml), [`requirements.txt`](../requirements.txt), [`pyrightconfig.json`](../pyrightconfig.json), [`run_python.sh`](../.agent/skills/organize_readme/scripts/run_python.sh), `prepare_commit.sh`, `reconcile_indexes.py`, `schemas.py`, `run_review_workflow.py`, and Check 8.

### Phase 3 Acceptance Criteria
* `run_python.sh` (`uv` → `pip`), `py_compile`, `schemas.py --self-test`, `run_review_workflow.py --self-test`, `reconcile_indexes.py`, and `bash verify_links.sh` (Checks 1–8) all pass with exit code `0`.
* Batch refactoring via `simplify_article` with `workspace: "inherit"` over disjoint targets merges cleanly via `--handoff '[...]'` to `reconcile_indexes.py` without singleton contention.

---

## Phase 4: Grow to Pure Hybrid Control Plane *(Implemented — Option H3)*

**Target Outcome:** Eliminate the remaining "half-hybrid" gap so every content and review skill routes through schema-validated `run_workflow` orchestrators, deterministic pre/post article & link-retention checks, and full `reciprocal_articles_touched` trail reconciliation.

### Step-by-Step Tasks

1. **Extend [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) with Pre/Post Mutation & Link-Retention Gates *(Implemented)*:**
   * Added `CONTENT_MUTATION_RESULT_SCHEMA`, `extract_markdown_links()`, and `verify_article_mutation()` enforcing immutable `**Date:**`, `**Last Updated:**`, `**Review:**`, bottom section ordering (`## Related Articles` → `## References` → `## Changelog`), and zero dropped links (`enforce_link_retention=True`) on `"Updated"` and `"Simplified"` mutations.
2. **Deploy Unified [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) *(Implemented)*:**
   * Supports `mode="create" | "update" | "simplify"`, single (`article_path`) or parallel batch (`article_paths` / `items`) execution (`workspace="inherit"` over disjoint targets), optional `model` tiering, deterministic Stage 3 `verify_article_mutation()`, optional `chain_review=True`, and offline `--self-test`.
3. **Wire `reciprocal_articles_touched` & `--self-test` in [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) *(Implemented)*:**
   * Added `expand_reciprocal_handoffs()` to verify sibling articles exist, synthesize `"Updated"` handoffs for updated siblings, promote them into `[UPDATED]` (preserving `[NEW]` exclusivity), log entries in `articles/CHANGELOG.md`, and verify behavior in `--self-test`.
4. **Upgrade [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) *(Implemented)*:**
   * Added configurable `reviewer_type` (supporting `"research"` or `"self"`), `reviewer_model` / `remediator_model` tiering, Stage 3 `verify_article_mutation()` validation, and parallel batch `article_paths` with single atomic Stage 5 reconciliation.
5. **Update Tooling, Check 8, Skill Routers & `plan/` *(Implemented)*:**
   * Added `.agent/skills/create_article/scripts` to `extraPaths` in [`pyrightconfig.json`](../pyrightconfig.json) and [`pyproject.toml`](../pyproject.toml), expanded [`verify_links.sh`](../verify_links.sh) Check 8 across all 4 `--self-test` Python engines, updated all `SKILL.md` specifications and [`.agent/skills/README.md`](../.agent/skills/README.md), and aligned `plan/`.

### Phase 4 Acceptance Criteria
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/review_article/scripts/schemas.py --self-test` exits `0`.
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/review_article/scripts/run_review_workflow.py --self-test` exits `0`.
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/create_article/scripts/run_content_workflow.py --self-test` exits `0`.
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py --self-test` exits `0`.
* `bash verify_links.sh` passes Checks 1–8 with exit code `0` across all 4 compiled/self-tested Python engines and 100% resolved control-plane/plan links.

---

## Phase 5: Governed Article Retirement & Archival Lifecycle *(Implemented — Invariant 5)*

**Target Outcome:** Enable clean retirement and pure-OSS supersession of legacy articles into `archive/<category>/<slug>.md` with zero broken inbound links, Reading Trail continuity, preserved historical changelogs, and deterministic Check 9 verification.

### Step-by-Step Tasks

1. **Add Invariant 5 to [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md) *(Implemented)*:**
   * Codifies `archive/<category>/<kebab-case-slug>.md`, [`archive/README.md`](../archive/README.md), immutable `**Date:**`, `**Status:** Retired (Superseded|Archived)`, `**Retired:**`, optional `**Superseded By:**`, archival blockquote (`> **Archived:** ...`), bottom `## Changelog`, inbound link / Reading Trail / historical `CHANGELOG.md` migration, and `archive/reviews/` paired report archival.
2. **Extend [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) *(Implemented)*:**
   * Added `RETIREMENT_AUDIT_SCHEMA`, `RETIREMENT_RESULT_SCHEMA`, `"Retired"` handoff fields in `INDEX_HANDOFF_SCHEMA`, `verify_retirement_mutation()`, and positive/negative self-test assertions (7 schemas total).
3. **Deploy [`retire_article/SKILL.md`](../.agent/skills/retire_article/SKILL.md) & [`run_retire_workflow.py`](../.agent/skills/retire_article/scripts/run_retire_workflow.py) *(Implemented)*:**
   * Implements a 4-stage `run_workflow` orchestrator supporting `mode="archive"` and `mode="supersede"` (Stage 1 read-only `Retirement Auditor` → Stage 2 optional pure-OSS `Replacement Author` → Stage 3 scoped `Retirement Remediator` + `verify_retirement_mutation()` → Stage 4 single-writer `reconcile_indexes.py` handoff + optional `chain_review=True`), verified via offline `--self-test`.
4. **Extend [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) & [`verify_links.sh`](../verify_links.sh) *(Implemented)*:**
   * Added `scan_archived_articles()`, `reconcile_archive_readme()`, Reading Trail rewiring, active index removal, root `README.md` archive ledger pointer, historical `articles/CHANGELOG.md` link rewriting, article-local `.md` link sanitization in changelog summaries, and `--self-test` coverage.
   * Added **Check 9 (Archive Integrity & Retirement Compliance)** to [`verify_links.sh`](../verify_links.sh), registered `run_retire_workflow.py` as the 5th `--self-test` engine in Check 8, and added `.agent/skills/retire_article/scripts` to `extraPaths` in [`pyrightconfig.json`](../pyrightconfig.json) and [`pyproject.toml`](../pyproject.toml).

### Phase 5 Acceptance Criteria
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/retire_article/scripts/run_retire_workflow.py --self-test` exits `0`.
* End-to-end validation: retiring `articles/cloud-native/vercel-sandbox.md` into [`archive/cloud-native/vercel-sandbox.md`](../archive/cloud-native/vercel-sandbox.md) and superseding it with [`articles/cloud-native/open-source-ephemeral-compute-sandboxes.md`](../articles/cloud-native/open-source-ephemeral-compute-sandboxes.md) passes `bash verify_links.sh` Checks 1–9 (`exit 0`).

---

## Phase 6: Periodic Garden Identity Revaluation & Drift Detection *(Implemented Phases 6A–6B; 6C Ongoing — Plan 04)*

**Target Outcome:** Keep [`README.md`](../README.md), [`articles/README.md`](../articles/README.md), and [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) grounded in the repository's actual inner-thought essays, documented deviations, and preserved archival history via a repeatable revaluation skill.

### Step-by-Step Tasks

1. **Realign Root Identity, Deviations & Archival History *(Implemented — Phase 6A)*:**
   * Rewrote [`README.md`](../README.md) around five codebase-linked pillars while retaining the `"Engineer's Philosophy"` self-critique, added `## Deviations & Revisions` and `## History & Archival Record` (with the 4-pillar archival map and collapsible `<details>` verbatim Jan 25, 2026 baseline), synced [`articles/README.md`](../articles/README.md) (approach bullets + 4th Reading Trail), and aligned Section 3 of [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md).
2. **Deploy [`revaluate_garden`](../.agent/skills/revaluate_garden/SKILL.md) & [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) *(Implemented — Phase 6B)*:**
   * Created the 4-stage revaluation skill, [`revaluation-checklist.md`](../.agent/skills/revaluate_garden/references/revaluation-checklist.md), and read-only telemetry/drift scanner (`--self-test`), wired `.agent/skills/revaluate_garden/scripts` into [`pyrightconfig.json`](../pyrightconfig.json) and [`pyproject.toml`](../pyproject.toml), registered `scan_garden_drift.py` as the 6th Check 8 engine in [`verify_links.sh`](../verify_links.sh), and documented Phase 6C ongoing triggers in [`04-garden-identity-evolution-and-revaluation-plan.md`](./04-garden-identity-evolution-and-revaluation-plan.md).

### Phase 6 Acceptance Criteria
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py --self-test` exits `0`.
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py` reports `0` structural drift warnings.
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py --dry-run` and `bash verify_links.sh` (Checks 1–9 across all 6 engines) exit `0`.

---

## Phase 7: Upstream Idea Curation & Closed-Loop `pick` Handoff *(Implemented Phases 7A–7C; 7D Deferred — Plan 05)*

**Target Outcome:** Give raw sparks, user URLs, and internal repository gap signals a canonical File-Over-App backlog ([`ideas/`](../ideas/README.md)) with deduplication, Invariant 1 pre-screening, deterministic `0–10` readiness scoring, Check 10 verification, and a strict human-triggered `pick` handoff into [`create_article`](../.agent/skills/create_article/SKILL.md).

### Step-by-Step Tasks

1. **Extend [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) & Deploy [`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py) *(Implemented — Phase 7A)*:**
   * Extended `validate_against_schema()` for nullable Draft-07 unions and `minLength`, added `IDEA_ITEM_SCHEMA`, `IDEA_BACKLOG_SCHEMA`, `IDEA_CANDIDATE_SCHEMA`, `IDEA_SCOUT_RESULT_SCHEMA`, `IDEA_PICK_HANDOFF_SCHEMA` (12 schemas total), `compute_idea_score()`, and `validate_idea_item_invariants()`.
   * Built deterministic single-writer [`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py), seeded [`ideas/backlog.json`](../ideas/backlog.json) + zero-clock [`ideas/README.md`](../ideas/README.md), wired `.agent/skills/curate_ideas/scripts` into [`pyproject.toml`](../pyproject.toml) / [`pyrightconfig.json`](../pyrightconfig.json), and added **Check 10 (Idea Backlog Integrity)** + Check 8 `--self-test` hooks in [`verify_links.sh`](../verify_links.sh).
2. **Deploy [`curate_ideas`](../.agent/skills/curate_ideas/SKILL.md) & Internal-Only [`run_curation_workflow.py`](../.agent/skills/curate_ideas/scripts/run_curation_workflow.py) *(Implemented — Phase 7B)*:**
   * Authored [`SKILL.md`](../.agent/skills/curate_ideas/SKILL.md) and [`curation-rubric.md`](../.agent/skills/curate_ideas/references/curation-rubric.md), plus internal-only read-only parallel scouts (`Garden Gap Analyst` + `Audit & Archive Miner`) and enrichers (`--self-test` verified, rejecting `include_web_scout=True` while Phase 7D is deferred).
3. **Wire Closed-Loop `pick` → `create_article` & Control-Plane Parity *(Implemented — Phase 7C)*:**
   * Extended [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) and [`create_article/SKILL.md`](../.agent/skills/create_article/SKILL.md) to accept `idea_id` / `idea_brief` handoffs (`ready` → `in_progress` in Stage 1; `published` via `manage_ideas.py --mark-published` after `reconcile_indexes.py` exits `0`).
   * Linked [`ideas/README.md`](../ideas/README.md) from [`README.md`](../README.md) (`Explore the Digital Garden`, `Deviations & Revisions`, `Repository Evolution Timeline`, and CC BY 4.0 `ideas/` license scope), and synced [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md), [`.agent/skills/README.md`](../.agent/skills/README.md), and [`plan/`](./README.md).
4. **External Web Scouting & Scheduled Digests *(Deferred — Phase 7D)*:**
   * Opt-in external pure-OSS `OSS Research Scout` (`web_scout` origin) and optional periodic `/schedule` curation digests remain deferred while preserving the human-only `pick` gate.

### Phase 7 Acceptance Criteria
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --self-test` and `--verify` exit `0`.
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/run_curation_workflow.py --self-test` exits `0`.
* `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/create_article/scripts/run_content_workflow.py --self-test` exits `0`.
* `bash verify_links.sh` passes Checks 1–10 across all 8 compiled/self-tested Python engines (`exit 0`).

---

## Phase 8: Existing-Article Lifecycle Triage, Public `triage/` Ledger & Closed-Loop Maintenance Handoff *(Implemented — Phases 8A–8C, Plan 06)*

**Target Outcome:** Give existing `articles/` maintenance a dedicated Pure-Hybrid triage layer ([`triage_articles`](../.agent/skills/triage_articles/SKILL.md), Skill #10) backed by a public File-Over-App ledger ([`triage/queue.json`](../triage/queue.json) + [`triage/README.md`](../triage/README.md)), deterministic pre-scanning, scoped read-only semantic analysts, persistent `content_sha256` exemption memory, **Check 11** verification, and strict human-triggered `pick` handoffs into [`retire_article`](../.agent/skills/retire_article/SKILL.md), [`review_article`](../.agent/skills/review_article/SKILL.md), [`update_article`](../.agent/skills/update_article/SKILL.md), and [`simplify_article`](../.agent/skills/simplify_article/SKILL.md).

### Step-by-Step Tasks

1. **Extend [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py), Fix [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) & Deploy [`manage_triage.py`](../.agent/skills/triage_articles/scripts/manage_triage.py) *(Implemented — Phase 8A)*:**
   * Added `TRIAGE_ITEM_SCHEMA`, `TRIAGE_QUEUE_SCHEMA`, `TRIAGE_VERDICT_SCHEMA`, `TRIAGE_ANALYSIS_RESULT_SCHEMA`, `TRIAGE_PICK_HANDOFF_SCHEMA`, `compute_triage_score()`, and `validate_triage_item_invariants()` to `schemas.py`.
   * Fixed `scan_garden_drift.py` (`pub_date or date.max`) so undated and non-standard-dated articles sort first rather than last.
   * Built deterministic single-writer `manage_triage.py` (`--scan`, `--list`, `--pick`, `--exempt`, `--defer`, `--resolve`, `--verify`, `--self-test`), scaffolded `triage/queue.json` + zero-clock `triage/README.md`, wired `.agent/skills/triage_articles/scripts` into [`pyproject.toml`](../pyproject.toml) / [`pyrightconfig.json`](../pyrightconfig.json), and added **Check 11 (Triage Queue Integrity)** + 9th Check 8 engine in [`verify_links.sh`](../verify_links.sh).
2. **Deploy [`triage_articles`](../.agent/skills/triage_articles/SKILL.md) Skill & Parallel Read-Only Semantic Analysts *(Implemented — Phase 8B)*:**
   * Authored [`.agent/skills/triage_articles/SKILL.md`](../.agent/skills/triage_articles/SKILL.md), [`triage-rubric.md`](../.agent/skills/triage_articles/references/triage-rubric.md), and [`run_triage_workflow.py`](../.agent/skills/triage_articles/scripts/run_triage_workflow.py) (`Sovereignty & Invariant Auditor` + `Overlap, Depth & Rewrite Analyst`, offline `--self-test` registered as 10th Check 8 engine), and completed the live baseline scan + semantic analysis over the active corpus.
3. **Wire Closed-Loop `triage_id` Handoffs & Execute Wave 1 Remediation *(Implemented — Phase 8C)*:**
   * Extended [`run_retire_workflow.py`](../.agent/skills/retire_article/scripts/run_retire_workflow.py), [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py), and [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) to auto-mark `triage_id` entries `resolved` after [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) + `verify_links.sh` exit `0`.
   * Linked [`triage/README.md`](../triage/README.md) from [`README.md`](../README.md), synced [`.agent/skills/README.md`](../.agent/skills/README.md) (Skill #10) & [`plan/README.md`](./README.md), and processed human-picked Wave 1 supersessions, archivals, and rewrites.

### Phase 8 Acceptance Criteria
* `manage_triage.py --self-test`, `manage_triage.py --verify`, and `run_triage_workflow.py --self-test` exit `0`.
* `scan_garden_drift.py --self-test` and `scan_garden_drift.py` confirm the undated-first sorting fix and `0` structural drift warnings.
* `bash verify_links.sh` passes Checks 1–11 across all 10 compiled/self-tested Python engines (`exit 0`).

---

## Phase 9: Control-Plane Hardening & Correctness *(Implemented Waves 1 & 2 `P0`–`P2` — Plan 08)*

**Target Outcome:** Close parity gaps surfaced by [Deterministic Control Planes for Local-First Knowledge Gardens](../articles/ai/deterministic-control-planes-knowledge-gardens.md) by hardening atomic writes (`os.fsync()`), adding `fcntl.flock` concurrency serialization (`repo_write_lock()`), enforcing symlink-safe `safe_repo_path()` traversal checks, sanitizing LLM strings (`sanitize_inline_markdown()`), tightening Draft-07 subset validation (`additionalProperties: false`, `if`/`then`, fail-loud unknown keywords), fixing tilde-fence/title link parsing and `reconcile_changelog()` blank-line accumulation, adding bounded Stage 3 repair retries (`MAX_REPAIR_RETRIES = 1`), audited `allow_link_replacement`, `migrate_schema()` forward-migration hooks, formalizing the unvalidated `scratch/` seedling zone, adding **Check 12 (Jekyll / GitHub Pages Liquid syntax safety, `P2-5`)** in [`verify_links.sh`](../verify_links.sh), and syncing [Plan 03](./03-phased-migration-execution-plan.md). See [Plan 08](./08-control-plane-hardening-and-correctness-plan.md) for the complete `P0`–`P2` ledger and verification record.

---

## Phase 10: Narrative Arcs & Cross-Cutting Reading Trails Topology *(Implemented Phases 10A–10B; 10C Progressive — Plan 09)*

**Target Outcome:** Upgraded [`articles/README.md`](../articles/README.md) from 4 manual Cross-Cutting Reading Trails (`23.1%` coverage) to a deterministic File-Over-App topology ([`articles/trails.json`](../articles/trails.json), `TRAILS_MANIFEST_SCHEMA` in [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py), [`manage_trails.py`](../.agent/skills/organize_readme/scripts/manage_trails.py) as 11th Check 8 engine, [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) graph telemetry, and **Check 13** in [`verify_links.sh`](../verify_links.sh)) spanning **13 Narrative & Technical Arcs** (`50` articles) and **9 Cross-Cutting Reading Trails** (`77` articles; `86/121` / `71.1%` combined coverage), paired with progressive `ARC_NAV` breadcrumbs and `triage/` / `ideas/` backfill synergy (Phase 10C). See [Plan 09](./09-arcs-and-cross-cutting-reading-trails-plan.md) for the complete specification and live verification record.

---

## Phase 11: Review Rubric & Multi-Persona Role Evolution *(Implemented Phases 11A–11D — Plan 10)*

**Target Outcome:** Upgraded [`review_article`](../.agent/skills/review_article/SKILL.md) to `Rubric v2.0` (`21` schemas) with a deterministic Stage 0 compliance gate (`run_preflight_gate()`), `4`-archetype routing (`<= 4` Stage 1 personas per run), single-owner specialist splits (`Garden Cartographer`, `OSS Licensing Auditor`, `Human-Systems`, `Devil's Advocate`, opt-in `Evidence & Freshness`), Stage 3.5 `Voice & Anti-Bloat Subtractor`, `5` ceiling/anti-inflation clamps in `compute_scorecard()`, and Dual-Format Check 7 compatibility preserving all `27` legacy `v1` reports. See [Plan 10](./10-review-rubric-and-role-evolution-plan.md).

---

## Phase 12: Reader Mode Visual Assets & Mermaid Essence *(Implemented — Plan 11, Option M4)*

**Target Outcome:** Extended `Rubric v2.0` (`23` schemas) with opt-in Stage 2.5 `Visual Asset Producer` (`generate_image=True` → verified PNG at `assets/images/<category>/<slug>.png`), `verify_image_asset()`, archetype-aware Mermaid essence guidance (`mermaid_essence` override), and Checks 3/4/9 local image validation plus the multi-backtick `strip_code()` fix, piloted live on [`open-source-autonomous-kubernetes-remediation.md`](../articles/devops/open-source-autonomous-kubernetes-remediation.md) (`7.4 → 8.9`). See [Plan 11](./11-reader-mode-visual-assets-and-mermaid-essence-plan.md).

---

## Phase 13: GitHub Pages In-Page Mermaid Rendering *(Implemented — Plan 12, Option R4)*

**Target Outcome:** Enabled in-page Mermaid SVG rendering on default GitHub Pages (`jekyll-theme-primer` `v0.6.0` + Kramdown/Rouge) via [`_includes/head-custom.html`](../_includes/head-custom.html), [`assets/js/mermaid-init.js`](../assets/js/mermaid-init.js) (`0`-KB short-circuit on prose pages, single pinned `MERMAID_MODULE_URL` constant targeting `mermaid@11.17.2` ESM, `securityLevel: 'strict'`, graceful per-diagram fallback, and native `<dialog>` expand lightbox), and [`assets/css/mermaid.css`](../assets/css/mermaid.css). Covers all **93** Mermaid blocks across `articles/` and `plan/` with zero front-matter churn and full Checks 4/8/12 compliance. See [Plan 12](./12-github-pages-mermaid-rendering-plan.md).

---

## Phase 14: Companion Utilities Structure & Model Allowlist Gate Pilot *(Implemented — Plan 13, Option U4)*

**Target Outcome:** Established a governed `utils/<kebab-case-slug>/` companion-utilities layer under the `MIT` license ([`LICENSE-CODE`](../LICENSE-CODE)) with [`utils/README.md`](../utils/README.md), **Check 14** in [`verify_links.sh`](../verify_links.sh) (layout, non-`.md` local links, `py_compile` + `--self-test`, `bash -n`, JSON validity), and the zero-dependency [`utils/model-allowlist-gate/`](../utils/model-allowlist-gate/README.md) pilot CLI enforcing fail-closed digest, SPDX, Tier 3/4, and EU AI Act Art. 53(2) / `10^25` FLOPs checks for [Open-Weight Models](../articles/ai/open-weight-models.md) and [Local LLM Lifecycle in Ollama](../articles/ai/local-llm-lifecycle-ollama-model-management.md). See [Plan 13](./13-companion-utilities-structure-plan.md).

**Next Documents:** [04 — Garden Identity Evolution, Archival History & Revaluation Plan](./04-garden-identity-evolution-and-revaluation-plan.md) | [05 — Idea Curation Agent & Skill Management Plan](./05-idea-curation-agent-and-skill-plan.md) | [06 — Article Lifecycle Triage, Rewrite & Supersession Plan](./06-article-lifecycle-triage-and-supersession-plan.md) | [07 — Skills README Scale Recalibration & Remediation Plan](./07-skills-readme-scale-recalibration-and-remediation-plan.md) | [08 — Control-Plane Hardening & Correctness Plan](./08-control-plane-hardening-and-correctness-plan.md) | [09 — Narrative Arcs & Cross-Cutting Reading Trails Enhancement Plan](./09-arcs-and-cross-cutting-reading-trails-plan.md) | [10 — Review Rubric & Multi-Persona Role Evolution Plan](./10-review-rubric-and-role-evolution-plan.md) | [11 — Reader Mode Visual Assets & Mermaid Essence Plan](./11-reader-mode-visual-assets-and-mermaid-essence-plan.md) | [12 — GitHub Pages In-Page Mermaid Rendering Plan](./12-github-pages-mermaid-rendering-plan.md) | [13 — Companion Utilities Structure & Model Allowlist Gate Plan](./13-companion-utilities-structure-plan.md)
