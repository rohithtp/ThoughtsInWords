---
name: Revaluate Digital Garden
description: Audit the full ThoughtsInWords codebase to detect identity, philosophy, thematic, deviation, and archival drift across README.md, articles/README.md, rubric-and-repo-alignment.md, and plan/, refresh root narratives around actual inner thoughts and revisions, and preserve historical baselines safely.
---

# Revaluate Digital Garden

This skill executes a periodic, evidence-backed revaluation of **ThoughtsInWords** so the repository's root identity, philosophy summary, deviations log, archival history, Reading Trails, and review rubric always reflect what actually lives across `articles/`, `reviews/`, `archive/`, `plan/`, and `.agent/`.

## When to Trigger (vs. Other Skills)

* **Run `revaluate_garden` when:**
  * +25 new articles have been added since the last revaluation, or quarterly cadence is due.
  * A major governance invariant ([`.agent/rules/AGENTS.md`](../../rules/AGENTS.md)), license model, or skill topology changes.
  * +5 new audit reports ([`reviews/README.md`](../../../reviews/README.md)) or +5 retirements ([`archive/README.md`](../../../archive/README.md)) accumulate.
  * The user asks to review the codebase and realign root narrative, deviations, or historical/archival presentation.
* **Do NOT use `revaluate_garden` for:**
  * Auditing or remediating an individual article → use [`review_article`](../review_article/SKILL.md).
  * Retiring or superseding an individual article → use [`retire_article`](../retire_article/SKILL.md).
  * Routine badge/count/index syncing → use [`organize_readme`](../organize_readme/SKILL.md).

## Supporting Artifacts

* Drift telemetry & backlog scanner: [`scripts/scan_garden_drift.py`](./scripts/scan_garden_drift.py)
* Revaluation checklist & invariants: [`references/revaluation-checklist.md`](./references/revaluation-checklist.md)
* Evolution & revaluation roadmap: [`plan/04-garden-identity-evolution-and-revaluation-plan.md`](../../../plan/04-garden-identity-evolution-and-revaluation-plan.md)
* Single-writer index reconciler: [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py)

---

## 4-Stage Revaluation Protocol

### Stage 1 — Deterministic Codebase Telemetry & Drift Scan

Run the read-only scanner via [`run_python.sh`](../organize_readme/scripts/run_python.sh) to capture exact counts, Invariant 1/3 coverage, `README.md` structural/archival health, companion parity, and unreviewed seedling backlog candidates:

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py --format markdown
```

*(Pass `--format json` for machine-readable output or `--top-candidates 15` to expand the unreviewed seedling list.)*

### Stage 2 — Read-Only Thematic & Deviation Synthesis

Inspect the evidence surfaced by Stage 1 alongside [`references/revaluation-checklist.md`](./references/revaluation-checklist.md):

1. Survey flagship and recent essays in `articles/philosophy/`, `articles/design/`, `articles/licensing/`, `articles/cloud-native/`, and any growing category.
2. Inspect [`articles/CHANGELOG.md`](../../../articles/CHANGELOG.md), [`reviews/README.md`](../../../reviews/README.md), [`archive/README.md`](../../../archive/README.md), and [`plan/README.md`](../../../plan/README.md) for major structural or philosophical pivots.
3. Identify any gaps between `README.md`'s current pillars / `Browse by Topic` focus descriptions and the actual essays on disk, as well as missing Cross-Cutting Reading Trails in [`articles/README.md`](../../../articles/README.md).

### Stage 3 — Governed Narrative Sync & Historical Preservation

Apply targeted updates across [`README.md`](../../../README.md), [`articles/README.md`](../../../articles/README.md), [`rubric-and-repo-alignment.md`](../review_article/references/rubric-and-repo-alignment.md), and [`plan/04-garden-identity-evolution-and-revaluation-plan.md`](../../../plan/04-garden-identity-evolution-and-revaluation-plan.md) while strictly honoring these guardrails:

* **Append-Only Historical Preservation (`<details>`):** Never overwrite a prior root philosophy era without preserving it. When the root philosophy framing shifts materially, move the superseded prose verbatim into a dated collapsible `<details>` snapshot inside `README.md`'s `## History & Archival Record`. Never place non-article snapshots under `archive/` (reserved strictly for Invariant 5 retired articles).
* **Reconciler Anchor Safety:** Preserve exact anchors expected by [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py) in `README.md` (`* **[Browse Full Article Index (<N> Articles)](./articles/README.md)**`, `* **[Browse Expert & Architecture Review Reports](./reviews/README.md)**`, `* **[Browse Retired & Archived Articles](./archive/README.md)**`, `* **Recent Additions (...):**`, `* **Recently Updated (...):**`, and exact `| [Category](./articles/README.md#anchor) | <count> | ... |` table prefixes).
* **Check 5 / Check 6 Badge Regex Safety:** Never place literal `[NEW]` or `[UPDATED]` on any bullet containing a `.md` link outside the two active cohort lists in `README.md`.
* **Rubric Guardrail Continuity:** Keep the `"Engineer's Philosophy"` anti-oversimplification pitfall check and the pure open-source `Scope & Licensing Note` mandate intact in [`rubric-and-repo-alignment.md`](../review_article/references/rubric-and-repo-alignment.md).

### Stage 4 — Deterministic Verification Gate

Run all four verification checks and confirm exit code `0`:

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py --self-test
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py --dry-run
bash verify_links.sh
```

## Validation Self-Test

```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py --self-test
```
