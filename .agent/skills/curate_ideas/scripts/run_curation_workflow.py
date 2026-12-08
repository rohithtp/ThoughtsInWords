#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Pure Hybrid internal-only scout and enrichment orchestrator for `curate_ideas` (Option C3).

Supports `mode` in {"scout", "enrich"} inside Antigravity `run_workflow`:
  - Phases 7A-7C scope: strictly internal-only repository mining (active articles,
    thin categories, Reading Trails, reviews/ Deferred items, archive/ gaps) plus
    enrichment of captured ideas. Opt-in external web scouting is deferred to Phase 7D.
  - Read-only parallel subagents emit schema-validated JSON (`IDEA_SCOUT_RESULT_SCHEMA`
    or `IDEA_ENRICH_RESULT_SCHEMA`), while every backlog mutation routes through
    the deterministic single-writer engine `manage_ideas.py`.
  - Never invokes `create_article` or mutates `articles/` (strict human `pick` boundary).

Invoke via `run_workflow`:
  run_workflow(
      Script=(
          "import runpy\\n"
          "mod = runpy.run_path('.agent/skills/curate_ideas/scripts/run_curation_workflow.py', init_globals=globals())\\n"
          "await mod['run_pipeline'](globals())\\n"
      ),
      Args={"mode": "scout"},
      Description="Run internal-only read-only idea scouting workflow",
  )

Self-test locally without LLM calls:
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/curate_ideas/scripts/run_curation_workflow.py --self-test
"""

from __future__ import annotations

import argparse
import asyncio
import glob
import json
import re
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, Callable

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
CURATE_SCRIPTS_DIR = Path(__file__).resolve().parent
REVIEW_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "review_article" / "scripts"

for _dir in (CURATE_SCRIPTS_DIR, REVIEW_SCRIPTS_DIR):
    if str(_dir) not in sys.path:
        sys.path.insert(0, str(_dir))

from manage_ideas import (  # noqa: E402
    ingest_candidates,
    load_backlog,
    scan_repo_corpus,
    update_idea,
    verify_backlog_integrity,
)
from schemas import (  # noqa: E402
    IDEA_CATEGORIES,
    IDEA_EFFORTS,
    IDEA_OSS_STATUSES,
    IDEA_PILLARS,
    IDEA_SCOUT_RESULT_SCHEMA,
    IDEA_SCORE_WEIGHTS,
    SchemaValidationError,
    compute_idea_score,
    ensure_dependencies,
    validate_against_schema,
)

IDEA_ENRICH_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "idea_id",
        "thesis",
        "angle",
        "outline_points",
        "related_articles",
        "requires_oss_mandate",
        "oss_compliance_status",
        "garden_pillars",
        "scores",
        "effort",
    ],
    "properties": {
        "idea_id": {"type": "string", "pattern": "^IDEA-[0-9]{3,}$"},
        "thesis": {"type": "string", "minLength": 10},
        "angle": {"type": "string", "minLength": 5},
        "outline_points": {"type": "array", "minItems": 2, "items": {"type": "string"}},
        "related_articles": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
        "requires_oss_mandate": {"type": "boolean"},
        "oss_compliance_status": {"type": "string", "enum": list(IDEA_OSS_STATUSES)},
        "garden_pillars": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string", "enum": list(IDEA_PILLARS)},
        },
        "scores": {
            "type": "object",
            "required": list(IDEA_SCORE_WEIGHTS.keys()),
            "properties": {
                k: {"type": "number", "minimum": 0.0, "maximum": 10.0}
                for k in IDEA_SCORE_WEIGHTS
            },
        },
        "effort": {"type": "string", "enum": list(IDEA_EFFORTS)},
        "disposition_note": {"type": "string"},
    },
}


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


def collect_internal_repo_signals(repo_root: Path) -> dict[str, Any]:
    """Deterministically gather internal-only repository gap signals (Phases 7A-7C)."""
    corpus = scan_repo_corpus(repo_root)
    cat_counts: Counter[str] = Counter({cat: 0 for cat in IDEA_CATEGORIES})
    for info in corpus["all_docs"]:
        if info["kind"] == "article" and info["category"] in cat_counts:
            cat_counts[info["category"]] += 1

    thin_categories = {cat: cnt for cat, cnt in sorted(cat_counts.items()) if cnt <= 5}

    reading_trails: list[str] = []
    articles_readme = repo_root / "articles" / "README.md"
    if articles_readme.is_file():
        in_trails = False
        for ln in articles_readme.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("## Cross-Cutting Reading Trails"):
                in_trails = True
                continue
            if in_trails and ln.strip().startswith("## "):
                break
            if in_trails and ln.strip().startswith("* **"):
                reading_trails.append(ln.strip())

    deferred_review_items: list[dict[str, str]] = []
    reviews_dir = repo_root / "reviews"
    if reviews_dir.is_dir():
        for abs_str in sorted(glob.glob(str(reviews_dir / "**" / "*-review.md"), recursive=True)):
            p = Path(abs_str)
            rel = p.relative_to(repo_root).as_posix()
            for ln in p.read_text(encoding="utf-8").splitlines():
                if "| Deferred |" in ln:
                    deferred_review_items.append({"review_path": rel, "row": ln.strip()})

    archived_entries = [
        {"path": d["path"], "category": d["category"], "title": d["title"]}
        for d in corpus["all_docs"]
        if d["kind"] == "archive"
    ]

    backlog = load_backlog(repo_root, create_if_missing=True)
    existing_idea_slugs = [i["proposed_slug"] for i in backlog.get("ideas", [])]

    return {
        "active_article_count": sum(cat_counts.values()),
        "category_counts": dict(sorted(cat_counts.items())),
        "thin_categories": thin_categories,
        "reading_trails": reading_trails,
        "deferred_review_items": deferred_review_items,
        "archived_entries": archived_entries,
        "existing_article_paths": [d["path"] for d in corpus["all_docs"] if d["kind"] == "article"],
        "existing_article_slugs": sorted(corpus["active_by_slug"].keys()),
        "existing_archive_slugs": sorted(corpus["archive_by_slug"].keys()),
        "existing_idea_slugs": existing_idea_slugs,
    }


def _select_relevant_article_paths(
    signals: dict[str, Any],
    preferred_categories: set[str] | None = None,
    limit: int = 80,
) -> list[str]:
    """Select relevant article paths prioritizing preferred categories, then round-robin across all categories."""
    all_paths: list[str] = list(signals.get("existing_article_paths") or [])
    if len(all_paths) <= limit:
        return all_paths

    by_cat: dict[str, list[str]] = {}
    for p in all_paths:
        parts = p.split("/")
        cat = parts[1] if len(parts) > 2 else ""
        by_cat.setdefault(cat, []).append(p)

    selected: list[str] = []
    seen: set[str] = set()
    for cat in sorted(preferred_categories or ()):
        for p in by_cat.get(cat, []):
            if p not in seen:
                selected.append(p)
                seen.add(p)
                if len(selected) >= limit:
                    return selected

    cat_queues = [list(by_cat[c]) for c in sorted(by_cat)]
    while len(selected) < limit and any(cat_queues):
        for q in cat_queues:
            if not q:
                continue
            p = q.pop(0)
            if p not in seen:
                selected.append(p)
                seen.add(p)
                if len(selected) >= limit:
                    break
    return selected


def _build_scout_prompts(signals: dict[str, Any], limit_per_scout: int) -> list[tuple[str, str]]:
    read_only_guard = (
        "CRITICAL READ-ONLY CONSTRAINT: You are an internal-only read-only scouting agent.\n"
        "- Do NOT call write_file, edit_file, or any mutating run_command.\n"
        "- Do NOT browse or cite unverified external commercial/proprietary/open-core products.\n"
        "- Enforce `.agent/rules/AGENTS.md` Invariant 1 (pure OSI-approved open-source systems only) "
        "and `.agent/skills/curate_ideas/references/curation-rubric.md`.\n"
        "- NEVER use `proposed_slug` values that already exist in `existing_article_slugs`, "
        "`existing_archive_slugs`, or `existing_idea_slugs`.\n"
        "- Every path in `related_articles` MUST be an exact existing path from `existing_article_paths`.\n"
        "- Submit structured JSON strictly via `finish` matching IDEA_SCOUT_RESULT_SCHEMA."
    )

    gap_prompt = (
        f"You are the Garden Gap Analyst for ThoughtsInWords.\n\n{read_only_guard}\n\n"
        f"Propose up to {limit_per_scout} high-leverage article candidates (`origin: 'garden_gap'`) that strengthen "
        f"thin categories ({json.dumps(signals['thin_categories'])}) or bridge Cross-Cutting Reading Trails.\n"
        f"Category counts: {json.dumps(signals['category_counts'])}\n"
        f"Reading Trails: {json.dumps(signals['reading_trails'])}\n"
        f"Existing article slugs to avoid: {json.dumps(signals['existing_article_slugs'])}\n"
        f"Existing backlog slugs to avoid: {json.dumps(signals['existing_idea_slugs'])}\n"
        f"Sample valid related_articles paths: {json.dumps(_select_relevant_article_paths(signals, set(signals['thin_categories'].keys())))}\n"
    )

    audit_prompt = (
        f"You are the Audit & Archive Miner for ThoughtsInWords.\n\n{read_only_guard}\n\n"
        f"Propose up to {limit_per_scout} high-leverage article candidates (`origin: 'review_followup'`) mined from "
        f"`reviews/` Deferred follow-ups and `archive/` pure-OSS replacement/companion opportunities.\n"
        f"Deferred review items: {json.dumps(signals['deferred_review_items'])}\n"
        f"Archived entries: {json.dumps(signals['archived_entries'])}\n"
        f"Existing article slugs to avoid: {json.dumps(signals['existing_article_slugs'])}\n"
        f"Existing backlog slugs to avoid: {json.dumps(signals['existing_idea_slugs'])}\n"
        f"Sample valid related_articles paths: {json.dumps(_select_relevant_article_paths(signals, set(signals['thin_categories'].keys())))}\n"
    )

    return [
        ("Garden Gap Analyst", gap_prompt),
        ("Audit & Archive Miner", audit_prompt),
    ]


def _build_enrich_prompt(item: dict[str, Any], signals: dict[str, Any]) -> str:
    return (
        f"You are the Read-Only Idea Enricher for ThoughtsInWords.\n\n"
        "CRITICAL READ-ONLY CONSTRAINT: Do NOT write or edit any files.\n"
        "Read `.agent/rules/AGENTS.md` (Invariant 1), `README.md` (5 Pillars), and "
        "`.agent/skills/curate_ideas/references/curation-rubric.md`.\n"
        "Evaluate and enrich the following idea record:\n"
        f"{json.dumps(item, indent=2)}\n\n"
        f"Valid existing article paths for `related_articles`: "
        f"{json.dumps(_select_relevant_article_paths(signals, {str(item.get('proposed_category', ''))}))}\n\n"
        "Requirements:\n"
        "- Sharpen `thesis`, `angle`, and concrete `outline_points` (2+ items).\n"
        "- Verify Invariant 1 pure-OSS compliance (`verified`, `not_applicable`, or `blocked_proprietary`).\n"
        "- Score all 6 rubric dimensions honestly (`0.0–10.0`).\n"
        "- Return JSON strictly via `finish` matching IDEA_ENRICH_RESULT_SCHEMA."
    )


async def run_pipeline(runtime_env: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute internal-only parallel scouting or idea enrichment inside `run_workflow`."""
    ensure_dependencies()
    env: dict[str, Any] = runtime_env if runtime_env is not None else globals()
    repo_root = _resolve_repo_root(env)

    log_fn: Callable[..., Any] = _get_primitive("log", env, default=print)
    phase_fn: Callable[[str], Any] = _get_primitive("phase", env, default=lambda _name: None)
    agent_fn: Callable[..., Any] = _get_primitive("agent", env)
    parallel_fn: Callable[..., Any] = _get_primitive("parallel", env)
    wf_args: dict[str, Any] = _get_primitive("args", env, default={}) or {}

    if wf_args.get("include_web_scout"):
        raise ValueError(
            "External web scouting (Phase 7D) is deferred; Phases 7A-7C support internal-only repo "
            "scouting and manual capture/URLs."
        )

    mode = str(wf_args.get("mode", "scout")).strip().lower()
    if mode not in {"scout", "enrich"}:
        raise ValueError(f"Unsupported mode {mode!r}; expected 'scout' or 'enrich'.")

    scout_type = str(wf_args.get("scout_type") or "research")
    model = wf_args.get("model")
    dry_run = bool(wf_args.get("dry_run", False))
    today_iso = str(wf_args.get("today") or date.today().isoformat())

    # ------------------------------------------------------------------
    # Stage 1: Deterministic Internal Repository Signal Collection
    # ------------------------------------------------------------------
    phase_fn("Stage 1: Collect Internal Repository Signals")
    signals = collect_internal_repo_signals(repo_root)
    log_fn(
        f"Collected internal signals across {signals['active_article_count']} active articles "
        f"(thin categories: {list(signals['thin_categories'].keys())})."
    )

    if mode == "scout":
        limit_per_scout = int(wf_args.get("limit_per_scout", 3))
        phase_fn("Stage 2: Parallel Read-Only Internal Scouting")
        scout_jobs = _build_scout_prompts(signals, limit_per_scout)

        def _launch_scout(job: tuple[str, str]) -> Any:
            role_name, prompt = job
            kwargs: dict[str, Any] = {
                "schema": IDEA_SCOUT_RESULT_SCHEMA,
                "role": role_name,
                "type_name": scout_type,
                "workspace": "inherit",
            }
            if model:
                kwargs["model"] = model
            return agent_fn(prompt, **kwargs)

        raw_scout_results = await parallel_fn(scout_jobs, _launch_scout)

        phase_fn("Stage 3: Deduplicate, Screen & Ingest Candidates")
        candidates: list[dict[str, Any]] = []
        notes: list[str] = []
        rejected_web_scout = 0
        for res in raw_scout_results:
            validate_against_schema(res, IDEA_SCOUT_RESULT_SCHEMA, "scout_result")
            notes.extend(res.get("notes", []))
            for cand in res["candidates"]:
                if cand.get("origin") == "web_scout":
                    rejected_web_scout += 1
                    continue
                candidates.append(cand)

        ingest_res = ingest_candidates(repo_root, candidates, today_iso=today_iso, dry_run=dry_run)
        if not dry_run and (repo_root / "ideas").is_dir():
            errs = verify_backlog_integrity(repo_root)
            if errs:
                raise SchemaValidationError(f"Check 10 backlog verification failed: {errs}")

        summary = {
            "mode": "scout",
            "dry_run": dry_run,
            "candidates_received": len(candidates),
            "rejected_web_scout_count": rejected_web_scout,
            "added_count": ingest_res["added_count"],
            "skipped_count": ingest_res["skipped_count"],
            "added_ids": [i["id"] for i in ingest_res["added"]],
            "notes": notes,
        }
        print(json.dumps(summary, indent=2))
        return summary

    # mode == "enrich"
    backlog = load_backlog(repo_root, create_if_missing=True, today_iso=today_iso)
    requested_ids = wf_args.get("idea_ids")
    limit = int(wf_args.get("limit", 10))
    if requested_ids:
        target_set = set(requested_ids)
        targets = [i for i in backlog["ideas"] if i["id"] in target_set]
    else:
        targets = [i for i in backlog["ideas"] if i["status"] in {"inbox", "incubating"}][:limit]

    if not targets:
        summary = {"mode": "enrich", "dry_run": dry_run, "enriched_count": 0, "results": []}
        print(json.dumps(summary, indent=2))
        return summary

    phase_fn("Stage 2: Parallel Read-Only Idea Enrichment & Scoring")

    def _launch_enrich(item: dict[str, Any]) -> Any:
        kwargs: dict[str, Any] = {
            "schema": IDEA_ENRICH_RESULT_SCHEMA,
            "role": f"Idea Enricher ({item['id']})",
            "type_name": scout_type,
            "workspace": "inherit",
        }
        if model:
            kwargs["model"] = model
        return agent_fn(_build_enrich_prompt(item, signals), **kwargs)

    if len(targets) == 1:
        raw_enrich = [await _launch_enrich(targets[0])]
    else:
        raw_enrich = await parallel_fn(targets, _launch_enrich)

    phase_fn("Stage 3: Deterministic Rubric Scoring & Invariant 1 Gate")
    enrich_outcomes: list[dict[str, Any]] = []
    for item, res in zip(targets, raw_enrich):
        validate_against_schema(res, IDEA_ENRICH_RESULT_SCHEMA, f"enrich[{item['id']}]")
        if res["idea_id"] != item["id"]:
            raise SchemaValidationError(f"Mismatched idea_id {res['idea_id']!r}; expected {item['id']!r}")

        valid_rel = [r for r in res["related_articles"] if (repo_root / r).is_file()]
        score = compute_idea_score(res["scores"])
        oss_status = res["oss_compliance_status"]
        requires_oss = bool(res["requires_oss_mandate"])

        updates: dict[str, Any] = {
            "thesis": res["thesis"],
            "angle": res["angle"],
            "outline_points": res["outline_points"],
            "related_articles": valid_rel,
            "requires_oss_mandate": requires_oss,
            "oss_compliance_status": oss_status,
            "garden_pillars": res["garden_pillars"],
            "scores": res["scores"],
            "effort": res["effort"],
        }

        if oss_status == "blocked_proprietary":
            updates["status"] = "rejected"
            updates["disposition_reason"] = (
                res.get("disposition_note")
                or "Rejected during enrichment: relies on proprietary/open-core system (Invariant 1)."
            )
        elif score >= 7.5 and (not requires_oss or oss_status == "verified"):
            updates["status"] = "ready"
        else:
            updates["status"] = "incubating"

        upd_res = update_idea(repo_root, item["id"], updates, today_iso=today_iso, dry_run=dry_run)
        enrich_outcomes.append(
            {
                "idea_id": item["id"],
                "new_status": updates["status"],
                "priority_score": score,
                "demoted_ids": upd_res["demoted_ids"],
            }
        )

    if not dry_run and (repo_root / "ideas").is_dir():
        errs = verify_backlog_integrity(repo_root)
        if errs:
            raise SchemaValidationError(f"Check 10 backlog verification failed after enrich: {errs}")

    summary = {
        "mode": "enrich",
        "dry_run": dry_run,
        "enriched_count": len(enrich_outcomes),
        "results": enrich_outcomes,
    }
    print(json.dumps(summary, indent=2))
    return summary


def _run_self_test() -> None:
    """Exercise internal-only scout, dedup, enrich, Invariant 1 rejection, and Phase 7D guardrail."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        (root / "articles" / "testing").mkdir(parents=True, exist_ok=True)
        (root / "reviews" / "testing").mkdir(parents=True, exist_ok=True)
        (root / "archive" / "cloud-native").mkdir(parents=True, exist_ok=True)
        (root / ".agent" / "skills" / "curate_ideas").mkdir(parents=True, exist_ok=True)

        (root / "README.md").write_text("# ThoughtsInWords\n", encoding="utf-8")
        (root / "articles" / "README.md").write_text(
            "# Index\n\n## Cross-Cutting Reading Trails\n\n* **Trail 1:** Example\n",
            encoding="utf-8",
        )
        (root / "reviews" / "README.md").write_text("# Reviews\n", encoding="utf-8")
        (root / "archive" / "README.md").write_text("# Archive\n", encoding="utf-8")
        (root / ".agent" / "skills" / "curate_ideas" / "SKILL.md").write_text("# Curate Ideas\n", encoding="utf-8")

        (root / "articles" / "testing" / "existing-test-guide.md").write_text(
            "# Existing Test Guide\n\n**Date:** November 10, 2026\n", encoding="utf-8"
        )
        (root / "reviews" / "testing" / "existing-test-guide-review.md").write_text(
            "# Review\n\n| `A-02` | Technical Architect | Low | Add mutation testing guide | Deferred | Pending |\n",
            encoding="utf-8",
        )
        (root / "archive" / "cloud-native" / "old-proprietary.md").write_text(
            "# Old Proprietary\n\n**Date:** July 20, 2026\n", encoding="utf-8"
        )

        # 1. Phase 7D external web scout guardrail must fail fast
        try:
            asyncio.run(
                run_pipeline(
                    {
                        "WORKSPACES": (str(root),),
                        "args": {"mode": "scout", "include_web_scout": True},
                        "log": lambda _m: None,
                        "phase": lambda _p: None,
                        "agent": lambda *_a, **_kw: None,
                        "parallel": lambda *_a, **_kw: None,
                    }
                )
            )
            raise AssertionError("Expected ValueError when include_web_scout=True in Phase 7B")
        except ValueError:
            pass

        # 2. Internal-only mode="scout" with 2 parallel read-only mock scouts + dedup filtering
        async def _mock_scout_agent(prompt: str, schema: dict[str, Any] | None = None, role: str = "", **_kw: Any) -> dict[str, Any]:
            assert schema == IDEA_SCOUT_RESULT_SCHEMA
            if "Garden Gap Analyst" in role:
                return {
                    "scout": "Garden Gap Analyst",
                    "candidates": [
                        {
                            "title": "Existing Test Guide",  # Collides with active article -> skipped
                            "proposed_slug": "existing-test-guide",
                            "proposed_category": "testing",
                            "thesis": "Duplicate candidate that should be deduplicated away cleanly.",
                            "angle": "Duplicate test.",
                            "origin": "garden_gap",
                            "source_urls": [],
                            "outline_points": ["Point 1", "Point 2"],
                            "related_articles": ["articles/testing/existing-test-guide.md"],
                            "requires_oss_mandate": True,
                            "oss_compliance_status": "verified",
                            "garden_pillars": ["gaps-and-craft"],
                            "effort": "standard-essay",
                        },
                        {
                            "title": "Mutation Testing with Open-Source Runners",
                            "proposed_slug": "mutation-testing-open-source-runners",
                            "proposed_category": "testing",
                            "thesis": "Mutation testing exposes weak assertions that line coverage metrics miss.",
                            "angle": "Deepens the thin testing category using pure OSS tools.",
                            "origin": "garden_gap",
                            "source_urls": [],
                            "outline_points": ["Coverage illusions", "Mutant generation trade-offs"],
                            "related_articles": ["articles/testing/existing-test-guide.md"],
                            "requires_oss_mandate": True,
                            "oss_compliance_status": "verified",
                            "garden_pillars": ["gaps-and-craft", "digital-sovereignty-oss"],
                            "effort": "standard-essay",
                        },
                    ],
                    "notes": ["Found thin testing category"],
                }
            return {
                "scout": "Audit & Archive Miner",
                "candidates": [
                    {
                        "title": "Proprietary SaaS Test Cloud Comparison",
                        "proposed_slug": "proprietary-saas-test-cloud",
                        "proposed_category": "testing",
                        "thesis": "Evaluates a commercial-only SaaS test runner for enterprise CI.",
                        "angle": "Should be blocked by Invariant 1 during enrichment.",
                        "origin": "review_followup",
                        "source_urls": [],
                        "outline_points": ["Vendor pricing", "Hosted agents"],
                        "related_articles": ["articles/testing/existing-test-guide.md"],
                        "requires_oss_mandate": True,
                        "oss_compliance_status": "needs_check",
                        "garden_pillars": ["gaps-and-craft"],
                        "effort": "quick-seedling",
                    }
                ],
                "notes": ["Mined review deferred items"],
            }

        async def _mock_parallel(items_list: list[Any], fn: Callable[[Any], Any]) -> list[Any]:
            return await asyncio.gather(*(fn(it) for it in items_list))

        scout_res = asyncio.run(
            run_pipeline(
                {
                    "WORKSPACES": (str(root),),
                    "args": {"mode": "scout", "today": "2026-12-05"},
                    "log": lambda _m: None,
                    "phase": lambda _p: None,
                    "agent": _mock_scout_agent,
                    "parallel": _mock_parallel,
                }
            )
        )
        assert scout_res["added_count"] == 2
        assert scout_res["skipped_count"] == 1
        assert verify_backlog_integrity(root) == []

        # 3. mode="enrich": promotes pure-OSS idea to ready & rejects blocked_proprietary idea
        async def _mock_enrich_agent(prompt: str, schema: dict[str, Any] | None = None, role: str = "", **_kw: Any) -> dict[str, Any]:
            assert schema == IDEA_ENRICH_RESULT_SCHEMA
            m = re.search(r'"id":\s*"(IDEA-\d+)"', prompt)
            assert m
            iid = m.group(1)
            if iid == "IDEA-001":
                return {
                    "idea_id": "IDEA-001",
                    "thesis": "Mutation testing exposes weak assertions that line coverage metrics routinely miss in CI.",
                    "angle": "Strengthens the testing category with pure OSS mutation engines.",
                    "outline_points": ["Why 90% coverage hides bugs", "Pure OSS mutation testing loops"],
                    "related_articles": ["articles/testing/existing-test-guide.md"],
                    "requires_oss_mandate": True,
                    "oss_compliance_status": "verified",
                    "garden_pillars": ["gaps-and-craft", "digital-sovereignty-oss"],
                    "scores": {k: 8.5 for k in IDEA_SCORE_WEIGHTS},
                    "effort": "standard-essay",
                }
            return {
                "idea_id": iid,
                "thesis": "Evaluates a commercial-only SaaS test runner for enterprise CI.",
                "angle": "Commercial-only platform without self-hostable OSS equivalent.",
                "outline_points": ["SaaS pricing", "Vendor lock-in"],
                "related_articles": ["articles/testing/existing-test-guide.md"],
                "requires_oss_mandate": True,
                "oss_compliance_status": "blocked_proprietary",
                "garden_pillars": ["gaps-and-craft"],
                "scores": {k: 4.0 for k in IDEA_SCORE_WEIGHTS},
                "effort": "quick-seedling",
                "disposition_note": "Blocked by Invariant 1: proprietary SaaS only.",
            }

        enrich_res = asyncio.run(
            run_pipeline(
                {
                    "WORKSPACES": (str(root),),
                    "args": {"mode": "enrich", "today": "2026-12-05"},
                    "log": lambda _m: None,
                    "phase": lambda _p: None,
                    "agent": _mock_enrich_agent,
                    "parallel": _mock_parallel,
                }
            )
        )
        assert enrich_res["enriched_count"] == 2
        statuses = {r["idea_id"]: r["new_status"] for r in enrich_res["results"]}
        assert statuses == {"IDEA-001": "ready", "IDEA-002": "rejected"}
        assert verify_backlog_integrity(root) == []

        # 4. Regression check: mismatched idea_id in enrich must raise SchemaValidationError
        async def _mock_mismatch_enrich_agent(
            _prompt: str, schema: dict[str, Any] | None = None, **_kw: Any
        ) -> dict[str, Any]:
            assert schema == IDEA_ENRICH_RESULT_SCHEMA
            return {
                "idea_id": "IDEA-999",
                "thesis": "Mismatched idea_id regression check for SchemaValidationError import.",
                "angle": "Verifies SchemaValidationError is imported and raised cleanly.",
                "outline_points": ["Point 1", "Point 2"],
                "related_articles": ["articles/testing/existing-test-guide.md"],
                "requires_oss_mandate": True,
                "oss_compliance_status": "verified",
                "garden_pillars": ["gaps-and-craft"],
                "scores": {k: 8.0 for k in IDEA_SCORE_WEIGHTS},
                "effort": "standard-essay",
            }

        try:
            asyncio.run(
                run_pipeline(
                    {
                        "WORKSPACES": (str(root),),
                        "args": {
                            "mode": "enrich",
                            "idea_ids": ["IDEA-001"],
                            "dry_run": True,
                            "today": "2026-12-05",
                        },
                        "log": lambda _m: None,
                        "phase": lambda _p: None,
                        "agent": _mock_mismatch_enrich_agent,
                        "parallel": _mock_parallel,
                    }
                )
            )
            raise AssertionError("Expected SchemaValidationError on mismatched idea_id")
        except SchemaValidationError:
            pass

    print(
        "✅ run_curation_workflow.py self-test passed "
        "(internal-only parallel scout, dedup filtering, enrich scoring, Invariant 1 rejection, SchemaValidationError regression & Phase 7D guard verified)."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Internal-only hybrid idea curation workflow runner.")
    parser.add_argument("--self-test", action="store_true", help="Run offline mock curation pipeline self-test.")
    cli_args = parser.parse_args()
    if cli_args.self_test:
        _run_self_test()
    else:
        parser.print_help()
