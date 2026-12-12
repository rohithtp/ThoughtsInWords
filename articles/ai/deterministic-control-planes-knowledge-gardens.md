# Deterministic Control Planes for Local-First Knowledge Gardens

**Date:** December 12, 2026
**Last Updated:** December 12, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/ai/deterministic-control-planes-knowledge-gardens-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

A plain-text Markdown knowledge garden begins as an antidote to software complexity: a folder of human-readable files tracked in version control. Yet once a repository grows past a few dozen interconnected essays, review reports, index pages, and changelogs, introducing AI agents via ad-hoc prompts creates a second kind of fragility. When language models directly mutate shared indexes, recalculate index status badges and rolling publication windows, or rewrite existing prose without mechanical guardrails, small probabilistic errors compound into broken relative links, silently altered publication dates, and stale counts.

Drawing on lived architectural lessons from evolving a local-first [File Over App](../philosophy/file-over-app-manifesto.md) repository, this essay presents the **Pure Hybrid Control Plane** pattern. Instead of asking probabilistic models to behave like deterministic compilers, the architecture partitions **read-only semantic synthesis and critique** from **deterministic single-writer Python state machines** governed by [Draft-07 JSON Schema](https://json-schema.org/draft-07/schema) contracts and enforced through atomic filesystem writes, content-hash exemption memory, and pre-commit verification gates in [Jujutsu (`jj`)](https://jj-vcs.github.io/jj/latest/) or Git. The result preserves plain-text ownership while making common structural regressions mechanically catchable before commit.

## Key Points

* **Prompt-Only Automation Fails at Scale:** Giving multiple LLM sessions unconstrained write access to shared Markdown indexes leads to write contention, silent arithmetic drift on category counts and rolling date windows, dropped cross-links during rewrites, and uncalibrated score inflation.
* **Partition Reasoning from State Mutation:** A Pure Hybrid Control Plane confines language models to scoped content generation and read-only evaluation, while routing every shared-index, backlog, and JSON triage ledger mutation through a single-writer deterministic Python engine guarded by advisory file locks (`fcntl.flock`).
* **Schema Contracts Anchor the Boundary:** Structured handoff payloads validated against [Draft-07 JSON Schema](https://json-schema.org/draft-07/schema) turn fuzzy prose workflows into testable interfaces between AI workers and deterministic reconcilers.
* **Mechanical Gates Enforce Invariants:** Zero-loss link-retention diffs, immutable header date checks, `SHA-256` content-hash exemption memory (to avoid re-flagging unchanged edge cases), and atomic `tempfile` + `os.fsync()` + `os.replace()` writes catch regressions before a commit lands.
* **Human Judgment Remains Sovereign:** Deterministic pipelines eliminate clerical drift, not editorial responsibility—human-in-the-loop selection gates decide what enters the garden, what gets retired, and when a control plane is worth its socio-technical and maintenance cost.

---

## Why Prompt-Only Markdown Automation Breaks Down at Scale

In a small repository of 10 or 15 notes, an agent guided solely by prose instructions works surprisingly well. It reads a folder, appends a bullet to `README.md`, increments a counter, and writes a new `.md` file.

At 100+ interlinked articles—plus companion directories for reviews, archives, idea backlogs, and triage queues—that same prompt-only pattern fails predictably across four failure modes, illustrating the recurring gap between [varying goals and actualities in design](../design/varying-goals-and-actualities-in-design.md):

1. **Singleton Index Write Contention:** Every new or updated essay touches shared singleton files such as a root `README.md`, a directory `articles/README.md`, and an append-only `CHANGELOG.md`. Running two content agents in parallel when both are allowed to edit those indexes creates race conditions and overwritten lines.
2. **Silent Arithmetic, Date, and Badge-Window Drift:** Language models are unreliable calculators. Asking an LLM to count files across twelve categories, compute a rolling 7-day `[NEW]` cohort (index badges marking recent additions, bounded between 3 and 5 entries), and enforce mutual exclusivity against a capped `[UPDATED]` revision trail (badges marking recently revised evergreen essays) regularly produces off-by-one counts and contradictory badges.
3. **Silent Link Deletion During Rewrites:** When an agent simplifies or restructures a dense technical essay, it often summarizes away inline citations or drops relative `../` cross-links to sibling articles—breaking the bidirectional graph that gives a knowledge garden its value.
4. **Uncalibrated Evaluation & Score Inflation:** When an agent reviews its own edits or scores candidate topics in prose without external clamping, "Before" and "After" quality ratings drift upward over time, turning a `0–10` rubric into meaningless praise.

The root mistake is asking a stochastic text generator to act as a transactional database engine.

---

## The Pure Hybrid Control Plane Pattern

Rather than replacing procedural skills with unconstrained autonomous agents—or abandoning AI assistance altogether—the **Pure Hybrid Control Plane** separates *probabilistic judgment* from *deterministic bookkeeping*.

In this topology, thin routing definitions hand work to scoped, isolated AI tasks that return structured JSON payloads. Those payloads pass through deterministic validation gates before a single-writer Python engine reconciles every shared index on disk.

```mermaid
flowchart LR
    Human["Human Editorial Gate"] -->|"Selects Topic or Target"| Router["Thin Routing Layer"]
    Router -->|"Scoped Task"| Worker["Scoped AI Author or Read-Only Analyst"]
    Worker -->|"Structured JSON Payload"| Contract["Draft-07 JSON Schema Validator"]
    Contract -->|"Valid Handoff"| Gate["Python Mutation Gate"]
    Gate -->|"Atomic Single-Writer"| Engine["Deterministic Index Reconciler"]
    Engine -->|"All Verification Gates Pass"| VCS["VCS Commit Gate (jj or Git)"]
```

### Prompt-Only Automation vs. Pure Hybrid Control Plane

| Dimension | Prompt-Only Markdown Automation | Pure Hybrid Control Plane |
| :--- | :--- | :--- |
| **Shared Index Ownership** | Any agent edits `README.md`, indexes, and changelogs directly | Strictly partitioned: only one deterministic Python reconciler mutates singleton indexes |
| **Counts & Date Windows** | LLM estimates totals and rolling `[NEW]` / `[UPDATED]` cohorts | Python counts files and parses dates deterministically with explicit sentinel bounds (`date.min`/`date.max`) for predictable sorting |
| **Link & Header Safety** | Best-effort adherence to prose instructions | Mandatory pre/post diff gate rejects dropped links or altered `**Date:**` headers |
| **Parallel Execution** | Unsafe on shared files; sequential bottlenecks or merge conflicts | Safe fan-out over disjoint target files; `fcntl.flock` + single-writer serialization at reconciliation |
| **Reproducibility** | Varies across model runs and context compaction | Deterministic scripts (`--dry-run`, `--self-test`) behave identically offline |
| **Auditability** | Scattered edits mixed with prose reasoning | Append-only changelogs, public JSON ledgers, and schema-validated handoffs |

### Responsibility Boundaries Across Three Actors

Clear boundaries prevent both under-automation and runaway agency:

| Actor | Permitted Capabilities | Explicitly Forbidden |
| :--- | :--- | :--- |
| **Probabilistic LLM (Author / Analyst)** | Synthesize research, draft or simplify prose, flag semantic drift, propose structured dispositions or scores | Mutating singleton indexes, computing final aggregate scores, bypassing schemas, altering immutable dates |
| **Deterministic Engine (Python + Shell)** | Validate Draft-07 JSON Schemas, compute weighted math and clamps, diff Markdown links, rewrite indexes atomically via `os.replace()`, run VCS pre-commit checks | Inventing editorial thesis statements, silently retiring or publishing essays without human trigger |
| **Human Gate (Maintainer)** | Curate which queued ideas enter authoring, pick triaged articles for retirement or rewrite, approve final commits and pushes | Manual index counting, hand-maintaining badge rotation windows, repetitive link verification |

### Lifecycle State Machine for Triage & Curation

Separating discovery from execution also requires an explicit state machine stored in plain-text JSON alongside rendered Markdown views. In a triage or idea-curation pipeline, static pre-scanners populate candidate records, read-only analysts classify them, and a human selection step (such as a CLI `pick` command) bridges into authoring or retirement:

```mermaid
flowchart TD
    Scan["Static Scanner (SHA-256 and Regex)"] -->|"Actionable Signals"| Detected["Status: detected"]
    Detected -->|"Read-Only Semantic Analysts"| Queued["Status: queued (Clamped 0-10 Score)"]
    Queued -->|"Human Exemption Decision"| Exempt["Status: exempt (Hash Pinned)"]
    Exempt -->|"File SHA-256 Changes Later"| Detected
    Queued -->|"Human Pick Handoff"| InProgress["Status: in_progress"]
    InProgress -->|"Gate Fails (Fix & Retry)"| InProgress
    InProgress -->|"Blocked or Human Defers"| Queued
    InProgress -->|"Scoped Workflow Passes Gate"| Resolved["Status: resolved"]
```

---

## Mechanical Invariant Enforcement

A control plane earns trust through concrete, testable invariants implemented in small, standard-library Python modules—honoring [the silent architecture of utility modules](../design/silent-architecture-of-utility-modules.md)—and POSIX shell scripts rather than hopeful prompts. In gardens that adopt [dual-asset licensing (CC BY 4.0 + MIT)](../licensing/dual-asset-licensing-digital-gardens-cc-by-mit.md), keeping these control-plane scripts pure open-source and self-contained makes the repository both legally clean and mechanically reproducible.

### 1. Draft-07 JSON Schema Handoff Contracts

Every boundary between an AI worker and a deterministic engine is governed by a [Draft-07 JSON Schema](https://json-schema.org/draft-07/schema) contract. Because Python's standard library does not ship a full Draft-07 JSON Schema validator, teams face an explicit dependency choice:

* **Full Spec Validator (`jsonschema`):** Install the pure open-source, MIT-licensed [`jsonschema`](https://pypi.org/project/jsonschema/) library (`Draft7Validator`) via [`uv`](https://docs.astral.sh/uv/) (a fast open-source Python package and script runner) using [PEP 723](https://peps.python.org/pep-0723/) inline script metadata when you need full Draft-07 features such as `$ref`, `oneOf`, and `if`/`then`.
* **Zero-Dependency Subset Checker:** When offline portability matters more than full spec coverage, write a small stdlib recursive validator that explicitly enforces a documented Draft-07 keyword subset (`type`, `required`, `enum`, `pattern`, `minLength`, `items`, `additionalProperties`, and simple `if`/`then` conditionals)—and reject unsupported schema keywords loudly rather than silently ignoring them.

The following minimal authoring-handoff schema illustrates a bounded contract for content creation and updates (separate lifecycle schemas govern transitions such as `"Retired"` or `"Reviewed & Updated"`):

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["schema_version", "action", "article_path", "title", "date", "changelog_summary"],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^1\\.[0-9]+$" },
    "action": { "type": "string", "enum": ["Added", "Updated", "Simplified"] },
    "article_path": {
      "type": "string",
      "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$"
    },
    "title": { "type": "string", "minLength": 1 },
    "date": {
      "type": "string",
      "minLength": 1,
      "pattern": "^[A-Z][a-z]+ [0-9]{1,2}, [0-9]{4}$"
    },
    "last_updated": {
      "type": "string",
      "minLength": 1,
      "pattern": "^[A-Z][a-z]+ [0-9]{1,2}, [0-9]{4}$"
    },
    "changelog_summary": { "type": "string", "minLength": 1 },
    "reciprocal_articles_touched": {
      "type": "array",
      "items": {
        "type": "string",
        "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$"
      }
    }
  },
  "if": {
    "properties": { "action": { "enum": ["Updated", "Simplified"] } }
  },
  "then": {
    "required": ["last_updated"]
  },
  "additionalProperties": false
}
```

Here, `reciprocal_articles_touched` records the sibling essays whose `## Related Articles` footers were updated to maintain bidirectional links across the garden. Even with strict regex `pattern` guards on `article_path`, the handoff gate also performs a path-traversal defense—rejecting NUL bytes and `is_absolute()` paths before joining onto `repo_root`, then verifying `target.resolve().is_relative_to(repo_root.resolve())` so symlinked workspace roots do not trigger false negatives while `..` and out-of-tree symlink escapes are blocked. Keeping handoff schemas flat with bounded `enum` fields—rather than deeply nested `oneOf` or `$ref` trees—also helps smaller local open-weight models maintain high first-pass schema compliance without exhausting bounded retries. Rejecting malformed handoffs at this boundary turns silent prose misunderstandings into explicit schema errors with zero collateral damage to repository indexes.

### 2. Zero-Loss Link Diffs, Immutable Headers & Atomic Writes

When an agent updates or simplifies an article, a deterministic verification gate compares the file *before* and *after* the edit. Parsing Markdown links outside line-anchored backtick (```` ``` ````) and tilde (`~~~`) fenced code blocks and inline code spans ensures that existing citations and internal cross-links are never silently deleted—unless an operator explicitly passes an escape hatch such as `--allow-link-replacement` for deliberate link repairs or archival supersessions. Meanwhile, regex and `datetime.strptime()` checks enforce immutable `**Date:**` headers and bottom-section ordering (`## Related Articles` -> `## References` -> `## Changelog`):

```python
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
DATE_RE = re.compile(r"^\*\*Date:\*\*\s+([A-Z][a-z]+ \d{1,2}, \d{4})$", re.MULTILINE)


def strip_fenced_code(markdown: str) -> str:
    """Remove line-anchored backtick and tilde fenced code blocks."""
    no_bt = re.sub(
        r"^[ \t]*`{3,}[^\n]*\n.*?^[ \t]*`{3,}[ \t]*$",
        "",
        markdown,
        flags=re.MULTILINE | re.DOTALL,
    )
    return re.sub(
        r"^[ \t]*~{3,}[^\n]*\n.*?^[ \t]*~{3,}[ \t]*$",
        "",
        no_bt,
        flags=re.MULTILINE | re.DOTALL,
    )


def extract_links(markdown: str) -> set[str]:
    """Extract link targets outside backtick/tilde fences and inline code spans."""
    no_fences = strip_fenced_code(markdown)
    without_inline = re.sub(r"`[^`\n]+`", "", no_fences)
    targets: set[str] = set()
    for raw in LINK_RE.findall(without_inline):
        # Strip optional CommonMark link title ("title" or 'title') and #fragment
        cleaned = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", raw.strip())
        target = cleaned.split("#", 1)[0].strip()
        if target:
            targets.add(target)
    return targets


def verify_link_retention(
    before_text: str, after_text: str, allow_replacement: bool = False
) -> None:
    """Fail fast if a rewrite drops an existing link without explicit override."""
    if allow_replacement:
        return
    dropped = sorted(extract_links(before_text) - extract_links(after_text))
    if dropped:
        raise ValueError(f"Zero-loss link retention violated; dropped: {dropped}")


def verify_immutable_header(before_text: str, after_text: str) -> None:
    """Ensure **Date:** parses cleanly and remains unchanged across edits."""
    before_match = DATE_RE.search(before_text)
    after_match = DATE_RE.search(after_text)
    if not before_match or not after_match:
        raise ValueError("Missing immutable **Date:** header.")
    if before_match.group(1) != after_match.group(1):
        raise ValueError("Immutable **Date:** header was altered.")
    datetime.strptime(after_match.group(1), "%B %d, %Y")


def verify_bottom_section_order(markdown: str) -> None:
    """Verify Related Articles -> optional References -> Changelog heading order."""
    cleaned = strip_fenced_code(markdown)
    headings = re.findall(
        r"^## (Related Articles|References|Changelog)\s*$", cleaned, flags=re.MULTILINE
    )
    expected = [h for h in ("Related Articles", "References", "Changelog") if h in headings]
    if "Related Articles" not in headings or "Changelog" not in headings or headings != expected:
        raise ValueError("Bottom sections must follow: Related Articles -> References -> Changelog.")


def atomic_write_text(target: Path, content: str) -> None:
    """Write via a same-directory temp file, fsync, and atomic os.replace()."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=str(target.parent),
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = fh.name
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise
```

Notice three deliberate boundaries in `extract_links()` and `atomic_write_text()`:
* **Regex Parser Limits:** Line-anchored fence removal prevents inline `~~~` or ```` ``` ```` mentions in prose from swallowing intervening links, and splitting `#fragment` *before* checking `if target:` stops intra-document `[label](#anchor)` links from injecting an empty string `""` into the set. Simple regex matching still skips multi-backtick inline code spans (`` `` `code` `` ``) edge cases, assumes well-formed inline links without nested parentheses in URLs, includes `![alt](img)` image links (use `(?<!!)` negative lookbehind if images are tracked separately), and omits reference-style `[label][ref]` links—which require a full [CommonMark](https://spec.commonmark.org/) parser if your vault relies on them.
* **Crash Atomicity vs. Power-Loss Durability:** Calling `fh.flush()` followed by `os.replace()` guarantees atomic directory-entry replacement on POSIX so a process crash never leaves a half-written `README.md` or truncated `queue.json` on disk. Calling `os.fsync(fh.fileno())` flushes the file's data blocks and metadata to storage before the rename, while full POSIX rename durability across sudden hardware power loss also requires opening and calling `os.fsync()` on the parent directory descriptor after `os.replace()`.
* **Single-File Atomicity Is Not Multi-File Transactionality:** `os.replace()` prevents torn writes on one path, **not** lost-update races across concurrent writers or partial failure across multiple files. Reconcilers should validate and render all target buffers in memory before writing, serialize multi-file updates with advisory locking, and rely on VCS rollback (`jj undo`/`restore` or `git restore`) if a mid-flight error occurs (see Section 5).

### 3. Content-Hash (`SHA-256`) Exemption Memory

Deterministic static scanners inevitably encounter intentional edge cases—such as an essay that critiques a proprietary vendor by name even under a pure open-source repository policy. Without memory, every subsequent scan re-flags the same file, creating alert fatigue.

Storing the `SHA-256` digest of the article's content inside the public JSON ledger solves this cleanly:

```json
{
  "path": "articles/ai/example-critique.md",
  "status": "exempt",
  "exempted_sha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
  "reason": "Historical critique only; no proprietary tooling recommended"
}
```

* While the file's hash matches `exempted_sha256`, future scans skip re-flagging it.
* The moment an author edits the file and its `SHA-256` digest changes, the exemption automatically expires and the article re-enters evaluation.

### 4. Append-Only Changelogs & VCS Pre-Commit Gates

Because [File Over App](https://stephango.com/file-over-app) treats the filesystem as the source of truth, every mutation leaves two durable trails: a reverse-chronological entry in the article's `## Changelog` and a repository-wide event under `### Month Day, Year` in `articles/CHANGELOG.md`.

Version control integration differs meaningfully between Git and [Jujutsu (`jj`)](../devops/jj-usage-and-git-comparison.md). Unlike Git—which relies on an explicit staging index and `.git/hooks/pre-commit`—Jujutsu automatically snapshots the working copy (`@`) on every `jj` command. Consequently, deterministic verification gates run via wrapper scripts invoked before `jj describe` or `jj git push` (or via Git `pre-commit` / `pre-push` hooks).

Before mutating shared files, reconcilers should support `--dry-run` (printing planned diffs without writing) and `--self-test` (running synthetic edge-case fixtures in a temporary directory). If a buggy reconciler script still corrupts the working copy mid-flight, `jj op log` and `jj undo` (or `jj restore` / `git restore`) provide single-command recovery across all modified files.

A single shell verification script—executed via [`uv`](https://docs.astral.sh/uv/) or standard `python3`—acts as the non-negotiable gate across eleven deterministic check classes:

| Gate Scope | What the Script Verifies |
| :--- | :--- |
| **Checks 1–4 (Graph & Hygiene)** | Every link in root/category indexes and changelogs resolves; zero orphan `.md` files; internal article cross-links resolve; zero empty folders and 100% lowercase `kebab-case.md` naming |
| **Checks 5–7 (Cohorts & Reviews)** | Rolling 7-day `[NEW]` window parity (`min 3, max 5`), mutual exclusivity with `[UPDATED]` trails, `**Last Updated:**` + `## Changelog` parity, and bidirectional review report links with `0–10` scorecards |
| **Checks 8–11 (Scripts, Archives & Ledgers)** | `py_compile` + PEP 723 compliance on control-plane scripts, archive lifecycle integrity (preserving original dates, retirement notices, and rewired inbound links), and Draft-07 validation of idea backlogs and triage ledgers |

```text
[Check 3] Broken internal link in articles/ai/example.md: ../design/old.md -> articles/design/old.md
[Check 6] articles/ai/example.md has **Last Updated:** but is missing a '## Changelog' section.
Gate failed (2 errors); push aborted. Fix reported paths or run `jj restore` before retrying.
```

Because local CLI hooks and wrapper scripts can still be bypassed via `git commit --no-verify` or browser-based web UI edits, pair local pre-commit wrappers with a **non-interactive server-side CI verification gate** running the exact same deterministic script on every pull request and push.

### 5. Concurrency Locking, Sanitization & Integrity Boundaries

Hardening a control plane for production multi-step automation requires four additional boundaries beyond per-file schemas and diffs:

| Boundary | Failure Mode Prevented | Deterministic Guard |
| :--- | :--- | :--- |
| **Advisory Write Lock** | Split-brain edits across shared indexes | `fcntl.flock(LOCK_EX)` on a dedicated, never-replaced lockfile |
| **Referential Integrity** | Valid regex strings pointing nowhere | Check `target.exists()`, `datetime.strptime()`, duplicate slugs, and loops |
| **Sanitization & Clamping** | Markdown/HTML injection & rubric drift | Strip control chars/HTML; clamp `0–10` scores (`post-edit <= pre-edit` when deferred) |
| **Versioning & Observability** | Schema skew & silent rule drift | Migrate via `schema_version`, cap retries (`1–2`), log gate codes & retry counts |

```python
with open(lock_path, "a+", encoding="utf-8") as lock_fh:
    fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
    try:
        # Validate and render all shared index buffers in memory before writing
        for path, rendered in planned_writes.items():
            atomic_write_text(path, rendered)
    finally:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
```

* **Advisory File Locking & Operational Caveats:** Never place `fcntl.flock` directly on a target file (such as `README.md`) that gets replaced via `os.replace()`: replacing the target unlinks the locked inode, allowing a second opener to acquire a lock on the *new* inode and break mutual exclusion. Always lock a dedicated, never-replaced lockfile (for example, outside the repository tree or a gitignored `.garden.lock`). Three operational caveats also apply: (1) `fcntl.flock` is POSIX-only and advisory—it requires fallbacks on native Windows, behaves unreliably across network or cloud-sync filesystems, and does not pause external editors or Jujutsu's automatic `@` snapshotting mid-reconciliation; (2) `os.replace()` provides single-file atomicity rather than multi-file transactionality, so reconcilers should validate and render all target buffers in memory before writing and rely on `jj undo`/`restore` or `git restore` for mid-flight rollback; and (3) full POSIX power-loss durability for renames also entails calling `os.fsync()` on the parent directory descriptor after `os.replace()`.
* **Syntactic Validation vs. Referential Integrity:** Passing a Draft-07 JSON Schema proves only that `"article_path"` matches a regex and `"date"` looks like a Month-Day-Year string. The mutation gate must also verify **referential integrity**: confirm the file exists on disk, parse dates with `datetime.strptime()` to reject impossible dates like `"February 31, 2026"`, and verify there are no duplicate slugs or self-referential loops.
* **Prompt/Markdown Injection Sanitization & Score Clamping:** Strings coming from LLM payloads—especially `changelog_summary` or `title`—must be treated as untrusted input before being interpolated into Markdown indexes. Reject or strip embedded newlines, control characters, raw HTML tags, and unescaped Markdown link/heading tokens (`\n#`, `[...]`). Likewise, numeric evaluations (`0–10` quality or idea scores) must be weighted and clamped deterministically in Python—for example, enforcing `post-edit (After) score <= pre-edit (Before) score` whenever high-priority review recommendations remain deferred.
* **Schema Versioning, Bounded Retries & Deterministic Observability:** Include a `schema_version` field in every JSON ledger and write explicit forward migration helpers before validation so old ledgers upgrade cleanly. When a gate rejects an AI handoff, return structured error codes and field paths so a bounded retry-with-feedback loop (capped at 1–2 attempts) can repair the payload without infinite loops, and log gate failure codes alongside bounded-retry counts so maintainers spot brittle rules or prompt drift early.

---

## Trade-Offs & Reality Check: When NOT to Build a Control Plane

Engineering discipline means recognizing when architecture becomes ceremony. A multi-script control plane carries real costs—both technical and human—that can outweigh its benefits in smaller or looser contexts:

* **The Small-Vault Over-Engineering Tax:** For personal notes or repositories under roughly 25–30 files without multi-file indexes or automated badge rules, maintaining JSON schemas, reconciliation engines, and pre-commit suites costs more time than fixing an occasional typo by hand.
* **Upper-Scale Limits & Escalation Paths:** Conversely, linear full-repo regex scans and monolithic `queue.json` or `backlog.json` files hit latency and merge-conflict ceilings once a vault crosses `1,000+` files or high multi-author PR throughput. At that scale, replace full-tree rescans with incremental `SHA-256` file caches, derived SQLite read indexes (rebuilt from Markdown sources of truth), or sharded per-category ledgers.
* **Schema-Maintenance Drag & Debugging Friction:** Every new category, metadata header, or workflow mode requires updating schemas, validators, and `--self-test` fixtures in lockstep. Maintainers also pay a dual debugging tax: tuning natural-language briefs when an AI worker misinterprets a task, and tracing Python regexes or schema rules when a strict gate rejects valid prose.
* **Mechanical Checks Are Not Editorial Taste:** A passing link check, valid JSON Schema, and `SHA-256` ledger cannot tell you whether an essay says something true, original, or worth reading.

### Avoiding the "Engineer's Philosophy" Pitfall

Even technically sound control planes fail when engineers treat a human knowledge garden purely as a compiler target:

1. **Multi-Author Socio-Technical Friction:** If contributors edit via a Git web UI or quick mobile commits and repeatedly trip strict CLI gates, frustration builds against the "gatekeeper scripts." Teams either bypass checks or start maintaining unindexed shadow docs outside the garden.
2. **Legacy Migration Cost:** Retrofitting an older, organically grown vault to strict `kebab-case.md` filenames, immutable `**Date:**` headers, and bidirectional footers demands substantial manual editorial cleanup before automated gates can even turn green.
3. **Reviewer Decision Fatigue:** Automatically populating triage queues and review scorecards can lull maintainers into rubber-stamping AI-generated dispositions rather than exercising real editorial judgment.
4. **Protect an Unvalidated Seedling Zone:** Never subject raw scratchpads or half-formed ideas to Draft-07 schemas or link-retention gates. Keep an explicit `scratch/` or `seedlings/` zone free of strict validation so ceremony never suppresses messy early thinking.
5. **Guard Against Schema Ossification & Automation Theater:** Never treat green mechanical checks as proof of editorial value—or bend evolving human thinking to fit static schema enums. Revise schemas and categories whenever lived practice outgrows them.

### Incremental Adoption Ladder

Promote invariants into code only when you observe real drift repeating:

| Stage | Repository Size | Recommended Guardrails |
| :--- | :--- | :--- |
| **Stage 1: Lightweight** | `< 30` files | Plain Markdown, version control (`jj` or Git), and a simple relative-link check script |
| **Stage 2: Structural** | `30–100` files | Add immutable `**Date:**` header verification, zero-loss link-retention diffs, and `atomic_write_text()` |
| **Stage 3: Control Plane** | `100+` files | Introduce Draft-07 JSON Schema handoffs, `fcntl.flock`-guarded single-writer index reconcilers, `SHA-256` exemption memory, and full multi-check VCS gates |

---

## Conclusion

Local-first knowledge gardens endure because plain text outlives applications. Yet as soon as AI workflows participate in maintaining that garden at scale, plain text alone is not enough—unchecked probabilistic writes quietly erode the structure that makes the repository navigable.

By pairing scoped, read-only AI synthesis with [Draft-07 JSON Schema](https://json-schema.org/draft-07/schema) contracts, `fcntl.flock`-serialized single-writer Python reconcilers, atomic `os.fsync()` + `os.replace()` writes, and [Jujutsu (`jj`)](https://jj-vcs.github.io/jj/latest/) or Git verification gates, the Pure Hybrid Control Plane captures AI leverage without sacrificing data integrity or human editorial control. The files stay simple, portable, and open; the invariants stay mechanical.

## Related Articles

- [File Over App: A Manifesto for Digital Longevity](../philosophy/file-over-app-manifesto.md) — foundational philosophy for durable plain-text ownership.
- [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](../design/local-first-zero-backend-utility-design.md) — applying local-first persistence and mechanical verification boundaries to client-side tools.
- [Human in the Loop (HITL) AI](human-in-the-loop.md) — keeping explicit human editorial selection and approval at high-impact boundaries.

## References

1. [JSON Schema Draft-07 Core/Validation Meta-Schema](https://json-schema.org/draft-07/schema)
2. [JSON Schema Specification Hub](https://json-schema.org/specification)
3. Python Standard Library — [`os.replace`](https://docs.python.org/3/library/os.html#os.replace), [`os.fsync`](https://docs.python.org/3/library/os.html#os.fsync), [`tempfile`](https://docs.python.org/3/library/tempfile.html), and [`fcntl`](https://docs.python.org/3/library/fcntl.html)
4. [CommonMark Specification](https://spec.commonmark.org/)
5. [PEP 723 — Inline Script Metadata & `uv` Script Runner](https://peps.python.org/pep-0723/)
6. [Jujutsu (`jj`) Version Control Documentation](https://jj-vcs.github.io/jj/latest/)
7. [Steph Ango — File Over App](https://stephango.com/file-over-app)
8. [Ink & Switch — Local-First Software](https://www.inkandswitch.com/local-first/)
9. [`uv` — Python Package & Project Manager Documentation](https://docs.astral.sh/uv/)
10. [`jsonschema` — Python Draft-07 JSON Schema Validator](https://pypi.org/project/jsonschema/)

## Changelog

- **Dec 12, 2026:** Completed Pass 2 multi-persona review (Reader, SME, Technical Architect); hardened `extract_links()` fence anchoring, `safe_repo_path` resolution, dedicated-lockfile `fcntl.flock` concurrency guidance, CI gate & observability notes, schema-ossification safeguards, and stdlib/tooling references ([Review Report](../../reviews/ai/deterministic-control-planes-knowledge-gardens-review.md)).
- **Dec 12, 2026:** Completed multi-persona review (Reader, SME, Technical Architect); applied improvements ([Review Report](../../reviews/ai/deterministic-control-planes-knowledge-gardens-review.md)).
- **Dec 12, 2026:** Initial publication.
