---
name: Retire and Archive Article
description: Audit, archive, or supersede an active article into archive/<category>/<slug>.md while rewiring inbound links, Reading Trails, historical CHANGELOG references, and archive/README.md via single-writer index reconciliation.
---

# Retire and Archive Article

This skill orchestrates the governed retirement and archival lifecycle (**Invariant 5** in [`.agent/rules/AGENTS.md`](../../rules/AGENTS.md)) for any active article in **ThoughtsInWords**. Backed by [`run_retire_workflow.py`](./scripts/run_retire_workflow.py), [`schemas.py`](../review_article/scripts/schemas.py) (`RETIREMENT_AUDIT_SCHEMA`, `RETIREMENT_RESULT_SCHEMA`, `verify_retirement_mutation()`), and the single-writer reconciler [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py), it ensures retired articles move cleanly out of `articles/` without breaking any internal links, Reading Trails, review reports, or historical changelog records.

## Primary Execution Path (`run_workflow`)

Run the 4-stage retirement workflow via `run_workflow`:

```python
run_workflow(
    Script=(
        "import runpy\n"
        "mod = runpy.run_path('.agent/skills/retire_article/scripts/run_retire_workflow.py', init_globals=globals())\n"
        "await mod['run_pipeline'](globals())\n"
    ),
    Args={
        "mode": "supersede",  # "archive" or "supersede"
        "article_path": "articles/<category>/<legacy-slug>.md",
        "replacement_path": "articles/<category>/<new-slug>.md",  # required when mode="supersede"
        "retirement_reason": "Superseded by pure open-source replacement (Invariant 1).",
        "triage_id": "TRIAGE-001",  # optional: marks triage item resolved after Checks 1-11
        "auditor_type": "research",  # default read-only sandbox (or "self")
        "chain_review": False,  # optional: chain run_review_workflow.py on replacement_path
    },
    Description="Run 4-stage governed article retirement and archival workflow",
)
```

### Pipeline Stages Executed by `run_retire_workflow.py`

1. **Stage 1 — Read-Only Retirement & Concept Audit (`RETIREMENT_AUDIT_SCHEMA`):**
   * Launches a read-only `Retirement Auditor` agent that inspects the target article, extracts core concepts and pure-OSS alignment mappings, and scans the repository for every inbound `.md` link across `articles/`, `articles/README.md` Reading Trails, and paired `reviews/<category>/<slug>-review.md` reports.
2. **Stage 2 — Optional Replacement Authoring (`mode="supersede"` only, skipped if `replacement_path` already exists):**
   * Authors `replacement_path` using the Stage 1 Core Concept Brief under Invariants 1–3, validating the output with `verify_article_mutation()` and `CONTENT_MUTATION_RESULT_SCHEMA`.
3. **Stage 3 — Scoped Archival & Inbound Link Remediation (`RETIREMENT_RESULT_SCHEMA` + `verify_retirement_mutation()`):**
   * **Single-Writer Partitioning:** Mutates ONLY the target article move (`articles/<category>/<slug>.md` → `archive/<category>/<slug>.md`), optional paired review move (`reviews/<category>/<slug>-review.md` → `archive/reviews/<category>/<slug>-review.md`), and affected inbound sibling articles in `articles/` (rewiring links and updating their `**Last Updated:**` + `## Changelog`). Never edits singleton indexes directly.
   * Enforces Invariant 5 metadata on the archived file: preserves immutable `**Date:**`, adds `**Status:** Retired (Superseded)` or `**Status:** Retired (Archived)`, `**Retired:** Month Day, Year`, optional `**Superseded By:**`, archival blockquote (`> **Archived:** ...`), rebased internal links from `archive/<category>/`, and a bottom `## Changelog` entry.
   * Python executes `verify_retirement_mutation()` immediately before Stage 4.
4. **Stage 4 — Single-Writer Index Reconciliation & Verification Gate (`INDEX_HANDOFF_SCHEMA`):**
   * Emits validated `"Added"` (if newly created in Stage 2) and `"Retired"` (with `reciprocal_articles_touched`) handoffs to [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py), removing the retired entry from `articles/README.md`/`README.md`, rewiring Reading Trails, updating `archive/README.md`, rewriting historical `articles/CHANGELOG.md` links, logging `* **Retired:**`, and confirming `bash verify_links.sh` (Checks 1–11 == exit `0`).
   * If `chain_review=True` and `mode="supersede"`, chains directly into [`run_review_workflow.py`](../review_article/scripts/run_review_workflow.py) for `replacement_path`.

## Validation Self-Test

Validate the orchestrator offline without LLM calls via [`run_python.sh`](../organize_readme/scripts/run_python.sh):

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/retire_article/scripts/run_retire_workflow.py --self-test
```
