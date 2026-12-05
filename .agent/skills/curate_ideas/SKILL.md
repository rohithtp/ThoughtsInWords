---
name: Curate Ideas
description: Capture, internally scout, deduplicate, score (0-10), and triage upstream article ideas in ideas/backlog.json while keeping human editorial selection strictly in the loop before create_article runs.
---

# Curate Ideas

This skill manages the upstream **Idea Curation** layer of **ThoughtsInWords** ([`ideas/README.md`](../../../ideas/README.md) & [`ideas/backlog.json`](../../../ideas/backlog.json)), converting raw sparks, user URLs, and internal repository gap signals into deduplicated, **Invariant 1**–screened, deterministically scored article briefs.

> **Strict Human-in-the-Loop Boundary:** `curate_ideas` **never** creates an article or invokes [`create_article`](../create_article/SKILL.md) autonomously. Promotion from `ready` → `in_progress` → `published` occurs **only** on an explicit user `pick`.
>
> **Phases 7A–7C Scope:** Scouting defaults strictly to **internal-only repository mining** (`articles/`, Reading Trails, `reviews/` `Deferred` items, `archive/` gaps) plus manual user captures/URLs. Opt-in external pure-OSS web scouting (`web_scout`) is deferred to **Phase 7D**.

---

## Supporting Artifacts

* Deterministic single-writer backlog engine: [`scripts/manage_ideas.py`](./scripts/manage_ideas.py)
* Internal-only read-only scout/enrich orchestrator: [`scripts/run_curation_workflow.py`](./scripts/run_curation_workflow.py)
* Weighted `0–10` rubric & Invariant 1 screening rules: [`references/curation-rubric.md`](./references/curation-rubric.md)
* Shared JSON Schemas & `compute_idea_score()`: [`schemas.py`](../review_article/scripts/schemas.py)

---

## Operating Modes

### 1. `capture` — Save a Spark or URL to `inbox`

When the user asks to save a thought, topic, or URL for later, run [`manage_ideas.py`](./scripts/manage_ideas.py) via [`run_python.sh`](../organize_readme/scripts/run_python.sh):

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py \
  --capture --title "<Idea Title>" --category <category> \
  --thesis "<1-2 sentence thesis>" --angle "<Why it fits ThoughtsInWords>" \
  --source-url "<https://...>"
```

* Automatically checks exact slug collisions and title similarity (`>= 0.72`) against `articles/`, `archive/`, and `ideas/backlog.json`. If a strong overlap exists with an active article, recommend [`update_article`](../update_article/SKILL.md) (`merge`) instead of creating a duplicate.
* Atomically updates [`ideas/backlog.json`](../../../ideas/backlog.json) and deterministically renders [`ideas/README.md`](../../../ideas/README.md).

### 2. `scout` — Internal-Only Parallel Repo Gap Mining

When the user asks to "scout new article ideas" or "find garden gaps", run [`run_curation_workflow.py`](./scripts/run_curation_workflow.py) (`mode="scout"`) via `run_workflow`:

```python
run_workflow(
    Script=(
        "import runpy\n"
        "mod = runpy.run_path('.agent/skills/curate_ideas/scripts/run_curation_workflow.py', init_globals=globals())\n"
        "await mod['run_pipeline'](globals())\n"
    ),
    Args={"mode": "scout"},
    Description="Run internal-only read-only idea scouting workflow",
)
```

* Spawns two read-only parallel scouts (`Garden Gap Analyst` + `Audit & Archive Miner`) emitting `IDEA_SCOUT_RESULT_SCHEMA`, then deduplicates and ingests non-duplicate candidates into `inbox` via `manage_ideas.py`.

### 3. `triage` / `enrich` — Invariant 1 Screening, Cross-Links & `0–10` Scoring

To check stale (`>60` days) or unscreened items first:

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --triage-report
```

To enrich and score `inbox`/`incubating` ideas using [`references/curation-rubric.md`](./references/curation-rubric.md):

```python
run_workflow(
    Script=(
        "import runpy\n"
        "mod = runpy.run_path('.agent/skills/curate_ideas/scripts/run_curation_workflow.py', init_globals=globals())\n"
        "await mod['run_pipeline'](globals())\n"
    ),
    Args={"mode": "enrich"},
    Description="Enrich, Invariant-1 screen, and deterministically score backlog ideas",
)
```

* Computes `priority_score` deterministically via `compute_idea_score()`, promotes qualifying items (`>= 7.5` + `verified`/`not_applicable`) to `ready` (enforcing the soft queue cap of `15`), and rejects `blocked_proprietary` proposals under **Invariant 1**.

### 4. `recommend` / `list` — Surface Top-Ranked Pickable Ideas

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --list --status ready
```

*(Supports optional `--category <cat>`, `--effort <tier>`, `--show-stale`, and `--format json`.)*

### 5. `pick` — Explicit Human Editorial Selection → [`create_article`](../create_article/SKILL.md)

Only when the user explicitly says *"pick IDEA-XXX"* or *"write an article from IDEA-XXX"*:

1. Transition `ready` → `in_progress` and emit `IDEA_PICK_HANDOFF_SCHEMA`:
   ```bash
   bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --pick IDEA-001
   ```
2. Invoke [`create_article`](../create_article/SKILL.md) via [`run_content_workflow.py`](../create_article/scripts/run_content_workflow.py) passing `"idea_id": "IDEA-001"` (and optional `"idea_brief"`). `run_content_workflow.py` automatically marks the idea `published` with its verified `articles/<category>/<slug>.md` path after [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py) and `verify_links.sh` exit `0`.

### 6. `park` / `merge` / `reject` — Explicit Dispositions

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py \
  --merge IDEA-005 --reason "Overlaps existing essay; expand via update_article instead."
```

*(Use `--park <ID> --reason "..."` to defer, or `--reject <ID> --reason "..." [--blocked-proprietary]` to close.)*

---

## Verification Gates

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --self-test
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/run_curation_workflow.py --self-test
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --verify
bash verify_links.sh
```
