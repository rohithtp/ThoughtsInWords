#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hybrid single/batch content workflow orchestrator for Antigravity `run_workflow` (Option H3).

Supports `mode` in {"create", "update", "simplify"} across single (`article_path`)
or parallel batch (`article_paths` / `items`) targets, enforcing Invariants 1-3 and
zero-loss link retention via `verify_article_mutation()` before single-writer
reconciliation in `reconcile_indexes.py`.

Invoke via `run_workflow`:
  run_workflow(
      Script=(
          "import runpy\\n"
          "mod = runpy.run_path('.agent/skills/create_article/scripts/run_content_workflow.py', init_globals=globals())\\n"
          "await mod['run_pipeline'](globals())\\n"
      ),
      Args={"mode": "simplify", "article_paths": ["articles/<category>/<slug>.md"]},
      Description="Run schema-validated hybrid content workflow",
  )

Self-test locally without LLM calls (via uv/pip runner):
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/create_article/scripts/run_content_workflow.py --self-test
"""

from __future__ import annotations

import argparse
import asyncio
import json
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
CURATE_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "curate_ideas" / "scripts"
MANAGE_IDEAS_SCRIPT = CURATE_SCRIPTS_DIR / "manage_ideas.py"
TRIAGE_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "triage_articles" / "scripts"
MANAGE_TRIAGE_SCRIPT = TRIAGE_SCRIPTS_DIR / "manage_triage.py"

for _extra_dir in (REVIEW_SCRIPTS_DIR, CURATE_SCRIPTS_DIR, TRIAGE_SCRIPTS_DIR):
    if str(_extra_dir) not in sys.path:
        sys.path.insert(0, str(_extra_dir))

from schemas import (  # noqa: E402
    CONTENT_MUTATION_RESULT_SCHEMA,
    IDEA_PICK_HANDOFF_SCHEMA,
    INDEX_HANDOFF_SCHEMA,
    SchemaValidationError,
    build_python_cmd,
    ensure_dependencies,
    extract_markdown_links,
    get_uv_env,
    safe_repo_path,
    validate_against_schema,
    verify_article_mutation,
)

MODE_TO_ACTION: dict[str, str] = {
    "create": "Added",
    "update": "Updated",
    "simplify": "Simplified",
}

MAX_REPAIR_RETRIES = 1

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


def _load_idea_brief_from_backlog(repo_root: Path, idea_id: str) -> tuple[dict[str, Any], str]:
    """Load an idea record from ideas/backlog.json as an IDEA_PICK_HANDOFF_SCHEMA payload and status."""
    backlog_path = repo_root / "ideas" / "backlog.json"
    if not backlog_path.is_file():
        raise FileNotFoundError(f"Cannot resolve idea_id {idea_id!r}: missing {backlog_path}")
    backlog = json.loads(backlog_path.read_text(encoding="utf-8"))
    match = next((it for it in backlog.get("ideas", []) if it.get("id") == idea_id), None)
    if match is None:
        raise KeyError(f"Idea ID {idea_id!r} not found in {backlog_path}")

    brief: dict[str, Any] = {
        "idea_id": match["id"],
        "title": match["title"],
        "proposed_slug": match["proposed_slug"],
        "proposed_category": match["proposed_category"],
        "thesis": match["thesis"],
        "angle": match.get("angle", ""),
        "effort": match.get("effort", "standard-essay"),
        "outline_points": list(match.get("outline_points") or []),
        "related_articles": list(match.get("related_articles") or []),
        "requires_oss_mandate": bool(match.get("requires_oss_mandate", True)),
        "source_urls": list(match.get("source_urls") or []),
        "brief_path": match.get("brief_path"),
    }
    validate_against_schema(brief, IDEA_PICK_HANDOFF_SCHEMA, f"idea_brief[{idea_id}]")
    return brief, str(match["status"])


def _load_triage_article_from_queue(repo_root: Path, triage_id: str) -> tuple[str, str]:
    """Load article_path and status for a triage_id from triage/queue.json."""
    queue_path = repo_root / "triage" / "queue.json"
    if not queue_path.is_file():
        raise FileNotFoundError(f"Cannot resolve triage_id {triage_id!r}: missing {queue_path}")
    queue = json.loads(queue_path.read_text(encoding="utf-8"))
    match = next((it for it in queue.get("items", []) if it.get("id") == triage_id), None)
    if match is None:
        raise KeyError(f"Triage ID {triage_id!r} not found in {queue_path}")
    return str(match["article_path"]), str(match["status"])


def _normalize_items(
    wf_args: dict[str, Any],
    repo_root: Path | None = None,
    mode: str = "",
) -> list[dict[str, Any]]:
    """Normalize single (`article_path`, `idea_id`/`idea_brief`, or `triage_id`) or batch (`article_paths`/`items`) args."""
    raw_items: list[dict[str, Any]] = []
    if wf_args.get("items"):
        for entry in wf_args["items"]:
            if not isinstance(entry, dict) or not (
                entry.get("article_path") or entry.get("idea_brief") or entry.get("idea_id") or entry.get("triage_id")
            ):
                raise ValueError(
                    "Each entry in 'items' must be an object containing 'article_path', 'idea_id', 'idea_brief', or 'triage_id'."
                )
            raw_items.append(dict(entry))
    elif wf_args.get("article_paths"):
        for path in wf_args["article_paths"]:
            raw_items.append({"article_path": path})
    elif wf_args.get("article_path") or wf_args.get("idea_brief") or wf_args.get("idea_id") or wf_args.get("triage_id"):
        single: dict[str, Any] = {}
        if wf_args.get("article_path"):
            single["article_path"] = wf_args["article_path"]
        if wf_args.get("idea_id"):
            single["idea_id"] = wf_args["idea_id"]
        if wf_args.get("idea_brief"):
            single["idea_brief"] = wf_args["idea_brief"]
        if wf_args.get("triage_id"):
            single["triage_id"] = wf_args["triage_id"]
        raw_items.append(single)
    else:
        raise ValueError(
            "Missing target specification: provide 'article_path', 'article_paths', 'items', 'idea_id', 'idea_brief', or 'triage_id'."
        )

    effective_root = repo_root or DEFAULT_REPO_ROOT
    seen: set[str] = set()
    normalized: list[dict[str, Any]] = []
    for item in raw_items:
        triage_id = item.get("triage_id")
        if triage_id:
            if mode and mode not in {"update", "simplify"}:
                raise ValueError("'triage_id' handoff in content workflow is supported for mode='update' or mode='simplify'.")
            if (effective_root / "triage" / "queue.json").is_file():
                t_path, t_status = _load_triage_article_from_queue(effective_root, str(triage_id))
                item["_triage_status"] = t_status
                if not item.get("article_path"):
                    item["article_path"] = t_path

        brief = item.get("idea_brief")
        idea_id = item.get("idea_id")
        if brief is not None:
            validate_against_schema(brief, IDEA_PICK_HANDOFF_SCHEMA, "idea_brief")
            idea_id = idea_id or brief["idea_id"]
            item["idea_id"] = idea_id
            if idea_id and (effective_root / "ideas" / "backlog.json").is_file():
                try:
                    _, status = _load_idea_brief_from_backlog(effective_root, idea_id)
                    item["_idea_status"] = status
                except KeyError:
                    pass
        elif idea_id:
            if mode and mode != "create":
                raise ValueError("'idea_id' handoff is only supported for mode='create'.")
            brief, status = _load_idea_brief_from_backlog(effective_root, str(idea_id))
            item["idea_brief"] = brief
            item["_idea_status"] = status

        if brief is not None:
            if not item.get("article_path"):
                item["article_path"] = f"articles/{brief['proposed_category']}/{brief['proposed_slug']}.md"
            if not item.get("title") and not wf_args.get("title"):
                item["title"] = brief["title"]
            if not item.get("source_url") and not wf_args.get("source_url") and brief.get("source_urls"):
                item["source_url"] = brief["source_urls"][0]

        rel_path = str(item["article_path"]).strip().removeprefix("./")
        if not ARTICLE_PATH_RE.match(rel_path):
            raise ValueError(
                f"article_path must match 'articles/<category>/<kebab-case>.md', got: {item['article_path']!r}"
            )
        safe_repo_path(effective_root, rel_path)
        if rel_path in seen:
            raise ValueError(f"Duplicate target article_path in batch: {rel_path!r}")
        seen.add(rel_path)
        item["article_path"] = rel_path
        normalized.append(item)
    return normalized


def _build_scoped_standing_prompt(
    action: str,
    item: dict[str, Any],
    is_batch: bool = False,
) -> str:
    rel_path = item["article_path"]
    category = rel_path.split("/", 2)[1]
    batch_guard = (
        "- BATCH ISOLATION: Do NOT edit sibling articles or shared files during parallel batch runs; "
        "restrict mutations strictly to your assigned target article.\n"
        if is_batch
        else ""
    )

    shared_guard = (
        "STRICT WRITE SCOPE (Option A4 + H3 Single-Writer Partitioning):\n"
        f"- Target article: `{rel_path}` (category: `{category}`).\n"
        f"{batch_guard}"
        "- NEVER edit `README.md`, `articles/README.md`, `reviews/README.md`, `articles/CHANGELOG.md`, "
        "`ideas/backlog.json`, or `ideas/README.md`. "
        "`reconcile_indexes.py` and `manage_ideas.py` handle all singleton index/backlog mutations in Stage 4.\n"
        "- Strictly enforce `.agent/rules/AGENTS.md` Invariants 1-3:\n"
        "  * Invariant 1: Pure OSI-approved open-source systems only; include the exact `Scope & Licensing Note` callout when covering tools/systems.\n"
        "  * Invariant 2: Lowercase `kebab-case.md` layout inside existing `articles/<category>/` directories.\n"
        "  * Invariant 3: Bottom section order `## Related Articles` (2-3 valid relative `.md` links) -> `## References` (if present) -> `## Changelog` (at very bottom, reverse chronological). Format all external URLs as `[Descriptive Title](https://...)` (never bare URLs; percent-encode `(`/` )` as `%28`/`%29`), and ensure same-page `#anchor` links match both GFM and Jekyll/Kramdown slugs (avoid `&` causing `--` vs `-` drift in linked headings).\n"
    )

    return (
        "You are a Scoped Content Agent for ThoughtsInWords.\n\n"
        f"{shared_guard}\n"
        f"Assigned action: `{action}`."
    )


def _build_scoped_turn1_prompt(
    mode: str,
    action: str,
    item: dict[str, Any],
    wf_args: dict[str, Any],
    today_long: str,
    today_short: str,
    baseline: dict[str, Any],
    allow_link_replacement: bool = False,
) -> str:
    rel_path = item["article_path"]
    category = rel_path.split("/", 2)[1]
    instructions = item.get("instructions") or wf_args.get("instructions") or ""
    source_url = item.get("source_url") or wf_args.get("source_url") or ""
    title_hint = item.get("title") or wf_args.get("title") or ""

    extra_lines: list[str] = []
    if title_hint:
        extra_lines.append(f"- Suggested Title: `{title_hint}`")
    if source_url:
        extra_lines.append(f"- Source URL to summarize/cite: `{source_url}`")
    if instructions:
        extra_lines.append(f"- Task Instructions: {instructions}")
    idea_brief = item.get("idea_brief")
    if idea_brief and mode == "create":
        extra_lines.append(f"- IDEA CURATION BRIEF (`{idea_brief['idea_id']}`):")
        extra_lines.append(f"  * Thesis: {idea_brief['thesis']}")
        if idea_brief.get("angle"):
            extra_lines.append(f"  * Garden Angle: {idea_brief['angle']}")
        if idea_brief.get("effort"):
            extra_lines.append(f"  * Effort Tier: `{idea_brief['effort']}`")
        extra_lines.append(f"  * Requires Pure-OSS Mandate: {idea_brief['requires_oss_mandate']}")
        extra_lines.append(f"  * Outline Points: {json.dumps(idea_brief['outline_points'])}")
        extra_lines.append(
            f"  * Seed Related Articles (convert repo-relative paths to relative links from `articles/{category}/`): "
            f"{json.dumps(idea_brief['related_articles'])}"
        )
        if idea_brief.get("brief_path"):
            extra_lines.append(f"  * Extended Brief Notes (read-only): `{idea_brief['brief_path']}`")
    extra_block = ("\n".join(extra_lines) + "\n") if extra_lines else ""

    link_rule = (
        f"- LINK REPLACEMENT AUDIT MODE ENABLED: You may replace or remove dead/non-OSS URLs from the {baseline['link_count']} baseline links, "
        "but you MUST preserve all other valid citations and document any replaced/removed URLs in `## Changelog`.\n"
        if allow_link_replacement
        else f"- Preserve ALL {baseline['link_count']} existing links/citations and `## References`.\n"
    )

    if mode == "create":
        mode_guidance = (
            f"MODE: Create New Article (`action: '{action}'`)\n"
            f"- Author `{rel_path}` with `# <Title>`, optional `**Source:** [Host](URL)`, `**Date:** {today_long}`, "
            "`## Summary`, `## Key Points`, structured body sections, `## Related Articles` (2-3 verified relative `.md` links), "
            f"optional `## References`, and `## Changelog` seeded with `- **{today_short}:** Initial publication.`.\n"
            "- If you add reciprocal links into closely related sibling articles, update their `**Last Updated:**` and `## Changelog` "
            "and list those exact paths in `reciprocal_articles_touched`.\n"
        )
    elif mode == "update":
        orig_date = baseline.get("original_date") or "<existing Date>"
        mode_guidance = (
            f"MODE: Update Existing Article (`action: '{action}'`)\n"
            f"- Read `{rel_path}` completely before editing.\n"
            f"- PRESERVE immutable `**Date:** {orig_date}` and add/update `**Last Updated:** {today_long}` directly beneath it.\n"
            f"{link_rule}"
            f"- Prepend `- **{today_short}:** <concise summary>.` to `## Changelog` at the very bottom (seeding `Initial publication.` if missing).\n"
            "- List any sibling articles modified for reciprocal cross-links in `reciprocal_articles_touched`.\n"
        )
    else:  # simplify
        orig_date = baseline.get("original_date") or "<existing Date>"
        simplify_link_rule = (
            f"- LINK REPLACEMENT AUDIT MODE ENABLED: You may replace or remove dead/non-OSS URLs from the {baseline['link_count']} baseline links, "
            "while preserving all other markdown links, citations, `## References`, `## Related Articles`, and prior `## Changelog` entries.\n"
            if allow_link_replacement
            else (
                f"- CRITICAL ZERO-LOSS GUARANTEE: Preserve 100% of the {baseline['link_count']} existing markdown links, citations, `## References`, "
                "`## Related Articles`, and prior `## Changelog` entries.\n"
            )
        )
        mode_guidance = (
            f"MODE: Simplify & Refactor Article (`action: '{action}'`)\n"
            f"- Read `{rel_path}` completely before editing.\n"
            "- Normalize header hierarchy (`#` -> `##` -> `###`), break up dense paragraphs/cluttered lists, add blank lines around headings/lists, "
            "and add a Mermaid diagram if complex structure warrants visualization.\n"
            f"- PRESERVE immutable `**Date:** {orig_date}` and add/update `**Last Updated:** {today_long}` directly beneath it.\n"
            f"{simplify_link_rule}"
            f"- Prepend `- **{today_short}:** Simplified formatting and structure (preserving all references and links).` to `## Changelog`.\n"
        )

    return (
        f"{mode_guidance}"
        f"{extra_block}\n"
        "Return your final structured JSON payload strictly via `finish` matching CONTENT_MUTATION_RESULT_SCHEMA."
    )


def _build_repair_prompt(rel_path: str, action: str, error_msg: str) -> str:
    return (
        f"STAGE 3 DETERMINISTIC GATE FAILURE for `{rel_path}` (`action: '{action}'`):\n"
        f"`{error_msg}`\n\n"
        "Repair Instructions:\n"
        f"1. Re-read `{rel_path}` on disk and fix the exact invariant, header, section-order, link-retention, or JSON schema issue reported above.\n"
        "2. Stay strictly within your scoped write boundary (never edit singleton READMEs, CHANGELOG.md, or JSON ledgers).\n"
        "3. Re-submit your corrected JSON payload via `finish` matching CONTENT_MUTATION_RESULT_SCHEMA."
    )


async def run_pipeline(runtime_env: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute the 4-stage hybrid content workflow inside `run_workflow` or a mock runtime."""
    ensure_dependencies()
    env: dict[str, Any] = runtime_env if runtime_env is not None else globals()
    repo_root = _resolve_repo_root(env)

    log_fn: Callable[..., Any] = _get_primitive("log", env, default=print)
    phase_fn: Callable[[str], Any] = _get_primitive("phase", env, default=lambda _name: None)
    agent_fn: Callable[..., Any] = _get_primitive("agent", env)
    parallel_fn: Callable[..., Any] = _get_primitive("parallel", env)
    wf_args: dict[str, Any] = _get_primitive("args", env, default={}) or {}

    mode = str(wf_args.get("mode", "")).strip().lower()
    if mode not in MODE_TO_ACTION:
        raise ValueError(f"Unsupported mode {mode!r}; expected one of {sorted(MODE_TO_ACTION)}.")
    action = MODE_TO_ACTION[mode]

    items = _normalize_items(wf_args, repo_root=repo_root, mode=mode)
    workspace = str(wf_args.get("workspace") or "inherit")
    if workspace in {"share", "branch"}:
        raise ValueError(
            "workspace='share'/'branch' is not supported in run_content_workflow.py because Stage 3 "
            "verifies files directly in repo_root; use workspace='inherit' with disjoint article_paths."
        )
    if workspace != "inherit":
        raise ValueError(f"Invalid workspace mode {workspace!r}; expected 'inherit'.")

    model = wf_args.get("model")
    chain_review = bool(wf_args.get("chain_review", False))
    allow_link_replacement = bool(wf_args.get("allow_link_replacement", False))
    dry_run = bool(wf_args.get("dry_run", False))

    today_dt = datetime.now()
    today_long = _format_long_date(today_dt)
    today_short = _format_short_date(today_dt)

    # ------------------------------------------------------------------
    # Stage 1: Baseline Snapshot & Scope Validation
    # ------------------------------------------------------------------
    phase_fn("Stage 1: Baseline Snapshot & Scope Validation")
    baselines: dict[str, dict[str, Any]] = {}
    for item in items:
        rel_path = item["article_path"]
        abs_path = safe_repo_path(repo_root, rel_path)
        if mode == "create":
            if abs_path.exists():
                raise FileExistsError(f"Target article already exists for mode='create': {abs_path}")
            if item.get("idea_id") and item.get("_idea_status") == "ready" and not dry_run:
                pick_cmd = build_python_cmd(
                    str(MANAGE_IDEAS_SCRIPT),
                    "--repo-root",
                    str(repo_root),
                    "--pick",
                    str(item["idea_id"]),
                )
                subprocess.run(pick_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)
                item["_idea_status"] = "in_progress"
            baselines[rel_path] = {
                "before_text": None,
                "original_date": None,
                "links": set(),
                "link_count": 0,
            }
        else:
            if not abs_path.is_file():
                raise FileNotFoundError(f"Target article does not exist on disk for mode={mode!r}: {abs_path}")
            if item.get("triage_id") and item.get("_triage_status") in {"queued", "triaged"} and not dry_run:
                pick_cmd = build_python_cmd(
                    str(MANAGE_TRIAGE_SCRIPT),
                    "--repo-root",
                    str(repo_root),
                    "--pick",
                    str(item["triage_id"]),
                )
                subprocess.run(pick_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)
                item["_triage_status"] = "in_progress"
            before_text = abs_path.read_text(encoding="utf-8")
            date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", before_text[:2000], flags=re.MULTILINE)
            links = extract_markdown_links(before_text)
            baselines[rel_path] = {
                "before_text": before_text,
                "original_date": date_m.group(1).strip() if date_m else None,
                "links": links,
                "link_count": len(links),
            }

    log_fn(
        f"Validated {len(items)} target article(s) for mode='{mode}' "
        f"(action='{action}', workspace='{workspace}', allow_link_replacement={allow_link_replacement})."
    )
    if allow_link_replacement and mode in {"update", "simplify"}:
        log_fn(
            f"AUDIT: allow_link_replacement=True enabled for mode='{mode}' across {len(items)} target article(s); "
            "any dropped or replaced links will be explicitly audited in Stage 3."
        )

    # ------------------------------------------------------------------
    # Stage 2: Scoped Content Subagent Execution (Stateful Handles)
    # ------------------------------------------------------------------
    phase_fn("Stage 2: Scoped Content Subagent Execution")

    handles: list[Any] = []
    handoffs: list[dict[str, Any]] = []
    verified_articles: list[dict[str, Any]] = []

    try:
        for item in items:
            rel_path = item["article_path"]
            standing_prompt = _build_scoped_standing_prompt(
                action=action,
                item=item,
                is_batch=(len(items) > 1),
            )
            kwargs: dict[str, Any] = {
                "role": f"Content {action}: {Path(rel_path).name}",
                "workspace": workspace,
            }
            if model:
                kwargs["model"] = model
            handles.append(agent_fn(standing_prompt, **kwargs))

        turn1_tasks = [
            (
                handle,
                _build_scoped_turn1_prompt(
                    mode=mode,
                    action=action,
                    item=item,
                    wf_args=wf_args,
                    today_long=today_long,
                    today_short=today_short,
                    baseline=baselines[item["article_path"]],
                    allow_link_replacement=allow_link_replacement,
                ),
            )
            for item, handle in zip(items, handles)
        ]

        if len(turn1_tasks) == 1:
            raw_results = [await turn1_tasks[0][0](turn1_tasks[0][1], schema=CONTENT_MUTATION_RESULT_SCHEMA)]
        else:
            raw_results = await parallel_fn(
                turn1_tasks,
                lambda pair: pair[0](pair[1], schema=CONTENT_MUTATION_RESULT_SCHEMA),
            )
        del turn1_tasks

        # ------------------------------------------------------------------
        # Stage 3: Deterministic Pre-Handoff Article & Link-Retention Gate
        # ------------------------------------------------------------------
        phase_fn("Stage 3: Deterministic Pre-Handoff Article & Link-Retention Gate")

        for item, handle, result in zip(items, handles, raw_results):
            rel_path = item["article_path"]
            repair_retries_used = 0
            while True:
                try:
                    validate_against_schema(result, CONTENT_MUTATION_RESULT_SCHEMA, f"content_result[{rel_path}]")
                    if result["article_path"] != rel_path:
                        raise SchemaValidationError(
                            f"Subagent returned mismatched article_path {result['article_path']!r}; expected {rel_path!r}."
                        )
                    if result["action"] != action:
                        raise SchemaValidationError(
                            f"Subagent returned mismatched action {result['action']!r}; expected {action!r}."
                        )

                    abs_path = safe_repo_path(repo_root, rel_path)
                    if not abs_path.is_file():
                        raise FileNotFoundError(f"Expected article was not written to disk: {abs_path}")
                    after_text = abs_path.read_text(encoding="utf-8")

                    gate = verify_article_mutation(
                        before_text=baselines[rel_path]["before_text"],
                        after_text=after_text,
                        action=action,
                        enforce_link_retention=(action in {"Simplified", "Updated"} and not allow_link_replacement),
                    )

                    handoff: dict[str, Any] = {
                        "action": action,
                        "article_path": rel_path,
                        "title": result["title"],
                        "date": gate["date"],
                        "changelog_summary": result["changelog_summary"],
                    }
                    if gate["last_updated"]:
                        handoff["last_updated"] = gate["last_updated"]
                    elif result.get("last_updated"):
                        handoff["last_updated"] = result["last_updated"]

                    recip_list = result.get("reciprocal_articles_touched") or []
                    if recip_list:
                        handoff["reciprocal_articles_touched"] = recip_list

                    validate_against_schema(handoff, INDEX_HANDOFF_SCHEMA, f"handoff[{rel_path}]")
                    break
                except (SchemaValidationError, FileNotFoundError) as exc:
                    if repair_retries_used >= MAX_REPAIR_RETRIES:
                        log_fn(f"GATE_FAILED [retries_exhausted={repair_retries_used}] {rel_path}: {exc}")
                        raise
                    repair_retries_used += 1
                    log_fn(
                        f"RETRY [{repair_retries_used}/{MAX_REPAIR_RETRIES}] Stage 3 gate failed for {rel_path}: {exc}. "
                        "Requesting bounded repair turn."
                    )
                    repair_prompt = _build_repair_prompt(rel_path, action, str(exc))
                    result = await handle(repair_prompt, schema=CONTENT_MUTATION_RESULT_SCHEMA)

            if allow_link_replacement and gate["dropped_links"]:
                log_fn(
                    f"AUDIT [{rel_path}]: allow_link_replacement=True permitted removal/replacement of "
                    f"{len(gate['dropped_links'])} link(s): {gate['dropped_links']}"
                )

            handoffs.append(handoff)
            verified_articles.append(
                {
                    "article_path": rel_path,
                    "title": result["title"],
                    "retained_links_count": gate["retained_links_count"],
                    "dropped_links": gate["dropped_links"],
                    "reciprocal_articles_touched": recip_list,
                    "repair_retries_used": repair_retries_used,
                }
            )
    finally:
        handles.clear()

    log_fn(f"Passed deterministic pre-handoff invariant & link-retention gate for {len(handoffs)} article(s).")

    # ------------------------------------------------------------------
    # Stage 4: Single-Writer Index Reconciliation & Optional Review Chain
    # ------------------------------------------------------------------
    phase_fn("Stage 4: Single-Writer Index Reconciliation & Optional Review Chain")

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
        cmd = build_python_cmd(str(RECONCILER_SCRIPT), "--handoff", json.dumps(handoffs))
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

    idea_published_ids: list[str] = []
    if mode == "create" and not dry_run:
        for item in items:
            if item.get("idea_id"):
                pub_cmd = build_python_cmd(
                    str(MANAGE_IDEAS_SCRIPT),
                    "--repo-root",
                    str(repo_root),
                    "--mark-published",
                    str(item["idea_id"]),
                    "--article-path",
                    item["article_path"],
                )
                subprocess.run(pub_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)
                idea_published_ids.append(str(item["idea_id"]))

    triage_resolved_ids: list[str] = []
    if mode in {"update", "simplify"} and not dry_run:
        for item in items:
            if item.get("triage_id"):
                res_cmd = build_python_cmd(
                    str(MANAGE_TRIAGE_SCRIPT),
                    "--repo-root",
                    str(repo_root),
                    "--resolve",
                    str(item["triage_id"]),
                    "--resolution-ref",
                    item["article_path"],
                )
                subprocess.run(res_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)
                triage_resolved_ids.append(str(item["triage_id"]))

    review_results: Any = None
    if chain_review:
        log_fn(f"Chaining into run_review_workflow.py for {len(items)} article(s)...")
        review_mod = runpy.run_path(str(REVIEW_WORKFLOW_SCRIPT), init_globals=dict(env))
        review_env = dict(env)
        review_args = {
            k: v
            for k, v in wf_args.items()
            if k
            in {
                "dry_run",
                "reviewer_type",
                "reviewer_model",
                "remediator_model",
                "generate_image",
                "include_fable",
                "mermaid_essence",
                "image_style",
            }
        }
        review_args["article_paths"] = [item["article_path"] for item in items]
        review_env["args"] = review_args
        review_results = await review_mod["run_pipeline"](review_env)

    summary = {
        "mode": mode,
        "action": action,
        "allow_link_replacement": allow_link_replacement,
        "processed_count": len(verified_articles),
        "total_repair_retries": sum(a["repair_retries_used"] for a in verified_articles),
        "articles": verified_articles,
        "handoffs": handoffs,
        "idea_published_ids": idea_published_ids,
        "triage_resolved_ids": triage_resolved_ids,
        "review_results": review_results,
    }
    print(json.dumps(summary, indent=2))
    return summary


def _run_self_test() -> None:
    """Exercise create, update, batch simplify, and link-drop rejection with mock agents."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_root = Path(tmp_dir)
        (tmp_root / "articles" / "devops").mkdir(parents=True, exist_ok=True)
        (tmp_root / "articles" / "tools").mkdir(parents=True, exist_ok=True)

        sibling_path = tmp_root / "articles" / "devops" / "sibling-guide.md"
        sibling_path.write_text(
            "# Sibling Guide\n\n"
            "**Date:** November 10, 2026\n\n"
            "## Related Articles\n\n"
            "- [Other](other.md) — context.\n\n"
            "## Changelog\n\n"
            "- **Nov 10, 2026:** Initial publication.\n",
            encoding="utf-8",
        )

        # 1. Test mode="create"
        new_rel = "articles/devops/hybrid-demo.md"

        def _make_mock_env(
            wf_args: dict[str, Any],
            drop_link: bool = False,
            repair_on_retry: bool = False,
        ) -> tuple[dict[str, Any], list[str], list[str], dict[str, int]]:
            phases_seen: list[str] = []
            logs_seen: list[str] = []
            handle_calls: dict[str, int] = {}

            class _MockContentHandle:
                def __init__(self, standing_prompt: str, role: str) -> None:
                    self.standing_prompt = standing_prompt
                    self.role = role
                    m_path = re.search(r"Target article:\s*`([^`]+)`", standing_prompt)
                    assert m_path, f"Missing target path in standing prompt: {standing_prompt}"
                    self.target_rel = m_path.group(1)
                    handle_calls[self.target_rel] = 0

                async def __call__(self, turn_prompt: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
                    assert schema == CONTENT_MUTATION_RESULT_SCHEMA
                    handle_calls[self.target_rel] += 1
                    turn = handle_calls[self.target_rel]
                    mode = wf_args["mode"]
                    target_rel = self.target_rel
                    abs_target = tmp_root / target_rel

                    if turn > 1:
                        assert "STAGE 3 DETERMINISTIC GATE FAILURE" in turn_prompt
                        if repair_on_retry:
                            # Restore dropped link or add missing Last Updated on repair turn
                            existing = abs_target.read_text(encoding="utf-8")
                            if "https://example.org/spec" not in existing and "https://example.org/replacement" not in existing:
                                existing = existing.replace("Spec", "[Spec](https://example.org/spec)")
                            if "**Last Updated:**" not in existing:
                                existing = existing.replace(
                                    "**Date:** November 20, 2026\n",
                                    "**Date:** November 20, 2026\n**Last Updated:** November 20, 2026\n",
                                )
                            abs_target.write_text(existing, encoding="utf-8")
                            return {
                                "action": MODE_TO_ACTION[mode],
                                "article_path": target_rel,
                                "title": "Hybrid Control Plane Demo",
                                "date": "November 20, 2026",
                                "last_updated": "November 20, 2026",
                                "changelog_summary": "Repaired missing header/link on Stage 3 retry",
                            }

                    if mode == "create":
                        abs_target.write_text(
                            "# Hybrid Control Plane Demo\n\n"
                            "**Date:** November 20, 2026\n\n"
                            "> **Scope & Licensing Note:** This article strictly covers pure open-source systems. "
                            "Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.\n\n"
                            "## Summary\n\nDemo with [Sibling Guide](sibling-guide.md) and [Spec](https://example.org/spec).\n\n"
                            "## Related Articles\n\n"
                            "- [Sibling Guide](sibling-guide.md) — baseline context.\n\n"
                            "## References\n\n"
                            "- [Spec](https://example.org/spec)\n\n"
                            "## Changelog\n\n"
                            "- **Nov 20, 2026:** Initial publication.\n",
                            encoding="utf-8",
                        )
                        return {
                            "action": "Added",
                            "article_path": target_rel,
                            "title": "Hybrid Control Plane Demo",
                            "date": "November 20, 2026",
                            "changelog_summary": "Created hybrid control plane demo article",
                            "reciprocal_articles_touched": ["articles/devops/sibling-guide.md"],
                        }

                    if mode == "update":
                        existing = abs_target.read_text(encoding="utf-8")
                        if repair_on_retry and turn == 1:
                            # Intentionally omit **Last Updated:** on Turn 1 to trigger bounded Stage 3 repair
                            updated = existing.replace(
                                "## Changelog\n\n",
                                "## Changelog\n\n- **Nov 20, 2026:** Expanded architecture section.\n",
                            )
                        else:
                            updated = existing.replace(
                                "**Date:** November 20, 2026\n",
                                "**Date:** November 20, 2026\n**Last Updated:** November 20, 2026\n",
                            ).replace(
                                "## Changelog\n\n",
                                "## Changelog\n\n- **Nov 20, 2026:** Expanded architecture section.\n",
                            )
                        if drop_link:
                            updated = updated.replace(
                                "[Spec](https://example.org/spec)",
                                "[Replacement](https://example.org/replacement)",
                            )
                        abs_target.write_text(updated, encoding="utf-8")
                        return {
                            "action": "Updated",
                            "article_path": target_rel,
                            "title": "Hybrid Control Plane Demo",
                            "date": "November 20, 2026",
                            "last_updated": "November 20, 2026",
                            "changelog_summary": "Expanded architecture section",
                        }

                    # mode == "simplify"
                    existing = abs_target.read_text(encoding="utf-8")
                    updated = existing.replace(
                        "**Date:** November 10, 2026\n",
                        "**Date:** November 10, 2026\n**Last Updated:** November 20, 2026\n",
                    )
                    if "**Last Updated:**" not in updated:
                        updated = updated.replace(
                            "**Date:** November 20, 2026\n",
                            "**Date:** November 20, 2026\n**Last Updated:** November 20, 2026\n",
                        )
                    updated = updated.replace(
                        "## Changelog\n\n",
                        "## Changelog\n\n- **Nov 20, 2026:** Simplified formatting.\n",
                    )
                    if drop_link:
                        updated = updated.replace("[Spec](https://example.org/spec)", "Spec")
                    abs_target.write_text(updated, encoding="utf-8")
                    return {
                        "action": "Simplified",
                        "article_path": target_rel,
                        "title": abs_target.stem.replace("-", " ").title(),
                        "date": "November 20, 2026" if "hybrid-demo" in target_rel else "November 10, 2026",
                        "last_updated": "November 20, 2026",
                        "changelog_summary": "Simplified formatting and structure",
                    }

            def _mock_agent(prompt: str | None = None, schema: dict[str, Any] | None = None, role: str = "", **kw: Any) -> Any:
                assert schema is None, "Stage 2 content writers must be created as stateful handles"
                if len(wf_args.get("article_paths") or []) > 1:
                    assert kw.get("workspace") == "inherit"
                return _MockContentHandle(prompt or "", role)

            async def _mock_parallel(items_list: list[Any], fn: Callable[[Any], Any]) -> list[Any]:
                return await asyncio.gather(*(fn(item) for item in items_list))

            env: dict[str, Any] = {
                "WORKSPACES": (str(tmp_root),),
                "args": wf_args,
                "log": logs_seen.append,
                "phase": phases_seen.append,
                "agent": _mock_agent,
                "parallel": _mock_parallel,
            }
            return env, phases_seen, logs_seen, handle_calls

        # Run create
        create_env, create_phases, _, create_calls = _make_mock_env(
            {"mode": "create", "article_path": new_rel, "dry_run": True}
        )
        res_create = asyncio.run(run_pipeline(create_env))
        assert len(create_phases) == 4
        assert res_create["processed_count"] == 1
        assert res_create["total_repair_retries"] == 0
        assert create_calls[new_rel] == 1
        assert res_create["handoffs"][0]["reciprocal_articles_touched"] == ["articles/devops/sibling-guide.md"]

        # Run update
        update_env, _, _, update_calls = _make_mock_env({"mode": "update", "article_path": new_rel, "dry_run": True})
        res_update = asyncio.run(run_pipeline(update_env))
        assert res_update["action"] == "Updated"
        assert res_update["articles"][0]["retained_links_count"] == 2
        assert res_update["articles"][0]["repair_retries_used"] == 0
        assert update_calls[new_rel] == 1

        # P2-2: Recoverable Stage 3 SchemaValidationError on Turn 1 -> bounded Turn 2 repair succeeds
        saved_hybrid = (tmp_root / new_rel).read_text(encoding="utf-8")
        (tmp_root / new_rel).write_text(
            saved_hybrid.replace("**Last Updated:** November 20, 2026\n", ""),
            encoding="utf-8",
        )
        repair_env, _, repair_logs, repair_calls = _make_mock_env(
            {"mode": "update", "article_path": new_rel, "dry_run": True},
            repair_on_retry=True,
        )
        res_repair = asyncio.run(run_pipeline(repair_env))
        assert res_repair["total_repair_retries"] == 1
        assert res_repair["articles"][0]["repair_retries_used"] == 1
        assert repair_calls[new_rel] == 2
        assert any("RETRY [1/1]" in ln for ln in repair_logs), f"Expected RETRY log, got {repair_logs}"

        # P2-1: allow_link_replacement=True permits intentional URL replacement with explicit audit logging
        (tmp_root / new_rel).write_text(saved_hybrid, encoding="utf-8")
        replace_env, _, replace_logs, replace_calls = _make_mock_env(
            {"mode": "update", "article_path": new_rel, "allow_link_replacement": True, "dry_run": True},
            drop_link=True,
        )
        res_replace = asyncio.run(run_pipeline(replace_env))
        assert res_replace["allow_link_replacement"] is True
        assert res_replace["articles"][0]["dropped_links"] == ["https://example.org/spec"]
        assert replace_calls[new_rel] == 1
        assert any("AUDIT [" in ln and "https://example.org/spec" in ln for ln in replace_logs), (
            f"Expected AUDIT log with replaced link, got {replace_logs}"
        )
        # Restore baseline hybrid-demo content with original Spec link for subsequent simplify tests
        (tmp_root / new_rel).write_text(saved_hybrid, encoding="utf-8")

        # Run batch simplify across 2 files
        batch_env, _, _, batch_calls = _make_mock_env(
            {
                "mode": "simplify",
                "article_paths": [new_rel, "articles/devops/sibling-guide.md"],
                "dry_run": True,
            }
        )
        res_batch = asyncio.run(run_pipeline(batch_env))
        assert res_batch["processed_count"] == 2
        assert res_batch["total_repair_retries"] == 0
        assert batch_calls[new_rel] == 1 and batch_calls["articles/devops/sibling-guide.md"] == 1

        # Negative test: explicit workspace='share' must fail fast
        share_env, _, _, _ = _make_mock_env(
            {"mode": "simplify", "article_path": new_rel, "workspace": "share", "dry_run": True}
        )
        try:
            asyncio.run(run_pipeline(share_env))
            raise AssertionError("Expected ValueError when workspace='share' is passed")
        except ValueError:
            pass

        # Negative test: persistent dropped link during simplify must fail loudly after max-1 repair retry
        drop_env, _, drop_logs, drop_calls = _make_mock_env(
            {"mode": "simplify", "article_path": new_rel, "dry_run": True},
            drop_link=True,
            repair_on_retry=False,
        )
        try:
            asyncio.run(run_pipeline(drop_env))
            raise AssertionError("Expected SchemaValidationError when link was dropped during simplify")
        except SchemaValidationError:
            assert drop_calls[new_rel] == 2, f"Expected 2 attempts (1 initial + 1 repair retry), got {drop_calls[new_rel]}"
            assert any("GATE_FAILED [retries_exhausted=1]" in ln for ln in drop_logs)

        # Closed-loop Phase 7C test: capture -> enrich -> pick -> create (idea_id handoff) -> mark-published -> verify
        (tmp_root / "reviews").mkdir(parents=True, exist_ok=True)
        (tmp_root / "archive").mkdir(parents=True, exist_ok=True)
        (tmp_root / ".agent" / "skills" / "curate_ideas").mkdir(parents=True, exist_ok=True)
        (tmp_root / "README.md").write_text("# ThoughtsInWords\n", encoding="utf-8")
        (tmp_root / "articles" / "README.md").write_text("# Articles\n", encoding="utf-8")
        (tmp_root / "reviews" / "README.md").write_text("# Reviews\n", encoding="utf-8")
        (tmp_root / "archive" / "README.md").write_text("# Archive\n", encoding="utf-8")
        (tmp_root / ".agent" / "skills" / "curate_ideas" / "SKILL.md").write_text("# Curate Ideas\n", encoding="utf-8")

        from manage_ideas import capture_idea, pick_idea, update_idea, verify_backlog_integrity

        cap = capture_idea(
            tmp_root,
            {
                "title": "Closed Loop Hybrid Idea",
                "proposed_slug": "closed-loop-hybrid-idea",
                "proposed_category": "devops",
                "thesis": "End-to-end idea handoff connects backlog curation directly to scoped article creation.",
                "angle": "Validates Phase 7C closed-loop workflow.",
                "origin": "manual",
                "outline_points": ["Capture and enrich", "Pick handoff into create_article"],
                "related_articles": ["articles/devops/sibling-guide.md"],
                "requires_oss_mandate": True,
                "oss_compliance_status": "verified",
                "garden_pillars": ["gaps-and-craft", "digital-sovereignty-oss"],
            },
            today_iso="2026-12-05",
        )
        iid = cap["captured"]["id"]
        update_idea(
            tmp_root,
            iid,
            {
                "status": "ready",
                "scores": {
                    "garden_pillar_alignment": 8.5,
                    "novelty_non_overlap": 9.0,
                    "invariant1_oss_readiness": 10.0,
                    "cross_link_trail_leverage": 8.5,
                    "evergreen_durability": 8.5,
                    "scope_source_readiness": 8.5,
                },
            },
            today_iso="2026-12-05",
        )
        pick_idea(tmp_root, iid, today_iso="2026-12-05")

        # Launch run_pipeline with ONLY idea_id (article_path auto-resolved from ideas/backlog.json)
        idea_create_env, _, _, _ = _make_mock_env({"mode": "create", "idea_id": iid, "dry_run": True})
        res_idea_create = asyncio.run(run_pipeline(idea_create_env))
        created_rel = res_idea_create["articles"][0]["article_path"]
        assert created_rel == "articles/devops/closed-loop-hybrid-idea.md"

        # Verify CLI --mark-published & --verify pass on tmp_root
        subprocess.run(
            build_python_cmd(
                str(MANAGE_IDEAS_SCRIPT),
                "--repo-root",
                str(tmp_root),
                "--today",
                "2026-12-05",
                "--mark-published",
                iid,
                "--article-path",
                created_rel,
            ),
            env=get_uv_env(),
            capture_output=True,
            text=True,
            check=True,
        )
        assert verify_backlog_integrity(tmp_root) == []

        # Closed-loop Phase 8C triage test: scan -> verdict -> pick -> update (triage_id) -> resolve -> verify_triage_integrity
        from manage_triage import (  # noqa: E402
            apply_verdicts,
            pick_triage_item,
            resolve_triage_item,
            scan_articles,
            verify_triage_integrity,
        )

        (tmp_root / "plan").mkdir(parents=True, exist_ok=True)
        (tmp_root / ".agent" / "skills" / "triage_articles").mkdir(parents=True, exist_ok=True)
        (tmp_root / "ideas" / "README.md").write_text("# Ideas\n", encoding="utf-8")
        (tmp_root / "plan" / "06-article-lifecycle-triage-and-supersession-plan.md").write_text("# Plan 06\n", encoding="utf-8")
        (tmp_root / ".agent" / "skills" / "triage_articles" / "SKILL.md").write_text("# Triage\n", encoding="utf-8")

        scan_articles(tmp_root, today_iso="2026-12-06")
        hygiene_rel = "articles/tools/needs-hygiene.md"
        (tmp_root / hygiene_rel).write_text("# Needs Hygiene\n\nShort hygiene body.\n", encoding="utf-8")
        t_scan = scan_articles(tmp_root, today_iso="2026-12-06")
        tid = t_scan["new_detected_ids"][0]
        apply_verdicts(
            tmp_root,
            [
                {
                    "triage_id": tid,
                    "article_path": hygiene_rel,
                    "disposition": "metadata_hygiene",
                    "scores": {
                        "invariant1_oss_severity": 0.0,
                        "structural_metadata_severity": 6.0,
                        "overlap_redundancy": 0.0,
                        "depth_durability_gap": 4.0,
                        "blast_radius_visibility": 3.0,
                    },
                    "recommended_action": "Backfill Date and Related Articles via update_article.",
                    "disposition_reason": "Missing Date and Related Articles.",
                }
            ],
            today_iso="2026-12-06",
        )
        t_handoff = pick_triage_item(tmp_root, tid, today_iso="2026-12-06")
        assert t_handoff["execution_args"]["triage_id"] == tid
        # Seed Date/Changelog so mock update agent produces valid Invariant 3 article
        (tmp_root / hygiene_rel).write_text(
            "# Needs Hygiene\n\n**Date:** November 20, 2026\n\nShort hygiene body.\n\n"
            "## Related Articles\n\n- [Sibling](../devops/sibling-guide.md) — link.\n\n"
            "## Changelog\n\n- **Nov 20, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        t_upd_env, _, _, _ = _make_mock_env({"mode": "update", "triage_id": tid, "dry_run": True})
        res_t_upd = asyncio.run(run_pipeline(t_upd_env))
        assert res_t_upd["articles"][0]["article_path"] == hygiene_rel
        resolve_triage_item(tmp_root, tid, hygiene_rel, today_iso="2026-12-06")
        assert verify_triage_integrity(tmp_root) == []

        print(
            "✅ run_content_workflow.py self-test passed "
            "(create, update, batch parallel simplify, link-drop rejection, closed-loop idea & triage handoffs & dry-run reconciler verified)."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Hybrid content workflow runner and offline self-test.")
    parser.add_argument("--self-test", action="store_true", help="Run offline mock content pipeline self-test.")
    cli_args = parser.parse_args()
    if cli_args.self_test:
        _run_self_test()
    else:
        parser.print_help()
