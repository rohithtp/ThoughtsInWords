# Deterministic Control Planes for Local-First Knowledge Gardens

**Date:** December 12, 2026

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

A plain-text Markdown knowledge garden begins as an antidote to software complexity: a folder of human-readable files tracked in version control. Yet once a repository grows past a few dozen interconnected essays, review reports, index pages, and changelogs, introducing AI agents via ad-hoc prompts creates a second kind of fragility. When language models directly mutate shared indexes, recalculate sliding badge windows, or rewrite existing prose without mechanical guardrails, small probabilistic errors compound into broken relative links, silently altered publication dates, and stale counts.

Drawing on lived architectural lessons from evolving a local-first *File Over App* repository, this essay presents the **Pure Hybrid Control Plane** pattern. Instead of asking probabilistic models to behave like deterministic compilers, the architecture partitions **read-only semantic synthesis and critique** from **deterministic single-writer Python state machines** validated by [Draft-07 JSON Schema](https://json-schema.org/specification) contracts, atomic filesystem writes, content-hash exemption memory, and pre-commit verification gates in [Jujutsu (`jj`)](https://jj-vcs.github.io/jj/latest/) or Git. The result preserves plain-text ownership while making structural corruption structurally impossible.

## Key Points

* **Prompt-Only Automation Fails at Scale:** Giving multiple LLM sessions unconstrained write access to shared Markdown indexes leads to write contention, silent arithmetic drift on category counts and rolling date windows, dropped cross-links during rewrites, and uncalibrated score inflation.
* **Partition Reasoning from State Mutation:** A Pure Hybrid Control Plane confines language models to scoped content generation and read-only evaluation, while routing every shared-index, backlog, and ledger mutation through a single-writer deterministic Python engine.
* **Schema Contracts Anchor the Boundary:** Structured handoff payloads validated against [Draft-07 JSON Schema](https://json-schema.org/specification) turn fuzzy prose workflows into testable interfaces between AI workers and deterministic reconcilers.
* **Mechanical Gates Enforce Invariants:** Zero-loss link-retention diffs, immutable header date checks, `SHA-256` content-hash exemption memory, and atomic `tempfile` + `os.replace()` writes catch regressions before a commit lands.
* **Human Judgment Remains Sovereign:** Deterministic pipelines eliminate clerical drift, not editorial responsibility—human-in-the-loop selection gates decide what enters the garden, what gets retired, and when a control plane is worth its maintenance cost.

---

## Why Prompt-Only Markdown Automation Breaks Down at Scale

In a small repository of 10 or 15 notes, an agent guided solely by prose instructions works surprisingly well. It reads a folder, appends a bullet to `README.md`, increments a counter, and writes a new `.md` file.

At 100+ interlinked articles—plus companion directories for reviews, archives, idea backlogs, and triage queues—that same prompt-only pattern fails predictably across four failure modes:

1. **Singleton Index Write Contention:** Every new or updated essay touches shared singleton files such as a root `README.md`, a directory `articles/README.md`, and an append-only `CHANGELOG.md`. Running two content agents in parallel when both are allowed to edit those indexes creates race conditions and overwritten lines.
2. **Silent Arithmetic, Date, and Badge-Window Drift:** Language models are unreliable calculators. Asking an LLM to count files across twelve categories, compute a rolling 7-day `[NEW]` cohort bounded between 3 and 5 entries, and enforce mutual exclusivity against a capped `[UPDATED]` revision trail regularly produces off-by-one counts and contradictory badges.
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
    Engine -->|"Checks 1-11 Pass"| VCS["VCS Commit Gate (jj or Git)"]
```

### Prompt-Only Automation vs. Pure Hybrid Control Plane

| Dimension | Prompt-Only Markdown Automation | Pure Hybrid Control Plane |
| :--- | :--- | :--- |
| **Shared Index Ownership** | Any agent edits `README.md`, indexes, and changelogs directly | Strictly partitioned: only one deterministic Python reconciler mutates singleton indexes |
| **Counts & Date Windows** | LLM estimates totals and rolling `[NEW]` / `[UPDATED]` cohorts | Python parses filesystem state and exact ISO/long dates (`date.max` sorting) |
| **Link & Header Safety** | Best-effort adherence to prose instructions | Mandatory pre/post diff gate rejects dropped links or altered `**Date:**` headers |
| **Parallel Execution** | Unsafe on shared files; sequential bottlenecks or merge conflicts | Safe fan-out over disjoint target files; single-writer serialization at reconciliation |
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

Separating discovery from execution also requires an explicit state machine stored in plain-text JSON alongside rendered Markdown views. In a triage or idea-curation pipeline, static pre-scanners populate candidate records, read-only analysts classify them, and a human `pick` command bridges into authoring or retirement:

```mermaid
flowchart TD
    Scan["Static Scanner (SHA-256 and Regex)"] -->|"Actionable Signals"| Detected["Status: detected"]
    Detected -->|"Read-Only Semantic Analysts"| Queued["Status: queued (Clamped 0-10 Score)"]
    Queued -->|"Human Exemption Decision"| Exempt["Status: exempt (Hash Pinned)"]
    Exempt -->|"File SHA-256 Changes Later"| Detected
    Queued -->|"Human Pick Handoff"| InProgress["Status: in_progress"]
    InProgress -->|"Scoped Workflow Passes Gate"| Resolved["Status: resolved"]
```

---

## Mechanical Invariant Enforcement

A control plane earns trust through concrete, testable invariants implemented in small, standard-library Python modules and POSIX shell scripts rather than hopeful prompts.

### 1. Draft-07 JSON Schema Handoff Contracts

Every boundary between an AI worker and a deterministic engine is governed by a [Draft-07 JSON Schema](https://json-schema.org/specification) contract. Even when running in minimal environments without heavy external dependencies, a lightweight validator (or standard Python schema checker) enforces required fields, enums, and path patterns before any downstream file is touched:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["action", "article_path", "title", "date", "changelog_summary"],
  "properties": {
    "action": { "type": "string", "enum": ["Added", "Updated", "Simplified"] },
    "article_path": {
      "type": "string",
      "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$"
    },
    "title": { "type": "string", "minLength": 1 },
    "date": { "type": "string", "minLength": 1 },
    "last_updated": { "type": "string" },
    "changelog_summary": { "type": "string", "minLength": 1 },
    "reciprocal_articles_touched": {
      "type": "array",
      "items": {
        "type": "string",
        "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$"
      }
    }
  },
  "additionalProperties": false
}
```

Rejecting malformed handoffs early turns silent prose misunderstandings into explicit schema errors with zero collateral damage to repository indexes.

### 2. Zero-Loss Link-Retention Diffs & Immutable Headers

When an agent updates or simplifies an article, a deterministic verification gate compares the file *before* and *after* the edit. Parsing Markdown links outside fenced code blocks and inline code spans ensures that existing citations and internal cross-links are never silently deleted, while regex and `datetime.strptime()` checks enforce immutable `**Date:**` headers and bottom-section ordering (`## Related Articles` -> `## References` -> `## Changelog`):

```python
import os
import re
import tempfile
from pathlib import Path

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def extract_links(markdown: str) -> set[str]:
    """Extract link targets outside fenced code blocks and inline code spans."""
    without_fences = re.sub(r"```.*?```", "", markdown, flags=re.DOTALL)
    without_inline = re.sub(r"`[^`\n]+`", "", without_fences)
    return {
        raw.split("#", 1)[0].strip()
        for raw in LINK_RE.findall(without_inline)
        if raw.strip()
    }


def verify_link_retention(before_text: str, after_text: str) -> None:
    """Fail fast if a rewrite or simplification drops any existing link target."""
    dropped = sorted(extract_links(before_text) - extract_links(after_text))
    if dropped:
        raise ValueError(f"Zero-loss link retention violated; dropped: {dropped}")


def atomic_write_text(target: Path, content: str) -> None:
    """Write via a same-directory temp file and atomic os.replace()."""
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
            fh.write(content)
            fh.flush()
            tmp_path = fh.name
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise
```

Writing through a same-directory temporary file and `os.replace()` guarantees that an interrupted run never leaves a truncated `README.md` or half-written `queue.json` on disk.

### 3. Content-Hash (`SHA-256`) Exemption Memory

Deterministic static scanners inevitably encounter intentional edge cases—such as an essay that critiques a proprietary vendor by name even under a pure open-source repository policy. Without memory, every subsequent scan re-flags the same file, creating alert fatigue.

Storing the `SHA-256` digest of the article's content inside the public JSON ledger solves this cleanly:
* While the file's hash matches `exempted_sha256`, future scans skip re-flagging it.
* The moment an author edits the file and its `SHA-256` digest changes, the exemption automatically expires and the article re-enters evaluation.

### 4. Append-Only Changelogs & VCS Pre-Commit Gates

Because [File Over App](https://stephango.com/file-over-app) treats the filesystem as the source of truth, every mutation leaves two durable trails: a reverse-chronological entry in the article's `## Changelog` and a repository-wide event under `### Month Day, Year` in `articles/CHANGELOG.md`.

Finally, a single shell verification script—executed via `uv` or standard `python3` before any `jj describe` / `jj git push` in [Jujutsu (`jj`)](https://jj-vcs.github.io/jj/latest/) or `git commit` in Git—acts as the non-negotiable gate:
* Check all relative `.md` links across root indexes, changelogs, archives, and articles.
* Verify zero orphan files and 1-to-1 parity between directory counts, `[NEW]` cohorts, and `[UPDATED]` trails.
* Validate JSON ledgers against their Draft-07 schemas and `py_compile` every Python control-plane script.

---

## Trade-Offs & Reality Check: When NOT to Build a Control Plane

Engineering discipline means recognizing when architecture becomes ceremony. A multi-script control plane carries real costs that can outweigh its benefits in smaller or looser contexts:

* **The Small-Vault Over-Engineering Tax:** For personal notes or repositories under roughly 25–30 files without multi-file indexes or automated badge rules, maintaining JSON schemas, reconciliation engines, and pre-commit suites costs more time than fixing an occasional typo by hand.
* **Schema-Maintenance Drag:** Every new category, metadata header, or workflow mode requires updating schemas, validators, and `--self-test` fixtures in lockstep. Rigid contracts slow down early experimentation when a repository's structure is still fluid.
* **Probabilistic vs. Rigid Debugging Friction:** When a workflow fails, maintainers must debug across two paradigms—re-tuning natural-language prompts when an AI subagent misunderstands a brief, and tracing Python regexes or schema patterns when a deterministic gate rejects valid prose.
* **Mechanical Checks Are Not Editorial Taste:** A passing link check, valid JSON Schema, and `SHA-256` ledger cannot tell you whether an essay says something true, original, or worth reading. Over-investing in validation can lull teams into mistaking structural compliance for intellectual quality.

Keep the control plane proportional to the actual failure modes you have observed. Start with plain Markdown and a simple link checker; promote invariants into schemas and single-writer engines only when drift repeats.

---

## Conclusion

Local-first knowledge gardens endure because plain text outlives applications. Yet as soon as AI workflows participate in maintaining that garden at scale, plain text alone is not enough—unchecked probabilistic writes quietly erode the structure that makes the repository navigable.

By pairing scoped, read-only AI synthesis with [Draft-07 JSON Schema](https://json-schema.org/specification) contracts, single-writer Python reconcilers, atomic `os.replace()` writes, and [Jujutsu (`jj`)](https://jj-vcs.github.io/jj/latest/) or Git verification gates, the Pure Hybrid Control Plane captures AI leverage without sacrificing data integrity or human editorial control. The files stay simple, portable, and open; the invariants stay mechanical.

## Related Articles

- [File Over App: A Manifesto for Digital Longevity](../philosophy/file-over-app-manifesto.md) — foundational philosophy for durable plain-text ownership.
- [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](../design/local-first-zero-backend-utility-design.md) — applying local-first persistence and mechanical verification boundaries to client-side tools.
- [Human in the Loop (HITL) AI](human-in-the-loop.md) — keeping explicit human editorial selection and approval at high-impact boundaries.

## References

1. [JSON Schema Specification (Draft-07 and Meta-Schemas)](https://json-schema.org/specification)
2. [Jujutsu (`jj`) Version Control Documentation](https://jj-vcs.github.io/jj/latest/)
3. [Steph Ango — File Over App](https://stephango.com/file-over-app)
4. [Ink & Switch — Local-First Software](https://www.inkandswitch.com/local-first/)

## Changelog

- **Dec 12, 2026:** Initial publication.
