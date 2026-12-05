# Idea Curation Rubric & Governance Rules (`curate_ideas`)

This reference defines the deterministic `0–10` readiness rubric, **ThoughtsInWords** pillar tags, **Invariant 1** pre-screening rules, and lifecycle hygiene caps enforced by [`manage_ideas.py`](../scripts/manage_ideas.py) and [`run_curation_workflow.py`](../scripts/run_curation_workflow.py).

---

## 1. Weighted `0–10` Idea Readiness Rubric (`compute_idea_score()`)

Every candidate promoted to `ready` must score **`>= 7.5`** across six weighted parameters computed deterministically in [`schemas.py`](../../review_article/scripts/schemas.py):

| # | JSON Score Key (`scores.<key>`) | Weight | Evaluation Criteria (`0.0–10.0`) |
| :-: | :--- | :---: | :--- |
| **1** | `garden_pillar_alignment` | `20%` | Strength of fit with the 5 pillars in [`README.md`](../../../../README.md), including Pillar 5's guard against oversimplifying psychological, socio-legal, or organizational realities into trivial engineering patches |
| **2** | `novelty_non_overlap` | `20%` | Distinctness from all active essays in `articles/`, retired essays in `archive/`, and existing backlog items; penalizes incremental variations better handled via [`update_article`](../../update_article/SKILL.md) (`merged`) |
| **3** | `invariant1_oss_readiness` | `15%` | Confirms pure OSI-approved open-source systems with self-hostable full feature sets and zero vendor lock-in / open-core tiers (`10.0` neutral credit when `requires_oss_mandate` is `false`) |
| **4** | `cross_link_trail_leverage` | `15%` | Strengthens underrepresented categories (`environment`, `testing`, `licensing`, `cloud-native`, `distributed-systems`) or bridges Cross-Cutting Reading Trails in [`articles/README.md`](../../../../articles/README.md) |
| **5** | `evergreen_durability` | `15%` | Prioritizes durable mental models, first-principles architecture, and timeless craft over ephemeral release-note churn |
| **6** | `scope_source_readiness` | `15%` | Bounded single-essay scope, concrete `outline_points[]`, verified `related_articles[]`, and primary sources or lived experience ready for drafting |

### Readiness Score Bands
* **`9.0 – 10.0` (High-Leverage Seed):** Immediate `pick` candidate; fills a clear category/trail gap with complete OSS and source grounding.
* **`7.5 – 8.9` (Ready Queue):** Eligible for `ready` status once `oss_compliance_status` is `verified` (or `not_applicable`) and `outline_points[]` are concrete.
* **`5.0 – 7.4` (Incubating):** Keep in `incubating` until thesis is sharpened, sources are grounded, or duplicate overlap is resolved.
* **`0.0 – 4.9` (Park / Merge / Reject):** Too broad, ephemeral, redundant (`merged` → `update_article`), or out of scope.

---

## 2. Five-Pillar Tag Taxonomy (`garden_pillars[]`)

Map each idea to one or more canonical pillar IDs aligned with [`README.md`](../../../../README.md):

| Pillar ID | Garden Pillar | Core Themes |
| :--- | :--- | :--- |
| `inner-architecture` | **1. Inner Architecture, Emotional Multitudes & Undivided Presence** | Emotional data, naming felt pain beneath overthinking, *Slow Navigator*, *Shanta* stillness |
| `gaps-and-craft` | **2. Living with Gaps, Phantoms & Graceful Impermanence** | Moving targets, goals vs. actualities, ageless/egoless craft, disposable cores |
| `digital-sovereignty-oss` | **3. Digital Sovereignty, Calm Agency & Pure Open Source** | File Over App, zero-backend local-first tools, calm UI, air-gapped & pure-OSS systems |
| `pragmatic-resilience` | **4. Pragmatic Resilience Under Real-World Turbulence** | Financial buffers, career pivots, layoff navigation, sustainable energy |
| `engineers-philosophy-critique` | **5. Guarding Against the "Engineer's Philosophy" Pitfall** | Intellectual humility; refusing to flatten human or socio-technical friction into simplistic rules |

---

## 3. Invariant 1 Early Gate (`oss_compliance_status`)

Per [`.agent/rules/AGENTS.md`](../../../rules/AGENTS.md) **Invariant 1**:
* **`verified`**: All tools, libraries, and architectures covered are pure OSI-approved open source with self-hostable full feature sets and zero vendor lock-in or open-core tiers.
* **`needs_check`**: Tooling scope has not yet been audited; blocks promotion to `ready`.
* **`not_applicable`**: Purely philosophical, wellness, travel, or conceptual essay with no software tooling recommendations (`requires_oss_mandate: false`).
* **`blocked_proprietary`**: Relies on proprietary SaaS, vendor-locked platforms, or open-core ("Community Edition") tooling. Cannot enter `ready` or `in_progress`; must either be reframed around pure OSS equivalents or marked `rejected`.

---

## 4. Lifecycle Hygiene & Human-in-the-Loop Boundary

1. **Soft `ready` Queue Cap (`15`):** Keeping at most `15` `ready` items prevents backlog bloat; lower-scoring overflow automatically demotes to `parked`.
2. **Staleness Flagging (`>60` Days):** `manage_ideas.py --triage-report` dynamically flags `inbox` and `incubating` items untouched for over 60 days without mutating rendered Markdown dates.
3. **Overlap Routing (`merged`):** If a candidate overlaps an existing active article (`>= 0.72` similarity or matching concept), mark it `merged` and run [`update_article`](../../update_article/SKILL.md) on that existing essay instead.
4. **Strict Human `pick` Gate:** `curate_ideas` **never** invokes [`create_article`](../../create_article/SKILL.md) autonomously. Promotion from `ready` → `in_progress` → `published` happens **only** on an explicit human `pick`.
