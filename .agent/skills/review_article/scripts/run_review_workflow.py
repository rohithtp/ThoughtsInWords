#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Stateful multi-turn review_article orchestration module for Antigravity `run_workflow` (Option B4 + A4).

Invoke via `run_workflow`:
  run_workflow(
      Script=(
          "import runpy\\n"
          "mod = runpy.run_path('.agent/skills/review_article/scripts/run_review_workflow.py', init_globals=globals())\\n"
          "await mod['run_pipeline'](globals())\\n"
      ),
      Args={"article_path": "articles/<category>/<slug>.md"},
      Description="Run 5-stage schema-validated multi-persona article review",
  )

Self-test locally without LLM calls (via uv/pip runner):
  bash .agent/skills/organize_readme/scripts/run_python.sh .agent/skills/review_article/scripts/run_review_workflow.py --self-test
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPTS_DIR = Path(__file__).resolve().parent
RECONCILER_SCRIPT = (
    DEFAULT_REPO_ROOT / ".agent" / "skills" / "organize_readme" / "scripts" / "reconcile_indexes.py"
)
TRIAGE_SCRIPTS_DIR = DEFAULT_REPO_ROOT / ".agent" / "skills" / "triage_articles" / "scripts"
MANAGE_TRIAGE_SCRIPT = TRIAGE_SCRIPTS_DIR / "manage_triage.py"

for _extra_dir in (SCRIPTS_DIR, TRIAGE_SCRIPTS_DIR):
    if str(_extra_dir) not in sys.path:
        sys.path.insert(0, str(_extra_dir))

from schemas import (  # noqa: E402
    AFTER_SCORECARD_SCHEMA,
    ARCHETYPE_PROFILES,
    BEFORE_SCORECARD_SCHEMA,
    FABLE_BRIEF_SCHEMA,
    INDEX_HANDOFF_SCHEMA,
    REMEDIATION_RESULT_SCHEMA,
    RUBRIC_VERSION,
    SUBTRACTOR_AUDIT_SCHEMA,
    V2_PARAMETER_NAMES,
    V2_ROLE_SPECS,
    VISUAL_ASSET_RESULT_SCHEMA,
    VISUAL_BRIEF_SCHEMA,
    SchemaValidationError,
    atomic_write_text,
    build_python_cmd,
    compute_scorecard,
    count_words,
    ensure_dependencies,
    get_uv_env,
    render_review_report,
    render_review_report_v2,
    run_preflight_gate,
    safe_repo_path,
    validate_against_schema,
    verify_article_mutation,
    verify_image_asset,
)

MAX_REPAIR_RETRIES = 1

_ROLE_SPECIFIC_GUIDANCE: dict[str, str] = {
    "Reader Mode": (
        "Evaluate executive clarity, narrative flow, genre-fit visual aids, and actionable takeaways. "
        "By default across all archetypes (each overridable to `False`), Reader Mode enables three enhancements: "
        "(1) an essence-capturing Mermaid chart (`mermaid_essence=True`, benchmarked on "
        "`articles/devops/open-source-autonomous-kubernetes-remediation.md`, distilling the core architecture, workflow, "
        "or mental model while staying Liquid-safe and pure-OSS when Invariant 1 applies); "
        "(2) an editorial content illustration (`generate_image=True`) where you populate `visual_brief` matching "
        "VISUAL_BRIEF_SCHEMA for Stage 2.5 while staying strictly read-only; and "
        "(3) a 3-part Fable/Allegory + decoding bridge section (`include_fable=True`, benchmarked on "
        "`articles/philosophy/vendor-lock-in-fable.md`) where you populate `fable_brief` matching FABLE_BRIEF_SCHEMA "
        "while staying strictly read-only. If an enhancement is explicitly disabled (`False`), do NOT force it. "
        "Do NOT audit Invariant 1 licensing or mechanical Stage 0 metadata."
    ),
    "Subject Expert": (
        "Audit factual/domain accuracy, non-obvious edge cases, primary citations, and currency. "
        "Do NOT file Invariant 1 / Scope & Licensing Note findings when OSS Licensing Auditor is active, "
        "and do NOT duplicate Stage 0 mechanical lint."
    ),
    "Technical Architect & Security": (
        "Audit architectural NFRs, explicit 'When NOT to Use' boundaries, threat/security boundaries, "
        "binary-vs-state rollback asymmetry, blast radius, and day-2 operational realism. "
        "Stay out of mechanical metadata lint and link-graph counts."
    ),
    "OSS Licensing Auditor": (
        "You are the SINGLE AUTHORITATIVE OWNER of Invariant 1 (Pure Open-Source Systems Mandate). "
        "Verify OSI-approved licenses & exact SPDX IDs, reject proprietary/SaaS/open-core/BSL/SSPL/ELv2 tools, "
        "audit data portability/exit costs, and enforce the verbatim Scope & Licensing Note only when software/systems are covered. "
        "Set invariant1_violation: true on any recommendation fixing non-OSS tools or missing Scope & Licensing Note."
    ),
    "Garden Cartographer": (
        "Evaluate Digital Garden interconnectivity (2–3 valid relative .md links per AGENTS.md Invariant 3 + inline bridges), "
        "articles/trails.json Arc/Trail placement & ARC_NAV continuity, and corpus canon coherence. "
        "Emit optional read-only review_followups for ideas/, triage/, or trails (never mutate ledgers directly)."
    ),
    "Human-Systems Reviewer": (
        "Evaluate Pillar 1 emotional signal fidelity (treating emotion as valid signal rather than noise), "
        "Pillar 4 structural constraints (caregiving, shift work, cash/institutional limits), "
        "and honest non-clinical/non-legal/non-financial boundary disclaimers."
    ),
    "Devil's Advocate": (
        "Stress-test the central thesis with the strongest steelmanned counter-argument, "
        "enforce the Engineer's Philosophy anti-oversimplification check, and expose hidden assumptions, "
        "survivorship bias, and concrete falsifiability conditions. Populate philosophy_alignment_notes."
    ),
    "Evidence & Freshness Verifier": (
        "Audit claim-to-source grounding, require explicit 'As of Month Year' framing for volatile facts, "
        "and declare freshness_horizon ('6 months' | '12 months' | 'evergreen')."
    ),
}


def _resolve_mermaid_essence_enabled(archetype: str, mermaid_essence: bool | None) -> bool:
    """Resolve whether Reader Mode should actively recommend an essence-capturing Mermaid chart."""
    if mermaid_essence is not None:
        return bool(mermaid_essence)
    return True


def _build_role_standing(
    role_name: str,
    article_rel_path: str,
    preflight: dict[str, Any],
    enable_web_verification: bool,
    *,
    generate_image: bool = True,
    include_fable: bool = True,
    mermaid_essence: bool | None = True,
    image_style: str = "",
) -> str:
    """Build a single-owner read-only standing prompt for a Rubric v2.0 Stage 1 role."""
    spec = V2_ROLE_SPECS[role_name]
    archetype = preflight["archetype"]
    mermaid_policy = ARCHETYPE_PROFILES[archetype]["mermaid_policy"]
    category = preflight["category"]
    slug = preflight["slug"]
    param_lines = "\n".join(
        f"- param_id {pid}: {V2_PARAMETER_NAMES[pid]}" for pid in spec["param_ids"]
    )
    extra_note = ""
    if role_name == "Reader Mode":
        essence_on = _resolve_mermaid_essence_enabled(archetype, mermaid_essence)
        if essence_on:
            extra_note += (
                "\nMermaid Essence Standard (Param 3 — ACTIVE): Verify the article contains at least one concise, "
                "essence-capturing Mermaid chart distilling the core architecture, flow, or mental model "
                "(reference benchmark: `articles/devops/open-source-autonomous-kubernetes-remediation.md`, where a crisp "
                "flowchart frames the end-to-end pure-OSS loop). If absent or overly cluttered, emit an `R-` recommendation "
                "to add or sharpen one (pure-OSS labels only when Invariant 1 applies, zero unguarded Liquid delimiters)."
            )
        else:
            extra_note += (
                "\nMermaid Essence Standard (Param 3 — DISABLED / OPTED OUT): Do NOT force Mermaid diagrams or rigid checklists "
                "onto this essay."
            )
        if generate_image:
            target_img = f"assets/images/{category}/{slug}.png"
            style_hint = image_style or (
                "calm editorial technical illustration, clean isometric/layered composition, crisp contrast, subtle teal/slate/amber palette, minimal or no embedded text"
                if archetype != "reflective-philosophical"
                else "calm minimalist editorial illustration, warm muted palette, evocative visual metaphor, no embedded text"
            )
            oss_visual_rule = (
                " Exclude ALL proprietary vendor logos, SaaS trademarks, and closed-source brand marks."
                if preflight["requires_oss_mandate"]
                else ""
            )
            extra_note += (
                f"\nContent Image Generation (default enabled, `generate_image=True`): Populate `visual_brief` "
                f"(matching VISUAL_BRIEF_SCHEMA) inside your Stage 1 BEFORE_SCORECARD_SCHEMA payload:\n"
                f"  - `target_image_path`: `{target_img}`\n"
                f"  - `visual_style`: `{style_hint}`\n"
                f"  - `image_prompt`: concrete, content-grounded editorial visual capturing the article's essence "
                f"(avoid garbled embedded text).{oss_visual_rule}\n"
                f"  - `alt_text`, `caption`, `placement_section` (typically `## Summary` or after `## Key Points`), "
                f"and `essence_alignment`.\n"
                "  - Include an `R-` recommendation under `param_id: 3` to embed the generated illustration cleanly "
                "with accessible alt text and concise italic caption. Stay strictly read-only — Stage 2.5 generates the PNG."
            )
        if include_fable:
            oss_fable_rule = (
                " Exclude ALL proprietary vendor names, SaaS trademarks, and open-core product branding inside the fable and decoding bridge."
                if preflight["requires_oss_mandate"]
                else ""
            )
            extra_note += (
                "\nFable / Allegory Section (default enabled, `include_fable=True`): Populate `fable_brief` "
                "(matching FABLE_BRIEF_SCHEMA) inside your Stage 1 BEFORE_SCORECARD_SCHEMA payload, "
                "benchmarked on `articles/philosophy/vendor-lock-in-fable.md`:\n"
                "  1. `## The Fable` + evocative `### <fable_title>` short allegory capturing `core_tension` without dry jargon.\n"
                "  2. `### The Moral of the Story` (2–4 concise takeaways).\n"
                "  3. `### Decoding the Fable: ...` mapping table (`Fable Element | Real-World Equivalent | Mechanism / Failure Mode`) "
                "bridging into the core body, paired with an explicit `simplification_caveat` naming where the metaphor simplifies "
                f"production or human reality (*Engineer's Philosophy* guardrail).{oss_fable_rule}\n"
                "  - Emit an `R-` recommendation under `param_id: 2` or `param_id: 4` so Stage 3 applies or refines the fable section. "
                "Stay strictly read-only."
            )
    elif role_name == "Evidence & Freshness Verifier":
        if enable_web_verification:
            extra_note = (
                "\nWeb Verification Enabled (Phase 11D): Verify live URLs, DOIs, SPDX classifications, "
                "and volatile version/policy claims externally before scoring Param 30."
            )
        else:
            extra_note = (
                "\nOffline Mode Active: Do NOT exceed 9.0 on Param 30 unless primary specs exist locally "
                "(compute_scorecard caps unverified offline Param 30 at <= 9.0)."
            )
    prereq_extra = ""
    if role_name in {"OSS Licensing Auditor", "Technical Architect & Security"}:
        prereq_extra = "\n3. Governance rules: `.agent/rules/AGENTS.md`"
    elif role_name == "Garden Cartographer":
        prereq_extra = "\n3. Garden topology & index: `articles/README.md`, `articles/trails.json`, and `README.md`"
    elif role_name in {"Human-Systems Reviewer", "Devil's Advocate"}:
        prereq_extra = "\n3. Repository philosophy: `README.md`"

    return (
        f"You are the {role_name} (`{spec['slug']}`) for ThoughtsInWords (Rubric v2.0).\n"
        "CRITICAL READ-ONLY CONSTRAINT: You are an independent read-only auditor. "
        "Do NOT call write_file, edit_file, or any mutating run_command. "
        "Read the target article and references below, then submit your structured JSON strictly via `finish`.\n\n"
        f"Article Context: `{article_rel_path}` | Archetype: `{archetype}` | Mermaid Policy: `{mermaid_policy}` | "
        f"Requires Invariant 1 OSS Mandate: `{preflight['requires_oss_mandate']}` | "
        f"Stage 0 Compliance Gate: `{preflight['compliance_gate']}`\n\n"
        "Prerequisites to read before scoring:\n"
        f"1. Target article: `{article_rel_path}`\n"
        "2. Rubric v2.0: `.agent/skills/review_article/references/rubric-and-repo-alignment.md`"
        f"{prereq_extra}\n\n"
        "Owned Parameters (0.0–10.0, use 0.5 or 1.0 increments):\n"
        f"{param_lines}\n\n"
        f"Role Mandate:\n{_ROLE_SPECIFIC_GUIDANCE[role_name]}{extra_note}\n"
        f"Use recommendation IDs formatted strictly as `{spec['prefix']}-01`, `{spec['prefix']}-02`, etc. "
        "Do NOT duplicate Stage 0 mechanical lint findings."
    )


def _build_subtractor_standing(
    article_rel_path: str,
    archetype: str,
    *,
    has_opt_in_image: bool = False,
    has_opt_in_fable: bool = False,
    mermaid_essence_enabled: bool = True,
) -> str:
    """Build the read-only Stage 3.5 Voice, Concision & Anti-Bloat Editor standing prompt."""
    mermaid_policy = ARCHETYPE_PROFILES[archetype]["mermaid_policy"]
    extra_rules: list[str] = []
    next_num = 4
    if has_opt_in_image:
        extra_rules.append(
            f"{next_num}. Reader Mode content image (`generate_image=True`) is enabled — "
            "do NOT flag the embedded `assets/images/...` illustration itself as bloat; audit only caption concision and surrounding prose flow."
        )
        next_num += 1
    if has_opt_in_fable:
        extra_rules.append(
            f"{next_num}. Reader Mode fable section (`include_fable=True`) is enabled — "
            "do NOT flag `## The Fable`, `### The Moral of the Story`, or the decoding bridge table themselves as bloat or genre mismatch; "
            "audit only for redundant prose, preachy padding, or cliché transitions."
        )
        next_num += 1
    if mermaid_essence_enabled:
        extra_rules.append(
            f"{next_num}. Reader Mode Mermaid essence chart (`mermaid_essence=True`) is enabled — "
            "do NOT flag a concise essence-capturing Mermaid diagram itself as bloat or genre mismatch; "
            "audit only for clutter, redundancy, or duplicate diagrams."
        )
    opt_in_note = ("\n" + "\n".join(extra_rules)) if extra_rules else ""
    genre_rule = (
        "2. Protect the author's voice and genre fidelity while respecting default-enabled Reader Mode visuals/fable/Mermaid; flag only genuinely redundant diagrams, forced NFR checklists, or filler prose."
        if mermaid_essence_enabled
        else "2. Protect the author's voice and genre fidelity (flag forced Mermaid diagrams or NFR tables when Mermaid essence is disabled)."
    )
    return (
        "You are the Stage 3.5 Voice, Concision & Anti-Bloat Editor ('The Subtractor', `editorial-craft-reviewer`) "
        "for ThoughtsInWords.\n"
        "CRITICAL READ-ONLY CONSTRAINT: Do NOT edit files. Inspect the before/after diff and target article on disk, "
        "then submit your JSON strictly via `finish` matching SUBTRACTOR_AUDIT_SCHEMA.\n\n"
        f"Target Article: `{article_rel_path}` | Archetype: `{archetype}` | Mermaid Policy: `{mermaid_policy}`\n"
        "Audit Checklist:\n"
        "1. Detect additive LLM boilerplate, 'checklist padding', or repeated examples across consecutive sections.\n"
        f"{genre_rule}\n"
        "3. Set `bloat_flag: true` and provide concise `V-01`, `V-02` trim_recommendations only when genuine bloat or genre mismatch occurred."
        f"{opt_in_note}"
    )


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


def _validate_article_path(raw_path: str, repo_root: Path) -> tuple[Path, str, str, str]:
    rel_path = raw_path.strip().removeprefix("./")
    m = re.match(r"^articles/([a-z0-9-]+)/([a-z0-9-]+)\.md$", rel_path)
    if not m:
        raise ValueError(
            f"article_path must match 'articles/<category>/<kebab-case>.md', got: {raw_path!r}"
        )
    abs_path = safe_repo_path(repo_root, rel_path)
    if not abs_path.is_file():
        raise FileNotFoundError(f"Target article does not exist on disk: {abs_path}")
    return abs_path, rel_path, m.group(1), m.group(2)


async def run_pipeline(runtime_env: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute the 5-stage stateful review pipeline inside a `run_workflow` or mock runtime."""
    ensure_dependencies()
    env: dict[str, Any] = runtime_env if runtime_env is not None else globals()
    repo_root = _resolve_repo_root(env)

    log_fn: Callable[..., Any] = _get_primitive("log", env, default=print)
    phase_fn: Callable[[str], Any] = _get_primitive("phase", env, default=lambda _name: None)
    agent_fn: Callable[..., Any] = _get_primitive("agent", env)
    parallel_fn: Callable[..., Any] = _get_primitive("parallel", env)
    wf_args: dict[str, Any] = _get_primitive("args", env, default={}) or {}

    raw_batch_paths = wf_args.get("article_paths")
    raw_single_path = wf_args.get("article_path", "")
    raw_triage_id = wf_args.get("triage_id")
    raw_triage_map = wf_args.get("triage_ids")
    triage_by_path: dict[str, str] = {}
    if isinstance(raw_triage_map, dict):
        triage_by_path = {str(k).strip().removeprefix("./"): str(v) for k, v in raw_triage_map.items()}

    if raw_triage_id and not raw_single_path and not raw_batch_paths:
        tq_file = repo_root / "triage" / "queue.json"
        if not tq_file.is_file():
            raise FileNotFoundError(f"Cannot resolve triage_id {raw_triage_id!r}: missing {tq_file}")
        tq_data = json.loads(tq_file.read_text(encoding="utf-8"))
        t_match = next((it for it in tq_data.get("items", []) if it.get("id") == raw_triage_id), None)
        if t_match is None:
            raise KeyError(f"Triage ID {raw_triage_id!r} not found in {tq_file}")
        raw_single_path = t_match["article_path"]

    is_batch_arg = bool(raw_batch_paths)
    if raw_batch_paths:
        target_paths = [str(p) for p in raw_batch_paths]
    elif raw_single_path:
        target_paths = [str(raw_single_path)]
        if raw_triage_id:
            triage_by_path[str(raw_single_path).strip().removeprefix("./")] = str(raw_triage_id)
    else:
        raise ValueError(
            "Missing required workflow arg 'article_path', 'article_paths', or 'triage_id' "
            "(e.g. 'articles/devops/example.md')."
        )

    dry_run = bool(wf_args.get("dry_run", False))
    rubric_version = str(wf_args.get("rubric_version") or RUBRIC_VERSION)
    if rubric_version not in {"1.0", "2.0"}:
        raise ValueError(f"Unsupported rubric_version {rubric_version!r}; expected '1.0' or '2.0'.")
    archetype_override = wf_args.get("archetype")
    if archetype_override is not None:
        archetype_override = str(archetype_override).strip() or None
    raw_roles_override = wf_args.get("roles")
    roles_override: list[str] | None = (
        [str(r).strip() for r in raw_roles_override]
        if isinstance(raw_roles_override, list)
        else None
    )
    enable_web_verification = bool(wf_args.get("enable_web_verification", False))
    skip_subtractor = bool(wf_args.get("skip_subtractor", False)) or (rubric_version == "1.0")
    generate_image = bool(wf_args.get("generate_image", True))
    include_fable = bool(wf_args.get("include_fable", True))
    raw_mermaid_essence = wf_args.get("mermaid_essence")
    mermaid_essence: bool | None = True if raw_mermaid_essence is None else bool(raw_mermaid_essence)
    image_style = str(wf_args.get("image_style") or "").strip()
    reviewer_type = str(wf_args.get("reviewer_type") or "research")
    reviewer_model = wf_args.get("reviewer_model")
    remediator_model = wf_args.get("remediator_model")

    raw_original_dates = wf_args.get("original_dates")
    original_dates: dict[str, str] = {}
    if isinstance(raw_original_dates, dict):
        original_dates = {
            str(k).strip().removeprefix("./"): str(v).strip()
            for k, v in raw_original_dates.items()
            if str(v).strip()
        }

    raw_editorial_guidance = wf_args.get("editorial_guidance")
    editorial_guidance_map: dict[str, str] = {}
    editorial_guidance_str = ""
    if isinstance(raw_editorial_guidance, dict):
        editorial_guidance_map = {
            str(k).strip().removeprefix("./"): str(v).strip()
            for k, v in raw_editorial_guidance.items()
            if str(v).strip()
        }
    elif isinstance(raw_editorial_guidance, str):
        editorial_guidance_str = raw_editorial_guidance.strip()

    today_dt = datetime.now()
    today_long = _format_long_date(today_dt)

    async def _review_single_article(raw_article_path: str) -> tuple[dict[str, Any], dict[str, Any]]:
        abs_article_path, article_rel_path, category, slug = _validate_article_path(
            raw_article_path, repo_root
        )
        report_rel_path = f"reviews/{category}/{slug}-review.md"
        abs_report_path = repo_root / report_rel_path

        # Read minimal header metadata from target article for context logging
        article_head = abs_article_path.read_text(encoding="utf-8")[:1500]
        title_m = re.search(r"^#\s+(.+?)\s*$", article_head, flags=re.MULTILINE)
        initial_title = title_m.group(1).strip() if title_m else slug

        log_fn(
            f"Starting Rubric v{rubric_version} review pipeline for {article_rel_path} "
            f"('{initial_title}', reviewer_type='{reviewer_type}')"
        )

        orig_date_hint = original_dates.get(article_rel_path, "")
        article_guidance = editorial_guidance_map.get(article_rel_path, editorial_guidance_str)
        guidance_block = (
            f"\n\nEditorial Scope & Evergreen Direction:\n{article_guidance}"
            if article_guidance
            else ""
        )
        orig_date_block = (
            f"\nOriginal Publication Date (recovered from git history — MUST be written verbatim as "
            f"'**Date:** {orig_date_hint}' and seeded in '## Changelog' as Initial publication; "
            "NEVER substitute today's date for '**Date:**')."
            if orig_date_hint
            else ""
        )

        reviewer_kwargs: dict[str, Any] = {"type_name": reviewer_type}
        if reviewer_model:
            reviewer_kwargs["model"] = reviewer_model

        remediator_kwargs: dict[str, Any] = {
            "role": f"Article Remediator ({slug})",
            "workspace": "inherit",
        }
        if remediator_model:
            remediator_kwargs["model"] = remediator_model

        async def _execute_remediator_turn(
            rem_handle: Any,
            prompt_text: str,
            baseline_text: str,
        ) -> tuple[dict[str, Any], str, int]:
            retries = 0
            rem_res = await rem_handle(prompt_text, schema=REMEDIATION_RESULT_SCHEMA)
            while True:
                try:
                    validate_against_schema(rem_res, REMEDIATION_RESULT_SCHEMA, f"remediation[{slug}]")
                    if rem_res["article_path"] != article_rel_path:
                        raise SchemaValidationError(
                            f"Remediator returned mismatched article_path {rem_res['article_path']!r}; "
                            f"expected {article_rel_path!r}."
                        )
                    updated_text = abs_article_path.read_text(encoding="utf-8")
                    verify_article_mutation(
                        baseline_text,
                        updated_text,
                        "Reviewed & Updated",
                        enforce_link_retention=False,
                    )
                    return rem_res, updated_text, retries
                except SchemaValidationError as exc:
                    if retries >= MAX_REPAIR_RETRIES:
                        log_fn(f"GATE_FAILED [retries_exhausted={retries}] {article_rel_path}: {exc}")
                        raise
                    retries += 1
                    log_fn(
                        f"RETRY [{retries}/{MAX_REPAIR_RETRIES}] Stage 3 gate failed for "
                        f"{article_rel_path}: {exc}. Requesting bounded repair turn."
                    )
                    repair_prompt = (
                        f"STAGE 3 DETERMINISTIC GATE FAILURE for `{article_rel_path}`:\n"
                        f"`{exc}`\n\n"
                        "Repair Instructions:\n"
                        f"1. Re-read `{article_rel_path}` on disk and fix the exact invariant, header (`**Date:**`, `**Last Updated:**`, `**Review:**`), "
                        "section-order, or JSON schema issue reported above.\n"
                        "2. Edit ONLY the target article (never singleton indexes or the review report).\n"
                        "3. Re-submit your corrected JSON payload via `finish` matching REMEDIATION_RESULT_SCHEMA."
                    )
                    rem_res = await rem_handle(repair_prompt, schema=REMEDIATION_RESULT_SCHEMA)

        if rubric_version == "1.0":
            # Legacy v1 5-stage path preserved for backward compatibility
            phase_fn(f"Stage 1: Parallel Multi-Persona Before Audit ({slug})")
            read_only_guard = (
                "CRITICAL READ-ONLY CONSTRAINT: You are an independent read-only auditor. "
                "Do NOT call write_file, edit_file, or any mutating run_command. "
                "Read the target article and the rubric/repository files referenced below, "
                "then submit your structured JSON output strictly via the `finish` tool."
            )
            reader_standing = (
                f"You are the Reader Mode Reviewer for ThoughtsInWords (Parameters 1–4).\n"
                f"{read_only_guard}\n\n"
                "Prerequisites to read before scoring:\n"
                f"1. Target article: `{article_rel_path}`\n"
                "2. Rubric Parameters 1–4: `.agent/skills/review_article/references/rubric-and-repo-alignment.md`\n\n"
                "Owned Parameters (0.0–10.0, use 0.5 or 1.0 increments):\n"
                "- param_id 1: Executive Clarity & Hook (`## Summary` & `## Key Points`)\n"
                "- param_id 2: Narrative Flow & Cognitive Load\n"
                "- param_id 3: Visual Aids & Scannability\n"
                "- param_id 4: Accessibility & Actionable Takeaway\n"
                "Use recommendation IDs formatted strictly as `R-01`, `R-02`, etc."
            )
            sme_standing = (
                f"You are the Subject Matter Expert (SME) Reviewer for ThoughtsInWords (Parameters 5–8).\n"
                f"{read_only_guard}\n\n"
                "Prerequisites to read before scoring:\n"
                f"1. Target article: `{article_rel_path}`\n"
                "2. Governance rules (especially Invariant 1 Pure Open-Source Systems Mandate): `.agent/rules/AGENTS.md`\n"
                "3. Rubric Parameters 5–8: `.agent/skills/review_article/references/rubric-and-repo-alignment.md`\n\n"
                "Owned Parameters (0.0–10.0, use 0.5 or 1.0 increments):\n"
                "- param_id 5: Technical & Domain Accuracy\n"
                "- param_id 6: Depth of Insight & Edge Cases\n"
                "- param_id 7: Citations, Specifications & Evidence\n"
                "- param_id 8: Domain Completeness & Currency\n"
                "Audit every tool, platform, or framework claim for OSI-approved pure open-source compliance (Invariant 1). "
                "Set `invariant1_violation: true` on any recommendation fixing proprietary/open-core/SaaS inclusion or missing licensing notes. "
                "Use recommendation IDs formatted strictly as `S-01`, `S-02`, etc."
            )
            arch_standing = (
                f"You are the Technical Architect & Repo Concept Steward for ThoughtsInWords (Parameters 9–12).\n"
                f"{read_only_guard}\n\n"
                "Prerequisites to read before scoring:\n"
                f"1. Target article: `{article_rel_path}`\n"
                "2. Governance rules (Invariants 1–3): `.agent/rules/AGENTS.md`\n"
                "3. Rubric Parameters 9–12 & Philosophy Checklist: `.agent/skills/review_article/references/rubric-and-repo-alignment.md`\n"
                "4. Repository philosophy & digital garden index: `README.md` and `articles/README.md`\n\n"
                "Owned Parameters (0.0–10.0, use 0.5 or 1.0 increments):\n"
                "- param_id 9: Architectural Soundness & Trade-Off Rigor (pure open-source NFRs, blast radius, when NOT to use)\n"
                "- param_id 10: ThoughtsInWords Philosophy Alignment (guard explicitly against the 'Engineer's Philosophy' pitfall of oversimplifying systemic/human problems)\n"
                "- param_id 11: Digital Garden Interconnectivity (check `articles/README.md` for 2–4 valid relative `.md` cross-links)\n"
                "- param_id 12: Repository Lifecycle & Standards Compliance (`kebab-case.md`, immutable `**Date:**`, `**Last Updated:**`, `**Review:**`, `Scope & Licensing Note`, bottom section order)\n"
                "Populate `pure_oss_audit` and `philosophy_alignment_notes`. Use recommendation IDs formatted strictly as `A-01`, `A-02`, etc."
            )

            r_reader = agent_fn(reader_standing, role=f"Reader Mode Reviewer ({slug})", **reviewer_kwargs)
            r_sme = agent_fn(sme_standing, role=f"Subject Expert Reviewer ({slug})", **reviewer_kwargs)
            r_arch = agent_fn(arch_standing, role=f"Technical Architect Reviewer ({slug})", **reviewer_kwargs)
            before_tasks = [
                (
                    r_reader,
                    f"Perform the Stage 1 (Before) audit of `{article_rel_path}` for persona `'Reader Mode'` (param_ids 1, 2, 3, 4). "
                    f"Read the target article and rubric now, then finish with your BEFORE_SCORECARD_SCHEMA payload.{guidance_block}",
                ),
                (
                    r_sme,
                    f"Perform the Stage 1 (Before) audit of `{article_rel_path}` for persona `'Subject Expert'` (param_ids 5, 6, 7, 8). "
                    f"Read the target article, `.agent/rules/AGENTS.md`, and rubric now, then finish with your BEFORE_SCORECARD_SCHEMA payload.{guidance_block}",
                ),
                (
                    r_arch,
                    f"Perform the Stage 1 (Before) audit of `{article_rel_path}` for persona `'Technical Architect'` (param_ids 9, 10, 11, 12). "
                    f"Read the target article, `.agent/rules/AGENTS.md`, `README.md`, `articles/README.md`, and rubric now, then finish with your BEFORE_SCORECARD_SCHEMA payload.{guidance_block}",
                ),
            ]
            before_payloads = await parallel_fn(
                before_tasks,
                lambda item: item[0](item[1], schema=BEFORE_SCORECARD_SCHEMA),
            )
            del before_tasks

            phase_fn(f"Stage 2 & 3: Synthesize & Remediate Target Article ({slug})")
            priority_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
            merged_recs = sorted(
                (
                    {"persona": p["persona"], **rec}
                    for p in before_payloads
                    for rec in p["recommendations"]
                ),
                key=lambda r: (priority_rank.get(r["priority"], 9), r["id"]),
            )
            log_fn(f"Synthesized {len(merged_recs)} prioritized recommendations across 3 reviewer personas for {slug}.")

            before_article_text = abs_article_path.read_text(encoding="utf-8")
            remediator_standing = (
                f"You are the scoped Article Remediator for ThoughtsInWords.\n"
                f"Target Article: `{article_rel_path}`\n"
                f"Today's Date: `{today_long}`\n"
                f"Target Review Report Link: `../../{report_rel_path}`{orig_date_block}\n\n"
                "STRICT WRITE SCOPE (Option A4 Single-Writer Partitioning):\n"
                f"- You MUST edit ONLY `{article_rel_path}`.\n"
                "- Do NOT edit `README.md`, `articles/README.md`, `articles/CHANGELOG.md`, `reviews/README.md`, or the review report file. Those are handled by Python and `reconcile_indexes.py` in Stages 4–5.\n\n"
                "Mandatory Governance Rules (`.agent/rules/AGENTS.md`):\n"
                "1. Invariant 1 (Pure Open-Source Mandate): Replace or omit any proprietary, SaaS, commercial-only, or open-core ('Community Edition') tools in prose, tables, and Mermaid diagrams with pure OSI-approved open-source equivalents. Add the exact `Scope & Licensing Note` callout if covering tooling/systems and missing.\n"
                "2. Invariant 3 (Immutable Header & Bottom Ordering):\n"
                "   - NEVER alter or remove the original `**Date:** Month Day, Year`.\n"
                f"   - Add or update `**Last Updated:** {today_long}` directly beneath `**Date:**`.\n"
                f"   - Add or update `**Review:** [Expert & Architecture Review Report](../../{report_rel_path})` directly beneath `**Last Updated:**`.\n"
                "   - Preserve ALL existing valid citations, `## References`, and inline links. Format EVERY external URL in `## References` and prose as an explicit Markdown link `[Descriptive Title](https://...)` (never bare `https://...` URLs; percent-encode literal `(`/` )` as `%28`/`%29`), and ensure every same-page `#anchor` link matches both GFM and Jekyll/Kramdown heading slugs (avoid `&` or punctuation producing `--` vs `-` in linked headings).\n"
                "   - Order bottom sections strictly as: `## Related Articles` (2–3 valid relative `.md` links verified against `articles/README.md`) -> `## References` (if present) -> `## Changelog` (at very bottom, prepending `- **Mon DD, YYYY:** Completed multi-persona review (Reader, SME, Technical Architect); applied improvements ([Review Report](../../"
                f"{report_rel_path})).`).{guidance_block}"
            )
            remediator_turn1 = (
                "Prioritized Stage 1 Recommendations to Apply:\n"
                f"```json\n{json.dumps(merged_recs, indent=2)}\n```\n\n"
                "Ensure all technical additions maintain clean Reader Mode pacing (tables, Mermaid diagrams, concise bullets). "
                "Return your result strictly via `finish` matching REMEDIATION_RESULT_SCHEMA."
            )
            remediator = agent_fn(remediator_standing, **remediator_kwargs)
            try:
                remediation, _after_text, repair_retries_used = await _execute_remediator_turn(
                    remediator, remediator_turn1, before_article_text
                )
            finally:
                del remediator

            phase_fn(f"Stage 4: Stateful Multi-Turn After Re-Verification & Report Rendering ({slug})")

            def _make_after_prompt_v1(persona: str, param_range: str, before_data: dict[str, Any]) -> str:
                rec_ids = [r["id"] for r in before_data["recommendations"]]
                return (
                    f"The target article `{article_rel_path}` has now been revised in Stage 3.\n"
                    f"Applied recommendation IDs reported by remediator: {remediation['applied_recommendation_ids']}\n"
                    f"Your Stage 1 recommendation IDs to verify: {rec_ids}\n\n"
                    f"Instructions for persona '{persona}' (Parameters {param_range}):\n"
                    f"1. Re-read `{article_rel_path}` completely (stay strictly read-only).\n"
                    "2. Verify every Stage 1 recommendation you raised and mark its status accurately as `'Applied'` or `'Deferred'`.\n"
                    "3. Re-score ONLY your 4 parameters (0.0–10.0, 0.5/1.0 increments) strictly against the actual text on disk. "
                    "Do NOT inflate scores if recommendations remain `'Deferred'` or unresolved.\n"
                    f"4. Submit your AFTER_SCORECARD_SCHEMA payload via `finish`.{guidance_block}"
                )

            after_tasks = [
                (r_reader, _make_after_prompt_v1("Reader Mode", "1–4", before_payloads[0])),
                (r_sme, _make_after_prompt_v1("Subject Expert", "5–8", before_payloads[1])),
                (r_arch, _make_after_prompt_v1("Technical Architect", "9–12", before_payloads[2])),
            ]
            after_payloads = await parallel_fn(
                after_tasks,
                lambda item: item[0](item[1], schema=AFTER_SCORECARD_SCHEMA),
            )
            del after_tasks, r_reader, r_sme, r_arch

            scorecard = compute_scorecard(before_payloads, after_payloads, rubric_version="1.0")
            if scorecard["anti_inflation_clamps"]:
                log_fn(f"Anti-inflation clamps applied ({slug}): {json.dumps(scorecard['anti_inflation_clamps'])}")

            review_date_long = remediation.get("last_updated") or today_long
            report_md = render_review_report(
                article_title=remediation["article_title"],
                category=category,
                slug=slug,
                review_date=review_date_long,
                remediation=remediation,
                scorecard=scorecard,
            )
            preflight_meta: dict[str, Any] | None = None
            post_gate_status: str | None = None
            subtractor_audit: dict[str, Any] | None = None
            generated_image_rel = None
        else:
            # ------------------------------------------------------------------
            # Stage 0: Deterministic Pre-Flight Compliance Gate & Archetype Route
            # ------------------------------------------------------------------
            phase_fn(f"Stage 0: Deterministic Pre-Flight Gate & Archetype Routing ({slug})")
            preflight = run_preflight_gate(
                repo_root,
                article_rel_path,
                archetype_override=archetype_override,
                roles_override=roles_override,
            )
            active_roles: list[str] = list(preflight["active_roles"])
            archetype = preflight["archetype"]
            mermaid_policy = ARCHETYPE_PROFILES[archetype]["mermaid_policy"]
            log_fn(
                f"Stage 0 [{slug}]: archetype={archetype}, roles={active_roles}, "
                f"compliance_gate={preflight['compliance_gate']}, "
                f"trails={preflight['static_signals']['trails_membership']}"
            )

            # ------------------------------------------------------------------
            # Stage 1: Archetype-Routed Parallel Before Audit (<= 4 Handles)
            # ------------------------------------------------------------------
            phase_fn(f"Stage 1: Archetype-Routed Before Audit ({slug} · {archetype})")
            role_handles: list[tuple[str, Any]] = []
            before_tasks: list[tuple[Any, str]] = []
            for role_name in active_roles:
                standing = _build_role_standing(
                    role_name,
                    article_rel_path,
                    preflight,
                    enable_web_verification,
                    generate_image=generate_image,
                    include_fable=include_fable,
                    mermaid_essence=mermaid_essence,
                    image_style=image_style,
                )
                handle = agent_fn(standing, role=f"{role_name} ({slug})", **reviewer_kwargs)
                role_handles.append((role_name, handle))
                pids = list(V2_ROLE_SPECS[role_name]["param_ids"])
                before_tasks.append(
                    (
                        handle,
                        f"Perform the Stage 1 (Before) audit of `{article_rel_path}` for persona '{role_name}' "
                        f"(param_ids {pids}, archetype '{archetype}'). Read the target article and rubric now, "
                        f"then finish with your BEFORE_SCORECARD_SCHEMA payload.{guidance_block}",
                    )
                )

            before_payloads = await parallel_fn(
                before_tasks,
                lambda item: item[0](item[1], schema=BEFORE_SCORECARD_SCHEMA),
            )
            del before_tasks

            # ------------------------------------------------------------------
            # Stage 2.5: Optional Opt-In Content Image Generation (Reader Mode)
            # ------------------------------------------------------------------
            expected_image_path = f"assets/images/{category}/{slug}.png"
            visual_asset: dict[str, Any] | None = None
            if generate_image:
                phase_fn(f"Stage 2.5: Generate Content Visual Asset ({slug})")
                reader_before = next((p for p in before_payloads if p["persona"] == "Reader Mode"), None)
                visual_brief = reader_before.get("visual_brief") if reader_before else None
                if visual_brief is not None:
                    validate_against_schema(visual_brief, VISUAL_BRIEF_SCHEMA, f"visual_brief[{slug}]")
                    if visual_brief["target_image_path"] != expected_image_path:
                        visual_brief = dict(visual_brief, target_image_path=expected_image_path)
                else:
                    fallback_style = image_style or (
                        "clean editorial technical illustration, soft slate/teal/amber palette, layered geometric composition, zero garbled text"
                        if archetype != "reflective-philosophical"
                        else "calm minimalist editorial illustration, muted warm palette, quiet visual metaphor, no text"
                    )
                    log_fn(
                        f"Reader Mode omitted visual_brief for {slug}; using deterministic fallback brief targeting {expected_image_path}."
                    )
                    visual_brief = {
                        "target_image_path": expected_image_path,
                        "image_prompt": (
                            f"Editorial conceptual illustration capturing the core essence of '{initial_title}' "
                            f"(archetype: {archetype}). Clean, balanced 16:9 composition with calm technical elegance "
                            "and zero cluttered text labels."
                        ),
                        "visual_style": fallback_style,
                        "alt_text": f"Editorial conceptual illustration capturing the essence of {initial_title}",
                        "caption": f"Conceptual overview of {initial_title}.",
                        "placement_section": "## Summary",
                        "essence_alignment": f"Synthesizes the central theme of {initial_title} as a calm editorial anchor.",
                    }
                    validate_against_schema(visual_brief, VISUAL_BRIEF_SCHEMA, f"visual_brief_fallback[{slug}]")

                oss_img_constraint = (
                    "\n- Pure-OSS Mandate (Invariant 1): Do NOT depict proprietary vendor logos, SaaS trademarks, "
                    "or commercial cloud branding."
                    if preflight["requires_oss_mandate"]
                    else ""
                )
                visual_standing = (
                    f"You are the scoped Visual Asset Producer for ThoughtsInWords (Stage 2.5).\n"
                    f"Target Article: `{article_rel_path}`\n"
                    f"Target PNG Path: `{expected_image_path}`\n\n"
                    "STRICT SINGLE-WRITER SCOPE:\n"
                    f"- You may create/write ONLY `{expected_image_path}` (and its parent directory `assets/images/{category}/`).\n"
                    "- Do NOT edit any Markdown files (`articles/`, `reviews/`, `README.md`, etc.).\n\n"
                    "Execution Steps:\n"
                    f"1. Call `invoke_subagent` with `TypeName=\"image-generator\"`, `Role=\"Article Illustrator ({slug})\"`, "
                    "and a rich 16:9 editorial prompt built from the supplied `visual_brief`.\n"
                    "2. Stop calling tools so the system wakes you when `image-generator` replies with the saved image path.\n"
                    f"3. Once you receive the generated file path, copy it to `{expected_image_path}` (`mkdir -p assets/images/{category}`). "
                    f"If the file is not already valid PNG (check magic bytes with Python or `file`), convert it with "
                    f"`sips -s format png <src> --out {expected_image_path}`. "
                    f"If the resulting PNG exceeds `1,000,000` bytes (`jj`'s 1.0 MiB default `snapshot.max-new-file-size`), "
                    f"resample it with `sips --resampleWidth 1100 {expected_image_path} --out {expected_image_path}` so it snapshots cleanly.\n"
                    f"4. Verify `{expected_image_path}` exists and begins with PNG magic bytes, then call `finish` matching `VISUAL_ASSET_RESULT_SCHEMA` "
                    f"with `markdown_embed` set to `![<alt_text>](../../{expected_image_path})`."
                    f"{oss_img_constraint}"
                )
                visual_prompt = (
                    "VISUAL_BRIEF_TO_GENERATE:\n"
                    f"```json\n{json.dumps(visual_brief, indent=2)}\n```\n\n"
                    f"Generate the editorial illustration for `{article_rel_path}` and save a valid PNG strictly at "
                    f"`{expected_image_path}`. Return your result strictly via `finish` matching VISUAL_ASSET_RESULT_SCHEMA."
                )
                producer_kwargs: dict[str, Any] = {
                    "role": f"Visual Asset Producer ({slug})",
                    "workspace": "inherit",
                }
                if remediator_model:
                    producer_kwargs["model"] = remediator_model
                visual_producer = agent_fn(visual_standing, **producer_kwargs)
                try:
                    v_retries = 0
                    v_res = await visual_producer(visual_prompt, schema=VISUAL_ASSET_RESULT_SCHEMA)
                    while True:
                        try:
                            validate_against_schema(v_res, VISUAL_ASSET_RESULT_SCHEMA, f"visual_asset[{slug}]")
                            if v_res["article_path"] != article_rel_path:
                                raise SchemaValidationError(
                                    f"Visual producer returned mismatched article_path {v_res['article_path']!r}; expected {article_rel_path!r}."
                                )
                            if v_res["image_path"] != expected_image_path:
                                raise SchemaValidationError(
                                    f"Visual producer returned mismatched image_path {v_res['image_path']!r}; expected {expected_image_path!r}."
                                )
                            verified_png = verify_image_asset(repo_root, expected_image_path)
                            log_fn(
                                f"Stage 2.5 verified PNG asset {expected_image_path} ({verified_png['size_bytes']} bytes)."
                            )
                            visual_asset = v_res
                            break
                        except SchemaValidationError as exc:
                            if v_retries >= MAX_REPAIR_RETRIES:
                                log_fn(
                                    f"VISUAL_GATE_FAILED [retries_exhausted={v_retries}] {article_rel_path}: {exc}"
                                )
                                raise
                            v_retries += 1
                            log_fn(
                                f"RETRY [{v_retries}/{MAX_REPAIR_RETRIES}] Stage 2.5 image gate failed for "
                                f"{article_rel_path}: {exc}. Requesting bounded repair turn."
                            )
                            v_res = await visual_producer(
                                f"STAGE 2.5 VISUAL GATE FAILURE:\n`{exc}`\n\n"
                                f"Ensure `{expected_image_path}` is a valid non-empty PNG file (convert via `sips -s format png` if needed), "
                                "do not edit any Markdown files, and re-submit VISUAL_ASSET_RESULT_SCHEMA via `finish`.",
                                schema=VISUAL_ASSET_RESULT_SCHEMA,
                            )
                finally:
                    del visual_producer

            # ------------------------------------------------------------------
            # Stage 2 & 3: Synthesize & Remediate Target Article
            # ------------------------------------------------------------------
            phase_fn(f"Stage 2 & 3: Synthesize & Remediate Target Article ({slug})")
            fable_brief: dict[str, Any] | None = None
            if include_fable:
                reader_before_fable = next((p for p in before_payloads if p["persona"] == "Reader Mode"), None)
                raw_fable_brief = reader_before_fable.get("fable_brief") if reader_before_fable else None
                if raw_fable_brief is not None:
                    validate_against_schema(raw_fable_brief, FABLE_BRIEF_SCHEMA, f"fable_brief[{slug}]")
                    fable_brief = raw_fable_brief
                else:
                    log_fn(
                        f"Reader Mode omitted fable_brief for {slug}; using deterministic fallback brief."
                    )
                    fable_brief = {
                        "fable_title": f"A Short Allegory for {initial_title}",
                        "setting_and_characters": f"Practitioners facing the core trade-off explored in {initial_title}.",
                        "core_tension": f"Short-term comfort clashes with durable resilience when assumptions shift in {initial_title}.",
                        "moral_points": [
                            "Do not place critical agency behind a single brittle dependency.",
                            "Keep clear exit boundaries before pressure arrives.",
                        ],
                        "decoding_mappings": [
                            {
                                "fable_element": "Protagonists",
                                "real_world_equivalent": "Practitioners or engineering teams",
                                "mechanism_or_lesson": "Absorb operational shock when conditions shift unexpectedly.",
                            },
                            {
                                "fable_element": "Comfortable Enclosure",
                                "real_world_equivalent": "Coupled default workflow or single dependency",
                                "mechanism_or_lesson": "Lowers day-one friction while compounding switching costs.",
                            },
                            {
                                "fable_element": "Open Workshop",
                                "real_world_equivalent": "Durable open standards and resilient fundamentals",
                                "mechanism_or_lesson": "Preserves long-term agency while shifting maintenance responsibility inward.",
                            },
                        ],
                        "placement_section": "## Key Points",
                        "simplification_caveat": (
                            "The fable compresses real migration costs, edge cases, and ongoing human maintenance labor."
                        ),
                    }
                    validate_against_schema(fable_brief, FABLE_BRIEF_SCHEMA, f"fable_brief_fallback[{slug}]")

            priority_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
            merged_recs = sorted(
                (
                    {"persona": p["persona"], **rec}
                    for p in before_payloads
                    for rec in p["recommendations"]
                ),
                key=lambda r: (priority_rank.get(r["priority"], 9), r["id"]),
            )
            log_fn(
                f"Synthesized {len(merged_recs)} prioritized recommendations across "
                f"{len(active_roles)} roles for {slug} ({archetype})."
            )

            before_article_text = abs_article_path.read_text(encoding="utf-8")
            word_count_before = count_words(before_article_text)
            oss_instruction = (
                "1. Invariant 1 (Pure Open-Source Mandate — REQUIRED): Replace or omit any proprietary, SaaS, "
                "commercial-only, open-core ('Community Edition'), or source-available tools in prose, tables, and diagrams "
                "with pure OSI-approved open-source equivalents, and include the exact `Scope & Licensing Note` callout."
                if preflight["requires_oss_mandate"]
                else "1. Invariant 1 (Genre-Aware): Do NOT inject a `Scope & Licensing Note` unless concrete software tools are introduced."
            )
            essence_on = _resolve_mermaid_essence_enabled(archetype, mermaid_essence)
            mermaid_remediator_rule = (
                f"2. Genre & Visual Policy (`mermaid_policy={mermaid_policy}`, `mermaid_essence=True`): Preserve the author's voice while including or sharpening at least one concise, essence-capturing, Liquid-safe Mermaid chart (pure-OSS labels only when Invariant 1 applies).\n"
                if essence_on
                else f"2. Genre & Visual Policy (`mermaid_policy={mermaid_policy}`, `mermaid_essence=False`): Preserve the author's voice and never force Mermaid diagrams or rigid checklists onto fables or short reflective essays.\n"
            )
            remediator_standing = (
                f"You are the scoped Article Remediator for ThoughtsInWords (Rubric v2.0, Archetype `{archetype}`).\n"
                f"Target Article: `{article_rel_path}`\n"
                f"Today's Date: `{today_long}`\n"
                f"Target Review Report Link: `../../{report_rel_path}`{orig_date_block}\n\n"
                "STRICT WRITE SCOPE (Option A4 Single-Writer Partitioning):\n"
                f"- You MUST edit ONLY `{article_rel_path}`.\n"
                "- Do NOT edit `README.md`, `articles/README.md`, `articles/CHANGELOG.md`, `reviews/README.md`, or the review report file.\n\n"
                "Mandatory Governance & Genre Rules (`.agent/rules/AGENTS.md`):\n"
                f"{oss_instruction}\n"
                f"{mermaid_remediator_rule}"
                "3. Invariant 3 (Immutable Header & Bottom Ordering):\n"
                "   - NEVER alter or remove the original `**Date:** Month Day, Year`.\n"
                f"   - Add or update `**Last Updated:** {today_long}` directly beneath `**Date:**`.\n"
                f"   - Add or update `**Review:** [Expert & Architecture Review Report](../../{report_rel_path})` directly beneath `**Last Updated:**`.\n"
                "   - Preserve ALL existing valid citations, `## References`, and inline links. Format EVERY external URL in `## References` and prose as an explicit Markdown link `[Descriptive Title](https://...)` (never bare `https://...` URLs; percent-encode literal `(`/` )` as `%28`/`%29`), and ensure every same-page `#anchor` link matches both GFM and Jekyll/Kramdown heading slugs (avoid `&` or punctuation producing `--` vs `-` in linked headings).\n"
                f"   - Order bottom sections strictly as: `## Related Articles` (2–3 valid relative `.md` links verified against `articles/README.md`) -> `## References` (if present) -> `## Changelog` (at very bottom, prepending `- **Mon DD, YYYY:** Completed Rubric v2.0 multi-role review ({', '.join(active_roles)}); applied improvements ([Review Report](../../"
                f"{report_rel_path})).`).{guidance_block}"
            )
            stage0_notes = (
                f"\n\nStage 0 Deterministic Findings to Resolve:\n{json.dumps(preflight['compliance_findings'], indent=2)}"
                if preflight["compliance_findings"]
                else ""
            )
            visual_embed_block = (
                "\n\nVISUAL_ASSET_TO_EMBED (verified PNG generated in Stage 2.5 — MUST embed cleanly):\n"
                f"```json\n{json.dumps(visual_asset, indent=2)}\n```\n"
                f"- Place `{visual_asset['markdown_embed']}` directly in `{visual_asset['placement_section']}` "
                "(NEVER above `# Title` or splitting `**Date:**`/`**Last Updated:**`/`**Review:**`/`Scope & Licensing Note`).\n"
                f"- Add a concise italic caption line directly beneath it: `*{visual_asset['caption']}*`.\n"
                f"- Set `generated_image_path` to `\"{visual_asset['image_path']}\"` in REMEDIATION_RESULT_SCHEMA.\n"
                "- Preserve or sharpen the essence-capturing Mermaid chart(s) (pure-OSS labels, Jekyll Liquid safe)."
                if visual_asset is not None
                else ""
            )
            fable_embed_block = (
                "\n\nFABLE_SECTION_TO_INCLUDE (Reader Mode brief benchmarked on `articles/philosophy/vendor-lock-in-fable.md` — MUST include or refine):\n"
                f"```json\n{json.dumps(fable_brief, indent=2)}\n```\n"
                f"- Insert/refine directly after `{fable_brief['placement_section']}` (after any editorial illustration, before the main analytical body; "
                "NEVER above `# Title` or splitting `**Date:**`/`**Last Updated:**`/`**Review:**`/`Scope & Licensing Note`).\n"
                f"- Structure strictly as: `## The Fable` with `### {fable_brief['fable_title']}`, "
                "`### The Moral of the Story` (2–4 concise bullets/numbered takeaways), and "
                "`### Decoding the Fable: ...` containing a Markdown mapping table (`| Fable Element | Real-World Equivalent | Mechanism & Failure Mode |`) "
                "plus the `simplification_caveat` explaining where the metaphor simplifies reality (*Engineer's Philosophy* guardrail).\n"
                + (
                    "- Pure-OSS Mandate (Invariant 1): Exclude proprietary vendor names, SaaS trademarks, and open-core product branding inside the fable and mapping table.\n"
                    if preflight["requires_oss_mandate"]
                    else ""
                )
                + "- Set `fable_included` to `true` in REMEDIATION_RESULT_SCHEMA."
                if fable_brief is not None
                else ""
            )
            remediator_turn1 = (
                "Prioritized Stage 1 Recommendations to Apply:\n"
                f"```json\n{json.dumps(merged_recs, indent=2)}\n```"
                f"{stage0_notes}{visual_embed_block}{fable_embed_block}\n\n"
                "Preserve authorial voice and avoid additive boilerplate or redundant restatements. "
                "Return your result strictly via `finish` matching REMEDIATION_RESULT_SCHEMA."
            )

            remediator = agent_fn(remediator_standing, **remediator_kwargs)
            subtractor_audit = None
            try:
                remediation, after_article_text, repair_retries_used = await _execute_remediator_turn(
                    remediator, remediator_turn1, before_article_text
                )

                # ------------------------------------------------------------------
                # Stage 3.5: Subtractor Voice, Concision & Anti-Bloat Diff Gate
                # ------------------------------------------------------------------
                if not skip_subtractor:
                    phase_fn(f"Stage 3.5: Voice, Concision & Anti-Bloat Diff Audit ({slug})")
                    subtractor_standing = _build_subtractor_standing(
                        article_rel_path,
                        archetype,
                        has_opt_in_image=bool(visual_asset),
                        has_opt_in_fable=include_fable,
                        mermaid_essence_enabled=essence_on,
                    )
                    subtractor = agent_fn(
                        subtractor_standing,
                        role=f"Voice & Anti-Bloat Editor ({slug})",
                        **reviewer_kwargs,
                    )
                    try:
                        word_count_after = count_words(after_article_text)
                        delta_pct = (
                            round(((word_count_after - word_count_before) / float(word_count_before)) * 100.0, 1)
                            if word_count_before > 0
                            else 0.0
                        )
                        sub_prompt = (
                            f"Inspect the Stage 3 revision of `{article_rel_path}` (archetype `{archetype}`).\n"
                            f"Word count before: {word_count_before} -> after: {word_count_after} ({delta_pct:+.1f}%).\n\n"
                            f"Original text excerpt:\n```markdown\n{before_article_text[:4000]}\n```\n\n"
                            f"Read the revised `{article_rel_path}` on disk and finish with SUBTRACTOR_AUDIT_SCHEMA."
                        )
                        subtractor_audit = await subtractor(sub_prompt, schema=SUBTRACTOR_AUDIT_SCHEMA)
                        validate_against_schema(subtractor_audit, SUBTRACTOR_AUDIT_SCHEMA, f"subtractor[{slug}]")

                        if subtractor_audit["bloat_flag"] and subtractor_audit["trim_recommendations"]:
                            log_fn(
                                f"Stage 3.5 bloat_flag=true for {slug}: running max-1 bounded anti-bloat trim turn."
                            )
                            trim_prompt = (
                                "STAGE 3.5 ANTI-BLOAT TRIM REQUEST:\n"
                                f"```json\n{json.dumps(subtractor_audit['trim_recommendations'], indent=2)}\n```\n\n"
                                f"Trim the identified redundancy or forced boilerplate in `{article_rel_path}` while keeping "
                                "all Stage 1 technical fixes and Invariant 3 headers intact. Submit REMEDIATION_RESULT_SCHEMA."
                            )
                            remediation, trimmed_text, trim_retries = await _execute_remediator_turn(
                                remediator, trim_prompt, before_article_text
                            )
                            repair_retries_used += trim_retries
                            word_count_trimmed = count_words(trimmed_text)
                            trim_delta_pct = (
                                round(((word_count_trimmed - word_count_before) / float(word_count_before)) * 100.0, 1)
                                if word_count_before > 0
                                else 0.0
                            )
                            sub_recheck_prompt = (
                                f"Re-inspect `{article_rel_path}` after the bounded anti-bloat trim pass.\n"
                                f"Word count before: {word_count_before} -> after trim: {word_count_trimmed} ({trim_delta_pct:+.1f}%).\n"
                                "Submit updated SUBTRACTOR_AUDIT_SCHEMA via `finish`."
                            )
                            subtractor_audit = await subtractor(sub_recheck_prompt, schema=SUBTRACTOR_AUDIT_SCHEMA)
                            validate_against_schema(subtractor_audit, SUBTRACTOR_AUDIT_SCHEMA, f"subtractor_recheck[{slug}]")
                    finally:
                        del subtractor
            finally:
                del remediator

            post_preflight = run_preflight_gate(
                repo_root,
                article_rel_path,
                archetype_override=archetype,
                roles_override=active_roles,
                check_post_review_headers=True,
                expected_image_path=expected_image_path if generate_image else None,
                expect_fable_section=include_fable,
            )
            post_gate_status = post_preflight["compliance_gate"]
            post_mermaid_count = post_preflight["static_signals"]["mermaid_count"]

            # ------------------------------------------------------------------
            # Stage 4: Stateful After Re-Verification & Ceiling-Gated Scorecard
            # ------------------------------------------------------------------
            phase_fn(f"Stage 4: Stateful After Re-Verification & Report Rendering ({slug})")

            def _make_after_prompt_v2(role_name: str, before_data: dict[str, Any]) -> str:
                pids = list(V2_ROLE_SPECS[role_name]["param_ids"])
                rec_ids = [r["id"] for r in before_data["recommendations"]]
                visual_check_note = ""
                if role_name == "Reader Mode" and visual_asset is not None:
                    visual_check_note = (
                        f"\nVisual Asset Verification (Param 3): Verify the embedded content illustration "
                        f"`{visual_asset['image_path']}` (accessible alt text, concise caption, clean placement, "
                        "essence alignment) AND the essence-capturing Mermaid chart(s) when re-scoring Param 3."
                    )
                fable_check_note = ""
                if role_name == "Reader Mode" and include_fable:
                    fable_check_note = (
                        "\nFable Section Verification (Params 2 & 4): Verify `## The Fable`, `### The Moral of the Story`, "
                        "the decoding mapping table, the explicit simplification caveat, and smooth narrative transition "
                        "into the main analytical section."
                    )
                return (
                    f"The target article `{article_rel_path}` has now been revised (Stage 3/3.5).\n"
                    f"Post-remediation Compliance Gate: `{post_gate_status}`.\n"
                    f"Applied recommendation IDs reported by remediator: {remediation['applied_recommendation_ids']}\n"
                    f"Your Stage 1 recommendation IDs to verify: {rec_ids}\n\n"
                    f"Instructions for role '{role_name}' (param_ids {pids}):\n"
                    f"1. Re-read `{article_rel_path}` completely (stay strictly read-only).\n"
                    "2. Verify every Stage 1 recommendation you raised and mark `'Applied'` or `'Deferred'` accurately.\n"
                    "3. Re-score ONLY your owned parameters (0.0–10.0, 0.5/1.0 increments) strictly against the actual text on disk. "
                    "Remember: 9.0+ is reserved for earned Evergreen quality.\n"
                    f"4. Submit your AFTER_SCORECARD_SCHEMA payload via `finish`.{visual_check_note}{fable_check_note}{guidance_block}"
                )

            after_tasks = [
                (handle, _make_after_prompt_v2(role_name, before_payloads[idx]))
                for idx, (role_name, handle) in enumerate(role_handles)
            ]
            after_payloads = await parallel_fn(
                after_tasks,
                lambda item: item[0](item[1], schema=AFTER_SCORECARD_SCHEMA),
            )
            del after_tasks, role_handles

            scorecard = compute_scorecard(
                before_payloads,
                after_payloads,
                active_roles=active_roles,
                post_compliance_gate=post_gate_status,
                subtractor_audit=subtractor_audit,
                enable_web_verification=enable_web_verification,
                rubric_version=RUBRIC_VERSION,
            )
            if scorecard["anti_inflation_clamps"]:
                log_fn(f"Anti-inflation clamps applied ({slug}): {json.dumps(scorecard['anti_inflation_clamps'])}")
            if scorecard["ceiling_gates_triggered"]:
                log_fn(f"Ceiling gates triggered ({slug}): {json.dumps(scorecard['ceiling_gates_triggered'])}")

            review_date_long = remediation.get("last_updated") or today_long
            report_md = render_review_report_v2(
                article_title=remediation["article_title"],
                category=category,
                slug=slug,
                review_date=review_date_long,
                remediation=remediation,
                scorecard=scorecard,
                preflight=preflight,
                subtractor_audit=subtractor_audit,
                post_compliance_gate=post_gate_status,
                visual_asset=visual_asset,
                post_mermaid_count=post_mermaid_count,
                fable_included=include_fable,
            )
            preflight_meta = preflight
            generated_image_rel: str | None = visual_asset["image_path"] if visual_asset else None

        atomic_write_text(abs_report_path, report_md)
        log_fn(f"Wrote deterministic Check 7 report to {report_rel_path}")

        try:
            parsed_review_dt = datetime.strptime(review_date_long.strip(), "%B %d, %Y")
        except ValueError:
            parsed_review_dt = today_dt

        handoff_payload = {
            "action": "Reviewed & Updated",
            "article_path": article_rel_path,
            "title": remediation["article_title"],
            "date": remediation["date"],
            "last_updated": review_date_long,
            "changelog_summary": remediation["changelog_summary"],
            "review_move": {
                "report_path": report_rel_path,
                "before_score": scorecard["overall"]["before"],
                "after_score": scorecard["overall"]["after"],
                "delta": scorecard["overall"]["delta"],
                "review_date": _format_short_date(parsed_review_dt),
            },
        }
        validate_against_schema(handoff_payload, INDEX_HANDOFF_SCHEMA, f"handoff[{slug}]")

        article_summary: dict[str, Any] = {
            "article_path": article_rel_path,
            "report_path": report_rel_path,
            "rubric_version": scorecard.get("rubric_version", rubric_version),
            "overall_before": scorecard["overall"]["before"],
            "overall_after": scorecard["overall"]["after"],
            "overall_delta": scorecard["overall"]["delta"],
            "persona_summaries": scorecard["persona_summaries"],
            "anti_inflation_clamps": scorecard["anti_inflation_clamps"],
            "repair_retries_used": repair_retries_used,
        }
        if preflight_meta is not None:
            article_summary.update(
                {
                    "archetype": preflight_meta["archetype"],
                    "active_roles": preflight_meta["active_roles"],
                    "compliance_gate": post_gate_status,
                    "ceiling_gates_triggered": scorecard["ceiling_gates_triggered"],
                    "subtractor_audit": subtractor_audit,
                    "freshness_horizon": scorecard["freshness_horizon"],
                    "review_followups": scorecard["review_followups"],
                    "generated_image_path": generated_image_rel,
                    "fable_included": include_fable,
                }
            )
        return article_summary, handoff_payload

    # Pre-mark any mapped triage items sequentially before launching parallel reviews
    if triage_by_path and not dry_run:
        tq_file = repo_root / "triage" / "queue.json"
        if tq_file.is_file():
            tq_data = json.loads(tq_file.read_text(encoding="utf-8"))
            status_by_tid = {it["id"]: it.get("status") for it in tq_data.get("items", [])}
            for raw_tp in target_paths:
                norm_tp = raw_tp.strip().removeprefix("./")
                mapped_tid = triage_by_path.get(norm_tp)
                if mapped_tid and status_by_tid.get(mapped_tid) in {"queued", "triaged"}:
                    pick_cmd = build_python_cmd(
                        str(MANAGE_TRIAGE_SCRIPT),
                        "--repo-root",
                        str(repo_root),
                        "--pick",
                        mapped_tid,
                    )
                    subprocess.run(pick_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)
                    status_by_tid[mapped_tid] = "in_progress"

    if len(target_paths) == 1:
        article_outputs = [await _review_single_article(target_paths[0])]
    else:
        article_outputs = await parallel_fn(target_paths, _review_single_article)

    summaries = [out[0] for out in article_outputs]
    handoff_payloads = [out[1] for out in article_outputs]

    # ------------------------------------------------------------------
    # Stage 5: Single-Writer Index Reconciliation & Verification Gate
    # ------------------------------------------------------------------
    phase_fn("Stage 5: Single-Writer Index Reconciliation & Verification Gate")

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
        handoff_arg = handoff_payloads[0] if len(handoff_payloads) == 1 else handoff_payloads
        cmd = build_python_cmd(str(RECONCILER_SCRIPT), "--handoff", json.dumps(handoff_arg))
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
    if triage_by_path and not dry_run:
        for art_summary in summaries:
            tid = triage_by_path.get(art_summary["article_path"])
            if tid:
                res_cmd = build_python_cmd(
                    str(MANAGE_TRIAGE_SCRIPT),
                    "--repo-root",
                    str(repo_root),
                    "--resolve",
                    tid,
                    "--resolution-ref",
                    art_summary["report_path"],
                )
                subprocess.run(res_cmd, cwd=str(repo_root), env=get_uv_env(), capture_output=True, text=True, check=True)
                triage_resolved_ids.append(tid)

    final_result: dict[str, Any]
    if is_batch_arg:
        final_result = {
            "processed_count": len(summaries),
            "results": summaries,
            "triage_resolved_ids": triage_resolved_ids,
        }
    else:
        final_result = dict(summaries[0])
        if triage_resolved_ids:
            final_result["triage_resolved_ids"] = triage_resolved_ids

    print(json.dumps(final_result, indent=2))
    return final_result


def _run_self_test() -> None:
    """Exercise Rubric v2.0 (6-stage archetype-routed + Stage 3.5 Subtractor + Phase 11D) and v1 legacy fallback."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_root = Path(tmp_dir)
        article_path = tmp_root / "articles" / "devops" / "sample-article.md"
        article_path.parent.mkdir(parents=True, exist_ok=True)
        article_path.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body using OpenTelemetry.\n",
            encoding="utf-8",
        )

        phases_seen: list[str] = []
        logs_seen: list[str] = []
        handle_turns: dict[str, int] = {}
        subtractor_mode = {"bloat_once": False}
        da_defer_mode = {"defer_high": False}
        remediator_mode = {"mode": "normal"}

        class _MockHandle:
            def __init__(self, role: str, standing: str = "") -> None:
                self.role = role
                self.standing = standing
                handle_turns[role] = 0

            async def __call__(self, prompt: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
                handle_turns[self.role] += 1
                turn = handle_turns[self.role]

                if self.role.startswith("Voice & Anti-Bloat Editor"):
                    assert schema == SUBTRACTOR_AUDIT_SCHEMA
                    if subtractor_mode["bloat_once"] and turn == 1:
                        return {
                            "persona": "Voice & Anti-Bloat Editor",
                            "bloat_flag": True,
                            "voice_preservation_score": 7.5,
                            "word_count_before": 10,
                            "word_count_after": 35,
                            "word_delta_pct": 250.0,
                            "genre_fit_ok": False,
                            "redundancy_findings": ["Repeated summary thesis."],
                            "trim_recommendations": [
                                {"id": "V-01", "target_section": "## Summary", "change": "Trim redundant restatement"}
                            ],
                            "summary": "Trim redundant restatement before Stage 4.",
                        }
                    return {
                        "persona": "Voice & Anti-Bloat Editor",
                        "bloat_flag": False,
                        "voice_preservation_score": 9.0,
                        "word_count_before": 10,
                        "word_count_after": 25,
                        "word_delta_pct": 150.0,
                        "genre_fit_ok": True,
                        "redundancy_findings": [],
                        "trim_recommendations": [],
                        "summary": "Clean genre-aligned revision.",
                    }

                if self.role.startswith("Reader Mode"):
                    if turn == 1:
                        payload: dict[str, Any] = {
                            "persona": "Reader Mode",
                            "scores": [
                                {"param_id": 1, "name": "Clarity", "score": 7.0, "rationale": "Hook ok"},
                                {"param_id": 2, "name": "Flow", "score": 7.5, "rationale": "Good flow"},
                                {"param_id": 3, "name": "Visuals", "score": 6.5, "rationale": "Needs table/diagram"},
                                {"param_id": 4, "name": "Takeaway", "score": 7.0, "rationale": "Good checklist"},
                            ],
                            "strengths": ["Clear summary"],
                            "gaps": ["Missing Mermaid diagram"],
                            "recommendations": [
                                {
                                    "id": "R-01",
                                    "param_id": 3,
                                    "priority": "High",
                                    "target_section": "## Architecture",
                                    "change": "Add Mermaid diagram",
                                    "invariant1_violation": False,
                                }
                            ],
                        }
                        if "generate_image=True" in self.standing:
                            m_img = re.search(r"`target_image_path`: `([^`]+)`", self.standing)
                            target_img = m_img.group(1) if m_img else "assets/images/devops/sample-article.png"
                            payload["visual_brief"] = {
                                "target_image_path": target_img,
                                "image_prompt": "Editorial layered diagram illustrating a calm pure open-source control loop.",
                                "visual_style": "editorial minimalist vector illustration",
                                "alt_text": "Editorial conceptual illustration of a calm open-source control loop",
                                "caption": "Conceptual view of the pure open-source remediation loop.",
                                "placement_section": "## Summary",
                                "essence_alignment": "Distills the closed-loop pure-OSS workflow into a calm visual anchor.",
                            }
                        if "include_fable=True" in self.standing:
                            payload["fable_brief"] = {
                                "fable_title": "The Watchers of the Borrowed Tower",
                                "setting_and_characters": "A small guild watches a valley from a tower owned by one landlord.",
                                "core_tension": "The landlord locks the gate during a storm, blinding the guild until they build an open workshop.",
                                "moral_points": [
                                    "Never place vital visibility behind one party's lock.",
                                    "Open tools still require care and upkeep.",
                                ],
                                "decoding_mappings": [
                                    {
                                        "fable_element": "Watchers",
                                        "real_world_equivalent": "Engineering teams",
                                        "mechanism_or_lesson": "Need uninterrupted signal visibility during outages.",
                                    },
                                    {
                                        "fable_element": "Borrowed Tower",
                                        "real_world_equivalent": "Proprietary platform silo",
                                        "mechanism_or_lesson": "Bundles workflows and state behind one vendor gate.",
                                    },
                                    {
                                        "fable_element": "Open Workshop",
                                        "real_world_equivalent": "Pure open-source standards stack",
                                        "mechanism_or_lesson": "Eliminates licensing lock-in while transferring operational work.",
                                    },
                                ],
                                "placement_section": "## Key Points",
                                "simplification_caveat": "The story compresses real migration debt, alert rewrites, and ongoing maintenance labor.",
                            }
                        return payload
                    return {
                        "persona": "Reader Mode",
                        "scores": [
                            {"param_id": 1, "score": 7.5, "key_improvement_applied": "Retained clear hook"},
                            {"param_id": 2, "score": 7.5, "key_improvement_applied": "Preserved pacing"},
                            {"param_id": 3, "score": 8.5, "key_improvement_applied": "Added Mermaid diagram"},
                            {"param_id": 4, "score": 7.5, "key_improvement_applied": "Checklist intact"},
                        ],
                        "verified_improvements": ["Added Mermaid architecture diagram."],
                        "recommendation_outcomes": [
                            {"id": "R-01", "status": "Applied", "article_section_updated": "## Architecture"}
                        ],
                    }

                if self.role.startswith("Subject Expert"):
                    if turn == 1:
                        return {
                            "persona": "Subject Expert",
                            "scores": [
                                {"param_id": 5, "name": "Accuracy", "score": 8.0, "rationale": "Accurate"},
                                {"param_id": 6, "name": "Edge Cases", "score": 6.0, "rationale": "Missing timeout"},
                                {"param_id": 7, "name": "Citations", "score": 7.5, "rationale": "RFC cited"},
                                {"param_id": 8, "name": "Currency", "score": 8.0, "rationale": "Current"},
                            ],
                            "strengths": ["Primary specs cited"],
                            "gaps": ["No backpressure failure mode"],
                            "recommendations": [
                                {
                                    "id": "S-01",
                                    "param_id": 6,
                                    "priority": "Critical",
                                    "target_section": "## Failure Modes",
                                    "change": "Document bounded queue backpressure",
                                    "invariant1_violation": False,
                                }
                            ],
                        }
                    return {
                        "persona": "Subject Expert",
                        "scores": [
                            {"param_id": 5, "score": 8.0, "key_improvement_applied": "Sound claims"},
                            {"param_id": 6, "score": 8.5, "key_improvement_applied": "Added backpressure mode"},
                            {"param_id": 7, "score": 7.5, "key_improvement_applied": "Kept RFC citations"},
                            {"param_id": 8, "score": 8.0, "key_improvement_applied": "Current"},
                        ],
                        "verified_improvements": ["Added bounded queue backpressure section."],
                        "recommendation_outcomes": [
                            {"id": "S-01", "status": "Applied", "article_section_updated": "## Failure Modes"}
                        ],
                    }

                if self.role.startswith("Technical Architect & Security"):
                    if turn == 1:
                        return {
                            "persona": "Technical Architect & Security",
                            "scores": [
                                {"param_id": 13, "name": "NFRs", "score": 7.0, "rationale": "Missing bounds"},
                                {"param_id": 14, "name": "Security", "score": 7.5, "rationale": "Add trust boundary"},
                                {"param_id": 15, "name": "Rollback", "score": 7.5, "rationale": "State asymmetry"},
                            ],
                            "strengths": ["Realistic migration framing"],
                            "gaps": ["Missing When NOT to Use boundaries"],
                            "recommendations": [
                                {
                                    "id": "A-01",
                                    "param_id": 13,
                                    "priority": "High",
                                    "target_section": "## Trade-Offs",
                                    "change": "Add When NOT to Use table",
                                    "invariant1_violation": False,
                                }
                            ],
                        }
                    return {
                        "persona": "Technical Architect & Security",
                        "scores": [
                            {"param_id": 13, "score": 8.5, "key_improvement_applied": "Added When NOT to Use"},
                            {"param_id": 14, "score": 8.5, "key_improvement_applied": "Named trust boundaries"},
                            {"param_id": 15, "score": 8.5, "key_improvement_applied": "Clarified state rollback"},
                        ],
                        "verified_improvements": ["Added When NOT to Use and threat boundaries."],
                        "recommendation_outcomes": [
                            {"id": "A-01", "status": "Applied", "article_section_updated": "## Trade-Offs"}
                        ],
                    }

                if self.role.startswith("OSS Licensing Auditor"):
                    if turn == 1:
                        return {
                            "persona": "OSS Licensing Auditor",
                            "scores": [
                                {"param_id": 16, "name": "OSI/SPDX", "score": 8.0, "rationale": "Apache-2.0 stack"},
                                {"param_id": 17, "name": "Portability", "score": 8.0, "rationale": "OTLP wire portability"},
                                {"param_id": 18, "name": "Scope Note", "score": 5.0, "rationale": "Missing Scope Note"},
                            ],
                            "strengths": ["Pure OSS OpenTelemetry stack"],
                            "gaps": ["Missing Scope & Licensing Note"],
                            "pure_oss_audit": "OpenTelemetry is Apache-2.0; Scope & Licensing Note required.",
                            "recommendations": [
                                {
                                    "id": "O-01",
                                    "param_id": 18,
                                    "priority": "High",
                                    "target_section": "Header",
                                    "change": "Add exact Scope & Licensing Note",
                                    "invariant1_violation": True,
                                }
                            ],
                        }
                    return {
                        "persona": "OSS Licensing Auditor",
                        "scores": [
                            {"param_id": 16, "score": 8.5, "key_improvement_applied": "SPDX verified"},
                            {"param_id": 17, "score": 8.5, "key_improvement_applied": "Exit costs noted"},
                            {"param_id": 18, "score": 9.0, "key_improvement_applied": "Added Scope & Licensing Note"},
                        ],
                        "verified_improvements": ["Added verbatim Scope & Licensing Note."],
                        "recommendation_outcomes": [
                            {"id": "O-01", "status": "Applied", "article_section_updated": "Header"}
                        ],
                    }

                if self.role.startswith("Human-Systems Reviewer"):
                    if turn == 1:
                        return {
                            "persona": "Human-Systems Reviewer",
                            "scores": [
                                {"param_id": 22, "name": "Emotion", "score": 7.5, "rationale": "Clear signal"},
                                {"param_id": 23, "name": "Constraints", "score": 7.0, "rationale": "Add structural limits"},
                                {"param_id": 24, "name": "Agency", "score": 8.0, "rationale": "Respects reader"},
                            ],
                            "strengths": ["Honest emotional tone"],
                            "gaps": ["Name structural fatigue limits"],
                            "recommendations": [
                                {
                                    "id": "H-01",
                                    "param_id": 23,
                                    "priority": "Medium",
                                    "target_section": "## Constraints",
                                    "change": "Acknowledge real-world fatigue limits",
                                    "invariant1_violation": False,
                                }
                            ],
                        }
                    return {
                        "persona": "Human-Systems Reviewer",
                        "scores": [
                            {"param_id": 22, "score": 8.5, "key_improvement_applied": "Grounded signal"},
                            {"param_id": 23, "score": 8.5, "key_improvement_applied": "Added fatigue limits"},
                            {"param_id": 24, "score": 8.5, "key_improvement_applied": "Preserved agency"},
                        ],
                        "verified_improvements": ["Added structural fatigue context."],
                        "recommendation_outcomes": [
                            {"id": "H-01", "status": "Applied", "article_section_updated": "## Constraints"}
                        ],
                    }

                if self.role.startswith("Devil's Advocate"):
                    if turn == 1:
                        return {
                            "persona": "Devil's Advocate",
                            "scores": [
                                {"param_id": 25, "name": "Counter", "score": 6.5, "rationale": "Needs steelman"},
                                {"param_id": 26, "name": "Anti-Eng", "score": 7.5, "rationale": "Mostly grounded"},
                                {"param_id": 27, "name": "Falsifiable", "score": 7.0, "rationale": "Name failure bounds"},
                            ],
                            "strengths": ["Clear thesis"],
                            "gaps": ["Strongest opposing view omitted"],
                            "philosophy_alignment_notes": {
                                "inner_architecture_and_presence": "Preserves quiet presence.",
                                "engineers_philosophy_check": "Guards against oversimplification.",
                                "sovereignty_and_connective_tissue": "Connects to garden themes.",
                            },
                            "recommendations": [
                                {
                                    "id": "D-01",
                                    "param_id": 25,
                                    "priority": "High",
                                    "target_section": "## Counterpoints",
                                    "change": "Steelman opposing case",
                                    "invariant1_violation": False,
                                }
                            ],
                        }
                    status_d = "Deferred" if da_defer_mode["defer_high"] else "Applied"
                    return {
                        "persona": "Devil's Advocate",
                        "scores": [
                            {"param_id": 25, "score": 9.0, "key_improvement_applied": "Steelman check"},
                            {"param_id": 26, "score": 9.0, "key_improvement_applied": "Anti-oversimplification"},
                            {"param_id": 27, "score": 9.0, "key_improvement_applied": "Failure bounds"},
                        ],
                        "verified_improvements": [f"Devil's Advocate D-01 {status_d}."],
                        "recommendation_outcomes": [
                            {"id": "D-01", "status": status_d, "article_section_updated": "## Counterpoints"}
                        ],
                    }

                if self.role.startswith("Garden Cartographer"):
                    if turn == 1:
                        return {
                            "persona": "Garden Cartographer",
                            "scores": [
                                {"param_id": 19, "name": "Links", "score": 7.0, "rationale": "Add sibling links"},
                                {"param_id": 20, "name": "Trails", "score": 8.0, "rationale": "Trail fit"},
                                {"param_id": 21, "name": "Canon", "score": 8.0, "rationale": "Consistent"},
                            ],
                            "strengths": ["Clear category placement"],
                            "gaps": ["Needs 2 related links"],
                            "review_followups": [
                                {
                                    "target_ledger": "trails",
                                    "summary": "Include in TRAIL-04",
                                    "suggested_target": "TRAIL-04",
                                    "freshness_horizon": "evergreen",
                                }
                            ],
                            "recommendations": [
                                {
                                    "id": "G-01",
                                    "param_id": 19,
                                    "priority": "Low",
                                    "target_section": "## Related Articles",
                                    "change": "Add 2 related links",
                                    "invariant1_violation": False,
                                }
                            ],
                        }
                    return {
                        "persona": "Garden Cartographer",
                        "scores": [
                            {"param_id": 19, "score": 8.5, "key_improvement_applied": "Added 2 links"},
                            {"param_id": 20, "score": 8.5, "key_improvement_applied": "Trail mapped"},
                            {"param_id": 21, "score": 8.5, "key_improvement_applied": "Canon aligned"},
                        ],
                        "verified_improvements": ["Added 2 related links."],
                        "recommendation_outcomes": [
                            {"id": "G-01", "status": "Applied", "article_section_updated": "## Related Articles"}
                        ],
                    }

                if self.role.startswith("Evidence & Freshness Verifier"):
                    assert "Web Verification Enabled (Phase 11D)" in self.standing
                    if turn == 1:
                        return {
                            "persona": "Evidence & Freshness Verifier",
                            "scores": [
                                {"param_id": 28, "name": "Grounding", "score": 7.5, "rationale": "Primary docs"},
                                {"param_id": 29, "name": "Temporal", "score": 7.0, "rationale": "Add As-of date"},
                                {"param_id": 30, "name": "External", "score": 7.5, "rationale": "Needs live check"},
                            ],
                            "strengths": ["Cites official portal"],
                            "gaps": ["Missing As-of Month Year tag"],
                            "freshness_horizon": "6 months",
                            "recommendations": [
                                {
                                    "id": "E-01",
                                    "param_id": 29,
                                    "priority": "Medium",
                                    "target_section": "## Summary",
                                    "change": "Add explicit As of December 2026 framing",
                                    "invariant1_violation": False,
                                }
                            ],
                        }
                    return {
                        "persona": "Evidence & Freshness Verifier",
                        "scores": [
                            {"param_id": 28, "score": 8.5, "key_improvement_applied": "Grounded claims"},
                            {"param_id": 29, "score": 8.5, "key_improvement_applied": "Added As-of date"},
                            {"param_id": 30, "score": 9.5, "key_improvement_applied": "Web-verified primary URLs"},
                        ],
                        "verified_improvements": ["Verified URLs and added As-of date."],
                        "freshness_horizon": "6 months",
                        "recommendation_outcomes": [
                            {"id": "E-01", "status": "Applied", "article_section_updated": "## Summary"}
                        ],
                    }

                # Legacy v1 Technical Architect
                if turn == 1:
                    return {
                        "persona": "Technical Architect",
                        "scores": [
                            {"param_id": 9, "name": "Trade-Offs", "score": 7.0, "rationale": "Missing bounds"},
                            {"param_id": 10, "name": "Philosophy", "score": 8.0, "rationale": "Balanced"},
                            {"param_id": 11, "name": "Interconnectivity", "score": 7.0, "rationale": "Few links"},
                            {"param_id": 12, "name": "Lifecycle", "score": 7.0, "rationale": "Missing note"},
                        ],
                        "strengths": ["Realistic migration framing"],
                        "gaps": ["Missing Scope & Licensing Note"],
                        "pure_oss_audit": "Verified pure Apache-2.0 stack and Scope & Licensing Note.",
                        "philosophy_alignment_notes": {
                            "logic_and_emotion": "Grounded operator metrics.",
                            "engineers_philosophy_check": "Recognizes socio-technical adoption cost.",
                            "interconnectivity_and_metadata": "Added cross-links and Review header.",
                        },
                        "recommendations": [
                            {
                                "id": "A-01",
                                "param_id": 12,
                                "priority": "High",
                                "target_section": "Header",
                                "change": "Add Scope & Licensing Note",
                                "invariant1_violation": True,
                            }
                        ],
                    }
                return {
                    "persona": "Technical Architect",
                    "scores": [
                        {"param_id": 9, "score": 8.5, "key_improvement_applied": "Added trade-off bounds"},
                        {"param_id": 10, "score": 8.0, "key_improvement_applied": "Balanced philosophy"},
                        {"param_id": 11, "score": 8.0, "key_improvement_applied": "Expanded cross-links"},
                        {"param_id": 12, "score": 9.0, "key_improvement_applied": "Added Scope & Licensing Note"},
                    ],
                    "verified_improvements": ["Added Scope & Licensing Note and Review metadata."],
                    "recommendation_outcomes": [
                        {"id": "A-01", "status": "Applied", "article_section_updated": "Header"}
                    ],
                }

        class _MockRemediatorHandle:
            def __init__(self, standing_prompt: str, role: str) -> None:
                self.standing_prompt = standing_prompt
                self.role = role
                self.has_visual = False
                self.has_fable = False
                handle_turns[role] = 0

            async def __call__(self, prompt: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
                assert schema == REMEDIATION_RESULT_SCHEMA
                handle_turns[self.role] += 1
                turn = handle_turns[self.role]
                m_target = re.search(r"Target Article:\s*`([^`]+)`", self.standing_prompt)
                target_rel = m_target.group(1) if m_target else "articles/devops/sample-article.md"
                target_slug = Path(target_rel).stem
                target_cat = Path(target_rel).parts[1]
                mode = remediator_mode["mode"]

                if turn > 1 and "STAGE 3.5 ANTI-BLOAT TRIM REQUEST" not in prompt:
                    assert "STAGE 3 DETERMINISTIC GATE FAILURE" in prompt

                if "VISUAL_ASSET_TO_EMBED" in prompt:
                    self.has_visual = True
                if "FABLE_SECTION_TO_INCLUDE" in prompt:
                    self.has_fable = True

                omit_review_header = (mode == "fail_always") or (mode == "repair_once" and turn == 1)
                review_line = (
                    ""
                    if omit_review_header
                    else f"**Review:** [Expert & Architecture Review Report](../../reviews/{target_cat}/{target_slug}-review.md)\n"
                )
                orig_date = "December 1, 2026" if target_cat != "devops" else "November 18, 2026"
                scope_block = (
                    "> **Scope & Licensing Note:** This article strictly covers pure open-source systems. "
                    "Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.\n\n"
                    if target_cat == "devops"
                    else ""
                )
                embed_block = ""
                generated_img_path = None
                if self.has_visual:
                    generated_img_path = f"assets/images/{target_cat}/{target_slug}.png"
                    embed_block = (
                        f"![Editorial conceptual illustration of a calm open-source control loop](../../{generated_img_path})\n"
                        "*Conceptual view of the pure open-source remediation loop.*\n\n"
                    )
                fable_block = ""
                fable_included_flag = False
                if self.has_fable:
                    fable_included_flag = True
                    fable_block = (
                        "## The Fable\n\n"
                        "### The Watchers of the Borrowed Tower\n\n"
                        "A guild kept watch from a borrowed tower until the gate locked overnight, so they moved to an open workshop.\n\n"
                        "### The Moral of the Story\n\n"
                        "1. Keep critical visibility outside a single party's lock.\n"
                        "2. Open workshops remove licensing gates, not maintenance work.\n\n"
                        "### Decoding the Fable: Real-World Parallels\n\n"
                        "| Fable Element | Real-World Equivalent | Mechanism & Failure Mode |\n"
                        "| :--- | :--- | :--- |\n"
                        "| Watchers | Engineering teams | Lose visibility during sudden lockouts. |\n"
                        "| Borrowed Tower | Proprietary platform silo | Bundles alerts and data behind one gate. |\n"
                        "| Open Workshop | Pure OSS standards stack | Trades vendor lock-in for self-managed upkeep. |\n\n"
                        "*Note: The fable simplifies real migration friction, query rewrites, and ongoing operations.*\n\n"
                    )
                (tmp_root / target_rel).write_text(
                    f"# Sample {target_cat.title()} Article\n\n"
                    f"**Date:** {orig_date}\n"
                    "**Last Updated:** November 19, 2026\n"
                    f"{review_line}\n"
                    f"{scope_block}"
                    f"{embed_block}"
                    f"{fable_block}"
                    "Revised body with crisp boundaries and context.\n\n"
                    "```mermaid\nflowchart LR\n  A[Detect] --> B[Triage] --> C[Remediate]\n```\n\n"
                    "## Related Articles\n\n"
                    "- [Other](other.md) — baseline context.\n\n"
                    "## Changelog\n\n"
                    f"- **Nov 19, 2026:** Completed multi-persona review ([Review Report](../../reviews/{target_cat}/{target_slug}-review.md)).\n"
                    f"- **{'Dec 1, 2026' if target_cat != 'devops' else 'Nov 18, 2026'}:** Initial publication.\n",
                    encoding="utf-8",
                )
                rem_payload: dict[str, Any] = {
                    "article_path": target_rel,
                    "article_title": f"Sample {target_cat.title()} Article",
                    "date": orig_date,
                    "last_updated": "November 19, 2026",
                    "verdict_label": "Strong / Production-Ready",
                    "verdict_summary": "Applied archetype-appropriate improvements and verified gates.",
                    "alignment_status": "Partially Aligned → Aligned",
                    "changelog_summary": "Applied multi-role review recommendations",
                    "applied_recommendation_ids": ["R-01", "S-01", "A-01", "O-01"],
                }
                if generated_img_path is not None:
                    rem_payload["generated_image_path"] = generated_img_path
                if fable_included_flag:
                    rem_payload["fable_included"] = True
                return rem_payload

        class _MockVisualProducerHandle:
            def __init__(self, standing_prompt: str, role: str) -> None:
                self.standing_prompt = standing_prompt
                self.role = role
                handle_turns[role] = 0

            async def __call__(self, prompt: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
                assert schema == VISUAL_ASSET_RESULT_SCHEMA
                handle_turns[self.role] += 1
                m_target = re.search(r"Target Article:\s*`([^`]+)`", self.standing_prompt)
                m_img = re.search(r"Target PNG Path:\s*`([^`]+)`", self.standing_prompt)
                target_rel = m_target.group(1) if m_target else "articles/devops/sample-article.md"
                img_rel = m_img.group(1) if m_img else "assets/images/devops/sample-article.png"
                img_abs = tmp_root / img_rel
                img_abs.parent.mkdir(parents=True, exist_ok=True)
                img_abs.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
                return {
                    "article_path": target_rel,
                    "image_path": img_rel,
                    "markdown_embed": f"![Editorial conceptual illustration of a calm open-source control loop](../../{img_rel})",
                    "alt_text": "Editorial conceptual illustration of a calm open-source control loop",
                    "caption": "Conceptual view of the pure open-source remediation loop.",
                    "placement_section": "## Summary",
                    "prompt_summary": "Editorial layered diagram of a calm pure-OSS control loop.",
                }

        def _mock_agent(prompt: str | None = None, schema: dict[str, Any] | None = None, role: str = "", **kw: Any) -> Any:
            assert schema is None, "Reviewers and remediators must be instantiated as stateful handles"
            if role.startswith("Article Remediator"):
                return _MockRemediatorHandle(prompt or "", role)
            if role.startswith("Visual Asset Producer"):
                return _MockVisualProducerHandle(prompt or "", role)
            assert kw.get("type_name") == "research"
            if kw.get("model") is not None:
                assert kw.get("model") == "flash"
            return _MockHandle(role, prompt or "")

        async def _mock_parallel(items: list[Any], fn: Callable[[Any], Any]) -> list[Any]:
            return await asyncio.gather(*(fn(item) for item in items))

        mock_env: dict[str, Any] = {
            "WORKSPACES": (str(tmp_root),),
            "args": {"article_path": "articles/devops/sample-article.md", "dry_run": True},
            "log": logs_seen.append,
            "phase": phases_seen.append,
            "agent": _mock_agent,
            "parallel": _mock_parallel,
        }

        # 1. Default v2 systems-tooling with Stage 3.5 bounded anti-bloat trim turn
        subtractor_mode["bloat_once"] = True
        summary = asyncio.run(run_pipeline(mock_env))
        subtractor_mode["bloat_once"] = False

        assert summary["rubric_version"] == "2.0"
        assert summary["archetype"] == "systems-tooling"
        assert summary["compliance_gate"] == "PASS"
        assert summary["active_roles"] == [
            "Reader Mode",
            "Subject Expert",
            "Technical Architect & Security",
            "OSS Licensing Auditor",
        ]
        assert handle_turns["Voice & Anti-Bloat Editor (sample-article)"] == 2
        assert handle_turns["Article Remediator (sample-article)"] == 2
        assert handle_turns["Visual Asset Producer (sample-article)"] == 1
        assert summary["subtractor_audit"]["bloat_flag"] is False
        assert summary["generated_image_path"] == "assets/images/devops/sample-article.png"
        assert (tmp_root / "assets" / "images" / "devops" / "sample-article.png").is_file()
        assert summary["fable_included"] is True
        assert len(phases_seen) == 7  # Stages 0, 1, 2.5, 2&3, 3.5, 4, 5

        default_article_text = article_path.read_text(encoding="utf-8")
        assert "## The Fable" in default_article_text
        assert "### The Moral of the Story" in default_article_text
        assert "### Decoding the Fable" in default_article_text

        generated_report = tmp_root / "reviews" / "devops" / "sample-article-review.md"
        assert generated_report.is_file(), "Stage 4 failed to write v2 review report"
        report_text = generated_report.read_text(encoding="utf-8")
        for heading in (
            "**Rubric Version:** v2",
            "**Archetype:** `systems-tooling`",
            "**Compliance Gate:** `PASS`",
            "**Visual Assets (Reader Mode):**",
            "**Fable / Allegory Section (Reader Mode):**",
            "## 1. Executive Summary & Architectural Verdict",
            "## 2. Before vs. After Scorecard (0–10)",
            "## 3. Reader Mode Review",
            "## 6. OSS Licensing Auditor Review",
            "## 7. Stage 3.5: Voice, Concision & Anti-Bloat Audit",
            "## 9. Recommended Changes & Execution Log",
        ):
            assert heading in report_text, f"Missing Check 7 v2 heading/line: {heading}"

        # 2. Reflective-philosophical auto-routing + default Reader Mode enhancements + deferred Devil's Advocate ceiling clamp (<= 8.5)
        assert _resolve_mermaid_essence_enabled("reflective-philosophical", None) is True
        phil_article = tmp_root / "articles" / "philosophy" / "quiet-fable.md"
        phil_article.parent.mkdir(parents=True, exist_ok=True)
        phil_article.write_text(
            "# Quiet Fable\n\n**Date:** December 1, 2026\n\nShort human reflection.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        da_defer_mode["defer_high"] = True
        phil_res = asyncio.run(
            run_pipeline(
                {
                    **mock_env,
                    "args": {"article_path": "articles/philosophy/quiet-fable.md", "dry_run": True},
                }
            )
        )
        da_defer_mode["defer_high"] = False
        assert phil_res["archetype"] == "reflective-philosophical"
        assert phil_res["active_roles"] == [
            "Reader Mode",
            "Human-Systems Reviewer",
            "Devil's Advocate",
            "Garden Cartographer",
        ]
        assert phil_res["generated_image_path"] == "assets/images/philosophy/quiet-fable.png"
        assert phil_res["fable_included"] is True
        assert phil_res["overall_after"] <= 8.5
        assert any("Devil's Advocate" in g for g in phil_res["ceiling_gates_triggered"])
        assert phil_res["review_followups"][0]["target_ledger"] == "trails"

        # 3. Practical-field-guide + opt-in Phase 11D enable_web_verification=True
        travel_article = tmp_root / "articles" / "travel" / "visa-guide.md"
        travel_article.parent.mkdir(parents=True, exist_ok=True)
        travel_article.write_text(
            "# Visa Guide\n\n**Date:** December 1, 2026\n\nChecklist for travelers.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        travel_res = asyncio.run(
            run_pipeline(
                {
                    **mock_env,
                    "args": {
                        "article_path": "articles/travel/visa-guide.md",
                        "enable_web_verification": True,
                        "dry_run": True,
                    },
                }
            )
        )
        assert travel_res["archetype"] == "practical-field-guide"
        assert travel_res["freshness_horizon"] == "6 months"

        # 4. Legacy v1 fallback (`rubric_version: "1.0"`)
        article_path.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        phases_seen.clear()
        v1_res = asyncio.run(
            run_pipeline(
                {
                    **mock_env,
                    "args": {
                        "article_path": "articles/devops/sample-article.md",
                        "rubric_version": "1.0",
                        "dry_run": True,
                    },
                }
            )
        )
        assert v1_res["rubric_version"] == "1.0"
        assert v1_res["overall_before"] == 7.2
        assert v1_res["overall_after"] == 8.0
        assert len(phases_seen) == 4
        v1_report_text = generated_report.read_text(encoding="utf-8")
        assert "## 5. Technical Architect & Repo Concept Review" in v1_report_text

        # 5. P2-2: Recoverable Turn 1 missing **Review:** header -> bounded Turn 2 repair succeeds
        article_path.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        logs_seen.clear()
        remediator_mode["mode"] = "repair_once"
        repair_res = asyncio.run(run_pipeline(mock_env))
        assert repair_res["repair_retries_used"] == 1
        assert handle_turns["Article Remediator (sample-article)"] == 2
        assert any("RETRY [1/1]" in ln for ln in logs_seen), f"Expected RETRY log, got {logs_seen}"

        # 6. P2-2: Persistent Stage 3 violation aborts after max-1 retry
        article_path.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        logs_seen.clear()
        remediator_mode["mode"] = "fail_always"
        try:
            asyncio.run(run_pipeline(mock_env))
            raise AssertionError("Expected SchemaValidationError when Stage 3 violation persists")
        except SchemaValidationError:
            assert handle_turns["Article Remediator (sample-article)"] == 2
            assert any("GATE_FAILED [retries_exhausted=1]" in ln for ln in logs_seen)
        remediator_mode["mode"] = "normal"

        # 7. Batch `article_paths` + configurable `reviewer_type` and `reviewer_model`
        second_article = tmp_root / "articles" / "devops" / "second-article.md"
        second_article.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body.\n",
            encoding="utf-8",
        )
        article_path.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        batch_env: dict[str, Any] = {
            "WORKSPACES": (str(tmp_root),),
            "args": {
                "article_paths": [
                    "articles/devops/sample-article.md",
                    "articles/devops/second-article.md",
                ],
                "reviewer_type": "research",
                "reviewer_model": "flash",
                "dry_run": True,
            },
            "log": logs_seen.append,
            "phase": phases_seen.append,
            "agent": _mock_agent,
            "parallel": _mock_parallel,
        }
        batch_res = asyncio.run(run_pipeline(batch_env))
        assert batch_res["processed_count"] == 2
        assert (tmp_root / "reviews" / "devops" / "second-article-review.md").is_file()

        # 8. Closed-loop Phase 8C triage test: scan -> pick -> review -> resolve -> verify_triage_integrity
        from manage_triage import (  # noqa: E402
            apply_verdicts,
            pick_triage_item,
            resolve_triage_item,
            scan_articles,
            verify_triage_integrity,
        )

        for rel_dir in ("ideas", "archive", "plan", ".agent/skills/triage_articles"):
            (tmp_root / rel_dir).mkdir(parents=True, exist_ok=True)
        (tmp_root / "README.md").write_text("# ThoughtsInWords\n", encoding="utf-8")
        (tmp_root / "articles" / "README.md").write_text("# Articles\n", encoding="utf-8")
        (tmp_root / "ideas" / "README.md").write_text("# Ideas\n", encoding="utf-8")
        (tmp_root / "reviews" / "README.md").write_text("# Reviews\n", encoding="utf-8")
        (tmp_root / "archive" / "README.md").write_text("# Archive\n", encoding="utf-8")
        (tmp_root / "plan" / "06-article-lifecycle-triage-and-supersession-plan.md").write_text("# Plan 06\n", encoding="utf-8")
        (tmp_root / ".agent" / "skills" / "triage_articles" / "SKILL.md").write_text("# Triage\n", encoding="utf-8")

        scan_articles(tmp_root, today_iso="2026-12-06")
        stub_rel = "articles/devops/needs-rewrite-stub.md"
        (tmp_root / stub_rel).write_text("# Needs Rewrite\n\nShort paid tier stub.\n", encoding="utf-8")
        t_scan = scan_articles(tmp_root, today_iso="2026-12-06")
        tid = t_scan["new_detected_ids"][0]
        apply_verdicts(
            tmp_root,
            [
                {
                    "triage_id": tid,
                    "article_path": stub_rel,
                    "disposition": "rewrite",
                    "scores": {
                        "invariant1_oss_severity": 7.0,
                        "structural_metadata_severity": 6.0,
                        "overlap_redundancy": 1.0,
                        "depth_durability_gap": 7.0,
                        "blast_radius_visibility": 4.0,
                    },
                    "recommended_action": "Rewrite via review_article.",
                    "disposition_reason": "Thin stub missing Date.",
                }
            ],
            today_iso="2026-12-06",
        )
        t_handoff = pick_triage_item(tmp_root, tid, today_iso="2026-12-06")
        assert t_handoff["execution_args"]["triage_id"] == tid
        handle_turns.clear()
        triage_review_env: dict[str, Any] = {
            "WORKSPACES": (str(tmp_root),),
            "args": {"triage_id": tid, "dry_run": True},
            "log": logs_seen.append,
            "phase": phases_seen.append,
            "agent": _mock_agent,
            "parallel": _mock_parallel,
        }
        t_rev = asyncio.run(run_pipeline(triage_review_env))
        resolve_triage_item(tmp_root, tid, t_rev["report_path"], today_iso="2026-12-06")
        assert verify_triage_integrity(tmp_root) == []

        # 9. Explicit opt-out of Reader Mode content image, fable, and Mermaid essence
        assert _resolve_mermaid_essence_enabled("systems-tooling", False) is False
        assert _resolve_mermaid_essence_enabled("reflective-philosophical", False) is False
        article_path.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body using OpenTelemetry.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        phases_seen.clear()
        optout_res = asyncio.run(
            run_pipeline(
                {
                    **mock_env,
                    "args": {
                        "article_path": "articles/devops/sample-article.md",
                        "generate_image": False,
                        "include_fable": False,
                        "mermaid_essence": False,
                        "dry_run": True,
                    },
                }
            )
        )
        assert len(phases_seen) == 6, f"Expected 6 stages when generate_image=False, got {len(phases_seen)}: {phases_seen}"
        assert optout_res["compliance_gate"] == "PASS"
        assert optout_res["generated_image_path"] is None
        assert optout_res["fable_included"] is False
        assert "Visual Asset Producer (sample-article)" not in handle_turns
        optout_report_text = generated_report.read_text(encoding="utf-8")
        assert "**Visual Assets (Reader Mode):**" not in optout_report_text
        assert "**Fable / Allegory Section (Reader Mode):**" not in optout_report_text

        # 10. Explicit override True for Reader Mode image, fable & Mermaid essence
        article_path.write_text(
            "# Sample Architecture Article\n\n**Date:** November 18, 2026\n\nDraft body using OpenTelemetry.\n",
            encoding="utf-8",
        )
        handle_turns.clear()
        phases_seen.clear()
        fable_res = asyncio.run(
            run_pipeline(
                {
                    **mock_env,
                    "args": {
                        "article_path": "articles/devops/sample-article.md",
                        "generate_image": True,
                        "include_fable": True,
                        "mermaid_essence": True,
                        "dry_run": True,
                    },
                }
            )
        )
        assert len(phases_seen) == 7
        assert fable_res["compliance_gate"] == "PASS"
        assert fable_res["generated_image_path"] == "assets/images/devops/sample-article.png"
        assert fable_res["fable_included"] is True
        revised_fable_text = article_path.read_text(encoding="utf-8")
        assert "## The Fable" in revised_fable_text
        assert "### The Moral of the Story" in revised_fable_text
        assert "### Decoding the Fable" in revised_fable_text
        fable_report_text = generated_report.read_text(encoding="utf-8")
        assert "**Visual Assets (Reader Mode):**" in fable_report_text
        assert "assets/images/devops/sample-article.png" in fable_report_text
        assert "`1` Mermaid diagram(s) (post-review)" in fable_report_text
        assert "**Fable / Allegory Section (Reader Mode):**" in fable_report_text

        print(
            "✅ run_review_workflow.py self-test passed "
            "(Rubric v2.0 default-enabled Reader Mode fable/image/Mermaid + explicit opt-out, "
            "Stage 2.5 content image generation, Stage 3.5 Subtractor trim turn, Devil's Advocate ceiling clamp, "
            "Phase 11D web-verification flag, v1 fallback, Stage 3 mutation gate, batch article_paths & triage resolve verified)."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Review workflow runner and offline self-test.")
    parser.add_argument("--self-test", action="store_true", help="Run 5-stage mock pipeline self-test.")
    cli_args = parser.parse_args()
    if cli_args.self_test:
        _run_self_test()
    else:
        parser.print_help()
