#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Deterministic pre-scanner & single-writer File-Over-App triage ledger engine (Option T3).

Manages `triage/queue.json` (canonical JSON Schema-validated source of truth) and
deterministically renders `triage/README.md` without LLM arithmetic or clock drift.

Usage:
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --scan
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --list --status queued
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --pick TRIAGE-001
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --exempt TRIAGE-035 --reason "..."
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --defer TRIAGE-015 --reason "..."
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --resolve TRIAGE-001 --resolution-ref archive/ai/antigravity-with-stitch.md
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --verify
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/manage_triage.py --self-test
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import glob
import hashlib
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

CURRENT_SCHEMA_VERSION = 1
SCHEMA_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}

from schemas import (  # noqa: E402
    SchemaValidationError,
    TRIAGE_CATEGORIES,
    TRIAGE_DISPOSITIONS,
    TRIAGE_PICK_HANDOFF_SCHEMA,
    TRIAGE_QUEUE_SCHEMA,
    TRIAGE_STATUSES,
    TRIAGE_VERDICT_SCHEMA,
    atomic_write_text,
    compute_triage_score,
    extract_markdown_links,
    repo_write_lock,
    safe_repo_path,
    sanitize_inline_markdown,
    validate_against_schema,
    validate_triage_item_invariants,
)

DISPOSITION_TO_SKILL: dict[str, str | None] = {
    "supersede": "retire_article",
    "archive": "retire_article",
    "consolidate": "update_article + retire_article",
    "rewrite": "review_article",
    "metadata_hygiene": "update_article",
    "exempt": None,
}

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "detected": {"detected", "triaged", "queued", "exempt", "deferred"},
    "triaged": {"triaged", "queued", "exempt", "deferred", "in_progress"},
    "queued": {"queued", "in_progress", "exempt", "deferred", "detected", "resolved"},
    "in_progress": {"in_progress", "resolved", "queued", "deferred", "exempt"},
    "resolved": {"resolved"},
    "exempt": {"exempt", "detected"},
    "deferred": {"deferred", "queued", "detected"},
}

ACTIONABLE_SIGNALS: frozenset[str] = frozenset(
    {
        "missing_date",
        "iso_date_format",
        "yaml_frontmatter",
        "llm_chat_leak",
        "broken_or_missing_h1",
        "duplicate_h1",
        "wrong_related_heading",
        "oss_title_hit",
        "paid_tier_mention",
        "thin_stub",
        "year_stamped_slug",
        "title_overlap",
    }
)

PREAMBLE_LEAK_RE = re.compile(
    r"^(?:here[’']s a suggested|here[’']s a step-by-step|here is a reorganized|sure,\s*here)",
    flags=re.IGNORECASE,
)
FOLLOWUP_LEAK_RE = re.compile(
    r"(?:would you like me to|let me know if you[’']d like|let me know if you want|if you[’']d like,\s*i can)",
    flags=re.IGNORECASE,
)
LONG_DATE_RE = re.compile(r"^\*\*Date:\*\*\s*([A-Za-z]+ \d{1,2}, \d{4})\s*$", flags=re.MULTILINE)
ISO_DATE_RE = re.compile(r"^\*\*Date:\*\*\s*\d{4}-\d{2}-\d{2}\s*$", flags=re.MULTILINE)
OSS_TITLE_RE = re.compile(
    r"\b(?:google\s+stitch|google\s+password|scribd|clopus|claude|irctc|typora|burp|"
    r"taskade|basecoat|vercel|sarvam|notepad|antigravity|figma|chatgpt|openai|anthropic|"
    r"notion|linear|jira)\b",
    flags=re.IGNORECASE,
)
PAID_TIER_RE = re.compile(
    r"\b(?:freemium|paid\s+tier|pro\s+tier|enterprise\s+plan|subscription\s+only|"
    r"closed[- ]source|proprietary|api[- ]only)\b",
    flags=re.IGNORECASE,
)
STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "the",
        "for",
        "of",
        "in",
        "to",
        "with",
        "vs",
        "on",
        "how",
        "why",
        "guide",
        "overview",
        "summary",
        "open",
        "source",
        "using",
        "your",
    }
)

BUCKET_META: list[tuple[str, str, str, str]] = [
    (
        "supersede",
        "1. Supersede (Pure-OSS Replacement)",
        "Core premise depends on proprietary, SaaS, or closed-source systems; replace with pure open-source equivalents under Invariant 1 & Invariant 5. *(Default skill: `retire_article` (`mode=\"supersede\"`))*",
        "`retire_article` (`mode=\"supersede\"`)",
    ),
    (
        "archive",
        "2. Archive Outright (Retire Without Replacement)",
        "Raw LLM chat pastes, ephemeral year-stamped commercial listicles, or non-evergreen content retired cleanly into `archive/`. *(Default skill: `retire_article` (`mode=\"archive\"`))*",
        "`retire_article` (`mode=\"archive\"`)",
    ),
    (
        "consolidate",
        "3. Consolidate / Merge & Supersede",
        "Same-day redundant guides or overlapping arcs requiring consolidation into a single canonical article (or explicit `exempt` decision). *(Default skill: `update_article` + `retire_article`)*",
        "`update_article` + `retire_article`",
    ),
    (
        "rewrite",
        "4. Deep Rewrite / Remediation (Keep Slug)",
        "Substantive slugs degraded by partial Invariant 1 violations (paid/open-core tiers), LLM chat leaks, broken H1s, or thin `<450w` stubs. *(Default skill: `review_article`)*",
        "`review_article`",
    ),
    (
        "metadata_hygiene",
        "5. Batch Metadata & Format Hygiene",
        "Remaining undated articles (`git log` creation date backfill), ISO dates, YAML frontmatter, and format standardization. *(Default skill: `update_article` / `simplify_article`)*",
        "`update_article` / `simplify_article`",
    ),
]


def _today_iso(override: str | None = None) -> str:
    if override:
        datetime.strptime(override, "%Y-%m-%d")
        return override
    return date.today().isoformat()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_code(text: str) -> str:
    cleaned = re.sub(
        r"^[ \t]*`{3,}[^\n]*\n.*?^[ \t]*`{3,}[ \t]*$",
        "",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    cleaned = re.sub(
        r"^[ \t]*~{3,}[^\n]*\n.*?^[ \t]*~{3,}[ \t]*$",
        "",
        cleaned,
        flags=re.MULTILINE | re.DOTALL,
    )
    return re.sub(r"`[^`\n]+`", "", cleaned)


def _escape_cell(text: str) -> str:
    return sanitize_inline_markdown(text).replace("|", "\\|")


def _queue_paths(repo_root: Path) -> tuple[Path, Path]:
    triage_dir = repo_root / "triage"
    return triage_dir / "queue.json", triage_dir / "README.md"


def migrate_schema(
    data: dict[str, Any],
    target_version: int = CURRENT_SCHEMA_VERSION,
    migrations: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Forward-migrate a triage queue payload to target_version before Draft-07 validation."""
    if not isinstance(data, dict):
        raise SchemaValidationError(f"triage/queue.json: expected JSON object, got {type(data).__name__}")
    raw_version = data.get("schema_version")
    if isinstance(raw_version, bool) or not isinstance(raw_version, int) or raw_version < 1:
        raise SchemaValidationError(
            f"triage/queue.json: invalid schema_version {raw_version!r}; expected positive integer."
        )
    if raw_version > target_version:
        raise SchemaValidationError(
            f"triage/queue.json: unsupported future schema_version {raw_version} (max supported: {target_version})."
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
                f"triage/queue.json: missing schema migration handler from v{version} to v{version + 1}."
            )
        migrated = step(migrated)
        version += 1
        migrated["schema_version"] = version
    return migrated


def create_empty_queue(today_iso: str | None = None) -> dict[str, Any]:
    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "updated_date": _today_iso(today_iso),
        "corpus_snapshot": {
            "active_articles": 0,
            "reviewed_articles": 0,
            "archived_articles": 0,
            "missing_related_articles": 0,
        },
        "items": [],
        "related_articles_backlog": [],
    }


def load_queue(repo_root: Path, create_if_missing: bool = False, today_iso: str | None = None) -> dict[str, Any]:
    queue_path, _ = _queue_paths(repo_root)
    if not queue_path.is_file():
        if create_if_missing:
            return create_empty_queue(today_iso)
        raise FileNotFoundError(f"Missing triage queue file: {queue_path}")
    data = migrate_schema(json.loads(queue_path.read_text(encoding="utf-8")))
    validate_against_schema(data, TRIAGE_QUEUE_SCHEMA, "triage/queue.json")
    return data


def _next_triage_id(queue: dict[str, Any]) -> str:
    max_num = 0
    for item in queue.get("items", []):
        m = re.match(r"^TRIAGE-(\d+)$", str(item.get("id", "")))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"TRIAGE-{max_num + 1:03d}"


def _tokenize_title(title: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]+", title.lower()) if len(tok) > 1 and tok not in STOPWORDS}


def _extract_title_and_signals(
    rel_path: str,
    text: str,
    inbound_count: int,
    has_review: bool,
) -> tuple[str, int, list[str]]:
    cleaned_fenced = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    word_count = len(text.split())
    head = text[:2000]

    h1s = re.findall(r"^#\s+(.+?)\s*$", cleaned_fenced, flags=re.MULTILINE)
    stem_title = Path(rel_path).stem.replace("-", " ").title()
    title = h1s[0].strip() if h1s else stem_title
    if title.startswith("##"):
        title = title.lstrip("# ").strip() or stem_title

    signals: list[str] = []

    if text.startswith("---\n") or text.startswith("---\r\n"):
        signals.append("yaml_frontmatter")

    has_iso_date = bool(ISO_DATE_RE.search(head))
    has_long_date = False
    date_m = LONG_DATE_RE.search(head)
    if date_m:
        try:
            datetime.strptime(date_m.group(1).strip(), "%B %d, %Y")
            has_long_date = True
        except ValueError:
            has_long_date = False

    if has_iso_date:
        signals.append("iso_date_format")
    elif not has_long_date:
        signals.append("missing_date")

    # Preamble leaks: check ONLY top 3 non-empty lines before any '# ' H1
    non_empty_before_h1: list[str] = []
    for raw_line in cleaned_fenced.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith("# "):
            break
        non_empty_before_h1.append(stripped)
        if len(non_empty_before_h1) >= 3:
            break

    has_preamble_leak = any(PREAMBLE_LEAK_RE.search(ln) for ln in non_empty_before_h1)
    has_followup_leak = bool(FOLLOWUP_LEAK_RE.search(cleaned_fenced))
    if has_preamble_leak or has_followup_leak:
        signals.append("llm_chat_leak")

    if len(h1s) == 0 or re.search(r"^#\s+##", cleaned_fenced, flags=re.MULTILINE):
        signals.append("broken_or_missing_h1")
    elif len(h1s) > 1:
        signals.append("duplicate_h1")

    if re.search(r"^##\s+Related\s*$", cleaned_fenced, flags=re.MULTILINE):
        signals.append("wrong_related_heading")

    if not re.search(r"^##\s+Related Articles\s*$", cleaned_fenced, flags=re.MULTILINE):
        signals.append("missing_related_articles")

    if not re.search(r"^##\s+Changelog\s*$", cleaned_fenced, flags=re.MULTILINE):
        signals.append("missing_changelog")

    has_scope_note = "Scope & Licensing Note:" in text
    if not has_scope_note:
        signals.append("missing_scope_note")

    if not re.search(r"https?://", text):
        signals.append("zero_external_refs")

    if inbound_count == 0:
        signals.append("orphan_inbound_links")

    if word_count < 450 and not has_review:
        signals.append("thin_stub")

    if re.search(r"(?:^|-)202[4-6](?:-|$)", Path(rel_path).stem):
        signals.append("year_stamped_slug")

    if not has_scope_note:
        title_or_slug = f"{title} {Path(rel_path).stem.replace('-', ' ')}"
        if OSS_TITLE_RE.search(title_or_slug):
            signals.append("oss_title_hit")
        if PAID_TIER_RE.search(cleaned_fenced):
            signals.append("paid_tier_mention")

    return title, word_count, sorted(set(signals))


def scan_articles(
    repo_root: Path,
    today_iso: str | None = None,
    force_rescan: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Deterministically sweep articles/ and update triage/queue.json + triage/README.md."""
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "triage-queue")
    with lock_ctx:
        return _scan_articles_locked(repo_root, today, force_rescan=force_rescan, dry_run=dry_run)


def _scan_articles_locked(
    repo_root: Path,
    today: str,
    force_rescan: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    queue = load_queue(repo_root, create_if_missing=True, today_iso=today)

    articles_dir = repo_root / "articles"
    article_files = (
        sorted(
            Path(p)
            for p in glob.glob(str(articles_dir / "**" / "*.md"), recursive=True)
            if Path(p).relative_to(repo_root).as_posix() not in {"articles/README.md", "articles/CHANGELOG.md"}
        )
        if articles_dir.is_dir()
        else []
    )

    reviews_dir = repo_root / "reviews"
    review_files = (
        sorted(
            Path(p).relative_to(repo_root).as_posix()
            for p in glob.glob(str(reviews_dir / "**" / "*.md"), recursive=True)
            if Path(p).relative_to(repo_root).as_posix() != "reviews/README.md"
        )
        if reviews_dir.is_dir()
        else []
    )

    archive_dir = repo_root / "archive"
    archived_files = (
        sorted(
            Path(p).relative_to(repo_root).as_posix()
            for p in glob.glob(str(archive_dir / "**" / "*.md"), recursive=True)
            if Path(p).relative_to(repo_root).as_posix() != "archive/README.md"
            and not Path(p).relative_to(repo_root).as_posix().startswith("archive/reviews/")
        )
        if archive_dir.is_dir()
        else []
    )

    # First pass: compute inbound link counts across active articles
    inbound_counts: dict[str, int] = {}
    texts_by_rel: dict[str, str] = {}
    abs_to_rel: dict[str, str] = {}
    for abs_path in article_files:
        rel_path = abs_path.relative_to(repo_root).as_posix()
        inbound_counts[rel_path] = 0
        texts_by_rel[rel_path] = abs_path.read_text(encoding="utf-8")
        abs_to_rel[os.path.abspath(abs_path)] = rel_path

    for abs_path in article_files:
        rel_path = abs_path.relative_to(repo_root).as_posix()
        for raw in extract_markdown_links(texts_by_rel[rel_path]):
            target = raw.split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")) or not target.endswith(".md"):
                continue
            resolved_abs = os.path.abspath(abs_path.parent / target)
            target_rel = abs_to_rel.get(resolved_abs)
            if target_rel and target_rel != rel_path:
                inbound_counts[target_rel] = inbound_counts.get(target_rel, 0) + 1

    # Second pass: signals & title tokenization
    scanned: dict[str, dict[str, Any]] = {}
    tokens_by_rel: dict[str, set[str]] = {}
    for abs_path in article_files:
        rel_path = abs_path.relative_to(repo_root).as_posix()
        parts = abs_path.relative_to(articles_dir).parts
        category = parts[0] if len(parts) > 1 else "philosophy"
        slug = abs_path.stem
        has_review = (repo_root / "reviews" / category / f"{slug}-review.md").is_file()
        text = texts_by_rel[rel_path]
        title, word_count, signals = _extract_title_and_signals(
            rel_path,
            text,
            inbound_counts.get(rel_path, 0),
            has_review,
        )
        tokens_by_rel[rel_path] = _tokenize_title(title)
        scanned[rel_path] = {
            "article_path": rel_path,
            "title": title,
            "category": category,
            "word_count": word_count,
            "inbound_links": inbound_counts.get(rel_path, 0),
            "static_signals": signals,
            "overlap_targets": [],
            "content_sha256": sha256_file(abs_path),
            "has_review": has_review,
        }

    # Pairwise title overlap check across active articles
    rel_list = sorted(scanned.keys())
    for i, path_a in enumerate(rel_list):
        tok_a = tokens_by_rel[path_a]
        if len(tok_a) < 2:
            continue
        for path_b in rel_list[i + 1 :]:
            tok_b = tokens_by_rel[path_b]
            if len(tok_b) < 2:
                continue
            jaccard = len(tok_a & tok_b) / len(tok_a | tok_b)
            if jaccard >= 0.55:
                scanned[path_a]["overlap_targets"].append(path_b)
                scanned[path_b]["overlap_targets"].append(path_a)
                if "title_overlap" not in scanned[path_a]["static_signals"]:
                    scanned[path_a]["static_signals"] = sorted(scanned[path_a]["static_signals"] + ["title_overlap"])
                if "title_overlap" not in scanned[path_b]["static_signals"]:
                    scanned[path_b]["static_signals"] = sorted(scanned[path_b]["static_signals"] + ["title_overlap"])

    existing_by_path: dict[str, dict[str, Any]] = {}
    for item in queue["items"]:
        existing_by_path[item["article_path"]] = item

    new_items_added: list[str] = []
    reopened_ids: list[str] = []
    skipped_exempt_ids: list[str] = []

    for rel_path in rel_list:
        meta = scanned[rel_path]
        signals = meta["static_signals"]
        cur_sha = meta["content_sha256"]

        if rel_path in existing_by_path:
            item = existing_by_path[rel_path]
            item["title"] = meta["title"]
            item["word_count"] = meta["word_count"]
            item["inbound_links"] = meta["inbound_links"]
            if item.get("scores"):
                item["urgency_score"] = compute_triage_score(item["scores"])

            st = item["status"]
            if st == "resolved":
                item["content_sha256"] = cur_sha
                continue

            if meta["inbound_links"] > 0 and "orphan_inbound_links" in item.get("static_signals", []):
                item["static_signals"] = [s for s in item["static_signals"] if s != "orphan_inbound_links"]

            if st in {"exempt", "deferred"}:
                if cur_sha == item["content_sha256"] and not force_rescan:
                    skipped_exempt_ids.append(item["id"])
                    continue
                # File modified or --force-rescan: reopen cleanly
                item["content_sha256"] = cur_sha
                item["static_signals"] = signals
                item["overlap_targets"] = sorted(meta["overlap_targets"])
                item["last_updated"] = today
                if st == "exempt":
                    item["status"] = "detected"
                    fallback_disp = (
                        "rewrite"
                        if any(s in {"oss_title_hit", "paid_tier_mention", "thin_stub", "llm_chat_leak"} for s in signals)
                        else "metadata_hygiene"
                    )
                    item["disposition"] = fallback_disp
                    item["target_skill"] = DISPOSITION_TO_SKILL[fallback_disp]
                    item["disposition_reason"] = (
                        f"Re-opened automatically from exempt: content_sha256 changed on {today}."
                    )
                else:
                    item["status"] = "queued"
                    if not item.get("target_skill"):
                        item["target_skill"] = DISPOSITION_TO_SKILL.get(item["disposition"]) or "review_article"
                reopened_ids.append(item["id"])
                continue

            if st in {"queued", "triaged", "in_progress"}:
                if cur_sha != item["content_sha256"] or force_rescan:
                    item["content_sha256"] = cur_sha
                    item["static_signals"] = sorted(set(item["static_signals"]) | set(signals))
                    if meta["overlap_targets"]:
                        item["overlap_targets"] = sorted(set(item["overlap_targets"]) | set(meta["overlap_targets"]))
                    item["last_updated"] = today
                continue

            # status == "detected"
            item["content_sha256"] = cur_sha
            item["static_signals"] = signals
            item["overlap_targets"] = sorted(meta["overlap_targets"])
            item["last_updated"] = today
            continue

        # Untracked active article: create detected item only if actionable static signals fire
        if not any(sig in ACTIONABLE_SIGNALS for sig in signals):
            continue

        if any(s in {"oss_title_hit", "paid_tier_mention", "thin_stub", "llm_chat_leak", "year_stamped_slug"} for s in signals):
            init_disp = "rewrite"
        elif "title_overlap" in signals:
            init_disp = "consolidate"
        else:
            init_disp = "metadata_hygiene"

        triage_id = _next_triage_id(queue)
        actionable_list = [s for s in signals if s in ACTIONABLE_SIGNALS]
        new_item: dict[str, Any] = {
            "id": triage_id,
            "article_path": rel_path,
            "title": meta["title"],
            "category": meta["category"],
            "word_count": meta["word_count"],
            "inbound_links": meta["inbound_links"],
            "disposition": init_disp,
            "static_signals": signals,
            "overlap_targets": sorted(meta["overlap_targets"]),
            "scores": {},
            "urgency_score": None,
            "recommended_action": f"Pending semantic triage (static signals: {', '.join(actionable_list)}).",
            "recommended_replacement_slug": None,
            "target_skill": DISPOSITION_TO_SKILL[init_disp],
            "status": "detected",
            "content_sha256": cur_sha,
            "detected_date": today,
            "last_updated": today,
            "resolved_date": None,
            "resolution_ref": None,
            "disposition_reason": None,
        }
        validate_triage_item_invariants(new_item, f"$.items[{triage_id}]")
        queue["items"].append(new_item)
        existing_by_path[rel_path] = new_item
        new_items_added.append(triage_id)

    # Sync related_articles_backlog cleanly without losing resolved/archived records
    triage_id_by_path = {
        it["article_path"]: it["id"]
        for it in queue["items"]
        if it["status"] != "resolved"
    }
    prev_related = {
        entry["article_path"]: entry
        for entry in queue.get("related_articles_backlog", [])
    }
    synced_related: list[dict[str, Any]] = []
    missing_related_count = 0

    for rel_path in rel_list:
        meta = scanned[rel_path]
        is_missing_related = "missing_related_articles" in meta["static_signals"]
        if is_missing_related:
            missing_related_count += 1
            prev = prev_related.get(rel_path)
            synced_related.append(
                {
                    "article_path": rel_path,
                    "title": meta["title"],
                    "category": meta["category"],
                    "linked_triage_id": triage_id_by_path.get(rel_path),
                    "status": "pending",
                    "last_updated": prev["last_updated"] if prev and prev["status"] == "pending" else today,
                }
            )
        elif rel_path in prev_related:
            prev = dict(prev_related[rel_path])
            prev["title"] = meta["title"]
            if prev["status"] == "pending":
                prev["status"] = "resolved"
                prev["last_updated"] = today
            synced_related.append(prev)

    # Keep previously archived backlog entries intact
    for rel_path, prev in sorted(prev_related.items()):
        if rel_path not in scanned and prev.get("status") == "archived":
            synced_related.append(prev)

    synced_related.sort(key=lambda e: e["article_path"])
    queue["related_articles_backlog"] = synced_related
    queue["corpus_snapshot"] = {
        "active_articles": len(article_files),
        "reviewed_articles": len(review_files),
        "archived_articles": len(archived_files),
        "missing_related_articles": missing_related_count,
    }
    if new_items_added or reopened_ids or queue["updated_date"] != today:
        # Only bump updated_date when scan changed queue state or missing
        if new_items_added or reopened_ids or any(it.get("urgency_score") != compute_triage_score(it["scores"]) for it in queue["items"] if it.get("scores")):
            queue["updated_date"] = today

    save_queue_and_render(repo_root, queue, dry_run=dry_run)
    return {
        "updated_date": queue["updated_date"],
        "total_items": len(queue["items"]),
        "new_detected_ids": new_items_added,
        "reopened_ids": reopened_ids,
        "skipped_exempt_ids": skipped_exempt_ids,
        "missing_related_articles": missing_related_count,
        "dry_run": dry_run,
    }


def render_triage_readme(queue: dict[str, Any]) -> str:
    """Deterministically render triage/README.md strictly from triage/queue.json (zero clock reads)."""
    validate_against_schema(queue, TRIAGE_QUEUE_SCHEMA, "queue")
    items: list[dict[str, Any]] = queue["items"]
    related_backlog: list[dict[str, Any]] = queue.get("related_articles_backlog", [])
    updated_date = queue["updated_date"]

    counts: dict[str, int] = {status: 0 for status in TRIAGE_STATUSES}
    for item in items:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    related_pending = sum(1 for r in related_backlog if r["status"] == "pending")
    related_resolved = sum(1 for r in related_backlog if r["status"] in {"resolved", "archived"})

    def _urgency_str(item: dict[str, Any]) -> str:
        us = item.get("urgency_score")
        return f"`{float(us):.1f}`" if us is not None else "—"

    def _article_cell(item: dict[str, Any]) -> str:
        title = _escape_cell(item["title"])
        res_ref = item.get("resolution_ref")
        if item["status"] == "resolved" and res_ref and (
            item["disposition"] in {"supersede", "archive"} or res_ref.startswith("archive/")
        ):
            return f"[{title}](../{res_ref})"
        return f"[{title}](../{item['article_path']})"

    def _evidence_cell(item: dict[str, Any]) -> str:
        reason = _escape_cell(str(item.get("disposition_reason") or ""))
        action = _escape_cell(str(item.get("recommended_action") or ""))
        res_ref = item.get("resolution_ref")
        parts: list[str] = []
        if reason:
            parts.append(reason)
        if item["status"] == "resolved" and res_ref:
            parts.append(f"**Resolved:** [{Path(res_ref).name}](../{res_ref})")
        elif action:
            parts.append(f"**Next:** {action}")
        return " ".join(parts) if parts else "—"

    lines: list[str] = [
        "# Article Lifecycle Triage & Supersession Queue",
        "",
        "Welcome to the existing-article maintenance & supersession ledger for **ThoughtsInWords** "
        "([Root Overview](../README.md) | [Full Article Index](../articles/README.md) | "
        "[Idea Backlog](../ideas/README.md) | [Review Reports](../reviews/README.md) | "
        "[Archive Ledger](../archive/README.md) | "
        "[Plan 06 — Lifecycle Triage Plan](../plan/06-article-lifecycle-triage-and-supersession-plan.md) | "
        "[Triage Articles Skill](../.agent/skills/triage_articles/SKILL.md)).",
        "",
        "> **File-Over-App & Isolation Notice:** [`queue.json`](queue.json) is the canonical source of truth "
        "for all existing-article lifecycle triage findings; this dashboard is deterministically rendered from "
        "`queue.json` and must never be edited manually. Entries here remain strictly outside `articles/` counts, "
        "`[NEW]`/`[UPDATED]` badges, and `articles/CHANGELOG.md`, and no article is retired, rewritten, or deleted "
        "without an explicit human `pick`.",
        "",
        "---",
        "",
        f"## Queue Summary (Synced `{updated_date}` | {len(items)} Findings + {len(related_backlog)} `## Related Articles` Backfill Targets)",
        "",
        "### Status Breakdown",
        "",
        "| Lifecycle Status | Count | Meaning |",
        "| :--- | :---: | :--- |",
        f"| **Detected (`detected`)** | {counts['detected']} | Flagged by static pre-scanner, awaiting read-only semantic analysis |",
        f"| **Triaged (`triaged`)** | {counts['triaged']} | Scored below critical auto-queue threshold or awaiting review |",
        f"| **Queued (`queued`)** | {counts['queued']} | Verified findings awaiting explicit human `pick` into an execution skill |",
        f"| **In Progress (`in_progress`)** | {counts['in_progress']} | Explicitly picked and currently executing (`retire` / `review` / `update`) |",
        f"| **Resolved (`resolved`)** | {counts['resolved']} | Completed and verified via `reconcile_indexes.py` + `verify_links.sh` |",
        f"| **Exempt (`exempt`)** | {counts['exempt']} | Valid false-positive / intentional format locked via `content_sha256` |",
        f"| **Deferred (`deferred`)** | {counts['deferred']} | Intentionally parked for a later maintenance wave |",
        "",
        "### Disposition Bucket Progress",
        "",
        "| Bucket | Total | Resolved | Open | Exempt | Target Execution Skill |",
        "| :--- | :---: | :---: | :---: | :---: | :--- |",
    ]

    for disp_key, heading_label, _desc, skill_label in BUCKET_META:
        bucket_items = [it for it in items if it["disposition"] == disp_key]
        anchor = re.sub(r"[^a-z0-9 -]", "", heading_label.lower()).replace(" ", "-")
        res_cnt = sum(1 for it in bucket_items if it["status"] == "resolved")
        open_cnt = sum(1 for it in bucket_items if it["status"] in {"detected", "triaged", "queued", "in_progress", "deferred"})
        ex_cnt = sum(1 for it in bucket_items if it["status"] == "exempt")
        lines.append(
            f"| [{heading_label}](#{anchor}) | {len(bucket_items)} | {res_cnt} | {open_cnt} | {ex_cnt} | {skill_label} |"
        )

    exempt_items = sorted((it for it in items if it["status"] == "exempt"), key=lambda it: it["id"])
    lines.append(f"| [Exemption Registry](#exemption-registry) | {len(exempt_items)} | 0 | 0 | {len(exempt_items)} | — |")
    if related_backlog:
        tracker_anchor = f"batch-related-articles-backfill-tracker-{related_resolved}--{len(related_backlog)}-complete"
        lines.append(
            f"| [Batch `## Related Articles` Backfill](#{tracker_anchor}) | {len(related_backlog)} | {related_resolved} | {related_pending} | 0 | `update_article` |"
        )
    lines.extend(["", "---", ""])

    for disp_key, heading_label, desc, _skill_label in BUCKET_META:
        bucket_items = sorted(
            (it for it in items if it["disposition"] == disp_key),
            key=lambda it: (-(float(it["urgency_score"]) if it.get("urgency_score") is not None else -1.0), it["id"]),
        )
        lines.extend([f"## {heading_label}", "", desc, ""])
        if bucket_items:
            lines.extend([
                "| ID | Article | Category | Words | Urgency | Status | Target Skill | Verified Evidence & Recommended Action |",
                "| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |",
            ])
            for it in bucket_items:
                sk = f"`{it['target_skill']}`" if it.get("target_skill") else "—"
                lines.append(
                    f"| `{it['id']}` | {_article_cell(it)} | `{it['category']}` | {it['word_count']} | "
                    f"{_urgency_str(it)} | `{it['status']}` | {sk} | {_evidence_cell(it)} |"
                )
        else:
            lines.append(f"*No items currently in `{disp_key}` disposition.*")
        lines.extend(["", "---", ""])

    lines.extend([
        "## Exemption Registry",
        "",
        "Articles verified as intentional prose or valid lock-in critiques are locked by `content_sha256` so future scans do not re-flag them unless their file content changes.",
        "",
    ])
    if exempt_items:
        lines.extend([
            "| ID | Article | Category | Status | `content_sha256` (Prefix) | Exemption Rationale |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ])
        for it in exempt_items:
            lines.append(
                f"| `{it['id']}` | {_article_cell(it)} | `{it['category']}` | `{it['status']}` | "
                f"`{it['content_sha256'][:12]}` | {_escape_cell(str(it.get('disposition_reason') or '—'))} |"
            )
    else:
        lines.append("*No exempt items registered.*")

    if related_backlog:
        lines.extend([
            "",
            "---",
            "",
            f"## Batch `## Related Articles` Backfill Tracker ({related_resolved} / {len(related_backlog)} Complete)",
            "",
            f"All **{len(related_backlog)}** active articles tracked for `## Related Articles` backfill are listed below (`{related_pending}` pending). "
            "Articles already queued in primary `TRIAGE-XXX` records reference their triage ID so cross-links are added during remediation.",
            "",
            "<details>",
            f"<summary>View all {len(related_backlog)} articles tracked for ## Related Articles ({related_resolved} / {len(related_backlog)} complete)</summary>",
            "",
            "| # | Article | Category | Primary Triage ID | Status |",
            "| :-: | :--- | :--- | :--- | :--- |",
        ])
        for idx, entry in enumerate(related_backlog, start=1):
            tid_cell = f"`{entry['linked_triage_id']}`" if entry.get("linked_triage_id") else "—"
            title = _escape_cell(entry["title"])
            if entry["status"] == "archived":
                res_ref = entry.get("resolution_ref")
                art_cell = f"[{title}](../{res_ref})" if res_ref else title
            else:
                art_cell = f"[{title}](../{entry['article_path']})"
            lines.append(
                f"| {idx} | {art_cell} | `{entry['category']}` | {tid_cell} | `{entry['status']}` |"
            )
        lines.extend(["", "</details>"])

    return "\n".join(lines) + "\n"


def save_queue_and_render(
    repo_root: Path,
    queue: dict[str, Any],
    dry_run: bool = False,
) -> str:
    """Validate every record, atomically write triage/queue.json, and render triage/README.md."""
    validate_against_schema(queue, TRIAGE_QUEUE_SCHEMA, "triage/queue.json")
    for idx, item in enumerate(queue["items"]):
        validate_triage_item_invariants(item, f"$.items[{idx}]")

    rendered = render_triage_readme(queue)
    if dry_run:
        return rendered

    queue_path, readme_path = _queue_paths(repo_root)
    atomic_write_text(queue_path, json.dumps(queue, indent=2) + "\n")
    atomic_write_text(readme_path, rendered)
    return rendered


def verify_triage_integrity(repo_root: Path) -> list[str]:
    """Run deterministic Check 11 integrity checks across triage/queue.json and triage/README.md."""
    errors: list[str] = []
    triage_dir = repo_root / "triage"
    if not triage_dir.is_dir():
        return ["[Check 11] Missing triage/ directory."]

    for root, dirs, files in os.walk(triage_dir):
        if not dirs and not files:
            errors.append(f"[Check 11] Empty directory under triage/: {Path(root).relative_to(repo_root).as_posix()}")

    queue_path, readme_path = _queue_paths(repo_root)
    if not queue_path.is_file():
        errors.append("[Check 11] Missing canonical triage queue file: triage/queue.json")
        return errors

    try:
        queue = migrate_schema(json.loads(queue_path.read_text(encoding="utf-8")))
        validate_against_schema(queue, TRIAGE_QUEUE_SCHEMA, "triage/queue.json")
    except (json.JSONDecodeError, SchemaValidationError) as exc:
        errors.append(f"[Check 11] Schema validation failed for triage/queue.json: {exc}")
        return errors

    seen_ids: set[str] = set()
    seen_open_paths: set[str] = set()
    for idx, item in enumerate(queue["items"]):
        try:
            validate_triage_item_invariants(item, f"triage/queue.json#items[{idx}]")
        except SchemaValidationError as exc:
            errors.append(f"[Check 11] {exc}")
            continue

        tid = item["id"]
        if tid in seen_ids:
            errors.append(f"[Check 11] Duplicate triage ID in triage/queue.json: {tid}")
        seen_ids.add(tid)

        status = item["status"]
        art_path = item["article_path"]
        if status != "resolved":
            if art_path in seen_open_paths:
                errors.append(f"[Check 11] Duplicate open triage record for {art_path}")
            seen_open_paths.add(art_path)
            if not (repo_root / art_path).is_file():
                errors.append(f"[Check 11] Open triage item {tid} ({status}) points to missing article: {art_path}")
            for overlap in item.get("overlap_targets", []):
                if not (repo_root / overlap).is_file():
                    errors.append(f"[Check 11] {tid}: overlap_target does not exist on disk: {overlap}")
        else:
            res_ref = item.get("resolution_ref")
            if not res_ref or not (repo_root / res_ref).is_file():
                errors.append(f"[Check 11] Resolved triage item {tid} resolution_ref missing on disk: {res_ref}")

    for entry in queue.get("related_articles_backlog", []):
        if entry["status"] == "pending" and not (repo_root / entry["article_path"]).is_file():
            errors.append(f"[Check 11] Pending related_articles_backlog entry missing on disk: {entry['article_path']}")
        if entry.get("resolution_ref") and not (repo_root / entry["resolution_ref"]).is_file():
            errors.append(f"[Check 11] related_articles_backlog resolution_ref missing on disk: {entry['resolution_ref']}")

    expected_readme = render_triage_readme(queue)
    if not readme_path.is_file():
        errors.append("[Check 11] Missing rendered dashboard: triage/README.md")
    else:
        actual_readme = readme_path.read_text(encoding="utf-8")
        if actual_readme != expected_readme:
            errors.append(
                "[Check 11] triage/README.md is out of sync with triage/queue.json "
                "(run manage_triage.py --render)."
            )
        for link in extract_markdown_links(actual_readme):
            target = link.split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")) or not target.endswith(".md"):
                continue
            resolved = os.path.normpath(os.path.join(readme_path.parent, target))
            if not os.path.isfile(resolved):
                errors.append(f"[Check 11] Broken relative link in triage/README.md: {target} -> {resolved}")

    return errors


def _find_triage(queue: dict[str, Any], triage_id: str) -> dict[str, Any]:
    for item in queue["items"]:
        if item["id"] == triage_id:
            return item
    raise KeyError(f"Triage ID not found in queue: {triage_id}")


def apply_verdicts(
    repo_root: Path,
    verdicts: list[dict[str, Any]],
    today_iso: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Commit schema-validated analyst verdicts and deterministic compute_triage_score()."""
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "triage-queue")
    with lock_ctx:
        queue = load_queue(repo_root, create_if_missing=False, today_iso=today)
        updated_ids: list[str] = []

        for v in verdicts:
            validate_against_schema(v, TRIAGE_VERDICT_SCHEMA, f"verdict[{v.get('triage_id', '?')}]")
            item = _find_triage(queue, v["triage_id"])
            if v["article_path"] != item["article_path"]:
                raise SchemaValidationError(
                    f"{v['triage_id']}: verdict article_path {v['article_path']!r} != {item['article_path']!r}"
                )
            if item["status"] in {"resolved", "in_progress"}:
                continue

            scores = dict(v["scores"])
            urgency = compute_triage_score(scores)
            disp = v["disposition"]
            is_fp = bool(v.get("is_false_positive", False))
            if is_fp and disp != "exempt":
                disp = "exempt"

            if disp == "exempt":
                new_status = "exempt"
                target_skill = None
            else:
                has_critical_signal = any(
                    s in {"oss_title_hit", "paid_tier_mention", "llm_chat_leak", "broken_or_missing_h1", "year_stamped_slug"}
                    for s in item["static_signals"]
                )
                new_status = "queued" if (urgency >= 5.0 or has_critical_signal or disp in {"supersede", "archive", "consolidate", "rewrite"}) else "triaged"
                target_skill = DISPOSITION_TO_SKILL[disp]

            item["disposition"] = disp
            item["scores"] = scores
            item["urgency_score"] = urgency
            item["recommended_action"] = v["recommended_action"].strip()
            item["disposition_reason"] = v["disposition_reason"].strip()
            item["recommended_replacement_slug"] = v.get("recommended_replacement_slug")
            if "overlap_targets" in v:
                item["overlap_targets"] = sorted(set(v["overlap_targets"]))
            item["target_skill"] = target_skill
            item["status"] = new_status
            item["last_updated"] = today

            art_abs = safe_repo_path(repo_root, item["article_path"])
            if art_abs.is_file():
                item["content_sha256"] = sha256_file(art_abs)

            validate_triage_item_invariants(item, f"$.items[{item['id']}]")
            updated_ids.append(item["id"])

        if updated_ids:
            queue["updated_date"] = today
        save_queue_and_render(repo_root, queue, dry_run=dry_run)
    return {"updated_count": len(updated_ids), "updated_ids": updated_ids}


def list_triage_items(
    repo_root: Path,
    status: str | None = None,
    disposition: str | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    queue = load_queue(repo_root, create_if_missing=False)
    filtered: list[dict[str, Any]] = []
    for item in queue["items"]:
        if status and item["status"] != status:
            continue
        if disposition and item["disposition"] != disposition:
            continue
        if category and item["category"] != category:
            continue
        filtered.append(dict(item))

    filtered.sort(
        key=lambda it: (
            -(float(it["urgency_score"]) if it.get("urgency_score") is not None else -1.0),
            it["id"],
        )
    )
    return {
        "updated_date": queue["updated_date"],
        "count": len(filtered),
        "items": filtered,
    }


def _build_execution_args(item: dict[str, Any]) -> dict[str, Any]:
    disp = item["disposition"]
    art_path = item["article_path"]
    cat = item["category"]
    tid = item["id"]
    if disp == "supersede":
        rep_slug = item.get("recommended_replacement_slug") or f"open-source-{Path(art_path).stem}"
        return {
            "mode": "supersede",
            "article_path": art_path,
            "replacement_path": f"articles/{cat}/{rep_slug}.md",
            "retirement_reason": item.get("disposition_reason") or item["recommended_action"],
            "triage_id": tid,
        }
    if disp == "archive":
        return {
            "mode": "archive",
            "article_path": art_path,
            "retirement_reason": item.get("disposition_reason") or item["recommended_action"],
            "triage_id": tid,
        }
    if disp == "rewrite":
        return {
            "article_path": art_path,
            "triage_id": tid,
        }
    if disp == "consolidate":
        return {
            "mode": "update",
            "article_path": art_path,
            "overlap_targets": list(item.get("overlap_targets") or []),
            "recommended_replacement_slug": item.get("recommended_replacement_slug"),
            "triage_id": tid,
        }
    return {
        "mode": "update",
        "article_path": art_path,
        "triage_id": tid,
    }


def pick_triage_item(
    repo_root: Path,
    triage_id: str,
    today_iso: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Explicit human pick gate: transitions queued -> in_progress and emits TRIAGE_PICK_HANDOFF_SCHEMA."""
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "triage-queue")
    with lock_ctx:
        queue = load_queue(repo_root, create_if_missing=False, today_iso=today)
        item = _find_triage(queue, triage_id)

        if item["disposition"] == "exempt" or item["status"] == "exempt":
            raise ValueError(f"Cannot pick {triage_id}: item is marked 'exempt'.")
        if item["status"] not in {"queued", "triaged"} and not (force and item["status"] == "in_progress"):
            raise ValueError(
                f"Cannot pick {triage_id}: expected status 'queued' (or 'in_progress' with --force), got {item['status']!r}"
            )

        if item["status"] in {"queued", "triaged"}:
            if not item.get("target_skill"):
                item["target_skill"] = DISPOSITION_TO_SKILL.get(item["disposition"]) or "review_article"
            item["status"] = "in_progress"
            item["last_updated"] = today
            queue["updated_date"] = today
            save_queue_and_render(repo_root, queue, dry_run=dry_run)

    handoff: dict[str, Any] = {
        "triage_id": item["id"],
        "article_path": item["article_path"],
        "disposition": item["disposition"],
        "target_skill": item["target_skill"],
        "execution_args": _build_execution_args(item),
        "urgency_score": float(item["urgency_score"]) if item.get("urgency_score") is not None else 0.0,
        "static_signals": list(item["static_signals"]),
        "overlap_targets": list(item.get("overlap_targets") or []),
        "recommended_action": item["recommended_action"],
    }
    validate_against_schema(handoff, TRIAGE_PICK_HANDOFF_SCHEMA, "triage_pick_handoff")
    return handoff


def exempt_triage_item(
    repo_root: Path,
    triage_id: str,
    reason: str,
    today_iso: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not reason.strip():
        raise ValueError("--exempt requires a non-empty --reason.")
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "triage-queue")
    with lock_ctx:
        queue = load_queue(repo_root, create_if_missing=False, today_iso=today)
        item = _find_triage(queue, triage_id)
        if item["status"] == "resolved":
            raise ValueError(f"Cannot exempt resolved item {triage_id}.")

        art_abs = safe_repo_path(repo_root, item["article_path"])
        if art_abs.is_file():
            item["content_sha256"] = sha256_file(art_abs)
        item["disposition"] = "exempt"
        item["target_skill"] = None
        item["status"] = "exempt"
        item["disposition_reason"] = reason.strip()
        item["last_updated"] = today
        queue["updated_date"] = today
        save_queue_and_render(repo_root, queue, dry_run=dry_run)
    return item


def defer_triage_item(
    repo_root: Path,
    triage_id: str,
    reason: str,
    today_iso: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not reason.strip():
        raise ValueError("--defer requires a non-empty --reason.")
    today = _today_iso(today_iso)
    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "triage-queue")
    with lock_ctx:
        queue = load_queue(repo_root, create_if_missing=False, today_iso=today)
        item = _find_triage(queue, triage_id)
        if item["status"] == "resolved":
            raise ValueError(f"Cannot defer resolved item {triage_id}.")
        if item["disposition"] == "exempt":
            raise ValueError(f"Cannot defer exempt item {triage_id}.")

        art_abs = safe_repo_path(repo_root, item["article_path"])
        if art_abs.is_file():
            item["content_sha256"] = sha256_file(art_abs)
        item["status"] = "deferred"
        item["disposition_reason"] = reason.strip()
        item["last_updated"] = today
        queue["updated_date"] = today
        save_queue_and_render(repo_root, queue, dry_run=dry_run)
    return item


def resolve_triage_item(
    repo_root: Path,
    triage_id: str,
    resolution_ref: str,
    reason: str | None = None,
    today_iso: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Transition in_progress -> resolved after execution + reconcile_indexes + verify_links pass."""
    today = _today_iso(today_iso)
    rel_ref = resolution_ref.strip().removeprefix("./")
    abs_ref = safe_repo_path(repo_root, rel_ref)
    if not abs_ref.is_file():
        raise FileNotFoundError(f"resolution_ref does not exist on disk: {abs_ref}")

    lock_ctx = contextlib.nullcontext() if dry_run else repo_write_lock(repo_root, "triage-queue")
    with lock_ctx:
        queue = load_queue(repo_root, create_if_missing=False, today_iso=today)
        item = _find_triage(queue, triage_id)
        if item["status"] != "in_progress" and not (force and item["status"] in {"queued", "triaged", "resolved"}):
            raise ValueError(
                f"Cannot resolve {triage_id}: expected status 'in_progress' (or pass --force), got {item['status']!r}"
            )

        item["status"] = "resolved"
        item["resolved_date"] = today
        item["last_updated"] = today
        item["resolution_ref"] = rel_ref
        if reason and reason.strip():
            item["disposition_reason"] = reason.strip()

        # Sync matching related_articles_backlog entry
        for entry in queue.get("related_articles_backlog", []):
            if entry["article_path"] == item["article_path"]:
                if rel_ref.startswith("archive/"):
                    entry["status"] = "archived"
                    entry["resolution_ref"] = rel_ref
                    entry["last_updated"] = today
                else:
                    art_abs = safe_repo_path(repo_root, item["article_path"])
                    if art_abs.is_file() and re.search(
                        r"^##\s+Related Articles\s*$",
                        strip_code(art_abs.read_text(encoding="utf-8")),
                        flags=re.MULTILINE,
                    ):
                        entry["status"] = "resolved"
                        entry["resolution_ref"] = rel_ref
                        entry["last_updated"] = today

        if rel_ref.startswith("archive/"):
            archived_path = item["article_path"]
            for other in queue["items"]:
                if other["status"] != "resolved" and archived_path in other.get("overlap_targets", []):
                    other["overlap_targets"] = [p for p in other["overlap_targets"] if p != archived_path]
                    other["last_updated"] = today

        queue["updated_date"] = today
        save_queue_and_render(repo_root, queue, dry_run=dry_run)
    return item


def _run_self_test() -> None:
    """Run exhaustive offline unit tests in a temporary directory."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        for rel_dir in (
            "articles/ai",
            "articles/tools",
            "articles/philosophy",
            "archive/ai",
            "reviews/tools",
            "ideas",
            "plan",
            ".agent/skills/triage_articles",
        ):
            (root / rel_dir).mkdir(parents=True, exist_ok=True)

        # Create header link targets required by verify_triage_integrity()
        (root / "README.md").write_text("# ThoughtsInWords\n", encoding="utf-8")
        (root / "articles" / "README.md").write_text("# Articles\n", encoding="utf-8")
        (root / "ideas" / "README.md").write_text("# Ideas\n", encoding="utf-8")
        (root / "reviews" / "README.md").write_text("# Reviews\n", encoding="utf-8")
        (root / "archive" / "README.md").write_text("# Archive\n", encoding="utf-8")
        (root / "plan" / "06-article-lifecycle-triage-and-supersession-plan.md").write_text("# Plan 06\n", encoding="utf-8")
        (root / ".agent" / "skills" / "triage_articles" / "SKILL.md").write_text("# Triage Articles\n", encoding="utf-8")

        # 1. Proprietary undated stub with preamble leak
        prop_art = root / "articles" / "ai" / "legacy-vendor-tool.md"
        prop_art.write_text(
            "Here's a suggested draft about Google Stitch.\n\n"
            "# Legacy Vendor Tool\n\n"
            "Short proprietary summary.\n\n"
            "Would you like me to expand this?\n",
            encoding="utf-8",
        )
        # 2. Valid long article with mid-body "Here's a step-by-step process" (must NOT trigger llm_chat_leak!)
        clean_art = root / "articles" / "ai" / "clean-gpu-guide.md"
        clean_body = " ".join(["word"] * 500)
        clean_art.write_text(
            "# Clean GPU Guide\n\n"
            "**Date:** July 15, 2026\n\n"
            "> **Scope & Licensing Note:** This article strictly covers pure open-source systems. "
            "Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.\n\n"
            f"## Workflow\n\nHere's a step-by-step process for estimation:\n\n{clean_body}\n\n"
            "## Related Articles\n\n- [Other](https://example.org)\n\n"
            "## Changelog\n\n- **Jul 15, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        # 3. Valid vendor-lock-in critique candidate for exemption memory test
        critique_art = root / "articles" / "philosophy" / "file-over-app.md"
        critique_art.write_text(
            "# File Over App Manifesto\n\n"
            "**Date:** November 1, 2026\n\n"
            "Why proprietary lock-in apps like Notion fail longevity tests.\n\n"
            "## Related Articles\n\n- [Clean GPU](../ai/clean-gpu-guide.md)\n\n"
            "## Changelog\n\n- **Nov 1, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        # 4. Article for rewrite + resolve test
        rewrite_art = root / "articles" / "tools" / "proxy-alternatives.md"
        rewrite_art.write_text(
            "# Burp Proxy Alternatives\n\n"
            "Covers paid tier Caido and pure OSS proxies without a Date header.\n",
            encoding="utf-8",
        )

        scan_res = scan_articles(root, today_iso="2026-12-06")
        assert len(scan_res["new_detected_ids"]) == 3, f"Expected 3 detected items (not clean_gpu_guide), got {scan_res}"
        q_after_scan = load_queue(root)
        paths_detected = {it["article_path"]: it for it in q_after_scan["items"]}
        assert "articles/ai/clean-gpu-guide.md" not in paths_detected
        assert "llm_chat_leak" in paths_detected["articles/ai/legacy-vendor-tool.md"]["static_signals"]
        assert verify_triage_integrity(root) == []

        # Apply verdicts
        t_prop = paths_detected["articles/ai/legacy-vendor-tool.md"]["id"]
        t_crit = paths_detected["articles/philosophy/file-over-app.md"]["id"]
        t_rew = paths_detected["articles/tools/proxy-alternatives.md"]["id"]

        apply_verdicts(
            root,
            [
                {
                    "triage_id": t_prop,
                    "article_path": "articles/ai/legacy-vendor-tool.md",
                    "disposition": "supersede",
                    "scores": {
                        "invariant1_oss_severity": 9.5,
                        "structural_metadata_severity": 9.0,
                        "overlap_redundancy": 2.0,
                        "depth_durability_gap": 8.0,
                        "blast_radius_visibility": 5.0,
                    },
                    "recommended_action": "Supersede with pure OSS replacement.",
                    "disposition_reason": "Proprietary Google Stitch guide with LLM chat leak.",
                    "recommended_replacement_slug": "open-source-design-workflow",
                    "is_false_positive": False,
                },
                {
                    "triage_id": t_crit,
                    "article_path": "articles/philosophy/file-over-app.md",
                    "disposition": "exempt",
                    "scores": {
                        "invariant1_oss_severity": 0.0,
                        "structural_metadata_severity": 1.0,
                        "overlap_redundancy": 0.0,
                        "depth_durability_gap": 1.0,
                        "blast_radius_visibility": 5.0,
                    },
                    "recommended_action": "No action needed.",
                    "disposition_reason": "Critiques proprietary lock-in rather than recommending it.",
                    "is_false_positive": True,
                },
                {
                    "triage_id": t_rew,
                    "article_path": "articles/tools/proxy-alternatives.md",
                    "disposition": "rewrite",
                    "scores": {
                        "invariant1_oss_severity": 7.5,
                        "structural_metadata_severity": 6.0,
                        "overlap_redundancy": 1.0,
                        "depth_durability_gap": 6.0,
                        "blast_radius_visibility": 4.0,
                    },
                    "recommended_action": "Rewrite via review_article.",
                    "disposition_reason": "Includes paid tier and missing Date.",
                    "is_false_positive": False,
                },
            ],
            today_iso="2026-12-06",
        )
        assert verify_triage_integrity(root) == []

        # Exemption memory: rescanning without file change skips t_crit
        rescan_1 = scan_articles(root, today_iso="2026-12-06")
        assert t_crit in rescan_1["skipped_exempt_ids"]
        assert _find_triage(load_queue(root), t_crit)["status"] == "exempt"

        # Editing exempt file changes content_sha256 -> reopens to detected
        critique_art.write_text(critique_art.read_text(encoding="utf-8") + "\nEdited.\n", encoding="utf-8")
        rescan_2 = scan_articles(root, today_iso="2026-12-06")
        assert t_crit in rescan_2["reopened_ids"]
        assert _find_triage(load_queue(root), t_crit)["status"] == "detected"

        # Re-exempt & test defer -> rescan
        exempt_triage_item(root, t_crit, "Verified critique after edit.", today_iso="2026-12-06")
        defer_triage_item(root, t_rew, "Defer to Wave 2.", today_iso="2026-12-06")
        assert _find_triage(load_queue(root), t_rew)["status"] == "deferred"
        scan_articles(root, today_iso="2026-12-06")
        assert _find_triage(load_queue(root), t_rew)["status"] == "deferred"

        # Pick + resolve for retirement (supersede -> archive path)
        handoff = pick_triage_item(root, t_prop, today_iso="2026-12-06")
        assert handoff["target_skill"] == "retire_article"
        assert handoff["execution_args"]["triage_id"] == t_prop
        arch_dest = root / "archive" / "ai" / "legacy-vendor-tool.md"
        arch_dest.write_text("# Legacy Vendor Tool\n\n**Status:** Retired (Superseded)\n", encoding="utf-8")
        prop_art.unlink()
        resolve_triage_item(root, t_prop, "archive/ai/legacy-vendor-tool.md", today_iso="2026-12-06")
        assert verify_triage_integrity(root) == []

        # Pure zero-clock renderer check + drift detection
        readme_p = root / "triage" / "README.md"
        snap = readme_p.read_text(encoding="utf-8")
        assert render_triage_readme(load_queue(root)) == snap
        readme_p.write_text(snap + "\nManual drift\n", encoding="utf-8")
        drift_errs = verify_triage_integrity(root)
        assert any("out of sync" in err for err in drift_errs), f"Expected drift error, got {drift_errs}"

        # Sanitization & path traversal checks
        assert _escape_cell("Note | Two\n## Evil <b>x</b>") == "Note \\| Two ## Evil x"
        try:
            resolve_triage_item(root, t_prop, "../../etc/passwd", today_iso="2026-12-06", force=True)
            raise AssertionError("Expected SchemaValidationError on path traversal in resolve_triage_item")
        except SchemaValidationError:
            pass

        # P2-3: Forward schema migration dispatcher checks
        v1_sample = create_empty_queue("2026-12-06")
        assert migrate_schema(v1_sample) is v1_sample

        def _migrate_v1_to_v2(doc: dict[str, Any]) -> dict[str, Any]:
            doc["migrated_marker"] = True
            return doc

        v2_migrated = migrate_schema(v1_sample, target_version=2, migrations={1: _migrate_v1_to_v2})
        assert v2_migrated["schema_version"] == 2 and v2_migrated["migrated_marker"] is True
        assert v1_sample["schema_version"] == 1 and "migrated_marker" not in v1_sample

        try:
            migrate_schema({"schema_version": 99, "items": []}, target_version=1)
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
                migrate_schema({"schema_version": bad_ver, "items": []})
                raise AssertionError(f"Expected SchemaValidationError for invalid schema_version: {bad_ver!r}")
            except SchemaValidationError:
                pass

    print(
        "✅ manage_triage.py self-test passed "
        "(pre-scanner, zero false-positive llm_chat_leak, exemption sha256 memory, defer, pick->resolve, pure renderer, migrate_schema & Check 11 verified)."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Single-writer File-Over-App article lifecycle triage manager.")
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT, help="Repository root path.")
    parser.add_argument("--today", help="Optional ISO YYYY-MM-DD override.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview without writing disk.")

    parser.add_argument("--self-test", action="store_true", help="Run offline unit self-test suite.")
    parser.add_argument("--verify", action="store_true", help="Run Check 11 triage queue integrity checks.")
    parser.add_argument("--render", action="store_true", help="Re-render triage/README.md from triage/queue.json.")

    parser.add_argument("--scan", action="store_true", help="Run deterministic pre-scanner across articles/.")
    parser.add_argument("--force-rescan", action="store_true", help="Reopen exempt/deferred items during --scan.")

    parser.add_argument("--list", action="store_true", help="List triage items.")
    parser.add_argument("--status", choices=TRIAGE_STATUSES, help="Filter --list by status.")
    parser.add_argument("--disposition", choices=TRIAGE_DISPOSITIONS, help="Filter --list by disposition.")
    parser.add_argument("--category", choices=TRIAGE_CATEGORIES, help="Filter --list by category.")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Output format for --list.")

    parser.add_argument("--pick", metavar="TRIAGE_ID", help="Transition queued item to in_progress and emit handoff JSON.")
    parser.add_argument("--force", action="store_true", help="Allow --pick on in_progress or --resolve from queued.")
    parser.add_argument("--exempt", metavar="TRIAGE_ID", help="Mark triage item exempt (with content_sha256 lock).")
    parser.add_argument("--defer", metavar="TRIAGE_ID", help="Mark triage item deferred.")
    parser.add_argument("--resolve", metavar="TRIAGE_ID", help="Mark triage item resolved after execution + reconcile.")
    parser.add_argument("--resolution-ref", help="Repo-relative path to archive/review/updated article for --resolve.")
    parser.add_argument("--reason", help="Rationale for --exempt / --defer / --resolve.")
    parser.add_argument("--apply-verdicts", help="JSON array string or file path of TRIAGE_VERDICT_SCHEMA verdicts.")

    args = parser.parse_args()
    repo_root = args.repo_root.resolve()

    if args.self_test:
        _run_self_test()
        return 0

    if args.verify:
        errs = verify_triage_integrity(repo_root)
        if errs:
            for e in errs:
                print(e, file=sys.stderr)
            return 1
        queue = load_queue(repo_root)
        counts = {st: sum(1 for it in queue["items"] if it["status"] == st) for st in TRIAGE_STATUSES}
        print(
            f"✅ Triage queue verified ({len(queue['items'])} items: "
            f"{counts['queued']} queued, {counts['in_progress']} in_progress, "
            f"{counts['resolved']} resolved, {counts['exempt']} exempt, 0 drift)."
        )
        return 0

    if args.render:
        queue = load_queue(repo_root)
        save_queue_and_render(repo_root, queue, dry_run=args.dry_run)
        print(f"Rendered triage/README.md from triage/queue.json ({len(queue['items'])} items).")
        return 0

    if args.scan:
        res = scan_articles(repo_root, today_iso=args.today, force_rescan=args.force_rescan, dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0

    if args.apply_verdicts:
        raw = args.apply_verdicts.strip()
        verdicts = json.loads(Path(raw).read_text(encoding="utf-8")) if Path(raw).is_file() else json.loads(raw)
        res = apply_verdicts(repo_root, verdicts, today_iso=args.today, dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0

    if args.list:
        res = list_triage_items(repo_root, status=args.status, disposition=args.disposition, category=args.category)
        if args.format == "json":
            print(json.dumps(res, indent=2))
        else:
            print(f"# Triage Queue ({res['count']} matching as of {res['updated_date']})\n")
            for it in res["items"]:
                us = f"{it['urgency_score']:.1f}" if it["urgency_score"] is not None else "—"
                print(
                    f"- `{it['id']}` [{it['status']}] ({it['disposition']}, urgency={us}, "
                    f"skill={it['target_skill']}): {it['article_path']}"
                )
        return 0

    if args.pick:
        handoff = pick_triage_item(repo_root, args.pick, today_iso=args.today, force=args.force, dry_run=args.dry_run)
        print(json.dumps(handoff, indent=2))
        return 0

    if args.exempt:
        if not args.reason:
            parser.error("--exempt requires --reason.")
        res = exempt_triage_item(repo_root, args.exempt, args.reason, today_iso=args.today, dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0

    if args.defer:
        if not args.reason:
            parser.error("--defer requires --reason.")
        res = defer_triage_item(repo_root, args.defer, args.reason, today_iso=args.today, dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0

    if args.resolve:
        if not args.resolution_ref:
            parser.error("--resolve requires --resolution-ref.")
        res = resolve_triage_item(
            repo_root,
            args.resolve,
            args.resolution_ref,
            reason=args.reason,
            today_iso=args.today,
            force=args.force,
            dry_run=args.dry_run,
        )
        print(json.dumps(res, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
