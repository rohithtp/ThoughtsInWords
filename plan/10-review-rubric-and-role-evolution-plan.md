# 10 — Review Rubric & Multi-Persona Role Evolution Plan (Phase 11)

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [09 — Narrative Arcs & Cross-Cutting Reading Trails Enhancement Plan](./09-arcs-and-cross-cutting-reading-trails-plan.md)  
**Status:** Implemented (Phase 11A–11D Done — December 16, 2026)  
**Created:** December 16, 2026  
**Last Updated:** December 16, 2026  

---

## 1. Executive Purpose & Empirical Baseline Audit (`27` Review Reports, `122` Active Articles)

The [`review_article`](../.agent/skills/review_article/SKILL.md) pipeline is the quality backbone of **ThoughtsInWords**, pairing stateful multi-turn persona handles in [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) with strict JSON Schema validation and anti-inflation clamping in [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) and [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md).

An empirical audit of all **27 completed review reports** in [`reviews/README.md`](../reviews/README.md) and **122 active articles** across **12 categories** in [`README.md`](../README.md) on December 16, 2026 surfaced five structural bottlenecks in the current 3-persona / 12-parameter (`v1`) design:

1. **After-Score Ceiling Compression (`96.3%` Saturation):**
   * **26 / 27 (96.3%)** reviewed articles finish in a narrow `9.0–9.5` band after a single remediation pass (only [`wezterm-choice-review.md`](../reviews/tools/wezterm-choice-review.md) finishes below `9.0` at `8.9`; `0` reports score above `9.5` or below `8.9`).
   * Drafts starting at `1.7`, `1.8`, and `2.7` leap directly to `9.3`–`9.4` in one pass. Because [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) defines global tier bands without per-parameter behavioral anchors or adversarial ceiling gates, checking structural boxes (`## Summary`, diagram, table, `## References`, "When NOT to Use", `Scope & Licensing Note`) consistently yields `9.0+`. The rubric currently measures *checklist completion* far more than *originality, concision, or thesis resilience*.
2. **Genre Mismatch & Rubric-Driven Template Bloat:**
   * **30 / 122 (24.6%)** active articles belong to `philosophy` (`23`), `travel` (`3`), `environment` (`2`), and `licensing` (`2`), alongside `11` mixed human/systems `design` essays (`~33%` non-infrastructure corpus).
   * Yet Parameters 3, 4, 6, 7, and 9 encode systems-engineering assumptions (Mermaid diagrams, production failure modes, race conditions, RFCs, latency/consistency boundaries, blast radius). In [`vendor-lock-in-fable-review.md`](../reviews/philosophy/vendor-lock-in-fable-review.md) (`2.7 → 9.4`) and [`wake-up-naturally-review.md`](../reviews/philosophy/wake-up-naturally-review.md) (`3.9 → 9.0`), a 47-line allegorical fable and a 30-line personal wellness essay were both pushed into the same technical-spec template (`## Summary`, 5-bullet `## Key Points`, Mermaid `flowchart LR`, NFR/trade-off tables, checklists, 7–8 academic/RFC citations)—ironically creating a meta-version of the *Engineer's Philosophy* pitfall.
3. **Lens 3 Overload, Duplicated Invariant 1 Ownership & LLM-Scored Lint:**
   * **Technical Architect & Repo Concept Steward** owns four distinct concerns inside four parameters: distributed-systems NFRs + Pure OSS (Param 9), human philosophy alignment (Param 10), digital garden link topology (Param 11), and mechanical metadata linting (Param 12).
   * Simultaneously, [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py#L250-L251) instructs the Subject Matter Expert (`r_sme`) to audit **Invariant 1** (`invariant1_violation: true`), causing 2–3 personas to emit duplicate `Critical` recommendations for the exact same missing `Scope & Licensing Note` or header field (visible in [`vendor-lock-in-fable-review.md`](../reviews/philosophy/vendor-lock-in-fable-review.md#L102-L107)).
   * Meanwhile, Param 12 spends `1/12th` (`8.3%`) of the qualitative composite score on deterministic checks (`kebab-case.md`, `**Date:**`, bottom section ordering, `verify_links.sh`) already enforced mechanically by Python and bash.
4. **Control-Plane Drift (Phases 9–10 Not Yet Reflected):**
   * Param 11 in [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md#L58) still points only to `articles/README.md` reading trails and omits Phase 10's [`articles/trails.json`](../articles/trails.json) manifest (`13` Narrative Arcs, `9` Cross-Cutting Trails, progressive `ARC_NAV` breadcrumbs). Param 12 omits **Check 12** (Jekyll/GitHub Pages Liquid safety) and **Check 13** (`trails.json` parity).
   * Param 11 specifies `2–4` related links, whereas [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md#L33) Invariant 3 specifies `2–3`.
   * [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py#L214-L221) (`philosophy_alignment_notes.logic_and_emotion`) and [`report-template.md`](../.agent/skills/review_article/resources/report-template.md#L73) (`Logic & Emotion / Intellectual Humility`) still reflect the archived January 25, 2026 baseline rather than Section 3's December 5, 2026 pillars.
5. **Offline Citation & Freshness Blind Spot (Param 7):**
   * Because `reviewer_type` defaults to the offline `research` sandbox, Param 7 can validate citation formatting and internal plausibility, but cannot verify live URLs, DOIs, RFC clauses, SPDX license changes, or volatile time-bound claims (AI tooling, visa rules, language versions).

---

## 2. Architectural Options & `0–10` Trade-Off Evaluation

Evaluated against the repository's **Pure Hybrid Control Plane** standards, review cost/latency bounds, backward compatibility with the `27` existing reports, and the [`.agent/skills/README.md`](../.agent/skills/README.md) `< 20 KB` (`20,480`-byte) cap (`20,363` bytes currently—only `117` bytes of headroom):

| Evaluation Attribute (`0–10`) | Weight | Option V1: Monolithic Persona Expansion (`6–7` Always-On Personas) | Option V2: Static 3-Persona Prose Patch Only | **Option V3: Archetype-Routed Hybrid Topology + Stage 0 Gate + Stage 3.5 Subtractor** *(Recommended & Proposed)* |
| :--- | :---: | :---: | :---: | :---: |
| **Genre Fidelity & Anti-Bloat Protection** | `25%` | `6.0` | `4.0` | **`9.6`** |
| **Score Calibration & Ceiling Integrity** | `20%` | `7.5` | `4.5` | **`9.4`** |
| **Single-Owner Clarity & Zero Duplication** | `20%` | `5.0` | `7.0` | **`9.6`** |
| **Token Cost, Latency & Context Discipline** | `15%` | `3.0` | `9.5` | **`9.0`** |
| **Backward Compatibility (27 v1 Reports / Check 7)** | `10%` | `7.0` | `9.5` | **`9.6`** |
| **Control-Plane Cohesion & `< 20 KB` Skill Budget** | `10%` | `7.0` | `9.0` | **`9.5`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`5.8`** | **`6.6`** | **`9.5`** |

### Why Option V3 (`9.5`) Over V1 (`5.8`) and V2 (`6.6`)
* **Why not Option V1 (`5.8`):** Running `6–7` always-on Stage 1 reviewers (`24–28` parameters) roughly doubles review latency and token spend, injects engineering criteria into personal essays, and intensifies recommendation collisions inside the Stage 3 remediator.
* **Why not Option V2 (`6.6`):** Updating rubric prose for Checks 12–13 fixes documentation drift, but leaves `96.3%` ceiling saturation, fable-to-spec bloat, duplicated Invariant 1 deductions, and LLM-scored metadata lint completely unresolved.
* **Why Option V3 (`9.5`):** Moves deterministic checks into a Python **Stage 0 Pre-Flight Compliance Gate**, routes `3–4` archetype-matched Stage 1 personas per article (never `7`), establishes single-owner Invariant boundaries, adds a lightweight **Stage 3.5 Subtractor** diff audit to protect voice and concision, preserves `100%` compatibility with existing `v1` reports via dual-format **Check 7**, and stays inside `.agent/skills/review_article/` without adding a new skill or breaching the `< 20,480`-byte skill index ceiling.

---

## 3. Article Archetypes (Genre Profiles) & Deterministic Routing Matrix

Instead of forcing every piece through one systems-engineering mold, Stage 0 classifies the target article into one of **4 canonical archetypes** (with an optional explicit `archetype` override in `run_review_workflow.py` `Args`).

### 3.1 Deterministic Auto-Detection Rules (Stage 0)

1. **Category Default:**
   * `ai`, `cloud-native`, `devops`, `distributed-systems`, `frontend`, `testing`, `tools` → default `systems-tooling`.
   * `philosophy` → default `reflective-philosophical`.
   * `travel`, `environment` → default `practical-field-guide`.
   * `licensing` → default `comparative-licensing`.
   * `design` → signal-classified between `systems-tooling` and `reflective-philosophical`.
2. **Static Content Signal Overrides:**
   * If a `philosophy` or `design` essay contains fenced code blocks (`>= 2`), CLI/protocol terms, or >= 3 named software tools/libraries (detected via deterministic keyword/SPDX heuristics), Stage 0 either routes it as `systems-tooling` or attaches the **OSS Licensing Auditor** (`Scope & Licensing Note` required) while preserving narrative tone.
   * If a `design`, `ai`, or `tools` piece matches comparative decision-matrix heuristics (`vs.`, multi-option NFR scoring tables, license comparison), Stage 0 routes it as `comparative-licensing`.
   * Explicit `Args["archetype"]` (or an optional `<!-- REVIEW_ARCHETYPE: ... -->` override) always wins over heuristics.

### 3.2 Archetype Routing Matrix (`3–4` Stage 1 Personas per Run)

| Archetype | Typical Corpus Scope | Active Stage 1 Personas (`3–4`) | Invariant 1 `Scope & Licensing Note` | Genre-Specific Structural Expectations |
| :--- | :--- | :--- | :--- | :--- |
| **`systems-tooling`** | `ai`, `cloud-native`, `devops`, `distributed-systems`, `frontend`, `testing`, `tools`, technical `design` | `Reader Mode`, `Subject Expert`, `Technical Architect & Security`, `OSS Licensing Auditor` *(plus `Garden Cartographer`)* | **Mandatory** (when tools/platforms/architectures are named) | Architecture/sequence Mermaid diagram, NFR & failure-mode trade-offs, binary/state boundaries, `When NOT to Use`, primary specs/RFCs |
| **`reflective-philosophical`** | `philosophy`, human-centered `design`, fables, retrospectives | `Reader Mode`, `Subject Expert`, `Human-Systems`, `Devil's Advocate`, `Garden Cartographer` *(or merged SME + Cartographer cap at 4)* | **Conditional** (only if software tools are introduced; **waived** for pure allegories/human essays) | Voice preservation, emotional signal fidelity, steelmanned counter-perspective; **Mermaid diagrams & checklists are optional and vetoed on fables/short meditations** |
| **`practical-field-guide`** | `travel`, `environment`, operational citizen/user checklists | `Reader Mode`, `Subject Expert`, `Human-Systems`, `Evidence & Freshness` *(with `Garden Cartographer`)* | **Conditional** (only if pure-OSS apps/utilities are recommended) | Concrete preconditions, edge-case constraints (accessibility, legal/safety boundaries), explicit `"As of Month Year"` temporal framing for volatile rules |
| **`comparative-licensing`** | `licensing`, multi-tool/protocol/platform comparisons | `Reader Mode`, `OSS Licensing Auditor`, `Devil's Advocate`, `Technical Architect & Security` *(with `Garden Cartographer`)* | **Mandatory** | Symmetric comparison criteria, exact SPDX identifiers, exit/migration costs, non-obvious failure modes, explicit "when alternative wins" conditions |

> **Routing Invariant:** To keep Stage 1 latency predictable, `run_review_workflow.py` activates at most **4 parallel Stage 1 handles** per review. For `reflective-philosophical` and `practical-field-guide` runs, `Garden Cartographer` either occupies the 4th Stage 1 slot (with `Subject Expert` + `Human-Systems` paired cleanly) or executes as a compact deterministic-assisted check inside Stage 0/4 so total Stage 1 LLM handles never exceed `4`.

---

## 4. Evolved Role Catalog & Single-Owner Responsibility Matrix

### 4.1 Role Specifications

#### Core Roles
1. **Reader Mode (`reader-mode-reviewer`, prefix `R-`):**
   * *Mandate:* Evaluates executive hook (`## Summary` / `## Key Points` where genre-appropriate), narrative pacing, cognitive load, genre-fit scannability, and actionable mental models. Explicitly banned from demanding Mermaid diagrams or rigid bullet-listicles on fables and narrative prose.
2. **Subject Matter Expert (`subject-expert-reviewer`, prefix `S-`):**
   * *Mandate:* Audits factual/domain accuracy, non-obvious production or lived-domain edge cases, claim-to-evidence grounding, and domain currency. **No longer audits Invariant 1 / `Scope & Licensing Note`** when `OSS Licensing Auditor` is active, eliminating duplicate deductions.
3. **Garden Cartographer & Canon Steward (`garden-cartographer-reviewer`, prefix `G-`):**
   * *Mandate (split from Lens 3):* Evaluates repository-level connective tissue using Stage 0 telemetry from [`manage_trails.py`](../.agent/skills/organize_readme/scripts/manage_trails.py) and [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py):
     * Validates `2–3` (up to `4` for hub essays) reciprocal `## Related Articles` links and inline contextual bridges.
     * Proposes exact `articles/trails.json` placement (`ARC-XX` or `TRAIL-XX`), `ARC_NAV` continuity alignment, and semantic overlap/contradictions with sibling articles.
     * Emits optional structured `review_followup` candidates for [`ideas/backlog.json`](../ideas/backlog.json) or [`triage/queue.json`](../triage/queue.json) (read-only hints; never mutates ledgers directly).

#### Archetype-Routed Specialists (`1–2` Active per Run)
4. **Technical Architect & Security Reviewer (`technical-architect-reviewer`, prefix `A-`):**
   * *Mandate (focused):* Now freed from metadata linting and link-graph chores. Focuses deeply on architectural soundness, NFR trade-off rigor (latency, consistency, TCO, maintenance tax), explicit `When NOT to Use` boundaries, **and day-2 security/resilience** (trust boundaries, cryptographic provenance vs. freshness, failure-domain isolation, binary-vs-state rollback asymmetry, PII redaction, air-gapped survivability).
5. **OSS License & Digital Sovereignty Auditor (`oss-licensing-auditor`, prefix `O-`):**
   * *Mandate:* **Single authoritative owner of Invariant 1.** Audits every tool, library, SDK, or platform across prose, tables, and Mermaid diagrams against OSI-approved licenses; verifies exact SPDX identifiers; catches source-available/open-core traps (`BSL`, `SSPL`, `ELv2`, paywalled "Community Editions"); checks data portability/exit paths; and enforces the verbatim `Scope & Licensing Note` *only* when software tooling is actually covered.
6. **Human-Systems & Socio-Technical Reviewer (`human-systems-reviewer`, prefix `H-`):**
   * *Mandate:* Evaluates **Pillar 1** emotional honesty (treating emotion as signal rather than noise; naming concrete discomfort beneath abstraction) and **Pillar 4** real-world structural constraints (caregiving, shift work, cash buffers, organizational incentives, power asymmetry, and appropriate medical/legal/financial boundary disclaimers).
7. **Devil's Advocate / Epistemic Skeptic (`adversarial-critic-reviewer`, prefix `D-`):**
   * *Mandate:* Stress-tests the central thesis to break `9.0–9.5` score saturation. Checks whether the essay steelmans the strongest opposing view, exposes survivorship bias or unstated boundary assumptions, names what evidence would falsify its recommendation, and enforces the **Engineer's Philosophy** anti-oversimplification safeguard.
8. **Evidence, Citation & Freshness Verifier (`evidence-freshness-verifier`, prefix `E-`):**
   * *Mandate:* Audits claim-to-citation alignment, verifies quantitative claims have primary sources rather than hand-waved folklore, tags volatile claims with explicit `"As of Month Year"` framing and a suggested `triage/` re-review horizon, and—when opt-in Phase 11D `enable_web_verification: true` is enabled—verifies live URLs, DOIs, and current tool/visa status.

#### Stage 3.5 Post-Remediation Gate
9. **Voice, Concision & Anti-Bloat Editor (`editorial-craft-reviewer` / *"The Subtractor"*, prefix `V-`):**
   * *Mandate:* Runs **after Stage 3 remediation** on `(before_article_text, after_article_text)` and the word-count/heading diff. Catches additive boilerplate ("checklist padding"), cross-section repetition of the same example, generic LLM transitions, and forced tables/Mermaid diagrams that flatten the author's voice. Outputs `bloat_flag` (`true | false`), `voice_preservation_score`, and concrete trim targets (`V-01`, `V-02`).

### 4.2 Single-Owner Invariant & Concern Map (Zero Duplicate Deductions)

| Concern / Invariant | Authoritative Owner | All Other Personas |
| :--- | :--- | :--- |
| Filename `kebab-case.md`, `**Date:**`, `**Last Updated:**`, `**Review:**`, bottom section order, Liquid Check 12 | **Stage 0 Deterministic Gate** (`PASS / FAIL`) | Forbidden from scoring or filing duplicate recs |
| Invariant 1 Pure OSS compliance, SPDX IDs, open-core/BSL exclusion, `Scope & Licensing Note` | **OSS Licensing Auditor (`O-`)** *(when active)* | `Subject Expert` & `Architect` stay out of license policing |
| Systems NFRs, blast radius, threat boundaries, rollback asymmetry, `When NOT to Use` | **Technical Architect & Security (`A-`)** | `Reader Mode` evaluates clarity only, not NFR depth |
| Emotional honesty, human constraints, non-engineering boundaries | **Human-Systems Reviewer (`H-`)** | `Devil's Advocate` tests thesis rigor, not empathy tone |
| Steelmanned counter-argument, falsifiability, Engineer's Philosophy pitfall | **Devil's Advocate (`D-`)** | `Architect` defers thesis-level skepticism to `D-` when active |
| `## Related Articles`, `articles/trails.json`, `ARC_NAV`, sibling overlap | **Garden Cartographer (`G-`)** | Other lenses may note missing concepts, not manage link counts |
| Post-remediation concision, anti-repetition, voice preservation | **Stage 3.5 Subtractor (`V-`)** | Stage 1 personas never audit the Stage 3 diff |

---

## 5. Evolved Pipeline Topology, Recalibrated `0–10` Scale & Anti-Inflation Gates

### 5.1 Evolved 6-Stage Pipeline (`Option V3`)

```mermaid
flowchart TD
    Target["Target Article (articles/category/slug.md)"] --> Stage0["Stage 0: Deterministic Pre-Flight Gate & Archetype Classifier"]
    Stage0 -->|"Compliance Gate PASS/FAIL + Archetype + Trail/Tool Telemetry"| Router["Archetype Router (3-4 Stateful Read-Only Stage 1 Handles)"]

    Router --> CoreR["Reader Mode (R-)"]
    Router --> CoreS["Subject Expert (S-)"]
    Router --> Spec1["Specialist 1: Architect-Security / Human-Systems / OSS Auditor"]
    Router --> Spec2["Specialist 2: Devil's Advocate / Cartographer / Evidence-Freshness"]

    CoreR & CoreS & Spec1 & Spec2 -->|"BEFORE_SCORECARD_SCHEMA v2"| Stage23["Stage 2 & 3: Scoped Single-Writer Article Remediator"]
    Stage23 -->|"verify_article_mutation() Gate"| Stage35["Stage 3.5: Subtractor Diff Audit (editorial-craft-reviewer)"]

    Stage35 -->|"bloat_flag == true (Max 1 Bounded Trim Turn)"| TrimTurn["Scoped Anti-Bloat Trim Pass"]
    TrimTurn --> Stage4
    Stage35 -->|"bloat_flag == false"| Stage4["Stage 4: Stateful After Re-Verification & Ceiling-Gated Scorecard"]

    CoreR & CoreS & Spec1 & Spec2 -.->|"Same Persistent Handles (Turn 2)"| Stage4
    Stage4 -->|"Deterministic Report Render (v2)"| Report["reviews/category/slug-review.md"]
    Stage4 -->|"INDEX_HANDOFF_SCHEMA + review_followup hints"| Stage5["Stage 5: Single-Writer reconcile_indexes.py + verify_links.sh (Checks 1-13)"]
```

### 5.2 Recalibrated `0–10` Scoring Anchors & Ceiling Gates

To eliminate `96.3%` score clustering in `9.0–9.5` and restore meaningful differentiation between *Solid* and *Exemplary* essays:

| Score Band | Tier | Recalibrated Behavioral Gate |
| :--- | :--- | :--- |
| **9.0 – 10.0** | **Evergreen / Exemplary** | **Earned, never automatic.** Requires: (1) Stage 0 `Compliance Gate: PASS`, (2) `0` unresolved `Critical` or `High` findings, (3) Stage 3.5 `bloat_flag == false`, (4) explicit survival of `Devil's Advocate` steelmanning (no unaddressed counter-argument), and (5) genuine original synthesis or operational depth beyond generic textbook coverage. |
| **7.5 – 8.9** | **Strong / Production-Ready** | **Expected landing zone for most solid remediated articles.** Clear, accurate, well-linked, and genre-appropriate, with minor residual trade-off boundaries, unverified external claims (offline mode), or slight structural density. |
| **5.5 – 7.4** | **Seedling / Developing** | Core thesis is clear, but exhibits notable gaps in adversarial rigor, operational edge cases, evidence grounding, or trail interconnectivity. |
| **0.0 – 5.4** | **Draft / Needs Rework** | Superficial, technically inaccurate, triggers Invariant 1 proprietary/open-core violations, severely bloated/LLM-generic, or misaligned with garden philosophy. |

### 5.3 Deterministic Anti-Inflation & Ceiling Clamps in `compute_scorecard()`

Extending [`compute_scorecard()`](../.agent/skills/review_article/scripts/schemas.py#L1704):
1. **Deferred Clamp (Existing):** Hold `After <= Before` if all Stage 1 recommendations for a parameter remained `Deferred`.
2. **Compliance Gate Clamp (New):** If Stage 0/4 `Compliance Gate` is `FAIL`, cap Overall Composite `After <= 6.9`.
3. **Subtractor Bloat Clamp (New):** If Stage 3.5 returns `bloat_flag: true` after the bounded trim turn (or if word-count inflation exceeds genre threshold without new empirical substance), cap `Reader Mode` narrative/clarity parameters at `<= 8.0` and Overall Composite `After <= 8.5`.
4. **Adversarial & Offline Verification Caps (New):** If a `Critical` or `High` `Devil's Advocate` (`D-`) recommendation remains `Deferred`, cap Overall Composite `After <= 8.5`. Under offline `reviewer_type="research"` (when `enable_web_verification` is `false`), `Evidence & Citation` parameters carry an explicit ceiling note (`<= 9.0` unless primary specs/files exist locally) so unverified external URLs never earn `10.0`.

---

## 6. Control-Plane Integration, Schema Contracts & Backward Compatibility

### 6.1 Concrete File Mutations (When Implementing Phase 11)

| Target File | Planned Changes |
| :--- | :--- |
| [`.agent/skills/review_article/references/rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) | Document `rubric_version: "2.0"`, the `4` archetypes, evolved role catalog (`R-`, `S-`, `G-`, `A-`, `O-`, `H-`, `D-`, `E-`, `V-`), single-owner Invariant map, per-parameter behavioral anchors, Check 12 & Check 13 references, `2–3` related links parity with [`AGENTS.md`](../.agent/rules/AGENTS.md), and Dec 2026 pillars. |
| [`.agent/skills/review_article/scripts/schemas.py`](../.agent/skills/review_article/scripts/schemas.py) | Add `RUBRIC_VERSION = "2.0"`, `ARCHETYPE_PROFILES`, `PREFLIGHT_GATE_SCHEMA`, `SUBTRACTOR_AUDIT_SCHEMA`, `REVIEW_FOLLOWUP_SCHEMA`; generalize `BEFORE_SCORECARD_SCHEMA` / `AFTER_SCORECARD_SCHEMA` to validate archetype-routed role names and ID prefixes (`^(R\|S\|G\|A\|O\|H\|D\|E)-[0-9]{2}$`) with `migrate_schema()` compatibility; update `philosophy_alignment_notes` keys to match the Dec 2026 pillars (`inner_architecture_and_presence`, `engineers_philosophy_check`, `sovereignty_and_connective_tissue`); add Stage 0/3.5/adversarial ceiling clamps in `compute_scorecard()`; add `render_review_report_v2()`. |
| [`.agent/skills/review_article/scripts/run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) | Add Stage 0 deterministic pre-flight + archetype classifier, `archetype` and `enable_web_verification` workflow args, archetype persona router (`<= 4` Stage 1 handles), Stage 3.5 `Subtractor` diff audit + max-1 bounded trim turn, and structured `review_followup` output for `ideas/` or `triage/`. |
| [`.agent/skills/review_article/resources/report-template.md`](../.agent/skills/review_article/resources/report-template.md) | Add `v2` template metadata (`**Rubric Version:** v2`, `**Archetype:**`, `**Compliance Gate:** PASS / FAIL`), dynamic active-persona sections, **Stage 3.5 Voice & Anti-Bloat Audit** summary, and **Garden Cartographer & Follow-Up Signals** table. |
| [`verify_links.sh`](../verify_links.sh) | Upgrade **Check 7** (`required_review_headings`, lines 399–404) to **Dual-Format Validation** (detailed below) so all `27` existing `v1` reports remain untouched and passing with zero retroactive churn. |
| [`reviews/README.md`](../reviews/README.md) & [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) | Keep the existing `reviews/README.md` index table schema compatible (`Article \| Category \| Review Report \| Before Score \| After Score \| Delta \| Date`), optionally appending `(v2 · archetype)` inside the report or badge note without breaking existing parsers. |

### 6.2 Dual-Format Check 7 Backward Compatibility (`verify_links.sh`)

Currently, [`verify_links.sh`](../verify_links.sh#L399-L404) enforces four fixed `v1` headings across every file in `reviews/`:
* `## 2. Before vs. After Scorecard (0–10)`
* `## 3. Reader Mode Review`
* `## 4. Subject Matter Expert (SME) Review`
* `## 5. Technical Architect & Repo Concept Review`

To prevent breaking the **27 existing `v1` review reports** while allowing `v2` archetype-routed reports (where `Technical Architect` may be replaced by `Human-Systems` + `Devil's Advocate` + `Garden Cartographer`):
* **Format Detection:** Check 7 inspects the report header for `^\*\*Rubric Version:\*\*\s*v2\b`.
* **Legacy `v1` Path (Default when absent):** Runs the exact existing `required_review_headings` check untouched across all 27 historical reports.
* **`v2` Path:** Verifies `**Archetype:**`, `**Compliance Gate:**`, `## 1. Executive Summary & Architectural Verdict`, `## 2. Before vs. After Scorecard (0–10)`, at least `3` active persona review sections matching the declared archetype, `## Stage 3.5: Voice, Concision & Anti-Bloat Audit` (or `Voice & Anti-Bloat Audit`), and `## Recommended Changes & Execution Log`, while still enforcing bidirectional links and `reviews/README.md` parity.

### 6.3 Cross-Ledger Synergy (`trails.json`, `ideas/backlog.json`, `triage/queue.json`)

All Stage 1/3.5/4 reviewers remain **strictly read-only** regarding repository ledgers:
* `Garden Cartographer` emits candidate `arc_id` / `trail_id` placements and `review_followup` ideas/triage notices in the workflow result JSON.
* `Evidence & Freshness Verifier` emits optional `freshness_horizon` metadata (`"6 months"`, `"12 months"`, `"evergreen"`).
* Ledger writes occur **only** through explicit single-writer tooling ([`manage_trails.py`](../.agent/skills/organize_readme/scripts/manage_trails.py), [`manage_ideas.py`](../.agent/skills/curate_ideas/scripts/manage_ideas.py), [`manage_triage.py`](../.agent/skills/triage_articles/scripts/manage_triage.py)) under `repo_write_lock()`.

---

## 7. Phased Execution Roadmap (`Phase 11A–11D`), Risk Mitigations & Acceptance Criteria

### Phase 11A — Hygiene, Drift Sync & Rubric Recalibration *(Non-Breaking)*
1. Update [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) to reflect **Check 12** (Liquid safety), **Check 13** (`articles/trails.json` Arcs/Trails), `2–3` related links parity with [`AGENTS.md`](../.agent/rules/AGENTS.md), Section 3 Dec 2026 pillars, per-parameter scoring anchors (`7.5–8.5` normal Strong vs. `9.0+` earned Evergreen), and explicit single-owner Invariant 1 guidance.
2. Update `philosophy_alignment_notes` wording in [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) (with `v1` fallback alias in `migrate_schema()`) and [`report-template.md`](../.agent/skills/review_article/resources/report-template.md).
3. **Acceptance Gate:** `schemas.py --self-test`, `run_review_workflow.py --self-test`, and `bash verify_links.sh` (Checks 1–13) pass with exit code `0`.

### Phase 11B — Stage 0 Gate, Archetype Router & Core Role Split
1. Implement Stage 0 deterministic pre-flight gate (`Compliance Gate: PASS / FAIL`) + `4`-archetype classifier in [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py) and `schemas.py`.
2. Split `Garden Cartographer (`G-`)` and `OSS Licensing Auditor (`O-`)` out of Lens 3, and add `Human-Systems Reviewer (`H-`)` for `reflective-philosophical` and `practical-field-guide` runs.
3. Implement **Dual-Format Check 7** in [`verify_links.sh`](../verify_links.sh) and `render_review_report_v2()` in `schemas.py`.
4. **Acceptance Gate:** Self-tests pass with mock archetype runs; pilot 1 `philosophy` essay and 1 `devops`/`tools` article without forcing Mermaid diagrams onto pure narrative prose; `bash verify_links.sh` passes Checks 1–13.

### Phase 11C — Adversarial (`Devil's Advocate`) & Stage 3.5 (`Subtractor`) Gates
1. Enable `Devil's Advocate (`D-`)` on `reflective-philosophical`, `comparative-licensing`, and opinionated `systems-tooling` reviews.
2. Add **Stage 3.5 `Voice, Concision & Anti-Bloat Editor (`V-`)`** diff check with max-1 bounded trim turn and deterministic ceiling clamps in `compute_scorecard()`.
3. **Acceptance Gate:** Empirical pilot confirms `After` scores differentiate cleanly across `7.5–9.4` instead of clustering uniformly at `9.0–9.5`, and word-count bloat on short narrative essays is blocked.

### Phase 11D — Opt-In External Evidence & Freshness Verifier *(Aligned with Deferred Phase 7D)*
1. Add opt-in `enable_web_verification: true` path (off by default in offline `research` sandboxes) enabling `Evidence & Freshness Verifier (`E-`)` to validate live URLs, DOIs, SPDX classifications, and volatile policy/version facts.
2. Emit structured `freshness_horizon` signals compatible with [`triage/queue.json`](../triage/queue.json) re-review scheduling.
3. **Acceptance Gate:** Offline `--self-test` and sandbox runs remain 100% deterministic with zero network dependency; opt-in verification mode passes targeted integration test.

### Risk & Pitfall Mitigations
* **`.agent/skills/README.md` Byte Budget (`20,363 / 20,480` bytes):** Only `117` bytes of headroom remain. Keep all Phase 11 enhancements inside [`review_article`](../.agent/skills/review_article/SKILL.md) (no new skill entry) and adjust the concise `review_article` summary line only if net bytes stay strictly `< 20,480`.
* **Retroactive Churn on `27` Existing Reports:** Dual-format Check 7 ensures zero edits are required to existing `reviews/**/*.md` files.
* **Token & Latency Creep:** Cap Stage 1 active personas at `<= 4` and run Stage 3.5 as a lightweight single-turn diff check (supports `reviewer_model` / `remediator_model` tiering).
* **Check 12 Jekyll Liquid Safety:** All new templates, Mermaid diagrams, and report headers must contain zero unguarded Liquid delimiters (`verify_links.sh` Check 12).

---

## 8. Proposal Implementation Checklist & Verification Record

- [x] **Phase 11A — Hygiene & Rubric Recalibration:** Synced [`rubric-and-repo-alignment.md`](../.agent/skills/review_article/references/rubric-and-repo-alignment.md) (`v2.0`) with Checks 12–13, `2–3` related links parity, Dec 2026 pillars, per-parameter behavioral anchors, and single-owner Invariant 1 rules; aligned [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) (`migrate_review_payload()`) and [`report-template.md`](../.agent/skills/review_article/resources/report-template.md).
- [x] **Phase 11B — Stage 0 Gate, Archetypes & Role Split:** Implemented `PREFLIGHT_GATE_SCHEMA`, `run_preflight_gate()`, `4`-archetype router, `Garden Cartographer`, `OSS Licensing Auditor`, `Human-Systems Reviewer`, `render_review_report_v2()`, and dual-format Check 7 in [`verify_links.sh`](../verify_links.sh) (27 legacy `v1` reports preserved untouched).
- [x] **Phase 11C — Adversarial & Anti-Bloat Gates:** Added `Devil's Advocate` (`D-`), Stage 3.5 `Subtractor` (`V-` / `SUBTRACTOR_AUDIT_SCHEMA` with max-1 bounded trim turn), and `compute_scorecard()` deterministic ceiling clamps (`<= 6.9` Compliance Gate `FAIL`, `<= 8.5` Subtractor bloat / deferred `Devil's Advocate`).
- [x] **Phase 11D — Opt-In Evidence & Freshness Verifier:** Added `Evidence & Freshness Verifier` (`E-`), opt-in `enable_web_verification` mode, offline Param `30 <= 9.0` cap, and `freshness_horizon` / `REVIEW_FOLLOWUP_SCHEMA` read-only ledger hints.

### Verification Summary (December 16, 2026)
* `schemas.py --self-test` (`21` schemas, Stage 0 gate, 5 ceiling clamps, v1 + v2 rendering) and `run_review_workflow.py --self-test` (6-stage archetype routing, Stage 3.5 trim turn, Phase 11D flag, v1 fallback) passed (`exit 0`).
* `bash verify_links.sh` passed all Checks 1–13 (`exit 0`), including Dual-Format Check 7 across all `27` existing `v1` reports and `.agent/skills/README.md` `< 20,480` bytes.
