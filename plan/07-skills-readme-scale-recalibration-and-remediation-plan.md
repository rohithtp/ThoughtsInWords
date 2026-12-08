# 07 — Skills README Scale Recalibration & Control-Plane Remediation Plan

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [06 — Article Lifecycle Triage, Rewrite & Supersession Plan](./06-article-lifecycle-triage-and-supersession-plan.md)  
**Status:** Implemented (All High & Medium Priority Items HP-1–HP-4 & MP-1–MP-4 Remediated & Verified — December 8, 2026)  
**Created:** December 8, 2026  
**Last Updated:** December 8, 2026  

---

## 1. Executive Purpose & Root-Cause Analysis (`< 5` Scale Anomalies)

Reviewing [`.agent/skills/README.md`](../.agent/skills/README.md) against the live `.agent/` control plane surfaced three architectural parameters in **Section 1.1** scoring below `5.0` (`#1 = 2.5`, `#2 = 2.0 / 8.0`, `#3 = 1.5 / 8.0`), alongside one secondary `< 5` anomaly in **Section 1.2** (`commit_and_push` scoring `2.0` on `Multi-Agent Orchestration`).

### Why Section 1.1 Scored `< 5` (Scope-Shift Artifact From Plan 01)
1. **Stale Surface-Area Baseline (`#1 Discovery & Context Window Scale = 2.5`):** The `2.5` rating originated in [Plan 01](./01-skills-capability-and-scale-assessment.md) when `.agent/skills/` consisted of **6 Markdown-only skills (~539 lines)** and fit easily into a single LLM context pass. Across Phases 1–8, the control plane grew ~22× to **12,252 lines (~608 KB)** across 17 Markdown files and 12 scripts—`.agent/skills/README.md` alone is 318 lines (`47.5 KB`). Thin `SKILL.md` intent routing remains `~2.5`, but full control-plane comprehension requires progressive disclosure (`~6.5`).
2. **Mixed Units in Single Cells (`#2 Agentic Compute & Orchestration Scale = 2.0 / 8.0`):** Bundling static index/README discovery (`2.0`) and runtime multi-agent fan-out (`8.0`) with a slash obscures the actual orchestration demand of the control plane (`8.0`).
3. **Wrong Evaluation Subject (`#3 State Mutation & Blast Radius Scale = 1.5 / 8.0`):** The `1.5` half explicitly scored *"documenting `.agent/skills/README.md`"*, whereas Parameters `#4–#8` evaluate the live control plane itself (`8.0` mutation blast radius across articles, archives, singleton indexes, `ideas/`, `triage/`, and `jj` bookmarks).
4. **Unanchored Supply/Demand Framing (`#6` & `#8`):** Section 1.1 lacked `0–10` anchor bands, Parameter `#6` (`9.5`) justified *required* scale primarily by listing the *implemented* `--self-test` suite rather than problem demand, and Parameter `#8` (`6.5`) understated synchronization maintenance across 10 skills, 12 scripts, 17 schemas, 11 checks, and 6+ plans.

### Secondary `< 5` Distortion in Section 1.2 (`commit_and_push`)
In Section 1.2, [`commit_and_push`](../.agent/skills/commit_and_push/SKILL.md) received `2.0` on `Multi-Agent Orchestration`, dragging its equal-weighted Composite to **`8.0`** (versus `9.4–9.9` for all other skills) even though the Architect's Note acknowledged it intentionally avoids subagent fan-out and scores **`9.5` ex-orchestration**. Penalizing an atomic VCS gate for avoiding unnecessary fan-out distorts the maturity scorecard.

---

## 2. Empirical Baseline Audit (December 8, 2026)

Verified directly against the live workspace before applying remediations:

| Audit Surface | Measured Count / Size | Key Architectural Observation |
| :--- | :--- | :--- |
| **`.agent/` Markdown Surface** | **17 files**, **1,365 lines**, **132,933 bytes (~133 KB)** | [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md) (`40` lines), [`.agent/skills/README.md`](../.agent/skills/README.md) (`318` lines / `~47.5 KB`), 10 `SKILL.md` routers, and 5 `references/` / `resources/` docs. |
| **`.agent/` Executable Scripts** | **12 scripts** (10 Python engines + 2 shell wrappers), **10,887 lines**, **475,257 bytes (~475 KB)** | [`schemas.py`](../.agent/skills/review_article/scripts/schemas.py) alone is `2,349` lines (`95,394` bytes) housing **17 JSON schemas** (`*_SCHEMA`). |
| **Combined `.agent/` Control Plane** | **29 files**, **12,252 lines**, **~608 KB** | ~22× larger than Plan 01's 539-line Markdown baseline; exceeds single-pass context limits without progressive disclosure. |
| **Live Code-vs-Doc Contradiction** | `workspace: "share"` vs. `workspace: "inherit"` | [`run_content_workflow.py`](../.agent/skills/create_article/scripts/run_content_workflow.py) lines 354–361 explicitly raise `ValueError` if `workspace="share"` is passed, contradicting line 38 of [`.agent/skills/README.md`](../.agent/skills/README.md). |
| **Baseline [`verify_links.sh`](../verify_links.sh)** | **Checks 1–11 exit `0`** | 121 active articles, 18 review reports, 5 archived articles, 10 ideas, 50 triage items, 923 control-plane/plan links. |

---

## 3. Complete Triage & Remediation Ledger (`HP-1`–`HP-4` & `MP-1`–`MP-4` — All Remediated)

| ID | Priority | Target | Finding Summary | Planned Action | Status |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **HP-1** | **High** | [`.agent/skills/README.md`](../.agent/skills/README.md) (Sec 1.1) | Parameters `#1` (`2.5`), `#2` (`2.0 / 8.0`), and `#3` (`1.5 / 8.0`) reflect stale Plan 01 README-authoring scope; no `0–10` anchor legend; `#6` mixes solution into demand; `#8` (`6.5`) understates multi-file sync cost. | Add `0–10` anchor legend; unify scope on the live control plane; recalibrate `#1` (`2.5 → 5.5`), `#2` (`2.0 / 8.0 → 8.0`), `#3` (`1.5 / 8.0 → 8.0`), `#6` (reframe demand + gate), `#8` (`6.5 → 7.5`). | `Remediated (Dec 8, 2026)` |
| **HP-2** | **High** | [`.agent/skills/README.md`](../.agent/skills/README.md) (Sec 1.2, line 38) | `simplify_article` row lists `workspace: "share"`, contradicting `run_content_workflow.py` (`ValueError` on `"share"`) and lines 18, 121, 149, 294. | Replace `workspace: "share"` with `workspace: "inherit"` over disjoint targets. | `Remediated (Dec 8, 2026)` |
| **HP-3** | **High** | [`.agent/skills/README.md`](../.agent/skills/README.md) (Sec 1.2, lines 39 & 43) | [`commit_and_push`](../.agent/skills/commit_and_push/SKILL.md) scores `2.0` on `Multi-Agent Orchestration`, dragging Composite to `8.0` despite intentionally atomic design (`9.5` ex-orchestration). | Mark `Multi-Agent Orchestration` as `N/A` for intentionally atomic skills; update `commit_and_push` Composite to `9.5` and clarify Architect's Note. | `Remediated (Dec 8, 2026)` |
| **HP-4** | **High** | [`plan/README.md`](./README.md) & [`.agent/skills/README.md`](../.agent/skills/README.md) (Sec 6) | Plan 07 must be indexed in both control-plane navigation hubs and pass Checks 1–11. | Register Plan 07 in [`plan/README.md`](./README.md) and `.agent/skills/README.md` Section 6; verify via `bash verify_links.sh`. | `Remediated (Dec 8, 2026)` |
| **MP-1** | Medium | [`.agent/skills/README.md`](../.agent/skills/README.md) | Document size (`47.5 KB` / `318` lines) and 5 overlapping skill views plus historical delta badges add routing noise. | Move historical upgrade trails (`7.0 → 8.8 → 9.6`) into Plan 01 and trim `.agent/skills/README.md` below `20 KB`. | `Remediated (Dec 8, 2026)` |
| **MP-2** | Medium | [`.agent/skills/README.md`](../.agent/skills/README.md) (Sec 4) | Full prose restatement of Invariants 1–5 duplicates [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md). | Replace prose restatement with a compact summary table pointing to `AGENTS.md`, keeping Check 1–11 verification mapping. | `Remediated (Dec 8, 2026)` |
| **MP-3** | Medium | [`.agent/skills/README.md`](../.agent/skills/README.md) (Sec 3 & Sec 6) | Subsections 3.1–3.10 follow historical build order instead of Section 3's lifecycle order; Plan 03 description says `"Phases 1–7"`. | Reorder Subsections 3.1–3.10 to match Section 3 lifecycle order and align Plan 03 phase summary. | `Remediated (Dec 8, 2026)` |
| **MP-4** | Medium | [`plan/01-skills-capability-and-scale-assessment.md`](./01-skills-capability-and-scale-assessment.md) & [`plan/README.md`](./README.md) | Companion plan docs still reference 9 skills / Checks 1–10 (`plan/01`) or `workspace: "share"` (`plan/01`, `plan/README.md` line 28). | Sync companion plan docs with live 10-skill / Checks 1–11 / `workspace: "inherit"` state (or mark `plan/01` as a dated snapshot). | `Remediated (Dec 8, 2026)` |

---

## 4. Before/After Specification for Section 1.1 & Section 1.2 Changes

### 4.1 Section 1.1 Target Recalibration (`HP-1`)

| # | Architectural Parameter | Before | After | Target Rationale Summary |
| :-: | :--- | :---: | :---: | :--- |
| **1** | **Discovery & Context Window Scale** | `2.5` | **`5.5`** | Thin routing (`AGENTS.md` + 10 `SKILL.md` headers) stays `~2.5`, while full control-plane comprehension (`17` Markdown files / `1,365` lines / `~133 KB` + `12` scripts / `10,887` lines / `~475 KB`, `12,252` lines total) requires progressive disclosure (`~6.5`). |
| **2** | **Agentic Compute & Orchestration Scale** | `2.0 / 8.0` | **`8.0`** | Unified to runtime control-plane scope: lightweight thin-skill routing paired with `8.0` parallel subagent/workflow fan-out (`review_article`, `retire_article`, `curate_ideas`, `triage_articles`, `run_content_workflow.py`). |
| **3** | **State Mutation & Blast Radius Scale** | `1.5 / 8.0` | **`8.0`** | Removes legacy `"1.5 for documenting .agent/skills/README.md"` framing; scores live mutation blast radius partitioned by `verify_article_mutation()` / `verify_retirement_mutation()`, `reconcile_indexes.py`, `manage_ideas.py`, and `manage_triage.py`. |
| **6** | **Verification & Deterministic Gate Scale** | `9.5` | **`9.5`** | Reframes rationale around *demand* (preventing broken cross-links, badge/count drift, and malformed JSON handoffs across 10 skills) enforced by Checks 1–11 and `--self-test` gates. |
| **8** | **Operational Maintenance & Drift-Prevention Scale** | `6.5` | **`7.5`** | Reflects real sync overhead across 10 skills, 12 scripts, 17 schemas, 11 checks, and 7 plan docs, mitigated by centralized rules, schemas, and single-writer engines. |

### 4.2 Section 1.2 Target Fixes (`HP-2` & `HP-3`)

| Skill | Field | Before | After |
| :--- | :--- | :--- | :--- |
| [`simplify_article`](../.agent/skills/simplify_article/SKILL.md) | Key Architectural Observation | `Parallel batch-ready (workspace: "share")` | `Parallel batch-ready (workspace: "inherit" over disjoint targets)` |
| [`commit_and_push`](../.agent/skills/commit_and_push/SKILL.md) | `Multi-Agent Orchestration` / `Composite` | `2.0` / **`8.0`** | `N/A` / **`9.5`** *(equal-weighted mean of `9.6`, `9.2`, `9.9`, `9.4`)* |

### 4.3 Wave 2 Medium-Priority Summary (`MP-1`–`MP-4`)

| Item | Before | After (Measured December 8, 2026) |
| :--- | :--- | :--- |
| **`MP-1` Size & History Migration** | `46,909` bytes (`321` lines) post-Wave 1 (`47,481` bytes pre-Wave 1) with inline upgrade deltas | **`20,125` bytes (`235` lines, strictly `< 20 KB` / `< 20,480` bytes; `-57.1%`)**; historical upgrade deltas preserved in [Plan 01](./01-skills-capability-and-scale-assessment.md). Combined `.agent/` surface: `1,342` Markdown lines (`107,058` bytes / `~107 KB`) + `10,827` script lines (`475,257` bytes / `~475 KB`) = **`12,169` lines (`582,315` bytes / `~582 KB`)**. |
| **`MP-2` Invariant Deduplication** | 5-paragraph prose restatement of Invariants 1–5 in Section 4 | Compact 5-row pointer table linking directly to [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md) + concise Checks 1–11 verification summary. |
| **`MP-3` Lifecycle Ordering & Plan 03 Sync** | Build-order Subsections `3.1`–`3.10` (`create` first); Plan 03 labeled `Phases 1–7` | Reordered `3.1`–`3.10` (`curate_ideas` → `triage_articles` → `create` → `update` → `simplify` → `review` → `retire` → `revaluate` → `organize` → `commit_and_push`); Plan 03 updated to `Phases 1–8`. |
| **`MP-4` Companion Plan Sync** | `plan/01` listed 9 skills / Checks 1–10 / `triage_articles` planned / `workspace: "share"`; `plan/README.md` listed `workspace: "share"` & 9-skill row `01` | [`plan/01`](./01-skills-capability-and-scale-assessment.md) and [`plan/README.md`](./README.md) synced to 10 live skills, 12 scripts, Checks 1–11, `workspace: "inherit"`, `commit_and_push` `N/A` / `9.5`, and Plan 07. |

---

## 5. Implementation Checklist & Verification Record

### 5.1 Execution Checklist
- [x] **Step 1:** Author initial Plan 07 (`plan/07-skills-readme-scale-recalibration-and-remediation-plan.md`).
- [x] **Step 2:** Apply `HP-1`–`HP-4` edits in [`.agent/skills/README.md`](../.agent/skills/README.md) and register Plan 07 in [`plan/README.md`](./README.md).
- [x] **Step 3:** Run `bash verify_links.sh` (Checks 1–11) and targeted `grep` checks confirming zero `workspace: "share"` or split `2.0 / 8.0` / `1.5 / 8.0` strings in `.agent/skills/README.md`.
- [x] **Step 4:** Update Plan 07 status, ledger rows (`HP-1`–`HP-4`), checklist, verification log, and [`plan/README.md`](./README.md) row `07`.
- [x] **Step 5:** Re-run `bash verify_links.sh` after final plan updates and confirm exit code `0`.
- [x] **Step 6 (Wave 2 — `MP-4`):** Sync [`plan/01-skills-capability-and-scale-assessment.md`](./01-skills-capability-and-scale-assessment.md) (10 skills, Checks 1–11, `workspace: "inherit"`, `N/A` / `9.5` scoring, Section 2 recalibration, resolved Items `#10`–`#11`) and [`plan/README.md`](./README.md) (Rows `01`, `03`, and `workspace: "inherit"`).
- [x] **Step 7 (Wave 2 — `MP-1`–`MP-3`):** Streamline [`.agent/skills/README.md`](../.agent/skills/README.md) below `20 KB` (`20,125` bytes / `235` lines), replace Section 4 prose with the Invariants 1–5 pointer table, reorder `3.1`–`3.10` into lifecycle order, and update Plan 03 to `Phases 1–8`.
- [x] **Step 8 (Wave 2 Verify):** Reconcile exact measured `.agent/` Markdown & script counts across `.agent/skills/README.md` and `plan/01`, verify `wc -c .agent/skills/README.md < 20480`, and confirm `bash verify_links.sh` + zero-active-match greps.
- [x] **Step 9 (Wave 2 Close):** Update Plan 07 (`MP-1`–`MP-4` → `Remediated`) and `plan/README.md` Row `07`, then run final `bash verify_links.sh` check.

### 5.2 Post-Implementation Verification Record
* **Wave 1 Gate (`bash verify_links.sh`):** Exited `0` across all **Checks 1–11** on December 8, 2026:
  * **Checks 1–6:** `152` links in `articles/README.md` valid; `121` active articles (`0` orphans, `100%` kebab-case); `307` cross-links across `58` articles valid; `[NEW]` (`5/5`) and `[UPDATED]` (`4/5`) parity verified.
  * **Check 7:** `reviews/README.md` and `18` review reports verified.
  * **Check 8:** All `10` skill Python engines compiled and passed `--self-test`; all **`954`** control-plane/plan relative links resolved cleanly (`955` after Plan 07 verification log update).
  * **Checks 9–11:** `5` archived articles, `10` ideas, and `50` triage items verified with zero broken links.
* **Wave 2 Verification Record (December 8, 2026):**
  * **Size Gate (`wc -cl .agent/skills/README.md`):** **`235` lines, `20,125` bytes** (`< 20,480` bytes / `< 20 KB` passed).
  * **Targeted Grep Confirmations (`.agent/skills/README.md`, `plan/01`, `plan/README.md`):** `0` active matches for `workspace: "share"` or split `2.0 / 8.0` / `1.5 / 8.0` scores (only the strikethrough historical audit note in `plan/01` Item `#11` references the prior defect).
  * **Verification Gate (`bash verify_links.sh`):** Exited `0` across all **Checks 1–11** with **`926`** control-plane/plan relative links resolved cleanly.
