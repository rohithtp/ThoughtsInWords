# File Over App: A Manifesto for Digital Longevity

**Date:** February 04, 2026
**Last Updated:** December 13, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/philosophy/file-over-app-manifesto-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

In an era where software comes and goes, subscriptions rise, and platforms sunset without warning, the **File Over App** philosophy has emerged as a foundational stance for digital data ownership. Popularized by Steph Ango in his 2023 [*File Over App*](https://stephango.com/file-over-app) essay while leading Obsidian—note that while the essay champions open plain-text files, Obsidian itself is proprietary closed-source software and falls outside this guide's pure open-source tooling scope—the philosophy builds on broader "tools for thought" and **local-first** software traditions articulated by Kleppmann et al. in Ink & Switch's [*Local-First Software*](https://www.inkandswitch.com/local-first/) (2019).

Its core premise separates **open file formats** from **ephemeral software interfaces**: applications are temporary lenses, whereas the files they produce—stored in human-readable plain-text standards such as Markdown (`.md`), JSON (`.json`), or UTF-8 text (`.txt`)—are enduring artifacts that should remain legible and portable for decades.

## Key Points

* **Why "App-First" Fails:** Cloud-first and database-coupled apps trap user knowledge behind proprietary schemas, rising pricing tiers, and platform shutdown risk.
* **The File-Over-App Inversion:** Software treats local files on your filesystem as the canonical **source of truth**, while editors, search indexers, and publishers act as interchangeable views over the same directory.
* **The 50-Year Format Rule:** True longevity requires open, publicly documented specifications (`RFC 7763`, CommonMark, `RFC 3629` UTF-8, `RFC 8259` JSON), normalized encodings, and active media migration—not blind faith in file extensions alone.
* **Practical Operational Discipline:** Sustainable file primacy pairs two-way peer-to-peer sync with immutable off-device backups, uses disposable derived indexes for fast search at scale, and recognizes strict boundaries where ACID databases or CRDTs are the better abstraction.

---

## The Problem with "App First"

Most modern productivity software stores your writing inside opaque binary databases or remote cloud silos. When you adopt a typical hosted note-taking service or all-in-one workspace, your knowledge exists only on the vendor's terms:

* **Vendor Lock-in:** Migrating out often relies on lossy, incomplete export wizards that strip structure, internal links, or attachment metadata.
* **Platform Obsolescence:** If the vendor pivots, raises prices, or shuts down, your archive becomes unreadable or disappears entirely.
* **Tool Coupling:** You cannot inspect your own notes with standard POSIX utilities (`cat`, `grep`, `ripgrep`) or version them cleanly; you are forced to open *their* client to read *your* words.

---

## The "File Over App" Philosophy

The core tenet is straightforward: **Software should treat standard files on your filesystem as the primary source of truth, not a hidden internal database.**

When an ecosystem adopts this model:

1. **Files Are Universal:** Data lives in open, human-readable specifications—such as CommonMark Markdown (`.md`), structured JSON (`.json`), or plain UTF-8 text (`.txt`)—that any parser or human reader can interpret without reverse engineering.
2. **You Own the Canonical Copy:** Files reside on *your* storage first, independent of any SaaS account, subscription status, or server uptime.
3. **Interchangeable Tooling:** You can edit the exact same directory in **Zettlr** (`GPL-3.0`), **Logseq** (`AGPL-3.0`), **Ghostwriter** (`GPL-3.0`), **GNU Emacs / Org-mode** (`GPL-3.0`), **VSCodium** (`MIT`), **Neovim** (`Apache-2.0` / Vim license), **GNU nano** (`GPL-3.0`), or inspect it directly with POSIX CLI tools like `cat` and **ripgrep** (`MIT`). If one editor stops fitting your workflow, you swap the tool in seconds without migrating a single byte.

```mermaid
flowchart LR
    subgraph AppFirst["App-First Silo"]
        AFUser["User"] --> AFApp["Single Proprietary App"]
        AFApp --> AFDB["Opaque Cloud or Binary DB"]
        AFDB -.->|"Lossy Export Only"| AFTrap["High Switching Cost"]
    end

    subgraph FileOverApp["File-Over-App Local Directory"]
        Dir["Canonical Folder (.md, .json, assets/)"]
        Z["Zettlr / Logseq (Writing and Graph)"] --> Dir
        N["Neovim / VSCodium (Code and Diffs)"] --> Dir
        P["Pandoc / Typst (Deterministic Publishing)"] --> Dir
        R["ripgrep / SQLite FTS5 (Derived Search)"] --> Dir
    end
```

### App-First vs. File-Over-App at a Glance

| Dimension | App-First Architecture | File-Over-App Architecture |
| :--- | :--- | :--- |
| **Storage Format** | Opaque binary blobs or vendor-defined cloud schemas | Open documented standards (`.md`, `.json`, `.txt`, relative assets) |
| **Source of Truth** | Remote service or hidden internal application store | User-controlled local filesystem directory |
| **Offline Access** | Degraded, read-only, or blocked behind session checks | Full local read/write parity without network access |
| **Switching Cost** | High; depends on vendor export fidelity and manual cleanup | Near zero; point any compliant open-source tool at the folder |
| **Multi-Decade Longevity** | Tied to vendor survival and backward-compatible runtimes | Tied to open IETF/ISO specifications and active backup stewardship |

---

## Key Principles

### 1. Longevity and Archival Standards

> "If you want your notes to last for 50 years, do not use a proprietary format."

The goal is to produce digital artifacts that outlive the software used to author them. However, multi-decade readability does not happen automatically simply because a filename ends in `.txt` or `.md`. A text file from the 1970s encoded in an undocumented vendor codepage (such as a specialized EBCDIC variant) on degraded magnetic tape is just as lost as a 1995 proprietary database binary.

Durable archival longevity rests on four concrete pillars:

1. **Open, Documented Specifications:** Store prose in standardized formats such as Markdown (`RFC 7763`, **CommonMark**) and structured metadata in `RFC 8259` / `STD 90` **JSON**.
2. **Standardized Character Encoding:** Encode text strictly as **UTF-8** (`RFC 3629`) with consistent `LF` line endings so characters survive across operating systems and decades.
3. **Self-Contained Open Containers When Tabular Structure Is Needed:** As recognized by the **Library of Congress Recommended Formats Statement**, open plain-text formats and well-documented, public-domain self-contained containers such as **SQLite** both qualify as durable archival formats when schemas are explicit and unencumbered.
4. **Active Media Migration:** Hardware decays silently; longevity requires periodically moving files forward across storage media and verifying checksums.

### 2. Local-First (and Sync vs. Immutable Backup)

In Kleppmann et al.'s Ink & Switch paper [*Local-First Software: You Own Your Data, in spite of the Cloud*](https://www.inkandswitch.com/local-first/) (2019), the authors outline seven ideals for user-owned software: fast offline operation without loading spinners, seamless multi-device availability, optional network connectivity, collaboration support, long-term preservation, security and privacy by default, and full user ownership.

File Over App operationalizes that local-first foundation by keeping the primary copy on your own hardware. Crucially, however, **two-way synchronization is not a backup**:

* **What Sync Does:** Peer-to-peer sync engines such as **Syncthing** (`MPL-2.0`) mirror changes rapidly across your laptop, workstation, and phone.
* **Why Sync Alone Fails:** If you accidentally run a destructive script, suffer ransomware encryption, or experience a silent file truncation, two-way sync faithfully propagates that deletion or corruption to *every* connected device within seconds.
* **What Backup Does:** Only **versioned, point-in-time, immutable backups** (such as off-device snapshots) let you recover last Tuesday's clean state after human error or storage failure.

### 3. Interoperability and Ubiquitous Linking

When files follow open conventions, tools become composable Unix-style building blocks rather than jealous monopolies. One pure open-source tool can handle focused writing, another can build deterministic print or PDF/A publications (see [Open-Source Markdown Authoring and Portable Document Publishing Workflows](../tools/markdown-editors-for-scribd-upload.md)), and a third can run automated schema checks.

The [*Manifesto for Ubiquitous Linking*](https://linkingmanifesto.org/) extends this principle to cross-tool references: durable links should resolve to open, addressable resources and stable file paths rather than opaque `app://` internal IDs that shatter the moment you leave one application.

---

## Separating Storage from Interface

A common hesitation with plain files is operational: *If everything is just files in a folder, how do I get instant full-text search, handle images and PDFs, and work across devices without losing convenience?* The answer is to **separate your canonical storage layer from disposable interface layers**:

1. **Search and Indexing (Derived, Disposable Indexes):** Your `.md` files remain the only source of truth. For small-to-medium collections (hundreds to a few thousand notes), tools like **ripgrep** scan the entire tree in milliseconds with zero pre-indexing. At larger scales, an editor or local pipeline maintains a **disposable derived index**—such as a local **SQLite FTS5** database or a static **Pagefind** (`MIT`) / **Tantivy** (`MIT`) index. If that index corrupts or you switch tools, you delete and regenerate it deterministically from your files.
2. **Binary Attachments (Predictable Relative Paths):** Keep images, diagrams, and reference PDFs in sibling folders (`assets/` or `attachments/`) alongside your Markdown files, linked via standard relative Markdown paths (`![Architecture diagram](assets/architecture.svg)`). Never bury attachments inside hidden app-managed hash folders that break standard relative resolution.
3. **Multi-Device Sync (Decoupled Transport):** Let dedicated pure open-source transport tools—**Syncthing** (`MPL-2.0`) for automatic peer-to-peer directory sync, or **Git** (`GPL-2.0`) / **Jujutsu (`jj`)** (`Apache-2.0`) for explicit versioned commits—move bytes between machines while editors simply watch the local folder. For more examples of decomposing monolithic apps into layered open-source components, see [Open-Source Alternatives to Taskade](../tools/taskade-open-source-alternatives.md).

---

## Architectural Trade-Offs, Failure Modes & NFRs

Treating the local filesystem as a primary database solves vendor lock-in, but it introduces concrete non-functional trade-offs that engineers and writers must design around deliberately.

| Architectural Concern | Flat-File Failure Mode | Pure Open-Source Mitigation |
| :--- | :--- | :--- |
| **Sync & Concurrency** | Offline concurrent edits produce conflict copies (`*.sync-conflict-*`) or Git merge collisions; naive truncate-and-write can corrupt files mid-crash; mobile OS scoped storage throttles directory scans | Use atomic writes (`tempfile` + `fsync` + `replace`), pair `Syncthing` with `Git`/`jj` conflict review, and keep directory trees shallow |
| **Query Latency & Scale** | Opening 50,000+ small files per query incurs heavy filesystem syscall/inode overhead | Treat files as canonical source and maintain a disposable derived **SQLite FTS5**, **Pagefind**, or **Tantivy** index |
| **Durability & Blast Radius** | Single-disk hardware death, `rm -rf`, or ransomware destroys local state; sync propagates deletions | Pair local version control with automated, encrypted 3-2-1 backups using **Restic** (`BSD-2-Clause`) or **BorgBackup** (`BSD-3-Clause`) |
| **Plaintext Exposure** | Plain `.md` files on disk are readable by any local process running under your user account | Enable open-standard full-disk encryption (e.g., Linux `dm-crypt`/LUKS) and encrypt sensitive secrets with **age** (`BSD-3-Clause`) or **GnuPG** (`GPL-3.0`) |
| **Markdown Dialect Drift** | `[[wikilinks]]`, block IDs (`^id`), proprietary query fences, and ad-hoc frontmatter fail across tools | Anchor prose to **CommonMark**, use standard relative `[link](path.md)` syntax, and validate frontmatter with **JSON Schema** |

### Four Failure Modes to Watch in Practice

* **Concurrent-Edit Conflicts and Atomic Write Hazards:** POSIX filesystems do not provide multi-file ACID transactions across independent notes. If two devices edit the same file offline, peer-to-peer sync preserves both copies as separate conflict files rather than silently discarding work—requiring periodic human resolution. Meanwhile, any script mutating files must write to a temporary file, flush (`fsync`), and atomically rename (`os.replace`) to avoid half-written files after power loss.
* **Mobile Scoped-Storage Constraints:** Desktop filesystems grant direct, fast POSIX access to any editor. Mobile platforms increasingly enforce sandboxed, scoped-storage APIs that restrict background directory access and slow down multi-thousand-file indexing—making lightweight folder partitioning or selective sync essential on phones.
* **The Derived-Index Pattern at Scale:** Once a garden reaches tens of thousands of notes, brute-force scanning on every keystroke lags. Separating the **canonical plain-text files** from a **rebuildable SQLite FTS5 index** delivers millisecond queries without surrendering file primacy.
* **Dialect Lock-in Masquerading as Plain Text:** A Markdown file packed with tool-specific query blocks, proprietary plugin shortcodes, and non-standard `[[wikilink]]` ambiguity is only *partially* portable. Anchoring links to relative `.md` paths and enforcing structural invariants (as detailed in [Deterministic Control Planes for Local-First Knowledge Gardens](../ai/deterministic-control-planes-knowledge-gardens.md)) keeps your files genuinely editor-agnostic.

---

## Pure Open-Source Stack & Lifecycle Stewardship

A resilient File-Over-App workflow pairs pure OSI-approved open-source tools across every stage of a file's life, backed by multi-year stewardship habits:

| Lifecycle Layer | Pure Open-Source Tools (OSI-Approved) | Role in the Workflow |
| :--- | :--- | :--- |
| **Authoring & Viewing** | **Zettlr** (`GPL-3.0`), **Ghostwriter** (`GPL-3.0`), **Logseq** (`AGPL-3.0`), **GNU Emacs / Org-mode** (`GPL-3.0`), **VSCodium** (`MIT`), **Neovim** (`Apache-2.0` / Vim) | Edit, outline, and link the same directory without format lock-in |
| **Versioned History** | **Git** (`GPL-2.0`), **Jujutsu (`jj`)** (`Apache-2.0`) | Track diffs, branch experiments, and roll back accidental edits |
| **Peer-to-Peer Sync** | **Syncthing** (`MPL-2.0`) | Sync folders directly across trusted devices with zero central server |
| **Publishing & Export** | **Pandoc** (`GPL-2.0`), **Typst** (`Apache-2.0`) | Compile canonical Markdown into archival **PDF/A**, **EPUB 3**, or HTML5 |
| **Backup & Encryption** | **Restic** (`BSD-2-Clause`), **BorgBackup** (`BSD-3-Clause`), **age** (`BSD-3-Clause`), **GnuPG** (`GPL-3.0`) | Maintain encrypted, deduplicated, verifiable off-device snapshots |

### Multi-Year Stewardship Practices

* **3-2-1 Backup Verification:** Keep **3** copies of your data across **2** distinct media/locations with **1** off-site immutable snapshot—and **test an actual restore** at least quarterly. An untested backup is an unverified hypothesis.
* **Bit-Rot Detection:** Run periodic integrity verification (such as `restic check --read-data`, `borg check --verify-data`, filesystem checksum scrubbing, or tracked SHA-256 manifests) so silent storage decay is caught before every replica is affected.
* **Schema & Frontmatter Migration:** Treat metadata keys (`date`, `tags`, `status`) like a lightweight schema. Keep transformations idempotent and versioned so multi-year repositories evolve cleanly without breaking older notes.
* **POSIX Files vs. CRDT Engines:** File-per-note POSIX storage excels for asynchronous personal knowledge, technical docs, and Git-reviewed digital gardens. When an application genuinely demands real-time, conflict-free simultaneous multi-user editing of shared state, **CRDT-based local-first engines** such as **Automerge** (`MIT`) or **Yjs** (`MIT`) provide deterministic merge semantics—often paired with periodic plain-text Markdown snapshots for archival export.
* **Legal Sovereignty Over Published Files:** Technical portability pairs naturally with clear legal reuse terms; see [Why We Migrated to Dual-Asset Licensing (CC BY 4.0 + MIT)](../licensing/dual-asset-licensing-digital-gardens-cc-by-mit.md) for how open digital gardens protect authored prose and automation separately.

---

## When NOT to Use File Over App: Boundary Conditions

File Over App is an architectural tool, not a universal dogma. Raw flat files on a filesystem are the **wrong abstraction** for several classes of systems:

* **High-Concurrency Transactional Workloads (ACID):** Financial ledgers, booking engines, or multi-writer state machines requiring serializable isolation, row-level locking, and atomic multi-record rollback belong in transactional databases such as **PostgreSQL** (`PostgreSQL License`), not raw directories.
* **Multi-Tenant Systems Requiring Fine-Grained RBAC & Audit Trails:** Healthcare, regulated finance, or multi-organization SaaS backends needing row/field-level access control, centralized key revocation, and tamper-evident compliance audit logs cannot safely rely on shared file folders.
* **Large-Scale Analytical Querying (OLAP):** Aggregating millions of structured events or running multi-gigabyte columnar joins requires analytical engines and columnar formats (e.g., **DuckDB** (`MIT`) over Parquet), not thousands of small text files.
* **Real-Time Multiplayer Collaboration Without CRDT/OT Middleware:** Live simultaneous editing by multiple cursors in the same document requires CRDTs (**Yjs**, **Automerge**) or Operational Transformation coordination rather than raw filesystem overwrites.

---

## Socio-Technical Realities: Guarding Against the "Engineer's Philosophy" Trap

If open files are so clearly superior for longevity, why do millions of people and teams happily adopt hosted cloud databases anyway? Ignoring those reasons turns File Over App into an **engineer's philosophy trap**—building brittle, high-friction setups that only the creator can tolerate.

Organizations and everyday users gravitate toward hosted apps because SaaS platforms absorb real operational burdens:

* **Zero-Ops Cross-Device Sync:** Install an app, sign in, and everything appears on a phone and laptop with zero port, folder, or conflict configuration.
* **Managed Account Recovery:** Forgetting a password triggers an email recovery flow; losing an encrypted backup passphrase or local SSD in a poorly managed self-hosted setup can mean permanent data loss.
* **Non-Technical Onboarding Friction:** Asking a writer, designer, or project manager to resolve a Git merge conflict or debug Syncthing ignore patterns guarantees shadow spreadsheets and quiet abandonment.
* **Vendor Economics:** Venture-subsidized free tiers eliminate upfront setup effort while pricing in future switching costs.

**Naming the Maintenance Tax:** File Over App does not eliminate operational work—it **transfers the maintenance tax** from a vendor's SRE team onto *you*: backup verification, sync hygiene, conflict cleanup, and schema discipline. The pragmatic answer is to right-size the stack to the people using it: a solo researcher can pair **Zettlr** + **Syncthing** + **Restic** in an afternoon, whereas a mixed technical/non-technical team should keep canonical exports in Git while offering non-technical contributors a clean self-hosted open-source web interface rather than raw CLI workflows.

---

## Practical Checklist: The 5-Question File-Over-App Audit

Before trusting a new tool or workflow with years of work, run this five-question check:

1. **Plain-Text Inspection:** If the application stops launching tomorrow, can I still read my core data directly with `cat`, `less`, or any plain-text editor?
2. **Zero-Export Migration:** Can I open the exact same folder with a different pure open-source tool today without running a lossy "Export" wizard?
3. **Standard Dialect Compliance:** Does my content use open specifications (**CommonMark**, `RFC 3629` UTF-8, `RFC 8259` JSON) and standard relative links rather than proprietary syntax or hidden database IDs?
4. **Sync vs. Backup Separation:** Is my sync layer (**Syncthing** or **Git**) backed by encrypted, off-device, restore-tested snapshots (**Restic** or **BorgBackup**)?
5. **Human & Recovery Fit:** Can every teammate who needs access operate the workflow without hitting a CLI wall, and is recovery documented if a laptop dies or a key is lost?

---

## Conclusion

The **File Over App** movement is a practical commitment to digital autonomy. Apps are replaceable instruments for viewing, editing, and publishing; your files are the enduring intellectual artifact. By anchoring your work in open standards, keeping local directories as the canonical source of truth, backing sync with immutable snapshots, and respecting the clear architectural boundaries where databases or CRDTs belong, you ensure your digital heritage outlives every software trend.

## Related Articles

- [Deterministic Control Planes for Local-First Knowledge Gardens](../ai/deterministic-control-planes-knowledge-gardens.md) — translates File Over App principles into schema-validated, single-writer control planes for AI-assisted Markdown repositories.
- [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](../design/local-first-zero-backend-utility-design.md) — translates the File Over App and local-first philosophy into concrete browser-native architectures using `localStorage`, IndexedDB, URL-state encoding, and portable file exports.
- [Open-Source Markdown Authoring and Portable Document Publishing Workflows](../tools/markdown-editors-for-scribd-upload.md) — demonstrates how to keep canonical drafts in pure Markdown and compile deterministic PDF/A and EPUB 3 artifacts with Pandoc and Typst.
- [The Day the Observatory Went Dark: A Fable About Vendor Lock-in](vendor-lock-in-fable.md) — illustrates the long-term risks of surrendering primary data ownership to proprietary cloud silos.

## References

1.  [Steph Ango - File Over App](https://stephango.com/file-over-app)
2.  [Manifesto for Ubiquitous Linking](https://linkingmanifesto.org/)
3.  [Local-First Software](https://www.inkandswitch.com/local-first/)
4.  [RFC 7763: The text/markdown Media Type](https://datatracker.ietf.org/doc/html/rfc7763)
5.  [CommonMark Specification](https://spec.commonmark.org/)
6.  [RFC 8259 / STD 90: The JavaScript Object Notation (JSON) Data Interchange Format](https://datatracker.ietf.org/doc/html/rfc8259)
7.  [RFC 3629: UTF-8, a transformation format of ISO 10646](https://datatracker.ietf.org/doc/html/rfc3629)
8.  [Library of Congress Recommended Formats Statement](https://www.loc.gov/preservation/resources/rfs/)

## Changelog

- **Dec 13, 2026:** Completed multi-persona review (Reader, SME, Technical Architect); applied improvements ([Review Report](../../reviews/philosophy/file-over-app-manifesto-review.md)).
- **Dec 12, 2026:** Added reciprocal link to Deterministic Control Planes for Local-First Knowledge Gardens.
- **Nov 29, 2026:** Added `## Related Articles` cross-links to the Local-First & Zero-Backend Utility Design guide and Vendor Lock-in fable, plus revision tracking.
- **Feb 04, 2026:** Initial publication.
