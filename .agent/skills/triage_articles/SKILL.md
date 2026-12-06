---
name: Triage Articles
description: Deterministically pre-scan existing active articles, classify flagged candidates via read-only semantic analysts (supersede, archive, consolidate, rewrite, metadata_hygiene, or exempt), maintain the public triage/ ledger with content_sha256 exemption memory, and hand off human-picked items into execution skills.
---

# Triage Articles

This skill manages the existing-article lifecycle maintenance & supersession layer of **ThoughtsInWords** ([`triage/README.md`](../../../triage/README.md) & [`triage/queue.json`](../../../triage/queue.json)), pairing a zero-LLM deterministic static pre-scanner with two read-only parallel semantic analysts to prioritize **Invariant 1**, structural, overlap, and metadata remediation across `articles/`.

> **Strict Human-in-the-Loop Boundary:** `triage_articles` **never** retires, archives, edits, or deletes any active article autonomously. Transitions from `queued` → `in_progress` → `resolved` occur **only** on an explicit human `pick` routed into [`retire_article`](../retire_article/SKILL.md), [`review_article`](../review_article/SKILL.md), [`update_article`](../update_article/SKILL.md), or [`simplify_article`](../simplify_article/SKILL.md).

---

## Supporting Artifacts

* Deterministic pre-scanner & single-writer queue engine: [`scripts/manage_triage.py`](./scripts/manage_triage.py)
* Read-only parallel semantic triage orchestrator: [`scripts/run_triage_workflow.py`](./scripts/run_triage_workflow.py)
* Weighted `0–10` urgency rubric, static signals & exemption rules: [`references/triage-rubric.md`](./references/triage-rubric.md)
* Shared JSON Schemas & `compute_triage_score()`: [`schemas.py`](../review_article/scripts/schemas.py)

---

## Operating Modes

### 1. `scan` — Deterministic Static Corpus Sweep

When the user asks to "scan articles for rewrites, supersession, or metadata drift", run [`manage_triage.py`](./scripts/manage_triage.py) via [`run_python.sh`](../organize_readme/scripts/run_python.sh):

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --scan
```

* Sweeps all `articles/**/*.md` deterministically for Invariant 1 signals, LLM chat leaks, broken/missing H1s, missing/ISO dates, YAML frontmatter, `<450w` stubs, year-stamped slugs, and title overlaps.
* Respects `exempt` and `deferred` `content_sha256` locks (pass `--force-rescan` only if explicitly requested to reopen locked items).
* Atomically updates [`triage/queue.json`](../../../triage/queue.json) and deterministically renders [`triage/README.md`](../../../triage/README.md).

### 2. `analyze` — Semantic Classification Over Flagged Shortlist

When `detected` items exist (or the user asks to "classify flagged articles" / "run semantic triage"), execute [`run_triage_workflow.py`](./scripts/run_triage_workflow.py) via `run_workflow`:

```python
run_workflow(
    Script=(
        "import runpy\n"
        "mod = runpy.run_path('.agent/skills/triage_articles/scripts/run_triage_workflow.py', init_globals=globals())\n"
        "await mod['run_pipeline'](globals())\n"
    ),
    Args={"only_status": "detected"},
    Description="Run read-only parallel semantic triage on flagged article shortlist",
)
```

* Spawns two read-only parallel analysts (`Sovereignty & Invariant Auditor` + `Overlap, Depth & Rewrite Analyst`) emitting `TRIAGE_ANALYSIS_RESULT_SCHEMA`, merges domain-authoritative scores, computes `urgency_score` via `compute_triage_score()`, and commits `queued` / `triaged` / `exempt` updates via `manage_triage.py`.

### 3. `list` / `recommend` — Surface Ranked Remediation Candidates

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --list --status queued
```

*(Supports `--disposition <supersede|archive|consolidate|rewrite|metadata_hygiene|exempt>`, `--category <cat>`, and `--format json`.)*

### 4. `pick` — Explicit Human Editorial Selection → Execution Skill

Only when the user explicitly says *"pick TRIAGE-XXX"*, *"supersede TRIAGE-XXX"*, or *"rewrite TRIAGE-XXX"*:

1. Transition `queued` → `in_progress` and emit `TRIAGE_PICK_HANDOFF_SCHEMA`:
   ```bash
   bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --pick TRIAGE-001
   ```
2. Invoke the target skill workflow passing `"triage_id": "TRIAGE-001"` alongside `execution_args`:
   * `supersede` / `archive` → [`run_retire_workflow.py`](../retire_article/scripts/run_retire_workflow.py)
   * `rewrite` → [`run_review_workflow.py`](../review_article/scripts/run_review_workflow.py)
   * `consolidate` / `metadata_hygiene` → [`run_content_workflow.py`](../create_article/scripts/run_content_workflow.py) (`+ run_retire_workflow.py` if superseding a duplicate)

### 5. `exempt` / `defer` — Persistent Exemption Memory & Parking

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py \
  --exempt TRIAGE-035 --reason "Intentional critique of proprietary lock-in; aligned with Pillar 3."
```

*(Use `--defer TRIAGE-XXX --reason "..."` to park a queued item for a later wave.)*

### 6. `resolve` — Post-Reconcile Completion Callback

Invoked automatically by [`run_retire_workflow.py`](../retire_article/scripts/run_retire_workflow.py), [`run_review_workflow.py`](../review_article/scripts/run_review_workflow.py), or [`run_content_workflow.py`](../create_article/scripts/run_content_workflow.py) **only after** [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py) and `verify_links.sh` succeed:

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py \
  --resolve TRIAGE-001 --resolution-ref archive/ai/antigravity-with-stitch.md
```

---

## Verification Gates

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --self-test
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/run_triage_workflow.py --self-test
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --verify
bash verify_links.sh
```
