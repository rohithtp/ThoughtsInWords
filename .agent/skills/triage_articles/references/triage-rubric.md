# Article Lifecycle Triage Rubric & Governance Rules (`triage_articles`)

This reference defines the deterministic `0–10` urgency rubric, static pre-scanner signals, disposition decision matrix, false-positive exemption rules, and human-in-the-loop boundary enforced by [`manage_triage.py`](../scripts/manage_triage.py) and [`run_triage_workflow.py`](../scripts/run_triage_workflow.py).

---

## 1. Weighted `0–10` Urgency Rubric (`compute_triage_score()`)

Urgency scores are computed deterministically inside [`schemas.py`](../../review_article/scripts/schemas.py) from five `0.0–10.0` parameter scores:

| # | JSON Score Key (`scores.<key>`) | Weight | Analyst Owner | Evaluation Criteria (`0.0–10.0`) |
| :-: | :--- | :---: | :--- | :--- |
| **1** | `invariant1_oss_severity` | `30%` | **Sovereignty & Invariant Auditor** | `9–10` for core proprietary/SaaS guides (`supersede` / `archive`); `6–8` for mixed open-source + paid/open-core listicles missing `Scope & Licensing Note`; `0–2` for pure-OSS essays or valid lock-in critiques |
| **2** | `structural_metadata_severity` | `20%` | **Sovereignty & Invariant Auditor** | Conversational LLM paste artifacts (`llm_chat_leak`), broken/missing H1, YAML frontmatter, missing or ISO `**Date:**`, missing `## Related Articles` / `## Changelog` |
| **3** | `overlap_redundancy` | `20%` | **Overlap, Depth & Rewrite Analyst** | Same-day or near-duplicate guides covering identical tools/patterns (`consolidate` + `supersede`) vs. distinct intentional multi-part arcs |
| **4** | `depth_durability_gap` | `15%` | **Overlap, Depth & Rewrite Analyst** | Thin `<450w` stubs lacking depth/citations or ephemeral year-stamped listicles lacking evergreen mental models (`1.0–2.0` for intentional concise fables or personal reflections) |
| **5** | `blast_radius_visibility` | `15%` | **Overlap, Depth & Rewrite Analyst** | Inbound link count, presence in [`articles/README.md`](../../../../articles/README.md) Reading Trails, or `[NEW]`/`[UPDATED]` visibility amplifying defect impact |

---

## 2. Disposition Decision Matrix & Target Skills

| Disposition | Target Skill | When to Assign |
| :--- | :--- | :--- |
| **`supersede`** | [`retire_article`](../../retire_article/SKILL.md) (`mode="supersede"`) | Core thesis depends on proprietary, SaaS, or closed-source systems, and the underlying problem domain deserves a pure OSI open-source replacement (`recommended_replacement_slug`). |
| **`archive`** | [`retire_article`](../../retire_article/SKILL.md) (`mode="archive"`) | Raw LLM chat paste, ephemeral year-stamped commercial listicle, or non-evergreen topic with zero durable garden value; retire cleanly into `archive/` without replacement. |
| **`consolidate`** | [`update_article`](../../update_article/SKILL.md) + [`retire_article`](../../retire_article/SKILL.md) | Redundant overlapping guides covering the same tools/recipes; merge unique value into the canonical essay and supersede the duplicate. |
| **`rewrite`** | [`review_article`](../../review_article/SKILL.md) | Substantive slug degraded by partial Invariant 1 violations (paid/open-core tiers), LLM follow-up leaks, broken H1s, or thin `<450w` outlines worth deep multi-persona remediation. |
| **`metadata_hygiene`** | [`update_article`](../../update_article/SKILL.md) / [`simplify_article`](../../simplify_article/SKILL.md) | Substantively sound essay needing `**Date:**` backfill, ISO/YAML normalization, `Scope & Licensing Note`, or `## Related Articles` / `## Changelog` alignment. |
| **`exempt`** | `None` | False positive (e.g., critiques proprietary tools to advocate digital sovereignty, intentional concise fable, personal inner-architecture reflection, or deliberate multi-part arc). Locked by `content_sha256`. |

---

## 3. Static Pre-Scanner Signal Glossary (`manage_triage.py --scan`)

| Signal | Deterministic Detection Rule |
| :--- | :--- |
| `yaml_frontmatter` | File begins with `---\n` YAML frontmatter instead of `# Title` + `**Date:**`. |
| `iso_date_format` | `**Date:** YYYY-MM-DD` instead of Invariant 3 `Month Day, Year`. |
| `missing_date` | No valid `**Date:** Month Day, Year` header in the article header block. |
| `llm_chat_leak` | Conversational preamble in the top 3 non-empty lines before H1 (*"Here's a suggested..."*) or conversational follow-up (*"Would you like me to..."*, *"Let me know if..."*) outside code blocks. |
| `broken_or_missing_h1` | Zero top-level `#` headings or malformed `# ##` heading. |
| `duplicate_h1` | More than one top-level `#` heading outside fenced code blocks. |
| `wrong_related_heading` | Uses `## Related` instead of `## Related Articles`. |
| `missing_related_articles` | Lacks `## Related Articles` section. |
| `missing_changelog` | Lacks bottom `## Changelog` section. |
| `missing_scope_note` | Lacks the Invariant 1 `Scope & Licensing Note:` callout. |
| `zero_external_refs` | Contains zero outbound `http://` or `https://` reference URLs. |
| `orphan_inbound_links` | Zero inbound `.md` links from other active articles. |
| `thin_stub` | Word count `< 450` and not yet audited (`reviews/<category>/<slug>-review.md` absent). |
| `year_stamped_slug` | Filename slug embeds a year token (`2024`, `2025`, or `2026`). |
| `oss_title_hit` / `paid_tier_mention` | Missing `Scope & Licensing Note:` AND title/slug/body matches proprietary, SaaS, or paid-tier keywords. |
| `title_overlap` | Tokenized title Jaccard similarity `>= 0.55` with another active article (`overlap_targets[]`). |

---

## 4. Persistent Exemption Memory & Human-in-the-Loop Guardrails

1. **False-Positive Exemption Rules:**
   * Critiques of vendor lock-in or proprietary ecosystems (such as essays aligned with [`README.md`](../../../../README.md) Pillar 3 or Pillar 5) **must not** be flagged as Invariant 1 violations; classify as `exempt` (`is_false_positive: true`).
   * Personal inner-architecture reflections, emotional retrospectives, and intentional fables under `articles/philosophy/` or `articles/travel/` that contain no software tooling recommendations (`invariant1_oss_severity <= 1.0`) and have no structural/chat-leak defects should be evaluated gently—classify as `exempt` if concise prose is intentional, or `metadata_hygiene` if only missing `## Related Articles` / `**Date:**`.
2. **`content_sha256` Lock:** Any item marked `exempt` or `deferred` stores its file's SHA-256 hash. Future `--scan` runs skip re-flagging it unless the file's content changes or `--force-rescan` is explicitly passed.
3. **Strict Human `pick` Boundary:** `triage_articles` **never** retires, archives, edits, or deletes any file in `articles/`. Execution occurs **only** after an explicit human `pick` hands off `TRIAGE_PICK_HANDOFF_SCHEMA` to [`retire_article`](../../retire_article/SKILL.md), [`review_article`](../../review_article/SKILL.md), [`update_article`](../../update_article/SKILL.md), or [`simplify_article`](../../simplify_article/SKILL.md), followed by `reconcile_indexes.py` + `verify_links.sh` exit `0` before `--resolve`.
