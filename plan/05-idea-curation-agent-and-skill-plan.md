# 05 — Idea Curation Agent & Skill Management Plan

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [04 — Garden Identity Evolution, Archival History & Revaluation Plan](./04-garden-identity-evolution-and-revaluation-plan.md)  
**Status:** Implemented (Phase 7A–7C Done; Phase 7D Deferred)  
**Created:** December 5, 2026  
**Last Updated:** December 8, 2026  

---

## 1. Executive Purpose & Problem Statement

**ThoughtsInWords** now governs authoring, updating, simplifying, multi-persona auditing, retirement/archival, and identity revaluation through a **Pure Hybrid Control Plane** ([`.agent/skills/README.md`](../.agent/skills/README.md), [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md)). However, everything upstream of [`create_article`](../.agent/skills/create_article/SKILL.md) was ad-hoc prior to Phase 7:

1. **No Structured Capture or Backlog:** Raw sparks, reading URLs, and follow-up ideas from [`reviews/`](../reviews/README.md) (`Deferred` recommendations) or [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) have no canonical home outside transient chat prompts.
2. **Duplication & Overlap Risk:** Without automated checks against the 122 active essays in [`articles/README.md`](../articles/README.md) and retired pieces in [`archive/README.md`](../archive/README.md), new topics risk duplicating existing essays (where [`update_article`](../.agent/skills/update_article/SKILL.md) is the right fit) or resurrecting non-OSS concepts rejected under **Invariant 1**.
3. **Inconsistent Prioritization:** Deciding *what to write next* lacks a repeatable `0–10` readiness score grounded in the five garden pillars in [`README.md`](../README.md), category balance, and Reading Trail leverage.
4. **Metric Pollution Guardrail:** Idea drafts and sparks must **never** leak into `articles/`, distort category counts, trigger `[NEW]`/`[UPDATED]` badge rotations, or clutter [`articles/CHANGELOG.md`](../articles/CHANGELOG.md) until an idea is explicitly picked and published.

**Phase 7** introduces an upstream **Idea Curation** capability (`curate_ideas`) that turns raw sparks and repository gap signals into deduplicated, Invariant 1–screened, scored article briefs—while keeping human editorial selection strictly in the loop before [`create_article`](../.agent/skills/create_article/SKILL.md) runs.

---

## 2. Skill vs. Agent Evaluation (`0–10` Architectural Matrix)

Evaluated using the 6-parameter conversion rubric defined in [02 — Skills-to-Agents Evaluation & Target Architecture](./02-skills-to-agents-evaluation-and-architecture.md):

| Required Attribute (`0–10`) | Weight | Option C1: Prompt-Only Skill (Markdown List Edits) | Option C2: Standalone Write-Enabled Autonomous Agent | **Option C3: Pure Hybrid (`curate_ideas` Skill + Read-Only Scout Workflow + Deterministic Backlog Engine)** *(Recommended)* |
| :--- | :---: | :---: | :---: | :---: |
| **Concurrency & Blast-Radius Safety** | `25%` | `4.5` | `5.0` | **`9.8`** |
| **Deduplication & Invariant 1 Pre-Screening** | `20%` | `5.0` | `6.5` | **`9.5`** |
| **Context Isolation & Parallel Scouting** | `15%` | `3.5` | `8.5` | **`9.5`** |
| **Scoring Determinism (`0–10` Math & Rendering)** | `15%` | `5.0` | `5.5` | **`9.8`** |
| **Human Editorial Control (`pick` Boundary)** | `15%` | `8.5` | `4.0` | **`9.5`** |
| **Operational Maintainability & Check 8/10 Parity** | `10%` | `7.5` | `7.5` | **`9.0`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`5.4`** | **`6.1`** | **`9.5`** |

### Why Option C3 (`9.5`) and Not C1 or C2
* **Why not Option C1 (`5.4`):** A prompt-only skill scanning 122+ articles in the parent context wastes tokens, performs fragile regex/table edits on a Markdown list, and cannot enforce deterministic deduplication or weighted scoring math.
* **Why not Option C2 (`6.1`):** An autonomous write-enabled agent that scouts and creates article drafts unprompted generates backlog noise, risks crossing single-writer boundaries on [`README.md`](../README.md) / [`articles/README.md`](../articles/README.md), and undermines human editorial ownership.
* **Why Option C3 (`9.5`):** Thin routing in [`.agent/skills/curate_ideas/SKILL.md`](../.agent/skills/curate_ideas/SKILL.md) delegates read-only multi-angle scouting to `run_workflow` ([`run_curation_workflow.py`](../.agent/skills/curate_ideas/scripts/run_curation_workflow.py)), routes every backlog mutation through a deterministic single-writer Python engine ([`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py)) backed by JSON Schema validation in [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py), and crosses into [`create_article`](../.agent/skills/create_article/SKILL.md) only on an explicit human `pick` action.

---

## 3. Pure Hybrid Topology & Implemented File Layout

```mermaid
flowchart TD
    User["User Intent (Capture / Scout / Triage / Recommend / Pick)"] --> Skill["Thin Routing Skill: curate_ideas"]

    Skill -->|"capture / list / park / merge / reject"| Store["Deterministic Single-Writer Engine: manage_ideas.py"]
    Skill -->|"scout / enrich"| ScoutWF["run_workflow: run_curation_workflow.py"]

    subgraph ScoutWF["Read-Only Parallel Scouting & Enrichment"]
        S1["Garden Gap Analyst (articles/, Reading Trails, thin categories)"]
        S2["Audit & Archive Miner (reviews/ Deferred items, archive/ gaps)"]
        S3["Phase 7D Future: Opt-In External Pure-OSS Web Scout"]
    end

    S1 & S2 -->|"IDEA_CANDIDATE_SCHEMA"| Store
    S3 -.->|"Deferred to Phase 7D"| Store

    Store -->|"Atomic JSON write + deterministic render"| Data["Public ideas/backlog.json + ideas/README.md (+ optional ideas/briefs/)"]
    Store -->|"pick: IDEA_PICK_HANDOFF_SCHEMA"| Create["create_article -> run_content_workflow.py"]
    Create -->|"Published article path"| Store
    Create -->|"INDEX_HANDOFF_SCHEMA"| Reconcile["reconcile_indexes.py -> verify_links.sh (Checks 1-11)"]
```

### Implemented Repository Files (Phases 7A–7C)

* **Control Plane (Skill #9 — MIT licensed):**
  * [`curate_ideas/SKILL.md`](../.agent/skills/curate_ideas/SKILL.md) — thin router supporting `capture`, `scout`, `triage` / `enrich`, `recommend` / `list`, `pick`, and `park` / `merge` / `reject`.
  * [`curation-rubric.md`](../.agent/skills/curate_ideas/references/curation-rubric.md) — weighted `0–10` idea readiness rubric, five-pillar alignment criteria, and **Invariant 1** pre-screening rules.
  * [`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py) — standard-library Python 3.11+ deterministic backlog store, fuzzy/slug deduplicator against `articles/` and `archive/`, `compute_idea_score()` caller, pure `ideas/README.md` renderer, Check 10 verifier (`--verify`), and offline `--self-test`.
  * [`run_curation_workflow.py`](../.agent/skills/curate_ideas/scripts/run_curation_workflow.py) — `run_workflow` orchestrator spawning internal-only read-only parallel scouts/enrichers with strict JSON Schema outputs and an offline `--self-test`.
* **File-Over-App Backlog Storage (Public Top-Level `ideas/` Layer, CC BY 4.0 prose, isolated from `articles/` metrics):**
  * [`ideas/backlog.json`](../ideas/backlog.json) — canonical schema-validated single source of truth (avoids fragile Markdown table parsing).
  * [`ideas/README.md`](../ideas/README.md) — deterministically rendered public dashboard parallel to [`reviews/README.md`](../reviews/README.md) and [`archive/README.md`](../archive/README.md), grouped by lifecycle status and ranked by `priority_score` (linked from [`README.md`](../README.md); never hand-edited).
  * `ideas/briefs/<idea-slug>.md` *(optional, created on demand)* — extended research notes, source digests, or outlines for `deep-architecture` seeds prior to promotion.
* **Shared Contracts & Control-Plane Registry:**
  * [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) — `IDEA_ITEM_SCHEMA`, `IDEA_BACKLOG_SCHEMA`, `IDEA_CANDIDATE_SCHEMA`, `IDEA_SCOUT_RESULT_SCHEMA`, `IDEA_PICK_HANDOFF_SCHEMA`, `compute_idea_score()`, and `validate_idea_item_invariants()`.
  * [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) & [`create_article/SKILL.md`](../.agent/skills/create_article/SKILL.md) — accepts optional `idea_id` / `idea_brief` handoff context during `mode="create"`, transitions `ready → in_progress`, and marks `published` after `reconcile_indexes.py` passes.
  * [`pyproject.toml`](../pyproject.toml) & [`pyrightconfig.json`](../pyrightconfig.json) — `.agent/skills/curate_ideas/scripts` registered in `extraPaths`.
  * [`verify_links.sh`](../verify_links.sh) — `manage_ideas.py --self-test` and `run_curation_workflow.py --self-test` registered in **Check 8**, plus **Check 10 (Idea Backlog Integrity)**.

---

## 4. Idea Data Model, Lifecycle State Machine & Hygiene Caps

### 4.1 Canonical Record Schema (`IDEA_ITEM_SCHEMA`)

Each entry in `ideas/backlog.json` captures structured fields validated prior to any write:

| Field Group | Fields | Constraints & Purpose |
| :--- | :--- | :--- |
| **Identity** | `id`, `title`, `proposed_slug`, `proposed_category` | Immutable ID (`IDEA-001`); lowercase `kebab-case` slug; `proposed_category` restricted to the 12 active `articles/` categories |
| **Editorial Substance** | `thesis`, `angle`, `origin`, `source_urls[]`, `outline_points[]`, `related_articles[]` | 1–2 sentence thesis; why it belongs in ThoughtsInWords; origin in `{manual, url, garden_gap, review_followup, web_scout}` (`web_scout` reserved for future Phase 7D); verified relative `.md` siblings |
| **Governance Pre-Check** | `requires_oss_mandate`, `oss_compliance_status`, `garden_pillars[]` | **Invariant 1** pre-screen (`verified`, `needs_check`, `not_applicable`, `blocked_proprietary`); tags mapped to [`README.md`](../README.md) Pillars 1–5 |
| **Scoring & Effort** | `scores{...}`, `priority_score`, `effort` | 6 parameter scores (`0.0–10.0`), Python-computed `priority_score`, effort tier in `{quick-seedling, standard-essay, deep-architecture}` |
| **Lifecycle Audit Trail** | `status`, `created_date`, `last_updated`, `published_article_path`, `disposition_reason` | Tracks state transitions, verified `articles/<cat>/<slug>.md` upon promotion, or rationale when parked/merged/rejected |

### 4.2 Lifecycle State Machine & Anti-Bloat Hygiene

```mermaid
stateDiagram-v2
    [*] --> inbox : "capture / scout"
    inbox --> incubating : "triage / enrich"
    inbox --> ready : "complete brief + score >= 7.5"
    incubating --> ready : "OSS check verified + score >= 7.5"
    ready --> in_progress : "explicit user pick"
    in_progress --> published : "create_article + reconcile_indexes pass"
    in_progress --> ready : "aborted / deferred"

    inbox --> merged : "overlaps existing article -> update_article"
    incubating --> merged : "overlaps existing article -> update_article"
    inbox --> parked : "low priority / deferred"
    incubating --> parked : "stale (>60d) or low priority"
    ready --> parked : "demoted / queue cap"
    inbox --> rejected : "fails Invariant 1 or out of scope"
    incubating --> rejected : "fails Invariant 1 or out of scope"
```

* **Soft Queue Cap (`15` `ready` ideas):** Keeps the pickable queue sharp and high-signal; lower-scoring `ready` items auto-demote to `parked` or stay in `incubating` until refined.
* **Staleness Flagging (`>60` days):** `manage_ideas.py` flags `inbox` and `incubating` items untouched for more than 60 days during `triage` so the backlog never turns into an unmaintained graveyard.
* **Overlap Routing (`merged`):** When deduplication detects strong similarity to an existing active article, `manage_ideas.py` marks the idea `merged` and recommends running [`update_article`](../.agent/skills/update_article/SKILL.md) on that target instead of spawning a redundant file.

---

## 5. Weighted `0–10` Curation Scoring Rubric (`compute_idea_score()`)

`compute_idea_score()` calculates `priority_score` deterministically in Python inside [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) so `list` and `recommend` rank candidates without LLM arithmetic drift:

| # | Parameter | Weight | Evaluation Criteria (`0–10`) |
| :-: | :--- | :---: | :--- |
| **1** | **Garden Pillar Alignment** | `20%` | Strength of fit with [`README.md`](../README.md)'s 5 pillars (including Pillar 5 nuance guarding against over-simplified "Engineer's Philosophy" framing) |
| **2** | **Novelty & Non-Overlap** | `20%` | Distinctness from all active essays in `articles/` and retired essays in `archive/`; penalizes incremental variations better handled via `update_article` |
| **3** | **Invariant 1 (Pure-OSS) Readiness** | `15%` | Confirms pure OSI-approved open-source systems with self-hostable full feature sets and zero vendor lock-in / open-core tiers (`10.0` / neutral full credit for non-tooling essays) |
| **4** | **Cross-Link & Trail Leverage** | `15%` | Strengthens underrepresented categories (`environment`, `testing`, `licensing`, `cloud-native`, `distributed-systems`) or bridges Cross-Cutting Reading Trails in [`articles/README.md`](../articles/README.md) |
| **5** | **Evergreen Durability** | `15%` | Prioritizes durable mental models, first-principles architecture, and timeless craft over ephemeral news or release-note churn |
| **6** | **Scope & Source Readiness** | `15%` | Bounded single-essay scope, concrete `outline_points[]`, and verifiable primary sources or lived experience ready for drafting |

---

## 6. Operating Modes & Closed-Loop `create_article` Handoff Contract

| Mode | Trigger Intent | Execution Path & Write Scope |
| :--- | :--- | :--- |
| **`capture`** | "save an idea", "capture this URL/thought for later" | Runs `manage_ideas.py --capture`: checks slug/title similarity against `articles/`, `archive/`, and `ideas/backlog.json`; writes `inbox` entry; re-renders `ideas/README.md` |
| **`scout`** | "scout new article ideas", "find garden gaps" | Runs `run_curation_workflow.py`: in Phases 7A–7C defaults strictly to **internal-only repo mining** (`Garden Gap Analyst` + `Audit & Archive Miner` across 122 active articles, thin categories, Reading Trails, `reviews/` deferred items, and `archive/` gaps) plus manual user capture/URLs, returning `IDEA_CANDIDATE_SCHEMA` → deduplicates & ingests via `manage_ideas.py` *(opt-in external pure-OSS web scouting deferred to Phase 7D)* |
| **`triage` / `enrich`** | "refine inbox ideas", "triage idea backlog" | Read-only enrichment checks Invariant 1, discovers 2–3 existing `related_articles[]`, drafts `thesis` + `outline_points[]`, computes `priority_score`, flags `>60`-day stale entries |
| **`recommend` / `list`** | "what should I write next?", "list ready ideas" | Runs `manage_ideas.py --list --status ready [--category X] [--effort Y]` and displays top-ranked pickable ideas |
| **`pick`** | "pick IDEA-004", "write an article from this idea" | Strict human-in-the-loop gate: `curate_ideas` never invokes [`create_article`](../.agent/skills/create_article/SKILL.md) on its own; only on explicit user `pick` does it transition `ready -> in_progress`, emit `IDEA_PICK_HANDOFF_SCHEMA` to [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) (`mode="create"`), and set `published` + `published_article_path` after [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) + [`verify_links.sh`](../verify_links.sh) exit `0` |
| **`park` / `merge` / `reject`** | "park/merge/reject IDEA-007" | Updates lifecycle status with `disposition_reason` and re-renders `ideas/README.md` |

### `IDEA_PICK_HANDOFF_SCHEMA` Example Payload

```json
{
  "idea_id": "IDEA-004",
  "title": "Deterministic Control Planes for Local-First Knowledge Gardens",
  "proposed_slug": "deterministic-control-planes-knowledge-gardens",
  "proposed_category": "ai",
  "thesis": "Separating read-only LLM reasoning from deterministic single-writer index engines prevents silent metadata drift in personal knowledge repositories.",
  "outline_points": [
    "Why prompt-only markdown automation suffers from write contention",
    "Partitioning read-only synthesis from schema-validated Python state machines",
    "Lessons from hybrid verification gates and append-only revision trails"
  ],
  "related_articles": [
    "articles/philosophy/file-over-app-manifesto.md",
    "articles/design/local-first-zero-backend-utility-design.md"
  ],
  "requires_oss_mandate": true,
  "source_urls": [],
  "brief_path": "ideas/briefs/deterministic-control-planes-knowledge-gardens.md"
}
```

---

## 7. Governance, Verification & Control-Plane Integration

1. **Zero Active-Garden Metric Pollution & Public Layer Linkage:** `ideas/` lives as a public top-level digital-garden layer (linked from [`README.md`](../README.md) in Phase 7C parallel to [`reviews/README.md`](../reviews/README.md) and [`archive/README.md`](../archive/README.md)) while staying completely outside `articles/` discovery in [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) and [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py). An idea never increments article totals, receives `[NEW]`/`[UPDATED]`, or enters [`articles/CHANGELOG.md`](../articles/CHANGELOG.md) until promoted via `pick` → `create_article`.
2. **Invariant 1 Early Gate:** Ideas touching tools, frameworks, or platforms must pass `oss_compliance_status == "verified"` before entering `ready`. Non-OSI/open-core proposals are either reframed around pure open-source equivalents or marked `rejected` (`blocked_proprietary`).
3. **Manifests & Check 8:** Add `.agent/skills/curate_ideas/scripts` to [`pyproject.toml`](../pyproject.toml) and [`pyrightconfig.json`](../pyrightconfig.json), and add `manage_ideas.py --self-test` + `run_curation_workflow.py --self-test` to [`verify_links.sh`](../verify_links.sh) **Check 8**.
4. **Check 10 — Idea Backlog Integrity ([`verify_links.sh`](../verify_links.sh), Implemented):**
   * Validates `ideas/backlog.json` against `IDEA_BACKLOG_SCHEMA` (unique `IDEA-XXX` IDs, valid 12-category names, `kebab-case` `proposed_slug`, valid status enum, score bounds `0.0–10.0`).
   * Verifies `ideas/README.md` equals the exact deterministic render of `ideas/backlog.json` (zero manual markdown drift).
   * Verifies every relative `.md` link in `ideas/README.md`, `ideas/briefs/*.md`, `related_articles[]`, and `published_article_path` resolves on disk.
   * Ensures no `inbox`/`incubating`/`ready` idea's `proposed_slug` collides with an existing active article in `articles/` or retired article in `archive/`.
5. **Phase 7D Pre-Implementation Hardening Guardrails *(Deferred / Future)*:** External pure-OSS web scouting (`OSS Research Scout` / `web_scout`) and optional periodic `/schedule` curation digests remain deferred until the current `ready` queue and Wave 1 maintenance backlog burn down. Before implementation, Phase 7D must enforce five architectural guardrails:
   * **Read-Only Network Boundary:** Never fall back to write-enabled `type_name="self"`. Run external discovery either via workflow-level `call_tool("search_web", ...)` feeding a read-only `research` synthesizer or via a dedicated read-only web-search subagent (`EnableWriteTools=False`).
   * **Invariant 1 Provenance & Untrusted-Input Isolation:** For `origin == "web_scout"`, require `>= 1` `https://` primary source URL, cap candidates per run (e.g., `max_web_candidates`), force `oss_compliance_status = "needs_check"` on ingest (ignoring scout self-certification) until an independent `enrich` pass verifies OSI license compliance, and treat fetched external text strictly as untrusted data.
   * **Write-Safe `/schedule` Digests & Backpressure:** Keep periodic `/schedule` digests strictly `dry_run=True` (chat/notification summary only—never dirtying `jj` working trees) and apply a backpressure gate that skips external web scouting whenever `ready` approaches `ready_queue_cap` (e.g., `ready >= cap - 3`).
   * **URL & Cross-Ledger (`triage/`) Deduplication:** Extend `check_duplicates()` with normalized `source_urls` deduplication across `ideas/backlog.json` and `articles/`, plus collision checks against [`triage/queue.json`](../triage/queue.json) `recommended_replacement_slug` entries so `web_scout` never duplicates queued supersessions.
   * **Scoped Evergreen Seeds:** Require explicit `focus_categories` (defaulting to thin categories) or `topic_seeds` rather than unbounded trend scraping to preserve Pillar 5 and Evergreen Durability.
   * **Open Decisions to Confirm Before Implementing 7D:** (1) `call_tool("search_web")` + `research` synthesizer vs. dedicated read-only subagent, (2) confirming `dry_run=True`-only `/schedule` digests, and (3) whether to add an optional `license_evidence` field to `IDEA_CANDIDATE_SCHEMA` / `IDEA_ITEM_SCHEMA`.

---

## 8. Phased Implementation Roadmap (Phase 7) & Acceptance Criteria

| Sub-Phase | Deliverables | Verification Gate / Acceptance Criteria |
| :--- | :--- | :--- |
| **Phase 7A — Backlog Engine, Schemas & Check 10 *(Implemented — Dec 5, 2026)*** | Added `IDEA_ITEM_SCHEMA`, `IDEA_BACKLOG_SCHEMA`, `IDEA_CANDIDATE_SCHEMA`, `IDEA_SCOUT_RESULT_SCHEMA`, `IDEA_PICK_HANDOFF_SCHEMA`, `compute_idea_score()`, and `validate_idea_item_invariants()` to [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py); implemented [`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py) (`capture`, `list`, `update`, `park`/`merge`/`reject`, dedup, zero-clock `ideas/README.md` renderer, `--verify`, `--self-test`); seeded [`ideas/backlog.json`](../ideas/backlog.json) + [`ideas/README.md`](../ideas/README.md); wired [`pyproject.toml`](../pyproject.toml), [`pyrightconfig.json`](../pyrightconfig.json), Check 8, and Check 10 | `manage_ideas.py --self-test` passes (`exit 0`); `schemas.py --self-test` passes (`exit 0`); `bash verify_links.sh` Checks 1–10 pass (`exit 0`) |
| **Phase 7B — Skill Definition & Internal-Only Scout Workflow *(Implemented — Dec 5, 2026)*** | Authored [`curate_ideas/SKILL.md`](../.agent/skills/curate_ideas/SKILL.md) and [`curation-rubric.md`](../.agent/skills/curate_ideas/references/curation-rubric.md); implemented [`run_curation_workflow.py`](../.agent/skills/curate_ideas/scripts/run_curation_workflow.py) scoped to **internal-only** parallel read-only scouts (`Garden Gap Analyst` + `Audit & Archive Miner`) + manual capture/URL enrichment + offline `--self-test`; registered `run_curation_workflow.py --self-test` in Check 8 | `run_curation_workflow.py --self-test` passes (`exit 0`); dry-run internal repo scout surfaces valid `IDEA_CANDIDATE_SCHEMA` candidates without mutating `articles/`; `bash verify_links.sh` passes |
| **Phase 7C — Closed-Loop `pick` → `create_article` & Public Index Link *(Implemented — Dec 5, 2026)*** | Extended [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) and [`create_article/SKILL.md`](../.agent/skills/create_article/SKILL.md) to accept optional `idea_id` / `idea_brief` context on explicit user `pick`; linked [`ideas/README.md`](../ideas/README.md) from [`README.md`](../README.md) alongside [`reviews/README.md`](../reviews/README.md) and [`archive/README.md`](../archive/README.md); updated [`.agent/skills/README.md`](../.agent/skills/README.md) (Skill #9, Mermaid topology, scorecard, directory tree) and [`plan/README.md`](./README.md) | End-to-end synthetic `capture -> enrich -> pick -> publish` self-test passes; `reconcile_indexes.py --dry-run` clean; `scan_garden_drift.py` reports 0 drift warnings; `bash verify_links.sh` Checks 1–10 exit `0` |
| **Phase 7D — Opt-In External Pure-OSS Web Scouting *(Deferred / Future)*** | Add opt-in external `OSS Research Scout` (`web_scout` origin with read-only network boundary, forced `needs_check` Invariant 1 gate, `https://` primary source requirement, URL + `triage/queue.json` dedup, bounded `focus_categories`/`topic_seeds`) and optional `dry_run=True` `/schedule` digest with queue-cap backpressure | Opt-in external scout `--self-test`, forced `needs_check` Invariant 1 pre-screen gate, URL/`triage/` dedup checks, and `dry_run=True` scheduled digest boundary pass (`exit 0`); human-in-the-loop `pick` boundary preserved; `bash verify_links.sh` (Checks 1–11) passes |

---

## 9. Confirmed Design Decisions (Locked — December 5, 2026)

| Decision Dimension | Locked Choice | Implementation Impact |
| :--- | :--- | :--- |
| **1. Backlog Visibility** | **Public top-level `ideas/` layer** (`ideas/README.md` + `ideas/backlog.json`, optional `ideas/briefs/`) | Lives parallel to `reviews/` and `archive/`, linked from [`README.md`](../README.md) under `Explore the Digital Garden` in Phase 7C, while remaining strictly excluded from active `articles/` counts |
| **2. Scouting Scope** | **Internal-only repo mining + manual user capture/URLs** in Phases 7A–7C; **opt-in external pure-OSS web scouting** deferred to **Phase 7D** | Phase 7B `run_curation_workflow.py` mines only internal signals (122 active articles, thin categories, Reading Trails, `reviews/` deferred items, `archive/` gaps) plus user-supplied thoughts/URLs; external web scouting is deferred to Phase 7D based on time |
| **3. Human-in-the-Loop Pick Policy** | **Strict curation-only boundary** | `curate_ideas` strictly curates, deduplicates, scores, and prepares briefs—and **never** creates an article or invokes [`create_article`](../.agent/skills/create_article/SKILL.md) until you explicitly `pick` an idea |

---

## 10. Technical Architect Verification Adjustments (Applied December 5, 2026)

During Technical Architect pre-implementation verification against [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py), [`verify_links.sh`](../verify_links.sh), [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py), and [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py), five hardening refinements were applied:

1. **Nullable Union & `minLength` Support in `validate_against_schema()`:** Extended [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) to validate Draft-07 union lists (such as `["string", "null"]` / `["number", "null"]`) and string `minLength` constraints while keeping 100% backward compatibility across existing schemas.
2. **Zero-Clock Deterministic `render_ideas_readme()`:** Prevented Check 10 time-bomb drift by making `render_ideas_readme(backlog)` a pure function of [`ideas/backlog.json`](../ideas/backlog.json) (`updated_date`) with zero `date.today()` calls inside the renderer; `>60`-day staleness is computed dynamically only in `--list` / `--triage-report`.
3. **Repo-Relative POSIX Paths in JSON vs. `ideas/`-Relative Markdown Links:** Standardized `related_articles[]`, `brief_path`, and `published_article_path` in JSON payloads as repo-relative paths (`articles/<category>/<slug>.md`), rendered as `../articles/...` and `briefs/...` inside [`ideas/README.md`](../ideas/README.md).
4. **Atomic `in_progress` Ordering for Closed-Loop `pick` → `create_article`:** [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) ensures picked `ready` ideas transition to `in_progress` in Stage 1 prior to `reconcile_indexes.py` + Check 10 execution, and invokes `manage_ideas.py --mark-published` only after `reconcile_indexes.py` exits `0`.
5. **Dual-Asset Licensing & Governance Parity:** Added `ideas/` to the CC BY 4.0 written-content scope in [`README.md`](../README.md) and aligned Checks 1–10 references across [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md), [`.agent/skills/README.md`](../.agent/skills/README.md), and [`plan/README.md`](./README.md).

---

**Next Document:** [06 — Article Lifecycle Triage, Rewrite & Supersession Plan](./06-article-lifecycle-triage-and-supersession-plan.md)
