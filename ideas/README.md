# Idea Backlog & Curation Queue

Welcome to the upstream curation queue for **ThoughtsInWords** ([Root Overview](../README.md) | [Full Article Index](../articles/README.md) | [Review Reports](../reviews/README.md) | [Archive Ledger](../archive/README.md) | [Curate Ideas Skill](../.agent/skills/curate_ideas/SKILL.md)).

> **File-Over-App & Isolation Notice:** [`backlog.json`](backlog.json) is the canonical schema-validated source of truth for this backlog; this file is deterministically rendered by `manage_ideas.py` and must never be edited manually. Entries here remain strictly outside `articles/` counts, `[NEW]`/`[UPDATED]` badges, and `articles/CHANGELOG.md` until explicitly promoted via human `pick` → `create_article`.

---

## Queue Summary (Synced `2026-12-05` | 4 Total)

| Lifecycle Status | Count | Notes |
| :--- | :---: | :--- |
| **Ready (`ready`)** | 3 / 15 | Scored `>= 7.5`, Invariant 1 verified, pickable for `create_article` |
| **In Progress (`in_progress`)** | 0 | Explicitly picked and currently authoring |
| **Incubating (`incubating`)** | 1 | Needs thesis, OSS check, or rubric refinement |
| **Inbox (`inbox`)** | 0 | Newly captured or internally scouted sparks |
| **Published (`published`)** | 0 | Promoted into active `articles/` essays |
| **Parked / Merged / Rejected** | 0 | Parked (0), Merged (0), Rejected (0) |

---

## Ready Queue (Pickable — 3 / 15)

| ID | Idea | Category | Score | Effort | OSS | Related Articles | Updated |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| `IDEA-001` | Property-Based and Contract Testing for OpenAPI Specifications | `testing` | `9.2` | `standard-essay` | `verified` | [balancing-reuse-vs-functional-steps](../articles/testing/balancing-reuse-vs-functional-steps.md), [design-first-partner-api-openapi-architecture](../articles/devops/design-first-partner-api-openapi-architecture.md) | 2026-12-05 |
| `IDEA-003` | Deterministic Control Planes for Local-First Knowledge Gardens | `ai` | `9.2` | `standard-essay` | `verified` | [file-over-app-manifesto](../articles/philosophy/file-over-app-manifesto.md), [local-first-zero-backend-utility-design](../articles/design/local-first-zero-backend-utility-design.md) (+1) | 2026-12-05 |
| `IDEA-002` | Idempotency Keys and the Transactional Outbox Pattern | `distributed-systems` | `9.0` | `deep-architecture` | `verified` | [saga-pattern-distributed-transactions](../articles/distributed-systems/saga-pattern-distributed-transactions.md), [anatomy-of-distributed-lock](../articles/distributed-systems/anatomy-of-distributed-lock.md) (+1) | 2026-12-05 |

## In Progress (0)

*No ideas currently in progress.*

## Incubating (1)

| ID | Idea | Category | Score | OSS | Origin | Updated |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| `IDEA-004` | Rootless Containers and Linux User Namespace Boundaries | `cloud-native` | — | `verified` | `garden_gap` | 2026-12-05 |

## Inbox (0)

*Inbox is empty.*

## Published (Promoted to Articles — 0)

*No ideas promoted to `articles/` yet.*

## Parked, Merged & Rejected (0)

*No parked, merged, or rejected ideas.*
