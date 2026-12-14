# Adding Search to Your Static Site: Open Source & Free Libraries

**Date:** July 29, 2026
**Last Updated:** December 14, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/frontend/static-site-search-open-source-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

Static site generators (SSGs) like **Jekyll** (`MIT`), **[Hugo](https://gohugo.io/)** (`Apache-2.0`), **[Eleventy (11ty)](https://www.11ty.dev/)** (`MIT`), and **[Astro](https://astro.build/)** (`MIT`) offer strong performance, predictable deployments, and low operational overhead by pre-rendering HTML pages from plain Markdown and templates. However, because static bundles lack a traditional backend query database, adding fast, relevant search requires shifting indexing into the build pipeline or the browser—a pattern aligned with [Local-First & Zero-Backend Utility Design](../design/local-first-zero-backend-utility-design.md).

Fortunately, the pure open-source ecosystem eliminates the need for closed-source third-party search SaaS APIs or vendor-locked hosted services. Whether your site builds via local scripts, pure Jekyll Liquid templates, or self-hostable open-source CI runners such as **[Forgejo Actions](https://forgejo.org/docs/latest/user/actions/overview/)** (`GPL-3.0-or-later`) and **[Woodpecker CI](https://woodpecker-ci.org/docs/intro)** (`Apache-2.0`), you can ship full-text, fuzzy, or faceted search using permissive OSI-licensed libraries.

## Summary

This guide compares seven pure OSI-licensed open-source search engines for static and Markdown-backed sites—**Pagefind**, **MiniSearch**, **Lunr.js**, **Simple-Jekyll-Search**, **Fuse.js**, **FlexSearch**, and the self-contained **`@orama/orama`** engine (excluding Orama's commercial cloud platform)—and walks through two static-build integration patterns (zero-tooling Liquid template generation and post-build CI indexing), operational failure modes, and architectural exit boundaries.

## Key Points

* **Default Pick for Most Sites:** Use **Pagefind** (`MIT`) after your SSG build to emit content-hashed WebAssembly (WASM) index slices so visitors fetch only tens of kilobytes per query rather than the full archive.
* **Monolithic Payload Cliff:** Unchunked `search.json` feeds or monolithic serialized snapshots degrade mobile load times and main-thread parsing once compressed payloads cross ~500 KB–1 MB (roughly 200–500+ long-form articles).
* **Zero-Tooling vs. CI Pipeline Trade-Off:** Pure Jekyll Liquid `search.json` generation requires zero Node.js or Rust tooling, whereas post-build CI indexing keeps initial page loads lean and scales to thousands of pages.
* **Pure-JS, Fuzzy & Faceted Picks:** Choose **MiniSearch** (`MIT`, ~5.6 KB min+gzip, actively maintained successor to dormant **Lunr.js**) for compact pure-JS full-text search, **Fuse.js** (`Apache-2.0`) for small typo-tolerant metadata palettes, and **Orama** (`Apache-2.0`) or **FlexSearch** (`Apache-2.0`) for typed schemas, facets, and fast prefix matching.

## Top Open-Source Search Libraries

Before diving into individual tools, it helps to group these seven engines into three architectural families:

1. **Chunked post-build WASM** (**Pagefind**), which indexes rendered HTML or custom records during CI and streams only matching index fragments on demand.
2. **Full-text client or serialized inverted indexes** (**MiniSearch**, **Lunr.js**, **FlexSearch**, and **Orama**), which build or load a word-to-document map in JavaScript for fast ranked lookups.
3. **Lightweight fuzzy or linear matchers** (**Simple-Jekyll-Search** and **Fuse.js**), which scan raw JSON records directly without maintaining a full prose inverted index.

### 1. Pagefind (`MIT`)
**Best for:** Most static sites, especially blogs, digital gardens, and multi-hundred- to multi-thousand-page documentation portals.

[Pagefind](https://pagefind.app/docs/) is a static search library written in Rust that runs as a post-processing step after your SSG finishes rendering HTML. It crawls the generated output directory (`_site`, `public`, or `dist`), builds a compact **inverted index** (a word-to-document lookup table, like the index at the back of a textbook, that jumps directly to matching pages instead of scanning every file) split into content-hashed chunks, and serves a WebAssembly (WASM) query engine in the browser. It also applies **stemming** (trimming words down to their root form—such as reducing "indexing" and "indexed" to "index"—to match related variations) across dozens of languages. For client-rendered assets or non-HTML sources, Pagefind exposes a programmatic [Node Indexing API](https://pagefind.app/docs/node-api/) (`createIndex()`, `addCustomRecord()`, `writeFiles()`).

* **Pros:** Near-zero configuration against rendered HTML, very low client bandwidth (only downloads the WASM binary and the specific index chunks matching a query), built-in UI components, and multi-language stemming.
* **Cons:** Requires running the Pagefind CLI or Node API during your build or CI pipeline, and relies on browser WASM execution.

### 2. MiniSearch (`MIT`)
**Best for:** Modern pure-JavaScript static sites (including VitePress-style docs and zero-WASM builds) needing small, actively maintained full-text search.

[MiniSearch](https://lucaong.github.io/minisearch/) is a tiny (~5.6 KB min+gzip), zero-dependency full-text search engine for browsers and Node.js. Designed as a memory-conscious, actively maintained alternative to older pure-JS engines, it supports prefix search, configurable fuzzy matching, field boosting, **BM25/TF-IDF** relevance scoring (statistical ranking formulas that weight a page higher when query terms appear frequently in a concise document while remaining rare across the overall site), and pre-built JSON serialization (`MiniSearch.loadJSON()`).

* **Pros:** Minimal bundle footprint (~5.6 KB min+gzip), active maintenance, clean TypeScript/ESM ergonomics, and strong prefix/fuzzy ergonomics out of the box.
* **Cons:** Unlike Pagefind's chunked delivery, loading a single serialized MiniSearch index still scales linearly with corpus size unless you shard by category or locale.

### 3. Lunr.js (`MIT`, dormant upstream)
**Best for:** Legacy or existing Jekyll/SSG sites already standardized on Lunr indexes without a Node/WASM build step.

Often described as "Solr for the browser," [Lunr.js](https://lunrjs.com/) builds a pure-JavaScript inverted full-text search index with stemming, **stop-word filtering** (discarding ultra-common filler words like "the," "is," and "and" so they do not bloat the index or dilute relevance scores), field boosting, and BM25/TF-IDF scoring. You can build the index in the browser from a Liquid `search.json` feed or [pre-build and serialize it at build time](https://lunrjs.com/guides/index_prebuilding.html) so the browser loads the compiled index via `lunr.Index.load()`. Note that [`olivernn/lunr.js`](https://github.com/olivernn/lunr.js) has been dormant/unmaintained since `v2.3.9` (August 2020), so new projects should generally prefer **MiniSearch** (`MIT`) unless inheriting an existing Lunr integration.

* **Pros:** Zero external servers, pure JavaScript, solid relevance ranking, and mature documentation for Jekyll Liquid templates.
* **Cons:** Dormant upstream maintenance since 2020; unchunked JSON payloads grow monotonically with corpus size, and serialized indexes do not store raw document fields.

### 4. Simple-Jekyll-Search (`MIT`, archived upstream)
**Best for:** Minimal Jekyll blogs needing a drop-in script over a Liquid-generated `search.json` with minimal configuration.

Simple-Jekyll-Search is a lightweight client-side script built specifically around Jekyll's `search.json` convention. You point it at a DOM input element, a results container, and your JSON endpoint, and it renders matching links immediately. Because the original upstream repository ([`christian-fei/Simple-Jekyll-Search`](https://github.com/christian-fei/Simple-Jekyll-Search)) is archived, teams adopting it should vendor or pin a verified copy in their repository rather than relying on unpinned external CDNs or expecting upstream updates.

* **Pros:** Fastest possible setup for plain Jekyll repositories with zero Node.js or Rust tooling.
* **Cons:** Lacks stemming, stop-word tuning, and rich BM25/TF-IDF scoring, inherits the monolithic JSON payload ceiling, and receives no upstream security or feature updates.

### 5. Fuse.js (`Apache-2.0`)
**Best for:** Lightweight fuzzy matching over small datasets, navigation palettes, tag pickers, or metadata catalogs.

[Fuse.js](https://www.fusejs.io/) is a zero-dependency approximate string-matching library built on the **Bitap algorithm** (a bit-parallel string-matching technique that detects approximate character matches and typos without maintaining a full word dictionary). Rather than indexing long prose bodies into a stemmed inverted map, it excels at forgiving typo-tolerant lookups against short structured records (titles, tags, component names, or frontmatter summaries).

* **Pros:** Tiny footprint, zero dependencies, intuitive weighted-key configuration, and strong fuzzy matching.
* **Cons:** Scans candidates sequentially rather than using a compressed inverted index, so latency degrades noticeably on thousands of long-form articles.

### 6. FlexSearch (`Apache-2.0`)
**Best for:** Latency- and memory-sensitive web applications that need fine-grained control over tokenization and index compression.

[FlexSearch](https://github.com/nextapps-de/flexsearch) is a high-performance full-text search library for browsers and Node.js. It separates pre-indexing normalization (`encode` presets such as `"exact"` or `"icase"` for case/accent folding, plus custom encoder functions) from word-splitting granularity (`tokenize` modes: `"strict"`, `"forward"`, `"reverse"`, and `"full"`), keeping memory consumption low while supporting fast prefix matching and partial word queries.

* **Pros:** Extremely fast query throughput, compact memory layout, and flexible document-field indexing.
* **Cons:** Steeper API surface and denser configuration than MiniSearch, Fuse.js, or Pagefind.

### 7. Orama (`Apache-2.0`)
**Best for:** Modern TypeScript/JavaScript builds needing unified full-text, faceted, typo-tolerant, or hybrid vector search across browser and server runtimes.

[Orama](https://docs.orama.com/) (formerly Lyra) is an in-memory, dependency-free search engine written in TypeScript. This guide covers strictly the self-contained `@orama/orama` (`Apache-2.0`) package and its [`@orama/plugin-data-persistence`](https://docs.orama.com/open-source/plugins/plugin-data-persistence/) plugin—not Orama's commercial cloud platform. It runs identically in browsers, Node.js, Deno, and standards-compliant JavaScript worker runtimes, supporting schema-typed documents, faceting, configurable typo tolerance, and built-in vector/hybrid search plugins.

* **Pros:** Rich feature set (facets, typo tolerance, vector search), clean TypeScript ergonomics, and portable async persistence (`persist` / `restore`) between build time and browser runtime.
* **Cons:** Larger conceptual surface when you only need basic static-blog keyword lookup; unsharded snapshot delivery still hits the monolithic payload ceiling on large corpora.

## Architectural Comparison

| Engine | License & Status | Indexing Model | Delivery Footprint | Key Features | Best Fit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Pagefind** | `MIT` (Active) | Post-build HTML crawl or Node Indexing API | Chunked WASM + small per-query index slices | Multi-language stemming, excerpts, drop-in UI, custom records | Blogs, docs sites, and large static archives (100s–10,000s of pages) |
| **MiniSearch** | `MIT` (Active) | Client-side or build-time serialized inverted index | ~5.6 KB runtime + serialized JSON snapshot | Prefix & fuzzy search, field boosts, BM25/TF-IDF, zero deps | Modern pure-JS SSGs (<500 posts unsharded) or sharded VitePress-style sites |
| **Lunr.js** | `MIT` (Dormant since v2.3.9, Aug 2020) | Client-side or build-time serialized inverted index | Monolithic JS/JSON payload | Stemming, stop words, field boosts, pure JS | Legacy Jekyll/SSG sites (<200 posts) already using Lunr |
| **Simple-Jekyll-Search** | `MIT` (Archived upstream) | Client-side linear scan over `search.json` | Monolithic JSON payload + tiny script | Drop-in Jekyll Liquid wiring, custom result templates | Small plain-Jekyll sites prioritizing zero Node/Rust tooling (pin/vendor copy) |
| **Fuse.js** | `Apache-2.0` (Active) | Client-side Bitap approximate matching | Small library + raw JSON records | Weighted keys, typo/fuzzy matching, zero dependencies | Command palettes, glossaries, small metadata/catalog lists |
| **FlexSearch** | `Apache-2.0` (Active) | Compressed contextual/prefix inverted index | Compact serialized index + small runtime | Fast prefix/partial `tokenize` modes, `encode` presets, low RAM | Interactive apps requiring fast prefix search and custom encoders |
| **Orama (`@orama/orama`)** | `Apache-2.0` (Active) | In-memory schema-typed inverted + vector index | Serialized JSON/binary snapshot + TS runtime | Facets, typo tolerance, vector/hybrid search, cross-runtime | Astro/Node pipelines needing faceted filtering or unified client/worker search |

## Markdown-Backed & Static-Build Integration Patterns

When your knowledge base lives in plain Markdown files, your search architecture depends on whether your publishing workflow allows post-build CLI steps or relies strictly on native SSG templating:

```mermaid
flowchart LR
    MD["Markdown & SSG Templates"] --> Path1{"Build Environment"}
    Path1 -->|"Pure Liquid (No Node/Rust)"| L1["Liquid builds search.json"]
    L1 --> B1["Browser fetches full JSON upfront"]
    B1 --> E1["MiniSearch / Lunr.js / Simple-Jekyll-Search"]

    Path1 -->|"Post-Build CI: HTML Crawl"| P1["SSG emits static HTML"]
    P1 --> P2["Pagefind CLI or Node API"]
    P2 --> P3["Browser loads WASM + matching chunks on demand"]

    Path1 -->|"Post-Build CI: Frontmatter"| O1["Node + gray-matter strips Markdown"]
    O1 --> O2["Pre-built Orama / MiniSearch / Fuse snapshot"]
    O2 --> O3["Sharded fetch or Web Worker restore()"]
```

### Approach 1: Pure Liquid Template Generation (No Custom Build Steps)

If you operate a standard **Jekyll** Markdown repository without Node.js or Rust tooling in your build environment, you can emit a JSON search feed directly through Jekyll's **[Liquid](https://jekyllrb.com/docs/liquid/filters/)** template engine (`MIT`) and consume it in the browser with **MiniSearch**, **Lunr.js**, or **Simple-Jekyll-Search**.

Create a `search.json` file at the root of your Jekyll repository, using Liquid's `jsonify` filter directly (without surrounding manual quotes) and excluding unpublished or `noindex` entries so special characters, backslashes, or private drafts cannot corrupt JSON or leak into the bundle:

<!-- {% raw %} -->

```liquid
---
layout: null
---
{% assign searchable_posts = site.posts | where_exp: "p", "p.published != false and p.noindex != true" %}
[
  {% for post in searchable_posts %}
    {
      "id": {{ post.url | relative_url | jsonify }},
      "title": {{ post.title | jsonify }},
      "url": {{ post.url | relative_url | jsonify }},
      "excerpt": {{ post.excerpt | strip_html | strip_newlines | truncatewords: 30 | jsonify }},
      "content": {{ post.content | strip_html | strip_newlines | jsonify }}
    }{% unless forloop.last %},{% endunless %}
  {% endfor %}
]
```

<!-- {% endraw %} -->

On the frontend, fetch the feed relative to your site base path and pass the records into your chosen engine:

* **With MiniSearch (`MIT`):** Index `title` and `content` with `storeFields: ["title", "url", "excerpt"]` and `searchOptions: { boost: { title: 2 }, prefix: true, fuzzy: 0.2 }` for fast, modern pure-JS relevance and prefix matching.
* **With pre-built Lunr.js (`MIT`):** Because a serialized Lunr inverted index stores term mappings rather than raw document fields, pair `lunr.Index.load(serializedIndex)` with a separate lightweight `id -> { title, url, excerpt }` metadata map:

```javascript
const [indexData, metadataById] = await Promise.all([
  fetch("/search-index.json").then((r) => r.json()),
  fetch("/search-meta.json").then((r) => r.json()),
]);

const idx = lunr.Index.load(indexData);

function runSearch(query) {
  return idx.search(query).map((hit) => ({
    score: hit.score,
    ...metadataById[hit.ref],
  }));
}
```

* **With Simple-Jekyll-Search (`MIT`):** Pass your vendored `/search.json` endpoint and HTML template into `SimpleJekyllSearch({ ... })` when you only need minimal substring matching.

> **Payload Math & Memory Warning:** Because `search.json` embeds the full stripped text of every post in one file, payload size scales linearly with your archive. A 500-post blog averaging 1,200 words per post (~6 bytes/word) totals ~3.6 MB of raw text before JSON keys, and an unchunked pre-built inverted index adds ~1.5–2× term-map overhead (~5–7 MB raw JSON). Even when gzip or Brotli shrinks transfer size to ~1.2–1.8 MB over the wire, the browser must still decompress and run `JSON.parse()` over the full structure on the main thread—delaying mobile interaction and inflating RAM usage.

### Approach 2: Post-Build CI Indexing

When running local build scripts or self-hostable open-source CI/CD runners—such as **Forgejo Actions** or **Woodpecker CI**—alongside **Jekyll**, **Hugo**, **Eleventy**, or **Astro**, move indexing into a post-build stage so the browser never downloads raw corpus text upfront.

#### Option A: Pagefind CLI or Node API on Rendered HTML

Run **Pagefind** (`MIT`) immediately after your SSG outputs HTML to disk:

```bash
# Jekyll (outputs to _site)
bundle exec jekyll build && npx pagefind --site _site

# Hugo / Eleventy / Astro (outputs to public or dist)
hugo --minify && npx pagefind --site public
```

Pagefind inspects the generated HTML, honors opt-in/opt-out attributes (`data-pagefind-body`, `data-pagefind-ignore`), and writes a `_site/pagefind/` (or `public/pagefind/`) directory containing chunked WASM assets. Instead of fetching a multi-megabyte `search.json`, a visitor's browser downloads only the tens of kilobytes of index chunks relevant to the terms they actually type.

For custom non-HTML records or CI validation gates, invoke Pagefind's programmatic Node API—noting that `await pagefind.createIndex()` returns an async `{ index, errors }` object whose `errors` array should be checked before publishing:

```javascript
import * as pagefind from "pagefind";

const { index, errors } = await pagefind.createIndex();
if (errors.length > 0) throw new Error(errors.join("\n"));

const { page_count } = await index.addDirectory({ path: "public" });
if (page_count === 0) throw new Error("Pagefind indexed 0 pages—check build output.");

await index.writeFiles({ outputPath: "public/pagefind" });
await pagefind.close();
```

On the client side, you can mount the drop-in **`PagefindUI`** widget or query the modular JS API directly with built-in debouncing (`debouncedSearch`) and lazy excerpt loading (`item.data()`):

```html
<!-- Option 1: Drop-in PagefindUI widget -->
<link href="/pagefind/pagefind-ui.css" rel="stylesheet">
<script src="/pagefind/pagefind-ui.js"></script>
<div id="search"></div>
<script>
  window.addEventListener("DOMContentLoaded", () => {
    new PagefindUI({ element: "#search", showSubResults: true, excerptLength: 30 });
  });
</script>
```

```javascript
// Option 2: Modular Pagefind JS API with built-in 300 ms debounce
const pf = await import("/pagefind/pagefind.js");
const response = await pf.debouncedSearch(query, {}, 300);

if (response !== null) {
  const items = await Promise.all(response.results.slice(0, 10).map((r) => r.data()));
  // Render items safely using textContent / sanitized markup
}
```

#### Option B: Pre-Indexing Markdown Frontmatter with Node.js (`gray-matter`)

If you need structured **Orama** (`Apache-2.0`) facets (categories, tags, dates) or **MiniSearch** / **Fuse.js** metadata search without scraping HTML, parse your Markdown files recursively in a Node.js build script using **gray-matter** (`MIT`). Filter out `draft` and `noindex` entries, strip Markdown syntax before indexing so URLs or fence markers do not pollute term scores, and persist asynchronously with `@orama/plugin-data-persistence`:

```javascript
import fs from "node:fs";
import path from "node:path";
import matter from "gray-matter";
import { create, insert } from "@orama/orama";
import { persist } from "@orama/plugin-data-persistence";

function stripMarkdown(md) {
  return md
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/`[^`]*`/g, " ")
    .replace(/!\[[^\]]*\]\([^)]+\)/g, " ")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/[#>*_~|-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const db = create({
  schema: { title: "string", category: "string", url: "string", body: "string" },
});

const rootDir = "content/posts";
for (const entry of fs.readdirSync(rootDir, { recursive: true })) {
  const file = String(entry);
  if (!file.endsWith(".md")) continue;

  const { data, content } = matter(fs.readFileSync(path.join(rootDir, file), "utf8"));
  if (data.draft === true || data.noindex === true) continue;

  insert(db, {
    title: data.title ?? path.basename(file, ".md"),
    category: data.category ?? "general",
    url: `/posts/${file.replace(/\.md$/, "").replace(/\\/g, "/")}/`,
    body: stripMarkdown(content),
  });
}

const snapshot = await persist(db, "json");
fs.writeFileSync("public/orama-index.json", snapshot);
```

On the browser side, `restore("json", snapshot)` avoids client-side index construction. However, shipping a single `public/orama-index.json` reproduces the same monolithic JSON ceiling as Approach 1 once your corpus grows—avoid that bottleneck by sharding snapshots per category or locale, or executing `restore()` and `search()` inside a dedicated Web Worker.

## Failure Modes & Trade-Offs

1. **Monolithic JSON & Snapshot Growth:**
   * **Symptom:** Delivering an unchunked `search.json` (or unsharded Lunr/MiniSearch/Orama snapshot) inflates transfer sizes past 1 MB compressed and causes noticeable main-thread UI freezes during `JSON.parse()` and index initialization once archives reach ~500+ long articles.
   * **Mitigation:** Switch to **Pagefind** chunked delivery—or shard JSON snapshots by category/locale and move parsing into a Web Worker—before your compressed payload exceeds ~500 KB–1 MB.

2. **Client-Rendered SPA Empty-Shell Indexing Gap:**
   * **Symptom:** Post-build HTML crawlers like `pagefind --site` inspect `.html` files on disk; routes rendered solely into an empty `<div id="app"></div>` (such as client-side OpenAPI viewers) produce near-zero indexed words.
   * **Mitigation:** Pre-render static HTML routes at build time or inject records via Pagefind's Node Indexing API (`addCustomRecord()`), and fail CI whenever `page_count === 0` in Pagefind logs or Node API output.

3. **CDN HTML Minifier Stripping `data-pagefind-*` Attributes:**
   * **Symptom:** Aggressive post-build HTML minifiers or proxy rewriters alter or strip custom attributes or whitespace boundaries, silently dropping `data-pagefind-body`, `data-pagefind-ignore`, or filter metadata.
   * **Mitigation:** Inspect the final post-minified artifact directory and run a CI smoke check verifying expected Pagefind filter counts and non-zero word counts after minification.

4. **Stemming, Tokenization & Non-Latin / CJK Behavior:**
   * **Symptom:** Aggressive stemming and stop-word stripping improve prose recall ("indexing" matches "index") yet break exact lookups on CLI flags, error codes, or hyphenated identifiers; meanwhile, whitespace-only tokenizers fail on Chinese, Japanese, or Korean (CJK) scripts lacking spaces between words.
   * **Mitigation:** Test technical identifiers against your chosen stemmer (using quoted exact phrases or unstemmed custom fields where supported), and use Pagefind's built-in multi-script segmentation or explicit character/n-gram tokenizers in FlexSearch when supporting CJK content.

5. **Content Security Policy (CSP), Web Workers & Self-Hosting:**
   * **Symptom:** Strict CSP headers block Pagefind's WebAssembly instantiation or Blob Web Workers, while third-party script CDNs introduce privacy leaks and offline breakage.
   * **Mitigation:** Configure `script-src 'self' 'wasm-unsafe-eval'` (using the granular [W3C CSP `'wasm-unsafe-eval'`](https://w3c.github.io/webappsec-csp/#directive-script-src) directive rather than broad `'unsafe-eval'`) and `worker-src 'self' blob:` (or pass `{ noWorker: true }` to Pagefind). Self-host all search scripts and WASM chunks alongside your static build—applying the same self-hosting discipline detailed in [Airgapped Production Font Deployment Guide](../frontend/airgapped-production-font-deployment.md)—and include a `<noscript>` link to a static archive/category index page for JavaScript-disabled browsers.

6. **Subpath (`baseurl`) Resolution Drift:**
   * **Symptom:** Hardcoding `/search.json` or `/pagefind/pagefind.js` works at root domains (`https://example.org/`) yet returns HTTP 404 when deployed under a project subpath (`https://example.org/docs/`).
   * **Mitigation:** Generate feed URLs with SSG helpers (<!-- {% raw %} -->`{{ '/search.json' | relative_url }}`<!-- {% endraw %} -->) and pass your subpath explicitly to Pagefind's `basePath` / `bundlePath` configuration.

7. **Deployment Cache-Skew Across Atomic Rebuilds:**
   * **Symptom:** A visitor with an open tab holds a cached `pagefind-entry.json` (or `search.json`) referencing old chunk hashes that were deleted during an atomic CI redeploy, causing mid-session search queries to 404.
   * **Mitigation:** Configure short cache lifetimes on `pagefind-entry.json` and top-level manifests (`Cache-Control: public, max-age=60, must-revalidate`) while serving content-hashed chunk files with long immutable caching (`Cache-Control: public, max-age=31536000, immutable`).

8. **XSS-Safe DOM Rendering of Excerpts & Titles:**
   * **Symptom:** Passing raw user query strings or unsanitized frontmatter into `innerHTML` when building custom result cards opens cross-site scripting (XSS) vectors.
   * **Mitigation:** Render titles, URLs, and metadata strictly via `textContent` and validated URL schemes (`https://`, `http://`, or relative `/`). When rendering highlighted `<mark>` excerpts, rely on Pagefind's escaped excerpt output or sanitize/escape HTML entities before injecting highlight tags in custom engines.

### When NOT to Use Static / Client-Side Search

Static search is the wrong abstraction when your system crosses any of these three hard boundaries:

1. **Authenticated, Multi-Tenant, or Sensitive Records:** Every static index or chunk directory is a public client artifact. Never index private knowledge bases, draft/embargoed posts, or records governed by per-user Access Control Lists (ACLs) into a static bundle, because any visitor can inspect the downloaded chunks.
2. **High-Churn Real-Time Datasets or Ultra-Large Archives (50k–100k+ Pages):** Corpora that mutate continuously or exceed roughly 50,000–100,000+ pages overwhelm CI rebuild budgets and client RAM/bandwidth. Graduate to pure open-source server-side search engines such as **[PostgreSQL Full-Text Search](https://www.postgresql.org/docs/current/textsearch.html)** (`PostgreSQL` License), **[SQLite FTS5](https://www.sqlite.org/fts5.html)** (Public Domain), or **[Apache Solr](https://solr.apache.org/)** (`Apache-2.0`).
3. **Strict CSP / Embedded Environments Disallowing `'wasm-unsafe-eval'`:** Regulated portals or locked-down WebViews whose security policy prohibits `'wasm-unsafe-eval'` cannot execute Pagefind's WASM engine; fall back to sharded pure-JS indexes (**MiniSearch** / **FlexSearch**) or a server-side query endpoint.

## Choosing the Right Tool

* **Default choice for static blogs, digital gardens, and documentation (Jekyll, Hugo, Eleventy, Astro):** Use **Pagefind** (`MIT`) via a local build script or open-source CI step (Forgejo Actions / Woodpecker CI) for chunked WASM delivery with minimal bandwidth.
* **Pure-JS full-text search without WASM or build-time Rust binaries:** Use **MiniSearch** (`MIT`, ~5.6 KB min+gzip) for active maintenance, prefix/fuzzy matching, and BM25-style ranking; keep **Lunr.js** (`MIT`, dormant since 2020) only for legacy sites already standardized on it.
* **Zero-toolchain Jekyll Markdown sites:** Use **Approach 1 (Liquid `search.json`)** paired with **MiniSearch** (`MIT`) or **Lunr.js** (`MIT`) for ranked search, or a pinned/vendored copy of **Simple-Jekyll-Search** (`MIT`) for minimal substring wiring on small archives.
* **Small metadata lists, tag pickers, or command palettes:** Use **Fuse.js** (`Apache-2.0`) for lightweight fuzzy matching with zero dependencies.
* **Faceted filtering, TypeScript pipelines, or hybrid vector search:** Use **Orama** (`@orama/orama`, `Apache-2.0`) pre-indexed from Markdown frontmatter via `gray-matter` (`MIT`), or **FlexSearch** (`Apache-2.0`) when memory footprint and prefix-search speed are the top constraints.

### Socio-Technical & Longevity Guardrails

Avoid designing a search pipeline that locks out non-engineering contributors or couples your content to brittle build dependencies. If authors commit plain Markdown without local Node.js or Rust installed, keep the search indexing automated in CI (or stick to zero-tooling Liquid templates) so writing stays frictionless. Treat every search index as a **replaceable, disposable derived artifact** layered over durable plain-Markdown files—following [The Architecture of the "Disposable" Core](../design/architecture-of-disposable-core.md)—so lockfile rot or template migrations never jeopardize your source knowledge base. Finally, design calm, accessible search controls: wrap inputs in a `<form role="search">` landmark, announce result counts with `aria-live="polite"`, debounce keystrokes, and emit zero search-query telemetry.

### Pre-Ship Validation Checklist

1. **Payload Budget:** Confirm unchunked `search.json` or serialized snapshots stay below ~500 KB–1 MB compressed (or verify Pagefind chunked output).
2. **Non-Zero & Empty-Shell Gate:** Assert `page_count > 0` in CI logs or Pagefind Node API checks and verify client-rendered routes are indexed.
3. **Exact-Token & Subpath Check:** Test CLI flags/error codes against stemmer rules and verify `baseurl` subpath deployments resolve `/search.json` or `/pagefind/` cleanly.
4. **Asset Pinning & Accessibility:** Self-host all JS/WASM assets, vendor a pinned copy if using archived **Simple-Jekyll-Search**, and confirm `role="search"`, `aria-live="polite"`, and `<noscript>` fallbacks work.

---

## Related Articles

- [Design-First Partner API Architecture with OpenAPI](../devops/design-first-partner-api-openapi-architecture.md) — using Pagefind's programmatic Node Indexing API to index client-rendered API docs.
- [File Over App: A Manifesto for Digital Longevity](../philosophy/file-over-app-manifesto.md) — keeping knowledge bases portable in plain Markdown without SaaS lock-in.
- [Deterministic Control Planes for Local-First Knowledge Gardens](../ai/deterministic-control-planes-knowledge-gardens.md) — maintaining structured Markdown knowledge bases with deterministic tooling.

## References

- [Pagefind Official Documentation (`MIT`)](https://pagefind.app/docs/), [Pagefind Node API](https://pagefind.app/docs/node-api/), and [Pagefind/pagefind on GitHub](https://github.com/Pagefind/pagefind)
- [MiniSearch Official Documentation (`MIT`)](https://lucaong.github.io/minisearch/) and [lucaong/minisearch on GitHub](https://github.com/lucaong/minisearch)
- [Lunr.js Documentation (`MIT`)](https://lunrjs.com/), [Pre-building Lunr Indexes](https://lunrjs.com/guides/index_prebuilding.html), and [olivernn/lunr.js on GitHub](https://github.com/olivernn/lunr.js)
- [Simple-Jekyll-Search on GitHub (`MIT`, archived upstream)](https://github.com/christian-fei/Simple-Jekyll-Search)
- [Fuse.js Official Documentation (`Apache-2.0`)](https://www.fusejs.io/) and [krisk/Fuse on GitHub](https://github.com/krisk/Fuse)
- [FlexSearch on GitHub (`Apache-2.0`)](https://github.com/nextapps-de/flexsearch)
- [Orama Documentation (`Apache-2.0`)](https://docs.orama.com/), [Orama Data Persistence Plugin](https://docs.orama.com/open-source/plugins/plugin-data-persistence/), and [oramasearch/orama on GitHub](https://github.com/oramasearch/orama)
- [Jekyll Liquid Filters (`MIT`)](https://jekyllrb.com/docs/liquid/filters/) and [jekyll/jekyll on GitHub](https://github.com/jekyll/jekyll)
- [gray-matter Markdown Front-Matter Parser (`MIT`)](https://github.com/jonschlinkert/gray-matter)
- [Hugo (`Apache-2.0`)](https://gohugo.io/), [Eleventy (`MIT`)](https://www.11ty.dev/), and [Astro (`MIT`)](https://astro.build/)
- [Forgejo Actions Documentation (`GPL-3.0-or-later`)](https://forgejo.org/docs/latest/user/actions/overview/) and [Woodpecker CI Documentation (`Apache-2.0`)](https://woodpecker-ci.org/docs/intro)
- [W3C Content Security Policy Level 3 (`'wasm-unsafe-eval'`)](https://w3c.github.io/webappsec-csp/#directive-script-src)
- [PostgreSQL Full-Text Search (`PostgreSQL`)](https://www.postgresql.org/docs/current/textsearch.html), [SQLite FTS5 (Public Domain)](https://www.sqlite.org/fts5.html), and [Apache Solr (`Apache-2.0`)](https://solr.apache.org/)

## Changelog

- **Dec 14, 2026:** Wrapped Liquid code examples in HTML-comment raw blocks so Jekyll / GitHub Pages builds render them literally without Liquid parsing errors.
- **Dec 14, 2026:** Completed multi-persona review (Reader, SME, Technical Architect); applied improvements ([Review Report](../../reviews/frontend/static-site-search-open-source-review.md)).
- **Dec 14, 2026:** Consolidated Markdown/Jekyll Liquid and post-build CI indexing patterns from archived github-pages-markdown-search.md, enforced Invariant 1 pure open-source scope with Scope & Licensing Note, and added comparison table, failure modes, and primary references.
- **Jul 29, 2026:** Initial publication.
