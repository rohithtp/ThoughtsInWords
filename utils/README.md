# Companion Utilities (`utils/`)

**Navigation:** [Root Overview](../README.md) | [Full Article Index](../articles/README.md) | [Architectural Plans Index](../plan/README.md) | [Plan 13 — Companion Utilities Structure](../plan/13-companion-utilities-structure-plan.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

`utils/` houses small, self-contained companion utilities paired with essays in **ThoughtsInWords**. Every utility here is pure open source licensed under the [MIT License (`LICENSE-CODE`)](../LICENSE-CODE), runs with **zero external runtime dependencies** (offline and air-gap friendly), includes a deterministic `--self-test`, and is validated on every commit by **Check 14** in [`verify_links.sh`](../verify_links.sh).

---

## Utilities Catalog

| Utility | Runtime | Companion Essay(s) | Verification |
| :--- | :--- | :--- | :--- |
| [Model Allowlist Gate](./model-allowlist-gate/README.md) | Python 3.11+ stdlib (`dependencies = []`) | [Open-Weight Models](../articles/ai/open-weight-models.md), [Local LLM Lifecycle in Ollama](../articles/ai/local-llm-lifecycle-ollama-model-management.md) | `bash .agent/skills/organize_readme/scripts/run_python.sh utils/model-allowlist-gate/check_model.py --self-test` |

---

## Adding a Companion Utility

Every new utility added under `utils/` must satisfy the **Plan 13** / **Check 14** contract:

1. **Directory Naming:** Place it in `utils/<kebab-case-slug>/` (lowercase ASCII letters, digits, and single hyphens; zero empty directories).
2. **Documentation & Back-Links:** Include `utils/<slug>/README.md` with the verbatim Invariant 1 `Scope & Licensing Note`, honest scope boundaries, usage examples, and relative links back to its companion essay(s) in `articles/`.
3. **Catalog Registration:** Add a row for `utils/<slug>/README.md` to the **Utilities Catalog** table above (Check 14 enforces zero orphan utilities and validates all local links).
4. **Pure-OSS & Zero-Dependency Defaults:** Use OSI-approved tooling only (`MIT` via `LICENSE-CODE`) with no mandatory third-party runtime packages; avoid network calls by default and keep any optional API integration strictly loopback-restricted unless explicitly overridden.
5. **Deterministic Verification:** Provide a `--self-test` mode for Python scripts (invoked offline by Check 14 with `PYTHONDONTWRITEBYTECODE=1`) and keep shell scripts executable with clean `bash -n` syntax. All `.json` manifests must parse as valid UTF-8 JSON.
