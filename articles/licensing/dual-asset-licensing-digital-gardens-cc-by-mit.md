# Why We Migrated to Dual-Asset Licensing (CC BY 4.0 + MIT): Evaluating License Models for Digital Gardens and Hybrid Repositories

**Date:** December 3, 2026
**Last Updated:** December 3, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/licensing/dual-asset-licensing-digital-gardens-cc-by-mit-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

> **Not Legal Advice:** This article documents an architectural and repository-governance licensing decision, not formal legal counsel. Consult qualified legal counsel before applying license changes to multi-contributor, patent-sensitive, or employer-adjacent repositories.

## Summary

**ThoughtsInWords** started under **The Unlicense** (`Unlicense`), a two-paragraph public-domain dedication designed for software binaries. As the repository matured into a hybrid **digital garden**—housing over 120 authored essays, review reports, and plans alongside Python automation, JSON schemas, and shell verification scripts—The Unlicense proved misaligned with both asset classes, scoring **4.7 / 10** on a six-criterion rubric covering artifact legal fit, attribution, civil-law resilience, SBOM (Software Bill of Materials) acceptance, operational simplicity, and patent posture. After evaluating seven license models and three repository packaging layouts, we migrated prospectively to a **dual-asset licensing model**: **Creative Commons Attribution 4.0 International** (CC BY 4.0; SPDX: `CC-BY-4.0`) in [`LICENSE`](../../LICENSE) for written content, and the **MIT License** (`MIT`) in [`LICENSE-CODE`](../../LICENSE-CODE) and [`pyproject.toml`](../../pyproject.toml) for code and tooling (**9.4 / 10**).

## Key Points

* **Digital Gardens Are Dual-Asset Repositories:** A modern knowledge repository mixes copyrightable prose (`articles/`, `reviews/`, `archive/`, `plan/`, `README.md`) with executable software tooling (`.agent/`, `verify_links.sh`, `pyproject.toml`). No single software or content license fits both cleanly without compromise.
* **Why The Unlicense Scored Lowest (`4.7 / 10`):** The Unlicense targets compiled software binaries, omits database and content-specific provisions, relies on informal fallback phrasing in civil-law countries, waives attribution for authored essays, and triggers automated SBOM flags in conservative enterprise pipelines.
* **Why `CC-BY-4.0` + `MIT` Won (`9.4 / 10`):** Pairing `CC-BY-4.0` (prose) with `MIT` (code) matches each artifact to its global standard—preserving broad commercial and remix reuse while enforcing attribution for personal writing and providing clean OSI-approved, universally allowlisted code licensing.
* **How Other Candidates Rated:** `CC-BY-4.0 + Apache-2.0` (`9.1 / 10`) is the strongest upgrade if tooling ever requires explicit patent grants; `CC-BY-SA-4.0 + MIT` (`8.3 / 10`) suits copyleft-first essay collections; and `CC0-1.0 + 0BSD` (`8.2 / 10`) is the best zero-attribution alternative to The Unlicense.
* **Prospective Migration Semantics:** Public-domain dedications cannot retroactively revoke rights already granted on earlier copies. Moving to `CC-BY-4.0` + `MIT` governs current and future distributions, edits, and new essays cleanly going forward.

---

## The Problem: Why The Unlicense Failed a Modern Digital Garden

From the outside, **ThoughtsInWords** looks like a Markdown blog. Inside the repository tree, however, it functions as a **hybrid content-and-automation system** split across two distinct legal asset classes:

1. **Written Knowledge Assets:** Essays in `articles/`, structured multi-persona review reports in `reviews/`, retired snapshots in `archive/`, architectural roadmaps in `plan/`, and index documentation in `README.md`.
2. **Software & Control-Plane Tooling:** Python workflow orchestrators, JSON Schema validators, and single-writer index reconcilers under `.agent/skills/`, repository health checks in `verify_links.sh`, helper shell scripts, PEP 639 metadata in `pyproject.toml`, and standalone code snippets embedded inside technical guides.

```mermaid
flowchart LR
    Repo["ThoughtsInWords Repository"] --> Content["Written Content & Docs<br/>articles/, reviews/, archive/, plan/, README.md"]
    Repo --> Code["Code, Scripts & Tooling<br/>.agent/, verify_links.sh, *.sh, pyproject.toml, inline code"]
    Content -->|"Governed by LICENSE"| CCBY["CC-BY-4.0<br/>Share & adapt with attribution to Rohith TP"]
    Code -->|"Governed by LICENSE-CODE"| MIT["MIT License<br/>OSI-approved permissive software + PEP 639 metadata"]
```

Applying **The Unlicense** across both trees created four structural defects:

* **Artifact Mismatch:** The Unlicense explicitly states *"This is free and unencumbered software released into the public domain… either in source code form or as a compiled binary."* Applying binary-oriented software prose to philosophical reflections, travel guides, and architectural essays creates unnecessary legal ambiguity and omits **EU *sui generis* database rights** (European legal protections for structured collections and compilations that lack creative originality).
* **Civil-Law Fallback Fragility:** Under statutes such as Germany's *Urheberrechtsgesetz* ([UrhG § 29](https://www.gesetze-im-internet.de/englisch_urhg/englisch_urhg.html)), authors cannot unilaterally abandon copyright into the public domain. Downstream consumers in civil-law jurisdictions depend entirely on a license's fallback clause—and The Unlicense's informal two-paragraph phrasing lacks the battle-tested fallback engineering of Creative Commons 4.0 or standard OSI licenses.
* **Zero Authorial Attribution:** **ThoughtsInWords** is an authored digital garden presenting personal essays and technical analysis by **Rohith TP**. A public-domain waiver removes all legal obligation to credit the author or indicate modifications when essays are syndicated, translated, or republished.
* **Undocumented Package & SBOM Posture:** Neither `README.md` nor `pyproject.toml` declared machine-readable **SPDX** (Software Package Data Exchange standard machine-readable license identifiers) metadata, and enterprise SBOM scanners frequently flag `Unlicense` for manual legal review due to its informal drafting and patent silence.

---

## Weighted Evaluation Rubric (0–10 Scale)

To avoid choosing a license by habit or gut feel, every candidate model was scored from **0 to 10** across six weighted criteria reflecting the priorities of a personal, pure open-source digital garden with active Python/shell automation:

| Criterion | Weight | What a 10 / 10 Looks Like |
| :--- | :---: | :--- |
| **Artifact Legal Fit** | **25%** | Each file type (prose vs. executable code) uses a license explicitly written and endorsed for that medium by its steward (Creative Commons, OSI). |
| **Attribution & Authorial Integrity** | **20%** | Legally requires crediting the author (**Rohith TP**), linking the license, and noting modifications on adapted works. |
| **Cross-Border & Civil-Law Resilience** | **15%** | Enforceable worldwide without relying on voidable copyright abandonment in civil-law jurisdictions; explicit moral-rights handling. |
| **Downstream Code & SBOM Acceptance** | **15%** | Clean OSI approval for code, recognized SPDX identifiers, and zero friction in enterprise Open Source Program Offices (OSPOs), Linux distros, and Python packaging. |
| **Operational Simplicity** | **15%** | Minimal root files, low compliance overhead for casual readers/reusers, and zero `NOTICE`-file ceremony unless warranted. |
| **Patent & Risk Posture** | **10%** | Clear, predictable handling of patent risk and liability/warranty disclaimers for downstream adopters. |

---

## Candidate License Rating Matrix (0–10)

Every row below computes its overall score as the exact weighted sum across the six criteria:

| Candidate Model | Writing License | Code License | Fit (25%) | Attr (20%) | Civil (15%) | SBOM (15%) | Simp (15%) | Patent (10%) | Weighted Score | Verdict |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Dual-Asset Attribution (MIT)** | `CC-BY-4.0` | `MIT` | 10 | 10 | 9 | 10 | 9 | 7 | **9.4 / 10** | **Chosen** |
| **Dual-Asset Attribution (Apache)** | `CC-BY-4.0` | `Apache-2.0` | 10 | 10 | 9 | 10 | 5 | 10 | **9.1 / 10** | Strong Runner-Up |
| **Dual-Asset ShareAlike** | `CC-BY-SA-4.0` | `MIT` | 8 | 10 | 9 | 9 | 6 | 7 | **8.3 / 10** | Copyleft Alternative |
| **Dual-Asset Zero-Attribution** | `CC0-1.0` | `0BSD` | 10 | 4 | 10 | 9 | 9 | 7 | **8.2 / 10** | Best Public-Domain Path |
| **Single Content License** | `CC-BY-4.0` | `CC-BY-4.0` | 5 | 10 | 8 | 3 | 10 | 4 | **6.8 / 10** | Misapplies CC to Code |
| **Single Public-Domain Tool** | `CC0-1.0` | `CC0-1.0` | 4 | 4 | 10 | 2 | 10 | 2 | **5.3 / 10** | Blocked for Code |
| **Status Quo (Retiring)** | `Unlicense` | `Unlicense` | 3 | 3 | 4 | 5 | 10 | 5 | **4.7 / 10** | **Retired** |

*Column Key:* **Fit (25%)** = Artifact Legal Fit · **Attr (20%)** = Attribution & Authorial Integrity · **Civil (15%)** = Cross-Border & Civil-Law Resilience · **SBOM (15%)** = Downstream Code & SBOM Acceptance · **Simp (15%)** = Operational Simplicity · **Patent (10%)** = Patent & Risk Posture.

---

## Deep-Dive Rating Breakdown of Every Consideration

### 1. `CC-BY-4.0` (Writing) + `MIT` (Code) — **9.4 / 10 (Chosen)**

* **Why It Won:** It pairs the global gold standard for open-access writing (`CC-BY-4.0`) with the most universally understood permissive code license (`MIT`). Readers, educators, and translators can freely republish, quote, or adapt essays—even commercially—provided they retain identification, attribution, and warranty-disclaimer notices ([Section 3(a)(1)(A)](https://creativecommons.org/licenses/by/4.0/legalcode)), link to the license, mark modifications, avoid applying **Effective Technological Measures** (digital rights management / DRM restrictions barred by Section 2(a)(5)(B)), and ensure any Adapter's License lets downstream users comply with CC BY 4.0 (Section 3(a)(4)). Meanwhile, developers reusing `.agent/` scripts, schemas, or `verify_links.sh` get a concise, OSI-approved `MIT` grant that passes every automated SBOM scanner.
* **Known Trade-Off:** `MIT` relies on an implied patent posture without an explicit patent license, `CC-BY-4.0` Section 2(b)(2) explicitly excludes patent and trademark rights from its prose license, and `CC-BY-4.0` is **not compatible with GPLv3** (unlike `CC-BY-SA-4.0`, which carries one-way GPLv3 compatibility). For essays and local repository governance scripts, a `7 / 10` patent posture is appropriate without adding `NOTICE`-file ceremony.

### 2. `CC-BY-4.0` (Writing) + `Apache-2.0` (Code) — **9.1 / 10 (Runner-Up)**

* **Why It Scored Second:** `Apache-2.0` adds an explicit patent license (Section 3) and a **defensive patent-retaliation clause** (which terminates a litigant's patent grant if they sue over the licensed code), earning a **10 / 10** on Patent & Risk Posture.
* **Why It Lost 0.3 Points:** Operational Simplicity drops from `9` to `5` for a personal digital garden. `Apache-2.0` requires preserving `NOTICE` files and documenting modified files—appropriate for distributed infrastructure, cryptographic libraries, or multi-organization SDKs, but heavier than necessary for repository validation scripts and inline code examples. Upgrading `LICENSE-CODE` from `MIT` to `Apache-2.0` later remains straightforward if `.agent/` tooling is ever spun out as a standalone production framework.

### 3. `CC-BY-SA-4.0` (Writing) + `MIT` (Code) — **8.3 / 10 (Copyleft Option)**

* **Why Consider It:** Adding ShareAlike (`SA`) forces anyone who remixes, translates, or expands an essay to publish their derivative under `CC-BY-SA-4.0` as well (the Wikipedia model), while also providing one-way compatibility with `GPLv3` for adapted content.
* **Why It Scored Lower:** ShareAlike imposes reciprocal licensing friction (`Fit: 8`, `Simp: 6`) on downstream educators, newsletter curators, and technical writers who want to synthesize excerpts into differently licensed works—such as `CC-BY-4.0` courseware or documentation. Maximizing frictionless knowledge sharing with attribution favored `CC-BY-4.0` over `CC-BY-SA-4.0`.

### 4. `CC0-1.0` (Writing) + `0BSD` (Code) — **8.2 / 10 (Best Zero-Attribution Option)**

* **Why Consider It:** If your overriding philosophy is *"zero strings attached, no attribution required,"* this pairing executes that intent properly: `CC0-1.0` provides a vetted three-tier public-domain dedication with EU *sui generis* database rights and a robust Section 3 fallback license, while `0BSD` (or `MIT-0` for enterprise familiarity) provides an OSI-approved zero-attribution software license free of civil-law waiver defects.
* **Why It Scored Lower:** Attribution drops to `4 / 10` (community norm only, zero legal requirement). Because **ThoughtsInWords** is an authored collection tied to **Rohith TP**, waiving attribution altogether gives up rightful credit without meaningfully improving legitimate reuse.

### 5. Single License: `CC-BY-4.0` Everywhere — **6.8 / 10**

* **Why It Failed:** Maximum simplicity (`10 / 10`), weak technical execution (`Fit: 5`, `SBOM: 3`). Creative Commons' own [Software FAQ](https://creativecommons.org/faq/#can-i-apply-a-creative-commons-license-to-software) explicitly advises **against** applying Creative Commons licenses to software because they lack software-specific patent terms, source/binary distribution clarity, and GPL compatibility—causing automated compliance pipelines to reject repositories whose Python/shell code is marked `CC-BY-4.0`.

### 6. Single License: `CC0-1.0` Everywhere — **5.3 / 10**

* **Why It Failed:** While `CC0-1.0` excels for datasets and prose (`Civil: 10`), applying it to software code runs straight into [CC0 Section 4(a)](https://creativecommons.org/publicdomain/zero/1.0/legalcode)'s explicit patent exclusion. Both the [Open Source Initiative (OSI)](https://opensource.org/faq#cc-zero) (following Creative Commons' 2012 withdrawal) and [Fedora Legal](https://docs.fedoraproject.org/en-US/legal/allowed-licenses/) (2022 `allowed-content` restriction) exclude `CC0-1.0` from OSI-approved software code, dropping SBOM Acceptance to `2 / 10`.

### 7. Status Quo: `The Unlicense` Everywhere — **4.7 / 10 (Retired)**

* **Why It Was Replaced:** Lowest overall fit (`3 / 10`) for a writing-first digital garden, weak attribution (`3 / 10`), debated civil-law fallback strength (`4 / 10`), and frequent corporate SBOM flags (`5 / 10`). Its only advantage was single-file simplicity (`10 / 10`)—insufficient to justify keeping an ill-suited legal instrument on 120+ essays.

---

## Rating the Repository Packaging & Metadata Layouts

Choosing the licenses is half the design; structuring the repository files so humans, Git platforms, and Python packaging tools detect them unambiguously is the other half. We scored three layouts from **0 to 10** using explicit operational weights: **Tooling & SBOM Clarity (40%)**, **Maintenance Simplicity (40%)**, and **Forge & Multi-File Predictability (20%)**:

| Packaging Layout | Files Touched | Tooling & SBOM (40%) | Maintenance Simplicity (40%) | Forge Predictability (20%) | Weighted Rating | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Standard Dual Files + PEP 639** | `LICENSE` (`CC-BY-4.0`), `LICENSE-CODE` (`MIT`), `README.md`, `pyproject.toml` | 9 | 10 | 7 | **9.0 / 10** | **Chosen** |
| **Full FSFE REUSE 3.3** | `REUSE.toml`, `LICENSES/CC-BY-4.0.txt`, `LICENSES/MIT.txt`, `LICENSE`, `README.md`, `pyproject.toml` | 10 | 7 | 9 | **8.6 / 10** | Graduation Path |
| **Minimal Content-Only** | `LICENSE` (`CC-BY-4.0`), `README.md` | 4 | 10 | 5 | **6.6 / 10** | Rejected |

* **Why Standard Dual Files Won (`9.0 / 10`):** Keeping `CC-BY-4.0` in root `LICENSE` aligns the primary license file with the repository's 120+ essays, while `LICENSE-CODE` + PEP 639 `license = "MIT"` and `license-files = ["LICENSE-CODE"]` in `pyproject.toml` gives Python tooling explicit machine-readable clarity—without needing a `LICENSES/` folder or `REUSE.toml` path globs on every future folder addition.
* **The Forge Auto-Detection Caveat (`7 / 10`):** When two root license files (`LICENSE` and `LICENSE-CODE`) coexist, automated Git forge detectors (such as GitHub's `licensee`) frequently report `"Other"` or `"Multiple licenses"` (`NOASSERTION`) rather than a single clean `CC-BY-4.0` badge. Explicit documentation in `README.md`'s `## License` section, PEP 639 fields in `pyproject.toml`, and local `ScanCode Toolkit` verification are therefore essential to eliminate downstream guesswork.
* **When to Graduate to FSFE REUSE 3.3 (`8.6 / 10`):** If third-party contributors begin submitting code PRs, or if the repository hosts mixed-license datasets (`CC0-1.0`) alongside `CC-BY-4.0` prose and `MIT`/`Apache-2.0` packages, adding `REUSE.toml` and enforcing `reuse lint` in CI becomes worthwhile.

```mermaid
flowchart TD
    Start["Hybrid Repository Layout"] --> Contrib{"Multiple External Code Contributors<br/>or Mixed Dataset Licenses?"}
    Contrib -->|"No (Single-Author Digital Garden)"| Dual["Use Standard Dual Files (9.0/10)<br/>LICENSE + LICENSE-CODE + pyproject.toml"]
    Contrib -->|"Yes"| Reuse["Adopt FSFE REUSE 3.3 (8.6/10)<br/>REUSE.toml + LICENSES/ + reuse lint"]
    Dual --> Patent{"Tooling Becomes Standalone SDK<br/>or Patent-Exposed?"}
    Patent -->|"No"| KeepMIT["Keep MIT in LICENSE-CODE (9.4/10)"]
    Patent -->|"Yes"| UpgradeApache["Upgrade LICENSE-CODE to Apache-2.0 (9.1/10)"]
```

### Blast Radius & When NOT to Use Dual-Asset Licensing

Do **not** rely on a lightweight two-file `LICENSE` + `LICENSE-CODE` split when any of these failure modes apply:

1. **Strict Forge Badge / Zero-Ambiguity Enterprise Pipelines:** If downstream enterprise mirrors automatically block `NOASSERTION` / `"Other"` multi-license forge outputs, adopt **FSFE REUSE 3.3** (`REUSE.toml` + `LICENSES/`) or split the Python tooling into a dedicated code repository.
2. **Multi-Contributor Repositories Without Historical Consent:** Never swap licenses across a multi-author repository without explicit written re-licensing consent (or an existing Contributor License Agreement) from every prior copyright holder.
3. **Tightly Coupled Literate / Notebook Repositories:** When executable code and narrative prose share the same JSON/notebook files (`.ipynb`), file-level dual licensing breaks down; prefer a clean code license (`MIT` / `Apache-2.0`) or `FSFE REUSE 3.3` per-file declarations.
4. **Patent-Exposed Tooling:** If the repository's scripts grow into a distributable SDK, protocol implementation, or ML inference runtime, upgrade `LICENSE-CODE` to `Apache-2.0` immediately.

---

## Implementation Architecture & Prospective Migration Semantics

Moving from a weighted scoring model into production requires mapping each directory cleanly, resolving sub-file scanner boundaries, and understanding what a license change can and cannot alter in Git history.

### Final Repository Layout & Sub-File Boundaries

```text
ThoughtsInWords/
├── LICENSE          # Verbatim Creative Commons Attribution 4.0 International (CC-BY-4.0)
├── LICENSE-CODE     # Verbatim MIT License (Copyright (c) 2026 Rohith TP)
├── README.md        # ## License section documenting the Content vs. Code boundary
├── pyproject.toml   # PEP 639 metadata: license = "MIT", license-files = ["LICENSE-CODE"]
├── articles/        # Prose governed by CC-BY-4.0 (standalone inline snippets licensed under MIT)
├── reviews/         # Governed by CC-BY-4.0 (LICENSE)
├── archive/         # Governed by CC-BY-4.0 (LICENSE)
├── plan/            # Governed by CC-BY-4.0 (LICENSE)
├── .agent/          # Covered by MIT (LICENSE-CODE)
└── verify_links.sh  # Covered by MIT (LICENSE-CODE)
```

* **Resolving the Embedded Code Snippet Boundary:** File-level license scanners (`ScanCode Toolkit`, `FSFE REUSE`) evaluate `articles/*.md` at the file boundary and classify each essay as `CC-BY-4.0`, whereas our `README.md` grants `MIT` terms to standalone code snippets embedded inside technical guides. For human readers copying a helper function, `README.md` provides clear permission; if strict automated per-snippet provenance is ever needed inside downstream repositories, wrap reusable blocks with SPDX snippet tags (`SPDX-SnippetBegin`, `SPDX-License-Identifier: MIT`, `SPDX-SnippetEnd`) or extract them into standalone `.py`/`.sh` files under `.agent/` or `examples/`.
* **PEP 639 Packaging Metadata & Cross-Asset Nuance:** In `pyproject.toml`, declaring PEP 639 fields keeps the tooling license machine-readable:

  ```toml
  [project]
  name = "thoughts-in-words-agents"
  readme = "README.md"
  license = "MIT"
  license-files = ["LICENSE-CODE"]
  ```

  Note two operational details: first, our root `pyproject.toml` is currently a metadata and dependency manifest without a `[build-system]` table; if you ever publish `.agent/` tooling as a built wheel/sdist, ensure your build backend supports PEP 639 (such as `setuptools >= 77.0.0`, `hatchling >= 1.27`, or `flit-core >= 3.11`) so Core Metadata 2.4 emits `License-Expression: MIT` and `License-File: LICENSE-CODE` cleanly. Second, referencing `readme = "README.md"` inside an `MIT`-declared Python package bundles a `CC-BY-4.0` README into any built source distribution—acceptable for personal documentation, though worth separating into a code-only `README` if the package is ever published to PyPI.

### Socio-Legal Reality Check: Avoiding the "Engineer's Philosophy" Pitfall

Swapping two text files and updating `pyproject.toml` feels like a clean refactoring PR—scoring `4.7` before and `9.4` after. Treating licensing purely as deterministic configuration, however, overlooks three stubborn human and historical realities:

1. **Permanent Git-History Split-Provenance:** Re-licensing does not rewrite history. Commits recorded prior to December 3, 2026 remain permanently accessible under The Unlicense for anyone who cloned or forked those snapshots. Strict enterprise auditors inspect commit boundaries, so tagging the re-licensing commit in Git is essential to demarcate the exact historical boundary.
2. **Casual Human Friction with Attribution Rules:** Most individual readers know they should credit an author (`CC-BY-4.0`), yet routinely omit links to the license text or fail to summarize modifications. Licenses set clear legal guardrails, not automatic compliance.
3. **Authorship & Employer IP Constraints:** A unilateral license migration is legally valid only because **ThoughtsInWords** is sole-authored by **Rohith TP** on personal time with zero un-cleared third-party PRs or conflicting employer IP claims.

### Pure Open-Source Verification & Maintainer Migration Checklist

1. **Audit Git History & Authorship:** Confirm single-author ownership (or obtain written consent from all past contributors) and verify no employer IP assignment conflicts exist.
2. **Place Verbatim Root License Files:** Fetch the official plain-text `CC-BY-4.0` legal code into `LICENSE` and add `MIT` (with current copyright year and author) to `LICENSE-CODE`.
3. **Declare Machine-Readable Metadata:** Add PEP 639 `license` and `license-files` fields to `pyproject.toml` (upgrading `[build-system]` backends if distributing wheels).
4. **Document Boundaries in `README.md` & Tag the Commit:** Add a clear `## License` section mapping prose vs. code paths (including inline snippet rules) and create an annotated Git tag at the migration commit to mark the prospective Unlicense → `CC-BY-4.0` + `MIT` boundary.
5. **Audit Locally with Pure Open-Source Tools:** Run **[ScanCode Toolkit](https://github.com/aboutcode-org/scancode-toolkit)** (`Apache-2.0`, `scancode -l --json-pp licenses.json .`)—or **[FSFE REUSE Tool](https://reuse.software/spec/)** (`GPL-3.0-or-later`, `reuse lint`) if using `REUSE.toml`—to verify zero unintended license leakage without relying on proprietary or open-core SaaS scanners.

---

## Related Articles

* [The Unlicense vs. Creative Commons Zero (CC0 1.0): Choosing a Public-Domain Dedication for Code, Data, and Creative Works](unlicense-vs-cc0-comparison.md) — Analyzes the cross-border legal mechanics, OSI/FSF/Fedora stances, and patent boundaries that underpin this migration's scoring rubric.
* [File Over App: A Manifesto for Digital Longevity](../philosophy/file-over-app-manifesto.md) — Explains why durable open file formats must be paired with durable open licensing so knowledge outlives any single platform.
* [Understanding Third-, Second-, and First-Party Providers: A Single-Page Summary](../devops/third-party-providers.md) — Frames how third-party components and licenses cross organizational trust boundaries, connecting directly to SBOM gates and dual-asset clarity.

## References

1. **Creative Commons** — Attribution 4.0 International (CC BY 4.0) Legal Code: [https://creativecommons.org/licenses/by/4.0/legalcode](https://creativecommons.org/licenses/by/4.0/legalcode)
2. **Creative Commons** — Frequently Asked Questions (Applying CC Licenses to Software): [https://creativecommons.org/faq/#can-i-apply-a-creative-commons-license-to-software](https://creativecommons.org/faq/#can-i-apply-a-creative-commons-license-to-software)
3. **Creative Commons** — CC0 1.0 Universal Legal Code: [https://creativecommons.org/publicdomain/zero/1.0/legalcode](https://creativecommons.org/publicdomain/zero/1.0/legalcode)
4. **Creative Commons** — CC0 FAQ (Software Recommendation & Patent Posture): [https://wiki.creativecommons.org/wiki/CC0_FAQ](https://wiki.creativecommons.org/wiki/CC0_FAQ)
5. **Open Source Initiative (OSI)** — The MIT License (`MIT`): [https://opensource.org/license/mit](https://opensource.org/license/mit)
6. **Open Source Initiative (OSI)** — Apache License, Version 2.0 (`Apache-2.0`): [https://opensource.org/license/apache-2-0](https://opensource.org/license/apache-2-0)
7. **Open Source Initiative (OSI)** — BSD Zero Clause License (`0BSD`): [https://opensource.org/license/0bsd](https://opensource.org/license/0bsd)
8. **The Unlicense** — Official Dedication Text & FAQ: [https://unlicense.org/](https://unlicense.org/)
9. **Linux Foundation SPDX** — SPDX License List & Identifiers: [https://spdx.org/licenses/](https://spdx.org/licenses/)
10. **Python Enhancement Proposals** — PEP 639: Improving License Clarity with Better Package Metadata: [https://peps.python.org/pep-0639/](https://peps.python.org/pep-0639/)
11. **Fedora Project Legal Documentation** — Allowed & Content-Only Licenses (`CC0-1.0` Policy): [https://docs.fedoraproject.org/en-US/legal/allowed-licenses/](https://docs.fedoraproject.org/en-US/legal/allowed-licenses/)
12. **Free Software Foundation Europe (FSFE)** — REUSE Specification 3.3 & Tool: [https://reuse.software/spec/](https://reuse.software/spec/)
13. **AboutCode** — ScanCode Toolkit (`Apache-2.0`): [https://github.com/aboutcode-org/scancode-toolkit](https://github.com/aboutcode-org/scancode-toolkit)
14. **Federal Ministry of Justice (Germany)** — Act on Copyright and Related Rights (*Urheberrechtsgesetz*, UrhG § 29): [https://www.gesetze-im-internet.de/englisch_urhg/englisch_urhg.html](https://www.gesetze-im-internet.de/englisch_urhg/englisch_urhg.html)

## Changelog

- **Dec 03, 2026:** Completed multi-persona review (Reader, SME, Technical Architect); applied improvements ([Review Report](../../reviews/licensing/dual-asset-licensing-digital-gardens-cc-by-mit-review.md)).
- **Dec 03, 2026:** Initial publication.
