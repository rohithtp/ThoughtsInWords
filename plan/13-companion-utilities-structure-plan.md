# 13 — Companion Utilities Structure & Model Allowlist Gate Plan (Phase 14)

**Parent Index:** [Architectural Plans Index](./README.md) | **Previous:** [12 — GitHub Pages In-Page Mermaid Rendering Plan](./12-github-pages-mermaid-rendering-plan.md)  
**Status:** Implemented (Phase 14 Done — December 31, 2026)  
**Created:** December 31, 2026  
**Last Updated:** December 31, 2026  

---

## 1. Executive Purpose & Gap Audit

Prior to Phase 14, **ThoughtsInWords** maintained **12 implemented architectural plans** (`plan/01`–`plan/12`) governing prose essays, reviews, archives, ideas, triage, reading trails, and Mermaid rendering—with **zero governed structure** for small companion utilities paired with articles.

Three concrete gaps surfaced when evaluating a companion CLI for [Open-Weight Models](../articles/ai/open-weight-models.md) and [Local LLM Lifecycle in Ollama](../articles/ai/local-llm-lifecycle-ollama-model-management.md):

| Gap Surface | Observed State (Pre-Phase 14) | Consequence |
| :--- | :--- | :--- |
| **Executable Policy Gap (`open-weight-models.md` + Ollama Guide)** | Section 5 (`Audit License & Regulatory Tier`) is manual prose only; Section 3 Bash/PowerShell `GET /api/tags` scripts filter **tag strings** and `:cloud` stubs, not `@sha256:` digests, SPDX terms, Tier 3/4 status, or EU AI Act Art. 53(2) / `10^25` FLOPs rules. | No executable fail-closed gate verifies candidate digests before `ollama pull` or mirror promotion. |
| **Unindexed Root Script Sprawl** | Ad-hoc helper scripts ([`git-persona.sh`](../git-persona.sh), [`run_aider_m4.sh`](../run_aider_m4.sh)) sit unindexed at repo root outside `verify_links.sh`. | New companion tools would either clutter root or live outside governance, `MIT` scope clarity, and self-tests. |
| **Verification Gate Blind Spots (Checks 1–13)** | Checks 1–3 validate only `.md` and image links; Check 4 checks only `articles/` and `assets/`; Check 8 compiles/tests only `.agent/skills/`. | Links to `.py`/`.json`/`.sh`/`.html` utilities, `utils/` layout naming, JSON schemas, and utility `--self-test` checks received zero automated validation. |

---

## 2. Architectural Options & `0–10` Weighted Evaluation (`Options U1–U4`)

| Evaluation Attribute (`0–10`) | Weight | Option U1: Inline Scripts Inside Markdown Only | Option U2: Separate External Utilities Repo | Option U3: Root-Level Scripts Folder (No Dedicated Gate) | **Option U4: Governed `utils/<kebab-case>/` + Check 14 + Pilot CLI** *(Selected & Implemented)* |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Co-Location & Essay Traceability** | `25%` | `7.5` | `5.0` | `8.0` | **`9.6`** |
| **Execution Rigor & Testability** | `25%` | `3.5` | `9.0` | `5.5` | **`9.5`** |
| **Zero-Dependency & Offline Sovereignty** | `20%` | `8.5` | `8.5` | `8.0` | **`9.5`** |
| **Governance, Naming & Link Safety** | `15%` | `6.0` | `6.5` | `4.5` | **`9.5`** |
| **Minimal Footprint & Reversibility** | `15%` | `9.5` | `6.0` | `8.5` | **`9.2`** |
| **Weighted Composite Score (`0–10`)** | `100%` | **`6.6`** | **`7.1`** | **`6.9`** | **`9.5`** |

### Secondary Decision Axes

| Decision Axis | Selected Approach | Rationale |
| :--- | :--- | :--- |
| **Allowlist Format** | **JSON** (`schema_version: 1`) over YAML | Zero third-party dependencies (`pyproject.toml` stays `dependencies = []`), consistent with `ideas/backlog.json`, `triage/queue.json`, and `articles/trails.json`. |
| **Verification Gate** | Dedicated **Check 14** in [`verify_links.sh`](../verify_links.sh) | Keeps Check 8 focused on `.agent/skills/` control-plane engines while cleanly checking `utils/` empty dirs, `kebab-case`, non-`.md` local links, `py_compile` + `--self-test`, `bash -n`, and JSON parsing. Passes cleanly when `utils/` is absent (temp-repo compatibility). |
| **Dual-Asset Licensing** | Explicitly add `` `utils/` `` to **`MIT` (`LICENSE-CODE`)** in [`README.md`](../README.md) | Removes ambiguity around executable utility scripts and sample schemas while keeping editorial prose under `CC BY 4.0`. |
| **Legacy Root Scripts** | Leave [`git-persona.sh`](../git-persona.sh) and [`run_aider_m4.sh`](../run_aider_m4.sh) untouched | Avoids unrequested churn and broken external path expectations; new companion tools live under `utils/<kebab-case>/`. |
| **Honest Scope Boundary ("Engineer's Philosophy" Check)** | Fail-closed policy gate over a **human-audited allowlist**, not automated legal or FLOPs classification | A raw `sha256:` digest cannot self-prove its SPDX license, OSAID 1.0 dataset lineage, or undisclosed training FLOPs (`ollama show --license` is unstructured prose). |

---

## 3. Implemented Architecture & Pilot Deliverable

### 3.1 `utils/model-allowlist-gate/` Policy Pipeline

```mermaid
flowchart LR
    subgraph Input["Candidate Input (CLI)"]
        DIG["--digest sha256:..."]
        FILE["--file model.gguf<br/>(1 MiB stream SHA-256)"]
        TAGS["--ollama-tags-file /<br/>loopback --ollama-api"]
    end

    subgraph Manifest["Human-Audited Allowlist"]
        JSON["allowlist.json<br/>(schema_version: 1)"]
    end

    subgraph Gate["Fail-Closed Policy Engine (check_model.py)"]
        NORM["Normalize Digest & Block<br/>:latest / :cloud / Unknown"]
        SPDX["SPDX & Patent-Grant Gate<br/>(OSI vs. Non-OSI)"]
        TIER["Tier 3 / Tier 4 Gate<br/>(OSAID 1.0 + Caveats)"]
        EU["EU AI Act Art. 53(2)<br/>& 10^25 FLOPs Check"]
        COMP["Companion mmproj Recursion<br/>+ Day-2 Cosign / EOL / Age"]
        NORM --> SPDX --> TIER --> EU --> COMP
    end

    subgraph Output["Exit Code & Report"]
        PASS["Exit 0: PASS<br/>(Human / --json)"]
        REJ["Exit 1: REJECT<br/>(Reasons + Warnings)"]
        ERR["Exit 2: Usage / Schema Error"]
    end

    DIG --> NORM
    FILE --> NORM
    TAGS --> NORM
    JSON --> NORM
    COMP --> PASS
    COMP --> REJ
    JSON -.->|"Invalid Schema"| ERR
```

### 3.2 File Deliverables

| File | Responsibility | License |
| :--- | :--- | :--- |
| [`utils/README.md`](../utils/README.md) | Companion utilities catalog, verbatim Invariant 1 callout, and contract for adding new `utils/<kebab-case>/` entries | `MIT` (`LICENSE-CODE`) |
| [`utils/model-allowlist-gate/README.md`](../utils/model-allowlist-gate/README.md) | Usage guide, honest scope boundary, pre-pull Ollama hook, exit codes, schema summary, and essay cross-links | `MIT` (`LICENSE-CODE`) |
| [`utils/model-allowlist-gate/check_model.py`](../utils/model-allowlist-gate/check_model.py) | Pure Python 3.11+ stdlib fail-closed policy gate following [Silent Architecture of Utility Modules](../articles/design/silent-architecture-of-utility-modules.md) (`Final` constants, zero `print()` inside pure evaluators, 13-branch `--self-test`) | `MIT` (`LICENSE-CODE`) |
| [`utils/model-allowlist-gate/allowlist.example.json`](../utils/model-allowlist-gate/allowlist.example.json) | Template `schema_version: 1` manifest with 7 curated examples (plus 1 companion `mmproj`) exercising every pass, warning, and rejection branch | `MIT` (`LICENSE-CODE`) |

---

## 4. Governance, Check 14 Gate & Future Browser-Native Guidelines

* **Check 14 (`verify_links.sh`):** Enforces zero empty directories under `utils/`, lowercase `kebab-case` directory names, mandatory `utils/<slug>/README.md` registered in `utils/README.md` (zero orphans), resolution of **all** relative local links (`.md`, `.py`, `.json`, `.sh`, `.html`), zero `scratch/` leaks, `py_compile` (into temp dirs, never leaving `__pycache__/`) + `--self-test` for Python scripts, executable bit + `bash -n` for shell scripts, and valid UTF-8 JSON parsing for `.json` manifests.
* **Control-Plane Parity:** Synced [`pyrightconfig.json`](../pyrightconfig.json), [`pyproject.toml`](../pyproject.toml), [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md) (Invariants 2 & 4), [`prepare_commit.sh`](../.agent/skills/commit_and_push/scripts/prepare_commit.sh), [`commit_and_push/SKILL.md`](../.agent/skills/commit_and_push/SKILL.md), [`.agent/skills/README.md`](../.agent/skills/README.md) (`< 20 KB`), [`plan/03`](./03-phased-migration-execution-plan.md), [`plan/12`](./12-github-pages-mermaid-rendering-plan.md), [`plan/README.md`](./README.md), and root [`README.md`](../README.md).
* **Cross-Link Integration:** Linked the pilot CLI from [open-weight-models.md](../articles/ai/open-weight-models.md) (Section 5) and [local-llm-lifecycle-ollama-model-management.md](../articles/ai/local-llm-lifecycle-ollama-model-management.md) (Section 3) via single-writer [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py) handoffs.
* **Optional Future Extension — Browser-Native Web Utilities (`utils/<slug>/index.html`):** When adding zero-backend web tools later per [Local-First & Zero-Backend Utility Design](../articles/design/local-first-zero-backend-utility-design.md), isolate storage keys per slug (`utility:<slug>:v1:...`), include a `<meta http-equiv="Content-Security-Policy" ...>` wall (`connect-src 'none'`), and keep all assets same-origin without third-party CDNs.

---

## 5. Implementation Checklist & Verification Record

- [x] Created [`utils/README.md`](../utils/README.md) and [`utils/model-allowlist-gate/`](../utils/model-allowlist-gate/README.md) (`check_model.py`, `allowlist.example.json`, `README.md`).
- [x] Added **Check 14** (`utils/` integrity) and Summary count line to [`verify_links.sh`](../verify_links.sh).
- [x] Added `"utils"` to [`pyrightconfig.json`](../pyrightconfig.json) and [`pyproject.toml`](../pyproject.toml).
- [x] Synced [`.agent/rules/AGENTS.md`](../.agent/rules/AGENTS.md), [`prepare_commit.sh`](../.agent/skills/commit_and_push/scripts/prepare_commit.sh), [`commit_and_push/SKILL.md`](../.agent/skills/commit_and_push/SKILL.md), [`.agent/skills/README.md`](../.agent/skills/README.md) (plus fixed `23` schemas / `13` plans nits), [`plan/03`](./03-phased-migration-execution-plan.md), [`plan/12`](./12-github-pages-mermaid-rendering-plan.md), [`plan/README.md`](./README.md) (plus fixed `11` engines / `14` arcs nits), and [`README.md`](../README.md) (plus fixed `11` engines / `Checks 1–14` nit).
- [x] Cross-linked the pilot CLI from [open-weight-models.md](../articles/ai/open-weight-models.md) and [local-llm-lifecycle-ollama-model-management.md](../articles/ai/local-llm-lifecycle-ollama-model-management.md) via [`reconcile_indexes.py`](../.agent/skills/organize_readme/scripts/reconcile_indexes.py).
- [x] Run final verification suite (`check_model.py --self-test`, `--validate-allowlist`, PASS/REJECT spot checks, `wc -c .agent/skills/README.md < 20480`, `scan_garden_drift.py`, `reconcile_indexes.py --dry-run`, `prepare_commit.sh --verify-only` Checks 1–14).
