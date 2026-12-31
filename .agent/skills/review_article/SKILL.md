---
name: Review and Verify Article
description: Verify, critique, improve, and rate an article on a recalibrated 0-10 scale (Before and After) using Rubric v2.0 archetype-routed roles, Stage 0 compliance gating, Stage 3.5 anti-bloat auditing, and dual-format Check 7 reporting in reviews/<category>/<slug>-review.md.
---

# Review and Verify Article (`Rubric v2.0`)

This skill orchestrates a schema-validated, stateful multi-role verification, architectural/domain audit, and anti-bloat remediation pipeline for any article in **ThoughtsInWords** ([Plan 10](../../../plan/10-review-rubric-and-role-evolution-plan.md)). It executes [`run_review_workflow.py`](./scripts/run_review_workflow.py) via `run_workflow`, enforcing JSON Schema contracts in [`schemas.py`](./scripts/schemas.py), deterministic Python score/ceiling arithmetic, and single-writer index reconciliation via [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py).

## Prerequisites & Supporting Artifacts

* Repository governance invariants: [`.agent/rules/AGENTS.md`](../../rules/AGENTS.md)
* Evaluation rubric v2.0, archetypes & 9-role catalog: [`rubric-and-repo-alignment.md`](./references/rubric-and-repo-alignment.md)
* Canonical `v2` report template: [`report-template.md`](./resources/report-template.md)
* JSON Schemas (24 total, including `VISUAL_BRIEF_SCHEMA`, `VISUAL_ASSET_RESULT_SCHEMA` & `FABLE_BRIEF_SCHEMA`), Stage 0 gate, PNG integrity verification, ceiling clamps & Dual-Format Check 7 renderers: [`schemas.py`](./scripts/schemas.py)
* Deterministic `run_workflow` orchestrator: [`run_review_workflow.py`](./scripts/run_review_workflow.py)
* Single-writer reconciler: [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py)

---

## Primary Execution Path (`run_workflow`)

Run the deterministic 6-stage pipeline using `run_workflow` with the `runpy.run_path` bootstrapper and target `article_path` (or `article_paths` for parallel batch reviews):

```python
run_workflow(
    Script=(
        "import runpy\n"
        "mod = runpy.run_path('.agent/skills/review_article/scripts/run_review_workflow.py', init_globals=globals())\n"
        "await mod['run_pipeline'](globals())\n"
    ),
    Args={
        "article_path": "articles/<category>/<slug>.md",
        "triage_id": "TRIAGE-001",        # optional: auto-resolves & marks resolved after Checks 1-13
        "rubric_version": "2.0",          # default "2.0" (supports "1.0" legacy fallback)
        # "archetype": "systems-tooling", # optional override: systems-tooling | reflective-philosophical | practical-field-guide | comparative-licensing
        # "roles": [...],                 # optional explicit 3-4 role override
        "enable_web_verification": False, # optional Phase 11D opt-in external check
        "skip_subtractor": False,         # optional Stage 3.5 diff gate bypass
        "generate_image": True,           # default True: Stage 2.5 Reader Mode AI editorial image (assets/images/<category>/<slug>.png); set False to skip
        "include_fable": True,            # default True: Reader Mode Fable/Allegory section + decoding bridge (benchmarked on vendor-lock-in-fable.md); set False to skip
        "mermaid_essence": True,          # default True across all archetypes (set False to disable)
        "image_style": "",                # optional style hint passed into Reader Mode's visual_brief
        "reviewer_type": "research",      # default read-only sandbox (or "self")
    },
    Description="Run 6-stage Rubric v2.0 archetype-routed article review",
)
```

### Pipeline Stages Executed by `run_review_workflow.py`

1. **Stage 0 — Deterministic Pre-Flight Compliance Gate & Archetype Classifier (`run_preflight_gate()`):**
   * Validates `kebab-case.md`, immutable `**Date:**`, Invariant 3 bottom ordering, zero bare `http(s)://` URLs (explicit `[Title](https://...)` Markdown links required for Jekyll/Kramdown), dual GFM+Kramdown same-page `#anchor` compatibility, Check 12 Jekyll Liquid safety, Check 13 `articles/trails.json` membership, zero `scratch/` links, and static tool/citation signals (`PREFLIGHT_GATE_SCHEMA`).
   * Routes `<= 4` Stage 1 personas across 4 canonical archetypes (`systems-tooling`, `reflective-philosophical`, `practical-field-guide`, `comparative-licensing`), swapping in `OSS Licensing Auditor` automatically if software tools appear in a non-tooling essay.
2. **Stage 1 — Archetype-Routed Stateful Read-Only "Before" Audit (`parallel` + `BEFORE_SCORECARD_SCHEMA`):**
   * Launches persistent read-only handles for the selected roles (`Reader Mode`, `Subject Expert`, `Technical Architect & Security`, `OSS Licensing Auditor`, `Garden Cartographer`, `Human-Systems Reviewer`, `Devil's Advocate`, `Evidence & Freshness Verifier`) with single-owner Invariant boundaries (no duplicate Invariant 1 or Stage 0 lint findings). By default (`generate_image=True`, `include_fable=True`, `mermaid_essence=True`, all overridable to `False`), `Reader Mode` emits a read-only `visual_brief` (`VISUAL_BRIEF_SCHEMA`), a read-only `fable_brief` (`FABLE_BRIEF_SCHEMA`, benchmarked on `articles/philosophy/vendor-lock-in-fable.md`), and an essence-capturing Mermaid recommendation.
3. **Stage 2 & 3 — Scoped Synthesis & Article Remediation (`REMEDIATION_RESULT_SCHEMA` + `verify_article_mutation`):**
   * Sorts Stage 1 recommendations + Stage 0 findings by priority and runs the single-writer `Article Remediator` on `articles/<category>/<slug>.md` only, preserving immutable `**Date:**`, `## References`, and Reader Mode visuals (embedding the Stage 2.5 illustration with accessible alt text and italic caption when `generate_image=True`, inserting/refining the 3-part `## The Fable` + `### The Moral of the Story` + decoding bridge table with simplification caveat when `include_fable=True`, and sharpening the essence-capturing Mermaid chart when `mermaid_essence=True`), followed by `verify_article_mutation()` (+ max-1 bounded repair retry).
   * **Stage 2.5 — Visual Asset Generation (default `generate_image=True`, set `False` to skip):** Runs between Stage 1 and Stage 2 & 3 when enabled. A scoped single-writer `Visual Asset Producer` turns Reader Mode's read-only `visual_brief` (`VISUAL_BRIEF_SCHEMA`, benchmarked on `articles/devops/open-source-autonomous-kubernetes-remediation.md` for essence alignment and pure-OSS hygiene) into a verified PNG at `assets/images/<category>/<slug>.png` via `image-generator` (`VISUAL_ASSET_RESULT_SCHEMA` + `verify_image_asset()`).
4. **Stage 3.5 — Voice, Concision & Anti-Bloat Diff Audit (`SUBTRACTOR_AUDIT_SCHEMA`):**
   * Runs the read-only `Voice & Anti-Bloat Editor` (*The Subtractor*) on `(before_article_text, after_article_text)` and word-count delta (protecting enabled `generate_image=True` illustrations, `include_fable=True` fable/moral/decoding sections, and `mermaid_essence=True` essence diagrams from false-positive bloat flags). If `bloat_flag == true`, triggers at most **1** bounded trim pass before Stage 4, followed by post-remediation `run_preflight_gate(..., check_post_review_headers=True, expect_fable_section=include_fable)`.
5. **Stage 4 — Stateful "After" Re-Verification, Ceiling Clamps & Report Rendering (`AFTER_SCORECARD_SCHEMA`):**
   * Re-verifies the revised article using the same Stage 1 handles, runs `compute_scorecard()` (enforcing Deferred, Compliance Gate `<= 6.9`, Subtractor `bloat_flag` `<= 8.5`, Adversarial `<= 8.5`, and Offline Param `30 <= 9.0` clamps), and writes `reviews/<category>/<slug>-review.md` via `render_review_report_v2()` (compatible with Dual-Format Check 7).
6. **Stage 5 — Single-Writer Index Reconciliation & Verification Gate (`INDEX_HANDOFF_SCHEMA`):**
   * Emits validated `INDEX_HANDOFF_SCHEMA` payload(s) (`action: "Reviewed & Updated"`) to [`reconcile_indexes.py`](../organize_readme/scripts/reconcile_indexes.py), syncing `reviews/README.md`, `README.md`, `articles/README.md`, and `articles/CHANGELOG.md`, and confirms `bash verify_links.sh` (Checks 1–13) exits `0`.

## Validation Self-Tests

Before modifying schemas, workflow orchestration, or templates, run (via [`run_python.sh`](../organize_readme/scripts/run_python.sh) `uv` → `pip` runner):
```bash
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/review_article/scripts/schemas.py --self-test
bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/review_article/scripts/run_review_workflow.py --self-test
```
