#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Deterministic File-Over-App Narrative Arcs & Cross-Cutting Reading Trails engine (Option R3).

Manages `articles/trails.json` (canonical JSON Schema-validated manifest), deterministically
renders bounded Arc & Trail sections in `articles/README.md`, rewires retired/superseded
paths on retirement, computes link-graph & continuity telemetry, and supports progressive
Phase 10C in-article `<!-- BEGIN:ARC_NAV -->` breadcrumb synchronization.

Usage:
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/manage_trails.py --render
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/manage_trails.py --verify
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/manage_trails.py --report-graph
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/manage_trails.py --sync-nav --arcs ARC-01 --dry-run
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/organize_readme/scripts/manage_trails.py --self-test
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import glob
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
SCHEMAS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "review_article" / "scripts"
if str(SCHEMAS_DIR) not in sys.path:
    sys.path.insert(0, str(SCHEMAS_DIR))

from schemas import (  # noqa: E402
    TRAILS_MANIFEST_SCHEMA,
    SchemaValidationError,
    atomic_write_text,
    extract_markdown_links,
    repo_write_lock,
    safe_repo_path,
    sanitize_inline_markdown,
    validate_against_schema,
    verify_article_mutation,
)

CURRENT_SCHEMA_VERSION = 1
SCHEMA_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}

BEGIN_MARKER = "<!-- BEGIN:ARCS_AND_TRAILS -->"
END_MARKER = "<!-- END:ARCS_AND_TRAILS -->"
ARC_NAV_BEGIN = "<!-- BEGIN:ARC_NAV -->"
ARC_NAV_END = "<!-- END:ARC_NAV -->"

ACTIVE_ARTICLE_PATH_RE = re.compile(r"^articles/([a-z0-9-]+)/([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")


def _escape_cell(text: str) -> str:
    return sanitize_inline_markdown(text).replace("|", "\\|")


def _normalize_article_rel(raw_path: str) -> str:
    cleaned = str(raw_path).strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned.removeprefix("./")
    return os.path.normpath(cleaned).replace(os.sep, "/")


def migrate_schema(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate a trails manifest payload forward to CURRENT_SCHEMA_VERSION before validation."""
    if not isinstance(data, dict):
        raise SchemaValidationError(f"Trails manifest must be a JSON object, got {type(data).__name__}.")
    raw_version = data.get("schema_version")
    if isinstance(raw_version, bool) or not isinstance(raw_version, int):
        raise SchemaValidationError(
            f"Trails manifest schema_version must be an integer >= 1, got {raw_version!r}."
        )
    if raw_version < 1:
        raise SchemaValidationError(f"Unsupported trails manifest schema_version: {raw_version}.")
    if raw_version > CURRENT_SCHEMA_VERSION:
        raise SchemaValidationError(
            f"Trails manifest schema_version {raw_version} is newer than supported version {CURRENT_SCHEMA_VERSION}."
        )

    migrated = copy.deepcopy(data)
    version = raw_version
    while version < CURRENT_SCHEMA_VERSION:
        migrator = SCHEMA_MIGRATIONS.get(version)
        if migrator is None:
            raise SchemaValidationError(
                f"No schema migration registered from schema_version {version} to {version + 1}."
            )
        migrated = migrator(migrated)
        version += 1
        migrated["schema_version"] = version
    return migrated


def load_manifest(repo_root: Path) -> dict[str, Any]:
    """Load, migrate, and schema-validate `articles/trails.json`."""
    manifest_path = safe_repo_path(repo_root, "articles/trails.json")
    if not manifest_path.is_file():
        raise SchemaValidationError("Missing canonical manifest: articles/trails.json")
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SchemaValidationError(f"Invalid JSON in articles/trails.json: {exc}") from exc
    migrated = migrate_schema(raw)
    validate_against_schema(migrated, TRAILS_MANIFEST_SCHEMA, "trails_manifest")
    return migrated


def _extract_article_edges(repo_root: Path, article_paths: list[str]) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    article_set = set(article_paths)
    out_edges: dict[str, set[str]] = {p: set() for p in article_paths}
    in_edges: dict[str, set[str]] = {p: set() for p in article_paths}
    for rel_path in article_paths:
        abs_path = repo_root / rel_path
        if not abs_path.is_file():
            continue
        text = abs_path.read_text(encoding="utf-8")
        art_dir = os.path.dirname(rel_path)
        for link in extract_markdown_links(text):
            if link.startswith(("http://", "https://", "mailto:")) or not link.endswith(".md"):
                continue
            resolved = os.path.normpath(os.path.join(art_dir, link)).replace(os.sep, "/")
            if resolved in article_set and resolved != rel_path:
                out_edges[rel_path].add(resolved)
                in_edges[resolved].add(rel_path)
    return out_edges, in_edges


def validate_manifest_invariants(
    repo_root: Path,
    data: dict[str, Any],
    enforce_arc_continuity: bool = False,
) -> list[str]:
    """Validate structural, uniqueness, path-containment, and cross-category invariants."""
    errors: list[str] = []
    arcs = data.get("arcs", [])
    trails = data.get("trails", [])

    seen_arc_ids: set[str] = set()
    seen_arc_slugs: set[str] = set()
    for idx, arc in enumerate(arcs):
        aid = arc.get("id", f"arc[{idx}]")
        slug = arc.get("slug", "")
        if aid in seen_arc_ids:
            errors.append(f"[Check 13] Duplicate arc ID in articles/trails.json: {aid}")
        seen_arc_ids.add(aid)
        if slug in seen_arc_slugs:
            errors.append(f"[Check 13] Duplicate arc slug in articles/trails.json: {slug}")
        seen_arc_slugs.add(slug)

        arts = arc.get("articles", [])
        if arc.get("status") == "active" and len(arts) < 2:
            errors.append(f"[Check 13] Active arc {aid} must have >= 2 articles, found {len(arts)}.")

        seen_in_arc: set[str] = set()
        for raw_ap in arts:
            ap = _normalize_article_rel(raw_ap)
            if ap in seen_in_arc:
                errors.append(f"[Check 13] Duplicate article inside {aid}: {ap}")
            seen_in_arc.add(ap)
            if ap.startswith("archive/") or ap.startswith("scratch/") or not ACTIVE_ARTICLE_PATH_RE.match(ap):
                errors.append(f"[Check 13] Invalid/non-active article path in {aid}: {raw_ap}")
                continue
            try:
                resolved = safe_repo_path(repo_root, ap)
            except SchemaValidationError as exc:
                errors.append(f"[Check 13] Unsafe article path in {aid}: {exc}")
                continue
            if not resolved.is_file():
                errors.append(f"[Check 13] Missing article target in {aid}: {ap}")

    seen_trail_ids: set[str] = set()
    for idx, trail in enumerate(trails):
        tid = trail.get("id", f"trail[{idx}]")
        if tid in seen_trail_ids:
            errors.append(f"[Check 13] Duplicate trail ID in articles/trails.json: {tid}")
        seen_trail_ids.add(tid)

        for ref in trail.get("arc_refs", []):
            if ref not in seen_arc_ids:
                errors.append(f"[Check 13] Trail {tid} references unknown arc_ref {ref!r}.")

        arts = trail.get("articles", [])
        if trail.get("status") == "active" and len(arts) < 4:
            errors.append(f"[Check 13] Active trail {tid} must have >= 4 articles, found {len(arts)}.")

        seen_in_trail: set[str] = set()
        cats: set[str] = set()
        for raw_ap in arts:
            ap = _normalize_article_rel(raw_ap)
            if ap in seen_in_trail:
                errors.append(f"[Check 13] Duplicate article inside {tid}: {ap}")
            seen_in_trail.add(ap)
            m = ACTIVE_ARTICLE_PATH_RE.match(ap)
            if ap.startswith("archive/") or ap.startswith("scratch/") or not m:
                errors.append(f"[Check 13] Invalid/non-active article path in {tid}: {raw_ap}")
                continue
            cats.add(m.group(1))
            try:
                resolved = safe_repo_path(repo_root, ap)
            except SchemaValidationError as exc:
                errors.append(f"[Check 13] Unsafe article path in {tid}: {exc}")
                continue
            if not resolved.is_file():
                errors.append(f"[Check 13] Missing article target in {tid}: {ap}")

        if trail.get("status") == "active" and len(cats) < 2:
            errors.append(
                f"[Check 13] Active Cross-Cutting Reading Trail {tid} must span >= 2 categories, found {sorted(cats)}."
            )

    if enforce_arc_continuity and not errors:
        active_arc_articles = sorted(
            {
                _normalize_article_rel(ap)
                for arc in arcs
                if arc.get("status") == "active"
                for ap in arc.get("articles", [])
            }
        )
        out_edges, _ = _extract_article_edges(repo_root, active_arc_articles)
        for arc in arcs:
            if arc.get("status") != "active":
                continue
            seq = [_normalize_article_rel(ap) for ap in arc.get("articles", [])]
            for u, v in zip(seq, seq[1:]):
                if v not in out_edges.get(u, set()) and u not in out_edges.get(v, set()):
                    errors.append(
                        f"[Check 13] Active arc {arc['id']} lacks direct link between adjacent parts: {u} <-> {v}"
                    )

    return errors


def collect_display_titles(repo_root: Path, articles_readme_text: str | None = None) -> dict[str, str]:
    """Collect canonical display titles from `articles/README.md` (`## Article Index` downward), falling back to H1."""
    titles: dict[str, str] = {}
    readme_path = repo_root / "articles" / "README.md"
    if articles_readme_text is None and readme_path.is_file():
        articles_readme_text = readme_path.read_text(encoding="utf-8")

    if articles_readme_text:
        in_index = False
        for line in articles_readme_text.splitlines():
            if line.strip() == "## Article Index":
                in_index = True
                continue
            if not in_index:
                continue
            m = re.match(r"^\s*-\s*\[([^\]]+)\]\(([^)]+\.md)\)", line)
            if m:
                rel_full = os.path.normpath(os.path.join("articles", m.group(2))).replace(os.sep, "/")
                titles[rel_full] = m.group(1).strip()

    for abs_str in sorted(glob.glob(str(repo_root / "articles" / "**" / "*.md"), recursive=True)):
        rel_path = Path(abs_str).relative_to(repo_root).as_posix()
        if rel_path in {"articles/README.md", "articles/CHANGELOG.md"} or rel_path in titles:
            continue
        head = Path(abs_str).read_text(encoding="utf-8")[:1500]
        h1 = re.search(r"^#\s+(.+?)\s*$", head, flags=re.MULTILINE)
        titles[rel_path] = h1.group(1).strip() if h1 else Path(abs_str).stem
    return titles


def render_arcs_and_trails_block(
    repo_root: Path,
    manifest: dict[str, Any],
    display_titles: dict[str, str] | None = None,
) -> str:
    """Deterministically render the bounded Narrative Arcs & Cross-Cutting Reading Trails markdown block."""
    titles = display_titles if display_titles is not None else collect_display_titles(repo_root)
    arcs = manifest.get("arcs", [])
    trails = manifest.get("trails", [])

    def _title_for(rel_path: str) -> str:
        raw = titles.get(rel_path)
        if not raw:
            abs_p = repo_root / rel_path
            if abs_p.is_file():
                h1 = re.search(r"^#\s+(.+?)\s*$", abs_p.read_text(encoding="utf-8")[:1500], flags=re.MULTILINE)
                raw = h1.group(1).strip() if h1 else Path(rel_path).stem
            else:
                raw = Path(rel_path).stem
        return sanitize_inline_markdown(raw)

    def _art_rel(rel_path: str) -> str:
        return rel_path.removeprefix("articles/")

    lines: list[str] = [
        BEGIN_MARKER,
        "## Narrative & Technical Arcs",
        "",
        "Sequential multi-part series (`Part 1 → Part N`) exploring one evolving thesis, protocol stack, or craft progression—maintained canonically in [`trails.json`](trails.json):",
        "",
        "| ID | Arc | Category | Progression (`Part 1 → Part N`) |",
        "| :--- | :--- | :--- | :--- |",
    ]

    for arc in arcs:
        arc_id = sanitize_inline_markdown(arc["id"])
        arc_title = _escape_cell(arc["title"])
        arc_thesis = _escape_cell(arc["thesis"])
        art_paths = [_normalize_article_rel(p) for p in arc["articles"]]
        cats: list[str] = []
        for ap in art_paths:
            m = ACTIVE_ARTICLE_PATH_RE.match(ap)
            cat = m.group(1) if m else "other"
            if cat not in cats:
                cats.append(cat)
        cat_label = " + ".join(f"`{c}`" for c in cats)
        prog_links = " → ".join(
            f"[{_escape_cell(_title_for(ap))}]({_art_rel(ap)})" for ap in art_paths
        )
        lines.append(f"| `{arc_id}` | **{arc_title}** — {arc_thesis} | {cat_label} | {prog_links} |")

    lines.extend([
        "",
        "## Cross-Cutting Reading Trails",
        "",
        "Curated thematic journeys that span multiple folders—combining narrative arcs with cross-category bridge essays:",
        "",
    ])

    for trail in trails:
        trail_title = sanitize_inline_markdown(trail["title"])
        trail_thesis = sanitize_inline_markdown(trail["thesis"])
        art_paths = [_normalize_article_rel(p) for p in trail["articles"]]
        cats = sorted(
            {
                m.group(1)
                for ap in art_paths
                if (m := ACTIVE_ARTICLE_PATH_RE.match(ap)) is not None
            }
        )
        arc_refs = trail.get("arc_refs", [])
        arc_meta = f" · Embeds {', '.join(f'`{r}`' for r in arc_refs)}" if arc_refs else ""
        lines.append(f"* **{trail_title}:** *({len(cats)} categories{arc_meta})* — {trail_thesis}  ")
        trail_links = " → ".join(
            f"[{_title_for(ap)}]({_art_rel(ap)})" for ap in art_paths
        )
        lines.append(f"  {trail_links}")

    lines.append(END_MARKER)
    return "\n".join(lines)


def apply_trails_section(articles_readme_text: str, rendered_block: str) -> str:
    """Replace the bounded Arcs & Trails block (or legacy Cross-Cutting Reading Trails section) deterministically."""
    if BEGIN_MARKER in articles_readme_text and END_MARKER in articles_readme_text:
        pattern = re.compile(
            re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER),
            flags=re.DOTALL,
        )
        return pattern.sub(lambda _m: rendered_block, articles_readme_text, count=1)

    legacy_re = re.compile(
        r"^## Cross-Cutting Reading Trails\s*\n.*?(?=^## Article Index\b)",
        flags=re.MULTILINE | re.DOTALL,
    )
    if legacy_re.search(articles_readme_text):
        return legacy_re.sub(lambda _m: rendered_block + "\n\n", articles_readme_text, count=1)

    idx_marker = "## Article Index"
    if idx_marker in articles_readme_text:
        return articles_readme_text.replace(idx_marker, rendered_block + "\n\n" + idx_marker, 1)
    return articles_readme_text.rstrip() + "\n\n" + rendered_block + "\n"


def rewrite_retirement_in_manifest(
    manifest: dict[str, Any],
    retired_map: dict[str, str | None],
) -> tuple[dict[str, Any], bool, list[str]]:
    """Replace superseded paths or remove archived-without-replacement paths in `articles/trails.json`."""
    updated = copy.deepcopy(manifest)
    changed = False
    warnings: list[str] = []

    norm_retired = {
        _normalize_article_rel(k): (_normalize_article_rel(v) if v else None)
        for k, v in retired_map.items()
    }

    for group_name, min_len in (("arcs", 2), ("trails", 4)):
        for entry in updated.get(group_name, []):
            orig_list = [_normalize_article_rel(p) for p in entry.get("articles", [])]
            new_list: list[str] = []
            seen: set[str] = set()
            for ap in orig_list:
                candidate = norm_retired.get(ap, ap) if ap in norm_retired else ap
                if candidate is None:
                    continue
                if candidate not in seen:
                    new_list.append(candidate)
                    seen.add(candidate)
            if new_list != orig_list:
                entry["articles"] = new_list
                changed = True
                if len(new_list) < min_len and entry.get("status") == "active":
                    entry["status"] = "incubating"
                    warnings.append(
                        f"{entry['id']} dropped below {min_len} articles after retirement and was marked 'incubating'."
                    )
                if group_name == "trails" and entry.get("status") == "active":
                    cats = {
                        m.group(1)
                        for p in new_list
                        if (m := ACTIVE_ARTICLE_PATH_RE.match(p)) is not None
                    }
                    if len(cats) < 2:
                        entry["status"] = "incubating"
                        warnings.append(
                            f"{entry['id']} dropped below 2 categories after retirement and was marked 'incubating'."
                        )

    return updated, changed, warnings


def compute_graph_report(repo_root: Path, manifest: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute link-graph, category coverage, and Arc/Trail continuity telemetry."""
    if manifest is None:
        manifest = load_manifest(repo_root)

    articles_dir = repo_root / "articles"
    all_articles = sorted(
        Path(p).relative_to(repo_root).as_posix()
        for p in glob.glob(str(articles_dir / "**" / "*.md"), recursive=True)
        if Path(p).relative_to(repo_root).as_posix() not in {"articles/README.md", "articles/CHANGELOG.md"}
    )
    out_edges, in_edges = _extract_article_edges(repo_root, all_articles)

    total_directed_edges = sum(len(v) for v in out_edges.values())
    asymmetric_edges = sum(
        1 for u, targets in out_edges.items() for v in targets if u not in out_edges.get(v, set())
    )
    isolated_articles = [p for p in all_articles if not out_edges[p] and not in_edges[p]]

    arc_articles: set[str] = set()
    arc_pairs_total = 0
    arc_pairs_linked = 0
    missing_arc_adjacent_pairs: list[dict[str, str]] = []
    for arc in manifest.get("arcs", []):
        seq = [_normalize_article_rel(p) for p in arc.get("articles", [])]
        arc_articles.update(seq)
        for u, v in zip(seq, seq[1:]):
            arc_pairs_total += 1
            if v in out_edges.get(u, set()) or u in out_edges.get(v, set()):
                arc_pairs_linked += 1
            else:
                missing_arc_adjacent_pairs.append({"arc_id": arc["id"], "from": u, "to": v})

    trail_articles: set[str] = set()
    trail_pairs_total = 0
    trail_pairs_linked = 0
    for trail in manifest.get("trails", []):
        seq = [_normalize_article_rel(p) for p in trail.get("articles", [])]
        trail_articles.update(seq)
        for u, v in zip(seq, seq[1:]):
            trail_pairs_total += 1
            if v in out_edges.get(u, set()) or u in out_edges.get(v, set()):
                trail_pairs_linked += 1

    combined_articles = arc_articles | trail_articles
    total_count = len(all_articles)
    cat_totals = Counter(p.split("/")[1] for p in all_articles)
    cat_covered = Counter(p.split("/")[1] for p in combined_articles if p in set(all_articles))

    def _pct(num: int, den: int) -> float:
        return round((num / den) * 100.0, 1) if den > 0 else 0.0

    by_category = {
        cat: {
            "covered": cat_covered[cat],
            "total": cat_totals[cat],
            "coverage_pct": _pct(cat_covered[cat], cat_totals[cat]),
        }
        for cat in sorted(cat_totals)
    }

    return {
        "total_articles": total_count,
        "arcs_count": len(manifest.get("arcs", [])),
        "reading_trails_count": len(manifest.get("trails", [])),
        "arc_unique_articles": len(arc_articles),
        "trail_unique_articles": len(trail_articles),
        "combined_unique_articles": len(combined_articles),
        "arc_coverage_pct": _pct(len(arc_articles), total_count),
        "trail_coverage_pct": _pct(len(trail_articles), total_count),
        "combined_arc_trail_coverage_pct": _pct(len(combined_articles), total_count),
        "directed_edges": total_directed_edges,
        "asymmetric_edges": asymmetric_edges,
        "isolated_articles_count": len(isolated_articles),
        "isolated_articles": isolated_articles,
        "arc_adjacent_pairs_linked": arc_pairs_linked,
        "arc_adjacent_pairs_total": arc_pairs_total,
        "arc_adjacent_continuity_pct": _pct(arc_pairs_linked, arc_pairs_total),
        "trail_adjacent_pairs_linked": trail_pairs_linked,
        "trail_adjacent_pairs_total": trail_pairs_total,
        "trail_adjacent_continuity_pct": _pct(trail_pairs_linked, trail_pairs_total),
        "missing_arc_adjacent_pairs": missing_arc_adjacent_pairs,
        "by_category": by_category,
    }


def _render_graph_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Arcs, Trails & Link-Graph Report",
        "",
        f"- **Active Articles:** {report['total_articles']}",
        f"- **Narrative & Technical Arcs:** {report['arcs_count']} ({report['arc_unique_articles']} articles, {report['arc_coverage_pct']}%)",
        f"- **Cross-Cutting Reading Trails:** {report['reading_trails_count']} ({report['trail_unique_articles']} articles, {report['trail_coverage_pct']}%)",
        f"- **Combined Coverage (`Arcs ∪ Trails`):** {report['combined_unique_articles']}/{report['total_articles']} ({report['combined_arc_trail_coverage_pct']}%)",
        f"- **Directed Article Edges:** {report['directed_edges']} ({report['asymmetric_edges']} asymmetric)",
        f"- **Isolated Articles (`0` in & `0` out):** {report['isolated_articles_count']}",
        f"- **Arc Adjacent-Pair Continuity:** {report['arc_adjacent_pairs_linked']}/{report['arc_adjacent_pairs_total']} ({report['arc_adjacent_continuity_pct']}%)",
        f"- **Trail Adjacent-Pair Continuity:** {report['trail_adjacent_pairs_linked']}/{report['trail_adjacent_pairs_total']} ({report['trail_adjacent_continuity_pct']}%)",
        "",
        "## Category Coverage",
    ]
    for cat, stats in report["by_category"].items():
        lines.append(f"- `{cat}`: {stats['covered']}/{stats['total']} ({stats['coverage_pct']}%)")
    return "\n".join(lines) + "\n"


def sync_arc_nav_blocks(
    repo_root: Path,
    manifest: dict[str, Any],
    arc_ids: set[str] | None = None,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Inject or refresh compact `<!-- BEGIN:ARC_NAV -->` breadcrumbs beneath top metadata (Phase 10C)."""
    titles = collect_display_titles(repo_root)
    trails_by_article: dict[str, list[str]] = defaultdict(list)
    for trail in manifest.get("trails", []):
        for ap in trail.get("articles", []):
            trails_by_article[_normalize_article_rel(ap)].append(sanitize_inline_markdown(trail["title"]))

    results: list[dict[str, Any]] = []
    for arc in manifest.get("arcs", []):
        if arc.get("status") != "active":
            continue
        if arc_ids is not None and arc["id"] not in arc_ids:
            continue
        seq = [_normalize_article_rel(p) for p in arc.get("articles", [])]
        total_parts = len(seq)
        arc_title = sanitize_inline_markdown(arc["title"])

        for idx, rel_path in enumerate(seq):
            abs_path = safe_repo_path(repo_root, rel_path)
            orig_text = abs_path.read_text(encoding="utf-8")
            art_dir = os.path.dirname(rel_path)
            index_rel = os.path.relpath("articles/README.md", start=art_dir).replace(os.sep, "/")

            nav_parts: list[str] = [f"**Arc:** [{arc_title}]({index_rel}#narrative--technical-arcs) *(Part {idx + 1} of {total_parts})*"]
            if idx > 0:
                prev_ap = seq[idx - 1]
                prev_rel = os.path.relpath(prev_ap, start=art_dir).replace(os.sep, "/")
                prev_title = sanitize_inline_markdown(titles.get(prev_ap, Path(prev_ap).stem))
                nav_parts.append(f"**Prev:** [{prev_title}]({prev_rel})")
            if idx + 1 < total_parts:
                next_ap = seq[idx + 1]
                next_rel = os.path.relpath(next_ap, start=art_dir).replace(os.sep, "/")
                next_title = sanitize_inline_markdown(titles.get(next_ap, Path(next_ap).stem))
                nav_parts.append(f"**Next:** [{next_title}]({next_rel})")

            trail_names = trails_by_article.get(rel_path, [])
            lines_out = [
                ARC_NAV_BEGIN,
                f"> {' · '.join(nav_parts)}",
            ]
            if trail_names:
                lines_out.append(f"> **Reading Trails:** {', '.join(trail_names)}")
            lines_out.append(ARC_NAV_END)
            nav_block = "\n".join(lines_out)

            if ARC_NAV_BEGIN in orig_text and ARC_NAV_END in orig_text:
                new_text = re.sub(
                    re.escape(ARC_NAV_BEGIN) + r".*?" + re.escape(ARC_NAV_END),
                    lambda _m: nav_block,
                    orig_text,
                    count=1,
                    flags=re.DOTALL,
                )
            else:
                file_lines = orig_text.splitlines()
                insert_idx = 0
                in_header_meta = False
                for i, ln in enumerate(file_lines[:30]):
                    stripped = ln.strip()
                    if i == 0 and stripped.startswith("# "):
                        insert_idx = i + 1
                        in_header_meta = True
                        continue
                    if in_header_meta:
                        if stripped == "" or re.match(r"^\*\*(Date|Last Updated|Review):\*\*", stripped):
                            insert_idx = i + 1
                            continue
                        break
                new_lines = file_lines[:insert_idx] + ["", nav_block] + file_lines[insert_idx:]
                new_text = "\n".join(new_lines)
                if orig_text.endswith("\n"):
                    new_text += "\n"

            changed = new_text != orig_text
            if changed and not dry_run:
                # Preserve Invariant 3 verification gate for every mutated article
                has_lu = bool(re.search(r"^\*\*Last Updated:\*\*", new_text[:2000], flags=re.MULTILINE))
                action = "Updated" if has_lu else "Added"
                if re.search(r"^## Changelog\s*$", new_text, flags=re.MULTILINE):
                    verify_article_mutation(orig_text, new_text, action, enforce_link_retention=True)
                atomic_write_text(abs_path, new_text)
            results.append({"arc_id": arc["id"], "article_path": rel_path, "changed": changed})

    return results


def verify_trails_integrity(repo_root: Path, enforce_arc_continuity: bool = False) -> list[str]:
    """Verify `articles/trails.json` schema, invariants, and exact rendered parity in `articles/README.md`."""
    errors: list[str] = []
    manifest_path = repo_root / "articles" / "trails.json"
    if not manifest_path.is_file():
        return ["[Check 13] Missing canonical manifest: articles/trails.json"]

    try:
        manifest = load_manifest(repo_root)
    except SchemaValidationError as exc:
        return [f"[Check 13] {exc}"]

    errors.extend(validate_manifest_invariants(repo_root, manifest, enforce_arc_continuity=enforce_arc_continuity))

    articles_readme_path = repo_root / "articles" / "README.md"
    if not articles_readme_path.is_file():
        errors.append("[Check 13] Missing articles/README.md.")
        return errors

    readme_text = articles_readme_path.read_text(encoding="utf-8")
    if BEGIN_MARKER not in readme_text or END_MARKER not in readme_text:
        errors.append(
            f"[Check 13] articles/README.md is missing bounded markers ({BEGIN_MARKER} ... {END_MARKER})."
        )
        return errors

    m = re.search(
        re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER),
        readme_text,
        flags=re.DOTALL,
    )
    actual_block = m.group(0) if m else ""
    expected_block = render_arcs_and_trails_block(repo_root, manifest, collect_display_titles(repo_root, readme_text))
    if actual_block != expected_block:
        errors.append(
            "[Check 13] articles/README.md Arcs & Cross-Cutting Reading Trails block is out of sync with articles/trails.json; run manage_trails.py --render."
        )
    return errors


def _write_test_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _run_self_test() -> None:
    """Offline self-test for migration, invariants, rendering, retirement rewiring, graph metrics & ARC_NAV."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_test_file(
            root / "articles" / "philosophy" / "part-one.md",
            "# Part One\n\n**Date:** March 3, 2026\n\nBody.\n\n## Related Articles\n\n- [Part Two](part-two.md)\n\n## Changelog\n\n- **Mar 03, 2026:** Initial publication.\n",
        )
        _write_test_file(
            root / "articles" / "philosophy" / "part-two.md",
            "# Part Two\n\n**Date:** March 4, 2026\n\nBody.\n\n## Related Articles\n\n- [Part One](part-one.md)\n\n## Changelog\n\n- **Mar 04, 2026:** Initial publication.\n",
        )
        _write_test_file(
            root / "articles" / "design" / "bridge-one.md",
            "# Bridge One\n\n**Date:** March 5, 2026\n\nBody.\n\n## Changelog\n\n- **Mar 05, 2026:** Initial publication.\n",
        )
        _write_test_file(
            root / "articles" / "devops" / "ops-one.md",
            "# Ops One\n\n**Date:** March 6, 2026\n\nBody.\n\n## Changelog\n\n- **Mar 06, 2026:** Initial publication.\n",
        )
        _write_test_file(
            root / "articles" / "devops" / "ops-replacement.md",
            "# Ops Replacement\n\n**Date:** March 7, 2026\n\nBody.\n\n## Changelog\n\n- **Mar 07, 2026:** Initial publication.\n",
        )

        manifest = {
            "schema_version": 1,
            "arcs": [
                {
                    "id": "ARC-01",
                    "title": "Phantom Arc",
                    "slug": "phantom-arc",
                    "status": "active",
                    "thesis": "Two-part test arc.",
                    "articles": [
                        "articles/philosophy/part-one.md",
                        "articles/philosophy/part-two.md",
                    ],
                }
            ],
            "trails": [
                {
                    "id": "TRAIL-01",
                    "title": "Cross Trail",
                    "status": "active",
                    "thesis": "Spanning three categories.",
                    "audience": "Engineers",
                    "arc_refs": ["ARC-01"],
                    "articles": [
                        "articles/philosophy/part-one.md",
                        "articles/philosophy/part-two.md",
                        "articles/design/bridge-one.md",
                        "articles/devops/ops-one.md",
                    ],
                }
            ],
        }
        _write_test_file(root / "articles" / "trails.json", json.dumps(manifest, indent=2) + "\n")
        readme_init = (
            "# Articles\n\n"
            "## Cross-Cutting Reading Trails\n\n"
            "* **Legacy:**\n  [Part One](philosophy/part-one.md)\n\n"
            "## Article Index\n\n"
            "### Design\n\n- [Bridge One](design/bridge-one.md)\n\n"
            "### DevOps & Infrastructure\n\n- [Ops One](devops/ops-one.md)\n- [Ops Replacement](devops/ops-replacement.md)\n\n"
            "### Philosophy\n\n- [Part One](philosophy/part-one.md)\n- [Part Two](philosophy/part-two.md)\n"
        )
        _write_test_file(root / "articles" / "README.md", readme_init)

        # 1. Render and verify Check 13 parity + adjacent continuity
        loaded = load_manifest(root)
        rendered = render_arcs_and_trails_block(root, loaded)
        assert "{{" not in rendered and "{%" not in rendered
        updated_readme = apply_trails_section(readme_init, rendered)
        _write_test_file(root / "articles" / "README.md", updated_readme)
        assert verify_trails_integrity(root, enforce_arc_continuity=True) == []

        # 2. Drift detection when README marker block is edited manually
        drifted = updated_readme.replace("Spanning three categories.", "Drifted text.")
        _write_test_file(root / "articles" / "README.md", drifted)
        assert len(verify_trails_integrity(root)) == 1
        _write_test_file(root / "articles" / "README.md", updated_readme)

        # 3. Single-category active trail must fail invariant check
        bad_manifest = copy.deepcopy(loaded)
        bad_manifest["trails"][0]["articles"] = [
            "articles/philosophy/part-one.md",
            "articles/philosophy/part-two.md",
            "articles/philosophy/part-one.md",
            "articles/philosophy/part-two.md",
        ]
        errs = validate_manifest_invariants(root, bad_manifest)
        assert any("Duplicate article" in e for e in errs)
        assert any(">= 2 categories" in e for e in errs)

        # 4. Retirement rewiring (supersede + duplicate collapse + archive removal)
        rewired, changed, warnings = rewrite_retirement_in_manifest(
            loaded,
            {"articles/devops/ops-one.md": "articles/devops/ops-replacement.md"},
        )
        assert changed and not warnings
        assert "articles/devops/ops-replacement.md" in rewired["trails"][0]["articles"]
        assert "articles/devops/ops-one.md" not in rewired["trails"][0]["articles"]

        # 5. Graph report metrics
        graph = compute_graph_report(root, loaded)
        assert graph["arcs_count"] == 1
        assert graph["reading_trails_count"] == 1
        assert graph["arc_adjacent_continuity_pct"] == 100.0
        assert graph["isolated_articles_count"] == 3

        # 6. sync_arc_nav_blocks preserves Invariant 3 and passes verify_article_mutation
        nav_res = sync_arc_nav_blocks(root, loaded, arc_ids={"ARC-01"}, dry_run=False)
        assert len(nav_res) == 2 and all(r["changed"] for r in nav_res)
        part1_text = (root / "articles" / "philosophy" / "part-one.md").read_text(encoding="utf-8")
        assert ARC_NAV_BEGIN in part1_text and "**Next:** [Part Two](part-two.md)" in part1_text
        # Idempotent second pass
        nav_res_2 = sync_arc_nav_blocks(root, loaded, arc_ids={"ARC-01"}, dry_run=False)
        assert all(not r["changed"] for r in nav_res_2)

        # 7. Migration guard rejects future schema version
        try:
            migrate_schema({"schema_version": 99, "arcs": [], "trails": []})
            raise AssertionError("Expected SchemaValidationError for schema_version 99")
        except SchemaValidationError:
            pass

    print(
        "✅ manage_trails.py self-test passed "
        "(schema migration, invariants, Check 13 parity, retirement rewiring, graph telemetry & ARC_NAV verified)."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage Narrative Arcs & Cross-Cutting Reading Trails (articles/trails.json).")
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT, help="Repository root path.")
    parser.add_argument("--render", action="store_true", help="Render Arcs & Reading Trails block into articles/README.md.")
    parser.add_argument("--verify", action="store_true", help="Verify articles/trails.json and articles/README.md parity (Check 13).")
    parser.add_argument("--enforce-continuity", action="store_true", help="Require adjacent links on all active Arcs during --verify.")
    parser.add_argument("--rewrite-retirement", help="JSON object mapping retired article paths to replacement paths (or null).")
    parser.add_argument("--sync-nav", action="store_true", help="Inject/update <!-- BEGIN:ARC_NAV --> breadcrumbs in active Arc articles.")
    parser.add_argument("--arcs", help="Comma-separated ARC-XX IDs to scope --sync-nav.")
    parser.add_argument("--report-graph", action="store_true", help="Print Arc, Trail, and link-graph telemetry.")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Output format for --report-graph.")
    parser.add_argument("--dry-run", action="store_true", help="Preview writes without modifying files.")
    parser.add_argument("--self-test", action="store_true", help="Run offline unit self-test.")
    args = parser.parse_args()

    if args.self_test:
        _run_self_test()
        return 0

    repo_root = args.repo_root.resolve()

    if args.verify:
        errs = verify_trails_integrity(repo_root, enforce_arc_continuity=args.enforce_continuity)
        if errs:
            for err in errs:
                print(err, file=sys.stderr)
            return 1
        manifest = load_manifest(repo_root)
        print(
            f"✅ Check 13 passed: articles/trails.json schema-valid and synced with articles/README.md "
            f"({len(manifest['arcs'])} arcs, {len(manifest['trails'])} reading trails)."
        )
        return 0

    if args.report_graph:
        report = compute_graph_report(repo_root)
        if args.format == "json":
            print(json.dumps(report, indent=2))
        else:
            print(_render_graph_markdown(report))
        return 0

    mutating = bool(args.render or args.rewrite_retirement or args.sync_nav)
    if not mutating:
        parser.print_help()
        return 0

    lock_ctx = contextlib.nullcontext() if args.dry_run else repo_write_lock(repo_root, "trails-manifest")
    with lock_ctx:
        manifest = load_manifest(repo_root)

        if args.rewrite_retirement:
            retired_map = json.loads(args.rewrite_retirement)
            if not isinstance(retired_map, dict):
                raise ValueError("--rewrite-retirement payload must be a JSON object.")
            manifest, m_changed, warnings = rewrite_retirement_in_manifest(manifest, retired_map)
            for w in warnings:
                print(f"⚠️ {w}")
            if m_changed:
                manifest_path = safe_repo_path(repo_root, "articles/trails.json")
                new_json = json.dumps(manifest, indent=2) + "\n"
                if args.dry_run:
                    print("[dry-run] Would update articles/trails.json")
                else:
                    atomic_write_text(manifest_path, new_json)
                    print("✅ Updated articles/trails.json")

        if args.render or args.rewrite_retirement:
            errs = validate_manifest_invariants(repo_root, manifest)
            if errs:
                for err in errs:
                    print(err, file=sys.stderr)
                return 1
            readme_path = safe_repo_path(repo_root, "articles/README.md")
            orig_readme = readme_path.read_text(encoding="utf-8")
            titles = collect_display_titles(repo_root, orig_readme)
            rendered = render_arcs_and_trails_block(repo_root, manifest, titles)
            new_readme = apply_trails_section(orig_readme, rendered)
            if new_readme != orig_readme:
                if args.dry_run:
                    print("[dry-run] Would update articles/README.md")
                else:
                    atomic_write_text(readme_path, new_readme)
                    print("✅ Updated articles/README.md (Arcs & Cross-Cutting Reading Trails)")
            else:
                print("ℹ️ articles/README.md Arcs & Cross-Cutting Reading Trails block already up to date.")

        if args.sync_nav:
            arc_filter = {a.strip() for a in args.arcs.split(",") if a.strip()} if args.arcs else None
            nav_results = sync_arc_nav_blocks(repo_root, manifest, arc_ids=arc_filter, dry_run=args.dry_run)
            changed_cnt = sum(1 for r in nav_results if r["changed"])
            prefix = "[dry-run] Would sync" if args.dry_run else "✅ Synced"
            print(f"{prefix} ARC_NAV breadcrumbs across {changed_cnt}/{len(nav_results)} arc article(s).")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
