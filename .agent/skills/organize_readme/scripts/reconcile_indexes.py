#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Deterministic single-writer index, badge cohort, review index, and changelog
reconciler for ThoughtsInWords (Option A4).

Usage (via uv/pip wrapper or direct python3):
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py --dry-run
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py --handoff '<json>'
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/reconcile_indexes.py --handoff-file path/to/handoff.json
"""

from __future__ import annotations

import argparse
import contextlib
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT_DIR = Path(__file__).resolve().parent
SCHEMAS_DIR = Path(__file__).resolve().parents[2] / "review_article" / "scripts"
for _path in (SCRIPT_DIR, SCHEMAS_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from manage_trails import (  # noqa: E402
    apply_trails_section,
    load_manifest as load_trails_manifest,
    render_arcs_and_trails_block,
    rewrite_retirement_in_manifest,
)
from schemas import (  # noqa: E402
    INDEX_HANDOFF_SCHEMA,
    atomic_write_text,
    get_uv_env,
    repo_write_lock,
    safe_repo_path,
    sanitize_inline_markdown,
    validate_against_schema,
)

CATEGORY_CONFIG: dict[str, dict[str, Any]] = {
    "ai": {
        "index_heading": "### AI",
        "root_label": "[AI](./articles/README.md#ai)",
        "dir_label": "[AI](#ai)",
        "subsection_labels": {
            "#### Agents & Tooling": "Agents & Tooling",
            "#### Strategy & Impact": "Strategy & Impact",
        },
    },
    "cloud-native": {
        "index_heading": "### Cloud Native",
        "root_label": "[Cloud Native](./articles/README.md#cloud-native)",
        "dir_label": "[Cloud Native](#cloud-native)",
        "subsection_labels": {},
    },
    "design": {
        "index_heading": "### Design",
        "root_label": "[Design](./articles/README.md#design)",
        "dir_label": "[Design](#design)",
        "subsection_labels": {},
    },
    "devops": {
        "index_heading": "### DevOps & Infrastructure",
        "root_label": "[DevOps & Infrastructure](./articles/README.md#devops--infrastructure)",
        "dir_label": "[DevOps & Infrastructure](#devops--infrastructure)",
        "subsection_labels": {
            "#### APIs & Specifications": "APIs & Specs",
            "#### Authentication & Authorization": "Auth",
            "#### Git & Version Control": "Git",
            "#### Observability & Operations": "Ops",
            "#### Platform & Scaling": "Platform",
        },
    },
    "distributed-systems": {
        "index_heading": "### Distributed Systems",
        "root_label": "[Distributed Systems](./articles/README.md#distributed-systems)",
        "dir_label": "[Distributed Systems](#distributed-systems)",
        "subsection_labels": {},
    },
    "environment": {
        "index_heading": "### Environment",
        "root_label": "[Environment](./articles/README.md#environment)",
        "dir_label": "[Environment](#environment)",
        "subsection_labels": {},
    },
    "frontend": {
        "index_heading": "### Frontend",
        "root_label": "[Frontend](./articles/README.md#frontend)",
        "dir_label": "[Frontend](#frontend)",
        "subsection_labels": {},
    },
    "licensing": {
        "index_heading": "### Licensing",
        "root_label": "[Licensing](./articles/README.md#licensing)",
        "dir_label": "[Licensing](#licensing)",
        "subsection_labels": {},
    },
    "philosophy": {
        "index_heading": "### Philosophy",
        "root_label": "[Philosophy](./articles/README.md#philosophy)",
        "dir_label": "[Philosophy](#philosophy)",
        "subsection_labels": {
            "#### Career & Growth": "Career",
            "#### Critical Thinking & Emotions": "Critical Thinking",
            "#### Information & Thought": "Info & Thought",
            "#### Personal & Wellness": "Wellness",
            "#### Programming Philosophy": "Programming",
        },
    },
    "testing": {
        "index_heading": "### Testing",
        "root_label": "[Testing](./articles/README.md#testing)",
        "dir_label": "[Testing](#testing)",
        "subsection_labels": {},
    },
    "tools": {
        "index_heading": "### Tools",
        "root_label": "[Tools](./articles/README.md#tools)",
        "dir_label": "[Tools](#tools)",
        "subsection_labels": {},
    },
    "travel": {
        "index_heading": "### Travel",
        "root_label": "[Travel](./articles/README.md#travel)",
        "dir_label": "[Travel](#travel)",
        "subsection_labels": {},
    },
}

HEADING_TO_CATEGORY = {cfg["index_heading"]: cat for cat, cfg in CATEGORY_CONFIG.items()}
KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.md$")


def parse_long_date(raw: str) -> date | None:
    raw_clean = raw.strip()
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(raw_clean, fmt).date()
        except ValueError:
            continue
    return None


def format_short_date(dt: date) -> str:
    return f"{dt.strftime('%b')} {dt.day}, {dt.year}"


def format_long_date(dt: date) -> str:
    return f"{dt.strftime('%B')} {dt.day}, {dt.year}"


def scan_articles(repo_root: Path) -> dict[str, dict[str, Any]]:
    """Scan articles/**/*.md and parse title, **Date:**, **Last Updated:**, and ## Changelog."""
    articles: dict[str, dict[str, Any]] = {}
    pattern = str(repo_root / "articles" / "**" / "*.md")
    for abs_path_str in sorted(glob.glob(pattern, recursive=True)):
        abs_path = Path(abs_path_str)
        rel_path = abs_path.relative_to(repo_root).as_posix()
        if rel_path in {"articles/README.md", "articles/CHANGELOG.md"}:
            continue
        parts = Path(rel_path).parts
        if len(parts) != 3 or not KEBAB_RE.match(abs_path.name):
            raise ValueError(f"Invariant 2 violation: invalid article path {rel_path}")
        category = parts[1]
        content = abs_path.read_text(encoding="utf-8")
        head = content[:1500]

        title_match = re.search(r"^#\s+(.+?)\s*$", head, flags=re.MULTILINE)
        title = title_match.group(1).strip() if title_match else abs_path.stem.replace("-", " ").title()

        date_match = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        pub_date = parse_long_date(date_match.group(1)) if date_match else None

        lu_match = re.search(r"^\*\*Last Updated:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        last_updated = parse_long_date(lu_match.group(1)) if lu_match else None

        has_valid_changelog = False
        latest_cl_note = ""
        cl_match = re.search(r"^## Changelog\s*$", content, flags=re.MULTILINE)
        if cl_match:
            cl_body = content[cl_match.end():]
            next_h2 = re.search(r"^##\s+", cl_body, flags=re.MULTILINE)
            if next_h2:
                cl_body = cl_body[:next_h2.start()]
            bullet_match = re.search(r"^\s*[-*]\s+\*\*[^*]+:\*\*\s*(.+)$", cl_body, flags=re.MULTILINE)
            if bullet_match:
                has_valid_changelog = True
                raw_note = bullet_match.group(1).strip().rstrip(".")
                # Strip relative .md link syntax so article-local paths never break root README.md / CHANGELOG.md
                latest_cl_note = re.sub(r"\[([^\]]+)\]\((?!https?://|mailto:)[^)]+\.md(?:#[^)]*)?\)", r"\1", raw_note)

        articles[rel_path] = {
            "rel_path": rel_path,
            "articles_rel_path": f"{category}/{abs_path.name}",
            "category": category,
            "title": title,
            "date": pub_date,
            "last_updated": last_updated,
            "has_valid_changelog": has_valid_changelog,
            "latest_cl_note": latest_cl_note,
        }
    return articles


def parse_existing_badges_and_titles(
    root_readme_text: str,
    articles_readme_text: str,
) -> dict[str, Any]:
    """Capture current [NEW], [UPDATED], existing order, display titles, and summaries."""
    new_set: set[str] = set()
    updated_set: set[str] = set()
    display_titles: dict[str, str] = {}

    in_index = False
    for line in articles_readme_text.splitlines():
        if line.strip() == "## Article Index":
            in_index = True
            continue
        if not in_index:
            continue
        m = re.match(r"^\s*-\s*\[([^\]]+)\]\(([^)]+\.md)\)(.*)$", line)
        if m:
            title, rel_from_articles, suffix = m.group(1), m.group(2), m.group(3)
            norm = os.path.normpath(os.path.join("articles", rel_from_articles)).replace(os.sep, "/")
            display_titles[norm] = title
            if "[NEW]" in suffix:
                new_set.add(norm)
            if "[UPDATED]" in suffix:
                updated_set.add(norm)

    root_new_pos: dict[str, int] = {}
    root_updated_pos: dict[str, int] = {}
    root_updated_summaries: dict[str, str] = {}

    new_idx = 0
    upd_idx = 0
    for line in root_readme_text.splitlines():
        m_new = re.match(
            r"^\s*\*\s*\[([^\]]+)\]\(([^)]+\.md)\)\s*\*\([^)]+\)\*\s*`\[NEW\]`\s*$",
            line,
        )
        if m_new:
            norm = os.path.normpath(m_new.group(2)).replace(os.sep, "/")
            display_titles.setdefault(norm, m_new.group(1))
            root_new_pos[norm] = new_idx
            new_idx += 1
            continue

        m_upd = re.match(
            r"^\s*\*\s*\[([^\]]+)\]\(([^)]+\.md)\)\s*\*\(Updated\s+[^—]+—\s*(.+?)\)\*\s*`\[UPDATED\]`\s*$",
            line,
        )
        if m_upd:
            norm = os.path.normpath(m_upd.group(2)).replace(os.sep, "/")
            display_titles.setdefault(norm, m_upd.group(1))
            root_updated_pos[norm] = upd_idx
            root_updated_summaries[norm] = m_upd.group(3).strip()
            upd_idx += 1

    return {
        "current_new_set": new_set,
        "current_updated_set": updated_set,
        "display_titles": display_titles,
        "root_new_pos": root_new_pos,
        "root_updated_pos": root_updated_pos,
        "root_updated_summaries": root_updated_summaries,
    }


def compute_badge_cohorts(
    articles: dict[str, dict[str, Any]],
    existing_state: dict[str, Any],
    handoffs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute deterministic Hybrid Window [NEW] cohort and [UPDATED] set (Invariant 4)."""
    dated = {p: meta["date"] for p, meta in articles.items() if meta["date"] is not None}
    if not dated:
        raise ValueError("No articles with valid **Date:** headers found.")

    handoff_added = {h["article_path"] for h in handoffs if h["action"] == "Added"}
    handoff_updated = {
        h["article_path"]
        for h in handoffs
        if h["action"] in {"Updated", "Simplified", "Reviewed & Updated"}
    }

    current_new = existing_state["current_new_set"]
    root_new_pos = existing_state["root_new_pos"]
    current_updated = existing_state["current_updated_set"]
    root_updated_pos = existing_state["root_updated_pos"]

    latest_date = max(dated.values())
    within_7d = [p for p, dt in dated.items() if (latest_date - dt).days <= 7]
    expected_new_count = min(5, max(min(3, len(dated)), len(within_7d)))

    # Tie-breaker favors newly added handoffs, then existing [NEW] holders and existing root order.
    ranked_new_candidates = sorted(
        dated.keys(),
        key=lambda p: (
            -dated[p].toordinal(),
            0 if p in handoff_added else 1,
            0 if p in current_new else 1,
            root_new_pos.get(p, 999999),
            p,
        ),
    )
    new_cohort_list = ranked_new_candidates[:expected_new_count]
    new_cohort_set = set(new_cohort_list)
    evicted_new = sorted(current_new - new_cohort_set)

    # [UPDATED] holds at most 5 revised articles outside [NEW], preserving active entries + handoffs.
    updated_pool = {
        p
        for p in (current_updated | handoff_updated)
        if p in articles
        and p not in new_cohort_set
        and articles[p]["last_updated"] is not None
        and articles[p]["has_valid_changelog"]
    }
    ranked_updated = sorted(
        updated_pool,
        key=lambda p: (
            -articles[p]["last_updated"].toordinal(),
            0 if p in handoff_updated else 1,
            root_updated_pos.get(p, 999999),
            p,
        ),
    )
    updated_cohort_list = ranked_updated[:5]
    updated_cohort_set = set(updated_cohort_list)

    return {
        "latest_date": latest_date,
        "within_7d_count": len(within_7d),
        "expected_new_count": expected_new_count,
        "new_cohort_list": new_cohort_list,
        "new_cohort_set": new_cohort_set,
        "evicted_new": evicted_new,
        "updated_cohort_list": updated_cohort_list,
        "updated_cohort_set": updated_cohort_set,
    }


def scan_archived_articles(repo_root: Path) -> dict[str, dict[str, Any]]:
    """Discover all retired articles under archive/<category>/<slug>.md and parse archival metadata."""
    archived: dict[str, dict[str, Any]] = {}
    archive_root = repo_root / "archive"
    if not archive_root.is_dir():
        return archived

    for abs_str in sorted(glob.glob(str(archive_root / "**" / "*.md"), recursive=True)):
        abs_path = Path(abs_str)
        rel_path = abs_path.relative_to(repo_root).as_posix()
        if rel_path == "archive/README.md" or rel_path.startswith("archive/reviews/"):
            continue
        parts = Path(rel_path).parts
        if len(parts) != 3:
            continue
        category = parts[1]
        archive_rel_path = f"{category}/{parts[2]}"
        text = abs_path.read_text(encoding="utf-8")
        head = text[:2500]

        title_m = re.search(r"^#\s+(.+?)\s*$", head, flags=re.MULTILINE)
        title = title_m.group(1).strip() if title_m else abs_path.stem

        date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        pub_date = parse_long_date(date_m.group(1)) if date_m else None

        status_m = re.search(r"^\*\*Status:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        status = status_m.group(1).strip() if status_m else "Retired (Archived)"

        retired_m = re.search(r"^\*\*Retired:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        retired_date = parse_long_date(retired_m.group(1)) if retired_m else None

        sup_m = re.search(r"^\*\*Superseded By:\*\*\s*\[([^\]]+)\]\(([^)]+\.md)\)\s*$", head, flags=re.MULTILINE)
        sup_title = sup_m.group(1).strip() if sup_m else None
        sup_rel: str | None = None
        if sup_m:
            resolved_sup = os.path.normpath(os.path.join(os.path.dirname(rel_path), sup_m.group(2).strip())).replace(os.sep, "/")
            sup_rel = resolved_sup

        reason_m = re.search(r"^>\s*\*\*Archived:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        reason = reason_m.group(1).strip() if reason_m else ""

        archived[rel_path] = {
            "rel_path": rel_path,
            "archive_rel_path": archive_rel_path,
            "original_article_path": f"articles/{archive_rel_path}",
            "category": category,
            "title": title,
            "date": pub_date,
            "status": status,
            "retired_date": retired_date,
            "superseded_by": sup_rel,
            "superseded_by_title": sup_title,
            "reason": reason,
        }
    return archived


def reconcile_articles_readme(
    original_text: str,
    articles: dict[str, dict[str, Any]],
    cohorts: dict[str, Any],
    handoff_titles: dict[str, str],
    retired_handoffs: list[dict[str, Any]] | None = None,
    archived_articles: dict[str, dict[str, Any]] | None = None,
) -> tuple[str, dict[str, str]]:
    """Update articles/README.md index entries, badges, tree counts, and Category Directory counts."""
    lines = original_text.splitlines()
    new_set = cohorts["new_cohort_set"]
    updated_set = cohorts["updated_cohort_set"]

    # Build retirement lookup: original articles/<cat>/<slug>.md -> optional replacement articles/<cat>/<new>.md
    retired_map: dict[str, str | None] = {}
    for arch in (archived_articles or {}).values():
        retired_map[arch["original_article_path"]] = arch.get("superseded_by")
    for h in retired_handoffs or []:
        if h.get("action") == "Retired":
            retired_map[h["article_path"]] = h.get("superseded_by")

    # Map basename -> unique path for moved-link self-healing
    by_basename: dict[str, list[str]] = {}
    for rel_path, meta in articles.items():
        by_basename.setdefault(Path(rel_path).name, []).append(meta["articles_rel_path"])

    # Locate ## Article Index
    index_start = next((i for i, ln in enumerate(lines) if ln.strip() == "## Article Index"), None)
    if index_start is None:
        raise ValueError("Missing '## Article Index' in articles/README.md")

    header_lines = lines[: index_start + 1]
    index_lines = lines[index_start + 1 :]

    # Parse ## Article Index into category/subsection blocks, self-heal moved links, strip old badges, remove retired entries
    indexed_paths: set[str] = set()
    updated_index_lines: list[str] = []

    current_cat: str | None = None
    current_sub: str | None = None
    cat_entries: dict[str, int] = {cat: 0 for cat in CATEGORY_CONFIG}
    sub_entries: dict[str, dict[str, int]] = {
        cat: {sub: 0 for sub in cfg["subsection_labels"]}
        for cat, cfg in CATEGORY_CONFIG.items()
    }

    # First pass: locate category insertion points and normalize existing entry lines
    for raw_line in index_lines:
        stripped = raw_line.strip()
        if stripped in HEADING_TO_CATEGORY:
            current_cat = HEADING_TO_CATEGORY[stripped]
            current_sub = None
            updated_index_lines.append(raw_line)
            continue
        if current_cat and stripped.startswith("#### "):
            current_sub = stripped
            updated_index_lines.append(raw_line)
            continue

        m = re.match(r"^(\s*-\s*\[)([^\]]+)(\]\()([^)]+\.md)(\))(?:\s*\[(?:NEW|UPDATED)\])?\s*$", raw_line)
        if m:
            prefix, title, mid, target_rel, close_paren = m.groups()
            norm_full = os.path.normpath(os.path.join("articles", target_rel)).replace(os.sep, "/")
            if norm_full not in articles:
                if norm_full in retired_map:
                    # Retired/archived article: omit from active index
                    continue
                candidates = by_basename.get(Path(target_rel).name, [])
                if len(candidates) == 1:
                    target_rel = candidates[0]
                    norm_full = f"articles/{target_rel}"
            indexed_paths.add(norm_full)
            badge = ""
            if norm_full in new_set:
                badge = " [NEW]"
            elif norm_full in updated_set:
                badge = " [UPDATED]"
            display_title = sanitize_inline_markdown(handoff_titles.get(norm_full, title))
            updated_index_lines.append(f"{prefix}{display_title}{mid}{target_rel}{close_paren}{badge}")
            continue

        updated_index_lines.append(raw_line)

    # Insert any missing articles alphabetically into their target category / first subsection
    missing_paths = sorted(set(articles.keys()) - indexed_paths)
    if missing_paths:
        missing_by_cat: dict[str, list[dict[str, Any]]] = {}
        for mp in missing_paths:
            meta = articles[mp]
            missing_by_cat.setdefault(meta["category"], []).append(meta)

        rebuilt: list[str] = []
        i = 0
        while i < len(updated_index_lines):
            ln = updated_index_lines[i]
            stripped = ln.strip()
            if stripped in HEADING_TO_CATEGORY:
                cat = HEADING_TO_CATEGORY[stripped]
                rebuilt.append(ln)
                i += 1
                if cat in missing_by_cat:
                    # Advance past optional blank line and optional first #### subsection header
                    while i < len(updated_index_lines) and updated_index_lines[i].strip() == "":
                        rebuilt.append(updated_index_lines[i])
                        i += 1
                    if i < len(updated_index_lines) and updated_index_lines[i].strip().startswith("#### "):
                        rebuilt.append(updated_index_lines[i])
                        i += 1
                        while i < len(updated_index_lines) and updated_index_lines[i].strip() == "":
                            rebuilt.append(updated_index_lines[i])
                            i += 1

                    # Collect contiguous bullet lines in this target block
                    block_bullets: list[str] = []
                    while i < len(updated_index_lines) and re.match(r"^\s*-\s*\[", updated_index_lines[i]):
                        block_bullets.append(updated_index_lines[i])
                        i += 1

                    for meta in missing_by_cat[cat]:
                        rp = meta["rel_path"]
                        title = sanitize_inline_markdown(handoff_titles.get(rp, meta["title"]))
                        badge = " [NEW]" if rp in new_set else (" [UPDATED]" if rp in updated_set else "")
                        block_bullets.append(f"- [{title}]({meta['articles_rel_path']}){badge}")

                    block_bullets.sort(
                        key=lambda b: (m.group(1).lower() if (m := re.match(r"^\s*-\s*\[([^\]]+)\]", b)) else b.lower())
                    )
                    rebuilt.extend(block_bullets)
                    continue
            else:
                rebuilt.append(ln)
                i += 1
        updated_index_lines = rebuilt

    # Second pass: compute exact category and subsection counts & collect final titles
    final_titles: dict[str, str] = {}
    current_cat = None
    current_sub = None
    for ln in updated_index_lines:
        stripped = ln.strip()
        if stripped in HEADING_TO_CATEGORY:
            current_cat = HEADING_TO_CATEGORY[stripped]
            current_sub = None
            continue
        if current_cat and stripped.startswith("#### "):
            current_sub = stripped
            continue
        m = re.match(r"^\s*-\s*\[([^\]]+)\]\(([^)]+\.md)\)", ln)
        if m and current_cat:
            norm_full = os.path.normpath(os.path.join("articles", m.group(2))).replace(os.sep, "/")
            final_titles[norm_full] = m.group(1)
            cat_entries[current_cat] += 1
            if current_sub and current_sub in sub_entries[current_cat]:
                sub_entries[current_cat][current_sub] += 1

    total_articles = sum(cat_entries.values())

    # Update header_lines (## Organization tree, ## Reading Trails rewiring, & ## Category Directory table)
    new_header_lines: list[str] = []
    for ln in header_lines:
        # Rewire retired links in Reading Trails or header links when superseded (or drop cleanly if archived without replacement)
        if retired_map and ".md)" in ln:
            for orig_ap, sup_ap in retired_map.items():
                orig_art_rel = orig_ap[len("articles/"):]
                if f"({orig_art_rel})" not in ln:
                    continue
                if sup_ap and sup_ap in articles:
                    sup_art_rel = articles[sup_ap]["articles_rel_path"]
                    sup_title = handoff_titles.get(sup_ap) or final_titles.get(sup_ap) or articles[sup_ap]["title"]
                    ln = re.sub(
                        r"\[[^\]]+\]\(" + re.escape(orig_art_rel) + r"\)",
                        f"[{sup_title}]({sup_art_rel})",
                        ln,
                    )
                else:
                    # Remove standalone trail link segment cleanly
                    ln = re.sub(
                        r"\s*→\s*\[[^\]]+\]\(" + re.escape(orig_art_rel) + r"\)",
                        "",
                        ln,
                    )
                    ln = re.sub(
                        r"\[[^\]]+\]\(" + re.escape(orig_art_rel) + r"\)\s*→\s*",
                        "",
                        ln,
                    )

        # Organization tree lines: ├── ai/ ... (17)
        tree_match = re.match(r"^(.*?(?:├──|└──)\s+([a-z0-9-]+)/.*?\()(\d+)(\).*)$", ln)
        if tree_match and tree_match.group(2) in cat_entries:
            cat = tree_match.group(2)
            ln = f"{tree_match.group(1)}{cat_entries[cat]}{tree_match.group(4)}"
            new_header_lines.append(ln)
            continue

        # Category Directory heading: ## Category Directory (114 Articles)
        if ln.startswith("## Category Directory ("):
            ln = f"## Category Directory ({total_articles} Articles)"
            new_header_lines.append(ln)
            continue

        # Category Directory table rows
        matched_row = False
        for cat, cfg in CATEGORY_CONFIG.items():
            prefix = f"| {cfg['dir_label']} |"
            if ln.startswith(prefix):
                if cfg["subsection_labels"]:
                    sub_parts = [
                        f"{short_label} ({sub_entries[cat].get(sub_heading, 0)})"
                        for sub_heading, short_label in cfg["subsection_labels"].items()
                    ]
                    sub_col = ", ".join(sub_parts)
                else:
                    sub_col = "—"
                ln = f"| {cfg['dir_label']} | {cat_entries[cat]} | {sub_col} |"
                matched_row = True
                break
        new_header_lines.append(ln)

    result_text = "\n".join(new_header_lines + updated_index_lines)
    if original_text.endswith("\n"):
        result_text += "\n"
    return result_text, final_titles


def reconcile_root_readme(
    original_text: str,
    articles: dict[str, dict[str, Any]],
    cohorts: dict[str, Any],
    final_titles: dict[str, str],
    existing_state: dict[str, Any],
    handoff_summaries: dict[str, str],
    has_archive: bool = False,
) -> str:
    """Update README.md total count, Recent Additions ([NEW]), Recently Updated ([UPDATED]), archive link, and topic counts."""
    lines = original_text.splitlines()
    total_articles = len(articles)
    has_archive_link = any("./archive/README.md" in ln for ln in lines)

    # Category counts from scanned articles on disk
    cat_counts: dict[str, int] = {cat: 0 for cat in CATEGORY_CONFIG}
    for meta in articles.values():
        cat_counts[meta["category"]] = cat_counts.get(meta["category"], 0) + 1

    # Build Recent Additions block
    new_bullets: list[str] = []
    for rp in cohorts["new_cohort_list"]:
        title = sanitize_inline_markdown(final_titles.get(rp, articles[rp]["title"]))
        short_dt = format_short_date(articles[rp]["date"])
        new_bullets.append(f"  * [{title}](./{rp}) *({short_dt})* `[NEW]`")

    # Build Recently Updated block
    updated_bullets: list[str] = []
    existing_summaries = existing_state["root_updated_summaries"]
    for rp in cohorts["updated_cohort_list"]:
        title = sanitize_inline_markdown(final_titles.get(rp, articles[rp]["title"]))
        short_dt = format_short_date(articles[rp]["last_updated"])
        summary = (
            handoff_summaries.get(rp)
            or existing_summaries.get(rp)
            or articles[rp]["latest_cl_note"]
            or "updated content and cross-links"
        )
        summary = re.sub(r"\s*\(\[[^\]]+\]\((?!https?://|mailto:)[^)]+\.md(?:#[^)]*)?\)\)", "", summary)
        summary = re.sub(r"\[([^\]]+)\]\((?!https?://|mailto:)[^)]+\.md(?:#[^)]*)?\)", r"\1", summary)
        summary = sanitize_inline_markdown(summary).rstrip(".")
        updated_bullets.append(f"  * [{title}](./{rp}) *(Updated {short_dt} — {summary})* `[UPDATED]`")

    out: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]

        if "* **[Browse Full Article Index (" in ln:
            ln = re.sub(
                r"\(\d+ Articles\)",
                f"({total_articles} Articles)",
                ln,
            )
            out.append(ln)
            i += 1
            continue

        if "* **[Browse Expert & Architecture Review Reports](./reviews/README.md)**" in ln:
            out.append(ln)
            if has_archive and not has_archive_link:
                out.append("* **[Browse Retired & Archived Articles](./archive/README.md)**")
                has_archive_link = True
            i += 1
            continue

        if ln.startswith("* **Recent Additions ("):
            out.append(ln)
            i += 1
            while i < len(lines) and re.match(r"^\s+\*\s+\[", lines[i]):
                i += 1
            out.extend(new_bullets)
            continue

        if ln.startswith("* **Recently Updated ("):
            out.append(ln)
            i += 1
            while i < len(lines) and re.match(r"^\s+\*\s+\[", lines[i]):
                i += 1
            out.extend(updated_bullets)
            continue

        # Topic table row update: | [Category](./articles/README.md#anchor) | <count> | Focus Areas |
        replaced = False
        for cat, cfg in CATEGORY_CONFIG.items():
            prefix = f"| {cfg['root_label']} |"
            if ln.startswith(prefix):
                parts = ln.split("|")
                if len(parts) >= 5:
                    parts[2] = f" {cat_counts[cat]} "
                    ln = "|".join(parts)
                    replaced = True
                break
        out.append(ln)
        i += 1

    result = "\n".join(out)
    if original_text.endswith("\n"):
        result += "\n"
    return result


def parse_review_report_metadata(report_path: Path, repo_root: Path) -> dict[str, Any] | None:
    """Fallback parser to register an unlisted review report in reviews/README.md."""
    text = report_path.read_text(encoding="utf-8")
    rel = report_path.relative_to(repo_root).as_posix()
    parts = Path(rel).parts
    if len(parts) != 3 or not parts[2].endswith("-review.md"):
        return None
    category = parts[1]
    slug = parts[2][: -len("-review.md")]

    title_m = re.search(r"^#\s+Verification & Review Report:\s*(.+)$", text, flags=re.MULTILINE)
    title = title_m.group(1).strip() if title_m else slug
    date_m = re.search(r"^\*\*Review Date:\*\*\s*(.+)$", text, flags=re.MULTILINE)
    dt = parse_long_date(date_m.group(1)) if date_m else None
    short_dt = format_short_date(dt) if dt else (date_m.group(1).strip() if date_m else "")

    score_m = re.search(
        r"\*\*Overall Score:\*\*\s*`([0-9.]+)\s*/\s*10`\s*\(Before\)\s*(?:→|->)\s*`([0-9.]+)\s*/\s*10`\s*\(After\)\s*\|\s*\*\*Delta:\*\*\s*`([^`]+)`",
        text,
    )
    if not score_m:
        return None

    return {
        "article_path": f"articles/{category}/{slug}.md",
        "title": title,
        "category": category,
        "report_path": rel,
        "before_score": float(score_m.group(1)),
        "after_score": float(score_m.group(2)),
        "delta": score_m.group(3).strip(),
        "review_date": short_dt,
    }


def reconcile_reviews_readme(
    original_text: str,
    repo_root: Path,
    handoffs: list[dict[str, Any]],
    final_titles: dict[str, str],
) -> str:
    """Insert or update rows in reviews/README.md for handoff review_move payloads and disk reports."""
    rows_to_upsert: dict[str, dict[str, Any]] = {}

    # Scan existing review reports on disk so missing ones are self-healed
    for abs_str in sorted(glob.glob(str(repo_root / "reviews" / "**" / "*-review.md"), recursive=True)):
        meta = parse_review_report_metadata(Path(abs_str), repo_root)
        if meta:
            rows_to_upsert[meta["report_path"]] = meta

    # Apply explicit handoff review_move payloads with authoritative values
    for h in handoffs:
        rm = h.get("review_move")
        if not rm:
            continue
        ap = h["article_path"]
        category = Path(ap).parts[1]
        rpath = rm["report_path"]
        dt_parsed = parse_long_date(rm["review_date"])
        short_dt = format_short_date(dt_parsed) if dt_parsed else rm["review_date"]
        rows_to_upsert[rpath] = {
            "article_path": ap,
            "title": final_titles.get(ap, h["title"]),
            "category": category,
            "report_path": rpath,
            "before_score": float(rm["before_score"]),
            "after_score": float(rm["after_score"]),
            "delta": rm["delta"],
            "review_date": short_dt,
        }

    lines = original_text.splitlines()
    table_header_idx = next(
        (i for i, ln in enumerate(lines) if ln.strip().startswith("| Article | Category | Review Report |")),
        None,
    )
    if table_header_idx is None:
        return original_text

    prefix_lines = lines[: table_header_idx + 2]
    existing_rows = lines[table_header_idx + 2 :]

    updated_rows: list[str] = []
    seen_reports: set[str] = set()
    for ln in existing_rows:
        if not ln.strip().startswith("|"):
            updated_rows.append(ln)
            continue
        m = re.search(r"\]\(([^)]+-review\.md)\)", ln)
        if m:
            rpath = f"reviews/{m.group(1)}"
            seen_reports.add(rpath)
            if rpath in rows_to_upsert:
                info = rows_to_upsert[rpath]
                rel_from_reviews = Path(info["report_path"]).relative_to("reviews").as_posix()
                updated_rows.append(
                    f"| [{info['title']}](../{info['article_path']}) | `{info['category']}` | "
                    f"[Review Report]({rel_from_reviews}) | `{info['before_score']:.1f}` | "
                    f"`{info['after_score']:.1f}` | `{info['delta']}` | {info['review_date']} |"
                )
                continue
            # Drop rows whose review report was moved/archived out of reviews/
            if not (repo_root / rpath).is_file():
                continue
        updated_rows.append(ln)

    # Prepend newly added review reports that were not already in reviews/README.md
    new_rows: list[str] = []
    for rpath, info in sorted(rows_to_upsert.items()):
        if rpath not in seen_reports:
            rel_from_reviews = Path(info["report_path"]).relative_to("reviews").as_posix()
            new_rows.append(
                f"| [{info['title']}](../{info['article_path']}) | `{info['category']}` | "
                f"[Review Report]({rel_from_reviews}) | `{info['before_score']:.1f}` | "
                f"`{info['after_score']:.1f}` | `{info['delta']}` | {info['review_date']} |"
            )

    result = "\n".join(prefix_lines + new_rows + updated_rows)
    if original_text.endswith("\n"):
        result += "\n"
    return result


def reconcile_archive_readme(
    archived_articles: dict[str, dict[str, Any]],
    articles: dict[str, dict[str, Any]],
    final_titles: dict[str, str],
) -> str:
    """Render deterministic archive/README.md index for all retired/archived articles (Invariant 5)."""
    lines: list[str] = [
        "# Retired & Archived Articles",
        "",
        "Welcome to the archival ledger for **ThoughtsInWords** "
        "([Root Overview](../README.md) | [Full Article Index](../articles/README.md) | "
        "[Garden Changelog](../articles/CHANGELOG.md) | [Review Reports](../reviews/README.md)).",
        "",
        "Articles listed here have been retired from the active digital garden under "
        "[Invariant 5](../.agent/rules/AGENTS.md) via the "
        "[Retire Article Skill](../.agent/skills/retire_article/SKILL.md)—typically because they were "
        "superseded by pure open-source, architecture-aligned replacements or consolidated into newer guides. "
        "Original publication dates and historical context are preserved intact.",
        "",
        "---",
        "",
        f"## Archive Index ({len(archived_articles)} Archived)",
        "",
        "| Archived Article | Category | Original Date | Retired Date | Status | Superseded By |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    ranked = sorted(
        archived_articles.values(),
        key=lambda a: (
            -(a["retired_date"].toordinal() if a["retired_date"] else 0),
            a["title"].lower(),
        ),
    )
    for meta in ranked:
        orig_dt = format_short_date(meta["date"]) if meta["date"] else "—"
        ret_dt = format_short_date(meta["retired_date"]) if meta["retired_date"] else "—"
        sup_rel = meta.get("superseded_by")
        if sup_rel and sup_rel in articles:
            sup_title = final_titles.get(sup_rel) or articles[sup_rel]["title"]
            sup_cell = f"[{sup_title}](../{sup_rel})"
        elif sup_rel:
            sup_title = meta.get("superseded_by_title") or Path(sup_rel).stem
            sup_cell = f"[{sup_title}](../{sup_rel})"
        else:
            sup_cell = "—"

        lines.append(
            f"| [{meta['title']}]({meta['archive_rel_path']}) | `{meta['category']}` | "
            f"{orig_dt} | {ret_dt} | `{meta['status']}` | {sup_cell} |"
        )

    lines.append("")
    return "\n".join(lines)


def reconcile_changelog(
    original_text: str,
    articles: dict[str, dict[str, Any]],
    cohorts: dict[str, Any],
    handoffs: list[dict[str, Any]],
    final_titles: dict[str, str],
    archived_articles: dict[str, dict[str, Any]] | None = None,
) -> str:
    """Insert handoff events and [NEW] rotation notices into articles/CHANGELOG.md idempotently."""
    # Rewrite historical links in articles/CHANGELOG.md for any retired/archived articles so Check 1c never breaks
    working_text = original_text
    retired_link_rewrites: dict[str, str] = {}
    for arch in (archived_articles or {}).values():
        orig_art_rel = arch["original_article_path"][len("articles/"):]
        retired_link_rewrites[orig_art_rel] = f"../{arch['rel_path']}"
    for h in handoffs:
        if h.get("action") == "Retired" and h.get("archive_path"):
            orig_art_rel = h["article_path"][len("articles/"):]
            retired_link_rewrites[orig_art_rel] = f"../{h['archive_path']}"

    for old_rel, new_rel in retired_link_rewrites.items():
        working_text = working_text.replace(f"]({old_rel})", f"]({new_rel})")

    events_by_date: dict[date, list[str]] = {}
    new_set = cohorts["new_cohort_set"]

    latest_handoff_date: date | None = None
    for h in handoffs:
        ap = h["article_path"]
        action = h["action"]
        raw_summary = sanitize_inline_markdown(h["changelog_summary"]).rstrip(".")
        # Strip embedded review report links or article-local relative .md links so CHANGELOG.md never breaks Check 1c
        summary = re.sub(r"\s*\(\[Review Report\]\([^)]+\)\)", "", raw_summary)
        summary = re.sub(r"\[([^\]]+)\]\((?!https?://|mailto:)[^)]+\.md(?:#[^)]*)?\)", r"\1", summary)
        summary = sanitize_inline_markdown(summary).rstrip(".")

        if action == "Retired":
            archive_path = h.get("archive_path") or f"archive/{ap[len('articles/'):]}"
            archive_rel = f"../{archive_path}"
            title = sanitize_inline_markdown(h["title"])
            raw_date = h.get("retired_date") or h.get("last_updated") or h["date"]
            ev_date = parse_long_date(raw_date) or cohorts["latest_date"]
            if latest_handoff_date is None or ev_date > latest_handoff_date:
                latest_handoff_date = ev_date

            sup_ap = h.get("superseded_by")
            if sup_ap and sup_ap in articles:
                sup_title = final_titles.get(sup_ap, articles[sup_ap]["title"])
                sup_art_rel = articles[sup_ap]["articles_rel_path"]
                bullet = (
                    f"* **Retired:** [{title}]({archive_rel}) — {summary} "
                    f"(Superseded by [{sup_title}]({sup_art_rel}))."
                )
            else:
                bullet = f"* **Retired:** [{title}]({archive_rel}) — {summary}."
            events_by_date.setdefault(ev_date, []).append(bullet)
            continue

        meta = articles.get(ap)
        if not meta:
            continue
        art_rel = meta["articles_rel_path"]
        title = sanitize_inline_markdown(final_titles.get(ap, h["title"]))

        raw_date = h.get("last_updated") or h["date"]
        ev_date = parse_long_date(raw_date) or cohorts["latest_date"]
        if latest_handoff_date is None or ev_date > latest_handoff_date:
            latest_handoff_date = ev_date

        if action == "Added":
            bullet = f"* **Added:** [{title}]({art_rel}) — {summary}."
        elif action == "Updated":
            bullet = f"* **Updated:** [{title}]({art_rel}) — {summary}."
        elif action == "Simplified":
            bullet = f"* **Simplified:** [{title}]({art_rel}) — {summary}."
        elif action == "Reviewed & Updated":
            rm = h.get("review_move")
            if rm:
                report_rel = f"../{rm['report_path']}"
                bullet = f"* **Reviewed & Updated:** [{title}]({art_rel}) — {summary} ([Review Report]({report_rel}))."
            else:
                bullet = f"* **Reviewed & Updated:** [{title}]({art_rel}) — {summary}."
            if ap in new_set:
                bullet += " *(Retains active `[NEW]` badge.)*"
        else:
            continue
        events_by_date.setdefault(ev_date, []).append(bullet)

    # Record [NEW] rotations if any occurred
    if cohorts["evicted_new"]:
        rot_date = latest_handoff_date or cohorts["latest_date"]
        for evicted_path in cohorts["evicted_new"]:
            meta = articles.get(evicted_path)
            if not meta:
                continue
            title = final_titles.get(evicted_path, meta["title"])
            art_rel = meta["articles_rel_path"]
            bullet = (
                f"* **Rotated (`[NEW]`):** [{title}]({art_rel}) "
                "rotated out of the 5-article `Recent Additions` cap."
            )
            events_by_date.setdefault(rot_date, []).append(bullet)

    if not events_by_date:
        return working_text

    lines = working_text.splitlines()
    for ev_date in sorted(events_by_date.keys()):
        month_header = f"## {ev_date.strftime('%B %Y')}"
        day_header = f"### {format_long_date(ev_date)}"
        bullets = events_by_date[ev_date]

        # Ensure month header exists
        if month_header not in lines:
            sep_idx = next((i for i, ln in enumerate(lines) if ln.strip() == "---"), None)
            insert_at = (sep_idx + 1) if sep_idx is not None else len(lines)
            lines[insert_at:insert_at] = ["", month_header]

        month_idx = lines.index(month_header)
        # Collapse any redundant blank lines directly after month_header
        while (
            month_idx + 2 < len(lines)
            and lines[month_idx + 1].strip() == ""
            and lines[month_idx + 2].strip() == ""
        ):
            del lines[month_idx + 1]

        # Ensure day header exists in reverse chronological position inside month section
        if day_header not in lines:
            # Find first ### heading inside this month older than ev_date
            insert_idx = month_idx + 1
            while insert_idx < len(lines):
                ln = lines[insert_idx].strip()
                if ln.startswith("## ") and ln != month_header:
                    break
                if ln.startswith("### "):
                    existing_dt = parse_long_date(ln[4:])
                    if existing_dt and existing_dt < ev_date:
                        break
                insert_idx += 1
            if insert_idx > 0 and lines[insert_idx - 1].strip() == "":
                lines[insert_idx:insert_idx] = [day_header]
            else:
                lines[insert_idx:insert_idx] = ["", day_header]

        day_idx = lines.index(day_header)
        # Collect existing bullets under this day_header for idempotency
        day_end = day_idx + 1
        while day_end < len(lines) and not lines[day_end].startswith(("## ", "### ")):
            day_end += 1

        existing_day_block = "\n".join(lines[day_idx:day_end])
        to_insert = []
        for b in bullets:
            # Check exact match or matching (action prefix + target path)
            action_link_m = re.match(r"^(\*\s+\*\*[^*]+\*\*\s+\[[^\]]+\]\([^)]+\))", b)
            sig = action_link_m.group(1) if action_link_m else b
            if b not in existing_day_block and sig not in existing_day_block:
                to_insert.append(b)

        if to_insert:
            insert_pos = day_idx + 1
            lines[insert_pos:insert_pos] = to_insert

    result = "\n".join(lines)
    if original_text.endswith("\n"):
        result += "\n"
    return result


def load_handoffs(handoff_arg: str | None, handoff_file: str | None) -> list[dict[str, Any]]:
    raw_items: list[dict[str, Any]] = []
    for raw_source in (handoff_arg, Path(handoff_file).read_text(encoding="utf-8") if handoff_file else None):
        if not raw_source:
            continue
        parsed = json.loads(raw_source)
        if isinstance(parsed, dict):
            raw_items.append(parsed)
        elif isinstance(parsed, list):
            raw_items.extend(parsed)
        else:
            raise ValueError("Handoff payload must be a JSON object or JSON array of objects.")

    for idx, item in enumerate(raw_items):
        validate_against_schema(item, INDEX_HANDOFF_SCHEMA, f"handoff[{idx}]")
    return raw_items


def expand_reciprocal_handoffs(
    handoffs: list[dict[str, Any]],
    articles: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Expand reciprocal_articles_touched into validated Updated handoffs when metadata is complete."""
    expanded = list(handoffs)
    seen_paths = {h["article_path"] for h in expanded}

    for h in handoffs:
        for raw_recip in h.get("reciprocal_articles_touched") or []:
            recip_path = os.path.normpath(str(raw_recip).strip()).replace(os.sep, "/")
            if recip_path in seen_paths:
                continue
            if recip_path not in articles:
                raise ValueError(
                    f"Claimed reciprocal_articles_touched path does not exist in articles/: {recip_path!r}"
                )
            meta = articles[recip_path]
            if meta["last_updated"] is not None and meta["has_valid_changelog"]:
                synthesized = {
                    "action": "Updated",
                    "article_path": recip_path,
                    "title": meta["title"],
                    "date": format_long_date(meta["date"]) if meta["date"] else h["date"],
                    "last_updated": format_long_date(meta["last_updated"]),
                    "changelog_summary": meta["latest_cl_note"] or f"Added reciprocal cross-link to {h['title']}",
                }
                validate_against_schema(synthesized, INDEX_HANDOFF_SCHEMA, f"reciprocal[{recip_path}]")
                expanded.append(synthesized)
                seen_paths.add(recip_path)
    return expanded


def write_if_changed(path: Path, new_text: str, dry_run: bool) -> bool:
    old_text = path.read_text(encoding="utf-8") if path.exists() else ""
    if new_text == old_text:
        return False
    if dry_run:
        print(f"[dry-run] Would update {path.relative_to(REPO_ROOT).as_posix()}")
    else:
        atomic_write_text(path, new_text)
        print(f"✅ Updated {path.relative_to(REPO_ROOT).as_posix()}")
    return True


def _run_self_test() -> None:
    """Verify reciprocal_articles_touched expansion, retirement reconciliation, cohort exclusivity, and changelog output."""
    synthetic_articles: dict[str, dict[str, Any]] = {
        "articles/devops/new-one.md": {
            "rel_path": "articles/devops/new-one.md",
            "articles_rel_path": "devops/new-one.md",
            "category": "devops",
            "title": "New One",
            "date": date(2026, 11, 20),
            "last_updated": None,
            "has_valid_changelog": True,
            "latest_cl_note": "Initial publication",
        },
        "articles/devops/new-two.md": {
            "rel_path": "articles/devops/new-two.md",
            "articles_rel_path": "devops/new-two.md",
            "category": "devops",
            "title": "New Two",
            "date": date(2026, 11, 19),
            "last_updated": None,
            "has_valid_changelog": True,
            "latest_cl_note": "Initial publication",
        },
        "articles/devops/new-three.md": {
            "rel_path": "articles/devops/new-three.md",
            "articles_rel_path": "devops/new-three.md",
            "category": "devops",
            "title": "New Three",
            "date": date(2026, 11, 18),
            "last_updated": None,
            "has_valid_changelog": True,
            "latest_cl_note": "Initial publication",
        },
        "articles/devops/recip-target.md": {
            "rel_path": "articles/devops/recip-target.md",
            "articles_rel_path": "devops/recip-target.md",
            "category": "devops",
            "title": "Reciprocal Target",
            "date": date(2026, 10, 1),
            "last_updated": date(2026, 11, 20),
            "has_valid_changelog": True,
            "latest_cl_note": "Added reciprocal cross-link to New One",
        },
    }
    base_handoffs = [
        {
            "action": "Added",
            "article_path": "articles/devops/new-one.md",
            "title": "New One",
            "date": "November 20, 2026",
            "changelog_summary": "Created New One",
            "reciprocal_articles_touched": ["articles/devops/recip-target.md"],
        },
        {
            "action": "Retired",
            "article_path": "articles/devops/legacy-one.md",
            "archive_path": "archive/devops/legacy-one.md",
            "title": "Legacy One",
            "date": "July 1, 2026",
            "retired_date": "November 20, 2026",
            "retirement_reason": "Superseded by pure open-source New One.",
            "superseded_by": "articles/devops/new-one.md",
            "changelog_summary": "Retired Legacy One in favor of pure open-source New One",
        },
    ]
    expanded = expand_reciprocal_handoffs(base_handoffs, synthetic_articles)
    assert len(expanded) == 3
    assert expanded[2]["action"] == "Updated"
    assert expanded[2]["article_path"] == "articles/devops/recip-target.md"

    existing_state = {
        "current_new_set": {"articles/devops/new-two.md", "articles/devops/new-three.md"},
        "current_updated_set": set(),
        "display_titles": {},
        "root_new_pos": {},
        "root_updated_pos": {},
        "root_updated_summaries": {},
    }
    cohorts = compute_badge_cohorts(synthetic_articles, existing_state, expanded)
    assert "articles/devops/new-one.md" in cohorts["new_cohort_set"]
    assert "articles/devops/recip-target.md" in cohorts["updated_cohort_set"]
    assert "articles/devops/recip-target.md" not in cohorts["new_cohort_set"]

    # Verify retirement removes entry from active index and rewires Reading Trail
    sample_articles_readme = (
        "# Articles\n\n"
        "Trail: [Legacy One](devops/legacy-one.md) → [New Two](devops/new-two.md)\n\n"
        "## Category Directory (4 Articles)\n\n"
        "| [DevOps & Infrastructure](#devops--infrastructure) | 4 | — |\n\n"
        "## Article Index\n\n"
        "### DevOps & Infrastructure\n\n"
        "- [Legacy One](devops/legacy-one.md)\n"
        "- [New Three](devops/new-three.md)\n"
        "- [New Two](devops/new-two.md)\n"
        "- [Reciprocal Target](devops/recip-target.md)\n"
    )
    reconciled_art_readme, _ = reconcile_articles_readme(
        sample_articles_readme,
        synthetic_articles,
        cohorts,
        {"articles/devops/new-one.md": "New One"},
        retired_handoffs=[h for h in expanded if h["action"] == "Retired"],
    )
    assert "devops/legacy-one.md" not in reconciled_art_readme
    assert "Trail: [New One](devops/new-one.md) → [New Two](devops/new-two.md)" in reconciled_art_readme

    synthetic_archived = {
        "archive/devops/legacy-one.md": {
            "rel_path": "archive/devops/legacy-one.md",
            "archive_rel_path": "devops/legacy-one.md",
            "original_article_path": "articles/devops/legacy-one.md",
            "category": "devops",
            "title": "Legacy One",
            "date": date(2026, 7, 1),
            "status": "Retired (Superseded)",
            "retired_date": date(2026, 11, 20),
            "superseded_by": "articles/devops/new-one.md",
            "superseded_by_title": "New One",
            "reason": "Superseded by pure open-source New One.",
        }
    }
    arch_readme = reconcile_archive_readme(
        synthetic_archived,
        synthetic_articles,
        {p: meta["title"] for p, meta in synthetic_articles.items()},
    )
    assert "| [Legacy One](devops/legacy-one.md) | `devops` |" in arch_readme
    assert "[New One](../articles/devops/new-one.md)" in arch_readme

    changelog_sample = (
        "# Changelog\n\n---\n\n## November 2026\n\n### November 18, 2026\n"
        "* **Added:** [Legacy One](devops/legacy-one.md) — Old entry.\n"
        "* **Added:** [New Three](devops/new-three.md) — Initial.\n"
    )
    cl_out = reconcile_changelog(
        changelog_sample,
        synthetic_articles,
        cohorts,
        expanded,
        {p: meta["title"] for p, meta in synthetic_articles.items()},
        archived_articles=synthetic_archived,
    )
    assert "* **Added:** [New One](devops/new-one.md)" in cl_out
    assert "* **Updated:** [Reciprocal Target](devops/recip-target.md)" in cl_out
    assert "* **Retired:** [Legacy One](../archive/devops/legacy-one.md)" in cl_out
    assert "* **Added:** [Legacy One](../archive/devops/legacy-one.md)" in cl_out

    # Verify repeated multi-day insertions never accumulate blank lines & sanitize injected newlines/HTML
    dirty_handoff = [
        {
            "action": "Added",
            "article_path": "articles/devops/new-two.md",
            "title": "New Two",
            "date": "November 22, 2026",
            "changelog_summary": "Safe note <script>x</script>\n## Injected Heading",
        }
    ]
    cl_out_2 = reconcile_changelog(
        cl_out,
        synthetic_articles,
        cohorts,
        dirty_handoff,
        {p: meta["title"] for p, meta in synthetic_articles.items()},
    )
    assert "\n\n\n" not in cl_out_2, f"Accumulated blank lines in changelog:\n{cl_out_2}"
    assert "<script>" not in cl_out_2 and "\n## Injected Heading" not in cl_out_2

    try:
        expand_reciprocal_handoffs(
            [{
                "action": "Added",
                "article_path": "articles/devops/new-one.md",
                "title": "New One",
                "date": "November 20, 2026",
                "changelog_summary": "Created",
                "reciprocal_articles_touched": ["articles/devops/non-existent.md"],
            }],
            synthetic_articles,
        )
        raise AssertionError("Expected ValueError for non-existent reciprocal article path")
    except ValueError:
        pass

    # Verify Phase 10 trails.json retirement rewiring & bounded block rendering delegation
    with tempfile.TemporaryDirectory() as trails_tmp:
        t_root = Path(trails_tmp)
        for rel in (
            "articles/philosophy/one.md",
            "articles/philosophy/two.md",
            "articles/design/three.md",
            "articles/devops/four.md",
            "articles/devops/four-new.md",
        ):
            p = t_root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"# {p.stem.title()}\n\n**Date:** December 15, 2026\n", encoding="utf-8")
        sample_manifest = {
            "schema_version": 1,
            "arcs": [
                {
                    "id": "ARC-01",
                    "title": "Test Arc",
                    "slug": "test-arc",
                    "status": "active",
                    "thesis": "Arc thesis.",
                    "articles": [
                        "articles/philosophy/one.md",
                        "articles/philosophy/two.md",
                    ],
                }
            ],
            "trails": [
                {
                    "id": "TRAIL-01",
                    "title": "Test Trail",
                    "status": "active",
                    "thesis": "Trail thesis.",
                    "audience": "Engineers",
                    "arc_refs": ["ARC-01"],
                    "articles": [
                        "articles/philosophy/one.md",
                        "articles/philosophy/two.md",
                        "articles/design/three.md",
                        "articles/devops/four.md",
                    ],
                }
            ],
        }
        rewired_manifest, t_changed, t_warn = rewrite_retirement_in_manifest(
            sample_manifest, {"articles/devops/four.md": "articles/devops/four-new.md"}
        )
        assert t_changed and not t_warn
        rendered_block = render_arcs_and_trails_block(
            t_root,
            rewired_manifest,
            display_titles={
                "articles/philosophy/one.md": "One",
                "articles/philosophy/two.md": "Two",
                "articles/design/three.md": "Three",
                "articles/devops/four-new.md": "Four New",
            },
        )
        readme_after = apply_trails_section(sample_articles_readme, rendered_block)
        assert "<!-- BEGIN:ARCS_AND_TRAILS -->" in readme_after
        assert "[Four New](devops/four-new.md)" in readme_after

    print(
        "✅ reconcile_indexes.py self-test passed "
        "(reciprocal handoff expansion, retirement/archive reconciliation, trails delegation, badge exclusivity & changelog verified)."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Single-writer index, badge, review, archive & changelog reconciler.")
    parser.add_argument("--handoff", help="JSON string of one INDEX_HANDOFF_SCHEMA object or array.")
    parser.add_argument("--handoff-file", help="Path to JSON file containing handoff payload(s).")
    parser.add_argument("--dry-run", action="store_true", help="Preview mutations without writing files.")
    parser.add_argument("--skip-verify", action="store_true", help="Skip running bash verify_links.sh.")
    parser.add_argument("--self-test", action="store_true", help="Run offline unit self-test.")
    args = parser.parse_args()

    if args.self_test:
        _run_self_test()
        return 0

    handoffs = load_handoffs(args.handoff, args.handoff_file)
    for h in handoffs:
        for key in ("article_path", "archive_path", "superseded_by", "archived_review_path"):
            if h.get(key):
                safe_repo_path(REPO_ROOT, h[key])
        if h.get("review_move", {}).get("report_path"):
            safe_repo_path(REPO_ROOT, h["review_move"]["report_path"])
        for recip in h.get("reciprocal_articles_touched") or []:
            safe_repo_path(REPO_ROOT, recip)

    lock_ctx = contextlib.nullcontext() if args.dry_run else repo_write_lock(REPO_ROOT, "reconcile-indexes")
    with lock_ctx:
        articles = scan_articles(REPO_ROOT)
        archived_articles = scan_archived_articles(REPO_ROOT)
        handoffs = expand_reciprocal_handoffs(handoffs, articles)

        root_readme_path = REPO_ROOT / "README.md"
        articles_readme_path = REPO_ROOT / "articles" / "README.md"
        changelog_path = REPO_ROOT / "articles" / "CHANGELOG.md"
        reviews_readme_path = REPO_ROOT / "reviews" / "README.md"
        archive_readme_path = REPO_ROOT / "archive" / "README.md"

        root_readme_orig = root_readme_path.read_text(encoding="utf-8")
        articles_readme_orig = articles_readme_path.read_text(encoding="utf-8")
        changelog_orig = changelog_path.read_text(encoding="utf-8")
        reviews_readme_orig = reviews_readme_path.read_text(encoding="utf-8")

        existing_state = parse_existing_badges_and_titles(root_readme_orig, articles_readme_orig)
        cohorts = compute_badge_cohorts(articles, existing_state, handoffs)

        handoff_titles = {h["article_path"]: h["title"] for h in handoffs}
        handoff_summaries = {
            h["article_path"]: h["changelog_summary"]
            for h in handoffs
            if h["action"] in {"Updated", "Simplified", "Reviewed & Updated"}
        }
        retired_handoffs = [h for h in handoffs if h["action"] == "Retired"]
        has_archive = bool(archived_articles) or archive_readme_path.exists()

        articles_readme_new, final_titles = reconcile_articles_readme(
            articles_readme_orig,
            articles,
            cohorts,
            handoff_titles,
            retired_handoffs=retired_handoffs,
            archived_articles=archived_articles,
        )
        trails_manifest_path = REPO_ROOT / "articles" / "trails.json"
        changed = False
        if trails_manifest_path.is_file():
            trails_manifest = load_trails_manifest(REPO_ROOT)
            if retired_handoffs:
                retired_map = {h["article_path"]: h.get("superseded_by") for h in retired_handoffs}
                trails_manifest, trails_changed, trail_warnings = rewrite_retirement_in_manifest(
                    trails_manifest, retired_map
                )
                for warning in trail_warnings:
                    print(f"⚠️ {warning}")
                if trails_changed:
                    changed |= write_if_changed(
                        trails_manifest_path,
                        json.dumps(trails_manifest, indent=2) + "\n",
                        args.dry_run,
                    )
            rendered_trails = render_arcs_and_trails_block(
                REPO_ROOT, trails_manifest, display_titles=final_titles
            )
            articles_readme_new = apply_trails_section(articles_readme_new, rendered_trails)

        root_readme_new = reconcile_root_readme(
            root_readme_orig,
            articles,
            cohorts,
            final_titles,
            existing_state,
            handoff_summaries,
            has_archive=has_archive,
        )
        reviews_readme_new = reconcile_reviews_readme(
            reviews_readme_orig,
            REPO_ROOT,
            handoffs,
            final_titles,
        )
        changelog_new = reconcile_changelog(
            changelog_orig,
            articles,
            cohorts,
            handoffs,
            final_titles,
            archived_articles=archived_articles,
        )

        changed |= write_if_changed(articles_readme_path, articles_readme_new, args.dry_run)
        changed |= write_if_changed(root_readme_path, root_readme_new, args.dry_run)
        changed |= write_if_changed(reviews_readme_path, reviews_readme_new, args.dry_run)
        changed |= write_if_changed(changelog_path, changelog_new, args.dry_run)
        if has_archive:
            archive_readme_new = reconcile_archive_readme(archived_articles, articles, final_titles)
            changed |= write_if_changed(archive_readme_path, archive_readme_new, args.dry_run)

        if not changed:
            print(
                f"ℹ️ No index/changelog drift detected ({len(articles)} articles, "
                f"{len(cohorts['new_cohort_list'])}/{cohorts['expected_new_count']} [NEW], "
                f"{len(cohorts['updated_cohort_list'])}/5 [UPDATED])."
            )

    if not args.dry_run and not args.skip_verify:
        proc = subprocess.run(["bash", "verify_links.sh"], cwd=str(REPO_ROOT), env=get_uv_env(), check=False)
        return proc.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
