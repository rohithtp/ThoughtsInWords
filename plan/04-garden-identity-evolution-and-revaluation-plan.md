# 04 — Garden Identity Evolution, Archival History & Revaluation Plan

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [03 — Phased Migration Execution Plan](./03-phased-migration-execution-plan.md)  
**Status:** Active (Phase 6A–6B Implemented; Phase 6C Ongoing Revaluation Cadence)  
**Created:** December 5, 2026  
**Last Updated:** December 31, 2026  

---

## 1. Executive Purpose & Drift Audit Summary

The root [`README.md`](../README.md) philosophy overview was originally authored on **January 25, 2026** (commit `bc8d88a`). Between January and December 2026, **ThoughtsInWords** evolved from a small chronological reflection log into a **122-article, 12-category digital garden** governed by a hybrid agentic control plane ([Invariants 1–5](../.agent/rules/AGENTS.md)), transparent `0–10` multi-persona audits ([`reviews/README.md`](../reviews/README.md)), formal retirement/archival workflows ([`archive/README.md`](../archive/README.md)), and dual-asset licensing (`CC-BY-4.0` + `MIT`).

A codebase audit conducted on **December 5, 2026** identified four structural drift gaps between the January 2026 root narrative and the repository's actual contents:

| Drift Dimension | January 25, 2026 Baseline (`bc8d88a`) | Actual Repository Reality (December 2026) | Remediation Action |
| :--- | :--- | :--- | :--- |
| **Core Inner Thoughts** | Generic third-person summary ("Optimistic Nihilism", sunsets, solitude vs. loneliness) | Original mental models across 23 `philosophy/` and 10 `design/` essays: undivided presence, emotional multitudes, *Slow Navigator* guardrails, *Shanta* stillness, phantoms/gaps, digital sovereignty, and calm engineering | Rewrite `README.md` philosophy around 5 codebase-linked pillars while retaining the `"Engineer's Philosophy"` self-critique |
| **Deviations & Revisions** | Implicit, undocumented shifts; early commitment to "update older pieces sparingly" | Six major structural/philosophical pivots (date folders → digital garden; static drafts → living revision trails + 13 `0–10` audits; mixed tools → Pure Open-Source Mandate; Unlicense → Dual-Asset `CC-BY-4.0` + `MIT`; plain Markdown → governed control plane) | Add an explicit `## Deviations & Revisions` section in `README.md` with direct evidence links |
| **History & Archival Record** | Single `./archive/README.md` link under Explore; no explanation of historical layers or preserved v1 baseline | Four distinct historical records (`archive/`, `articles/CHANGELOG.md`, `reviews/`, `plan/`) plus a superseded v1 philosophy narrative | Add `## History & Archival Record` in `README.md` with an evolution timeline, 4-pillar archival map, and collapsible `<details>` verbatim Jan 25, 2026 baseline |
| **Companion Index & Rubric Parity** | `Licensing` topic described only as `Unlicense vs. CC0`; `articles/README.md` omitted `reviews/` & `archive/` and inner-architecture trail; `rubric-and-repo-alignment.md` echoed Jan 25 labels | Dual-asset licensing article added; `reviews/` and `archive/` established as core garden layers | Sync `README.md` Licensing focus cell, `articles/README.md` approach + 4th Reading Trail, and `rubric-and-repo-alignment.md` Section 3 |

---

## 2. Phased Evolution Roadmap & Status Tracker (Phase 6)

| Phase | Scope | Primary Deliverables | Status |
| :--- | :--- | :--- | :--- |
| **Phase 6A** | Root identity rewrite, deviations log, archival history preservation, and companion sync | [`README.md`](../README.md), [`articles/README.md`](../articles/README.md), [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) | **Implemented (Dec 5, 2026)** |
| **Phase 6B** | Repeatable garden revaluation skill & deterministic drift scanner | [`.agent/skills/revaluate_garden/SKILL.md`](../.agent/skills/revaluate_garden/SKILL.md), [`revaluation-checklist.md`](../.agent/skills/revaluate_garden/references/revaluation-checklist.md), [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py), [`pyrightconfig.json`](../pyrightconfig.json), [`verify_links.sh`](../verify_links.sh) Check 8, [`.agent/skills/README.md`](../.agent/skills/README.md) | **Implemented (Dec 5, 2026)** |
| **Phase 6C** | Ongoing revaluation cadence, older seedling retro-audits, and future baseline snapshots | Periodic runs of `revaluate_garden` at defined triggers; retro-auditing Jan–Jun 2026 unreviewed seedlings; new `<details>` snapshots on major pivots | **Planned / Ongoing** |

### Phase 6A — Root Identity, Deviations, History & Companion Sync *(Implemented — Dec 5, 2026)*

1. **Ground [`README.md`](../README.md) in Actual Inner Thoughts:** Replace the Jan 25, 2026 prose with five pillars directly linked to active essays (`philosophy/`, `design/`, `cloud-native/`), while keeping and sharpening Pillar 5 (**Ongoing Self-Critique: Guarding Against the "Engineer’s Philosophy" Pitfall**).
2. **Document `## Deviations & Revisions`:** Surface the six documented pivots in `README.md` with links to [`reviews/README.md`](../reviews/README.md), [`articles/CHANGELOG.md`](../articles/CHANGELOG.md), [`archive/cloud-native/vercel-sandbox.md`](../archive/cloud-native/vercel-sandbox.md), [`dual-asset-licensing-digital-gardens-cc-by-mit.md`](../articles/licensing/dual-asset-licensing-digital-gardens-cc-by-mit.md), and [`plan/README.md`](./README.md).
3. **Establish `## History & Archival Record`:**
   * Record the chronological Repository Evolution Timeline (`Jan 11, 2026` → `Dec 5, 2026`).
   * Map the Four-Pillar Archival Architecture (`archive/README.md`, `articles/CHANGELOG.md`, `reviews/README.md`, `plan/README.md`).
   * Preserve the **January 25, 2026 Philosophy Baseline (`bc8d88a`)** verbatim inside a collapsible `<details>` block (keeping `archive/` strictly compliant with Invariant 5 article retirement rules and Check 9).
4. **Sync Companions:** Update `Licensing` focus areas in `README.md`, add `Multi-Persona Audits` + `Governed Archival` bullets and a 4th Cross-Cutting Reading Trail (*Inner Architecture, Presence & Sovereign Systems*) in [`articles/README.md`](../articles/README.md), and align Section 3 of [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) while preserving the `"Engineer's Philosophy"` pitfall check and Pure Open-Source Mandate.

### Phase 6B — Repeatable Garden Revaluation Skill (`revaluate_garden`) *(Implemented — Dec 5, 2026)*

1. **Create [`revaluate_garden`](../.agent/skills/revaluate_garden/SKILL.md):** A 4-stage protocol combining deterministic repository telemetry, read-only thematic/deviation synthesis against [`revaluation-checklist.md`](../.agent/skills/revaluate_garden/references/revaluation-checklist.md), governed narrative updates with `<details>` historical preservation, and `reconcile_indexes.py` + `verify_links.sh` verification.
2. **Implement [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py):** Standard-library Python 3.11+ scanner producing Markdown or JSON reports of category counts, review/archive/Invariant 1 coverage, `README.md` structural & archival completeness, false `[NEW]`/`[UPDATED]` regex collision checks, companion parity checks, and oldest unreviewed seedling backlog candidates—backed by an offline `--self-test`.
3. **Control-Plane Integration:** Register `.agent/skills/revaluate_garden/scripts` in [`pyrightconfig.json`](../pyrightconfig.json) and [`pyproject.toml`](../pyproject.toml), add `scan_garden_drift.py --self-test` as the 6th engine in [`verify_links.sh`](../verify_links.sh) Check 8, and register the skill as skill #8 in [`.agent/skills/README.md`](../.agent/skills/README.md).

### Phase 6C — Ongoing Revaluation Cadence & Evolution Backlog *(Planned / Ongoing)*

Run the [`revaluate_garden`](../.agent/skills/revaluate_garden/SKILL.md) workflow whenever any of the following trigger thresholds is crossed:

* **Volume Trigger:** Every **+25 new articles** added to `articles/` since the last revaluation date (next trigger: **151 articles**).
* **Governance / Licensing Trigger:** Any new Invariant added to [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md), license change, or major skill-topology shift.
* **Audit & Retirement Trigger:** Every **+5 new `reviews/` reports** or **+5 new `archive/` retirements**.
* **Calendar Cadence:** At least **quarterly** (e.g., 1st of Jan / Apr / Jul / Oct) to keep `README.md` themes, `Browse by Topic` focus areas, and `articles/README.md` Cross-Cutting Reading Trails aligned with recent writing—paired on the same calendar rhythm with the read-only **Mermaid Version & CDN Audit** ([Plan 12 Section 6](./12-github-pages-mermaid-rendering-plan.md#6-maintenance-cadence-scheduled-verification--upgrade-runbook-option-c4)).

#### Phase 6C Evolution Backlog

1. **Retro-Audit Older Seedlings (Jan–Jun 2026) & Hand Off Article Triage:** Use `scan_garden_drift.py --top-candidates 15` to surface older unreviewed essays (including pieces missing `**Date:**`, `## Related Articles`, or `Scope & Licensing Note`). *(Note: Phase 8A fixes `scan_garden_drift.py` line 117 `pub_date or date.max` so undated/ISO-dated stubs no longer sort to the bottom, and hands off article-level supersession, archival, consolidation, and rewrite picking to the planned `triage_articles` skill in [06 — Article Lifecycle Triage, Rewrite & Supersession Plan](./06-article-lifecycle-triage-and-supersession-plan.md).)*
2. **Append-Only Baseline Snapshots:** Whenever `README.md`'s core philosophy pillars are materially refactored in a future revaluation, preserve the outgoing version inside a dated `<details>` block in `## History & Archival Record` rather than overwriting history silently.
3. **Reading Trail Expansion:** Evaluate adding domain trails in [`articles/README.md`](../articles/README.md) as underrepresented categories (`ai/`, `distributed-systems/`, `tools/`) accumulate deeper cross-links.
4. **Quarterly Mermaid Version & CDN Audit (Option C4):** Run the read-only quarterly Mermaid audit (`0 9 1 1,4,7,10 *` via `/schedule`) alongside Phase 6C revaluation per [Plan 12 Section 6](./12-github-pages-mermaid-rendering-plan.md#6-maintenance-cadence-scheduled-verification--upgrade-runbook-option-c4)—verifying pinned `MERMAID_MODULE_URL` health, upstream `11.x.y` patches, and security advisories without auto-mutating `jj`.

---

#### Revaluation #2 Log (December 31, 2026)

* **Triggers Crossed Since Dec 5, 2026:** `+25` review reports (`14 → 39`: `v1=27, v2=12`), `+5` archive retirements (`1 → 6`), Phases 7–14 control-plane expansion (`ideas/`, `triage/`, `scratch/`, `trails.json`, `Rubric v2.0`, editorial illustrations & fables, GitHub Pages Mermaid rendering, `utils/`, Checks 10–14), and Q4/Year-End quarterly calendar cadence.
* **Refreshed Corpus Baseline:** `126` active articles across `12` categories, `45` updated articles, `39` review reports, `6` archived articles, `13` plan documents, `50` triage items (`26` queued, `0` in_progress, `16` resolved, `4` exempt), `10` ideas (`9` ready, `1` published), `1` companion utility (`utils/model-allowlist-gate/`), `98` Mermaid diagrams (`mermaid@11.17.2`), and `14` Arcs / `9` Cross-Cutting Reading Trails.
* **Narrative & Topology Sync:** Refreshed `README.md` Pillars 2, 3, and 5, `## Deviations & Revisions`, `### Browse by Topic`, and `### Repository Evolution Timeline` (preserving the Jan 25, 2026 `<details>` baseline verbatim); synced `articles/README.md`, `reviews/README.md` (`Rubric v2.0` documentation), `rubric-and-repo-alignment.md`, `revaluation-checklist.md`, and `organize_readme/SKILL.md`; integrated December flagship essays (`open-weight-models.md`, `software-update-expectations-and-download-friction-drift.md`, and `ARC-14` `platform-architecture-*.md`) into `articles/trails.json` (`ARC-08`, `TRAIL-04`, `TRAIL-05`, `TRAIL-06`).
* **Remaining Phase 6C Backlog:** `18` articles missing `**Date:**`, `58` articles missing `## Related Articles`, and `31` isolated articles (`0` in & `0` out).

## 3. Verification & Acceptance Criteria

All four gates must pass with exit code `0` after any Phase 6A–6C execution:

1. `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py --self-test` — synthetic drift detection and aligned-state verification pass cleanly.
2. `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py` — confirms live counts (`126` active articles, `39` reviews, `6` archived articles, `13` plans) and **0 structural drift warnings**.
3. `bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py --dry-run` — confirms zero unintended diffs to badge cohorts or counts.
4. `bash verify_links.sh` — Checks 1–14 pass (`🎉 All checks passed!`), including all 11 self-tested Python engines in Check 8.

---

**Next Document:** [05 — Idea Curation Agent & Skill Management Plan](./05-idea-curation-agent-and-skill-plan.md)
