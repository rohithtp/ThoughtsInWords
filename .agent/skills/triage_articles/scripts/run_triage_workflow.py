#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Pure Hybrid read-only parallel semantic triage orchestrator for `triage_articles` (Option T3).

Runs inside Antigravity `run_workflow` over only the flagged shortlist (`detected` or
explicitly specified `triage_ids`), spawning two read-only parallel analysts:
  1. Sovereignty & Invariant Auditor (owns `invariant1_oss_severity`, `structural_metadata_severity`)
  2. Overlap, Depth & Rewrite Analyst (owns `overlap_redundancy`, `depth_durability_gap`, `blast_radius_visibility`)

Merges domain-authoritative verdicts deterministically, computes `urgency_score` via
`compute_triage_score()`, commits state via `manage_triage.py`, and verifies Check 11.
Never edits, archives, or deletes any active article in `articles/`.

Invoke via `run_workflow`:
  run_workflow(
      Script=(
          "import runpy\\n"
          "mod = runpy.run_path('.agent/skills/triage_articles/scripts/run_triage_workflow.py', init_globals=globals())\\n"
          "await mod['run_pipeline'](globals())\\n"
      ),
      Args={"only_status": "detected"},
      Description="Run read-only parallel semantic triage on flagged article shortlist",
  )

Self-test locally without LLM calls:
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/triage_articles/scripts/run_triage_workflow.py --self-test
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Any, Callable

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
TRIAGE_SCRIPTS_DIR = Path(__file__).resolve().parent
REVIEW_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "review_article" / "scripts"

for _dir in (TRIAGE_SCRIPTS_DIR, REVIEW_SCRIPTS_DIR):
    if str(_dir) not in sys.path:
        sys.path.insert(0, str(_dir))

from manage_triage import (  # noqa: E402
    apply_verdicts,
    load_queue,
    scan_articles,
    verify_triage_integrity,
)
from schemas import (  # noqa: E402
    TRIAGE_ANALYSIS_RESULT_SCHEMA,
    ensure_dependencies,
    validate_against_schema,
)

DISPOSITION_PRECEDENCE: dict[str, int] = {
    "supersede": 5,
    "archive": 4,
    "consolidate": 3,
    "rewrite": 2,
    "metadata_hygiene": 1,
    "exempt": 0,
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


def _build_analyst_prompts(shortlist: list[dict[str, Any]]) -> list[tuple[str, str]]:
    compact_items = [
        {
            "triage_id": it["id"],
            "article_path": it["article_path"],
            "title": it["title"],
            "category": it["category"],
            "word_count": it["word_count"],
            "inbound_links": it["inbound_links"],
            "static_signals": it["static_signals"],
            "overlap_targets": it["overlap_targets"],
        }
        for it in shortlist
    ]

    read_only_guard = (
        "CRITICAL READ-ONLY CONSTRAINT: You are a read-only semantic triage analyst.\n"
        "- NEVER call write_file, edit_file, or any mutating run_command.\n"
        "- Read `.agent/rules/AGENTS.md` (Invariants 1-5), `.agent/skills/triage_articles/references/triage-rubric.md`, "
        "and EVERY target article file listed in the shortlist below.\n"
        "- Emit one verdict object per shortlist item in `verdicts[]`, keeping `triage_id` and `article_path` exact.\n"
        "- Return structured JSON strictly via `finish` matching TRIAGE_ANALYSIS_RESULT_SCHEMA."
    )

    sov_prompt = (
        "You are the Sovereignty & Invariant Auditor for ThoughtsInWords.\n\n"
        f"{read_only_guard}\n\n"
        "Owned Rubric Parameters (score 0.0-10.0 carefully; also provide preliminary estimates for the other 3 keys):\n"
        "- `invariant1_oss_severity` (30%): 9-10 for proprietary/SaaS-bound guides (`supersede`/`archive`); "
        "6-8 for mixed OSS + paid/open-core listicles lacking Scope & Licensing Note; "
        "0-2 for pure-OSS articles, philosophy/travel/personal reflections with no software tooling, or valid lock-in critiques (`exempt`).\n"
        "- `structural_metadata_severity` (20%): LLM chat leaks, broken/missing H1, YAML frontmatter, missing/ISO `**Date:**`, missing `## Related Articles` / `## Changelog`.\n\n"
        "Distinguish true proprietary tool recommendations from valid critiques of vendor lock-in (`is_false_positive: true`, `disposition: 'exempt'`).\n"
        f"Shortlist to analyze ({len(compact_items)} items):\n{json.dumps(compact_items, indent=2)}\n"
    )

    depth_prompt = (
        "You are the Overlap, Depth & Rewrite Analyst for ThoughtsInWords.\n\n"
        f"{read_only_guard}\n\n"
        "Owned Rubric Parameters (score 0.0-10.0 carefully; also provide preliminary estimates for the other 2 keys):\n"
        "- `overlap_redundancy` (20%): Same-day or near-duplicate guides covering identical tools/patterns (`consolidate`) vs. distinct multi-part arcs.\n"
        "- `depth_durability_gap` (15%): Thin `<450w` technical stubs lacking trade-offs/citations or ephemeral year-stamped listicles (`rewrite`/`archive`) "
        "vs. intentional concise philosophy fables or reflective personal essays (`1.0-3.0`, candidate for `exempt` or `metadata_hygiene` if sound).\n"
        "- `blast_radius_visibility` (15%): Inbound links, Reading Trail presence, or category visibility amplifying defect impact.\n\n"
        f"Shortlist to analyze ({len(compact_items)} items):\n{json.dumps(compact_items, indent=2)}\n"
    )

    return [
        ("Sovereignty & Invariant Auditor", sov_prompt),
        ("Overlap, Depth & Rewrite Analyst", depth_prompt),
    ]


def merge_analyst_verdicts(
    shortlist: list[dict[str, Any]],
    sov_result: dict[str, Any],
    depth_result: dict[str, Any],
) -> list[dict[str, Any]]:
    """Deterministically combine domain-authoritative scores and dispositions from both analysts."""
    validate_against_schema(sov_result, TRIAGE_ANALYSIS_RESULT_SCHEMA, "sov_result")
    validate_against_schema(depth_result, TRIAGE_ANALYSIS_RESULT_SCHEMA, "depth_result")

    sov_by_id = {v["triage_id"]: v for v in sov_result["verdicts"]}
    depth_by_id = {v["triage_id"]: v for v in depth_result["verdicts"]}

    merged: list[dict[str, Any]] = []
    for item in shortlist:
        tid = item["id"]
        v_sov = sov_by_id.get(tid)
        v_depth = depth_by_id.get(tid)
        if not v_sov and not v_depth:
            raise ValueError(f"Missing semantic triage verdicts for {tid} from both analysts.")

        primary_sov = v_sov or v_depth
        primary_depth = v_depth or v_sov
        assert primary_sov is not None and primary_depth is not None

        merged_scores = {
            "invariant1_oss_severity": float(primary_sov["scores"]["invariant1_oss_severity"]),
            "structural_metadata_severity": float(primary_sov["scores"]["structural_metadata_severity"]),
            "overlap_redundancy": float(primary_depth["scores"]["overlap_redundancy"]),
            "depth_durability_gap": float(primary_depth["scores"]["depth_durability_gap"]),
            "blast_radius_visibility": float(primary_depth["scores"]["blast_radius_visibility"]),
        }

        disp_sov = primary_sov["disposition"]
        disp_depth = primary_depth["disposition"]
        fp_sov = bool(primary_sov.get("is_false_positive", False)) or disp_sov == "exempt"
        fp_depth = bool(primary_depth.get("is_false_positive", False)) or disp_depth == "exempt"

        has_severe_defect = (
            merged_scores["invariant1_oss_severity"] >= 5.0
            or merged_scores["structural_metadata_severity"] >= 5.0
            or merged_scores["overlap_redundancy"] >= 5.0
            or any(s in {"oss_title_hit", "paid_tier_mention", "llm_chat_leak", "broken_or_missing_h1", "yaml_frontmatter"} for s in item["static_signals"])
        )

        if (fp_sov and fp_depth) or ((fp_sov or fp_depth) and not has_severe_defect):
            chosen_disp = "exempt"
            is_fp = True
            winner = primary_sov if fp_sov else primary_depth
        else:
            is_fp = False
            if DISPOSITION_PRECEDENCE.get(disp_sov, 0) >= DISPOSITION_PRECEDENCE.get(disp_depth, 0):
                chosen_disp = disp_sov
                winner = primary_sov
            else:
                chosen_disp = disp_depth
                winner = primary_depth

        rep_slug = primary_sov.get("recommended_replacement_slug") or primary_depth.get("recommended_replacement_slug")
        overlap = sorted(
            set(item.get("overlap_targets") or [])
            | set(primary_sov.get("overlap_targets") or [])
            | set(primary_depth.get("overlap_targets") or [])
        )

        merged.append(
            {
                "triage_id": tid,
                "article_path": item["article_path"],
                "disposition": chosen_disp,
                "scores": merged_scores,
                "recommended_action": winner["recommended_action"],
                "disposition_reason": winner["disposition_reason"],
                "recommended_replacement_slug": rep_slug if chosen_disp in {"supersede", "consolidate"} else None,
                "overlap_targets": overlap,
                "is_false_positive": is_fp,
            }
        )

    return merged


async def run_pipeline(runtime_env: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute read-only parallel semantic triage on the flagged shortlist inside `run_workflow`."""
    ensure_dependencies()
    env: dict[str, Any] = runtime_env if runtime_env is not None else globals()
    repo_root = _resolve_repo_root(env)

    log_fn: Callable[..., Any] = _get_primitive("log", env, default=print)
    phase_fn: Callable[[str], Any] = _get_primitive("phase", env, default=lambda _name: None)
    agent_fn: Callable[..., Any] = _get_primitive("agent", env)
    parallel_fn: Callable[..., Any] = _get_primitive("parallel", env)
    wf_args: dict[str, Any] = _get_primitive("args", env, default={}) or {}

    dry_run = bool(wf_args.get("dry_run", False))
    run_scan = bool(wf_args.get("run_scan", True))
    only_status = str(wf_args.get("only_status", "detected"))
    requested_ids = wf_args.get("triage_ids")
    limit = int(wf_args.get("limit", 20))
    analyst_type = str(wf_args.get("analyst_type") or "research")
    model = wf_args.get("model")
    today_iso = str(wf_args.get("today") or date.today().isoformat())

    # ------------------------------------------------------------------
    # Stage 1: Deterministic Static Pre-Scan & Shortlist Selection
    # ------------------------------------------------------------------
    phase_fn("Stage 1: Static Pre-Scan & Flagged Shortlist Selection")
    if run_scan and not dry_run:
        scan_articles(repo_root, today_iso=today_iso, dry_run=False)

    queue = load_queue(repo_root, create_if_missing=True, today_iso=today_iso)
    if requested_ids:
        id_set = set(requested_ids)
        shortlist = [it for it in queue["items"] if it["id"] in id_set]
    else:
        shortlist = [it for it in queue["items"] if it["status"] == only_status][:limit]

    if not shortlist:
        summary = {
            "dry_run": dry_run,
            "analyzed_count": 0,
            "updated_ids": [],
            "notes": ["No flagged shortlist items matched selection criteria."],
        }
        log_fn("Shortlist is empty; skipping semantic analyst invocation.")
        print(json.dumps(summary, indent=2))
        return summary

    log_fn(f"Selected {len(shortlist)} flagged item(s) for parallel read-only semantic triage.")

    # ------------------------------------------------------------------
    # Stage 2: Parallel Read-Only Semantic Analysts
    # ------------------------------------------------------------------
    phase_fn("Stage 2: Parallel Read-Only Semantic Analysis")
    analyst_jobs = _build_analyst_prompts(shortlist)

    def _launch_analyst(job: tuple[str, str]) -> Any:
        role_name, prompt = job
        kwargs: dict[str, Any] = {
            "schema": TRIAGE_ANALYSIS_RESULT_SCHEMA,
            "role": role_name,
            "type_name": analyst_type,
            "workspace": "inherit",
        }
        if model:
            kwargs["model"] = model
        return agent_fn(prompt, **kwargs)

    analyst_results = await parallel_fn(analyst_jobs, _launch_analyst)
    sov_result, depth_result = analyst_results[0], analyst_results[1]

    # ------------------------------------------------------------------
    # Stage 3: Deterministic Verdict Merge, Scoring & Check 11 Commit
    # ------------------------------------------------------------------
    phase_fn("Stage 3: Deterministic Verdict Merge & Ledger Update")
    merged_verdicts = merge_analyst_verdicts(shortlist, sov_result, depth_result)
    commit_res = apply_verdicts(repo_root, merged_verdicts, today_iso=today_iso, dry_run=dry_run)

    if not dry_run and (repo_root / "triage").is_dir():
        errs = verify_triage_integrity(repo_root)
        if errs:
            raise RuntimeError(f"Check 11 verification failed after triage commit: {errs}")

    summary = {
        "dry_run": dry_run,
        "analyzed_count": len(merged_verdicts),
        "updated_count": commit_res["updated_count"],
        "updated_ids": commit_res["updated_ids"],
        "verdicts": [
            {
                "triage_id": v["triage_id"],
                "article_path": v["article_path"],
                "disposition": v["disposition"],
                "is_false_positive": v["is_false_positive"],
            }
            for v in merged_verdicts
        ],
        "notes": list(sov_result.get("notes", [])) + list(depth_result.get("notes", [])),
    }
    print(json.dumps(summary, indent=2))
    return summary


def _run_self_test() -> None:
    """Exercise parallel read-only semantic triage, domain merge, exemption lock & empty shortlist."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        for rel_dir in (
            "articles/ai",
            "articles/philosophy",
            "reviews",
            "archive",
            "ideas",
            "plan",
            ".agent/skills/triage_articles",
        ):
            (root / rel_dir).mkdir(parents=True, exist_ok=True)

        (root / "README.md").write_text("# ThoughtsInWords\n", encoding="utf-8")
        (root / "articles" / "README.md").write_text("# Articles\n", encoding="utf-8")
        (root / "ideas" / "README.md").write_text("# Ideas\n", encoding="utf-8")
        (root / "reviews" / "README.md").write_text("# Reviews\n", encoding="utf-8")
        (root / "archive" / "README.md").write_text("# Archive\n", encoding="utf-8")
        (root / "plan" / "06-article-lifecycle-triage-and-supersession-plan.md").write_text("# Plan 06\n", encoding="utf-8")
        (root / ".agent" / "skills" / "triage_articles" / "SKILL.md").write_text("# Triage Articles\n", encoding="utf-8")

        (root / "articles" / "ai" / "proprietary-stitch-guide.md").write_text(
            "# Using Google Stitch\n\nStep-by-step proprietary Google Stitch workflow.\n",
            encoding="utf-8",
        )
        (root / "articles" / "philosophy" / "short-intentional-fable.md").write_text(
            "# The Short Fable\n\n**Date:** October 10, 2026\n\nA short intentional fable about simplicity.\n",
            encoding="utf-8",
        )

        # Pre-scan to seed detected items
        scan_res = scan_articles(root, today_iso="2026-12-06")
        assert len(scan_res["new_detected_ids"]) == 2

        calls: list[str] = []

        async def _mock_analyst(prompt: str, schema: dict[str, Any] | None = None, role: str = "", **_kw: Any) -> dict[str, Any]:
            assert schema == TRIAGE_ANALYSIS_RESULT_SCHEMA
            calls.append(role)
            if "Sovereignty" in role:
                return {
                    "analyst": "Sovereignty & Invariant Auditor",
                    "verdicts": [
                        {
                            "triage_id": "TRIAGE-001",
                            "article_path": "articles/ai/proprietary-stitch-guide.md",
                            "disposition": "supersede",
                            "scores": {
                                "invariant1_oss_severity": 9.5,
                                "structural_metadata_severity": 8.0,
                                "overlap_redundancy": 1.0,
                                "depth_durability_gap": 1.0,
                                "blast_radius_visibility": 1.0,
                            },
                            "recommended_action": "Supersede with pure OSS design workflow.",
                            "disposition_reason": "Strictly bound to proprietary Google Stitch (Invariant 1).",
                            "recommended_replacement_slug": "open-source-design-workflow",
                            "is_false_positive": False,
                        },
                        {
                            "triage_id": "TRIAGE-002",
                            "article_path": "articles/philosophy/short-intentional-fable.md",
                            "disposition": "exempt",
                            "scores": {
                                "invariant1_oss_severity": 0.0,
                                "structural_metadata_severity": 1.0,
                                "overlap_redundancy": 0.0,
                                "depth_durability_gap": 0.0,
                                "blast_radius_visibility": 0.0,
                            },
                            "recommended_action": "Exempt intentional philosophical fable.",
                            "disposition_reason": "Pure philosophy essay with zero software tooling claims.",
                            "is_false_positive": True,
                        },
                    ],
                    "notes": ["Audited Invariant 1 compliance."],
                }
            return {
                "analyst": "Overlap, Depth & Rewrite Analyst",
                "verdicts": [
                    {
                        "triage_id": "TRIAGE-001",
                        "article_path": "articles/ai/proprietary-stitch-guide.md",
                        "disposition": "rewrite",
                        "scores": {
                            "invariant1_oss_severity": 5.0,
                            "structural_metadata_severity": 5.0,
                            "overlap_redundancy": 2.0,
                            "depth_durability_gap": 8.0,
                            "blast_radius_visibility": 6.0,
                        },
                        "recommended_action": "Short stub lacking architecture depth.",
                        "disposition_reason": "Short proprietary stub.",
                        "is_false_positive": False,
                    },
                    {
                        "triage_id": "TRIAGE-002",
                        "article_path": "articles/philosophy/short-intentional-fable.md",
                        "disposition": "exempt",
                        "scores": {
                            "invariant1_oss_severity": 0.0,
                            "structural_metadata_severity": 0.0,
                            "overlap_redundancy": 0.0,
                            "depth_durability_gap": 1.5,
                            "blast_radius_visibility": 3.0,
                        },
                        "recommended_action": "Preserve intentional concise fable.",
                        "disposition_reason": "Intentional short fable format.",
                        "is_false_positive": True,
                    },
                ],
                "notes": ["Evaluated depth and overlap."],
            }

        async def _mock_parallel(items_list: list[Any], fn: Callable[[Any], Any]) -> list[Any]:
            return await asyncio.gather(*(fn(it) for it in items_list))

        res = asyncio.run(
            run_pipeline(
                {
                    "WORKSPACES": (str(root),),
                    "args": {"only_status": "detected", "run_scan": False, "today": "2026-12-06"},
                    "log": lambda _m: None,
                    "phase": lambda _p: None,
                    "agent": _mock_analyst,
                    "parallel": _mock_parallel,
                }
            )
        )
        assert res["analyzed_count"] == 2
        assert len(calls) == 2
        q = load_queue(root)
        by_id = {it["id"]: it for it in q["items"]}
        assert by_id["TRIAGE-001"]["disposition"] == "supersede"
        assert by_id["TRIAGE-001"]["status"] == "queued"
        # Domain-authoritative merge check: 9.5*0.3 + 8.0*0.2 + 2.0*0.2 + 8.0*0.15 + 6.0*0.15 = 2.85 + 1.6 + 0.4 + 1.2 + 0.9 = 6.95 -> 7.0
        assert by_id["TRIAGE-001"]["urgency_score"] == 7.0, f"Got {by_id['TRIAGE-001']['urgency_score']}"
        assert by_id["TRIAGE-002"]["disposition"] == "exempt"
        assert by_id["TRIAGE-002"]["status"] == "exempt"
        assert verify_triage_integrity(root) == []

        # Empty shortlist fast-path must make 0 analyst calls
        calls.clear()
        empty_res = asyncio.run(
            run_pipeline(
                {
                    "WORKSPACES": (str(root),),
                    "args": {"only_status": "detected", "run_scan": False, "today": "2026-12-06"},
                    "log": lambda _m: None,
                    "phase": lambda _p: None,
                    "agent": _mock_analyst,
                    "parallel": _mock_parallel,
                }
            )
        )
        assert empty_res["analyzed_count"] == 0
        assert calls == []

    print(
        "✅ run_triage_workflow.py self-test passed "
        "(parallel read-only analysts, domain-authoritative score merge, supersede queuing, exempt lock & empty fast-path verified)."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Read-only hybrid semantic triage workflow runner.")
    parser.add_argument("--self-test", action="store_true", help="Run offline mock semantic triage self-test.")
    cli_args = parser.parse_args()
    if cli_args.self_test:
        _run_self_test()
    else:
        parser.print_help()
