# Evaluation Rubric & Repository Concept Alignment Reference (`v2.0`)

This reference defines the recalibrated `0–10` rating scale, **Stage 0** deterministic pre-flight compliance gate, **4 canonical article archetypes**, the **9-role evolved review catalog** (Params `1–30` across 8 Stage 1 roles + Stage 3.5 *Voice & Anti-Bloat Subtractor*), single-owner invariant boundaries, and the **ThoughtsInWords** philosophical and architectural standards ([Plan 10](../../../../plan/10-review-rubric-and-role-evolution-plan.md)).

> **Backward Compatibility Note (`v1 → v2.0`):** Legacy `v1` reviews (`Reader Mode` Params `1–4`, `Subject Expert` Params `5–8`, `Technical Architect` Params `9–12`) remain valid on disk across the 27 historical reports in [`reviews/README.md`](../../../../reviews/README.md) via dual-format **Check 7** in [`verify_links.sh`](../../../../verify_links.sh). All new `v2` reviews route `3–4` archetype-matched roles and offload deterministic metadata/Liquid checks to **Stage 0**.

---

## 1. Recalibrated Scoring Scale (`0–10`) & Ceiling Gates

Every active parameter is scored independently on a `0.0` to `10.0` scale (using increments of `0.5` or `1.0`) both **Before** and **After** remediation:

| Score Band | Tier | Recalibrated Interpretation & Ceiling Gate |
| :--- | :--- | :--- |
| **9.0 – 10.0** | **Evergreen / Exemplary** | **Earned, never automatic.** Requires: (1) Stage 0/4 `Compliance Gate: PASS`, (2) `0` unresolved `Critical` or `High` recommendations, (3) Stage 3.5 `bloat_flag == false`, (4) explicit survival of `Devil's Advocate` steelmanning when active, and (5) genuine original synthesis or operational depth beyond generic textbook coverage. |
| **7.5 – 8.9** | **Strong / Production-Ready** | **Expected landing zone for solid remediated articles.** Clear, accurate, well-linked, and genre-appropriate, with only minor residual trade-off gaps, unverified external URLs (offline mode), or slight structural density. |
| **5.5 – 7.4** | **Seedling / Developing** | Core thesis is visible, but lacks adversarial rigor, concrete operational or lived-domain nuance, primary evidence grounding, or garden interconnectivity. |
| **0.0 – 5.4** | **Draft / Needs Rework** | Superficial, technically inaccurate, triggers **Invariant 1** proprietary/open-core violations, exhibits severe LLM boilerplate/bloat, or is misaligned with repository philosophy. |

### Score Aggregation & Deterministic Anti-Inflation Clamps (`compute_scorecard()`)

* **Role Sub-Average:** Mean of the parameters owned by that active Stage 1 role (rounded to `1` decimal place).
* **Overall Composite Score:** Equal-weighted mean across all active Stage 1 role parameters (`3–4` roles × `3–4` parameters = `12–14` parameters per `v2` review, rounded to `1` decimal place out of `10.0`).
* **Scoring Integrity & 5 Deterministic Clamps:** Never inflate **After** scores artificially. `compute_scorecard()` in [`schemas.py`](../scripts/schemas.py) enforces five deterministic clamps automatically:
  1. **Deferred Parameter Clamp:** Holds `After <= Before` for any parameter whose Stage 1 recommendations all remained `Deferred`.
  2. **Compliance Gate Cap:** If the post-remediation Stage 0/4 `Compliance Gate` is `FAIL`, Overall Composite `After` is capped at **`<= 6.9`**.
  3. **Subtractor Bloat Cap:** If Stage 3.5 reports `bloat_flag == true` after the bounded trim pass, `Reader Mode` Params `1` and `2` are capped at **`<= 8.0`** and Overall Composite `After` is capped at **`<= 8.5`**.
  4. **Adversarial Resilience Cap:** If any `Critical` or `High` `Devil's Advocate` (`D-`) recommendation remains `Deferred`, Overall Composite `After` is capped at **`<= 8.5`**.
  5. **Offline Citation Cap:** Under offline `reviewer_type="research"` (`enable_web_verification=false`), `Evidence & Freshness` Param `30` is capped at **`<= 9.0`** unless sources are verified locally on disk.

---

## 2. Stage 0 Deterministic Pre-Flight Compliance Gate

Before any LLM reviewer runs, Python executes `run_preflight_gate()` in [`schemas.py`](../scripts/schemas.py) as a binary **`PASS / FAIL`** gate (replacing legacy LLM-scored Param `12`):

* **Checks Executed:**
  1. **Invariant 2 Naming & Path Safety:** `articles/<category>/<kebab-case>.md`, zero directory traversal or out-of-repo symlinks.
  2. **Invariant 3 Immutable Metadata, Bottom Ordering & Link Hygiene:** Valid `**Date:** Month Day, Year` (plus `**Last Updated:**` and `**Review:**` on post-review verification), bottom section ordering `## Related Articles` → `## References` (if present) → `## Changelog` (reverse chronological), zero bare `http(s)://` URLs (use explicit `[Title](https://...)` links for Jekyll/Kramdown), dual GFM+Kramdown same-page `#anchor` compatibility, and zero `scratch/` links.
  3. **Check 12 Jekyll / GitHub Pages Liquid Safety:** Zero unguarded Liquid delimiters outside balanced raw blocks.
  4. **Check 13 Topology Telemetry (`articles/trails.json`):** Reads current `ARC-XX` and `TRAIL-XX` membership, outbound relative `.md` link counts, and `## Related Articles` link count (`2–3` target per [`AGENTS.md`](../../../rules/AGENTS.md)).
  5. **Static Content Signals & Invariant 1 Trigger:** Counts fenced code blocks, Mermaid diagrams (`mermaid_count` / `has_mermaid`), local Markdown image embeds (`local_image_links` / `has_generated_image`, flagging broken or `scratch/` image links and validating `expected_image_path` PNG integrity/alt text on post-review verification), fable/allegory headings (`has_fable_section`, plus post-review validation of `## The Fable`, `### The Moral of the Story`, and decoding bridge when `include_fable=True`), named software/SPDX signals, volatile date mentions, and checks for the verbatim `Scope & Licensing Note` callout.

Stage 1 reviewers receive Stage 0 findings as read-only context and **must not** file duplicate recommendations for mechanical metadata or Liquid syntax checks already flagged by Stage 0.

---

## 3. Canonical Article Archetypes & Routing Matrix (`<= 4` Stage 1 Personas)

Stage 0 classifies each article into one of **4 canonical archetypes** (overridable via `Args["archetype"]` or `Args["roles"]`). Reader Mode's editorial content image generation (`Args["generate_image"] = True`), fable/allegory + decoding bridge section (`Args["include_fable"] = True`, benchmarked on [`vendor-lock-in-fable.md`](../../../../articles/philosophy/vendor-lock-in-fable.md)), and essence-capturing Mermaid chart (`Args["mermaid_essence"] = True`) are **enabled by default across all archetypes** (each overridable to `False`); verified PNGs are stored at `assets/images/<category>/<slug>.png`:

| Archetype | Default Categories & Signal Rules | Active Stage 1 Personas (`4`) | Invariant 1 `Scope & Licensing Note` | Genre-Fit & Visual Expectations |
| :--- | :--- | :--- | :--- | :--- |
| **`systems-tooling`** | `ai`, `cloud-native`, `devops`, `distributed-systems`, `frontend`, `testing`, `tools`, technical `design` | `Reader Mode` (`R-`)<br>`Subject Expert` (`S-`)<br>`Technical Architect & Security` (`A-`)<br>`OSS Licensing Auditor` (`O-`) | **Mandatory** whenever software tools, SDKs, or platforms are named | **Default enabled (`True`, overridable to `False`):** essence-capturing Mermaid chart (benchmarked on [`open-source-autonomous-kubernetes-remediation.md`](../../../../articles/devops/open-source-autonomous-kubernetes-remediation.md)), `generate_image=True` editorial illustration, `include_fable=True` allegory + decoding bridge, plus NFR & failure-mode matrix, binary/state rollback asymmetry, `When NOT to Use`, and primary RFCs/specs |
| **`reflective-philosophical`** | `philosophy`, human-centered `design`, fables, personal retrospectives | `Reader Mode` (`R-`)<br>`Human-Systems Reviewer` (`H-`)<br>`Devil's Advocate` (`D-`)<br>`Garden Cartographer` (`G-`) | **Conditional** (waived on pure human essays/fables; if software tools appear, Stage 0 swaps in `OSS Licensing Auditor`) | Authorial voice preservation, emotional signal fidelity, steelmanned counter-view; **default enabled (`True`, overridable to `False`):** `generate_image=True` editorial illustration, `include_fable=True` allegory + decoding bridge, and `mermaid_essence=True` conceptual Mermaid chart (inspired by [`vendor-lock-in-fable.md`](../../../../articles/philosophy/vendor-lock-in-fable.md)); set any flag to `False` for pure prose meditations |
| **`practical-field-guide`** | `travel`, `environment`, citizen/operator checklists | `Reader Mode` (`R-`)<br>`Subject Expert` (`S-`)<br>`Human-Systems Reviewer` (`H-`)<br>`Evidence & Freshness Verifier` (`E-`) | **Conditional** (required only if software apps/utilities are recommended) | Clear preconditions, lived-world safety/legal/accessibility boundaries, explicit `"As of Month Year"` framing for volatile rules; **default enabled (`True`, overridable to `False`):** `mermaid_essence=True` process flow, `generate_image=True` editorial illustration, and `include_fable=True` allegory + decoding bridge |
| **`comparative-licensing`** | `licensing`, multi-option `vs.` / decision-matrix evaluations | `Reader Mode` (`R-`)<br>`OSS Licensing Auditor` (`O-`)<br>`Devil's Advocate` (`D-`)<br>`Technical Architect & Security` (`A-`) | **Mandatory** | Symmetric criteria, exact SPDX identifiers, switching/exit costs, non-obvious failure modes, explicit "when alternative wins" conditions; **default enabled (`True`, overridable to `False`):** `mermaid_essence=True` decision flow, `generate_image=True` editorial illustration, and `include_fable=True` allegory + decoding bridge |

---

## 4. Evolved Role Catalog & Evaluation Parameters (`1–30`)

### 4.1 Core & Specialist Stage 1 Roles

#### `Reader Mode` (`reader-mode-reviewer`, prefix `R-`, Params `1–4`)
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **1** | **Executive Clarity & Hook (`## Summary` & `## Key Points`)** | Does the title, `## Summary`, and (where genre-appropriate) `## Key Points` immediately communicate why the topic matters and deliver a crisp 30-second takeaway? |
| **2** | **Narrative Flow & Cognitive Load** | Does the piece progress logically from framing to mental model to resolution without walls of text, repetitive motifs, or abrupt jumps? When `include_fable=True` (default enabled), verify the transition from the fable/moral into the decoding bridge and main analytical body stays smooth (see below). |
| **3** | **Genre-Fit Visuals & Scannability** | Are tables, callouts, structured lists, and diagrams used effectively? Includes two default-enabled Reader Mode visual capabilities (each overridable to `False`):<br>• **Mermaid Essence Chart (`mermaid_essence=True` default across all archetypes):** benchmarked on [`open-source-autonomous-kubernetes-remediation.md`](../../../../articles/devops/open-source-autonomous-kubernetes-remediation.md), distilling the core pure-OSS loop, control flow, or mental model in a crisp, Liquid-safe chart.<br>• **Content Image Brief (`generate_image=True` default):** Read-only `visual_brief` (`VISUAL_BRIEF_SCHEMA`) targeting `assets/images/<category>/<slug>.png`, produced in **Stage 2.5** via `image-generator` and embedded in **Stage 3** with accessible alt text and concise italic caption (excluding proprietary vendor logos when Invariant 1 applies). |
| **4** | **Accessibility & Actionable Takeaway** | Is specialist jargon contextualized cleanly? Does the reader leave with a memorable mental model, decision heuristic, or grounded perspective? When `include_fable=True` (default enabled), verify the fable distills a crisp moral and names where the metaphor simplifies reality (see below). |

##### Fable / Allegory Section (`include_fable=True`, default enabled)

* **Benchmark:** [`articles/philosophy/vendor-lock-in-fable.md`](../../../../articles/philosophy/vendor-lock-in-fable.md) (`## The Fable` → `### The Moral of the Story` → `### Decoding the Fable: ...`).
* **3-Part Anatomy:**
  1. **`## The Fable` (`### <Story Title>`):** A concise, memorable allegory with concrete characters and a central tension that makes an abstract concept immediately graspable without dry jargon.
  2. **`### The Moral of the Story`:** `2–4` crisp takeaway points distilling the story's lesson.
  3. **`### Decoding the Fable` Bridge & Caveat:** A Markdown mapping table (`Fable Element | Real-World Equivalent | Mechanism / Failure Mode`) connecting each motif to the essay's real-world concepts, paired with an explicit `simplification_caveat` naming where the metaphor compresses production or human complexity (*Engineer's Philosophy* guardrail).
* **Stage 1 Read-Only Contract (`fable_brief`):** When `Args["include_fable"] = True` (default; set `False` to skip), Stage 1 `Reader Mode` stays strictly read-only and populates `fable_brief` (`FABLE_BRIEF_SCHEMA`) plus an `R-` recommendation under `param_id: 2` or `param_id: 4`.
* **Placement, Pure-OSS Hygiene & Subtractor Protection:** Place after `## Key Points` (and any editorial illustration) before the main analytical body—never above `# Title` or splitting `**Date:**` / `**Last Updated:**` / `**Review:**` / `Scope & Licensing Note`. When `requires_oss_mandate=True`, exclude proprietary vendor names, SaaS trademarks, and open-core product branding inside the fable and mapping table. Stage 3.5 *The Subtractor* protects enabled fable sections from false-positive bloat/genre-mismatch flags while still auditing prose concision and cliché transitions.

#### `Subject Expert` (`subject-expert-reviewer`, prefix `S-`, Params `5–8`)
*(Focuses strictly on domain truth, depth, citations, and currency; **does not** audit Invariant 1 licensing when `OSS Licensing Auditor` is active.)*
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **5** | **Technical & Domain Accuracy** | Are protocols, APIs, CLI flags, system mechanics, physiological/regulatory rules, or domain arguments factually sound and free of misleading simplifications? |
| **6** | **Depth of Insight & Edge Cases** | Does the piece address non-obvious nuances, production failure modes, race conditions, real-world friction, or operational constraints? |
| **7** | **Citations, Specifications & Evidence** | Are quantitative and domain claims backed by authoritative primary sources, standards (RFCs, official specs, peer-reviewed literature), and preserved intact in `## References`? |
| **8** | **Domain Completeness & Currency** | Does the article reflect current domain realities (rollout, deprecation, maintenance, regulatory shifts) and avoid glaring omissions? |

#### `Technical Architect & Security` (`technical-architect-reviewer`, prefix `A-`, Params `13–15`)
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **13** | **Architectural Soundness, NFRs & When NOT to Use** | Are topologies evaluated for scalability, latency/consistency bounds, TCO/maintenance tax, and explicit boundary conditions specifying *when not to use* an approach? |
| **14** | **Security Boundaries, Threat Model & Day-2 Resilience** | Are trust boundaries, cryptographic guarantees (e.g., provenance vs. freshness), secret/PII hygiene, failure-domain isolation, and air-gapped survivability addressed? |
| **15** | **Rollback Symmetry, Blast Radius & Socio-Technical Realism** | Does the design handle partial failure, binary-vs-state rollback asymmetry, organizational incentives, and migration friction without falling into the *Engineer's Philosophy* trap? |

#### `OSS Licensing Auditor` (`oss-licensing-auditor`, prefix `O-`, Params `16–18`)
*(Single authoritative owner of **Invariant 1**.)*
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **16** | **OSI License & SPDX Verification** | Are all recommended tools, SDKs, and platforms strictly OSI-approved pure open source with accurate SPDX identifiers and zero proprietary, SaaS-only, BSL/SSPL/ELv2, or open-core ("Community Edition") inclusions? |
| **17** | **Digital Sovereignty, Portability & Exit Costs** | Does the piece respect user-owned files, open wire/storage standards, self-hostability, and realistic switching/egress costs? |
| **18** | **Scope & Licensing Note Applicability** | When software/systems are covered, is the exact verbatim Invariant 1 `Scope & Licensing Note` present beneath header metadata (and omitted cleanly when inapplicable)? |

#### `Garden Cartographer` (`garden-cartographer-reviewer`, prefix `G-`, Params `19–21`)
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **19** | **Digital Garden Interconnectivity (`2–3` Related Links + Inline Bridges)** | Does `## Related Articles` connect meaningfully to `2–3` (up to `4` for hub essays) valid relative `.md` targets per [`AGENTS.md`](../../../rules/AGENTS.md) Invariant 3, reinforced by natural inline body links? |
| **20** | **Arc & Cross-Cutting Trail Placement (`articles/trails.json`)** | Does the essay integrate cleanly into its [`articles/trails.json`](../../../../articles/trails.json) `ARC-XX` sequence (`ARC_NAV` continuity) or cross-category `TRAIL-XX` progression without forced pairing? |
| **21** | **Corpus Canon Coherence & Follow-Up Signals** | Does the piece reconcile terminology with sibling garden essays (avoiding silent contradictions) and emit actionable read-only `review_followups` for `ideas/`, `triage/`, or `trails`? |

#### `Human-Systems Reviewer` (`human-systems-reviewer`, prefix `H-`, Params `22–24`)
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **22** | **Inner Architecture & Emotional Signal Fidelity (Pillar 1)** | Does the essay treat emotion as valid signal rather than noise, naming concrete lived experience (fatigue, fear, loss of agency) rather than abstracting it away? |
| **23** | **Structural Constraints & Pragmatic Resilience (Pillar 4)** | Does the framing account for caregiving, shift work, financial buffers, institutional inertia, and finite human energy instead of assuming idealized autonomy? |
| **24** | **Human Boundaries, Agency & Honest Disclaimers** | Where advice touches health, mental wellbeing, immigration, or personal finance, does it state clear non-clinical/non-legal boundaries and preserve reader agency? |

#### `Devil's Advocate` (`adversarial-critic-reviewer`, prefix `D-`, Params `25–27`)
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **25** | **Steelmanned Counter-Argument & Thesis Resilience** | Does the article confront and answer the strongest credible counter-argument rather than arguing against a weak strawman? |
| **26** | **Engineer's Philosophy Anti-Oversimplification** | Does the piece resist treating psychological, organizational, or socio-legal complexity as a simple "bug" solved by a diagram, checklist, or single abstraction? |
| **27** | **Epistemic Humility, Hidden Assumptions & Falsifiability** | Are survivorship bias, unstated preconditions, and concrete conditions under which the thesis fails or reverses explicitly named? |

#### `Evidence & Freshness Verifier` (`evidence-freshness-verifier`, prefix `E-`, Params `28–30`)
| # | Parameter | What to Assess (`0–10`) |
| :-: | :--- | :--- |
| **28** | **Claim-to-Source Grounding & Primary Evidence** | Are specific statistics, regulations, benchmarks, and causal claims directly supported by primary citations rather than unattributed assertions? |
| **29** | **Temporal Framing & Volatility Hygiene** | Are time-sensitive claims (visa rules, software versions, pricing/policy shifts) anchored with explicit `"As of Month Year"` framing separated from durable principles? |
| **30** | **External Verification & Decay-Horizon Readiness** | Under opt-in `enable_web_verification`, are live URLs/DOIs/SPDX statuses verified; otherwise is the `freshness_horizon` (`6 months` / `12 months` / `evergreen`) accurately declared? *(Capped `<= 9.0` offline.)* |

### 4.2 Stage 3.5 Post-Remediation Gate: `Voice & Anti-Bloat Editor` (`editorial-craft-reviewer`, prefix `V-`)

Runs after Stage 3 remediation on the `(before_article_text, after_article_text)` diff (`SUBTRACTOR_AUDIT_SCHEMA`):
* Detects additive LLM boilerplate, "checklist padding", repeated examples across consecutive sections, and genuinely redundant diagrams/tables that weaken clarity (while protecting enabled `generate_image=True` illustrations, `include_fable=True` fable/moral/decoding sections, and `mermaid_essence=True` essence diagrams from false-positive bloat flags, auditing only caption/prose concision, clutter, and cliché transitions).
* Emits `bloat_flag` (`true | false`), `voice_preservation_score` (`0–10`), `genre_fit_ok` (`true | false`), and targeted trim recommendations (`V-01`, `V-02`). Triggers at most **1** bounded trim pass before Stage 4 re-verification.

### 4.3 Single-Owner Invariant & Concern Map

| Concern / Invariant | Authoritative Owner | Non-Owning Roles |
| :--- | :--- | :--- |
| `kebab-case.md`, `**Date:**`, `**Last Updated:**`, `**Review:**`, bottom order, Liquid Check 12 | **Stage 0 Deterministic Gate** | Never scored or duplicated by LLM reviewers |
| Invariant 1 Pure OSS compliance, SPDX IDs, open-core/BSL exclusion, `Scope & Licensing Note` | **OSS Licensing Auditor (`O-`)** *(when active)* | `Subject Expert` and `Architect` omit duplicate Invariant 1 recs |
| Systems NFRs, threat boundaries, rollback asymmetry, `When NOT to Use` | **Technical Architect & Security (`A-`)** | `Reader Mode` checks clarity only |
| Emotional honesty, structural human limits, boundary disclaimers | **Human-Systems Reviewer (`H-`)** | `Devil's Advocate` tests thesis rigor, not tone |
| Steelmanned counter-argument, falsifiability, Engineer's Philosophy pitfall | **Devil's Advocate (`D-`)** | `Architect` defers thesis-level skepticism to `D-` when active |
| `## Related Articles` (`2–3`), `articles/trails.json`, `ARC_NAV`, sibling overlap | **Garden Cartographer (`G-`)** | Other roles do not prescribe link counts |
| Post-remediation concision, anti-repetition, voice preservation | **Stage 3.5 Subtractor (`V-`)** | Stage 1 roles do not audit the Stage 3 diff |

---

## 5. Repository Concept & Philosophy Alignment Checklist

Per the root [README.md](../../../../README.md) and [articles/README.md](../../../../articles/README.md), active reviewers (`Technical Architect & Security`, `Human-Systems Reviewer`, `Devil's Advocate`, `OSS Licensing Auditor`, and `Garden Cartographer`) enforce these core pillars:

1. **Inner Architecture, Emotional Multitudes & Undivided Presence:**
   * Balances analytical rigor with lived human reality—treating emotions as signal rather than noise, naming the concrete discomfort beneath overthinking, and respecting behavioral guardrails (*Slow Navigator*) and unforced clarity (*Shanta*).
2. **Living with Gaps, Phantoms & Graceful Impermanence:**
   * Recognizes moving targets and the permanent gap between design goals and actualities under constraints, favoring durable fundamentals alongside modular, replaceable cores over fragile dogma.
3. **Digital Sovereignty, Calm Agency & Intellectual Humility:**
   * Prefers user-owned files, local-first autonomy, calm peripheral interfaces, and explicit boundary conditions/assumptions—treating knowledge as evolving rather than finished.
4. **Pragmatic Resilience & Systemic Connective Tissue:**
   * Grounds ideas in real-world turbulence (financial buffers, career shifts, maintenance burden, cross-team dependencies) and links isolated technical mechanisms back to broader [`articles/trails.json`](../../../../articles/trails.json) Arcs and Cross-Cutting Trails.
5. **Guarding Against the "Engineer's Philosophy" Pitfall:**
   * *Critical check from `README.md`:* Analytical deconstruction **risks over-simplifying deep-seated systemic, organizational, socio-legal, or psychological problems by treating them as simple "bugs" fixed by a quick perspective shift or silver-bullet pattern.**
   * **Verify:** Does the article acknowledge organizational incentives, legacy constraints, socio-technical friction, or migration costs—rather than pretending a diagram or single abstraction eliminates systemic complexity?
6. **Radical Responsibility, Craft & Control-Plane Integrity:**
   * Takes ownership of precision in language ("words") and architecture ("thoughts"), ensuring references, trade-offs, deviations, failure modes, Check 12 Jekyll Liquid safety, Check 13 `trails.json` topology parity, and Check 14 companion utilities (`utils/`) integrity are respected.
7. **Pure Open-Source Systems Mandate (Invariant 1):**
   * Articles covering tools, frameworks, or software architectures must include **only pure open-source systems** governed by OSI-approved open-source licenses with the full feature set self-hostable and free of vendor lock-in or paywalled tiers.
   * **Exclude:** Premium/commercial-only systems, proprietary/vendor-locked systems, and community-based/open-core ("Community Edition") or source-available (`BSL`, `SSPL`, `ELv2`) systems.
   * **Verify:** Confirm non-qualifying systems are absent from prose, tables, and diagrams, and verify the article includes `> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.` when covering systems/tooling.
