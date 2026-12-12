#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Deterministic single-writer File-Over-App idea backlog engine for ThoughtsInWords (Option C3).

Manages `ideas/backlog.json` (canonical JSON Schema–validated source of truth) and
deterministically renders `ideas/README.md` without LLM arithmetic or clock drift.

Usage:
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --list --status ready
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --capture --title "..." --category testing
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --triage-report
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --pick IDEA-001
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --verify
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/manage_ideas.py --self-test
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import difflib
import glob
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
SCHEMAS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "review_article" / "scripts"
if str(SCHEMAS_DIR) not in sys.path:
    sys.path.insert(0, str(SCHEMAS_DIR))

from schemas import (  # noqa: E402
    IDEA_BACKLOG_SCHEMA,
    IDEA_CATEGORIES,
    IDEA_EFFORTS,
    IDEA_ORIGINS,
    IDEA_OSS_STATUSES,
    IDEA_PILLARS,
    IDEA_PICK_HANDOFF_SCHEMA,
    IDEA_SCORE_WEIGHTS,
    IDEA_STATUSES,
    SchemaValidationError,
    atomic_write_text,
    compute_idea_score,
    extract_markdown_links,
    repo_write_lock,
    safe_repo_path,
    sanitize_inline_markdown,
    validate_against_schema,
    validate_idea_item_invariants,
)

KEBAB_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KEBAB_MD_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.md$")
DEFAULT_READY_CAP = 15
STALE_DAYS_THRESHOLD = 60
CURRENT_SCHEMA_VERSION = 1

SCHEMA_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "inbox": {"inbox", "incubating", "ready", "parked", "merged", "rejected"},
    "incubating": {"incubating", "ready", "parked", "merged", "rejected"},
    "ready": {"ready", "in_progress", "parked", "merged", "rejected"},
    "in_progress": {"in_progress", "published", "ready", "parked"},
    "published": {"published"},
    "parked": {"parked", "incubating", "ready", "rejected", "merged"},
    "merged": {"merged"},
    "rejected": {"rejected"},
}

STATUS_LABELS: list[tuple[str, str]] = [
    ("ready", "Ready Queue (Pickable)"),
    ("in_progress", "In Progress"),
    ("incubating", "Incubating"),
    ("inbox", "Inbox"),
    ("published", "Published (Promoted to Articles)"),
    ("parked", "Parked"),
    ("merged", "Merged"),
    ("rejected", "Rejected"),
]


def _today_iso(override: str | None = None) -> str:
    if override:
        datetime.strptime(override, "%Y-%m-%d")
        return override
    return date.today().isoformat()


def slugify(text: str) -> str:
    """Convert arbitrary title text into a lowercase kebab-case slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return cleaned or "untitled-idea"


def _escape_cell(text: str) -> str:
    return sanitize_inline_markdown(text).replace("|", "\\|")


def _tokenize(text: str) -> set[str]:
    stop = {"a", "an", "and", "the", "for", "of", "in", "to", "with", "vs", "on", "how", "why"}
    tokens = {tok for tok in re.findall(r"[a-z0-9]+", text.lower()) if len(tok) > 1 and tok not in stop}
    return tokens


def _title_similarity(a: str, b: str) -> float:
    seq_ratio = difflib.SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()
    tok_a = _tokenize(a)
    tok_b = _tokenize(b)
    if not tok_a or not tok_b:
        return seq_ratio
    jaccard = len(tok_a & tok_b) / len(tok_a | tok_b)
    return max(seq_ratio, jaccard)


def _extract_title(md_path: Path) -> str:
    try:
        head = md_path.read_text(encoding="utf-8")[:1200]
    except OSError:
        return md_path.stem
    m = re.search(r"^#\s+(.+?)\s*$", head, flags=re.MULTILINE)
    return m.group(1).strip() if m else md_path.stem


def scan_repo_corpus(repo_root: Path) -> dict[str, Any]:
    """Index existing active articles and archived articles for collision & overlap checks."""
    active_by_slug: dict[str, list[dict[str, str]]] = {}
    archive_by_slug: dict[str, list[dict[str, str]]] = {}
    all_docs: list[dict[str, str]] = []

    articles_dir = repo_root / "articles"
    if articles_dir.is_dir():
        for abs_str in sorted(glob.glob(str(articles_dir / "**" / "*.md"), recursive=True)):
            p = Path(abs_str)
            rel = p.relative_to(repo_root).as_posix()
            if rel in {"articles/README.md", "articles/CHANGELOG.md"}:
                continue
            parts = p.relative_to(articles_dir).parts
            cat = parts[0] if len(parts) > 1 else ""
            slug = p.stem
            info = {"kind": "article", "path": rel, "category": cat, "slug": slug, "title": _extract_title(p)}
            active_by_slug.setdefault(slug, []).append(info)
            all_docs.append(info)

    archive_dir = repo_root / "archive"
    if archive_dir.is_dir():
        for abs_str in sorted(glob.glob(str(archive_dir / "**" / "*.md"), recursive=True)):
            p = Path(abs_str)
            rel = p.relative_to(repo_root).as_posix()
            if rel == "archive/README.md" or rel.startswith("archive/reviews/"):
                continue
            parts = p.relative_to(archive_dir).parts
            cat = parts[0] if len(parts) > 1 else ""
            slug = p.stem
            info = {"kind": "archive", "path": rel, "category": cat, "slug": slug, "title": _extract_title(p)}
            archive_by_slug.setdefault(slug, []).append(info)
            all_docs.append(info)

    return {
        "active_by_slug": active_by_slug,
        "archive_by_slug": archive_by_slug,
        "all_docs": all_docs,
    }


def check_duplicates(
    repo_root: Path,
    backlog: dict[str, Any],
    title: str,
    proposed_slug: str,
    proposed_category: str = "",
    exclude_id: str | None = None,
    similarity_threshold: float = 0.72,
) -> dict[str, Any]:
    """Check slug collisions and title similarity across articles/, archive/, and ideas/backlog.json."""
    corpus = scan_repo_corpus(repo_root)
    exact_matches: list[dict[str, str]] = []
    similar_matches: list[dict[str, Any]] = []

    for info in corpus["active_by_slug"].get(proposed_slug, []):
        exact_matches.append(info)
    for info in corpus["archive_by_slug"].get(proposed_slug, []):
        exact_matches.append(info)

    for item in backlog.get("ideas", []):
        if exclude_id and item.get("id") == exclude_id:
            continue
        if item.get("proposed_slug") == proposed_slug:
            exact_matches.append(
                {
                    "kind": "backlog",
                    "id": item["id"],
                    "status": item["status"],
                    "category": item["proposed_category"],
                    "slug": item["proposed_slug"],
                    "title": item["title"],
                }
            )
        sim = _title_similarity(title, item.get("title", ""))
        if sim >= similarity_threshold:
            similar_matches.append(
                {
                    "kind": "backlog",
                    "id": item["id"],
                    "status": item["status"],
                    "title": item["title"],
                    "similarity": round(sim, 2),
                }
            )

    for info in corpus["all_docs"]:
        sim = _title_similarity(title, info["title"])
        if sim >= similarity_threshold:
            similar_matches.append(
                {
                    "kind": info["kind"],
                    "path": info["path"],
                    "category": info["category"],
                    "title": info["title"],
                    "similarity": round(sim, 2),
                }
            )

    similar_matches.sort(key=lambda m: -m["similarity"])
    has_slug_collision = len(exact_matches) > 0
    has_high_overlap = len(similar_matches) > 0

    recommended_action = "proceed"
    if has_slug_collision:
        if any(m["kind"] == "article" for m in exact_matches):
            recommended_action = "merge_or_update"
        else:
            recommended_action = "rename_slug"
    elif has_high_overlap:
        recommended_action = "merge_or_update"

    return {
        "has_slug_collision": has_slug_collision,
        "has_high_overlap": has_high_overlap,
        "exact_matches": exact_matches,
        "similar_matches": similar_matches,
        "recommended_action": recommended_action,
        "proposed_category": proposed_category,
    }


def _backlog_paths(repo_root: Path) -> tuple[Path, Path]:
    ideas_dir = repo_root / "ideas"
    return ideas_dir / "backlog.json", ideas_dir / "README.md"


def migrate_schema(
    data: dict[str, Any],
    target_version: int = CURRENT_SCHEMA_VERSION,
    migrations: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Forward-migrate a backlog payload to target_version before Draft-07 validation."""
    if not isinstance(data, dict):
        raise SchemaValidationError(f"backlog: expected JSON object, got {type(data).__name__}")
    raw_version = data.get("schema_version")
    if isinstance(raw_version, bool) or not isinstance(raw_version, int) or raw_version < 1:
        raise SchemaValidationError(
            f"backlog: invalid schema_version {raw_version!r}; expected positive integer."
        )
    if raw_version > target_version:
        raise SchemaValidationError(
            f"backlog: unsupported future schema_version {raw_version} (max supported: {target_version})."
        )
    if raw_version == target_version:
        return data

    registry = SCHEMA_MIGRATIONS if migrations is None else migrations
    migrated = copy.deepcopy(data)
    version = raw_version
    while version < target_version:
        step = registry.get(version)
        if step is None:
            raise SchemaValidationError(
                f"backlog: missing schema migration handler from v{version} to v{version + 1}."
            )
        migrated = step(migrated)
        version += 1
        migrated["schema_version"] = version
    return migrated


def create_empty_backlog(today_iso: str | None = None) -> dict[str, Any]:
    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "updated_date": _today_iso(today_iso),
        "ready_queue_cap": DEFAULT_READY_CAP,
        "ideas": [],
    }


def load_backlog(repo_root: Path, create_if_missing: bool = False, today_iso: str | None = None) -> dict[str, Any]:
    backlog_path, _ = _backlog_paths(repo_root)
    if not backlog_path.is_file():
        if create_if_missing:
            return create_empty_backlog(today_iso)
        raise FileNotFoundError(f"Missing idea backlog file: {backlog_path}")
    data = migrate_schema(json.loads(backlog_path.read_text(encoding="utf-8")))
    validate_against_schema(data, IDEA_BACKLOG_SCHEMA, "backlog")
    return data


def _next_idea_id(backlog: dict[str, Any]) -> str:
    max_num = 0
    for item in backlog.get("ideas", []):
        m = re.match(r"^IDEA-(\d+)$", str(item.get("id", "")))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"IDEA-{max_num + 1:03d}"


def enforce_ready_queue_cap(backlog: dict[str, Any], today_iso: str) -> list[str]:
    """Auto-demote lowest-scoring ready items beyond ready_queue_cap to parked."""
    cap = int(backlog.get("ready_queue_cap", DEFAULT_READY_CAP))
    ready_items = [item for item in backlog["ideas"] if item["status"] == "ready"]
    if len(ready_items) <= cap:
        return []

    ranked = sorted(
        ready_items,
        key=lambda item: (
            -(float(item["priority_score"]) if item.get("priority_score") is not None else 0.0),
            item["last_updated"],
            item["id"],
        ),
    )
    overflow = ranked[cap:]
    demoted_ids: list[str] = []
    for item in overflow:
        item["status"] = "parked"
        item["last_updated"] = today_iso
        item["disposition_reason"] = f"Auto-demoted to parked: exceeded ready queue cap ({cap})."
        demoted_ids.append(item["id"])
    return demoted_ids


def render_ideas_readme(backlog: dict[str, Any]) -> str:
    """Deterministically render ideas/README.md strictly from ideas/backlog.json (zero clock reads)."""
    validate_against_schema(backlog, IDEA_BACKLOG_SCHEMA, "backlog")
    ideas: list[dict[str, Any]] = backlog["ideas"]
    cap = int(backlog.get("ready_queue_cap", DEFAULT_READY_CAP))
    updated_date = backlog["updated_date"]

    counts: dict[str, int] = {status: 0 for status in IDEA_STATUSES}
    for item in ideas:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    def _score_str(item: dict[str, Any]) -> str:
        ps = item.get("priority_score")
        return f"`{float(ps):.1f}`" if ps is not None else "—"

    def _idea_cell(item: dict[str, Any]) -> str:
        title = _escape_cell(item["title"])
        brief_path = item.get("brief_path")
        if brief_path and brief_path.startswith("ideas/"):
            rel_brief = brief_path[len("ideas/"):]
            return f"[{title}]({rel_brief})"
        return title

    def _related_cell(item: dict[str, Any]) -> str:
        rels = item.get("related_articles") or []
        if not rels:
            return "—"
        links = [f"[{Path(r).stem}](../{r})" for r in rels[:2]]
        suffix = f" (+{len(rels) - 2})" if len(rels) > 2 else ""
        return ", ".join(links) + suffix

    lines: list[str] = [
        "# Idea Backlog & Curation Queue",
        "",
        "Welcome to the upstream curation queue for **ThoughtsInWords** "
        "([Root Overview](../README.md) | [Full Article Index](../articles/README.md) | "
        "[Review Reports](../reviews/README.md) | [Archive Ledger](../archive/README.md) | "
        "[Curate Ideas Skill](../.agent/skills/curate_ideas/SKILL.md)).",
        "",
        "> **File-Over-App & Isolation Notice:** [`backlog.json`](backlog.json) is the canonical schema-validated "
        "source of truth for this backlog; this file is deterministically rendered by `manage_ideas.py` and must never "
        "be edited manually. Entries here remain strictly outside `articles/` counts, `[NEW]`/`[UPDATED]` badges, and "
        "`articles/CHANGELOG.md` until explicitly promoted via human `pick` → `create_article`.",
        "",
        "---",
        "",
        f"## Queue Summary (Synced `{updated_date}` | {len(ideas)} Total)",
        "",
        "| Lifecycle Status | Count | Notes |",
        "| :--- | :---: | :--- |",
        f"| **Ready (`ready`)** | {counts['ready']} / {cap} | Scored `>= 7.5`, Invariant 1 verified, pickable for `create_article` |",
        f"| **In Progress (`in_progress`)** | {counts['in_progress']} | Explicitly picked and currently authoring |",
        f"| **Incubating (`incubating`)** | {counts['incubating']} | Needs thesis, OSS check, or rubric refinement |",
        f"| **Inbox (`inbox`)** | {counts['inbox']} | Newly captured or internally scouted sparks |",
        f"| **Published (`published`)** | {counts['published']} | Promoted into active `articles/` essays |",
        f"| **Parked / Merged / Rejected** | {counts['parked'] + counts['merged'] + counts['rejected']} | Parked ({counts['parked']}), Merged ({counts['merged']}), Rejected ({counts['rejected']}) |",
        "",
        "---",
        "",
    ]

    ready_items = sorted(
        (i for i in ideas if i["status"] == "ready"),
        key=lambda i: (-(float(i["priority_score"]) if i.get("priority_score") is not None else 0.0), i["id"]),
    )
    lines.extend([
        f"## Ready Queue (Pickable — {len(ready_items)} / {cap})",
        "",
    ])
    if ready_items:
        lines.extend([
            "| ID | Idea | Category | Score | Effort | OSS | Related Articles | Updated |",
            "| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- |",
        ])
        for item in ready_items:
            lines.append(
                f"| `{item['id']}` | {_idea_cell(item)} | `{item['proposed_category']}` | "
                f"{_score_str(item)} | `{item['effort']}` | `{item['oss_compliance_status']}` | "
                f"{_related_cell(item)} | {item['last_updated']} |"
            )
    else:
        lines.append("*No ideas currently in `ready` status.*")
    lines.append("")

    in_prog_items = sorted((i for i in ideas if i["status"] == "in_progress"), key=lambda i: i["id"])
    lines.extend([f"## In Progress ({len(in_prog_items)})", ""])
    if in_prog_items:
        lines.extend([
            "| ID | Idea | Category | Score | Target Path | Updated |",
            "| :--- | :--- | :--- | :---: | :--- | :--- |",
        ])
        for item in in_prog_items:
            target = f"`articles/{item['proposed_category']}/{item['proposed_slug']}.md`"
            lines.append(
                f"| `{item['id']}` | {_idea_cell(item)} | `{item['proposed_category']}` | "
                f"{_score_str(item)} | {target} | {item['last_updated']} |"
            )
    else:
        lines.append("*No ideas currently in progress.*")
    lines.append("")

    incubating_items = sorted(
        (i for i in ideas if i["status"] == "incubating"),
        key=lambda i: (-(float(i["priority_score"]) if i.get("priority_score") is not None else -1.0), i["id"]),
    )
    lines.extend([f"## Incubating ({len(incubating_items)})", ""])
    if incubating_items:
        lines.extend([
            "| ID | Idea | Category | Score | OSS | Origin | Updated |",
            "| :--- | :--- | :--- | :---: | :--- | :--- | :--- |",
        ])
        for item in incubating_items:
            lines.append(
                f"| `{item['id']}` | {_idea_cell(item)} | `{item['proposed_category']}` | "
                f"{_score_str(item)} | `{item['oss_compliance_status']}` | `{item['origin']}` | {item['last_updated']} |"
            )
    else:
        lines.append("*No ideas currently incubating.*")
    lines.append("")

    inbox_items = sorted((i for i in ideas if i["status"] == "inbox"), key=lambda i: i["id"])
    lines.extend([f"## Inbox ({len(inbox_items)})", ""])
    if inbox_items:
        lines.extend([
            "| ID | Idea | Category | Origin | OSS | Created |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ])
        for item in inbox_items:
            lines.append(
                f"| `{item['id']}` | {_idea_cell(item)} | `{item['proposed_category']}` | "
                f"`{item['origin']}` | `{item['oss_compliance_status']}` | {item['created_date']} |"
            )
    else:
        lines.append("*Inbox is empty.*")
    lines.append("")

    published_items = sorted((i for i in ideas if i["status"] == "published"), key=lambda i: (i["last_updated"], i["id"]), reverse=True)
    lines.extend([f"## Published (Promoted to Articles — {len(published_items)})", ""])
    if published_items:
        lines.extend([
            "| ID | Idea | Category | Score | Published Essay | Promoted |",
            "| :--- | :--- | :--- | :---: | :--- | :--- |",
        ])
        for item in published_items:
            pub_path = item.get("published_article_path") or ""
            pub_cell = f"[{Path(pub_path).stem}](../{pub_path})" if pub_path else "—"
            lines.append(
                f"| `{item['id']}` | {_escape_cell(item['title'])} | `{item['proposed_category']}` | "
                f"{_score_str(item)} | {pub_cell} | {item['last_updated']} |"
            )
    else:
        lines.append("*No ideas promoted to `articles/` yet.*")
    lines.append("")

    closed_items = sorted(
        (i for i in ideas if i["status"] in {"parked", "merged", "rejected"}),
        key=lambda i: (i["status"], i["id"]),
    )
    lines.extend([f"## Parked, Merged & Rejected ({len(closed_items)})", ""])
    if closed_items:
        lines.extend([
            "| ID | Idea | Category | Status | Disposition Reason | Updated |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ])
        for item in closed_items:
            reason = _escape_cell(str(item.get("disposition_reason") or "—"))
            lines.append(
                f"| `{item['id']}` | {_escape_cell(item['title'])} | `{item['proposed_category']}` | "
                f"`{item['status']}` | {reason} | {item['last_updated']} |"
            )
    else:
        lines.append("*No parked, merged, or rejected ideas.*")
    lines.append("")
    return "\n".join(lines)


def save_backlog_and_render(
    repo_root: Path,
    backlog: dict[str, Any],
    dry_run: bool = False,
) -> str:
    """Validate every record, atomically write ideas/backlog.json, and render ideas/README.md."""
    validate_against_schema(backlog, IDEA_BACKLOG_SCHEMA, "backlog")
    for idx, item in enumerate(backlog["ideas"]):
        validate_idea_item_invariants(item, f"$.ideas[{idx}]")

    rendered = render_ideas_readme(backlog)
    if dry_run:
        return rendered

    backlog_path, readme_path = _backlog_paths(repo_root)
    atomic_write_text(backlog_path, json.dumps(backlog, indent=2) + "\n")
    atomic_write_text(readme_path, rendered)
    return rendered


def verify_backlog_integrity(repo_root: Path) -> list[str]:
    """Run deterministic Check 10 integrity checks across ideas/backlog.json, ideas/README.md, and briefs/."""
    errors: list[str] = []
    ideas_dir = repo_root / "ideas"
    if not ideas_dir.is_dir():
        return ["[Check 10] Missing ideas/ directory."]

    for root, dirs, files in os.walk(ideas_dir):
        if not dirs and not files:
            errors.append(f"[Check 10] Empty directory under ideas/: {Path(root).relative_to(repo_root).as_posix()}")

    backlog_path, readme_path = _backlog_paths(repo_root)
    if not backlog_path.is_file():
        errors.append("[Check 10] Missing canonical backlog file: ideas/backlog.json")
        return errors

    try:
        backlog = migrate_schema(json.loads(backlog_path.read_text(encoding="utf-8")))
        validate_against_schema(backlog, IDEA_BACKLOG_SCHEMA, "ideas/backlog.json")
    except (json.JSONDecodeError, SchemaValidationError) as exc:
        errors.append(f"[Check 10] Schema validation failed for ideas/backlog.json: {exc}")
        return errors

    corpus = scan_repo_corpus(repo_root)
    seen_ids: set[str] = set()
    seen_active_slugs: set[str] = set()
    ready_count = 0

    for idx, item in enumerate(backlog["ideas"]):
        try:
            validate_idea_item_invariants(item, f"ideas/backlog.json#ideas[{idx}]")
        except SchemaValidationError as exc:
            errors.append(f"[Check 10] {exc}")
            continue

        iid = item["id"]
        if iid in seen_ids:
            errors.append(f"[Check 10] Duplicate idea ID in ideas/backlog.json: {iid}")
        seen_ids.add(iid)

        status = item["status"]
        if status == "ready":
            ready_count += 1

        slug = item["proposed_slug"]
        if status in {"inbox", "incubating", "ready"}:
            if slug in seen_active_slugs:
                errors.append(f"[Check 10] Duplicate proposed_slug among open ideas: {slug}")
            seen_active_slugs.add(slug)
            if slug in corpus["active_by_slug"]:
                targets = [m["path"] for m in corpus["active_by_slug"][slug]]
                errors.append(
                    f"[Check 10] Open idea {iid} ({status}) proposed_slug {slug!r} collides with active article(s): {targets}"
                )
            if slug in corpus["archive_by_slug"]:
                targets = [m["path"] for m in corpus["archive_by_slug"][slug]]
                errors.append(
                    f"[Check 10] Open idea {iid} ({status}) proposed_slug {slug!r} collides with archived article(s): {targets}"
                )

        for rel in item.get("related_articles", []):
            try:
                rel_abs = safe_repo_path(repo_root, rel)
            except SchemaValidationError as exc:
                errors.append(f"[Check 10] {iid}: {exc}")
                continue
            if not rel_abs.is_file():
                errors.append(f"[Check 10] {iid}: related_articles target does not exist on disk: {rel}")

        brief_path = item.get("brief_path")
        if brief_path:
            try:
                brief_abs = safe_repo_path(repo_root, brief_path)
            except SchemaValidationError as exc:
                errors.append(f"[Check 10] {iid}: {exc}")
            else:
                if not brief_abs.is_file():
                    errors.append(f"[Check 10] {iid}: brief_path does not exist on disk: {brief_path}")

        pub_path = item.get("published_article_path")
        if pub_path and not (repo_root / pub_path).is_file():
            errors.append(f"[Check 10] {iid}: published_article_path does not exist on disk: {pub_path}")

    cap = int(backlog.get("ready_queue_cap", DEFAULT_READY_CAP))
    if ready_count > cap:
        errors.append(f"[Check 10] Ready queue count ({ready_count}) exceeds ready_queue_cap ({cap}).")

    expected_readme = render_ideas_readme(backlog)
    if not readme_path.is_file():
        errors.append("[Check 10] Missing rendered dashboard: ideas/README.md")
    else:
        actual_readme = readme_path.read_text(encoding="utf-8")
        if actual_readme != expected_readme:
            errors.append(
                "[Check 10] ideas/README.md is out of sync with ideas/backlog.json "
                "(run manage_ideas.py --render)."
            )
        for link in extract_markdown_links(actual_readme):
            target = link.split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")) or not target.endswith(".md"):
                continue
            resolved = os.path.normpath(os.path.join(readme_path.parent, target))
            if not os.path.isfile(resolved):
                errors.append(f"[Check 10] Broken relative link in ideas/README.md: {target} -> {resolved}")

    briefs_dir = ideas_dir / "briefs"
    if briefs_dir.is_dir():
        for abs_str in sorted(glob.glob(str(briefs_dir / "**" / "*.md"), recursive=True)):
            bf = Path(abs_str)
            rel_bf = bf.relative_to(repo_root).as_posix()
            if bf.parent != briefs_dir or not KEBAB_MD_RE.match(bf.name):
                errors.append(f"[Check 10] Brief file must live at ideas/briefs/<kebab-case>.md: {rel_bf}")
            for link in extract_markdown_links(bf.read_text(encoding="utf-8")):
                target = link.split("#", 1)[0].strip()
                if not target or target.startswith(("http://", "https://", "mailto:")) or not target.endswith(".md"):
                    continue
                resolved = os.path.normpath(os.path.join(bf.parent, target))
                if not os.path.isfile(resolved):
                    errors.append(f"[Check 10] Broken relative link in {rel_bf}: {target} -> {resolved}")

    return errors


def build_idea_record(
    idea_id: str,
    payload: dict[str, Any],
    today_iso: str,
) -> dict[str, Any]:
    title = str(payload["title"]).strip()
    raw_slug = str(payload.get("proposed_slug") or slugify(title)).strip()
    if not KEBAB_SLUG_RE.match(raw_slug):
        raw_slug = slugify(raw_slug)

    category = str(payload.get("proposed_category", "philosophy")).strip()
    if category not in IDEA_CATEGORIES:
        raise ValueError(f"Invalid proposed_category {category!r}; expected one of {IDEA_CATEGORIES}")

    requires_oss = bool(payload.get("requires_oss_mandate", True))
    oss_status = str(
        payload.get("oss_compliance_status") or ("needs_check" if requires_oss else "not_applicable")
    ).strip()
    if oss_status not in IDEA_OSS_STATUSES:
        raise ValueError(f"Invalid oss_compliance_status {oss_status!r}")

    scores = dict(payload.get("scores") or {})
    priority_score = compute_idea_score(scores) if scores else None
    status = str(payload.get("status") or "inbox").strip()
    if status not in IDEA_STATUSES:
        raise ValueError(f"Invalid status {status!r}")

    origin = str(payload.get("origin") or "manual").strip()
    if origin not in IDEA_ORIGINS:
        raise ValueError(f"Invalid origin {origin!r}")

    effort = str(payload.get("effort") or "standard-essay").strip()
    if effort not in IDEA_EFFORTS:
        raise ValueError(f"Invalid effort {effort!r}")

    pillars = list(payload.get("garden_pillars") or [])
    for p in pillars:
        if p not in IDEA_PILLARS:
            raise ValueError(f"Invalid garden_pillar {p!r}")

    record: dict[str, Any] = {
        "id": idea_id,
        "title": title,
        "proposed_slug": raw_slug,
        "proposed_category": category,
        "thesis": str(payload.get("thesis") or "").strip(),
        "angle": str(payload.get("angle") or "").strip(),
        "origin": origin,
        "source_urls": [str(u).strip() for u in (payload.get("source_urls") or []) if str(u).strip()],
        "outline_points": [str(o).strip() for o in (payload.get("outline_points") or []) if str(o).strip()],
        "related_articles": [str(r).strip().removeprefix("./") for r in (payload.get("related_articles") or []) if str(r).strip()],
        "requires_oss_mandate": requires_oss,
        "oss_compliance_status": oss_status,
        "garden_pillars": pillars,
        "scores": scores,
        "priority_score": priority_score,
        "effort": effort,
        "status": status,
        "created_date": str(payload.get("created_date") or today_iso),
        "last_updated": str(payload.get("last_updated") or today_iso),
        "published_article_path": payload.get("published_article_path"),
        "disposition_reason": payload.get("disposition_reason"),
        "brief_path": payload.get("brief_path"),
    }
    validate_idea_item_invariants(record, f"$.ideas[{idea_id}]")
    return record


def capture_idea(
    repo_root: Path,
    payload: dict[str, Any],
    today_iso: str | None = None,
    allow_overlap: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Capture a new idea into ideas/backlog.json after duplicate & collision checks."""
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "ideas-backlog")
    with lock_ctx:
        backlog = load_backlog(repo_root, create_if_missing=True, today_iso=today)
        title = str(payload.get("title", "")).strip()
        if len(title) < 3:
            raise ValueError("Idea title must be at least 3 characters.")

        proposed_slug = str(payload.get("proposed_slug") or slugify(title)).strip()
        if not KEBAB_SLUG_RE.match(proposed_slug):
            proposed_slug = slugify(proposed_slug)
        proposed_category = str(payload.get("proposed_category") or "philosophy").strip()

        dedup = check_duplicates(repo_root, backlog, title, proposed_slug, proposed_category)
        if dedup["has_slug_collision"]:
            raise ValueError(
                f"Slug collision for {proposed_slug!r}: {dedup['exact_matches']} "
                f"(recommended: {dedup['recommended_action']})"
            )
        if dedup["has_high_overlap"] and not allow_overlap:
            raise ValueError(
                f"High overlap detected for {title!r}: {dedup['similar_matches']} "
                "(pass --allow-overlap or merge/update existing target)"
            )

        idea_id = _next_idea_id(backlog)
        record = build_idea_record(idea_id, {**payload, "proposed_slug": proposed_slug}, today)
        backlog["ideas"].append(record)
        backlog["updated_date"] = today
        demoted = enforce_ready_queue_cap(backlog, today)
        save_backlog_and_render(repo_root, backlog, dry_run=dry_run)
    return {"captured": record, "dedup": dedup, "demoted_ids": demoted}


def ingest_candidates(
    repo_root: Path,
    candidates: list[dict[str, Any]],
    today_iso: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Deduplicate and ingest scout candidates into inbox."""
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "ideas-backlog")
    with lock_ctx:
        backlog = load_backlog(repo_root, create_if_missing=True, today_iso=today)
        added: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []

        for cand in candidates:
            title = str(cand.get("title", "")).strip()
            slug = str(cand.get("proposed_slug") or slugify(title)).strip()
            cat = str(cand.get("proposed_category") or "philosophy").strip()
            dedup = check_duplicates(repo_root, backlog, title, slug, cat)
            if dedup["has_slug_collision"] or dedup["has_high_overlap"]:
                skipped.append({"title": title, "proposed_slug": slug, "dedup": dedup})
                continue

            # Filter related_articles to existing disk files only
            valid_rel = [r for r in cand.get("related_articles", []) if (repo_root / r).is_file()]
            cand_payload = dict(cand)
            cand_payload["related_articles"] = valid_rel
            cand_payload["status"] = "inbox"

            idea_id = _next_idea_id(backlog)
            record = build_idea_record(idea_id, cand_payload, today)
            backlog["ideas"].append(record)
            added.append(record)

        if added:
            backlog["updated_date"] = today
            save_backlog_and_render(repo_root, backlog, dry_run=dry_run)

    return {"added_count": len(added), "skipped_count": len(skipped), "added": added, "skipped": skipped}


def _find_idea(backlog: dict[str, Any], idea_id: str) -> dict[str, Any]:
    for item in backlog["ideas"]:
        if item["id"] == idea_id:
            return item
    raise KeyError(f"Idea ID not found in backlog: {idea_id}")


def update_idea(
    repo_root: Path,
    idea_id: str,
    updates: dict[str, Any],
    today_iso: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Update an existing idea record, recompute score, enforce Invariant 1 & queue cap."""
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "ideas-backlog")
    with lock_ctx:
        backlog = load_backlog(repo_root, create_if_missing=False, today_iso=today)
        existing = _find_idea(backlog, idea_id)

        merged = dict(existing)
        for k, v in updates.items():
            if k in {"id", "created_date"}:
                continue
            merged[k] = v

        old_status = existing["status"]
        new_status = str(merged["status"])
        if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
            raise ValueError(f"Invalid lifecycle transition for {idea_id}: {old_status!r} -> {new_status!r}")

        if merged.get("scores"):
            merged["priority_score"] = compute_idea_score(merged["scores"])
        elif "scores" in updates and not updates["scores"]:
            merged["priority_score"] = None

        # Invariant 1 automatic guard when blocked_proprietary is detected
        if merged.get("oss_compliance_status") == "blocked_proprietary" and new_status in {"ready", "in_progress"}:
            raise SchemaValidationError(
                f"{idea_id}: cannot enter {new_status!r} with oss_compliance_status='blocked_proprietary' (Invariant 1)"
            )

        merged["last_updated"] = str(updates.get("last_updated") or today)
        validate_idea_item_invariants(merged, f"$.ideas[{idea_id}]")

        if merged["status"] in {"inbox", "incubating", "ready"}:
            dedup = check_duplicates(
                repo_root,
                backlog,
                merged["title"],
                merged["proposed_slug"],
                merged["proposed_category"],
                exclude_id=idea_id,
            )
            if dedup["has_slug_collision"]:
                raise ValueError(
                    f"Updated slug {merged['proposed_slug']!r} collides with existing artifact: {dedup['exact_matches']}"
                )

        idx = next(i for i, it in enumerate(backlog["ideas"]) if it["id"] == idea_id)
        backlog["ideas"][idx] = merged
        backlog["updated_date"] = today
        demoted = enforce_ready_queue_cap(backlog, today)
        save_backlog_and_render(repo_root, backlog, dry_run=dry_run)
        updated_record = backlog["ideas"][idx]
    return {"updated": updated_record, "demoted_ids": demoted}


def pick_idea(
    repo_root: Path,
    idea_id: str,
    today_iso: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Explicit human pick gate: transitions ready -> in_progress and emits IDEA_PICK_HANDOFF_SCHEMA."""
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "ideas-backlog")
    with lock_ctx:
        backlog = load_backlog(repo_root, create_if_missing=False, today_iso=today)
        item = _find_idea(backlog, idea_id)

        if item["status"] != "ready" and not (force and item["status"] == "in_progress"):
            raise ValueError(
                f"Cannot pick {idea_id}: expected status 'ready' (or 'in_progress' with --force), got {item['status']!r}"
            )

        validate_idea_item_invariants(item, f"$.ideas[{idea_id}]")
        if item["status"] == "ready":
            item["status"] = "in_progress"
            item["last_updated"] = today
            backlog["updated_date"] = today
            save_backlog_and_render(repo_root, backlog, dry_run=dry_run)

    handoff: dict[str, Any] = {
        "idea_id": item["id"],
        "title": item["title"],
        "proposed_slug": item["proposed_slug"],
        "proposed_category": item["proposed_category"],
        "thesis": item["thesis"],
        "angle": item["angle"],
        "effort": item["effort"],
        "outline_points": list(item["outline_points"]),
        "related_articles": list(item["related_articles"]),
        "requires_oss_mandate": bool(item["requires_oss_mandate"]),
        "source_urls": list(item["source_urls"]),
        "brief_path": item.get("brief_path"),
    }
    validate_against_schema(handoff, IDEA_PICK_HANDOFF_SCHEMA, "idea_pick_handoff")
    return handoff


def mark_published(
    repo_root: Path,
    idea_id: str,
    article_path: str,
    today_iso: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Transition in_progress -> published after create_article + reconcile_indexes pass."""
    rel_path = article_path.strip().removeprefix("./")
    abs_article = safe_repo_path(repo_root, rel_path)
    if not abs_article.is_file():
        raise FileNotFoundError(f"Published article does not exist on disk: {abs_article}")
    return update_idea(
        repo_root,
        idea_id,
        {"status": "published", "published_article_path": rel_path},
        today_iso=today_iso,
        dry_run=dry_run,
    )


def set_disposition(
    repo_root: Path,
    idea_id: str,
    status: str,
    reason: str,
    blocked_proprietary: bool = False,
    today_iso: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if status not in {"parked", "merged", "rejected"}:
        raise ValueError(f"Unsupported disposition status: {status!r}")
    if not reason.strip():
        raise ValueError("Disposition requires a non-empty --reason.")
    updates: dict[str, Any] = {"status": status, "disposition_reason": reason.strip()}
    if blocked_proprietary:
        updates["oss_compliance_status"] = "blocked_proprietary"
    return update_idea(repo_root, idea_id, updates, today_iso=today_iso, dry_run=dry_run)


def list_ideas(
    repo_root: Path,
    status: str | None = None,
    category: str | None = None,
    effort: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    """Return filtered, priority-ranked ideas plus dynamic >60-day staleness flags."""
    ref_date = datetime.strptime(_today_iso(as_of), "%Y-%m-%d").date()
    backlog = load_backlog(repo_root, create_if_missing=False)
    filtered: list[dict[str, Any]] = []
    for item in backlog["ideas"]:
        if status and item["status"] != status:
            continue
        if category and item["proposed_category"] != category:
            continue
        if effort and item["effort"] != effort:
            continue
        updated_dt = datetime.strptime(item["last_updated"], "%Y-%m-%d").date()
        age_days = (ref_date - updated_dt).days
        is_stale = item["status"] in {"inbox", "incubating"} and age_days > STALE_DAYS_THRESHOLD
        enriched = dict(item)
        enriched["age_days"] = age_days
        enriched["is_stale"] = is_stale
        filtered.append(enriched)

    filtered.sort(
        key=lambda i: (
            -(float(i["priority_score"]) if i.get("priority_score") is not None else -1.0),
            i["id"],
        )
    )
    return {
        "as_of": ref_date.isoformat(),
        "count": len(filtered),
        "stale_count": sum(1 for i in filtered if i["is_stale"]),
        "ideas": filtered,
    }


def build_triage_report(repo_root: Path, as_of: str | None = None) -> dict[str, Any]:
    """Compute dynamic >60-day staleness & readiness gaps for inbox/incubating items."""
    ref_date = datetime.strptime(_today_iso(as_of), "%Y-%m-%d").date()
    backlog = load_backlog(repo_root, create_if_missing=False)
    stale_items: list[dict[str, Any]] = []
    needs_oss_check: list[str] = []
    needs_scoring: list[str] = []

    for item in backlog["ideas"]:
        if item["status"] not in {"inbox", "incubating"}:
            continue
        updated_dt = datetime.strptime(item["last_updated"], "%Y-%m-%d").date()
        age_days = (ref_date - updated_dt).days
        if age_days > STALE_DAYS_THRESHOLD:
            stale_items.append({"id": item["id"], "title": item["title"], "status": item["status"], "age_days": age_days})
        if item["requires_oss_mandate"] and item["oss_compliance_status"] == "needs_check":
            needs_oss_check.append(item["id"])
        if item["priority_score"] is None:
            needs_scoring.append(item["id"])

    return {
        "as_of": ref_date.isoformat(),
        "stale_threshold_days": STALE_DAYS_THRESHOLD,
        "stale_items": stale_items,
        "needs_oss_check": needs_oss_check,
        "needs_scoring": needs_scoring,
    }


def _run_self_test() -> None:
    """Run exhaustive offline unit tests in a temporary directory."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        (root / "articles" / "testing").mkdir(parents=True, exist_ok=True)
        (root / "articles" / "devops").mkdir(parents=True, exist_ok=True)
        (root / "archive" / "cloud-native").mkdir(parents=True, exist_ok=True)
        (root / "reviews").mkdir(parents=True, exist_ok=True)
        (root / ".agent" / "skills" / "curate_ideas").mkdir(parents=True, exist_ok=True)

        (root / "README.md").write_text("# ThoughtsInWords\n", encoding="utf-8")
        (root / "articles" / "README.md").write_text("# Articles\n", encoding="utf-8")
        (root / "reviews" / "README.md").write_text("# Reviews\n", encoding="utf-8")
        (root / "archive" / "README.md").write_text("# Archive\n", encoding="utf-8")
        (root / ".agent" / "skills" / "curate_ideas" / "SKILL.md").write_text("# Curate Ideas\n", encoding="utf-8")

        existing_art = root / "articles" / "testing" / "existing-testing-guide.md"
        existing_art.write_text("# Existing Testing Guide\n\n**Date:** November 10, 2026\n", encoding="utf-8")
        archived_art = root / "archive" / "cloud-native" / "retired-sandbox.md"
        archived_art.write_text("# Retired Sandbox\n\n**Date:** July 20, 2026\n", encoding="utf-8")

        # 1. Capture new idea
        res1 = capture_idea(
            root,
            {
                "title": "Property Based OpenAPI Fuzzing",
                "proposed_category": "testing",
                "thesis": "Fuzzing OpenAPI schemas with Hypothesis and Schemathesis catches edge-case drift.",
                "angle": "Bridges design-first OpenAPI specs and testing.",
                "origin": "manual",
                "outline_points": ["Schema drift problem", "Pure OSS Schemathesis pipeline"],
                "related_articles": ["articles/testing/existing-testing-guide.md"],
                "requires_oss_mandate": True,
                "oss_compliance_status": "verified",
                "garden_pillars": ["gaps-and-craft", "digital-sovereignty-oss"],
            },
            today_iso="2026-09-01",
        )
        assert res1["captured"]["id"] == "IDEA-001"
        assert verify_backlog_integrity(root) == []

        # 2. Negative dedup test: slug collision with active article & archived article must fail
        try:
            capture_idea(
                root,
                {"title": "Existing Testing Guide", "proposed_slug": "existing-testing-guide", "proposed_category": "testing"},
                today_iso="2026-09-01",
            )
            raise AssertionError("Expected ValueError on active article slug collision")
        except ValueError:
            pass

        try:
            capture_idea(
                root,
                {"title": "Retired Sandbox", "proposed_slug": "retired-sandbox", "proposed_category": "cloud-native"},
                today_iso="2026-09-01",
            )
            raise AssertionError("Expected ValueError on archived article slug collision")
        except ValueError:
            pass

        # 3. Dynamic >60d staleness check WITHOUT breaking pure render_ideas_readme() determinism
        backlog_now = load_backlog(root)
        readme_snapshot_1 = (root / "ideas" / "README.md").read_text(encoding="utf-8")
        triage = build_triage_report(root, as_of="2026-12-05")
        assert len(triage["stale_items"]) == 1 and triage["stale_items"][0]["id"] == "IDEA-001"
        assert render_ideas_readme(backlog_now) == readme_snapshot_1

        # 4. Invariant 1 gate: blocked_proprietary cannot enter ready
        try:
            update_idea(
                root,
                "IDEA-001",
                {
                    "status": "ready",
                    "oss_compliance_status": "blocked_proprietary",
                    "scores": {k: 9.0 for k in IDEA_SCORE_WEIGHTS},
                },
                today_iso="2026-12-05",
            )
            raise AssertionError("Expected SchemaValidationError when blocked_proprietary promotes to ready")
        except SchemaValidationError:
            pass

        # 5. Enrich & promote IDEA-001 to ready
        upd = update_idea(
            root,
            "IDEA-001",
            {
                "status": "ready",
                "oss_compliance_status": "verified",
                "scores": {
                    "garden_pillar_alignment": 8.5,
                    "novelty_non_overlap": 9.0,
                    "invariant1_oss_readiness": 10.0,
                    "cross_link_trail_leverage": 9.0,
                    "evergreen_durability": 8.5,
                    "scope_source_readiness": 8.5,
                },
            },
            today_iso="2026-12-05",
        )
        assert upd["updated"]["priority_score"] == 8.9
        assert verify_backlog_integrity(root) == []

        # 6. Soft ready queue cap (15): add 15 more ready ideas (total 16) -> 1 lowest demoted to parked
        cap_topics = [
            "Zero Copy Ring Buffers",
            "Deterministic State Machines",
            "BGP Anycast Failover",
            "Merkle Tree Syncing",
            "Lockless Work Stealing",
            "Rootless Container Namespaces",
            "Structured Concurrency Scopes",
            "Columnar Parquet Pruning",
            "Raft Quorum Reads",
            "Idempotency Key Storage",
            "BPF Socket Filtering",
            "Consistent Hash Rings",
            "CRDT Conflict Merging",
            "Vector Clock Ordering",
            "Ephemeral MicroVM Booting",
        ]
        for idx, topic_title in enumerate(cap_topics, start=2):
            cap_res = capture_idea(
                root,
                {
                    "title": topic_title,
                    "proposed_category": "devops",
                    "thesis": "Synthetic thesis for testing soft ready queue cap enforcement cleanly.",
                    "angle": "Synthetic test angle.",
                    "origin": "garden_gap",
                    "outline_points": ["Point A", "Point B"],
                    "related_articles": ["articles/testing/existing-testing-guide.md"],
                    "requires_oss_mandate": False,
                    "oss_compliance_status": "not_applicable",
                    "garden_pillars": ["gaps-and-craft"],
                    "scores": {k: 8.0 for k in IDEA_SCORE_WEIGHTS}
                    if idx > 2
                    else {
                        "garden_pillar_alignment": 7.5,
                        "novelty_non_overlap": 7.5,
                        "invariant1_oss_readiness": 7.5,
                        "cross_link_trail_leverage": 7.5,
                        "evergreen_durability": 7.5,
                        "scope_source_readiness": 7.5,
                    },
                    "status": "ready",
                },
                today_iso="2026-12-05",
            )
        assert "IDEA-002" in cap_res["demoted_ids"]
        assert _find_idea(load_backlog(root), "IDEA-002")["status"] == "parked"
        assert verify_backlog_integrity(root) == []

        # 7. Closed-loop pick -> create -> mark-published
        handoff = pick_idea(root, "IDEA-001", today_iso="2026-12-05")
        assert handoff["idea_id"] == "IDEA-001"
        assert _find_idea(load_backlog(root), "IDEA-001")["status"] == "in_progress"
        new_art_rel = f"articles/{handoff['proposed_category']}/{handoff['proposed_slug']}.md"
        (root / new_art_rel).write_text("# Property Based OpenAPI Fuzzing\n\n**Date:** December 5, 2026\n", encoding="utf-8")
        # Even while in_progress with file on disk, Check 10 must pass (no collision race!)
        assert verify_backlog_integrity(root) == []
        pub_res = mark_published(root, "IDEA-001", new_art_rel, today_iso="2026-12-05")
        assert pub_res["updated"]["status"] == "published"
        assert verify_backlog_integrity(root) == []

        # 8. Negative Check 10 test: manual README drift must be caught
        readme_p = root / "ideas" / "README.md"
        readme_p.write_text(readme_p.read_text(encoding="utf-8") + "\nManual drift\n", encoding="utf-8")
        drift_errs = verify_backlog_integrity(root)
        assert any("out of sync" in err for err in drift_errs), f"Expected drift error, got {drift_errs}"

        # 9. Sanitization & traversal checks
        assert _escape_cell("Title | One\n## Bad <script>x</script>") == "Title \\| One ## Bad x"
        try:
            mark_published(root, "IDEA-001", "../../etc/passwd", today_iso="2026-12-05")
            raise AssertionError("Expected SchemaValidationError on path traversal in mark_published")
        except SchemaValidationError:
            pass

        # 10. P2-3: Forward schema migration dispatcher checks
        v1_sample = create_empty_backlog("2026-12-05")
        assert migrate_schema(v1_sample) is v1_sample

        def _migrate_v1_to_v2(doc: dict[str, Any]) -> dict[str, Any]:
            doc["migrated_marker"] = True
            return doc

        v2_migrated = migrate_schema(v1_sample, target_version=2, migrations={1: _migrate_v1_to_v2})
        assert v2_migrated["schema_version"] == 2 and v2_migrated["migrated_marker"] is True
        assert v1_sample["schema_version"] == 1 and "migrated_marker" not in v1_sample

        try:
            migrate_schema({"schema_version": 99, "ideas": []}, target_version=1)
            raise AssertionError("Expected SchemaValidationError for unsupported future schema_version")
        except SchemaValidationError:
            pass
        try:
            migrate_schema(v1_sample, target_version=2, migrations={})
            raise AssertionError("Expected SchemaValidationError for missing migration hop")
        except SchemaValidationError:
            pass
        for bad_ver in (0, True, "1"):
            try:
                migrate_schema({"schema_version": bad_ver, "ideas": []})
                raise AssertionError(f"Expected SchemaValidationError for invalid schema_version: {bad_ver!r}")
            except SchemaValidationError:
                pass

    print(
        "✅ manage_ideas.py self-test passed (capture, active/archive dedup, >60d staleness, "
        "pure README determinism, Invariant 1 guard, ready cap 15 auto-demotion, pick->publish, migrate_schema & Check 10 verified)."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Single-writer File-Over-App idea backlog manager.")
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT, help="Repository root path.")
    parser.add_argument("--today", help="Optional ISO YYYY-MM-DD override for deterministic operations.")
    parser.add_argument("--as-of", help="Optional ISO YYYY-MM-DD reference date for --list / --triage-report.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview without writing disk.")

    parser.add_argument("--self-test", action="store_true", help="Run offline unit self-test suite.")
    parser.add_argument("--verify", action="store_true", help="Run Check 10 idea backlog integrity checks.")
    parser.add_argument("--render", action="store_true", help="Re-render ideas/README.md from ideas/backlog.json.")

    parser.add_argument("--capture", action="store_true", help="Capture a new idea into inbox.")
    parser.add_argument("--capture-json", help="JSON object payload for capturing an idea.")
    parser.add_argument("--title", help="Idea title (with --capture).")
    parser.add_argument("--slug", help="Proposed kebab-case slug (with --capture).")
    parser.add_argument("--category", choices=IDEA_CATEGORIES, help="Target category (with --capture).")
    parser.add_argument("--thesis", default="", help="1-2 sentence thesis (with --capture).")
    parser.add_argument("--angle", default="", help="Why this fits ThoughtsInWords (with --capture).")
    parser.add_argument("--origin", choices=IDEA_ORIGINS, default="manual", help="Idea origin (with --capture).")
    parser.add_argument("--effort", choices=IDEA_EFFORTS, default="standard-essay", help="Effort tier.")
    parser.add_argument("--source-url", action="append", default=[], help="Source URL (repeatable).")
    parser.add_argument("--related", action="append", default=[], help="Related article repo-relative path (repeatable).")
    parser.add_argument("--pillar", action="append", default=[], help="Garden pillar ID (repeatable).")
    parser.add_argument("--no-oss", action="store_true", help="Mark requires_oss_mandate=False (not_applicable).")
    parser.add_argument("--allow-overlap", action="store_true", help="Allow capture despite title similarity overlap.")

    parser.add_argument("--ingest-candidates", help="JSON array string or path to JSON file of IDEA_CANDIDATE_SCHEMA items.")
    parser.add_argument("--update", metavar="IDEA_ID", help="Update an existing idea ID.")
    parser.add_argument("--payload", help="JSON object payload for --update.")

    parser.add_argument("--list", action="store_true", help="List backlog ideas.")
    parser.add_argument("--status", choices=IDEA_STATUSES, help="Filter --list by status.")
    parser.add_argument("--show-stale", action="store_true", help="Filter --list to >60d stale inbox/incubating ideas.")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Output format for --list.")
    parser.add_argument("--triage-report", action="store_true", help="Print dynamic >60d staleness & triage gaps.")

    parser.add_argument("--pick", metavar="IDEA_ID", help="Promote ready idea to in_progress and emit handoff JSON.")
    parser.add_argument("--force", action="store_true", help="Allow --pick when already in_progress.")
    parser.add_argument("--mark-published", metavar="IDEA_ID", help="Mark an in_progress idea as published.")
    parser.add_argument("--article-path", help="Repo-relative path of published article for --mark-published.")

    parser.add_argument("--park", metavar="IDEA_ID", help="Park an idea with --reason.")
    parser.add_argument("--merge", metavar="IDEA_ID", help="Mark an idea merged (use update_article) with --reason.")
    parser.add_argument("--reject", metavar="IDEA_ID", help="Reject an idea with --reason.")
    parser.add_argument("--reason", help="Disposition reason for --park / --merge / --reject.")
    parser.add_argument("--blocked-proprietary", action="store_true", help="Set oss_compliance_status='blocked_proprietary' on --reject.")

    args = parser.parse_args()
    repo_root = args.repo_root.resolve()

    if args.self_test:
        _run_self_test()
        return 0

    if args.verify:
        errs = verify_backlog_integrity(repo_root)
        if errs:
            for e in errs:
                print(e, file=sys.stderr)
            return 1
        backlog = load_backlog(repo_root)
        ready_cnt = sum(1 for i in backlog["ideas"] if i["status"] == "ready")
        pub_cnt = sum(1 for i in backlog["ideas"] if i["status"] == "published")
        print(
            f"✅ Idea backlog verified ({len(backlog['ideas'])} ideas: "
            f"{ready_cnt} ready, {pub_cnt} published, 0 collisions, 0 drift)."
        )
        return 0

    if args.render:
        backlog = load_backlog(repo_root)
        save_backlog_and_render(repo_root, backlog, dry_run=args.dry_run)
        print(f"Rendered ideas/README.md from ideas/backlog.json ({len(backlog['ideas'])} ideas).")
        return 0

    if args.capture or args.capture_json:
        if args.capture_json:
            payload = json.loads(args.capture_json)
        else:
            if not args.title or not args.category:
                parser.error("--capture requires --title and --category (or use --capture-json).")
            payload = {
                "title": args.title,
                "proposed_slug": args.slug or slugify(args.title),
                "proposed_category": args.category,
                "thesis": args.thesis,
                "angle": args.angle,
                "origin": "url" if args.source_url and args.origin == "manual" else args.origin,
                "source_urls": args.source_url,
                "related_articles": args.related,
                "garden_pillars": args.pillar,
                "effort": args.effort,
                "requires_oss_mandate": not args.no_oss,
                "oss_compliance_status": "not_applicable" if args.no_oss else "needs_check",
            }
        res = capture_idea(
            repo_root,
            payload,
            today_iso=args.today,
            allow_overlap=args.allow_overlap,
            dry_run=args.dry_run,
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.ingest_candidates:
        raw = args.ingest_candidates.strip()
        if Path(raw).is_file():
            cands = json.loads(Path(raw).read_text(encoding="utf-8"))
        else:
            cands = json.loads(raw)
        res = ingest_candidates(repo_root, cands, today_iso=args.today, dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0

    if args.update:
        if not args.payload:
            parser.error("--update requires --payload '<json>'.")
        res = update_idea(
            repo_root,
            args.update,
            json.loads(args.payload),
            today_iso=args.today,
            dry_run=args.dry_run,
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.list:
        res = list_ideas(
            repo_root,
            status=args.status,
            category=args.category,
            effort=args.effort if args.effort != "standard-essay" or "--effort" in sys.argv else None,
            as_of=args.as_of or args.today,
        )
        if args.show_stale:
            res["ideas"] = [i for i in res["ideas"] if i["is_stale"]]
            res["count"] = len(res["ideas"])
        if args.format == "json":
            print(json.dumps(res, indent=2))
        else:
            print(f"# Ideas ({res['count']} matching, {res['stale_count']} stale as of {res['as_of']})\n")
            for item in res["ideas"]:
                sc = f"{item['priority_score']:.1f}" if item["priority_score"] is not None else "—"
                stale_tag = " [STALE >60d]" if item["is_stale"] else ""
                print(
                    f"- `{item['id']}` [{item['status']}] ({item['proposed_category']}, score={sc}, "
                    f"effort={item['effort']}, oss={item['oss_compliance_status']}){stale_tag}: {item['title']}"
                )
        return 0

    if args.triage_report:
        print(json.dumps(build_triage_report(repo_root, as_of=args.as_of or args.today), indent=2))
        return 0

    if args.pick:
        handoff = pick_idea(repo_root, args.pick, today_iso=args.today, force=args.force, dry_run=args.dry_run)
        print(json.dumps(handoff, indent=2))
        return 0

    if args.mark_published:
        if not args.article_path:
            parser.error("--mark-published requires --article-path.")
        res = mark_published(repo_root, args.mark_published, args.article_path, today_iso=args.today, dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0

    if args.park or args.merge or args.reject:
        target_id = args.park or args.merge or args.reject
        disp_status = "parked" if args.park else ("merged" if args.merge else "rejected")
        if not args.reason:
            parser.error(f"--{disp_status.rstrip('ed')} requires --reason.")
        res = set_disposition(
            repo_root,
            target_id,
            disp_status,
            args.reason,
            blocked_proprietary=args.blocked_proprietary,
            today_iso=args.today,
            dry_run=args.dry_run,
        )
        print(json.dumps(res, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
