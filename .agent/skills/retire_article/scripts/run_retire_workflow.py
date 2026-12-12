#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Governed 4-stage article retirement & archival workflow for Antigravity `run_workflow` (Invariant 5).

Supports `mode` in {"archive", "supersede"}:
  - Stage 1: Read-only Retirement Auditor (concept extraction + inbound link & Reading Trail audit)
  - Stage 2: Optional Replacement Author (if mode="supersede" and replacement_path not yet on disk)
  - Stage 3: Scoped Retirement Remediator (archive move, metadata/banner, sibling link rewiring) + verify_retirement_mutation()
  - Stage 4: Single-writer reconcile_indexes.py handoff (+ optional chain_review on replacement)

Invoke via `run_workflow`:
  run_workflow(
      Script=(
          "import runpy\\n"
          "mod = runpy.run_path('.agent/skills/retire_article/scripts/run_retire_workflow.py', init_globals=globals())\\n"
          "await mod['run_pipeline'](globals())\\n"
      ),
      Args={
          "mode": "supersede",
          "article_path": "articles/<category>/<legacy-slug>.md",
          "replacement_path": "articles/<category>/<new-slug>.md",
          "retirement_reason": "Superseded by pure open-source replacement (Invariant 1).",
      },
      Description="Run 4-stage governed article retirement and archival workflow",
  )

Self-test locally without LLM calls (via uv/pip runner):
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/retire_article/scripts/run_retire_workflow.py --self-test
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
REVIEW_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "review_article" / "scripts"
RECONCILER_SCRIPT = (
    DEFAULT_REPO_ROOT / ".agent" / "skills" / "organize_readme" / "scripts" / "reconcile_indexes.py"
)
REVIEW_WORKFLOW_SCRIPT = REVIEW_SCRIPTS_DIR / "run_review_workflow.py"
TRIAGE_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "triage_articles" / "scripts"
MANAGE_TRIAGE_SCRIPT = TRIAGE_SCRIPTS_DIR / "manage_triage.py"

for _extra_dir in (REVIEW_SCRIPTS_DIR, TRIAGE_SCRIPTS_DIR):
    if str(_extra_dir) not in sys.path:
        sys.path.insert(0, str(_extra_dir))

from schemas import (  # noqa: E402
    CONTENT_MUTATION_RESULT_SCHEMA,
    INDEX_HANDOFF_SCHEMA,
    RETIREMENT_AUDIT_SCHEMA,
    RETIREMENT_RESULT_SCHEMA,
    build_python_cmd,
    ensure_dependencies,
    get_uv_env,
    safe_repo_path,
    validate_against_schema,
    verify_article_mutation,
    verify_retirement_mutation,
)

ARTICLE_PATH_RE = re.compile(r"^articles/([a-z0-9-]+)/([a-z0-9-]+)\.md$")


def _format_long_date(dt: datetime) -> str:
    return f"{dt.strftime('%B')} {dt.day}, {dt.year}"


def _format_short_date(dt: datetime) -> str:
    return f"{dt.strftime('%b')} {dt.day}, {dt.year}"


def _get_primitive(name: str, env: dict[str, Any], default: Any = None) -> Any:
    if name in env and env[name] is not None:
        return env[name]
    if default is not None:
        return default
    raise RuntimeError(
        f"Missing required run_workflow primitive '{name}'. "
        "Execute via run_workflow or pass a runtime_env dict."
    )


def _resolve_repo_root(env: dict[str, Any]) -> Path:
    workspaces = env.get("WORKSPACES")
    if workspaces and len(workspaces) > 0:
        return Path(workspaces[0])
    return DEFAULT_REPO_ROOT


def _validate_active_article_path(raw_path: str, label: str = "article_path") -> tuple[str, str, str]:
    rel_path = raw_path.strip().removeprefix("./")
    m = ARTICLE_PATH_RE.match(rel_path)
    if not m:
        raise ValueError(f"{label} must match 'articles/<category>/<kebab-case>.md', got: {raw_path!r}")
    return rel_path, m.group(1), m.group(2)


def _discover_inbound_references(repo_root: Path, article_rel_path: str) -> dict[str, Any]:
    """Deterministically scan articles/ and articles/README.md for exact inbound references."""
    target_abs = os.path.abspath(repo_root / article_rel_path)
    inbound_articles: list[str] = []
    articles_dir = repo_root / "articles"
    if articles_dir.is_dir():
        for md_file in sorted(articles_dir.rglob("*.md")):
            rel = md_file.relative_to(repo_root).as_posix()
            if rel in {"articles/README.md", "articles/CHANGELOG.md", article_rel_path}:
                continue
            text = md_file.read_text(encoding="utf-8")
            cleaned = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
            cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
            for raw in re.findall(r"\[[^\]]*\]\(([^)]+)\)", cleaned):
                link = raw.split("#", 1)[0].strip()
                if not link or link.startswith(("http://", "https://", "mailto:")) or not link.endswith(".md"):
                    continue
                resolved = os.path.abspath(md_file.parent / link)
                if resolved == target_abs:
                    inbound_articles.append(rel)
                    break

    art_rel = article_rel_path[len("articles/"):]
    trails: list[str] = []
    readme_path = repo_root / "articles" / "README.md"
    if readme_path.is_file():
        in_trails = False
        for ln in readme_path.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("## ") and "Reading Trails" in ln:
                in_trails = True
                continue
            if in_trails and ln.strip().startswith("## "):
                break
            if in_trails and f"({art_rel})" in ln:
                trails.append(ln.strip())

    parts = Path(article_rel_path).parts
    review_rel = f"reviews/{parts[1]}/{Path(parts[2]).stem}-review.md"
    has_review = (repo_root / review_rel).is_file()

    return {
        "inbound_article_links": inbound_articles,
        "reading_trail_lines": trails,
        "has_review_report": has_review,
        "review_report_path": review_rel if has_review else "",
    }


async def run_pipeline(runtime_env: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute the 4-stage governed retirement & archival pipeline inside `run_workflow` or mock runtime."""
    ensure_dependencies()
    env: dict[str, Any] = runtime_env if runtime_env is not None else globals()
    repo_root = _resolve_repo_root(env)

    log_fn: Callable[..., Any] = _get_primitive("log", env, default=print)
    phase_fn: Callable[[str], Any] = _get_primitive("phase", env, default=lambda _name: None)
    agent_fn: Callable[..., Any] = _get_primitive("agent", env)
    wf_args: dict[str, Any] = _get_primitive("args", env, default={}) or {}

    mode = str(wf_args.get("mode", "archive")).strip().lower()
    if mode not in {"archive", "supersede"}:
        raise ValueError(f"Unsupported mode {mode!r}; expected 'archive' or 'supersede'.")

    article_rel_path, category, slug = _validate_active_article_path(
        str(wf_args.get("article_path", "")), "article_path"
    )
    abs_article_path = safe_repo_path(repo_root, article_rel_path)
    if not abs_article_path.is_file():
        raise FileNotFoundError(f"Target article to retire does not exist on disk: {abs_article_path}")

    replacement_rel_path: str | None = None
    replacement_category: str | None = None
    replacement_slug: str | None = None
    if mode == "supersede":
        raw_rep = str(wf_args.get("replacement_path", "")).strip()
        if not raw_rep:
            raise ValueError("mode='supersede' requires 'replacement_path' (e.g. 'articles/cloud-native/new-slug.md').")
        replacement_rel_path, replacement_category, replacement_slug = _validate_active_article_path(
            raw_rep, "replacement_path"
        )
        if replacement_rel_path == article_rel_path:
            raise ValueError("replacement_path must differ from article_path.")
        safe_repo_path(repo_root, replacement_rel_path)

    retirement_reason = str(
        wf_args.get("retirement_reason")
        or (
            "Superseded by pure open-source, architecture-aligned replacement (Invariant 1)."
            if mode == "supersede"
            else "Retired and archived from the active digital garden (Invariant 5)."
        )
    ).strip()
    archive_rel_path = f"archive/{category}/{slug}.md"
    abs_archive_path = safe_repo_path(repo_root, archive_rel_path)
    dry_run = bool(wf_args.get("dry_run", False))
    skip_verify = bool(wf_args.get("skip_verify", False))
    chain_review = bool(wf_args.get("chain_review", False))
    auditor_type = str(wf_args.get("auditor_type") or "research")
    worker_model = wf_args.get("worker_model")
    raw_triage_ids = wf_args.get("triage_ids")
    triage_ids: list[str] = (
        [str(t) for t in raw_triage_ids]
        if isinstance(raw_triage_ids, list)
        else ([str(wf_args["triage_id"])] if wf_args.get("triage_id") else [])
    )

    today_dt = datetime.now()
    today_long = _format_long_date(today_dt)
    today_short = _format_short_date(today_dt)

    before_article_text = abs_article_path.read_text(encoding="utf-8")
    discovered = _discover_inbound_references(repo_root, article_rel_path)

    # ------------------------------------------------------------------
    # Stage 1: Read-Only Retirement & Concept Audit
    # ------------------------------------------------------------------
    phase_fn(f"Stage 1: Read-Only Retirement & Concept Audit ({slug})")
    log_fn(
        f"Starting retire_article pipeline (mode={mode}) for {article_rel_path} -> {archive_rel_path}; "
        f"discovered {len(discovered['inbound_article_links'])} inbound article link(s), "
        f"has_review={discovered['has_review_report']}."
    )

    auditor_prompt = (
        f"You are the Read-Only Retirement Auditor for ThoughtsInWords.\n"
        f"Target Article: `{article_rel_path}`\n"
        f"Mode: `{mode}`\n"
        f"Replacement Path: `{replacement_rel_path or 'None'}`\n"
        f"Proposed Retirement Reason: `{retirement_reason}`\n"
        f"Pre-scanned Inbound Links: {json.dumps(discovered['inbound_article_links'])}\n"
        f"Pre-scanned Reading Trail Lines: {json.dumps(discovered['reading_trail_lines'])}\n"
        f"Has Paired Review Report: {discovered['has_review_report']} (`{discovered['review_report_path']}`)\n\n"
        "CRITICAL READ-ONLY CONSTRAINT: Do NOT edit, move, or write any files.\n"
        "Instructions:\n"
        f"1. Read `{article_rel_path}` and `.agent/rules/AGENTS.md` (Invariants 1–5).\n"
        "2. Extract the core architectural concepts presented in the article and map any proprietary/open-core concepts to pure OSI-approved open-source equivalents.\n"
        "3. Confirm the inbound links, Reading Trail references, and review report status.\n"
        "4. Submit your structured JSON output strictly via `finish` matching RETIREMENT_AUDIT_SCHEMA."
    )
    auditor_kwargs: dict[str, Any] = {
        "schema": RETIREMENT_AUDIT_SCHEMA,
        "role": f"Retirement Auditor ({slug})",
        "type_name": auditor_type,
        "workspace": "inherit",
    }
    if worker_model:
        auditor_kwargs["model"] = worker_model

    audit = await agent_fn(auditor_prompt, **auditor_kwargs)
    validate_against_schema(audit, RETIREMENT_AUDIT_SCHEMA, "retirement_audit")

    handoffs: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Stage 2: Optional Replacement Authoring (when mode='supersede' and replacement missing)
    # ------------------------------------------------------------------
    replacement_created = False
    replacement_title = ""
    if mode == "supersede" and replacement_rel_path:
        abs_replacement_path = repo_root / replacement_rel_path
        if abs_replacement_path.is_file():
            rep_head = abs_replacement_path.read_text(encoding="utf-8")[:1500]
            title_m = re.search(r"^#\s+(.+?)\s*$", rep_head, flags=re.MULTILINE)
            replacement_title = title_m.group(1).strip() if title_m else (replacement_slug or "Replacement")
            log_fn(f"Stage 2 skipped: replacement article already exists at {replacement_rel_path} ('{replacement_title}').")
        else:
            phase_fn(f"Stage 2: Author Pure-OSS Replacement ({replacement_slug})")
            author_prompt = (
                f"You are the scoped Replacement Author for ThoughtsInWords.\n"
                f"Create New Article: `{replacement_rel_path}`\n"
                f"Superseding Legacy Article: `{article_rel_path}` (to be archived at `{archive_rel_path}`)\n"
                f"Today's Date: `{today_long}` (short: `{today_short}`)\n\n"
                "Core Concept Audit from Stage 1:\n"
                f"```json\n{json.dumps(audit, indent=2)}\n```\n\n"
                "STRICT WRITE SCOPE:\n"
                f"- Create ONLY `{replacement_rel_path}`. Do NOT edit `README.md`, `articles/README.md`, `articles/CHANGELOG.md`, `reviews/README.md`, or archive the old file.\n"
                "Mandatory Governance Rules (`.agent/rules/AGENTS.md` Invariants 1–3):\n"
                "1. Pure OSI-approved open-source systems ONLY + exact verbatim `Scope & Licensing Note` callout.\n"
                f"2. Include `**Date:** {today_long}`, `## Summary`, `## Key Points`, Mermaid diagrams, NFR trade-off matrix, failure modes, socio-technical caveats, `## Related Articles` (2–4 valid relative `.md` links from `articles/README.md`, excluding the retiring article), primary `## References`, and `## Changelog` at the very bottom seeded with `- **{today_short}:** Initial publication (conceptually supersedes archived [{audit['title']}](../../{archive_rel_path})).`.\n"
                "Return JSON strictly via `finish` matching CONTENT_MUTATION_RESULT_SCHEMA (`action: 'Added'`)."
            )
            author_kwargs: dict[str, Any] = {
                "schema": CONTENT_MUTATION_RESULT_SCHEMA,
                "role": f"Replacement Author ({replacement_slug})",
                "workspace": "inherit",
            }
            if worker_model:
                author_kwargs["model"] = worker_model

            rep_result = await agent_fn(author_prompt, **author_kwargs)
            validate_against_schema(rep_result, CONTENT_MUTATION_RESULT_SCHEMA, "replacement_result")
            if not abs_replacement_path.is_file():
                raise FileNotFoundError(f"Replacement Author did not create expected file: {abs_replacement_path}")
            rep_text = abs_replacement_path.read_text(encoding="utf-8")
            verified_rep = verify_article_mutation(None, rep_text, "Added", enforce_link_retention=False)
            replacement_created = True
            replacement_title = verified_rep["title"]
            add_handoff: dict[str, Any] = {
                "action": "Added",
                "article_path": replacement_rel_path,
                "title": replacement_title,
                "date": verified_rep["date"],
                "changelog_summary": rep_result["changelog_summary"],
            }
            validate_against_schema(add_handoff, INDEX_HANDOFF_SCHEMA, "replacement_handoff")
            handoffs.append(add_handoff)

    # ------------------------------------------------------------------
    # Stage 3: Scoped Archival & Inbound Link Remediation + Gate
    # ------------------------------------------------------------------
    phase_fn(f"Stage 3: Scoped Archival & Inbound Link Remediation ({slug})")

    if triage_ids and not dry_run and (repo_root / "triage" / "queue.json").is_file():
        tq_data = json.loads((repo_root / "triage" / "queue.json").read_text(encoding="utf-8"))
        status_by_tid = {it["id"]: it["status"] for it in tq_data.get("items", [])}
        for tid in triage_ids:
            if status_by_tid.get(tid) in {"queued", "triaged"}:
                pick_cmd = build_python_cmd(
                    str(MANAGE_TRIAGE_SCRIPT),
                    "--repo-root",
                    str(repo_root),
                    "--pick",
                    tid,
                )
                subprocess.run(pick_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)

    inbound_union = sorted(set(discovered["inbound_article_links"]) | set(audit.get("inbound_article_links") or []))
    expected_status = "Retired (Superseded)" if mode == "supersede" else "Retired (Archived)"
    superseded_rel_from_archive = (
        f"../../{replacement_rel_path}" if replacement_rel_path else ""
    )

    remediator_prompt = (
        f"You are the scoped Retirement Remediator for ThoughtsInWords (Invariant 5).\n"
        f"Retire Active Article: `{article_rel_path}`\n"
        f"Destination Archive Path: `{archive_rel_path}`\n"
        f"Mode: `{mode}` (`**Status:** {expected_status}`)\n"
        f"Today's Date: `{today_long}` (short: `{today_short}`)\n"
        f"Retirement Reason: `{retirement_reason}`\n"
        f"Superseded By: `{replacement_rel_path or 'None'}` (title: `{replacement_title or 'N/A'}`, relative link from archive: `{superseded_rel_from_archive}`)\n"
        f"Inbound Sibling Articles to Rewire: {json.dumps(inbound_union)}\n"
        f"Paired Review Report: `{discovered['review_report_path'] or 'None'}`\n\n"
        "STRICT WRITE SCOPE (Option A4 Single-Writer Partitioning):\n"
        f"- You MUST mutate ONLY: (1) create `{archive_rel_path}` and remove `{article_rel_path}`, "
        "(2) move paired review report to `archive/reviews/...` if one exists, and "
        f"(3) update the inbound sibling articles listed above: {json.dumps(inbound_union)}.\n"
        "- Do NOT edit `README.md`, `articles/README.md`, `articles/CHANGELOG.md`, `reviews/README.md`, or `archive/README.md`. Those singleton indexes are updated deterministically by `reconcile_indexes.py` in Stage 4.\n\n"
        "Mandatory Archival Requirements (`.agent/rules/AGENTS.md` Invariant 5):\n"
        "1. Preserve the original `# Title` and immutable `**Date:** Month Day, Year` verbatim.\n"
        f"2. Directly beneath `**Date:**`, add:\n"
        f"   - `**Status:** {expected_status}`\n"
        f"   - `**Retired:** {today_long}`\n"
        + (
            f"   - `**Superseded By:** [{replacement_title}]({superseded_rel_from_archive})`\n"
            if replacement_rel_path
            else ""
        )
        + "3. Add an archival notice blockquote directly beneath the header: `> **Archived:** <concise reason and link to replacement if superseded>`.\n"
        f"4. Rebase EVERY relative `.md` link inside `{archive_rel_path}` so it resolves cleanly from `archive/{category}/` (e.g. sibling `foo.md` in `articles/{category}/` becomes `../../articles/{category}/foo.md`; `../tools/bar.md` becomes `../../articles/tools/bar.md`).\n"
        f"5. Ensure `## Changelog` is at the very bottom of `{archive_rel_path}`, prepending `- **{today_short}:** Retired and archived...` and seeding `- **<Original Mon DD, YYYY>:** Initial publication.` if absent.\n"
        f"6. Delete the original file `{article_rel_path}` once `{archive_rel_path}` is written.\n"
        f"7. For each sibling article in {json.dumps(inbound_union)}: rewire its link away from `{article_rel_path}` to `{replacement_rel_path or 'removed (retired)'}`, preserve its immutable `**Date:**`, add/update `**Last Updated:** {today_long}`, ensure bottom `## Changelog` has a `- **{today_short}:** ...` entry (and initial publication entry if missing), and list every updated sibling path in `reciprocal_articles_touched`.\n"
        "Return JSON strictly via `finish` matching RETIREMENT_RESULT_SCHEMA."
    )

    remediator_kwargs: dict[str, Any] = {
        "schema": RETIREMENT_RESULT_SCHEMA,
        "role": f"Retirement Remediator ({slug})",
        "workspace": "inherit",
    }
    if worker_model:
        remediator_kwargs["model"] = worker_model

    retirement_res = await agent_fn(remediator_prompt, **remediator_kwargs)
    validate_against_schema(retirement_res, RETIREMENT_RESULT_SCHEMA, "retirement_result")

    if not abs_archive_path.is_file():
        raise FileNotFoundError(f"Retirement Remediator did not write expected archive file: {abs_archive_path}")

    archived_text = abs_archive_path.read_text(encoding="utf-8")
    verified_retire = verify_retirement_mutation(
        before_text=before_article_text,
        archived_text=archived_text,
        archive_abs_path=abs_archive_path,
        original_abs_path=abs_article_path,
        superseded_by_rel=replacement_rel_path,
        repo_root=repo_root,
    )

    # Verify every claimed reciprocal sibling article passes Invariant 3 mutation check
    recip_list = list(retirement_res.get("reciprocal_articles_touched") or [])
    for recip_rel in recip_list:
        recip_abs = repo_root / recip_rel
        if not recip_abs.is_file():
            raise FileNotFoundError(f"Claimed reciprocal sibling missing on disk: {recip_abs}")
        verify_article_mutation(None, recip_abs.read_text(encoding="utf-8"), "Updated", enforce_link_retention=False)

    retire_handoff: dict[str, Any] = {
        "action": "Retired",
        "article_path": article_rel_path,
        "archive_path": archive_rel_path,
        "title": verified_retire["title"],
        "date": verified_retire["date"],
        "retired_date": verified_retire["retired_date"],
        "retirement_reason": retirement_res["retirement_reason"],
        "changelog_summary": retirement_res["changelog_summary"],
    }
    if replacement_rel_path:
        retire_handoff["superseded_by"] = replacement_rel_path
    if retirement_res.get("archived_review_path"):
        retire_handoff["archived_review_path"] = retirement_res["archived_review_path"]
    if recip_list:
        retire_handoff["reciprocal_articles_touched"] = recip_list

    validate_against_schema(retire_handoff, INDEX_HANDOFF_SCHEMA, "retire_handoff")
    handoffs.append(retire_handoff)

    # ------------------------------------------------------------------
    # Stage 4: Single-Writer Index Reconciliation & Optional Chained Review
    # ------------------------------------------------------------------
    phase_fn(f"Stage 4: Single-Writer Index Reconciliation & Verification ({slug})")

    if dry_run:
        reconcile_cwd = repo_root if (repo_root / "articles" / "CHANGELOG.md").is_file() else DEFAULT_REPO_ROOT
        cmd = build_python_cmd(str(RECONCILER_SCRIPT), "--dry-run")
        proc = subprocess.run(
            cmd,
            cwd=str(reconcile_cwd),
            env=get_uv_env(),
            capture_output=True,
            text=True,
            check=True,
        )
    else:
        handoff_payload: Any = handoffs[0] if len(handoffs) == 1 else handoffs
        reconcile_args: list[str] = ["--handoff", json.dumps(handoff_payload)]
        if triage_ids or skip_verify:
            reconcile_args.append("--skip-verify")
        cmd = build_python_cmd(str(RECONCILER_SCRIPT), *reconcile_args)
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=get_uv_env(),
            capture_output=True,
            text=True,
            check=True,
        )

    if proc.stdout.strip():
        log_fn(proc.stdout.strip())
    if proc.stderr.strip():
        log_fn(f"reconcile_indexes stderr: {proc.stderr.strip()}")

    triage_resolved_ids: list[str] = []
    if triage_ids and not dry_run:
        for tid in triage_ids:
            res_cmd = build_python_cmd(
                str(MANAGE_TRIAGE_SCRIPT),
                "--repo-root",
                str(repo_root),
                "--resolve",
                tid,
                "--resolution-ref",
                archive_rel_path,
            )
            subprocess.run(res_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)
            triage_resolved_ids.append(tid)
        if not skip_verify:
            verify_proc = subprocess.run(
                ["bash", "verify_links.sh"],
                cwd=str(repo_root),
                env=get_uv_env(),
                capture_output=True,
                text=True,
                check=True,
            )
            if verify_proc.stdout.strip():
                log_fn(verify_proc.stdout.strip())
            if verify_proc.stderr.strip():
                log_fn(f"verify_links stderr: {verify_proc.stderr.strip()}")

    chained_review_result: dict[str, Any] | None = None
    if chain_review and mode == "supersede" and replacement_rel_path:
        phase_fn(f"Stage 5: Chained Multi-Persona Review ({replacement_slug})")
        review_mod = runpy.run_path(str(REVIEW_WORKFLOW_SCRIPT))
        review_env = dict(env)
        review_env["args"] = {
            "article_path": replacement_rel_path,
            "dry_run": dry_run,
        }
        chained_review_result = await review_mod["run_pipeline"](review_env)

    final_result: dict[str, Any] = {
        "mode": mode,
        "retired_article_path": article_rel_path,
        "archive_path": archive_rel_path,
        "superseded_by": replacement_rel_path,
        "replacement_created": replacement_created,
        "reciprocal_articles_touched": recip_list,
        "verified_status": verified_retire["status"],
        "triage_resolved_ids": triage_resolved_ids,
        "chained_review": chained_review_result,
    }
    print(json.dumps(final_result, indent=2))
    return final_result


def _run_self_test() -> None:
    """Exercise all 4 stages of run_retire_workflow.py offline with deterministic mock agents."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_root = Path(tmp_dir)
        legacy_path = tmp_root / "articles" / "cloud-native" / "legacy-sandbox.md"
        sibling_path = tmp_root / "articles" / "cloud-native" / "sibling-identity.md"
        readme_path = tmp_root / "articles" / "README.md"
        legacy_path.parent.mkdir(parents=True, exist_ok=True)

        legacy_path.write_text(
            "# Legacy Vendor Sandbox\n\n"
            "**Date:** July 20, 2026\n\n"
            "Proprietary vendor sandbox notes.\n\n"
            "## Related Articles\n\n"
            "- [Sibling Identity](sibling-identity.md) — workload credentials.\n",
            encoding="utf-8",
        )
        sibling_path.write_text(
            "# Sibling Identity Primitives\n\n"
            "**Date:** July 21, 2026\n\n"
            "Body.\n\n"
            "## Related Articles\n\n"
            "- [Legacy Vendor Sandbox](legacy-sandbox.md) — compute sandbox.\n",
            encoding="utf-8",
        )
        readme_path.write_text(
            "# Articles\n\n## Cross-Cutting Reading Trails\n\n"
            "- Trail: [Legacy Vendor Sandbox](cloud-native/legacy-sandbox.md) → [Sibling Identity](cloud-native/sibling-identity.md)\n",
            encoding="utf-8",
        )

        pre_discovered = _discover_inbound_references(tmp_root, "articles/cloud-native/legacy-sandbox.md")
        assert len(pre_discovered["reading_trail_lines"]) == 1

        phases_seen: list[str] = []
        logs_seen: list[str] = []

        def _mock_agent(prompt: str, schema: dict[str, Any], role: str = "", **kw: Any) -> Any:
            async def _exec() -> dict[str, Any]:
                if schema == RETIREMENT_AUDIT_SCHEMA:
                    assert kw.get("type_name") == "research"
                    return {
                        "article_path": "articles/cloud-native/legacy-sandbox.md",
                        "title": "Legacy Vendor Sandbox",
                        "date": "July 20, 2026",
                        "retirement_reason": "Superseded by pure open-source replacement (Invariant 1).",
                        "core_concepts": ["Ephemeral microVM isolation"],
                        "oss_alignment_mapping": ["Vendor sandbox -> Firecracker + Kata Containers"],
                        "inbound_article_links": ["articles/cloud-native/sibling-identity.md"],
                        "reading_trail_references": ["Trail"],
                        "has_review_report": False,
                    }
                if schema == CONTENT_MUTATION_RESULT_SCHEMA:
                    rep = tmp_root / "articles" / "cloud-native" / "oss-sandbox.md"
                    rep.write_text(
                        "# Open-Source Ephemeral Sandboxes\n\n"
                        "**Date:** December 3, 2026\n\n"
                        "> **Scope & Licensing Note:** This article strictly covers pure open-source systems. "
                        "Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.\n\n"
                        "Body.\n\n"
                        "## Related Articles\n\n"
                        "- [Sibling Identity](sibling-identity.md) — workload credentials.\n\n"
                        "## Changelog\n\n"
                        "- **Dec 3, 2026:** Initial publication.\n",
                        encoding="utf-8",
                    )
                    return {
                        "action": "Added",
                        "article_path": "articles/cloud-native/oss-sandbox.md",
                        "title": "Open-Source Ephemeral Sandboxes",
                        "date": "December 3, 2026",
                        "changelog_summary": "Created pure open-source ephemeral sandbox guide",
                    }
                if schema == RETIREMENT_RESULT_SCHEMA:
                    arch = tmp_root / "archive" / "cloud-native" / "legacy-sandbox.md"
                    arch.parent.mkdir(parents=True, exist_ok=True)
                    arch.write_text(
                        "# Legacy Vendor Sandbox\n\n"
                        "**Date:** July 20, 2026\n"
                        "**Status:** Retired (Superseded)\n"
                        "**Retired:** December 3, 2026\n"
                        "**Superseded By:** [Open-Source Ephemeral Sandboxes](../../articles/cloud-native/oss-sandbox.md)\n\n"
                        "> **Archived:** Retired for Invariant 1 pure open-source alignment; see [Open-Source Ephemeral Sandboxes](../../articles/cloud-native/oss-sandbox.md).\n\n"
                        "Proprietary vendor sandbox notes.\n\n"
                        "## Related Articles\n\n"
                        "- [Sibling Identity](../../articles/cloud-native/sibling-identity.md) — workload credentials.\n\n"
                        "## Changelog\n\n"
                        "- **Dec 3, 2026:** Retired and archived; superseded by Open-Source Ephemeral Sandboxes.\n"
                        "- **Jul 20, 2026:** Initial publication.\n",
                        encoding="utf-8",
                    )
                    legacy_path.unlink()
                    sibling_path.write_text(
                        "# Sibling Identity Primitives\n\n"
                        "**Date:** July 21, 2026\n"
                        "**Last Updated:** December 3, 2026\n\n"
                        "Body.\n\n"
                        "## Related Articles\n\n"
                        "- [Open-Source Ephemeral Sandboxes](oss-sandbox.md) — pure open-source microVM compute sandbox.\n\n"
                        "## Changelog\n\n"
                        "- **Dec 3, 2026:** Updated Related Articles to link to Open-Source Ephemeral Sandboxes following archival of legacy-sandbox.md.\n"
                        "- **Jul 21, 2026:** Initial publication.\n",
                        encoding="utf-8",
                    )
                    return {
                        "action": "Retired",
                        "article_path": "articles/cloud-native/legacy-sandbox.md",
                        "archive_path": "archive/cloud-native/legacy-sandbox.md",
                        "title": "Legacy Vendor Sandbox",
                        "date": "July 20, 2026",
                        "retired_date": "December 3, 2026",
                        "retirement_reason": "Superseded by pure open-source replacement (Invariant 1).",
                        "superseded_by": "articles/cloud-native/oss-sandbox.md",
                        "changelog_summary": "Retired Legacy Vendor Sandbox in favor of Open-Source Ephemeral Sandboxes",
                        "reciprocal_articles_touched": ["articles/cloud-native/sibling-identity.md"],
                    }
                raise AssertionError(f"Unexpected schema in mock agent: {role}")

            return _exec()

        mock_env: dict[str, Any] = {
            "WORKSPACES": (str(tmp_root),),
            "args": {
                "mode": "supersede",
                "article_path": "articles/cloud-native/legacy-sandbox.md",
                "replacement_path": "articles/cloud-native/oss-sandbox.md",
                "retirement_reason": "Superseded by pure open-source replacement (Invariant 1).",
                "dry_run": True,
            },
            "log": logs_seen.append,
            "phase": phases_seen.append,
            "agent": _mock_agent,
        }
        res = asyncio.run(run_pipeline(mock_env))
        assert res["mode"] == "supersede"
        assert res["replacement_created"] is True
        assert res["verified_status"] == "Retired (Superseded)"
        assert not legacy_path.exists()
        assert (tmp_root / "archive" / "cloud-native" / "legacy-sandbox.md").is_file()
        assert len(phases_seen) == 4

        # Closed-loop Phase 8C triage test: scan -> pick -> archive -> resolve -> verify_triage_integrity
        from manage_triage import (  # noqa: E402
            apply_verdicts,
            pick_triage_item,
            resolve_triage_item,
            scan_articles,
            verify_triage_integrity,
        )

        for rel_dir in ("ideas", "reviews", "plan", ".agent/skills/triage_articles"):
            (tmp_root / rel_dir).mkdir(parents=True, exist_ok=True)
        (tmp_root / "README.md").write_text("# ThoughtsInWords\n", encoding="utf-8")
        (tmp_root / "ideas" / "README.md").write_text("# Ideas\n", encoding="utf-8")
        (tmp_root / "reviews" / "README.md").write_text("# Reviews\n", encoding="utf-8")
        (tmp_root / "archive" / "README.md").write_text("# Archive\n", encoding="utf-8")
        (tmp_root / "plan" / "06-article-lifecycle-triage-and-supersession-plan.md").write_text("# Plan 06\n", encoding="utf-8")
        (tmp_root / ".agent" / "skills" / "triage_articles" / "SKILL.md").write_text("# Triage\n", encoding="utf-8")

        scan_articles(tmp_root, today_iso="2026-12-06")
        stale_stub = tmp_root / "articles" / "cloud-native" / "raw-vendor-stub.md"
        stale_stub.write_text("# Raw Vendor Stub\n\nGoogle Stitch draft.\n", encoding="utf-8")
        t_scan = scan_articles(tmp_root, today_iso="2026-12-06")
        tid = t_scan["new_detected_ids"][0]
        apply_verdicts(
            tmp_root,
            [
                {
                    "triage_id": tid,
                    "article_path": "articles/cloud-native/raw-vendor-stub.md",
                    "disposition": "archive",
                    "scores": {
                        "invariant1_oss_severity": 9.0,
                        "structural_metadata_severity": 8.0,
                        "overlap_redundancy": 1.0,
                        "depth_durability_gap": 8.0,
                        "blast_radius_visibility": 3.0,
                    },
                    "recommended_action": "Archive outright via retire_article.",
                    "disposition_reason": "Proprietary stub.",
                }
            ],
            today_iso="2026-12-06",
        )
        t_handoff = pick_triage_item(tmp_root, tid, today_iso="2026-12-06")
        assert t_handoff["execution_args"]["triage_id"] == tid
        (tmp_root / "archive" / "cloud-native" / "raw-vendor-stub.md").write_text(
            "# Raw Vendor Stub\n\n**Date:** December 6, 2026\n**Status:** Retired (Archived)\n",
            encoding="utf-8",
        )
        stale_stub.unlink()
        resolve_triage_item(tmp_root, tid, "archive/cloud-native/raw-vendor-stub.md", today_iso="2026-12-06")
        assert verify_triage_integrity(tmp_root) == []

        print(
            "✅ run_retire_workflow.py self-test passed "
            "(4-stage supersede/archive pipeline, inbound discovery, Invariant 5 gate, reciprocal sibling & triage resolve verified)."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Article retirement & archival workflow runner and offline self-test.")
    parser.add_argument("--self-test", action="store_true", help="Run 4-stage mock retirement self-test.")
    cli_args = parser.parse_args()
    if cli_args.self_test:
        _run_self_test()
    else:
        parser.print_help()
