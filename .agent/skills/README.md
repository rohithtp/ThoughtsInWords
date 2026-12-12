# ThoughtsInWords Agent Skills Directory

Control plane for **ThoughtsInWords** ([Root](../../README.md) | [Articles](../../articles/README.md) | [Ideas](../../ideas/README.md) | [Triage](../../triage/README.md) | [Reviews](../../reviews/README.md) | [Archive](../../archive/README.md) | [Changelog](../../articles/CHANGELOG.md) | [Rules](../rules/AGENTS.md)).

`.agent/skills/` houses **10 skills** governed by [`.agent/rules/AGENTS.md`](../rules/AGENTS.md) (Invariants 1–5), typed via [`pyrightconfig.json`](../../pyrightconfig.json), and managed via [`pyproject.toml`](../../pyproject.toml) / [`requirements.txt`](../../requirements.txt): thin `SKILL.md` routers, `run_workflow` subagents, **17 JSON schemas** in [`schemas.py`](./review_article/scripts/schemas.py), Python engines via [`run_python.sh`](./organize_readme/scripts/run_python.sh), and [`verify_links.sh`](../../verify_links.sh) (Checks 1–11) gating `jj` publication.

---

## 1. Technical & AI Architect Assessment (`0–10` Scale)

### 1.1 Scale Required Across AI & Technical System Parameters (`0–10`)

> **Scale Anchors (`0–10`, Control-Plane System Scope):** `0.0–3.9` Low (single-pass / local), `4.0–6.9` Moderate (progressive disclosure / scoped), `7.0–10.0` High (multi-agent fan-out, high blast radius, strict cross-file invariants). All rows evaluate the live control plane itself.

| # | Architectural Parameter | Scale | Scope & Engineering Rationale |
| :-: | :--- | :---: | :--- |
| **1** | **Discovery & Context Window** | `5.5` | Thin routing (`AGENTS.md` + 10 `SKILL.md` headers) is `~2.5`; full comprehension spans **17 Markdown files** (`1,342` lines / `~107 KB`) + **12 scripts** (`10,827` lines / `~475 KB`), requiring progressive disclosure (`~6.5`). |
| **2** | **Agentic Compute & Orchestration** | `8.0` | Single-turn routing, peaking at `8.0` at runtime across parallel scouts/reviewers/analysts and disjoint-target content/retirement subagents. |
| **3** | **State Mutation & Blast Radius** | `8.0` | Cross-repo blast radius across articles, archives, singleton indexes, ledgers, and `jj` bookmarks—partitioned by `verify_*_mutation()` and single-writer engines. |
| **4** | **DAG & Dependency Coupling** | `8.5` | Schema-driven DAG: `curate_ideas` → `create_article`, `triage_articles` → `retire`/`review`/`update`/`simplify`, converging on `reconcile_indexes.py`. |
| **5** | **Governance & Invariant Scale** | `9.5` | Centralized Invariants 1–5 (`AGENTS.md`), 12-param rubric, Hybrid Window `[NEW]`/`[UPDATED]` exclusivity, Check 10 & Check 11 invariants. |
| **6** | **Verification & Deterministic Gate** | `9.5` | High verification demand to prevent broken links, badge drift, and invalid JSON handoffs—enforced by [`verify_links.sh`](../../verify_links.sh) (Checks 1–11) and 10 `--self-test` gates. |
| **7** | **Dual-Audience Ergonomics** | `8.0` | Serves **human maintainers** (workflows, governance, VCS) and **AI agents** (intent routing, preconditions, schema handoffs). |
| **8** | **Maintenance & Drift Prevention** | `7.5` | Syncing 10 skills, 12 scripts, 17 schemas, 11 checks, and 7 plans creates drift risk, mitigated by centralized rules and single-writer engines. |

### 1.2 Architectural Maturity Scorecard (`0–10`)

#### Multi-Agent & Workflow-Orchestrated Skills (5 Dimensions)

| Skill | Det | Inv | Orch | Ver | Safe | Comp | Key Architectural Observation |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| [`review_article`](./review_article/SKILL.md) | `10.0` | `9.9` | `9.9` | `9.9` | `9.8` | **`9.9`** | 5-stage `run_review_workflow.py` (`r_reader`/`r_sme`/`r_arch`, batch, anti-inflation, Stage 3 gate). |
| [`organize_readme`](./organize_readme/SKILL.md) | `9.9` | `9.9` | `9.6` | `9.9` | `9.8` | **`9.8`** | Single-writer `reconcile_indexes.py` (`INDEX_HANDOFF_SCHEMA`, reciprocals, `archive/`, Checks 1–11). |
| [`retire_article`](./retire_article/SKILL.md) | `9.7` | `9.8` | `9.6` | `9.9` | `9.6` | **`9.7`** | 4-stage `run_retire_workflow.py` (`archive`/`supersede`, sibling rewiring, Check 9). |
| [`create_article`](./create_article/SKILL.md) | `9.6` | `9.6` | `9.6` | `9.8` | `9.4` | **`9.6`** | Scoped `run_content_workflow.py` (`mode="create"`, `idea_id`, `verify_article_mutation()`). |
| [`update_article`](./update_article/SKILL.md) | `9.6` | `9.6` | `9.5` | `9.8` | `9.5` | **`9.6`** | Scoped `run_content_workflow.py` (`mode="update"`, immutable `**Date:**`, 100% links, reciprocals). |
| [`simplify_article`](./simplify_article/SKILL.md) | `9.6` | `9.6` | `9.5` | `9.8` | `9.5` | **`9.6`** | Batch (`workspace: "inherit"` over disjoint targets) `run_content_workflow.py` (`mode="simplify"`). |
| [`curate_ideas`](./curate_ideas/SKILL.md) | `9.5` | `9.6` | `9.5` | `9.5` | `9.6` | **`9.5`** | `manage_ideas.py` + scouts (`run_curation_workflow.py`), Check 10, `pick` → `create_article` (7D deferred). |
| [`triage_articles`](./triage_articles/SKILL.md) | `9.5` | `9.6` | `9.4` | `9.5` | `9.5` | **`9.5`** | `manage_triage.py` + 2 analysts (`run_triage_workflow.py`), `content_sha256` exemptions, Check 11. |
| [`revaluate_garden`](./revaluate_garden/SKILL.md) | `9.6` | `9.5` | `8.5` | `9.8` | `9.8` | **`9.4`** | 4-stage drift audit (`scan_garden_drift.py`, `revaluation-checklist.md`, `<details>` baselines). |

#### Atomic / Procedural Skills (4 Dimensions — Orch Not Applicable)

*Serial single-step VCS operations on singleton state; multi-agent fan-out is intentionally omitted (Comp averages Det, Inv, Ver, Safe).*

| Skill | Det | Inv | Ver | Safe | Comp | Key Architectural Observation |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| [`commit_and_push`](./commit_and_push/SKILL.md) | `9.6` | `9.2` | `9.9` | `9.4` | **`9.5`** | Guarded `jj` via `prepare_commit.sh` (`--verify-only`/`--skip-verify`, `@`/bookmark guards, Checks 1–11). |

> Historical upgrade trails live in [Plan 01](../../plan/01-skills-capability-and-scale-assessment.md).

---

## 2. End-to-End Agentic Workflow & Skill Topology

```mermaid
flowchart TD
    User["User Intent"] --> Route{"Route to Skill"}

    Route -->|"Capture / scout ideas"| Curate["curate_ideas"]
    Route -->|"Triage articles"| Triage["triage_articles"]
    Route -->|"New topic / URL"| Create["create_article"]
    Route -->|"Expand / revise"| Update["update_article"]
    Route -->|"Reformat prose"| Simplify["simplify_article"]
    Route -->|"Audit quality"| Review["review_article"]
    Route -->|"Retire / supersede"| Retire["retire_article"]
    Route -->|"Revaluate identity"| Revaluate["revaluate_garden"]
    Route -->|"Repair index"| Organize["organize_readme"]
    Route -->|"Publish"| Push["commit_and_push"]

    Curate -->|"scout / enrich"| CurateWF["run_curation_workflow.py"]
    CurateWF -->|"IDEA_SCOUT_RESULT_SCHEMA"| IdeasEngine["manage_ideas.py"]
    Curate -->|"capture / list / park / merge / reject"| IdeasEngine
    IdeasEngine -->|"backlog.json + README.md"| IdeasStore["ideas/ Backlog"]
    IdeasStore -->|"IDEA_PICK_HANDOFF_SCHEMA"| Create

    Triage -->|"analyze"| TriageWF["run_triage_workflow.py"]
    TriageWF -->|"TRIAGE_VERDICT_SCHEMA"| TriageEngine["manage_triage.py"]
    Triage -->|"scan / list / exempt / defer"| TriageEngine
    TriageEngine -->|"queue.json + README.md"| TriageStore["triage/ Ledger"]
    TriageStore -->|"TRIAGE_PICK_HANDOFF_SCHEMA"| Retire & Review & Update & Simplify

    Create & Update & Simplify -->|"create / update / simplify"| ContentWF["run_content_workflow.py"]
    ContentWF -->|"verify_article_mutation()"| ContentGate{"Pre-Handoff Gate"}
    ContentWF -.->|"chain_review=True"| Review

    Retire -->|"archive / supersede"| RetireWF["run_retire_workflow.py"]
    RetireWF -->|"verify_retirement_mutation()"| RetireGate{"Archival Gate"}
    RetireWF -.->|"chain_review=True"| Review

    subgraph FanOut["review_article: run_review_workflow.py"]
        Reviewer["Stage 1 & 4 Handles (Reader, SME, Arch)"]
        Remediator["Stage 2 & 3 Remediator + Stage 3 Gate"]
        Reviewer -->|"BEFORE_SCORECARD"| Remediator
        Remediator -->|"AFTER_SCORECARD + Check 7"| Reviewer
    end

    Review --> FanOut
    ContentGate -->|"INDEX_HANDOFF_SCHEMA"| Sync["reconcile_indexes.py"]
    ContentGate -.->|"published / resolved"| IdeasEngine & TriageEngine
    RetireGate -->|"INDEX_HANDOFF_SCHEMA (Retired)"| Sync
    RetireGate -.->|"resolved"| TriageEngine
    FanOut -->|"INDEX_HANDOFF_SCHEMA"| Sync
    FanOut -.->|"resolved"| TriageEngine
    Revaluate -->|"scan_garden_drift.py + sync"| Gate
    Organize --> Sync

    Sync --> Gate["verify_links.sh (Checks 1-11)"]
    IdeasEngine & TriageEngine --> Gate
    Gate -->|"Exit 0"| Push
    Gate -->|"Errors"| Organize
    Push -->|"prepare_commit.sh -> jj"| Remote["jj git push"]
    Push -->|"Fail"| Organize
```

---

## 3. Skills Capability Directory

| Skill | Trigger Intents | Mutated Targets | Verification Gate |
| :--- | :--- | :--- | :--- |
| [**Curate Ideas**](./curate_ideas/SKILL.md) | "capture idea", "scout gaps", "pick IDEA-XXX" | `ideas/backlog.json`, `ideas/README.md`, `ideas/briefs/*.md` | `manage_ideas.py --verify`, Check 10 |
| [**Triage Articles**](./triage_articles/SKILL.md) | "scan articles", "triage queue", "pick/exempt" | `triage/queue.json`, `triage/README.md` | `manage_triage.py --verify`, Check 11 |
| [**Create Article**](./create_article/SKILL.md) | "create article", "summarize [URL]" | `articles/<category>/<slug>.md` | `verify_article_mutation()`, sync |
| [**Update Article**](./update_article/SKILL.md) | "update article", "expand", "revise" | Existing article + reciprocal siblings | `verify_article_mutation()`, sync |
| [**Simplify Article**](./simplify_article/SKILL.md) | "simplify article", "clean format" | Article(s) via `workspace: "inherit"` | 100% link retention, sync |
| [**Review Article**](./review_article/SKILL.md) | Quality audit, `0–10` review | Article(s), `reviews/<category>/<slug>-review.md` | Stage 3 gate, Check 7, sync |
| [**Retire Article**](./retire_article/SKILL.md) | "retire", "archive", "supersede" | `archive/...`, rewired siblings, replacement | `verify_retirement_mutation()`, Check 9 |
| [**Revaluate Garden**](./revaluate_garden/SKILL.md) | "revaluate garden", "audit drift" | `README.md`, `articles/README.md`, rubric, `plan/04` | `scan_garden_drift.py`, Checks 1–11 |
| [**Organize README**](./organize_readme/SKILL.md) | "organize readme", "fix links" | Root/category/review/archive READMEs, `CHANGELOG.md` | `reconcile_indexes.py`, Checks 1–11 |
| [**Commit & Push**](./commit_and_push/SKILL.md) | Save and push working copy | `jj` description, bookmark (`main`), remote | `prepare_commit.sh` (Checks 1–11) |

### 3.1 [Curate Ideas (`curate_ideas`)](./curate_ideas/SKILL.md)
* Uses [`curation-rubric.md`](./curate_ideas/references/curation-rubric.md), [`manage_ideas.py`](./curate_ideas/scripts/manage_ideas.py), and [`run_curation_workflow.py`](./curate_ideas/scripts/run_curation_workflow.py) to deduplicate, score (`compute_idea_score()`), maintain [`ideas/backlog.json`](../../ideas/backlog.json) + [`ideas/README.md`](../../ideas/README.md) (`ready <= 15`), and hand off on human `pick` (`create_article`; 7D deferred).

### 3.2 [Triage Articles (`triage_articles`)](./triage_articles/SKILL.md)
* Uses [`triage-rubric.md`](./triage_articles/references/triage-rubric.md), [`manage_triage.py`](./triage_articles/scripts/manage_triage.py), and [`run_triage_workflow.py`](./triage_articles/scripts/run_triage_workflow.py) to scan `articles/` for Invariant 1/LLM-leak/stub/overlap signals into [`triage/queue.json`](../../triage/queue.json) + [`triage/README.md`](../../triage/README.md) (`content_sha256` exemptions, human `pick` → `--resolve`).

### 3.3 [Create Article (`create_article`)](./create_article/SKILL.md)
* Classifies into `articles/<category>/<kebab-case-slug>.md` via [`run_content_workflow.py`](./create_article/scripts/run_content_workflow.py) (`mode="create"`, `idea_id` handoff), checks Invariants 1–3 via `verify_article_mutation()`, optionally chains `review_article`, and emits `"Added"`.

### 3.4 [Update Article (`update_article`)](./update_article/SKILL.md)
* Runs `mode="update"` via `run_content_workflow.py`, preserving `**Date:**`, updating `**Last Updated:**`, prepending `## Changelog`, enforcing Invariant 1 and 100% link retention, and emitting `"Updated"` with `reciprocal_articles_touched`.

### 3.5 [Simplify Article (`simplify_article`)](./simplify_article/SKILL.md)
* Runs single/batch (`article_paths`, `workspace: "inherit"`) structural cleanup (`mode="simplify"`) via `run_content_workflow.py`, aborting on any dropped link (`extract_markdown_links()`) and emitting `"Simplified"`.

### 3.6 [Review and Verify Article (`review_article`)](./review_article/SKILL.md)
* 5-stage [`run_review_workflow.py`](./review_article/scripts/run_review_workflow.py) using [`rubric-and-repo-alignment.md`](./review_article/references/rubric-and-repo-alignment.md), [`report-template.md`](./review_article/resources/report-template.md), and [`schemas.py`](./review_article/scripts/schemas.py): read-only handles → scoped `Article Remediator` + Stage 3 gate → anti-inflation clamp + Check 7 report → `reconcile_indexes.py`.

### 3.7 [Retire and Archive Article (`retire_article`)](./retire_article/SKILL.md)
* 4-stage `archive`/`supersede` pipeline via [`run_retire_workflow.py`](./retire_article/scripts/run_retire_workflow.py): `Retirement Auditor`, optional pure-OSS replacement, move to `archive/<category>/<slug>.md` with Invariant 5 metadata + sibling link rewiring, `verify_retirement_mutation()`, and `reconcile_indexes.py`.

### 3.8 [Revaluate Digital Garden (`revaluate_garden`)](./revaluate_garden/SKILL.md)
* Audits narrative, deviation, and archival drift via [`scan_garden_drift.py`](./revaluate_garden/scripts/scan_garden_drift.py) and [`revaluation-checklist.md`](./revaluate_garden/references/revaluation-checklist.md), preserving superseded baselines in `<details>` blocks and gating on `--dry-run` + `verify_links.sh`.

### 3.9 [Organize README (`organize_readme`)](./organize_readme/SKILL.md)
* Sole single-writer for singleton indexes and `articles/CHANGELOG.md` via [`run_python.sh`](./organize_readme/scripts/run_python.sh) and [`reconcile_indexes.py`](./organize_readme/scripts/reconcile_indexes.py): expands reciprocals, computes `[NEW]` / top-5 `[UPDATED]` parity, self-heals paths, and runs `verify_links.sh`.

### 3.10 [Commit and Push with JJ (`commit_and_push`)](./commit_and_push/SKILL.md)
* Phase 1 runs [`prepare_commit.sh`](./commit_and_push/scripts/prepare_commit.sh) (`verify_links.sh` Checks 1–11 before `jj describe` / `jj bookmark set`); Phase 2 runs `jj git push --bookmark <bookmark>` only after Phase 1 exits `0`.

---

## 4. Cross-Skill Governance & Verification Gate

Rules live in [`.agent/rules/AGENTS.md`](../rules/AGENTS.md); mutation gates in [`schemas.py`](./review_article/scripts/schemas.py); index writes in [`reconcile_indexes.py`](./organize_readme/scripts/reconcile_indexes.py).

| Invariant | Contract Summary | Source |
| :--- | :--- | :--- |
| **1** | Pure OSI open-source systems only; requires `Scope & Licensing Note` callout. | [`.agent/rules/AGENTS.md`](../rules/AGENTS.md) |
| **2** | Strict `articles/<category>/<kebab-case>.md` and `reviews/<category>/<kebab-case>-review.md` layout. | [`.agent/rules/AGENTS.md`](../rules/AGENTS.md) |
| **3** | Immutable `**Date:**`, `**Last Updated:**`, optional `**Review:**`, bottom order (`Related Articles` → `References` → `Changelog`). | [`.agent/rules/AGENTS.md`](../rules/AGENTS.md) |
| **4** | Hybrid Window `[NEW]` (`min(5, max(3, count_7d))`), `[UPDATED]` (`<= 5`, exclusive), 1-to-1 README & `CHANGELOG.md` parity. | [`.agent/rules/AGENTS.md`](../rules/AGENTS.md) |
| **5** | Archival to `archive/<category>/<slug>.md`, preserved `**Date:**`, `**Status:**`/`**Retired:**`, zero broken inbound refs. | [`.agent/rules/AGENTS.md`](../rules/AGENTS.md) |

**Automated Checks ([`verify_links.sh`](../../verify_links.sh)):**
* **Checks 1–4:** Index/cross-links resolve, zero orphans, zero empty dirs, `kebab-case.md`.
* **Checks 5–7:** `[NEW]`/`[UPDATED]` parity, revision dates, `reviews/README.md` sync, bidirectional links, `0–10` scorecards.
* **Check 8:** Python manifests, `py_compile` + `--self-test` across all 10 engines via [`run_python.sh`](./organize_readme/scripts/run_python.sh), and control-plane/plan links.
* **Checks 9–11:** `archive/` Invariant 5 integrity, `ideas/` parity (`manage_ideas.py --verify`), and `triage/` parity (`manage_triage.py --verify`).

---

## 5. Directory Structure

```text
.agent/
├── rules/AGENTS.md  # Governance invariants (1-5)
└── skills/
    ├── README.md  # Control-plane index
    ├── commit_and_push/
    │   ├── SKILL.md  # jj publication router
    │   └── scripts/prepare_commit.sh  # Pre-push gate & stager
    ├── create_article/
    │   ├── SKILL.md  # Router -> run_content_workflow.py
    │   └── scripts/run_content_workflow.py  # create/update/simplify
    ├── curate_ideas/
    │   ├── SKILL.md  # Router -> manage_ideas & workflow
    │   ├── references/curation-rubric.md  # 0-10 rubric & Invariant 1
    │   └── scripts/
    │       ├── manage_ideas.py  # Backlog engine & Check 10
    │       └── run_curation_workflow.py  # Internal parallel scouts
    ├── organize_readme/
    │   ├── SKILL.md  # Single-writer index/CHANGELOG skill
    │   └── scripts/
    │       ├── run_python.sh  # uv-first / pip-fallback runner
    │       └── reconcile_indexes.py  # Index, archive & verify engine
    ├── retire_article/
    │   ├── SKILL.md  # Router -> run_retire_workflow.py
    │   └── scripts/run_retire_workflow.py  # 4-stage archival engine
    ├── revaluate_garden/
    │   ├── SKILL.md  # Garden identity & drift revaluation
    │   ├── references/revaluation-checklist.md
    │   └── scripts/scan_garden_drift.py  # Drift telemetry + --self-test
    ├── review_article/
    │   ├── SKILL.md  # Trigger -> run_review_workflow.py
    │   ├── references/rubric-and-repo-alignment.md
    │   ├── resources/report-template.md
    │   └── scripts/
    │       ├── schemas.py  # 17 schemas, gates & Check 7
    │       └── run_review_workflow.py  # Stateful review pipeline
    ├── simplify_article/SKILL.md  # Router -> run_content_workflow.py
    ├── triage_articles/
    │   ├── SKILL.md  # Router -> manage_triage & workflow
    │   ├── references/triage-rubric.md  # 0-10 urgency & exemptions
    │   └── scripts/
    │       ├── manage_triage.py  # Pre-scanner, ledger & Check 11
    │       └── run_triage_workflow.py  # 2 parallel analysts
    └── update_article/SKILL.md  # Router -> run_content_workflow.py
```

---

## 6. Architectural Plans & Roadmap (`plan/`)

* **[Plans Index](../../plan/README.md):** Phases 1–9 overview & Pure Hybrid Control Plane.
* **[Plan 01 — Capability & Scale](../../plan/01-skills-capability-and-scale-assessment.md):** Prompt audit, 8-param scale & 10-skill scorecard.
* **[Plan 02 — Skills-to-Agents](../../plan/02-skills-to-agents-evaluation-and-architecture.md):** ROI, Option A/B/H/C matrices & hybrid topology.
* **[Plan 03 — Phased Migration](../../plan/03-phased-migration-execution-plan.md):** Phases 1–9 (1–7C, 8A–8C, 9 W1 done), Checks 1–11.
* **[Plan 04 — Garden Revaluation](../../plan/04-garden-identity-evolution-and-revaluation-plan.md):** Drift audit, `<details>` history, `revaluate_garden`.
* **[Plan 05 — Idea Curation](../../plan/05-idea-curation-agent-and-skill-plan.md):** Phase 7A–7C `curate_ideas`, `ideas/`, Check 10, `pick`.
* **[Plan 06 — Article Triage](../../plan/06-article-lifecycle-triage-and-supersession-plan.md):** Phase 8A–8C `triage_articles`, `triage/`, Check 11, `--resolve`.
* **[Plan 07 — Scale Recalibration](../../plan/07-skills-readme-scale-recalibration-and-remediation-plan.md):** `< 5` audit, `.agent/` baseline, `HP-1`–`4` & `MP-1`–`4`.
* **[Plan 08 — Control-Plane Hardening](../../plan/08-control-plane-hardening-and-correctness-plan.md):** Phase 9 `P0`–`P1` (`fsync`, `flock`, traversal, sanitization, Draft-07).
