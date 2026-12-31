# ThoughtsInWords Repository Governance Rules

This rule governs all article authoring, updating, simplification, multi-persona review, retirement/archival, and index reconciliation workflows in **ThoughtsInWords**.

## Invariant 1 — Pure Open-Source Systems Mandate & `Scope & Licensing Note`

* When an article covers tools, libraries, frameworks, platforms, or software architectures, include **only pure open-source systems** governed by OSI-approved open-source licenses with the full feature set self-hostable and free of vendor lock-in or paywalled tiers.
* **Exclude:** Premium/commercial-only systems, proprietary/vendor-locked systems, and community-based/open-core ("Community Edition") systems. Omit or replace non-qualifying systems in prose, tables, and diagrams with pure open-source equivalents (while preserving valid open standard/specification references).
* Qualifying articles covering systems or tooling **MUST** include this exact callout if not already stated:
  ```markdown
  > **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.
  ```

## Invariant 2 — Directory Layout & `kebab-case.md` Naming

* Store articles inside an existing topic category folder at `articles/<category>/<kebab-case-slug>.md`. Never use date-based (`YYYY/MM/DD`) directories, uppercase letters, underscores (`_`), or empty directories.
* Store review reports at `reviews/<category>/<kebab-case-slug>-review.md`.
* Store optional generated article images at `assets/images/<category>/<kebab-case-slug>.png` (zero empty directories under `assets/`), keeping `articles/` purely Markdown. Embed from `articles/<category>/<slug>.md` using relative paths `![Alt text](../../assets/images/<category>/<kebab-case-slug>.png)`.
* Store optional essay-paired companion utilities under `utils/<kebab-case-slug>/` (each containing a `README.md` with companion article links, pure-OSS zero-dependency code, and a deterministic `--self-test` for Python scripts, cataloged in [`utils/README.md`](../../utils/README.md) under the `MIT` license in [`LICENSE-CODE`](../../LICENSE-CODE)).
* Optional unvalidated rough drafts may live in `scratch/` (exempt from Checks 1–14 and Invariant 3 metadata); published `articles/` and indexes **MUST NOT** link into `scratch/`.

## Invariant 3 — Immutable Header Metadata & Bottom Section Ordering

* Every article **MUST** include `**Date:** Month Day, Year` at the top (e.g., `**Date:** November 18, 2026`). **Never** overwrite or alter the original `**Date:**` once published.
* Every subsequent edit **MUST** add or update `**Last Updated:** Month Day, Year` directly beneath `**Date:**`.
* Reviewed articles **MUST** include ``**Review:** [Expert & Architecture Review Report](../../reviews/<category>/<slug>-review.md)`` directly beneath the date headers.
* Bottom sections **MUST** appear in this exact order at the end of the file:
  1. `## Related Articles` — 2–3 relative `.md` links with brief connection notes.
  2. `## References` — (if present) existing citations, footnotes, and inline links must **never** be deleted. Every external URL in `## References` and prose **MUST** use explicit Markdown link syntax `[Descriptive Title](https://...)` (never bare `https://...` URLs, which do not auto-link under Jekyll/Kramdown on GitHub Pages; percent-encode literal parentheses in URLs as `%28`/`%29`), and every same-page `#anchor` link **MUST** resolve identically under both GFM and Jekyll/Kramdown (avoid `&` or punctuation causing `--` vs `-` slug drift in linked headings).
  3. `## Changelog` — at the **very bottom**, in reverse chronological order (`- **Mon DD, YYYY:** <summary>`), seeded with `- **Mon DD, YYYY:** Initial publication.` matching `**Date:**` when created.

## Invariant 4 — Hybrid Window `[NEW]`, `[UPDATED]` Exclusivity & Trail Parity

* **Hybrid Window `[NEW]` Formula:** Keep `[NEW]` on all articles published within **7 days** of the newest article's `**Date:**`, bounded by a minimum of `3` and maximum of `5`: `expected_count = min(5, max(3, count_within_7_days))`.
* **`[UPDATED]` Exclusivity & Cap:** Maintain at most `5` revised entries under `* **Recently Updated (Revision Trail, Max 5):**` in [`README.md`](../../README.md) and [`articles/README.md`](../../articles/README.md). An article holding `[NEW]` must **never** simultaneously hold `[UPDATED]`.
* **1-to-1 Index & Changelog Parity:** `[NEW]`, `[UPDATED]`, and category/total article counts must match 1-to-1 between [`README.md`](../../README.md) and [`articles/README.md`](../../articles/README.md), and every lifecycle event (`Added`, `Updated`, `Simplified`, `Reviewed & Updated`, `Retired`, `Rotated (\`[NEW]\`)`) must be recorded under `### Month Day, Year` in [`articles/CHANGELOG.md`](../../articles/CHANGELOG.md) per [`organize_readme/SKILL.md`](../skills/organize_readme/SKILL.md).
* **Mandatory Verification Gate:** Every content, retirement, utility, or index mutation must pass `bash verify_links.sh` ([`verify_links.sh`](../../verify_links.sh) Checks 1–14 == exit code `0`, including Check 12 Jekyll/GitHub Pages Liquid safety, Check 13 `articles/trails.json` topology parity, and Check 14 `utils/` companion utilities integrity).

## Invariant 5 — Article Retirement & Archival Lifecycle

* **Archive Directory Layout:** Retired articles move from `articles/<category>/<slug>.md` to `archive/<category>/<kebab-case-slug>.md` (preserving `kebab-case.md` naming and zero empty directories) and are cataloged in [`archive/README.md`](../../archive/README.md) so active `articles/` counts and `[NEW]`/`[UPDATED]` cohorts remain clean.
* **Immutable Dates & Archival Metadata:** Every archived article **MUST** preserve its original `**Date:** Month Day, Year` verbatim, add `**Status:** Retired (Superseded)` or `**Status:** Retired (Archived)` and `**Retired:** Month Day, Year` directly beneath `**Date:**`, include `**Superseded By:** [Replacement Title](../../articles/<category>/<new-slug>.md)` when superseded, display an archival notice blockquote (`> **Archived:** ...`) beneath the header, and append a retirement bullet to its bottom `## Changelog`.
* **Zero-Broken-Link Migration:** Before completing retirement, every inbound link across `articles/` and `articles/README.md` (including Reading Trails) **MUST** be rewired to the replacement article (or removed/noted if archived without replacement), historical links in [`articles/CHANGELOG.md`](../../articles/CHANGELOG.md) updated to `../archive/<category>/<slug>.md`, relative links inside the archived file adjusted to resolve from `archive/<category>/`, and any paired review report moved to `archive/reviews/<category>/<slug>-review.md`.
