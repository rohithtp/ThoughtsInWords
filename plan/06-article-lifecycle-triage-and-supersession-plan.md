# 06 — Article Lifecycle Triage, Rewrite & Supersession Plan

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [05 — Idea Curation Agent & Skill Management Plan](./05-idea-curation-agent-and-skill-plan.md)  
**Status:** Planned (Phase 8A–8C; Design Decisions Locked & Seeded [`triage/`](../triage/README.md) Ledger Active — December 5, 2026)  
**Created:** December 5, 2026  
**Last Updated:** December 5, 2026  

---

## 1. Executive Purpose & Problem Statement

**ThoughtsInWords** now governs authoring ([`create_article`](../.agent/skills/create_article/SKILL.md)), revising ([`update_article`](../.agent/skills/update_article/SKILL.md)), simplifying ([`simplify_article`](../.agent/skills/simplify_article/SKILL.md)), auditing ([`review_article`](../.agent/skills/review_article/SKILL.md)), retiring/superseding ([`retire_article`](../.agent/skills/retire_article/SKILL.md)), identity revaluation ([`revaluate_garden`](../.agent/skills/revaluate_garden/SKILL.md)), and upstream new-idea curation ([`curate_ideas`](../.agent/skills/curate_ideas/SKILL.md)) through a **Pure Hybrid Control Plane** ([`.agent/skills/README.md`](../.agent/skills/README.md), [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md)).

However, while Phase 7 solved upstream picking for **new** articles (`curate_ideas` → `create_article`), deciding **which existing articles** in the 122-article corpus should be **superseded**, **archived**, **consolidated**, **rewritten**, or **metadata-hygiene patched** remains ad-hoc:

1. **No Existing-Article Triage Layer:** [`curate_ideas`](../.agent/skills/curate_ideas/SKILL.md) is intentionally isolated from mutating or triaging `articles/`, while [`retire_article`](../.agent/skills/retire_article/SKILL.md) and [`review_article`](../.agent/skills/review_article/SKILL.md) only act on an *already-selected* `article_path`.
2. **Telemetry Blind Spots in `scan_garden_drift.py`:** [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) sorts unreviewed candidates purely by `(pub_date or date.max)` (line 117), which pushes all undated and non-standard ISO-dated legacy stubs to the *bottom* of `--top-candidates` and checks zero content-level signals (Invariant 1 violations, LLM chat leaks, H1/frontmatter defects, or duplicate pairs).
3. **Token Waste & Hammer-Nail Bias:** Running `review_article` across 108 unreviewed articles just to prioritize them wastes tokens and biases toward in-place editing when an article should instead be superseded or archived; conversely, adding discovery to `retire_article` biases toward retirement when deep remediation or consolidation is warranted.
4. **No Persistent Exemption Memory:** Without a canonical state store recording `exempt` or `deferred` decisions (and content hashes), intentional concise fables, manifestos, or multi-part philosophy arcs get repeatedly re-flagged on every audit.

**Phase 8** introduces a dedicated existing-article lifecycle triage capability (`triage_articles`, Skill #10) paired with a public `triage/` File-Over-App ledger (`triage/queue.json` + `triage/README.md`) and a targeted date-sorting fix in [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py).

---

## 2. New Skill vs. Existing Skill Evaluation (`0–10` Architectural Matrix)

Evaluated using the 6-parameter conversion rubric defined in [02 — Skills-to-Agents Evaluation & Target Architecture](./02-skills-to-agents-evaluation-and-architecture.md):

| Required Attribute (`0–10`) | Weight | Option T1: Extend `retire_article` | Option T2: Extend `revaluate_garden` | **Option T3: New Pure-Hybrid `triage_articles` Skill (Skill #10) + `scan_garden_drift.py` Fix** *(Recommended & Locked)* |
| :--- | :---: | :---: | :---: | :---: |
| **Classification Accuracy (Supersede vs. Archive vs. Merge vs. Rewrite)** | `25%` | `5.0` | `7.2` | **`9.6`** |
| **Control-Plane Symmetry & Separation of Concerns** | `20%` | `4.5` | `6.5` | **`9.8`** |
| **Context Efficiency (Static Pre-Filter + Scoped Read-Only Analysts)** | `20%` | `6.5` | `8.0` | **`9.5`** |
| **Human Editorial Control & Exemption Memory** | `15%` | `7.0` | `7.0` | **`9.6`** |
| **Deterministic Scoring & Verification Gate Parity** | `10%` | `8.0` | `8.8` | **`9.4`** |
| **Operational Maintainability (Low Skill Sprawl)** | `10%` | `8.0` | `8.5` | **`8.6`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`6.1`** | **`7.5`** | **`9.5`** |

### Why Option T3 (`9.5`) and Not T1 or T2
* **Why not Option T1 (`6.1`):** `retire_article` is a heavy 4-stage execution pipeline for a chosen retirement target. Giving it corpus-wide discovery introduces a "hammer-nail" retirement bias on essays that merely need `review_article` or `update_article`.
* **Why not Option T2 (`7.5`):** `revaluate_garden` runs on a macro cadence (`+25` articles or quarterly) to realign root narrative (`README.md`, `articles/README.md`, `rubric-and-repo-alignment.md`, `plan/04`). Overloading it with per-article editorial triage, persistent `exempt` state, and closed-loop handoffs into `retire_article`/`review_article` conflates macro identity drift with per-article maintenance.
* **Why Option T3 (`9.5`):** Mirrors [`curate_ideas`](../.agent/skills/curate_ideas/SKILL.md) (Option C3) cleanly, creating full lifecycle symmetry:
  * **Upstream New Content:** `curate_ideas` (`ideas/`) → human `pick` → `create_article`
  * **Upstream Existing-Content Maintenance:** `triage_articles` (`triage/`) → human `pick` / `exempt` → `retire_article` | `review_article` | `update_article` | `simplify_article`
  * **Macro Garden Identity:** `revaluate_garden` → `README.md` / `articles/README.md` / `plan/04`

---

## 3. Empirical Verification Against the 122 Live Articles (December 5, 2026 Audit)

A full audit of all **122 active articles** (`14` reviewed, `108` unreviewed, `1` archived) confirmed both the structural blind spots in current tooling and concrete live triage targets.

### 3.1 Verified Tooling Findings
1. **`scan_garden_drift.py` Line 117 (`pub_date or date.max`) Bug:** 22 articles lack a `**Date:**` header and 2 use non-standard ISO dates (`2026-01-19`, `2026-01-20`). Sorting by `pub_date or date.max` buries these 24 unparsed files—which include the roughest legacy stubs and raw LLM pastes—at the bottom of `--top-candidates`.
2. **Why Static Rules Alone Are Insufficient:** Static keyword/length sweeps flag legitimate essays such as [`file-over-app-manifesto.md`](../articles/philosophy/file-over-app-manifesto.md) (references proprietary tools to *critique* vendor lock-in), [`vendor-lock-in-fable.md`](../articles/philosophy/vendor-lock-in-fable.md) (intentionally concise fable), and [`chasing-different-phantoms-in-information-development.md`](../articles/philosophy/chasing-different-phantoms-in-information-development.md) (intentional expansion of a two-part series). Pairing a **deterministic static pre-scanner** with **two scoped read-only semantic analysts** eliminates both blind spots and false positives.

### 3.2 Verified Live Corpus Disposition Summary

| Disposition Bucket | Target Execution Skill | Verified Live Articles & Observed Evidence |
| :--- | :--- | :--- |
| **1. Supersede (Pure-OSS Replacement)** | [`retire_article`](../.agent/skills/retire_article/SKILL.md) (`mode="supersede"`) | • [`antigravity-with-stitch.md`](../articles/ai/antigravity-with-stitch.md) (`329w`) & [`how-to-connect-google-stitch.md`](../articles/ai/how-to-connect-google-stitch.md) (`745w`) — same-day pair centered on proprietary Google Stitch + Antigravity IDE + Figma (direct Invariant 1 violation, mirroring archived [`vercel-sandbox.md`](../archive/cloud-native/vercel-sandbox.md)).<br>• [`google-password-manager-sync-strategy.md`](../articles/tools/google-password-manager-sync-strategy.md) (`836w`) — centered on proprietary Google Password Manager + Safari/Chrome (also uses `## Related` instead of `## Related Articles`); supersede with a pure-OSS cross-device sync architecture (e.g., KeePassXC + Syncthing / Vaultwarden).<br>• [`replacing-on-call-with-clopus-watcher.md`](../articles/devops/replacing-on-call-with-clopus-watcher.md) (`319w`) — missing `**Date:**`, centered on proprietary Claude AI / Claude Code, with literal LLM chat leaks at lines 3 & 50 (*"Would you like me to draft a summary..."*). |
| **2. Archive Outright (Retire Without Replacement)** | [`retire_article`](../.agent/skills/retire_article/SKILL.md) (`mode="archive"`) | • [`markdown-editors-for-scribd-upload.md`](../articles/tools/markdown-editors-for-scribd-upload.md) (`373w`) — starts with literal chat preamble (*"Here’s a suggested title..."*), no `#` H1, no `**Date:**`, recommends proprietary Typora & SaaS Scribd.<br>• [`irctc-prediction-apps-2026.md`](../articles/travel/irctc-prediction-apps-2026.md) (`518w`) — year-stamped (`2026`) listicle of proprietary commercial apps (ConfirmTkt, ixigo, Trainman, RailYatri, RailRestro), missing `**Date:**` & `## Related Articles`.<br>• [`singapore-tourist-business-visa-guide-for-indian-citizens-2026.md`](../articles/travel/singapore-tourist-business-visa-guide-for-indian-citizens-2026.md) (`264w`) — raw chat paste (*"Here's a step-by-step guide..."*), no H1, no H2, missing `**Date:**`, ephemeral year-stamped rules. |
| **3. Consolidate / Merge & Supersede** | [`update_article`](../.agent/skills/update_article/SKILL.md) + [`retire_article`](../.agent/skills/retire_article/SKILL.md) | • [`github-pages-markdown-search.md`](../articles/frontend/github-pages-markdown-search.md) (`688w`, Jul 29) + [`static-site-search-open-source.md`](../articles/frontend/static-site-search-open-source.md) (`750w`, Jul 29) — published the same day covering the same search engines (Pagefind, Lunr.js, Fuse.js, Orama); fold GitHub Pages Liquid/Actions patterns into one canonical guide and supersede the duplicate.<br>• *(Editorial review candidate)* [`chasing-the-phantom-in-information-development.md`](../articles/philosophy/chasing-the-phantom-in-information-development.md) (`1129w`, Mar 3) vs. [`chasing-different-phantoms-in-information-development.md`](../articles/philosophy/chasing-different-phantoms-in-information-development.md) (`1913w`, Mar 3) — explicitly decide via `exempt` (keep as a 2-part arc) or `consolidate`. |
| **4. Deep Rewrite / Remediation (Keep Slug)** | [`review_article`](../.agent/skills/review_article/SKILL.md) | • **Invariant 1 Partial Violations (Remove Paid/Open-Core Tiers & Add `Scope & Licensing Note`):** [`burp-proxy-alternatives.md`](../articles/tools/burp-proxy-alternatives.md) (includes paid/freemium Caido), [`basecoat-alternatives.md`](../articles/frontend/basecoat-alternatives.md) (recommends Preline Pro & Flowbite Pro paid tiers), [`taskade-open-source-alternatives.md`](../articles/tools/taskade-open-source-alternatives.md) (H1 typo *"alternauves"*, missing `**Date:**`, LLM chat leak at line 62), [`sarvam-ai-models-guide.md`](../articles/ai/sarvam-ai-models-guide.md) (mixes open-weight LLMs with API-only closed Saaras/Bulbul/Vision models), [`notepad-progression-and-alternatives.md`](../articles/tools/notepad-progression-and-alternatives.md) (`435w`, reframable around pure-OSS editors).<br>• **Raw Drafts, Broken Structure & Thin Stubs:** [`awg-pollution-defense-report-2026.md`](../articles/environment/awg-pollution-defense-report-2026.md) (`142w`, 0 links, missing `**Date:**`), [`git-worktree-vs-branches.md`](../articles/devops/git-worktree-vs-branches.md) (no H1, missing `**Date:**`, LLM leak at line 54), [`xaml-studio-open-source-summary.md`](../articles/frontend/xaml-studio-open-source-summary.md) (`371w`, malformed `# ##` H1, missing `**Date:**`), [`vercel-ai-sdk-6.md`](../articles/ai/vercel-ai-sdk-6.md) (`409w`, missing `**Date:**`, 0 H2s), [`htmx-manifesto-summary.md`](../articles/frontend/htmx-manifesto-summary.md) (`435w`, duplicate `#` H1s, missing `**Date:**`), [`cloud-native-applications.md`](../articles/cloud-native/cloud-native-applications.md) (`408w`, missing `**Date:**`). |
| **5. Batch Metadata & Format Hygiene** | [`update_article`](../.agent/skills/update_article/SKILL.md) / [`simplify_article`](../.agent/skills/simplify_article/SKILL.md) | • **22 articles** missing `**Date:**` (recoverable via `git log --diff-filter=A`) + **2 ISO-formatted dates** ([`jj-usage-and-git-comparison.md`](../articles/devops/jj-usage-and-git-comparison.md), [`ripple-framework-summary.md`](../articles/frontend/ripple-framework-summary.md)) + **1 YAML frontmatter** ([`podpdf-usage-guide.md`](../articles/tools/podpdf-usage-guide.md)).<br>• **69 articles** missing `## Related Articles` (prioritize batch backfill on active hubs). |

---

## 4. Pure Hybrid Topology & Target File Layout (Option T3)

```mermaid
flowchart TD
    User["User Intent (Scan / Analyze / List / Pick / Exempt)"] --> Skill["Thin Routing Skill: triage_articles"]

    Skill -->|"scan / list / pick / exempt / defer"| Store["Deterministic Pre-Scanner & Store: manage_triage.py"]
    Skill -->|"analyze (flagged shortlist only)"| TriageWF["run_workflow: run_triage_workflow.py"]

    subgraph TriageWF["Read-Only Parallel Semantic Analysts"]
        A1["Sovereignty & Invariant Auditor (Invariant 1 vs. critique)"]
        A2["Overlap, Depth & Rewrite Analyst (Duplicates, stubs, series)"]
    end

    A1 & A2 -->|"TRIAGE_VERDICT_SCHEMA"| Store
    Store -->|"Atomic JSON write + zero-clock render"| Ledger["Public triage/queue.json + triage/README.md"]

    Store -->|"pick (supersede / archive)"| Retire["retire_article -> run_retire_workflow.py"]
    Store -->|"pick (rewrite)"| Review["review_article -> run_review_workflow.py"]
    Store -->|"pick (consolidate / hygiene)"| Content["update_article / simplify_article -> run_content_workflow.py"]

    Retire & Review & Content -->|"INDEX_HANDOFF_SCHEMA"| Reconcile["reconcile_indexes.py"]
    Reconcile -->|"Mark resolved"| Store
    Reconcile -->|"Checks 1-11"| Gate["verify_links.sh (Exit 0)"]
    Ledger -->|"Check 11"| Gate
```

### Planned Repository Files (Phase 8A–8C)

* **Control Plane (Planned Skill #10 — MIT licensed):**
  * `.agent/skills/triage_articles/SKILL.md` — thin router supporting `scan`, `analyze`, `list` / `recommend`, `pick`, `exempt` / `defer`, and `resolve`.
  * `.agent/skills/triage_articles/references/triage-rubric.md` — weighted `0–10` urgency rubric, static detector heuristics, and false-positive exemption rules.
  * `.agent/skills/triage_articles/scripts/manage_triage.py` — standard-library Python 3.11+ deterministic pre-scanner, single-writer queue store, `compute_triage_score()` caller, zero-clock `triage/README.md` renderer, Check 11 verifier (`--verify`), and offline `--self-test`.
  * `.agent/skills/triage_articles/scripts/run_triage_workflow.py` — `run_workflow` orchestrator spawning two read-only parallel semantic analysts over the flagged shortlist with strict JSON Schema outputs and an offline `--self-test`.
* **File-Over-App Triage Ledger (Seeded Public Top-Level `triage/` Layer, CC BY 4.0 prose, isolated from `articles/` metrics):**
  * [`triage/queue.json`](../triage/queue.json) — canonical schema-validated source of truth (`TRIAGE_QUEUE_SCHEMA`, seeded with all 35 verified corpus findings + 69 `## Related Articles` backfill targets).
  * [`triage/README.md`](../triage/README.md) — deterministically rendered public dashboard parallel to [`ideas/README.md`](../ideas/README.md), [`reviews/README.md`](../reviews/README.md), and [`archive/README.md`](../archive/README.md) (linked from [`README.md`](../README.md) in Phase 8C; never hand-edited).
* **Shared Contracts & Control-Plane Updates:**
  * [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) — add `TRIAGE_ITEM_SCHEMA`, `TRIAGE_QUEUE_SCHEMA`, `TRIAGE_VERDICT_SCHEMA`, `TRIAGE_ANALYSIS_RESULT_SCHEMA`, `TRIAGE_PICK_HANDOFF_SCHEMA`, `compute_triage_score()`, and `validate_triage_item_invariants()`.
  * [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py) — fix line 117 `(pub_date or date.max)` sorting so undated / non-standard-dated articles surface at the top of `--top-candidates` (and emit `triage/` count telemetry).
  * [`run_retire_workflow.py`](../.agent/skills/retire_article/scripts/run_retire_workflow.py), [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py), and [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) — accept optional `triage_id` context and auto-mark `resolved` after [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) + [`verify_links.sh`](../verify_links.sh) exit `0`.
  * [`pyproject.toml`](../pyproject.toml), [`pyrightconfig.json`](../pyrightconfig.json), [`verify_links.sh`](../verify_links.sh) (Check 8 engines #9–#10 + **Check 11**), [`.agent/skills/README.md`](../.agent/skills/README.md), and [`README.md`](../README.md).

---

## 5. Triage Data Model, Lifecycle State Machine & Exemption Memory

### 5.1 Canonical Record Schema (`TRIAGE_ITEM_SCHEMA`)

Each entry in `triage/queue.json` captures structured fields validated prior to any write:

| Field Group | Fields | Constraints & Purpose |
| :--- | :--- | :--- |
| **Identity** | `id`, `article_path`, `category` | Immutable ID (`TRIAGE-001`); repo-relative POSIX path (`articles/<cat>/<slug>.md`); validated against the 12 active categories |
| **Static & Overlap Signals** | `static_signals[]`, `overlap_targets[]`, `content_sha256` | Machine-detected flags (`missing_date`, `llm_chat_leak`, `broken_h1`, `oss_title_hit`, `paid_tier_mention`, `thin_stub`, `year_stamped`, `missing_related`, `title_overlap`); SHA-256 of article text for re-open detection |
| **Classification & Action** | `disposition`, `recommended_action`, `recommended_replacement_slug` | Disposition enum: `{supersede, archive, consolidate, rewrite, metadata_hygiene, exempt}`; actionable summary & optional target slug when superseding |
| **Scoring** | `scores{...}`, `urgency_score` | 5 parameter scores (`0.0–10.0`) + Python-computed `urgency_score` (`0.0–10.0`) |
| **Lifecycle & Exemption Audit** | `status`, `detected_date`, `last_updated`, `resolved_date`, `resolution_ref`, `disposition_reason` | Status enum: `{detected, triaged, queued, in_progress, resolved, exempt, deferred}`; records `resolution_ref` (archived path, review report, or updated article) and human exemption/deferral rationale |

### 5.2 Lifecycle State Machine & Exemption Memory

```mermaid
stateDiagram-v2
    [*] --> detected : "manage_triage.py --scan"
    detected --> triaged : "run_triage_workflow.py (read-only analysts)"
    triaged --> queued : "urgency >= 5.0 or critical signal"
    triaged --> exempt : "false positive / intentional arc"
    queued --> exempt : "human --exempt with rationale"
    queued --> deferred : "human --defer"
    queued --> in_progress : "explicit human --pick"
    in_progress --> resolved : "retire / review / update + reconcile exit 0"
    in_progress --> queued : "aborted / deferred"
    exempt --> detected : "content_sha256 changed or --force-rescan"
    deferred --> queued : "content_sha256 changed or --force-rescan"
```

* **Persistent Exemption Memory:** Marking an intentional short essay (e.g., [`vendor-lock-in-fable.md`](../articles/philosophy/vendor-lock-in-fable.md)) or a valid proprietary-tool critique (e.g., [`file-over-app-manifesto.md`](../articles/philosophy/file-over-app-manifesto.md)) as `exempt` stores its `content_sha256` and `disposition_reason`. Future `--scan` runs skip re-flagging it unless the file's `content_sha256` changes or `--force-rescan` is requested.

---

## 6. Deterministic Pre-Scanner & Weighted `0–10` Urgency Rubric (`compute_triage_score()`)

### 6.1 Static Zero-LLM Pre-Scanner Signals

| Signal Family | Deterministic Checks Executed by `manage_triage.py --scan` |
| :--- | :--- |
| **Invariant 1 Heuristics** | Vendor/proprietary/SaaS/open-core/paid-tier mentions in title, slug, or body cross-checked against presence of `Scope & Licensing Note:` |
| **LLM Chat Leaks** | Regex detection of conversational preambles and follow-ups (*"Here's a suggested..."*, *"Here is a reorganized..."*, *"Would you like me to..."*, *"Let me know if..."*) |
| **Structural & Metadata Defects** | Missing or malformed `#` H1 (`# ##`), YAML frontmatter blocks, missing or non-standard `**Date:**` (non-`Month DD, YYYY`), wrong headings (`## Related`), missing `## Related Articles` / `## Changelog` |
| **Depth & Ephemerality** | Word count `< 500`, zero outbound reference URLs, year-stamped slugs (`2024–2026`), zero inbound internal links across `articles/` |
| **Overlap Detection** | Title, slug, and content-keyword Jaccard similarity pairs within and across categories |

### 6.2 Weighted `0–10` Urgency Rubric (`compute_triage_score()`)

`compute_triage_score()` computes `urgency_score` deterministically inside [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) so queue rankings never suffer from LLM arithmetic drift:

| # | Parameter | Weight | Evaluation Criteria (`0–10`) |
| :-: | :--- | :---: | :--- |
| **1** | **Invariant 1 (Pure-OSS) Severity** | `30%` | `9–10` for core proprietary/SaaS guides (`supersede` / `archive`); `6–8` for mixed open-source + paid-tier listicles missing `Scope & Licensing Note`; `0–2` for pure-OSS or non-tooling essays |
| **2** | **Structural, Chat-Leak & Metadata Defect Severity** | `20%` | Conversational LLM paste artifacts, broken/missing H1, YAML frontmatter, missing/ISO `**Date:**`, missing `## Related Articles` |
| **3** | **Overlap & Consolidation Redundancy** | `20%` | Same-day or near-duplicate guides covering identical tools/patterns (`consolidate` + `supersede`) vs. distinct multi-part arcs |
| **4** | **Depth, Evidence & Evergreen Durability Gap** | `15%` | Thin stubs (`< 450w`), zero verifiable citations, or ephemeral year-stamped listicles lacking durable architecture/mental models |
| **5** | **Garden Blast Radius & Visibility** | `15%` | Inbound link count, presence in `articles/README.md` Reading Trails, or `[NEW]`/`[UPDATED]` visibility amplifying defect impact |

---

## 7. Operating Modes & Closed-Loop Handoff Contracts

| Mode | Trigger Intent | Execution Path & Write Scope |
| :--- | :--- | :--- |
| **`scan`** | "scan articles for rewrites or supersession" | Runs `manage_triage.py --scan`: sweeps all `articles/**/*.md` deterministically, updates `detected` signals in `triage/queue.json` (respecting `exempt`/`deferred` `content_sha256` locks), re-renders `triage/README.md` |
| **`analyze`** | "classify flagged articles", "run semantic triage" | Runs `run_triage_workflow.py` via `run_workflow` on only the flagged shortlist (`detected` / unreviewed items): spawns 2 read-only parallel analysts emitting `TRIAGE_VERDICT_SCHEMA`, commits verdicts & `compute_triage_score()` via `manage_triage.py` |
| **`list` / `recommend`** | "which articles need supersession or rewrite?" | Runs `manage_triage.py --list [--disposition X] [--status queued] [--category Y]` and presents ranked candidates with recommended target skills |
| **`pick`** | "pick TRIAGE-001", "supersede/rewrite TRIAGE-004" | Strict human-in-the-loop gate: transitions `queued -> in_progress`, emits `TRIAGE_PICK_HANDOFF_SCHEMA` to `retire_article`, `review_article`, `update_article`, or `simplify_article` |
| **`exempt` / `defer`** | "exempt TRIAGE-012", "defer TRIAGE-015" | Records `exempt` (with `content_sha256` lock) or `deferred` + `disposition_reason` in `triage/queue.json` and re-renders `triage/README.md` |
| **`resolve`** | Automated post-reconcile callback | Invoked by `run_retire_workflow.py`, `run_review_workflow.py`, or `run_content_workflow.py` only after `reconcile_indexes.py` + `verify_links.sh` exit `0` |

### `TRIAGE_PICK_HANDOFF_SCHEMA` Example Payload

```json
{
  "triage_id": "TRIAGE-001",
  "article_path": "articles/tools/google-password-manager-sync-strategy.md",
  "disposition": "supersede",
  "target_skill": "retire_article",
  "execution_args": {
    "mode": "supersede",
    "article_path": "articles/tools/google-password-manager-sync-strategy.md",
    "replacement_path": "articles/tools/open-source-cross-device-credential-sync.md",
    "retirement_reason": "Superseded by pure open-source cross-device credential sync architecture (Invariant 1)."
  },
  "urgency_score": 9.1,
  "static_signals": ["oss_title_hit", "wrong_related_heading", "missing_scope_note"]
}
```

---

## 8. Governance, Storage Isolation & Check 11 Verification Contract

1. **Why Public `triage/` Is Isolated From `reviews/`, `archive/`, and `articles/`:**
   * [`verify_links.sh`](../verify_links.sh) **Check 7** enforces that every file in `reviews/` matches `reviews/<category>/<slug>-review.md` with 3-persona scorecards; **Check 9** enforces Invariant 5 archived-article rules on `archive/`; **Checks 1–2** enforce active article indexing on `articles/`.
   * Placing `triage/queue.json` and `triage/README.md` at the top level—parallel to [`ideas/`](../ideas/README.md), [`reviews/`](../reviews/README.md), and [`archive/`](../archive/README.md)—keeps active `articles/` counts, `[NEW]`/`[UPDATED]` badges, and [`articles/CHANGELOG.md`](../articles/CHANGELOG.md) 100% isolated from triage state, while covering `triage/` prose under the repository's `CC BY 4.0` scope in [`README.md`](../README.md).
2. **Pre-Hardened Determinism Guardrails (Carried Forward From Plan 05):**
   * **Zero-Clock Pure `render_triage_readme(queue)`:** Renders deterministically solely from `triage/queue.json` (`updated_date` fields, zero `date.today()` calls inside the renderer) so Check 11 never drifts across calendar days.
   * **Repo-Relative POSIX Paths in JSON vs. `triage/`-Relative Markdown Links:** `article_path`, `overlap_targets[]`, and `resolution_ref` are stored as repo-relative paths (`articles/...`, `archive/...`, `reviews/...`) in `triage/queue.json`, and rendered as `../articles/...`, `../archive/...`, and `../reviews/...` in `triage/README.md`.
   * **Atomic `in_progress` → `resolved` Transitions:** Executing workflows set `in_progress` prior to running mutations and emit `--resolve` only after [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) and [`verify_links.sh`](../verify_links.sh) exit `0`.
3. **Check 11 — Triage Queue Integrity ([`verify_links.sh`](../verify_links.sh), Planned Phase 8A):**
   * Validates `triage/queue.json` against `TRIAGE_QUEUE_SCHEMA` (unique `TRIAGE-XXX` IDs, valid disposition/status enums, `0.0–10.0` score bounds, valid SHA-256 format).
   * Verifies `triage/README.md` equals the exact deterministic render of `triage/queue.json` (zero manual markdown drift).
   * Verifies every relative `.md` link in `triage/README.md` resolves on disk, every open item (`detected` / `triaged` / `queued` / `in_progress` / `deferred` / `exempt`) points to an existing active `articles/...` file, and every `resolved` item has a valid existing `resolution_ref`.
   * Registers `.agent/skills/triage_articles/scripts` in [`pyproject.toml`](../pyproject.toml) / [`pyrightconfig.json`](../pyrightconfig.json) and registers `manage_triage.py --self-test` + `run_triage_workflow.py --self-test` in **Check 8** (9th & 10th compiled/self-tested Python engines).

---

## 9. Phased Implementation Roadmap (Phase 8A–8C) & Wave 1 Live Queue

### 9.1 Phase 8 Delivery Roadmap

| Sub-Phase | Deliverables | Verification Gate / Acceptance Criteria |
| :--- | :--- | :--- |
| **Phase 8A — Schemas, Engine, Drift Fix & Check 11** | Extend [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) with `TRIAGE_*` schemas, `compute_triage_score()`, and `validate_triage_item_invariants()`; fix `pub_date or date.max` sorting in [`scan_garden_drift.py`](../.agent/skills/revaluate_garden/scripts/scan_garden_drift.py); build `manage_triage.py` (`--scan`, `--list`, `--pick`, `--exempt`, `--defer`, `--resolve`, `--verify`, `--self-test`); scaffold `triage/queue.json` + `triage/README.md`; wire [`pyproject.toml`](../pyproject.toml), [`pyrightconfig.json`](../pyrightconfig.json), Check 8 (`manage_triage.py --self-test`), and **Check 11** in [`verify_links.sh`](../verify_links.sh) | `schemas.py --self-test`, `scan_garden_drift.py --self-test`, `manage_triage.py --self-test`, and `bash verify_links.sh` (Checks 1–11) exit `0` |
| **Phase 8B — `triage_articles` Skill, Parallel Analysts & Live Baseline Scan** | Author `.agent/skills/triage_articles/SKILL.md`, `references/triage-rubric.md`, and `scripts/run_triage_workflow.py` (`Sovereignty & Invariant Auditor` + `Overlap, Depth & Rewrite Analyst`, offline `--self-test`); register `run_triage_workflow.py --self-test` in Check 8; run live `scan` + `analyze` over all 122 articles to populate initial ranked `triage/queue.json` & `triage/README.md` | `run_triage_workflow.py --self-test` exits `0`; live `triage/README.md` reflects verified corpus counts without mutating `articles/`; `bash verify_links.sh` Checks 1–11 exit `0` |
| **Phase 8C — Closed-Loop `pick` Handoffs, Control-Plane Sync & Wave 1 Remediation** | Wire optional `triage_id` completion hooks into [`run_retire_workflow.py`](../.agent/skills/retire_article/scripts/run_retire_workflow.py), [`run_review_workflow.py`](../.agent/skills/review_article/scripts/run_review_workflow.py), and [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py); link `triage/README.md` from [`README.md`](../README.md) (`Explore the Digital Garden`, `Deviations & Revisions`, `Repository Evolution Timeline`, CC BY 4.0 scope); update [`.agent/skills/README.md`](../.agent/skills/README.md) (Skill #10, Mermaid topology, scorecard) & [`plan/README.md`](./README.md); execute human-picked **Wave 1** dispositions | End-to-end synthetic `scan -> analyze -> pick -> resolve` test passes; `scan_garden_drift.py` reports `0` structural drift warnings; `bash verify_links.sh` Checks 1–11 exit `0` |

### 9.2 Wave 1 Prioritized Candidates (Ready for Human `pick` After Phase 8B)

1. **Supersede Proprietary Core Articles (`retire_article` `mode="supersede"`):** [`antigravity-with-stitch.md`](../articles/ai/antigravity-with-stitch.md) + [`how-to-connect-google-stitch.md`](../articles/ai/how-to-connect-google-stitch.md), [`google-password-manager-sync-strategy.md`](../articles/tools/google-password-manager-sync-strategy.md), and [`replacing-on-call-with-clopus-watcher.md`](../articles/devops/replacing-on-call-with-clopus-watcher.md).
2. **Archive Raw Ephemeral / Non-OSS Pastes (`retire_article` `mode="archive"`):** [`markdown-editors-for-scribd-upload.md`](../articles/tools/markdown-editors-for-scribd-upload.md), [`irctc-prediction-apps-2026.md`](../articles/travel/irctc-prediction-apps-2026.md), and [`singapore-tourist-business-visa-guide-for-indian-citizens-2026.md`](../articles/travel/singapore-tourist-business-visa-guide-for-indian-citizens-2026.md).
3. **Consolidate Same-Day Duplicates (`update_article` + `retire_article`):** [`github-pages-markdown-search.md`](../articles/frontend/github-pages-markdown-search.md) + [`static-site-search-open-source.md`](../articles/frontend/static-site-search-open-source.md).
4. **Deep Invariant 1 & Stub Rewrites (`review_article`):** [`burp-proxy-alternatives.md`](../articles/tools/burp-proxy-alternatives.md), [`basecoat-alternatives.md`](../articles/frontend/basecoat-alternatives.md), [`taskade-open-source-alternatives.md`](../articles/tools/taskade-open-source-alternatives.md), [`sarvam-ai-models-guide.md`](../articles/ai/sarvam-ai-models-guide.md), [`awg-pollution-defense-report-2026.md`](../articles/environment/awg-pollution-defense-report-2026.md), [`git-worktree-vs-branches.md`](../articles/devops/git-worktree-vs-branches.md), [`xaml-studio-open-source-summary.md`](../articles/frontend/xaml-studio-open-source-summary.md), [`vercel-ai-sdk-6.md`](../articles/ai/vercel-ai-sdk-6.md), [`htmx-manifesto-summary.md`](../articles/frontend/htmx-manifesto-summary.md), and [`cloud-native-applications.md`](../articles/cloud-native/cloud-native-applications.md).
5. **Batch Metadata & Cross-Link Hygiene (`update_article` / `simplify_article`):** Backfill `**Date:**` on the 22 undated articles (via `git log --diff-filter=A`), standardize the 2 ISO dates + 1 YAML frontmatter file, and backfill `## Related Articles` across priority unlinked hubs.

---

## 10. Confirmed Design Decisions (Locked — December 5, 2026)

| Decision Dimension | Locked Choice | Implementation Impact |
| :--- | :--- | :--- |
| **1. Skill Topology** | **Option T3 (`triage_articles` Skill #10 + `scan_garden_drift.py` date-sorting fix)** | Separates per-article supersession/rewrite/consolidation picking cleanly from `curate_ideas`, `retire_article`, `review_article`, and quarterly `revaluate_garden`, while fixing `scan_garden_drift.py` line 117 (`pub_date or date.max`) |
| **2. Triage Ledger Visibility** | **Public top-level `triage/` layer** (`triage/queue.json` + `triage/README.md`, validated by **Check 11**) | Parallel to `ideas/`, `reviews/`, and `archive/`, linked from [`README.md`](../README.md) under `Explore the Digital Garden` in Phase 8C, while remaining strictly excluded from active `articles/` counts and badges |
| **3. Human-in-the-Loop Policy** | **Strict triage-only boundary** (`pick` / `exempt` / `defer` required) | `triage_articles` never retires, rewrites, or deletes any article autonomously; mutations execute only via explicit human `pick` into `retire_article`, `review_article`, `update_article`, or `simplify_article` |
