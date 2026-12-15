#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Deterministic repository telemetry & identity-drift scanner for ThoughtsInWords.

Scans articles/, reviews/, archive/, plan/, README.md, articles/README.md, and
rubric-and-repo-alignment.md in read-only mode to surface:
  - Category, revision, review, archival, and Pure Open-Source Note counts
  - Structural & archival-history drift in README.md and companion docs
  - False [NEW] / [UPDATED] badge regex collisions in README.md
  - Oldest unreviewed seedlings & missing-metadata backlog candidates

Usage:
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py --format json
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/revaluate_garden/scripts/scan_garden_drift.py --self-test
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
import tempfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
TRAILS_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "organize_readme" / "scripts"
if str(TRAILS_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(TRAILS_SCRIPTS_DIR))

from manage_trails import compute_graph_report  # noqa: E402

DATE_PATTERNS = ("%B %d, %Y", "%b %d, %Y")


def parse_long_date(raw: str) -> date | None:
    cleaned = raw.strip()
    for fmt in DATE_PATTERNS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def strip_fenced_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def detect_false_badge_collisions(root_readme_text: str) -> list[str]:
    """Detect lines matching verify_links.sh Check 5/6 [NEW]/[UPDATED] regexes outside active cohort blocks."""
    cleaned = strip_fenced_code(root_readme_text)
    collisions: list[str] = []
    in_cohort_block = False

    for line in cleaned.splitlines():
        if line.startswith("* **Recent Additions (") or line.startswith("* **Recently Updated ("):
            in_cohort_block = True
            continue
        if in_cohort_block:
            if re.match(r"^\s+\*\s+\[", line):
                continue
            in_cohort_block = False

        if re.match(r"^\s*\*\s*\[[^\]]+\]\([^)]+\.md\).*\[(?:NEW|UPDATED)\]", line):
            collisions.append(line.strip())

    return collisions


def scan_repository(repo_root: Path, top_candidates: int = 10) -> dict[str, Any]:
    """Collect read-only repository metrics, drift warnings, and backlog candidates."""
    articles_dir = repo_root / "articles"
    article_files = sorted(
        Path(p)
        for p in glob.glob(str(articles_dir / "**" / "*.md"), recursive=True)
        if Path(p).relative_to(repo_root).as_posix() not in {"articles/README.md", "articles/CHANGELOG.md"}
    )

    category_counts: Counter[str] = Counter()
    updated_count = 0
    reviewed_header_count = 0
    scope_note_count = 0
    in_article_changelog_count = 0
    missing_date_articles: list[str] = []
    missing_related_articles: list[str] = []
    unreviewed_candidates: list[tuple[int, date, str, str]] = []

    for abs_path in article_files:
        rel_path = abs_path.relative_to(repo_root).as_posix()
        parts = abs_path.relative_to(articles_dir).parts
        category = parts[0] if len(parts) > 1 else "uncategorized"
        category_counts[category] += 1

        content = abs_path.read_text(encoding="utf-8")
        head = content[:1800]

        title_m = re.search(r"^#\s+(.+?)\s*$", head, flags=re.MULTILINE)
        title = title_m.group(1).strip() if title_m else abs_path.stem

        date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        pub_date = parse_long_date(date_m.group(1)) if date_m else None
        if pub_date is None:
            missing_date_articles.append(rel_path)

        if re.search(r"^\*\*Last Updated:\*\*\s*.+$", head, flags=re.MULTILINE):
            updated_count += 1

        has_review = bool(re.search(r"^\*\*Review:\*\*\s*.+$", head, flags=re.MULTILINE))
        if has_review:
            reviewed_header_count += 1
        else:
            unreviewed_candidates.append((0 if pub_date is None else 1, pub_date or date.min, rel_path, title))

        if "Scope & Licensing Note:" in content:
            scope_note_count += 1
        if re.search(r"^## Changelog\s*$", content, flags=re.MULTILINE):
            in_article_changelog_count += 1
        if not re.search(r"^## Related Articles\s*$", content, flags=re.MULTILINE):
            missing_related_articles.append(rel_path)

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

    plan_dir = repo_root / "plan"
    plan_files = (
        sorted(
            Path(p).relative_to(repo_root).as_posix()
            for p in glob.glob(str(plan_dir / "*.md"))
            if Path(p).name != "README.md"
        )
        if plan_dir.is_dir()
        else []
    )

    drift_warnings: list[str] = []

    # Root README structural & archival checks
    root_readme_path = repo_root / "README.md"
    root_checks: dict[str, Any] = {}
    if not root_readme_path.is_file():
        drift_warnings.append("Missing root README.md.")
    else:
        root_text = root_readme_path.read_text(encoding="utf-8")
        has_deviations = bool(re.search(r"^## Deviations & Revisions\s*$", root_text, flags=re.MULTILINE))
        has_history = bool(re.search(r"^## History & Archival Record\s*$", root_text, flags=re.MULTILINE))
        has_details_snapshot = "<details>" in root_text and "</details>" in root_text
        pillar_targets = [
            "./archive/README.md",
            "./articles/CHANGELOG.md",
            "./reviews/README.md",
            "./plan/README.md",
        ]
        missing_pillars = [t for t in pillar_targets if t not in root_text]
        badge_collisions = detect_false_badge_collisions(root_text)

        root_checks = {
            "has_deviations_section": has_deviations,
            "has_history_archival_section": has_history,
            "has_details_snapshot": has_details_snapshot,
            "missing_archival_pillars": missing_pillars,
            "false_badge_collisions": badge_collisions,
        }

        if not has_deviations:
            drift_warnings.append("README.md is missing '## Deviations & Revisions'.")
        if not has_history:
            drift_warnings.append("README.md is missing '## History & Archival Record'.")
        if not has_details_snapshot:
            drift_warnings.append("README.md is missing a collapsible '<details>' historical baseline snapshot.")
        if missing_pillars:
            drift_warnings.append(f"README.md is missing archival pillar links: {missing_pillars}")
        if badge_collisions:
            drift_warnings.append(
                f"README.md has {len(badge_collisions)} false [NEW]/[UPDATED] bullet regex collision(s) outside cohort blocks."
            )

    # articles/README.md companion parity checks
    articles_readme_path = articles_dir / "README.md"
    articles_readme_checks: dict[str, Any] = {}
    if not articles_readme_path.is_file():
        drift_warnings.append("Missing articles/README.md.")
    else:
        ar_text = articles_readme_path.read_text(encoding="utf-8")
        mentions_reviews = "../reviews/README.md" in ar_text
        mentions_archive = "../archive/README.md" in ar_text
        trails_m = re.search(
            r"^## Cross-Cutting Reading Trails\s*(.*?)(?=^##\s+|\Z)",
            ar_text,
            flags=re.MULTILINE | re.DOTALL,
        )
        trails_count = (
            len(re.findall(r"^\*\s+\*\*[^*]+:\*\*", trails_m.group(1), flags=re.MULTILINE))
            if trails_m
            else 0
        )
        articles_readme_checks = {
            "mentions_reviews_readme": mentions_reviews,
            "mentions_archive_readme": mentions_archive,
            "reading_trails_count": trails_count,
        }
        if not mentions_reviews:
            drift_warnings.append("articles/README.md does not reference ../reviews/README.md.")
        if not mentions_archive:
            drift_warnings.append("articles/README.md does not reference ../archive/README.md.")
        if trails_count < 3:
            drift_warnings.append(f"articles/README.md has only {trails_count} Cross-Cutting Reading Trails (expected >= 3).")

    # Rubric alignment checks
    rubric_path = repo_root / ".agent" / "skills" / "review_article" / "references" / "rubric-and-repo-alignment.md"
    rubric_checks: dict[str, Any] = {}
    if rubric_path.is_file():
        rubric_text = rubric_path.read_text(encoding="utf-8")
        has_eng_pitfall = "Engineer's Philosophy" in rubric_text or "Engineer’s Philosophy" in rubric_text
        has_scope_note = "Scope & Licensing Note:" in rubric_text
        rubric_checks = {
            "preserves_engineers_philosophy_pitfall": has_eng_pitfall,
            "preserves_scope_licensing_note": has_scope_note,
        }
        if not has_eng_pitfall:
            drift_warnings.append("rubric-and-repo-alignment.md dropped the Engineer's Philosophy pitfall check.")
        if not has_scope_note:
            drift_warnings.append("rubric-and-repo-alignment.md dropped the Scope & Licensing Note mandate.")
    else:
        drift_warnings.append("Missing .agent/skills/review_article/references/rubric-and-repo-alignment.md.")

    unreviewed_candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    top_unreviewed = [
        {
            "path": path,
            "title": title,
            "date": dt.isoformat() if has_date == 1 else None,
        }
        for has_date, dt, path, title in unreviewed_candidates[: max(0, top_candidates)]
    ]

    triage_counts = {
        "total": 0,
        "queued": 0,
        "in_progress": 0,
        "resolved": 0,
        "exempt": 0,
    }
    triage_queue_path = repo_root / "triage" / "queue.json"
    if triage_queue_path.is_file():
        try:
            tq_data = json.loads(triage_queue_path.read_text(encoding="utf-8"))
            tq_items = tq_data.get("items", [])
            triage_counts["total"] = len(tq_items)
            for item in tq_items:
                st = item.get("status")
                if st in triage_counts:
                    triage_counts[st] += 1
        except (OSError, json.JSONDecodeError):
            pass

    trails_manifest_path = articles_dir / "trails.json"
    graph_metrics: dict[str, Any] = {
        "arcs_count": 0,
        "reading_trails_count": articles_readme_checks.get("reading_trails_count", 0),
        "trail_coverage_pct": 0.0,
        "combined_arc_trail_coverage_pct": 0.0,
        "isolated_articles_count": 0,
        "arc_adjacent_continuity_pct": 0.0,
        "trail_adjacent_continuity_pct": 0.0,
    }
    if trails_manifest_path.is_file():
        try:
            gm = compute_graph_report(repo_root)
            graph_metrics = {
                "arcs_count": gm["arcs_count"],
                "reading_trails_count": gm["reading_trails_count"],
                "trail_coverage_pct": gm["trail_coverage_pct"],
                "combined_arc_trail_coverage_pct": gm["combined_arc_trail_coverage_pct"],
                "isolated_articles_count": gm["isolated_articles_count"],
                "arc_adjacent_continuity_pct": gm["arc_adjacent_continuity_pct"],
                "trail_adjacent_continuity_pct": gm["trail_adjacent_continuity_pct"],
            }
        except Exception as exc:  # noqa: BLE001
            drift_warnings.append(f"Failed to evaluate articles/trails.json graph metrics: {exc}")

    return {
        "counts": {
            "active_articles": len(article_files),
            "categories": len(category_counts),
            "by_category": dict(sorted(category_counts.items())),
            "updated_articles": updated_count,
            "reviewed_articles_on_disk": len(review_files),
            "reviewed_headers_in_articles": reviewed_header_count,
            "scope_licensing_note_articles": scope_note_count,
            "in_article_changelog_articles": in_article_changelog_count,
            "archived_articles": len(archived_files),
            "plan_documents": len(plan_files),
            "triage_items_total": triage_counts["total"],
            "triage_items_queued": triage_counts["queued"],
            "triage_items_in_progress": triage_counts["in_progress"],
            "triage_items_resolved": triage_counts["resolved"],
            "triage_items_exempt": triage_counts["exempt"],
            **graph_metrics,
        },
        "checks": {
            "root_readme": root_checks,
            "articles_readme": articles_readme_checks,
            "rubric": rubric_checks,
        },
        "drift_warnings": drift_warnings,
        "backlog": {
            "missing_date_count": len(missing_date_articles),
            "missing_date_articles": missing_date_articles,
            "missing_related_articles_count": len(missing_related_articles),
            "missing_related_articles": missing_related_articles,
            "unreviewed_oldest_candidates": top_unreviewed,
        },
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    c = report["counts"]
    warnings = report["drift_warnings"]
    backlog = report["backlog"]

    lines = [
        "# Digital Garden Telemetry & Drift Report",
        "",
        "## 1. Repository Counts",
        f"- **Active Articles:** {c['active_articles']} across {c['categories']} categories",
        f"- **Updated Articles (`**Last Updated:**`):** {c['updated_articles']}",
        f"- **Reviewed Articles (`reviews/`):** {c['reviewed_articles_on_disk']} (article `**Review:**` headers: {c['reviewed_headers_in_articles']})",
        f"- **Pure Open-Source `Scope & Licensing Note` Coverage:** {c['scope_licensing_note_articles']}",
        f"- **In-Article `## Changelog` Coverage:** {c['in_article_changelog_articles']}",
        f"- **Archived Articles (`archive/`):** {c['archived_articles']}",
        f"- **Plan Documents (`plan/`):** {c['plan_documents']}",
        (
            f"- **Triage Queue (`triage/`):** {c['triage_items_total']} total "
            f"({c['triage_items_queued']} queued, {c['triage_items_in_progress']} in_progress, "
            f"{c['triage_items_resolved']} resolved, {c['triage_items_exempt']} exempt)"
        ),
        "",
        "### Category Breakdown",
    ]
    for cat, cnt in c["by_category"].items():
        lines.append(f"- `{cat}`: {cnt}")

    lines.extend([
        "",
        "### Reading Topology & Link Graph",
        f"- **Narrative & Technical Arcs:** {c['arcs_count']}",
        f"- **Cross-Cutting Reading Trails:** {c['reading_trails_count']}",
        f"- **Trail Coverage:** {c['trail_coverage_pct']}% | **Combined (`Arcs ∪ Trails`):** {c['combined_arc_trail_coverage_pct']}%",
        f"- **Isolated Articles (`0` in & `0` out):** {c['isolated_articles_count']}",
        f"- **Adjacent Continuity:** Arcs {c['arc_adjacent_continuity_pct']}% | Trails {c['trail_adjacent_continuity_pct']}%",
        "",
        "## 2. Structural & Archival Drift Checks",
    ])
    if not warnings:
        lines.append("- ✅ **0 structural drift warnings** across `README.md`, `articles/README.md`, and `rubric-and-repo-alignment.md`.")
    else:
        for w in warnings:
            lines.append(f"- ⚠️ {w}")

    lines.extend([
        "",
        "## 3. Phase 6C Evolution Backlog Signals",
        f"- **Missing `**Date:**` Header:** {backlog['missing_date_count']}",
        f"- **Missing `## Related Articles`:** {backlog['missing_related_articles_count']}",
        f"- **Oldest Unreviewed Candidates (Top {len(backlog['unreviewed_oldest_candidates'])}):**",
    ])
    for item in backlog["unreviewed_oldest_candidates"]:
        dt_str = item["date"] or "undated"
        lines.append(f"  - `{item['path']}` ({dt_str}) — {item['title']}")

    return "\n".join(lines) + "\n"


def _write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _run_self_test() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # Synthetic active articles (1 reviewed, 1 older unreviewed, 1 undated stub)
        _write_file(
            root / "articles" / "philosophy" / "alpha-thought.md",
            "# Alpha Thought\n\n**Date:** January 15, 2026\n\nBody.\n",
        )
        _write_file(
            root / "articles" / "tools" / "undated-stub.md",
            "# Undated Stub\n\nNeeds date backfill.\n",
        )
        _write_file(
            root / "triage" / "queue.json",
            json.dumps(
                {
                    "schema_version": 1,
                    "updated_date": "2026-12-05",
                    "items": [
                        {"id": "TRIAGE-001", "status": "queued"},
                        {"id": "TRIAGE-002", "status": "exempt"},
                    ],
                }
            ),
        )
        _write_file(
            root / "articles" / "design" / "beta-design.md",
            "# Beta Design\n\n**Date:** December 1, 2026\n**Last Updated:** December 2, 2026\n"
            "**Review:** [Review](../../reviews/design/beta-design-review.md)\n\n"
            "> **Scope & Licensing Note:** This article strictly covers pure open-source systems. "
            "Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.\n\n"
            "## Related Articles\n- [Alpha](../philosophy/alpha-thought.md)\n\n"
            "## Changelog\n- **Dec 02, 2026:** Reviewed.\n",
        )
        _write_file(root / "reviews" / "README.md", "# Reviews\n")
        _write_file(root / "reviews" / "design" / "beta-design-review.md", "# Review\n")
        _write_file(root / "archive" / "README.md", "# Archive\n")
        _write_file(root / "archive" / "cloud-native" / "old-tool.md", "# Old Tool\n")
        _write_file(root / "plan" / "README.md", "# Plans\n")
        _write_file(root / "plan" / "04-plan.md", "# Plan 04\n")

        # 1. Drifting state
        _write_file(
            root / "README.md",
            "# ThoughtsInWords\n\n"
            "* **Recent Additions (7-Day Window):**\n"
            "  * [Beta](./articles/design/beta-design.md) *(Dec 1, 2026)* `[NEW]`\n"
            "* [Stray Link](./articles/philosophy/alpha-thought.md) `[NEW]`\n",
        )
        _write_file(root / "articles" / "README.md", "# Index\n\n## Cross-Cutting Reading Trails\n* **Trail 1:** a\n")
        _write_file(
            root / ".agent" / "skills" / "review_article" / "references" / "rubric-and-repo-alignment.md",
            "# Rubric\n",
        )

        drifting = scan_repository(root, top_candidates=5)
        assert drifting["counts"]["active_articles"] == 3
        assert drifting["counts"]["reviewed_articles_on_disk"] == 1
        assert drifting["counts"]["archived_articles"] == 1
        assert drifting["counts"]["plan_documents"] == 1
        assert drifting["counts"]["triage_items_total"] == 2
        assert drifting["counts"]["triage_items_queued"] == 1
        assert drifting["counts"]["triage_items_exempt"] == 1
        assert drifting["backlog"]["unreviewed_oldest_candidates"][0]["path"] == "articles/tools/undated-stub.md"
        assert drifting["backlog"]["unreviewed_oldest_candidates"][0]["date"] is None
        assert len(drifting["checks"]["root_readme"]["false_badge_collisions"]) == 1
        assert len(drifting["drift_warnings"]) >= 6, f"Expected >=6 drift warnings, got {drifting['drift_warnings']}"

        # 2. Aligned state
        _write_file(
            root / "README.md",
            "# ThoughtsInWords\n\n"
            "## Deviations & Revisions\n- Shift.\n\n"
            "* **[Browse Full Article Index (3 Articles)](./articles/README.md)**\n"
            "* **[Browse Garden Activity Log & Changelog](./articles/CHANGELOG.md)**\n"
            "* **[Browse Expert & Architecture Review Reports](./reviews/README.md)**\n"
            "* **[Browse Retired & Archived Articles](./archive/README.md)**\n"
            "* **[Browse Plans](./plan/README.md)**\n"
            "* **Recent Additions (7-Day Window):**\n"
            "  * [Beta](./articles/design/beta-design.md) *(Dec 1, 2026)* `[NEW]`\n\n"
            "## History & Archival Record\n"
            "<details><summary>Archived Baseline</summary>\nOld text\n</details>\n",
        )
        _write_file(
            root / "articles" / "README.md",
            "# Index\n\n"
            "See [reviews](../reviews/README.md) and [archive](../archive/README.md).\n\n"
            "## Cross-Cutting Reading Trails\n"
            "* **Trail 1:** a\n"
            "* **Trail 2:** b\n"
            "* **Trail 3:** c\n"
            "* **Trail 4:** d\n",
        )
        _write_file(
            root / ".agent" / "skills" / "review_article" / "references" / "rubric-and-repo-alignment.md",
            "# Rubric\n\nEngineer's Philosophy\nScope & Licensing Note: pure OSS.\n",
        )

        aligned = scan_repository(root, top_candidates=5)
        assert aligned["drift_warnings"] == [], f"Expected 0 drift warnings, got {aligned['drift_warnings']}"
        md_out = render_markdown_report(aligned)
        assert "0 structural drift warnings" in md_out
        json.dumps(aligned)

        # 3. Verify trails.json graph telemetry integration
        _write_file(
            root / "articles" / "devops" / "gamma-ops.md",
            "# Gamma Ops\n\n**Date:** Dec 2, 2026\n\nBody.\n\n## Related Articles\n\n- [Beta Design](../design/beta-design.md)\n",
        )
        _write_file(
            root / "articles" / "trails.json",
            json.dumps(
                {
                    "schema_version": 1,
                    "arcs": [
                        {
                            "id": "ARC-01",
                            "title": "Alpha Beta Arc",
                            "slug": "alpha-beta",
                            "status": "active",
                            "thesis": "Two connected pieces.",
                            "articles": [
                                "articles/philosophy/alpha-thought.md",
                                "articles/design/beta-design.md",
                            ],
                        }
                    ],
                    "trails": [
                        {
                            "id": "TRAIL-01",
                            "title": "Sample Trail",
                            "status": "active",
                            "thesis": "Cross-folder journey.",
                            "audience": "Engineers",
                            "arc_refs": ["ARC-01"],
                            "articles": [
                                "articles/philosophy/alpha-thought.md",
                                "articles/design/beta-design.md",
                                "articles/devops/gamma-ops.md",
                                "articles/tools/undated-stub.md",
                            ],
                        }
                    ],
                },
                indent=2,
            )
            + "\n",
        )
        with_trails = scan_repository(root, top_candidates=5)
        assert with_trails["counts"]["arcs_count"] == 1
        assert with_trails["counts"]["reading_trails_count"] == 1
        assert with_trails["counts"]["combined_arc_trail_coverage_pct"] == 100.0
        assert with_trails["drift_warnings"] == []

    print("✅ scan_garden_drift.py self-test passed (drifting detection + aligned verification).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan ThoughtsInWords repository for telemetry & identity drift.")
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT, help="Repository root path.")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Output format.")
    parser.add_argument("--top-candidates", type=int, default=10, help="Number of oldest unreviewed candidates to list.")
    parser.add_argument("--self-test", action="store_true", help="Run synthetic drift & aligned self-tests.")
    args = parser.parse_args()

    if args.self_test:
        _run_self_test()
        return 0

    report = scan_repository(args.repo_root.resolve(), top_candidates=args.top_candidates)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_markdown_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
