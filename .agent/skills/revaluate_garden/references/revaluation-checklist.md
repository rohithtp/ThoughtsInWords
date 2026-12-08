# Digital Garden Revaluation Checklist

Use this checklist during Stage 2 and Stage 3 of [`revaluate_garden`](../SKILL.md) to verify that **ThoughtsInWords** stays honest to its actual inner thoughts, deviations, and historical record.

---

## 1. Inner Thoughts vs. Root Narrative Alignment (`README.md`)

* [ ] Every philosophical pillar in `README.md` links directly to real, active essays in `articles/` rather than relying on generic or ungrounded abstractions.
* [ ] Recent shifts in `philosophy/`, `design/`, `licensing/`, `cloud-native/`, `ai/`, `devops/`, and other active categories are accurately reflected.
* [ ] The **Engineer's Philosophy** self-critique remains explicit—guarding against reducing complex human, organizational, or socio-legal problems to trivial technical "bugs".
* [ ] `### Browse by Topic` focus-area descriptions accurately reflect current holdings in each category.

## 2. Deviations & Revisions Currency (`README.md`)

* [ ] `## Deviations & Revisions` documents every major structural, philosophical, governance, or licensing pivot since the prior revaluation.
* [ ] Each deviation links to concrete repository evidence (`reviews/README.md`, `articles/CHANGELOG.md`, `archive/`, `articles/licensing/`, `plan/`).

## 3. History & Archival Record Completeness (`README.md`)

* [ ] `## History & Archival Record` maintains an up-to-date chronological **Repository Evolution Timeline**.
* [ ] All **Four Archival Pillars** are explicitly mapped and linked:
  1. Retired & Superseded Articles: `./archive/README.md`
  2. Chronological Garden Activity Log: `./articles/CHANGELOG.md`
  3. Multi-Persona Audit History: `./reviews/README.md`
  4. Control-Plane Architecture Plans: `./plan/README.md`
* [ ] Prior root philosophy baselines are preserved verbatim inside dated collapsible `<details>` snapshots—never silently erased and never stored as loose non-article files under `archive/`.

## 4. Companion Parity (`articles/README.md`, Rubric & `plan/`)

* [ ] `articles/README.md` `## Digital Garden Approach` references multi-persona audits (`../reviews/README.md`) and governed archival (`../archive/README.md`).
* [ ] `articles/README.md` `## Cross-Cutting Reading Trails` connects emerging thematic clusters across categories.
* [ ] `../review_article/references/rubric-and-repo-alignment.md` Section 3 mirrors `README.md`'s current pillars while strictly preserving Item 5 (`"Engineer's Philosophy"` pitfall check) and Item 7 (`Pure Open-Source Systems Mandate` + exact `Scope & Licensing Note`).
* [ ] `../../../plan/04-garden-identity-evolution-and-revaluation-plan.md` reflects the updated revaluation date, next volume trigger (`+25` articles), and remaining Phase 6C backlog.

## 5. Verification & Reconciler Guardrails

* [ ] All `reconcile_indexes.py` anchors in `README.md` are intact (`reconcile_indexes.py --dry-run` shows no unintended badge or count rewrites).
* [ ] Zero false `[NEW]` or `[UPDATED]` regex matches appear on `.md`-linked bullets outside the active cohort sections in `README.md`.
* [ ] `scan_garden_drift.py --self-test` and `scan_garden_drift.py` report `0` structural drift warnings.
* [ ] `bash verify_links.sh` passes Checks 1–11 with exit code `0`.
