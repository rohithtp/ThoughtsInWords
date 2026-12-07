# Open-Source Markdown Authoring and Portable Document Publishing Workflows

**Date:** January 11, 2026
**Last Updated:** December 7, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/tools/markdown-editors-for-scribd-upload-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

Writing directly inside a single document-hosting portal or proprietary desktop app couples your long-term knowledge to one vendor's storage format, pricing model, and export quirks. Following the **File Over App** principle, durable publishing separates **plain-text Markdown authoring** from **deterministic compilation** into self-contained archival formats.

By keeping canonical drafts in open Markdown (`.md`) on your own filesystem or a self-hosted collaborative server, and compiling them with pure open-source engines like **Pandoc**, **Typst**, or **WeasyPrint**, you produce portable **PDF/A**, **EPUB 3**, **HTML5**, and **DOCX** artifacts ready for any open archive, institutional repository, or external document portal without vendor lock-in.

## Key Points

* **Decouple Authoring from Distribution:** Store canonical text in versioned Markdown files and treat rendered PDFs, EPUBs, and DOCX exports as reproducible build artifacts.
* **Match the Editor to the Workflow:** Pick a local-first desktop editor (**Zettlr** or **Ghostwriter**) for focused drafting, self-hosted **HedgeDoc** for real-time team editing, or **VSCodium**/**Neovim** for Git-backed pipelines (see the [Pure Open-Source Tooling Matrix](#pure-open-source-tooling-matrix) for full license and trade-off details).
* **Compile Deterministically:** Rely on **Pandoc**, **Typst**, and **WeasyPrint** to enforce consistent typography, embedded fonts, reproducible timestamps (`SOURCE_DATE_EPOCH`), and archival compliance rather than browser "Print to PDF" guesswork.
* **Compile Diagrams Explicitly:** Raw fenced `mermaid` blocks render in browser previews but emit as literal code in deterministic compilers unless converted to vector `SVG`/`PDF` at build time via `pandoc-ext/diagram`, `mermaid-cli`, or browser-free engines like **Graphviz**, **D2**, and **Svgbob**.
* **Guard Against Build & Security Failure Modes:** Pin Markdown dialects, bundle Unicode fonts, validate **PDF/A** (`ISO 19005`) and **EPUB 3** outputs with **veraPDF** and **EPUBCheck**, isolate untrusted inputs against SSRF/Lua/SVG risks, and scrub metadata before upload.
* **Know the Boundaries:** Switch to **Scribus** for precision visual spreads and **LibreOffice Writer** when external stakeholders mandate native DOCX/ODT track-changes.

---

## Decoupled Publishing Architecture

External document portals rarely ingest raw Markdown cleanly, and those that accept `.docx` or `.pdf` uploads often re-encode fonts, strip styles, or lock the rendered output inside platform-specific viewers. Treating Markdown as your **single source of truth** and compilation as a deterministic build step eliminates that coupling:

```mermaid
flowchart LR
    A["1. Authoring (Local or Self-Hosted)"] --> B["2. Canonical Source (Markdown + Assets)"]
    B --> C["3. Deterministic Compiler (Pandoc, Typst, WeasyPrint)"]
    C --> D["4. Portable Artifacts (PDF/A, EPUB 3, HTML5, DOCX)"]
    D --> E["5. Distribution (Open Archives, Git, Any Portal)"]
```

In this pipeline, switching editors or moving from one hosting portal to another requires zero content migration. Your source files remain human-readable plain text, and any recipient or archive receives a self-contained, standards-compliant bundle.

---

## Pure Open-Source Tooling Matrix

Every Markdown publishing workflow splits into two distinct layers: an **authoring editor** where humans write and preview `.md` files, and a **deterministic compiler** that parses the text—often via an Abstract Syntax Tree (AST), a structured tree representation of headings, paragraphs, and links—into print-ready or archival deliverables. All tools below carry OSI-approved open-source licenses with zero paywalled tiers.

### Authoring Editors

| Tool & License | Deployment & Offline | Export & Integration | Diagramming (ASCII / Mermaid) | Best Fit & NFR Trade-offs |
| :--- | :--- | :--- | :--- | :--- |
| **Zettlr** (`GPL-3.0`) | Desktop app (Linux/macOS/Win); 100% offline | Built-in **Pandoc** profiles (`PDF`, `DOCX`, `HTML`, `LaTeX`) | Monospace ASCII + built-in **Mermaid.js** preview in preview mode; Pandoc exports still require a Lua filter via Zettlr's Assets Manager or pre-rendered `SVG`/`PDF` | Academic & citation-heavy (Citation Style Language (`CSL`) / `BibTeX`) writing; higher Electron memory footprint |
| **Ghostwriter** (`GPL-3.0`) | Native Qt/KDE desktop app; 100% offline | Built-in `cmark-gfm` (GitHub-Flavored Markdown, `GFM`, parser); hooks into **Pandoc** and `MultiMarkdown` | Monospace ASCII via `cmark-gfm`; no built-in Mermaid renderer—delegates to Pandoc filters or external SVGs | Fast startup, low RAM, actively maintained under KDE; ideal for distraction-free local drafting |
| **MarkText** (`MIT`) | Desktop Electron app; 100% offline | Exports `HTML` and `PDF` directly | Monospace ASCII + live inline **Mermaid**, Flowchart.js, and Vega-Lite preview (bundled Mermaid may lag newest syntax) | Resumed active maintenance (`v0.24.0` era, multi-folder workspaces, session recovery); clean WYSIWYG-style Markdown |
| **HedgeDoc** (`AGPL-3.0`) | Self-hosted Node.js server; network required to sync | Exports `Markdown`, `HTML`, and Reveal.js slides | Monospace ASCII + live **Mermaid**, **Graphviz**, Flowchart.js, and Vega-Lite preview; exported `.md` needs build-time rendering | Real-time operational collaboration (live concurrent multi-user merging & revision history); requires server ops |
| **VSCodium** (`MIT`) | Desktop IDE (VS Code binary build without telemetry); offline | Task runners, Markdown Preview, **Pandoc**/CLI pipelines | Monospace ASCII + Open VSX extensions for live **Mermaid**/**Graphviz**/**D2** preview and Makefile builds | Heavyweight IDE footprint; ideal for multi-file technical documentation, Git workflows, and prose linters |
| **Neovim** (`Apache-2.0`; inherited Vim code under `Vim` license) | Terminal/GUI native binary; 100% offline | Shell, Makefile, and CLI build integration | Keyboard-driven **ASCII** box-drawing (e.g., `venn.nvim`, `MIT`) + CLI/Makefile diagram builds | Sub-second startup and minimal RAM, steeper modal learning curve; ideal for keyboard-centric writers |
| **StackEdit** (`Apache-2.0`) | Browser SPA (self-hostable static/Node bundle); offline via `IndexedDB` | Exports `Markdown`, `HTML`, and `PDF` | Monospace ASCII + client-side **Mermaid** and UML preview; browser export captures rendered SVGs | Legacy maintenance warning (`v5.14.0`, July 2019; largely unmaintained); client-side storage only—no live multi-user merging |
| **Dillinger** (`MIT`) | Self-hosted Node.js web app; browser-dependent | Exports `HTML`, styled `HTML`, `PDF`, and `Markdown` | Monospace ASCII in GitHub-Flavored Markdown (GFM) `<pre><code>` blocks only; no Mermaid preview | Minimal learning curve for quick browser drafting; limited multi-file project management |

### Deterministic Compilers

| Tool & License | Runtime & Offline | Supported Outputs | Diagram Handling | Best Fit & NFR Trade-offs |
| :--- | :--- | :--- | :--- | :--- |
| **Pandoc** (`GPL-2.0+`) | Local CLI binary / CI container; 100% offline | `Markdown`, `EPUB 3`, `HTML5`, `DOCX`, `LaTeX`, `Typst`, and `PDF` (via external engine) | Emits raw `mermaid`/ASCII literally by default; compiles `{.mermaid}`, `{.dot}`, `{.d2}`, and `{.cetz}` via `--lua-filter=diagram.lua` (`pandoc-ext/diagram`, `MIT`) | Universal AST router across document formats; PDF generation delegates to **Typst**, **WeasyPrint**, or `LaTeX` |
| **Typst** (`Apache-2.0`) | Single ~30 MB static Rust binary; 100% offline | Direct compilation to `PDF` (`PDF/A-2b`, `PDF/A-3b`, `PDF/UA-1`) | Preserves ASCII in raw monospace blocks; native browser-free vector packages (**CeTZ** `Apache-2.0`, **Fletcher** `MIT`) and embedded SVGs | Millisecond incremental compiles vs. multi-GB TeX Live; younger ecosystem than LaTeX |
| **WeasyPrint** (`BSD-3-Clause`) | Python CLI/library; 100% offline | `HTML5` + CSS Paged Media (`@page`) to `PDF` / `PDF/A` | Executes no JavaScript (ignores Mermaid JS); requires pre-rendered `SVG`/`PNG` assets in HTML5 | Ideal when your team already maintains CSS print rules; slower than Typst on 300+ page books |

---

## Authoring Environments: Choosing the Right Front-End

Use the decision path below to pair your writing context with a sustainable open-source stack:

```mermaid
flowchart TD
    Start["Choose Markdown Workflow"] --> Q1{"Need live multi-user editing?"}
    Q1 -->|"Yes"| HD["HedgeDoc (AGPL-3.0) → Export .md to Git + Pandoc"]
    Q1 -->|"No"| Q2{"Need bespoke magazine layout or legal DOCX track-changes?"}
    Q2 -->|"Magazine / Print Grid"| SC["Scribus (GPL-2.0+)"]
    Q2 -->|"Legal Track-Changes"| LO["LibreOffice Writer (MPL-2.0)"]
    Q2 -->|"No (Plain-Text Pipeline)"| Q3{"Primary Writing Style?"}
    Q3 -->|"Academic / CSL Citations"| ZT["Zettlr (GPL-3.0) + Pandoc + Typst"]
    Q3 -->|"Distraction-Free Prose"| GW["Ghostwriter (GPL-3.0) or MarkText (MIT)"]
    Q3 -->|"Git / CI Docs-as-Code"| VC["VSCodium (MIT) or Neovim (Apache-2.0) + Makefile"]
```

### Recommended Starter Stacks by Persona

| Writer Persona | Authoring Front-End | Build & Archive Stack |
| :--- | :--- | :--- |
| **Solo Academic / Researcher** | **Zettlr** (`GPL-3.0`) with `CSL` / `BibTeX` references | **Pandoc** + **Typst** (`PDF/A-2b`) + **veraPDF** |
| **Collaborative Drafting Team** | Self-hosted **HedgeDoc** (`AGPL-3.0`) for live pads, committed to Git | **Pandoc** + **Typst** or **WeasyPrint** in CI |
| **Docs-as-Code Engineer** | **VSCodium** (`MIT`) or **Neovim** (`Apache-2.0` / `Vim`) | `Makefile` + **Pandoc** + **D2**/**Graphviz** + **EPUBCheck** |
| **Minimalist Essayist** | **Ghostwriter** (`GPL-3.0`) or **MarkText** (`MIT`) | **Pandoc** `--from=markdown+smart` -> `HTML5` / `EPUB 3` |

### Focused Desktop and Academic Writing

When drafting single or multi-chapter documents offline, native and local-first editors keep latency near zero and store every keystroke in standard `.md` files:

* **Zettlr (`GPL-3.0`):** Built for researchers and technical authors, Zettlr integrates **CSL** (Citation Style Language, an open XML standard for formatting bibliographies) and `BibTeX` autocomplete, Zettelkasten cross-links, built-in Mermaid preview, and configurable **Pandoc** export profiles. To export Mermaid diagrams cleanly, register a Lua filter inside Zettlr's **Assets Manager** (`Lua Filters` tab).
* **Ghostwriter (`GPL-3.0`):** Part of the KDE project, Ghostwriter pairs a lightweight native Qt interface with live HTML preview, focus modes, and clean command hooks to Pandoc for exporting final deliverables.
* **MarkText (`MIT`):** Renders headings, tables, and math inline as you type, bridging the gap for authors transitioning from word processors. Following an earlier hiatus, upstream development has resumed (`v0.24.0` era, adding multi-folder workspaces and stronger session recovery).

### Real-Time Collaboration vs. Browser-Local Editing

Browser-based Markdown tools fall into two fundamentally different architectures—do not confuse them when planning team workflows:

* **HedgeDoc (`AGPL-3.0`) for Real-Time Collaboration:** Self-hosted on your own server or container stack, HedgeDoc supports genuine **simultaneous multi-user editing** (operational collaboration that merges concurrent keystrokes without overwriting peers), cursor presence, per-note permissions, and persistent revision history before exporting `.md` source into Git or Pandoc.
* **StackEdit (`Apache-2.0`) and Dillinger (`MIT`) for Client-Side/Self-Hosted Editing:** StackEdit stores drafts in browser-local **IndexedDB** (an in-browser structured storage API subject to **browser storage eviction**—automatic OS/browser cleanup when disk space is tight unless synced or exported). **Dillinger** offers a lightweight self-hostable split-pane previewer for quick single-document drafting and HTML/PDF export.

> [!WARNING]
> **StackEdit Sync & Maintenance Trap:** StackEdit (`benweet/stackedit`) is **not** a real-time multi-user collaborative editor—concurrent edits across users risk cloud-sync conflicts rather than live operational merging. Moreover, its last tagged release (`v5.14.0`, July 2019) is largely unmaintained for self-hosting; choose **HedgeDoc** for team pads or a local editor for durable solo work.

### Developer and Pipeline-Native Editors

For documentation treated as code—versioned in Git, validated in CI, and compiled into multiple output formats—**VSCodium** (`MIT`, the telemetry-free binary distribution of VS Code) and **Neovim** (`Apache-2.0`, with inherited Vim code under the `Vim` license) excel. Both support Language Server Protocol (LSP) diagnostics, prose linting, integrated terminals, and one-keystroke Makefile or shell compilation.

---

## Deterministic Compilation: Turning Plain Text into Portable Artifacts

Raw Markdown is an authoring format, not a finished publication format. Different viewers interpret tables, math, footnotes, and relative images inconsistently. Passing your `.md` source through a deterministic compiler ensures every reader and portal sees identical layout and typography:

1. **Pandoc (`GPL-2.0+`) as the Universal AST Router:** Pandoc parses Markdown into a typed AST and writes standards-compliant **EPUB 3**, **HTML5**, **DOCX**, or intermediate **Typst**/**HTML** for PDF rendering. It also migrates legacy files in reverse (`pandoc legacy.docx -t gfm+footnotes -o draft.md`) without uploading private drafts to third-party web converters.
2. **Typst (`Apache-2.0`) for Fast Archival PDFs:** Installed as a single ~30 MB binary, Typst replaces sprawling multi-gigabyte TeX installations for most technical reports, whitepapers, and manuals. Paired with Pandoc (`--pdf-engine=typst`) or run standalone, it compiles complex documents in milliseconds and supports `PDF/A-2b` (self-contained visual archiving with transparency support), `PDF/A-3b` (which additionally embeds source `.md`/`.bib` attachments inside the PDF), and accessible `PDF/UA-1` (`--pdf-standard=ua-1`) natively.
3. **WeasyPrint (`BSD-3-Clause`) for CSS Paged Media:** When an organization already maintains web stylesheets, Pandoc can emit semantic HTML5 and hand it to WeasyPrint (`--pdf-engine=weasyprint`), leveraging `@page` rules, running headers, page counters, and CSS Grid/Flexbox for predictable print pagination.

### Runnable Multi-Format & Archival Commands

```bash
# Pin reproducible build timestamps & PDF trailer IDs across Pandoc, Typst, and WeasyPrint
export SOURCE_DATE_EPOCH=1710000000

# 1. Pandoc + Typst (pass Typst PDF/A flags via --pdf-engine-opt, and verify fonts with `typst fonts`)
pandoc report.md \
  --from=markdown+smart \
  --resource-path=.:./assets \
  --pdf-engine=typst \
  --pdf-engine-opt=--pdf-standard=a-2b \
  -V mainfont="Liberation Serif" \
  -V codefont="DejaVu Sans Mono" \
  -o dist/report-pdfa.pdf

# 2. Pandoc -> EPUB 3 (or standalone Typst / WeasyPrint archival builds)
pandoc report.md --from=markdown+smart --resource-path=.:./assets --toc -o dist/report.epub
typst compile --pdf-standard=a-2b report.typ dist/report-standalone.pdf
weasyprint --pdf-variant=pdf/a-2b report.html dist/report-weasy.pdf
```

### Reproducible Build Pinning in CI

To guarantee byte-for-byte identical outputs months or years later:

* **Pin Timestamps:** Export `SOURCE_DATE_EPOCH` (per the Reproducible Builds standard) so Pandoc, Typst, and WeasyPrint's underlying font subsetters stamp deterministic creation dates and PDF IDs.
* **Pin Toolchain & Fonts in Containers:** Lock exact **Pandoc**, **Typst**, **WeasyPrint**, Lua filter, and open-licensed font versions inside an OCI container image. Host OS font updates can subtly change glyph metrics and cause unexpected page wraps.
* **Guard Against Preview vs. CI Skew:** Browser-based editors bundle older **Mermaid** versions that may parse diagrams slightly differently than CI `mmdc` or self-hosted **Kroki** containers—pin your CI diagram container tag and fail PRs on render errors.

---

## Diagramming in Plain-Text Pipelines: ASCII Charts & Mermaid

Technical documents rely on flowcharts, sequence diagrams, and box-and-arrow architectures. Treating diagrams as plain text keeps them diffable in Git alongside prose—but editor preview support and deterministic compiler behavior differ sharply.

### Raw ASCII Charts & Svgbob Vectorization

Plain fenced ` ```text ` ASCII blocks require zero build dependencies, stay readable in terminals and raw diffs, and render reliably across Markdown viewers. To prevent soft-wrapping on fixed-width PDF or EPUB pages, cap ASCII art at `<= 72` columns and bundle a Unicode-complete monospace font (such as `DejaVu Sans Mono` or `Liberation Mono`) covering box-drawing glyphs (`─`, `│`, `┌`, `└`):

```text
+-------------------+      Markdown       +-----------------------+
| Authoring Editor  | ------------------> | Deterministic Engine  |
| (Zettlr / Neovim) |                     | (Pandoc + Typst/CSS)  |
+-------------------+                     +-----------------------+
```

When an ASCII sketch needs crisp vector scaling, run **Svgbob** (`Apache-2.0`) during your build step to transform plain-text box art directly into a standalone `SVG` file.

### Compiling Mermaid & Diagram-as-Code Deterministically

Browser-backed editors such as **Zettlr** (in preview mode), **HedgeDoc**, **MarkText**, and **StackEdit** evaluate Mermaid blocks using client-side JavaScript. By contrast, deterministic compilers—**Pandoc**, **Typst**, and **WeasyPrint**—do not execute browser JavaScript and emit raw ` ```mermaid ` fences as literal code blocks unless you pre-render or filter them at build time:

```bash
# 1. Pre-compile an ASCII diagram into vector SVG via Svgbob (Apache-2.0)
svgbob diagrams/architecture.txt -o assets/architecture.svg

# 2. Pre-render Mermaid to SVG (with htmlLabels disabled) or direct PDF
#    mermaid-config.json: {"flowchart": {"htmlLabels": false}}
mmdc -i diagrams/flow.mmd -o assets/flow.svg -c mermaid-config.json

# 3. Or compile {.mermaid}, {.dot}, and {.d2} fenced blocks inline with pandoc-ext/diagram
#    Note: Pandoc's default.typst template uses `codefont` (not `monofont`); run `typst fonts` to verify names.
pandoc report.md \
  --from=markdown+smart \
  --lua-filter=diagram.lua \
  --resource-path=.:./assets \
  --pdf-engine=typst \
  -V mainfont="Liberation Serif" \
  -V codefont="DejaVu Sans Mono" \
  -o dist/report.pdf
```

> [!IMPORTANT]
> **Mermaid `<foreignObject>` & `diagram.lua` Caveat:** Mermaid defaults to wrapping node labels in HTML `<foreignObject>` elements (`"htmlLabels": true`), which **Typst**, **WeasyPrint**, and strict `PDF/A` viewers drop or render blank—always set `"htmlLabels": false` in `mermaid-config.json` or render directly via `mmdc -e pdf`. Note also that `pandoc-ext/diagram` invokes `mmdc` under the hood for `{.mermaid}` blocks, so CI pipelines using `diagram.lua` still require headless Chromium (~300+ MB) unless you pass a Mermaid config or switch to browser-free diagram engines.

### Browser-Free & Centralized Alternatives

Because `mermaid-cli` (`mmdc`, `MIT`) spins up headless Chromium to evaluate Mermaid's DOM layout engine, it inflates minimal or air-gapped CI containers. When you want zero-browser deterministic diagram builds, prefer pure open-source native engines—**Graphviz** (`EPL-2.0`), **D2** (`MPL-2.0`, using its open-source **Dagre** or **ELK** layout engines), or native **Typst** vector packages (**CeTZ** `Apache-2.0`, **Fletcher** `MIT`)—or deploy a self-hosted **Kroki** (`MIT`) container for centralized rendering without Chromium on every workstation.

---

## Failure Modes, Edge Cases & Blast Radius

Automated Markdown publishing fails silently in predictable ways when drafts move from a local preview pane to headless builds, untrusted inputs, or public portals:

| Failure Mode | Root Cause & Blast Radius | Mitigation |
| :--- | :--- | :--- |
| **Markdown Flavor Drift** | Previewing in **GitHub-Flavored Markdown (GFM)** while compiling with Pandoc Markdown breaks pipe tables, task lists, or `$...$` math; notably, `--from=gfm` in Pandoc omits Pandoc-style `[^1]` footnotes unless explicitly enabled. | Pin the input dialect explicitly (e.g., `--from=gfm+footnotes` or `--from=markdown+pipe_tables+footnotes`) in a project `Makefile`. |
| **Missing Font & Unicode Drops** | Headless CI containers lack desktop fonts; rare Unicode glyphs or non-Latin scripts render as blank "tofu" boxes (`□`), and case-mismatched font names fall back silently. | Bundle open-licensed fonts (`Noto`, `Liberation`, `Inter`), confirm exact family strings via `typst fonts`, and inspect embedded fonts with `pdffonts`. |
| **PDF/A (`ISO 19005`) Rejection** | Institutional archives reject non-conforming PDFs with unembedded fonts, uncalibrated RGB profiles, or disallowed features: `PDF/A-1b` forbids transparency entirely, whereas `PDF/A-2b` permits transparency and `PDF/A-3b` adds embedded source attachments (`.md`/`.bib`). | Pass `--pdf-standard=a-2b` (`typst compile`) or `--pdf-variant=pdf/a-2b` (`weasyprint`) directly—or via Pandoc `--pdf-engine-opt` / two-step builds—and verify conformance with **veraPDF** (`GPL-3.0+` / `MPL-2.0+`). |
| **Broken Relative Paths & Low DPI** | Running a compiler from another working directory drops `./images/diagram.png` assets; `72–96 DPI` browser screenshots blur in print. | Pass `--resource-path=.:./assets`, prefer vector `SVG`/`PDF` diagrams, and export raster screenshots at `300+ DPI`. |
| **Metadata & EXIF Leakage** | Generated PDFs/DOCX files retain build paths or usernames; source images can leak **Exchangeable Image File Format (EXIF)** camera serials and GPS coordinates. | Scrub source media with `mat2` (`LGPL-3.0+`) or `ExifTool` (`GPL-1.0+`) and explicitly set sanitized `author`/`title` metadata at compile time. |
| **Unrendered Fenced Diagrams (`mermaid` Literal Leak)** | Previewing in **HedgeDoc**, **StackEdit**, or a self-hosted Git forge web UI (e.g., **Forgejo**) / GFM viewer while compiling with raw **Pandoc**, **WeasyPrint**, or **Typst** emits literal Mermaid source text into PDF/EPUB output. | Pre-render or filter fenced blocks at build time via `pandoc-ext/diagram`, `mmdc`, or browser-free engines (`dot`, `d2`, `cetz`). |
| **Mermaid Label Loss & Chromium CI Bloat** | Default Mermaid SVGs embed HTML `<foreignObject>` nodes that **Typst**, **WeasyPrint**, and `PDF/A` viewers drop as blank boxes; `mmdc` (directly or via `diagram.lua`) also pulls headless Chromium, which can fail in restricted CI sandboxes. | Enforce the `htmlLabels: false` config (or `mmdc -e pdf`) documented above, or standardize on browser-free **Graphviz**, **D2** (Dagre/ELK), or **Typst CeTZ**/**Fletcher**. |
| **ASCII Wrapping & Glyph Drift** | Wide ASCII charts soft-wrap on fixed PDF/EPUB pages, and incomplete monospace fonts break box-drawing borders (`─`, `│`, `┌`). | Keep raw ASCII within the `72`-column cap with an embedded Unicode monospace font (`codefont` in Pandoc Typst), or vectorize via **Svgbob**. |
| **Untrusted Input & Build-Time Security Blast Radius** | Compiling third-party Markdown/HTML risks arbitrary file reads or execution via Pandoc Lua filters and `+raw_html`; **WeasyPrint** or **Kroki** network fetches enable Server-Side Request Forgery (SSRF) against CI/internal metadata endpoints; unsanitized SVGs in `HTML5`/`EPUB 3` can carry `<script>` or `on*` XSS payloads. | Run untrusted **Pandoc** builds with `--sandbox` inside network-isolated containers; override WeasyPrint's `url_fetcher` to block `http://`/`https://` and redirects; firewall **Kroki** egress; and strip `<script>`/`<foreignObject>`/`on*` handlers from untrusted SVGs before packaging. |

---

## When NOT to Use a Markdown Pipeline

Plain-text authoring and automated compilation optimize for semantic structure, version control, and repeatability—not bespoke visual design or tracked legal negotiation. Use specialized pure open-source tools instead when your work hits these boundaries:

* **Use Scribus (`GPL-2.0+`) for Precision Page Layout:** Multi-column magazine spreads, asymmetric editorial grids, CMYK spot-color separation, and print-shop bleed/crop marks belong in desktop publishing software, not Markdown.
* **Use LibreOffice Writer (`MPL-2.0`) for Legal Redlining:** Contracts, grant submissions, and regulatory filings requiring inline `.docx`/`.odt` track-changes, margin comment threads, and strict institutional templates are far smoother in LibreOffice Writer than forcing reviewers through plain-text diffs.
* **Publish Semantic HTML5 Directly for Screen-First Reading:** If readers consume your work primarily on phones and laptops, fixed-page PDFs force awkward pinch-zooming; emit responsive HTML5 or EPUB 3 as the primary artifact and keep PDF as a secondary print option.

---

## Engineer's Philosophy: Collaborator & Portal Reality Check

Treating Markdown pipelines as a universal silver bullet ignores real socio-technical friction and organizational power dynamics:

* **Power Asymmetry & Invisible Reconciliation Labor:** When external clients, legal counsel, grant reviewers, or senior editors mandate `.docx` redlines, the author rarely holds leverage to dictate Git workflows. Demanding plain-text diffs creates immediate rejection; instead, use **HedgeDoc** (`AGPL-3.0`) for willing teams or export a clean `.docx` via Pandoc at review milestones—while recognizing that **reconciling external Word track-changes back into canonical Markdown is deliberate manual labor**, not a magical two-way sync.
* **Lossy DOCX Round-Trips:** Converting `Markdown -> DOCX` for review and `DOCX -> Markdown` afterward is inherently lossy: complex merged tables, custom paragraph styles, and margin comment threads rarely survive intact. Designate **one** canonical phase at a time and apply accepted feedback manually into the canonical `.md` file.
* **Calm Agency Over Hurried Portal Scrambles:** Keeping a local-first, distraction-free draft alongside automated pre-publish verification gives you calm agency when facing arbitrary portal deadlines. Instead of scrambling inside a buggy browser editor minutes before submission, you iterate quietly offline and hand the portal a verified, self-contained artifact.
* **Portal Ingestion Quirks:** Document portals frequently re-rasterize embedded vector graphics, strip internal anchor links, or substitute fonts if subsetting is incomplete. Always download and visually inspect the live portal preview after uploading rather than assuming a clean local build guarantees a clean hosted rendering.
* **Toolchain Footprint & Drift:** Traditional LaTeX setups can consume several gigabytes and break across OS package updates. Standardizing on single-binary **Typst**, `SOURCE_DATE_EPOCH`, and pinned container images keeps build behavior reproducible years later.

---

## Pre-Publish Verification Checklist

Before distributing a compiled artifact to an open archive or external document portal, verify every item:

* [ ] **Canonical Source & Pins Committed:** Are `.md` sources, `.bib` files, assets, `SOURCE_DATE_EPOCH`, and pinned compiler/font manifests saved together under version control?
* [ ] **Dialect Pinned:** Does your build command explicitly declare `--from=<dialect>` (e.g., `--from=gfm+footnotes`) so tables, footnotes, and math render identically across machines?
* [ ] **Relative Paths & Resolution Checked:** Do all images resolve via `--resource-path` without warnings, with diagrams in vector (`SVG`/`PDF`) or `>= 300 DPI` raster?
* [ ] **Diagrams Compiled & Readable:** Are fenced diagram blocks pre-rendered or filtered into vector `SVG`/`PDF` without `<foreignObject>` blank labels, and do raw ASCII blocks fit within `72` columns using embedded Unicode monospace fonts (or `svgbob`)?
* [ ] **Fonts & Standards Validated:** Are all fonts embedded (`pdffonts`), and did the compiled bundle pass **veraPDF** (`ISO 19005` `PDF/A-2b`/`PDF/A-3b`, or `PDF/UA-1` accessibility checks) or **EPUBCheck** (`W3C EPUB 3`)?
* [ ] **Build Sandbox & Asset Hygiene Enforced:** If processing external contributions or untrusted assets, did builds run with Pandoc `--sandbox`, WeasyPrint/Kroki outbound network blocking, and SVG script/handler sanitization?
* [ ] **Metadata & EXIF Scrubbed:** Have local filesystem paths, sensitive EXIF/GPS tags (`mat2` / `ExifTool`), and stray draft comments been stripped from images and document headers?
* [ ] **Portal Smoke Test Passed:** After uploading to the target portal or archive, did you inspect the live rendered pages for broken links, font substitution, or clipped margins?

---

## Related Articles

* [File Over App: A Manifesto for Digital Longevity](../philosophy/file-over-app-manifesto.md) — details the core ownership principles behind keeping canonical drafts in durable plain-text files rather than application silos.
* [Airgapped Production Font Deployment Guide: Auditing, Migrating, and Isolating Google Fonts in React](../frontend/airgapped-production-font-deployment.md) — covers deterministic local font bundling and eliminating external CDN dependencies in isolated build pipelines.
* [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](../design/local-first-zero-backend-utility-design.md) — examines IndexedDB persistence, Service Workers, and eviction trade-offs relevant to browser-native editors.
* [Varying Goals and Actualities in Design: The Gap Between Intent and Delivery](../design/varying-goals-and-actualities-in-design.md) — explores the socio-technical gap between idealized architectural intent and messy collaborative delivery.

## References

* CommonMark Specification (v0.31.2) — [spec.commonmark.org](https://spec.commonmark.org/)
* Pandoc User's Guide (`GPL-2.0+`) — [pandoc.org/MANUAL.html](https://pandoc.org/MANUAL.html)
* Typst Documentation & PDF/A Export Reference (`Apache-2.0`) — [typst.app/docs](https://typst.app/docs/)
* WeasyPrint Documentation (`BSD-3-Clause`) — [doc.courtbouillon.org/weasyprint](https://doc.courtbouillon.org/weasyprint/stable/)
* Zettlr Documentation (`GPL-3.0`) — [docs.zettlr.com](https://docs.zettlr.com/)
* HedgeDoc Documentation (`AGPL-3.0`) — [docs.hedgedoc.org](https://docs.hedgedoc.org/)
* KDE Ghostwriter (`GPL-3.0`) — [ghostwriter.kde.org](https://ghostwriter.kde.org/)
* MarkText Repository (`MIT`) — [github.com/marktext/marktext](https://github.com/marktext/marktext)
* VSCodium (`MIT`) — [vscodium.com](https://vscodium.com/)
* Neovim (`Apache-2.0` / `Vim`) — [neovim.io](https://neovim.io/)
* StackEdit Repository (`Apache-2.0`) — [github.com/benweet/stackedit](https://github.com/benweet/stackedit)
* Dillinger Repository (`MIT`) — [github.com/joemccann/dillinger](https://github.com/joemccann/dillinger)
* Scribus Desktop Publishing (`GPL-2.0+`) — [scribus.net](https://www.scribus.net/)
* LibreOffice Writer (`MPL-2.0`) — [libreoffice.org](https://www.libreoffice.org/)
* ISO 19005 (PDF/A Archival Standard) Overview — [pdfa.org/resource/iso-19005-pdfa](https://pdfa.org/resource/iso-19005-pdfa/)
* veraPDF Conformance Checker (`GPL-3.0+` / `MPL-2.0+`) — [verapdf.org](https://verapdf.org/)
* W3C EPUB 3.3 Specification — [w3.org/TR/epub-33](https://www.w3.org/TR/epub-33/)
* W3C EPUBCheck Validator (`BSD-3-Clause`) — [github.com/w3c/epubcheck](https://github.com/w3c/epubcheck)
* Reproducible Builds (`SOURCE_DATE_EPOCH`) — [reproducible-builds.org](https://reproducible-builds.org/)
* Mermaid CLI (`MIT`) — [github.com/mermaid-js/mermaid-cli](https://github.com/mermaid-js/mermaid-cli)
* Pandoc Diagram Lua Filter (`MIT`) — [github.com/pandoc-ext/diagram](https://github.com/pandoc-ext/diagram)
* Svgbob (`Apache-2.0`) — [github.com/ivanceras/svgbob](https://github.com/ivanceras/svgbob)
* Graphviz (`EPL-2.0`) — [graphviz.org](https://graphviz.org/)
* D2 Diagram Scripting Language (`MPL-2.0`) — [github.com/d2lang/d2](https://github.com/d2lang/d2)
* Typst CeTZ Vector Package (`Apache-2.0`) — [github.com/cetz-package/cetz](https://github.com/cetz-package/cetz)
* Typst Fletcher Diagram Package (`MIT`) — [github.com/Jollywatt/typst-fletcher](https://github.com/Jollywatt/typst-fletcher)
* Kroki Self-Hosted Diagram Server (`MIT`) — [kroki.io](https://kroki.io/)
* mat2 Metadata Anonymisation Toolkit (`LGPL-3.0+`) — [github.com/jvoisin/mat2](https://github.com/jvoisin/mat2)
* ExifTool (`GPL-1.0+`) — [exiftool.org](https://exiftool.org/)

## Changelog

- **Dec 07, 2026:** Completed multi-persona review (Reader, SME, Technical Architect); applied improvements ([Review Report](../../reviews/tools/markdown-editors-for-scribd-upload-review.md)).
- **Dec 07, 2026:** Added pure open-source diagramming coverage across the editor/compiler matrix, ASCII (`Svgbob`) and Mermaid (`pandoc-ext/diagram`, `mmdc`, `Graphviz`, `D2`, `Kroki`) compilation workflows, diagram failure modes, checklist item, and references.
- **Dec 06, 2026:** Completed multi-persona review (Reader, SME, Technical Architect); applied Invariant 1 pure-OSS remediation, evergreen decoupling from single-platform lock-in, and deterministic compilation pipeline expansion ([Review Report](../../reviews/tools/markdown-editors-for-scribd-upload-review.md)).
- **Jan 11, 2026:** Initial publication.
