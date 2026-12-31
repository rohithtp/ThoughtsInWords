#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""JSON Schemas, dependency/runner helpers, deterministic scorecard computation,
and Check 7 report rendering for the ThoughtsInWords multi-persona review_article
pipeline (Option B4 + Option A4 + uv/pip support).
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Generator, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]


def get_uv_env() -> dict[str, str]:
    """Return environment variables configured for sandbox-safe uv/pip execution."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("UV_CACHE_DIR", "/tmp/uv-cache")
    env.setdefault("UV_PYTHON_INSTALL_DIR", "/tmp/uv-python")
    env.setdefault("UV_TOOL_DIR", "/tmp/uv-tools")
    env.setdefault("UV_PYTHON_PREFERENCE", "only-system")
    return env


def atomic_write_text(path: Path | str, content: str, encoding: str = "utf-8") -> None:
    """Atomically write text via a same-directory temp file, fsync, and os.replace()."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding=encoding,
            dir=str(target.parent),
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = fh.name
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


@contextlib.contextmanager
def repo_write_lock(repo_root: Path | str, name: str = "control-plane") -> Generator[Path, None, None]:
    """Acquire an exclusive POSIX advisory lock (fcntl.flock) outside the repo working tree."""
    lock_dir = Path(tempfile.gettempdir()) / "thoughtsinwords-locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    root_digest = hashlib.sha256(str(Path(repo_root).resolve()).encode("utf-8")).hexdigest()[:16]
    safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "-", name).strip("-") or "control-plane"
    lock_path = lock_dir / f"{safe_name}-{root_digest}.lock"
    with open(lock_path, "a+", encoding="utf-8") as lock_fh:
        if fcntl is not None:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            yield lock_path
        finally:
            if fcntl is not None:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def safe_repo_path(repo_root: Path | str, rel_path: str) -> Path:
    """Resolve rel_path under repo_root, blocking absolute paths, NUL bytes, and symlink/.. escapes."""
    if not isinstance(rel_path, str) or not rel_path.strip() or "\x00" in rel_path:
        raise SchemaValidationError(f"Invalid repository-relative path: {rel_path!r}")
    candidate_rel = Path(rel_path.strip())
    if candidate_rel.is_absolute():
        raise SchemaValidationError(f"Absolute paths are forbidden in repository handoffs: {rel_path!r}")
    root_resolved = Path(repo_root).resolve()
    resolved = (root_resolved / candidate_rel).resolve()
    if not resolved.is_relative_to(root_resolved):
        raise SchemaValidationError(
            f"Path traversal or out-of-repo symlink blocked: {rel_path!r} -> {resolved}"
        )
    return resolved


def sanitize_inline_markdown(text: str) -> str:
    """Strip control chars, embedded newlines, and raw HTML tags from inline Markdown strings."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    cleaned = re.sub(r"[\r\n\t]+", " ", cleaned)
    cleaned = re.sub(r"</?[A-Za-z][^>]*>", "", cleaned)
    cleaned = re.sub(r" {2,}", " ", cleaned)
    return cleaned.strip()


def ensure_dependencies(packages: list[str] | tuple[str, ...] = ()) -> None:
    """Resolve any missing Python packages via uv pip first, falling back to pip."""
    if not packages:
        return

    missing: list[str] = []
    for raw_pkg in packages:
        mod_name = re.split(r"[<>=!~;\[]", raw_pkg, maxsplit=1)[0].strip().replace("-", "_")
        if mod_name and importlib.util.find_spec(mod_name) is None:
            missing.append(raw_pkg)

    if not missing:
        return

    env = get_uv_env()
    uv_bin = shutil.which("uv")
    if uv_bin:
        uv_proc = subprocess.run(
            [uv_bin, "pip", "install", "--quiet", "--python", sys.executable, *missing],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if uv_proc.returncode == 0:
            return

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", *missing],
        env=env,
        check=True,
    )


def build_python_cmd(*script_and_args: str) -> list[str]:
    """Build a child Python command preferring `uv run --no-project` with direct fallback."""
    uv_bin = shutil.which("uv")
    if uv_bin:
        return [uv_bin, "run", "--no-project", sys.executable, "-B", *script_and_args]
    return [sys.executable, "-B", *script_and_args]

RUBRIC_VERSION = "2.0"

PERSONA_ORDER = ["Reader Mode", "Subject Expert", "Technical Architect"]

PERSONA_PARAM_IDS: dict[str, tuple[int, int, int, int]] = {
    "Reader Mode": (1, 2, 3, 4),
    "Subject Expert": (5, 6, 7, 8),
    "Technical Architect": (9, 10, 11, 12),
}

PARAMETER_NAMES: dict[int, str] = {
    1: "Executive Clarity & Hook (`## Summary` & `## Key Points`)",
    2: "Narrative Flow & Cognitive Load",
    3: "Visual Aids & Scannability",
    4: "Accessibility & Actionable Takeaway",
    5: "Technical & Domain Accuracy",
    6: "Depth of Insight & Edge Cases",
    7: "Citations, Specifications & Evidence",
    8: "Domain Completeness & Currency",
    9: "Architectural Soundness & Trade-Off Rigor",
    10: "ThoughtsInWords Philosophy Alignment",
    11: "Digital Garden Interconnectivity",
    12: "Repository Lifecycle & Standards Compliance",
}

V2_ROLE_SPECS: dict[str, dict[str, Any]] = {
    "Reader Mode": {
        "slug": "reader-mode-reviewer",
        "prefix": "R",
        "param_ids": (1, 2, 3, 4),
    },
    "Subject Expert": {
        "slug": "subject-expert-reviewer",
        "prefix": "S",
        "param_ids": (5, 6, 7, 8),
    },
    "Technical Architect & Security": {
        "slug": "technical-architect-reviewer",
        "prefix": "A",
        "param_ids": (13, 14, 15),
    },
    "OSS Licensing Auditor": {
        "slug": "oss-licensing-auditor",
        "prefix": "O",
        "param_ids": (16, 17, 18),
    },
    "Garden Cartographer": {
        "slug": "garden-cartographer-reviewer",
        "prefix": "G",
        "param_ids": (19, 20, 21),
    },
    "Human-Systems Reviewer": {
        "slug": "human-systems-reviewer",
        "prefix": "H",
        "param_ids": (22, 23, 24),
    },
    "Devil's Advocate": {
        "slug": "adversarial-critic-reviewer",
        "prefix": "D",
        "param_ids": (25, 26, 27),
    },
    "Evidence & Freshness Verifier": {
        "slug": "evidence-freshness-verifier",
        "prefix": "E",
        "param_ids": (28, 29, 30),
    },
}

V2_PARAMETER_NAMES: dict[int, str] = {
    **PARAMETER_NAMES,
    3: "Genre-Fit Visuals & Scannability",
    13: "Architectural Soundness, NFRs & When NOT to Use",
    14: "Security Boundaries, Threat Model & Day-2 Resilience",
    15: "Rollback Symmetry, Blast Radius & Socio-Technical Realism",
    16: "OSI License & SPDX Verification",
    17: "Digital Sovereignty, Portability & Exit Costs",
    18: "Scope & Licensing Note Applicability",
    19: "Digital Garden Interconnectivity (`2–3` Related Links + Inline Bridges)",
    20: "Arc & Cross-Cutting Trail Placement (`articles/trails.json`)",
    21: "Corpus Canon Coherence & Follow-Up Signals",
    22: "Inner Architecture & Emotional Signal Fidelity",
    23: "Structural Constraints & Pragmatic Resilience",
    24: "Human Boundaries, Agency & Honest Disclaimers",
    25: "Steelmanned Counter-Argument & Thesis Resilience",
    26: "Engineer's Philosophy Anti-Oversimplification",
    27: "Epistemic Humility, Hidden Assumptions & Falsifiability",
    28: "Claim-to-Source Grounding & Primary Evidence",
    29: "Temporal Framing & Volatility Hygiene",
    30: "External Verification & Decay-Horizon Readiness",
}

ARCHETYPE_PROFILES: dict[str, dict[str, Any]] = {
    "systems-tooling": {
        "roles": (
            "Reader Mode",
            "Subject Expert",
            "Technical Architect & Security",
            "OSS Licensing Auditor",
        ),
        "requires_oss_default": True,
        "mermaid_policy": "recommended_for_architecture",
    },
    "reflective-philosophical": {
        "roles": (
            "Reader Mode",
            "Human-Systems Reviewer",
            "Devil's Advocate",
            "Garden Cartographer",
        ),
        "requires_oss_default": False,
        "mermaid_policy": "recommended_essence_conceptual",
    },
    "practical-field-guide": {
        "roles": (
            "Reader Mode",
            "Subject Expert",
            "Human-Systems Reviewer",
            "Evidence & Freshness Verifier",
        ),
        "requires_oss_default": False,
        "mermaid_policy": "recommended_essence_process",
    },
    "comparative-licensing": {
        "roles": (
            "Reader Mode",
            "OSS Licensing Auditor",
            "Devil's Advocate",
            "Technical Architect & Security",
        ),
        "requires_oss_default": True,
        "mermaid_policy": "recommended_essence_decision_flow",
    },
}

ALL_REVIEW_PERSONAS: list[str] = list(
    dict.fromkeys([*PERSONA_ORDER, *V2_ROLE_SPECS.keys()])
)

SCOPE_LICENSING_NOTE_TEXT = (
    "> **Scope & Licensing Note:** This article strictly covers pure open-source systems. "
    "Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included."
)

REVIEW_FOLLOWUP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["target_ledger", "summary", "suggested_target", "freshness_horizon"],
    "properties": {
        "target_ledger": {"type": "string", "enum": ["ideas", "triage", "trails"]},
        "summary": {"type": "string", "minLength": 5},
        "suggested_target": {"type": "string", "minLength": 1},
        "freshness_horizon": {"type": ["string", "null"]},
    },
}

VISUAL_BRIEF_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "target_image_path",
        "image_prompt",
        "visual_style",
        "alt_text",
        "caption",
        "placement_section",
        "essence_alignment",
    ],
    "properties": {
        "target_image_path": {
            "type": "string",
            "pattern": "^assets/images/[a-z0-9-]+/[a-z0-9-]+\\.png$",
        },
        "image_prompt": {"type": "string", "minLength": 20},
        "visual_style": {"type": "string", "minLength": 3},
        "alt_text": {"type": "string", "minLength": 10},
        "caption": {"type": "string", "minLength": 5},
        "placement_section": {"type": "string", "minLength": 2},
        "essence_alignment": {"type": "string", "minLength": 10},
    },
}

VISUAL_ASSET_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "article_path",
        "image_path",
        "markdown_embed",
        "alt_text",
        "caption",
        "placement_section",
        "prompt_summary",
    ],
    "properties": {
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "image_path": {
            "type": "string",
            "pattern": "^assets/images/[a-z0-9-]+/[a-z0-9-]+\\.png$",
        },
        "markdown_embed": {"type": "string", "minLength": 10},
        "alt_text": {"type": "string", "minLength": 10},
        "caption": {"type": "string", "minLength": 5},
        "placement_section": {"type": "string", "minLength": 2},
        "prompt_summary": {"type": "string", "minLength": 10},
    },
}

FABLE_BRIEF_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "fable_title",
        "setting_and_characters",
        "core_tension",
        "moral_points",
        "decoding_mappings",
        "placement_section",
        "simplification_caveat",
    ],
    "properties": {
        "fable_title": {"type": "string", "minLength": 3},
        "setting_and_characters": {"type": "string", "minLength": 15},
        "core_tension": {"type": "string", "minLength": 15},
        "moral_points": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {"type": "string", "minLength": 5},
        },
        "decoding_mappings": {
            "type": "array",
            "minItems": 3,
            "maxItems": 6,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "fable_element",
                    "real_world_equivalent",
                    "mechanism_or_lesson",
                ],
                "properties": {
                    "fable_element": {"type": "string", "minLength": 2},
                    "real_world_equivalent": {"type": "string", "minLength": 3},
                    "mechanism_or_lesson": {"type": "string", "minLength": 5},
                },
            },
        },
        "placement_section": {"type": "string", "minLength": 2},
        "simplification_caveat": {"type": "string", "minLength": 10},
    },
}

PREFLIGHT_GATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "schema_version",
        "article_path",
        "category",
        "slug",
        "word_count",
        "archetype",
        "archetype_reason",
        "compliance_gate",
        "compliance_findings",
        "requires_oss_mandate",
        "has_scope_licensing_note",
        "active_roles",
        "static_signals",
    ],
    "properties": {
        "schema_version": {"type": "integer", "minimum": 1},
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "category": {"type": "string", "minLength": 1},
        "slug": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
        "word_count": {"type": "integer", "minimum": 0},
        "archetype": {
            "type": "string",
            "enum": list(ARCHETYPE_PROFILES.keys()),
        },
        "archetype_reason": {"type": "string", "minLength": 3},
        "compliance_gate": {"type": "string", "enum": ["PASS", "FAIL"]},
        "compliance_findings": {
            "type": "array",
            "items": {"type": "string"},
        },
        "requires_oss_mandate": {"type": "boolean"},
        "has_scope_licensing_note": {"type": "boolean"},
        "active_roles": {
            "type": "array",
            "minItems": 3,
            "maxItems": 4,
            "items": {"type": "string", "enum": list(V2_ROLE_SPECS.keys())},
        },
        "static_signals": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "fenced_code_blocks",
                "has_mermaid",
                "mermaid_count",
                "local_image_links",
                "has_generated_image",
                "has_fable_section",
                "has_references_section",
                "has_related_articles",
                "related_articles_count",
                "outbound_article_links",
                "trails_membership",
                "volatile_date_mentions",
                "software_tool_signals",
            ],
            "properties": {
                "fenced_code_blocks": {"type": "integer", "minimum": 0},
                "has_mermaid": {"type": "boolean"},
                "mermaid_count": {"type": "integer", "minimum": 0},
                "local_image_links": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "has_generated_image": {"type": "boolean"},
                "has_fable_section": {"type": "boolean"},
                "has_references_section": {"type": "boolean"},
                "has_related_articles": {"type": "boolean"},
                "related_articles_count": {"type": "integer", "minimum": 0},
                "outbound_article_links": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "trails_membership": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "volatile_date_mentions": {"type": "integer", "minimum": 0},
                "software_tool_signals": {"type": "integer", "minimum": 0},
            },
        },
    },
}

SUBTRACTOR_AUDIT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "persona",
        "bloat_flag",
        "voice_preservation_score",
        "word_count_before",
        "word_count_after",
        "word_delta_pct",
        "genre_fit_ok",
        "redundancy_findings",
        "trim_recommendations",
        "summary",
    ],
    "properties": {
        "persona": {"type": "string", "enum": ["Voice & Anti-Bloat Editor"]},
        "bloat_flag": {"type": "boolean"},
        "voice_preservation_score": {"type": "number", "minimum": 0.0, "maximum": 10.0},
        "word_count_before": {"type": "integer", "minimum": 0},
        "word_count_after": {"type": "integer", "minimum": 0},
        "word_delta_pct": {"type": "number"},
        "genre_fit_ok": {"type": "boolean"},
        "redundancy_findings": {
            "type": "array",
            "items": {"type": "string"},
        },
        "trim_recommendations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "target_section", "change"],
                "properties": {
                    "id": {"type": "string", "pattern": "^V-[0-9]{2}$"},
                    "target_section": {"type": "string", "minLength": 1},
                    "change": {"type": "string", "minLength": 3},
                },
            },
        },
        "summary": {"type": "string", "minLength": 5},
    },
}

BEFORE_SCORECARD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["persona", "scores", "strengths", "gaps", "recommendations"],
    "properties": {
        "persona": {
            "type": "string",
            "enum": ALL_REVIEW_PERSONAS,
        },
        "scores": {
            "type": "array",
            "minItems": 3,
            "maxItems": 4,
            "items": {
                "type": "object",
                "required": ["param_id", "name", "score", "rationale"],
                "properties": {
                    "param_id": {"type": "integer", "minimum": 1, "maximum": 30},
                    "name": {"type": "string"},
                    "score": {"type": "number", "minimum": 0.0, "maximum": 10.0},
                    "rationale": {"type": "string"},
                },
            },
        },
        "strengths": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string"},
        },
        "gaps": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string"},
        },
        "pure_oss_audit": {"type": "string"},
        "philosophy_alignment_notes": {
            "type": "object",
            "properties": {
                "logic_and_emotion": {"type": "string"},
                "inner_architecture_and_presence": {"type": "string"},
                "engineers_philosophy_check": {"type": "string"},
                "interconnectivity_and_metadata": {"type": "string"},
                "sovereignty_and_connective_tissue": {"type": "string"},
            },
        },
        "review_followups": {
            "type": "array",
            "items": REVIEW_FOLLOWUP_SCHEMA,
        },
        "freshness_horizon": {
            "type": "string",
            "enum": ["6 months", "12 months", "evergreen"],
        },
        "visual_brief": VISUAL_BRIEF_SCHEMA,
        "fable_brief": FABLE_BRIEF_SCHEMA,
        "recommendations": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": [
                    "id",
                    "param_id",
                    "priority",
                    "target_section",
                    "change",
                    "invariant1_violation",
                ],
                "properties": {
                    "id": {"type": "string", "pattern": "^(R|S|A|G|O|H|D|E|V)-[0-9]{2}$"},
                    "param_id": {"type": "integer", "minimum": 1, "maximum": 30},
                    "priority": {
                        "type": "string",
                        "enum": ["Critical", "High", "Medium", "Low"],
                    },
                    "target_section": {"type": "string"},
                    "change": {"type": "string"},
                    "invariant1_violation": {"type": "boolean"},
                },
            },
        },
    },
}

REMEDIATION_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "article_path",
        "article_title",
        "date",
        "last_updated",
        "verdict_label",
        "verdict_summary",
        "alignment_status",
        "changelog_summary",
        "applied_recommendation_ids",
    ],
    "properties": {
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "article_title": {"type": "string"},
        "date": {"type": "string"},
        "last_updated": {"type": "string"},
        "verdict_label": {"type": "string"},
        "verdict_summary": {"type": "string"},
        "alignment_status": {"type": "string"},
        "changelog_summary": {"type": "string"},
        "applied_recommendation_ids": {
            "type": "array",
            "items": {"type": "string", "pattern": "^(R|S|A|G|O|H|D|E|V)-[0-9]{2}$"},
        },
        "generated_image_path": {"type": ["string", "null"]},
        "fable_included": {"type": "boolean"},
    },
}

AFTER_SCORECARD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "persona",
        "scores",
        "verified_improvements",
        "recommendation_outcomes",
    ],
    "properties": {
        "persona": {
            "type": "string",
            "enum": ALL_REVIEW_PERSONAS,
        },
        "scores": {
            "type": "array",
            "minItems": 3,
            "maxItems": 4,
            "items": {
                "type": "object",
                "required": ["param_id", "score", "key_improvement_applied"],
                "properties": {
                    "param_id": {"type": "integer", "minimum": 1, "maximum": 30},
                    "score": {"type": "number", "minimum": 0.0, "maximum": 10.0},
                    "key_improvement_applied": {"type": "string"},
                },
            },
        },
        "verified_improvements": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string"},
        },
        "review_followups": {
            "type": "array",
            "items": REVIEW_FOLLOWUP_SCHEMA,
        },
        "freshness_horizon": {
            "type": "string",
            "enum": ["6 months", "12 months", "evergreen"],
        },
        "recommendation_outcomes": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["id", "status", "article_section_updated"],
                "properties": {
                    "id": {"type": "string", "pattern": "^(R|S|A|G|O|H|D|E|V)-[0-9]{2}$"},
                    "status": {"type": "string", "enum": ["Applied", "Deferred"]},
                    "article_section_updated": {"type": "string"},
                },
            },
        },
    },
}

INDEX_HANDOFF_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["action", "article_path", "title", "date", "changelog_summary"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "string", "pattern": "^1\\.[0-9]+$"},
        "action": {
            "type": "string",
            "enum": ["Added", "Updated", "Simplified", "Reviewed & Updated", "Retired"],
        },
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "title": {"type": "string", "minLength": 1},
        "date": {"type": "string", "minLength": 1},
        "last_updated": {"type": "string", "minLength": 1},
        "changelog_summary": {"type": "string", "minLength": 1},
        "archive_path": {
            "type": "string",
            "pattern": "^archive/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "retired_date": {"type": "string", "minLength": 1},
        "retirement_reason": {"type": "string", "minLength": 1},
        "superseded_by": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "archived_review_path": {
            "type": "string",
            "pattern": "^archive/reviews/[a-z0-9-]+/[a-z0-9-]+-review\\.md$",
        },
        "review_move": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "report_path",
                "before_score",
                "after_score",
                "delta",
                "review_date",
            ],
            "properties": {
                "report_path": {
                    "type": "string",
                    "pattern": "^reviews/[a-z0-9-]+/[a-z0-9-]+-review\\.md$",
                },
                "before_score": {"type": "number", "minimum": 0.0, "maximum": 10.0},
                "after_score": {"type": "number", "minimum": 0.0, "maximum": 10.0},
                "delta": {"type": "string", "minLength": 1},
                "review_date": {"type": "string", "minLength": 1},
            },
        },
        "reciprocal_articles_touched": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "if": {
        "required": ["action"],
        "properties": {
            "action": {
                "type": "string",
                "enum": ["Updated", "Simplified", "Reviewed & Updated"],
            },
        },
    },
    "then": {
        "required": ["last_updated"],
    },
}

RETIREMENT_AUDIT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "article_path",
        "title",
        "date",
        "retirement_reason",
        "core_concepts",
        "inbound_article_links",
        "reading_trail_references",
        "has_review_report",
    ],
    "properties": {
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "title": {"type": "string"},
        "date": {"type": "string"},
        "retirement_reason": {"type": "string"},
        "core_concepts": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string"},
        },
        "oss_alignment_mapping": {
            "type": "array",
            "items": {"type": "string"},
        },
        "inbound_article_links": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
        "reading_trail_references": {
            "type": "array",
            "items": {"type": "string"},
        },
        "has_review_report": {"type": "boolean"},
        "review_report_path": {"type": "string"},
    },
}

RETIREMENT_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "action",
        "article_path",
        "archive_path",
        "title",
        "date",
        "retired_date",
        "retirement_reason",
        "changelog_summary",
    ],
    "properties": {
        "action": {
            "type": "string",
            "enum": ["Retired"],
        },
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "archive_path": {
            "type": "string",
            "pattern": "^archive/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "title": {"type": "string"},
        "date": {"type": "string"},
        "retired_date": {"type": "string"},
        "retirement_reason": {"type": "string"},
        "superseded_by": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "archived_review_path": {
            "type": "string",
            "pattern": "^archive/reviews/[a-z0-9-]+/[a-z0-9-]+-review\\.md$",
        },
        "changelog_summary": {"type": "string"},
        "reciprocal_articles_touched": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
    },
}

CONTENT_MUTATION_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["action", "article_path", "title", "date", "changelog_summary"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "string", "pattern": "^1\\.[0-9]+$"},
        "action": {
            "type": "string",
            "enum": ["Added", "Updated", "Simplified"],
        },
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "title": {"type": "string", "minLength": 1},
        "date": {"type": "string", "minLength": 1},
        "last_updated": {"type": "string", "minLength": 1},
        "changelog_summary": {"type": "string", "minLength": 1},
        "reciprocal_articles_touched": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
    },
}

IDEA_CATEGORIES: tuple[str, ...] = (
    "ai",
    "cloud-native",
    "design",
    "devops",
    "distributed-systems",
    "environment",
    "frontend",
    "licensing",
    "philosophy",
    "testing",
    "tools",
    "travel",
)

IDEA_PILLARS: tuple[str, ...] = (
    "inner-architecture",
    "gaps-and-craft",
    "digital-sovereignty-oss",
    "pragmatic-resilience",
    "engineers-philosophy-critique",
)

IDEA_STATUSES: tuple[str, ...] = (
    "inbox",
    "incubating",
    "ready",
    "in_progress",
    "published",
    "parked",
    "merged",
    "rejected",
)

IDEA_ORIGINS: tuple[str, ...] = (
    "manual",
    "url",
    "garden_gap",
    "review_followup",
    "web_scout",
)

IDEA_EFFORTS: tuple[str, ...] = (
    "quick-seedling",
    "standard-essay",
    "deep-architecture",
)

IDEA_OSS_STATUSES: tuple[str, ...] = (
    "verified",
    "needs_check",
    "not_applicable",
    "blocked_proprietary",
)

IDEA_SCORE_WEIGHTS: dict[str, float] = {
    "garden_pillar_alignment": 0.20,
    "novelty_non_overlap": 0.20,
    "invariant1_oss_readiness": 0.15,
    "cross_link_trail_leverage": 0.15,
    "evergreen_durability": 0.15,
    "scope_source_readiness": 0.15,
}

_IDEA_SCORE_PROPERTIES: dict[str, Any] = {
    key: {"type": "number", "minimum": 0.0, "maximum": 10.0}
    for key in IDEA_SCORE_WEIGHTS
}

IDEA_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "id",
        "title",
        "proposed_slug",
        "proposed_category",
        "thesis",
        "angle",
        "origin",
        "source_urls",
        "outline_points",
        "related_articles",
        "requires_oss_mandate",
        "oss_compliance_status",
        "garden_pillars",
        "scores",
        "priority_score",
        "effort",
        "status",
        "created_date",
        "last_updated",
    ],
    "properties": {
        "id": {"type": "string", "pattern": "^IDEA-[0-9]{3,}$"},
        "title": {"type": "string", "minLength": 3},
        "proposed_slug": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
        "proposed_category": {"type": "string", "enum": list(IDEA_CATEGORIES)},
        "thesis": {"type": "string"},
        "angle": {"type": "string"},
        "origin": {"type": "string", "enum": list(IDEA_ORIGINS)},
        "source_urls": {"type": "array", "items": {"type": "string"}},
        "outline_points": {"type": "array", "items": {"type": "string"}},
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
            "items": {"type": "string", "enum": list(IDEA_PILLARS)},
        },
        "scores": {
            "type": "object",
            "properties": _IDEA_SCORE_PROPERTIES,
        },
        "priority_score": {"type": ["number", "null"], "minimum": 0.0, "maximum": 10.0},
        "effort": {"type": "string", "enum": list(IDEA_EFFORTS)},
        "status": {"type": "string", "enum": list(IDEA_STATUSES)},
        "created_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "last_updated": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "published_article_path": {
            "type": ["string", "null"],
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "disposition_reason": {"type": ["string", "null"]},
        "brief_path": {
            "type": ["string", "null"],
            "pattern": "^ideas/briefs/[a-z0-9]+(-[a-z0-9]+)*\\.md$",
        },
    },
}

IDEA_BACKLOG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["schema_version", "updated_date", "ready_queue_cap", "ideas"],
    "properties": {
        "schema_version": {"type": "integer", "minimum": 1},
        "updated_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "ready_queue_cap": {"type": "integer", "minimum": 1, "maximum": 50},
        "ideas": {"type": "array", "items": IDEA_ITEM_SCHEMA},
    },
}

IDEA_CANDIDATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "title",
        "proposed_slug",
        "proposed_category",
        "thesis",
        "angle",
        "origin",
        "source_urls",
        "outline_points",
        "related_articles",
        "requires_oss_mandate",
        "oss_compliance_status",
        "garden_pillars",
        "effort",
    ],
    "properties": {
        "title": {"type": "string", "minLength": 3},
        "proposed_slug": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
        "proposed_category": {"type": "string", "enum": list(IDEA_CATEGORIES)},
        "thesis": {"type": "string", "minLength": 10},
        "angle": {"type": "string", "minLength": 5},
        "origin": {"type": "string", "enum": list(IDEA_ORIGINS)},
        "source_urls": {"type": "array", "items": {"type": "string"}},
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
        "effort": {"type": "string", "enum": list(IDEA_EFFORTS)},
        "scores": {"type": "object", "properties": _IDEA_SCORE_PROPERTIES},
        "evidence_paths": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string"},
    },
}

IDEA_SCOUT_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["scout", "candidates", "notes"],
    "properties": {
        "scout": {"type": "string", "minLength": 2},
        "candidates": {"type": "array", "items": IDEA_CANDIDATE_SCHEMA},
        "notes": {"type": "array", "items": {"type": "string"}},
    },
}

IDEA_PICK_HANDOFF_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "idea_id",
        "title",
        "proposed_slug",
        "proposed_category",
        "thesis",
        "outline_points",
        "related_articles",
        "requires_oss_mandate",
        "source_urls",
    ],
    "properties": {
        "idea_id": {"type": "string", "pattern": "^IDEA-[0-9]{3,}$"},
        "title": {"type": "string", "minLength": 3},
        "proposed_slug": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
        "proposed_category": {"type": "string", "enum": list(IDEA_CATEGORIES)},
        "thesis": {"type": "string", "minLength": 10},
        "angle": {"type": "string"},
        "effort": {"type": "string", "enum": list(IDEA_EFFORTS)},
        "outline_points": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "related_articles": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
        "requires_oss_mandate": {"type": "boolean"},
        "source_urls": {"type": "array", "items": {"type": "string"}},
        "brief_path": {
            "type": ["string", "null"],
            "pattern": "^ideas/briefs/[a-z0-9]+(-[a-z0-9]+)*\\.md$",
        },
    },
}

TRIAGE_CATEGORIES: tuple[str, ...] = IDEA_CATEGORIES

TRIAGE_DISPOSITIONS: tuple[str, ...] = (
    "supersede",
    "archive",
    "consolidate",
    "rewrite",
    "metadata_hygiene",
    "exempt",
)

TRIAGE_STATUSES: tuple[str, ...] = (
    "detected",
    "triaged",
    "queued",
    "in_progress",
    "resolved",
    "exempt",
    "deferred",
)

TRIAGE_TARGET_SKILLS: tuple[str, ...] = (
    "retire_article",
    "review_article",
    "update_article",
    "simplify_article",
    "update_article + retire_article",
)

TRIAGE_SCORE_WEIGHTS: dict[str, float] = {
    "invariant1_oss_severity": 0.30,
    "structural_metadata_severity": 0.20,
    "overlap_redundancy": 0.20,
    "depth_durability_gap": 0.15,
    "blast_radius_visibility": 0.15,
}

_TRIAGE_SCORE_PROPERTIES: dict[str, Any] = {
    key: {"type": "number", "minimum": 0.0, "maximum": 10.0}
    for key in TRIAGE_SCORE_WEIGHTS
}

TRIAGE_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "id",
        "article_path",
        "title",
        "category",
        "word_count",
        "inbound_links",
        "disposition",
        "static_signals",
        "overlap_targets",
        "scores",
        "urgency_score",
        "recommended_action",
        "target_skill",
        "status",
        "content_sha256",
        "detected_date",
        "last_updated",
    ],
    "properties": {
        "id": {"type": "string", "pattern": "^TRIAGE-[0-9]{3,}$"},
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "title": {"type": "string", "minLength": 1},
        "category": {"type": "string", "enum": list(TRIAGE_CATEGORIES)},
        "word_count": {"type": "integer", "minimum": 0},
        "inbound_links": {"type": "integer", "minimum": 0},
        "disposition": {"type": "string", "enum": list(TRIAGE_DISPOSITIONS)},
        "static_signals": {
            "type": "array",
            "items": {"type": "string", "minLength": 1},
        },
        "overlap_targets": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
        "scores": {
            "type": "object",
            "properties": _TRIAGE_SCORE_PROPERTIES,
        },
        "urgency_score": {"type": ["number", "null"], "minimum": 0.0, "maximum": 10.0},
        "recommended_action": {"type": "string"},
        "recommended_replacement_slug": {
            "type": ["string", "null"],
            "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$",
        },
        "target_skill": {
            "type": ["string", "null"],
            "enum": [*TRIAGE_TARGET_SKILLS, None],
        },
        "status": {"type": "string", "enum": list(TRIAGE_STATUSES)},
        "content_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "detected_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "last_updated": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "resolved_date": {"type": ["string", "null"], "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "resolution_ref": {
            "type": ["string", "null"],
            "pattern": "^(articles|archive|reviews)/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "disposition_reason": {"type": ["string", "null"]},
    },
}

TRIAGE_QUEUE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["schema_version", "updated_date", "items"],
    "properties": {
        "schema_version": {"type": "integer", "minimum": 1},
        "updated_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "corpus_snapshot": {
            "type": "object",
            "properties": {
                "active_articles": {"type": "integer", "minimum": 0},
                "reviewed_articles": {"type": "integer", "minimum": 0},
                "archived_articles": {"type": "integer", "minimum": 0},
                "missing_related_articles": {"type": "integer", "minimum": 0},
            },
        },
        "items": {"type": "array", "items": TRIAGE_ITEM_SCHEMA},
        "related_articles_backlog": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "article_path",
                    "title",
                    "category",
                    "linked_triage_id",
                    "status",
                    "last_updated",
                ],
                "properties": {
                    "article_path": {
                        "type": "string",
                        "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
                    },
                    "title": {"type": "string", "minLength": 1},
                    "category": {"type": "string", "enum": list(TRIAGE_CATEGORIES)},
                    "linked_triage_id": {
                        "type": ["string", "null"],
                        "pattern": "^TRIAGE-[0-9]{3,}$",
                    },
                    "status": {"type": "string", "enum": ["pending", "resolved", "archived"]},
                    "last_updated": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                    "resolution_ref": {
                        "type": ["string", "null"],
                        "pattern": "^(articles|archive|reviews)/[a-z0-9-]+/[a-z0-9-]+\\.md$",
                    },
                },
            },
        },
    },
}

TRIAGE_VERDICT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "triage_id",
        "article_path",
        "disposition",
        "scores",
        "recommended_action",
        "disposition_reason",
    ],
    "properties": {
        "triage_id": {"type": "string", "pattern": "^TRIAGE-[0-9]{3,}$"},
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "disposition": {"type": "string", "enum": list(TRIAGE_DISPOSITIONS)},
        "scores": {
            "type": "object",
            "required": list(TRIAGE_SCORE_WEIGHTS.keys()),
            "properties": _TRIAGE_SCORE_PROPERTIES,
        },
        "recommended_action": {"type": "string", "minLength": 5},
        "disposition_reason": {"type": "string", "minLength": 5},
        "recommended_replacement_slug": {
            "type": ["string", "null"],
            "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$",
        },
        "overlap_targets": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
        "is_false_positive": {"type": "boolean"},
    },
}

TRIAGE_ANALYSIS_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["analyst", "verdicts", "notes"],
    "properties": {
        "analyst": {"type": "string", "minLength": 2},
        "verdicts": {"type": "array", "items": TRIAGE_VERDICT_SCHEMA},
        "notes": {"type": "array", "items": {"type": "string"}},
    },
}

TRIAGE_PICK_HANDOFF_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "triage_id",
        "article_path",
        "disposition",
        "target_skill",
        "execution_args",
        "urgency_score",
        "static_signals",
    ],
    "properties": {
        "triage_id": {"type": "string", "pattern": "^TRIAGE-[0-9]{3,}$"},
        "article_path": {
            "type": "string",
            "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
        },
        "disposition": {
            "type": "string",
            "enum": [d for d in TRIAGE_DISPOSITIONS if d != "exempt"],
        },
        "target_skill": {"type": "string", "enum": list(TRIAGE_TARGET_SKILLS)},
        "execution_args": {"type": "object"},
        "urgency_score": {"type": "number", "minimum": 0.0, "maximum": 10.0},
        "static_signals": {
            "type": "array",
            "items": {"type": "string", "minLength": 1},
        },
        "overlap_targets": {
            "type": "array",
            "items": {
                "type": "string",
                "pattern": "^articles/[a-z0-9-]+/[a-z0-9-]+\\.md$",
            },
        },
        "recommended_action": {"type": "string"},
    },
}

TRAILS_MANIFEST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["schema_version", "arcs", "trails"],
    "properties": {
        "schema_version": {"type": "integer", "minimum": 1},
        "arcs": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "title", "slug", "status", "thesis", "articles"],
                "properties": {
                    "id": {"type": "string", "pattern": "^ARC-[0-9]{2}$"},
                    "title": {"type": "string", "minLength": 1},
                    "slug": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
                    "status": {"type": "string", "enum": ["active", "incubating"]},
                    "thesis": {"type": "string", "minLength": 1},
                    "articles": {
                        "type": "array",
                        "minItems": 2,
                        "items": {
                            "type": "string",
                            "pattern": "^articles/[a-z0-9-]+/[a-z0-9]+(-[a-z0-9]+)*\\.md$",
                        },
                    },
                    "triage_dependencies": {
                        "type": "array",
                        "items": {"type": "string", "pattern": "^TRIAGE-[0-9]{3}$"},
                    },
                    "planned_idea_slots": {
                        "type": "array",
                        "items": {"type": "string", "pattern": "^IDEA-[0-9]{3}$"},
                    },
                },
            },
        },
        "trails": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "title", "status", "thesis", "audience", "arc_refs", "articles"],
                "properties": {
                    "id": {"type": "string", "pattern": "^TRAIL-[0-9]{2}$"},
                    "title": {"type": "string", "minLength": 1},
                    "status": {"type": "string", "enum": ["active", "incubating"]},
                    "thesis": {"type": "string", "minLength": 1},
                    "audience": {"type": "string", "minLength": 1},
                    "arc_refs": {
                        "type": "array",
                        "items": {"type": "string", "pattern": "^ARC-[0-9]{2}$"},
                    },
                    "articles": {
                        "type": "array",
                        "minItems": 4,
                        "items": {
                            "type": "string",
                            "pattern": "^articles/[a-z0-9-]+/[a-z0-9]+(-[a-z0-9]+)*\\.md$",
                        },
                    },
                    "triage_dependencies": {
                        "type": "array",
                        "items": {"type": "string", "pattern": "^TRIAGE-[0-9]{3}$"},
                    },
                    "planned_idea_slots": {
                        "type": "array",
                        "items": {"type": "string", "pattern": "^IDEA-[0-9]{3}$"},
                    },
                },
            },
        },
    },
}


class SchemaValidationError(ValueError):
    """Raised when a payload violates its JSON Schema contract."""


def _strip_code_blocks(markdown_text: str) -> str:
    """Strip line-anchored backtick and tilde fenced code blocks before regex scanning."""
    cleaned = re.sub(
        r"^[ \t]*`{3,}[^\n]*\n.*?^[ \t]*`{3,}[ \t]*$",
        "",
        markdown_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    return re.sub(
        r"^[ \t]*~{3,}[^\n]*\n.*?^[ \t]*~{3,}[ \t]*$",
        "",
        cleaned,
        flags=re.MULTILINE | re.DOTALL,
    )


def extract_markdown_links(markdown_text: str) -> set[str]:
    """Return all non-empty Markdown link targets outside fenced and inline code blocks."""
    cleaned = _strip_code_blocks(markdown_text)
    cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
    links: set[str] = set()
    for raw in re.findall(r"\[[^\]]*\]\(([^)]+)\)", cleaned):
        without_title = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", raw.strip())
        target = without_title.split("#", 1)[0].strip()
        if target:
            links.add(target)
    return links


def find_bare_urls(markdown_text: str) -> list[str]:
    """Return sorted unique bare http(s) URLs outside code blocks, inline code, links, and ref defs."""
    cleaned = _strip_code_blocks(markdown_text)
    cleaned = re.sub(r"(`+)(?!`)(?:(?!\1)[^\n])+\1", "", cleaned)
    cleaned = re.sub(r"^[ \t]*\[[^\]]+\]:\s*\S+.*$", "", cleaned, flags=re.MULTILINE)
    hits = [
        m.group(0).rstrip(".,;:")
        for m in re.finditer(r"""(?<![(\[<"'=])https?://[^\s)>]+""", cleaned)
    ]
    return sorted(set(hits))


def _normalize_heading_for_slug(heading: str) -> str:
    """Strip inline Markdown formatting before computing heading anchor slugs."""
    norm = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading.strip())
    norm = re.sub(r"[`*_]", "", norm)
    return norm.strip()


def find_broken_same_page_anchors(markdown_text: str) -> list[str]:
    """Return formatted errors for same-page #anchor links missing in GFM or Jekyll/Kramdown slug sets."""
    cleaned = _strip_code_blocks(markdown_text)
    cleaned = re.sub(r"(`+)(?!`)(?:(?!\1)[^\n])+\1", "", cleaned)
    headings = [
        _normalize_heading_for_slug(h)
        for h in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", cleaned, flags=re.MULTILINE)
    ]
    gfm_set = {
        re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", h.lower()))
        for h in headings
    }
    kr_set = {
        re.sub(r"-+", "-", re.sub(r"\s+", "-", re.sub(r"[^a-z0-9\s-]", "", h.lower()))).strip("-")
        for h in headings
    }
    issues: list[str] = []
    seen: set[str] = set()
    for m in re.finditer(r"\[[^\]]+\]\(#([^)]+)\)", cleaned):
        anchor = m.group(1).strip()
        if not anchor or anchor in seen:
            continue
        in_gfm = anchor in gfm_set
        in_kr = anchor in kr_set
        if not in_gfm or not in_kr:
            seen.add(anchor)
            if in_gfm and not in_kr:
                issues.append(
                    f"GFM/Kramdown-mismatched same-page anchor '#{anchor}' (GFM=True, Kramdown=False; avoid '&'/punctuation producing '--')."
                )
            else:
                issues.append(
                    f"Broken same-page anchor '#{anchor}' (GFM={in_gfm}, Kramdown={in_kr})."
                )
    return issues


def verify_article_mutation(
    before_text: str | None,
    after_text: str,
    action: str,
    enforce_link_retention: bool = True,
) -> dict[str, Any]:
    """Deterministically enforce Invariants 2-3 and zero-loss link retention on an article edit."""
    head_after = after_text[:2000]
    title_m = re.search(r"^#\s+(.+?)\s*$", head_after, flags=re.MULTILINE)
    if not title_m:
        raise SchemaValidationError("Article is missing a top-level '# Title' heading.")
    after_title = title_m.group(1).strip()

    after_date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head_after, flags=re.MULTILINE)
    if not after_date_m:
        raise SchemaValidationError("Article is missing required '**Date:** Month Day, Year' header.")
    after_date = after_date_m.group(1).strip()
    try:
        datetime.strptime(after_date, "%B %d, %Y")
    except ValueError as exc:
        raise SchemaValidationError(
            f"Invalid '**Date:**' format {after_date!r}; expected 'Month Day, Year'."
        ) from exc

    if before_text is not None:
        head_before = before_text[:2000]
        before_date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head_before, flags=re.MULTILINE)
        if before_date_m:
            before_date = before_date_m.group(1).strip()
            if after_date != before_date:
                raise SchemaValidationError(
                    f"Immutable '**Date:**' was altered: expected {before_date!r}, got {after_date!r}."
                )

    lu_m = re.search(r"^\*\*Last Updated:\*\*\s*(.+?)\s*$", head_after, flags=re.MULTILINE)
    after_last_updated = lu_m.group(1).strip() if lu_m else None
    if action in {"Updated", "Simplified", "Reviewed & Updated"}:
        if not after_last_updated:
            raise SchemaValidationError(
                f"Action {action!r} requires '**Last Updated:** Month Day, Year' directly beneath '**Date:**'."
            )
        try:
            datetime.strptime(after_last_updated, "%B %d, %Y")
        except ValueError as exc:
            raise SchemaValidationError(
                f"Invalid '**Last Updated:**' format {after_last_updated!r}; expected 'Month Day, Year'."
            ) from exc

    if action == "Reviewed & Updated":
        review_m = re.search(
            r"^\*\*Review:\*\*\s*\[[^\]]+\]\([^)]+-review\.md\)\s*$",
            head_after,
            flags=re.MULTILINE,
        )
        if not review_m:
            raise SchemaValidationError(
                "Action 'Reviewed & Updated' requires '**Review:** [Expert & Architecture Review Report](../../reviews/<category>/<slug>-review.md)'."
            )

    # Verify Invariant 3 bottom section ordering outside fenced code blocks.
    cleaned_for_headings = _strip_code_blocks(after_text)
    cl_m = re.search(r"^## Changelog\s*$", cleaned_for_headings, flags=re.MULTILINE)
    if not cl_m:
        raise SchemaValidationError("Article is missing required '## Changelog' section at the bottom.")

    after_cl = cleaned_for_headings[cl_m.end():]
    trailing_h2 = re.search(r"^##\s+(.+)$", after_cl, flags=re.MULTILINE)
    if trailing_h2:
        raise SchemaValidationError(
            f"'## Changelog' must be the bottom-most section, found '## {trailing_h2.group(1).strip()}' after it."
        )

    if not re.search(r"^\s*[-*]\s+\*\*[^*]+:\*\*\s+.+$", after_cl, flags=re.MULTILINE):
        raise SchemaValidationError("'## Changelog' must contain at least one '- **Mon DD, YYYY:** <summary>' entry.")

    rel_m = re.search(r"^## Related Articles\s*$", cleaned_for_headings, flags=re.MULTILINE)
    ref_m = re.search(r"^## References\s*$", cleaned_for_headings, flags=re.MULTILINE)
    if rel_m and rel_m.start() > cl_m.start():
        raise SchemaValidationError("'## Related Articles' must precede '## Changelog'.")
    if ref_m and ref_m.start() > cl_m.start():
        raise SchemaValidationError("'## References' must precede '## Changelog'.")
    if rel_m and ref_m and rel_m.start() > ref_m.start():
        raise SchemaValidationError("'## Related Articles' must precede '## References' per Invariant 3.")

    bare_urls = find_bare_urls(after_text)
    if bare_urls:
        raise SchemaValidationError(
            f"Bare URL(s) detected (use Markdown '[Title](https://...)' so Jekyll/Kramdown renders clickable links): {bare_urls}"
        )

    anchor_issues = find_broken_same_page_anchors(after_text)
    if anchor_issues:
        raise SchemaValidationError(
            f"Broken or GFM/Kramdown-mismatched same-page '#anchor' link(s): {anchor_issues}"
        )

    after_links = extract_markdown_links(after_text)
    dropped: list[str] = []
    if before_text is not None:
        before_links = extract_markdown_links(before_text)
        dropped = sorted(before_links - after_links)
        if enforce_link_retention and action in {"Simplified", "Updated"} and dropped:
            raise SchemaValidationError(
                f"Zero-loss link retention violated ({action}): dropped links {dropped}"
            )

    return {
        "title": after_title,
        "date": after_date,
        "last_updated": after_last_updated,
        "retained_links_count": len(after_links),
        "dropped_links": dropped,
    }


def verify_retirement_mutation(
    before_text: str,
    archived_text: str,
    archive_abs_path: os.PathLike[str] | str,
    original_abs_path: os.PathLike[str] | str,
    superseded_by_rel: str | None = None,
    repo_root: os.PathLike[str] | str | None = None,
) -> dict[str, Any]:
    """Deterministically enforce Invariant 5 on an archived article before index reconciliation."""
    orig_path = os.fspath(original_abs_path)
    arch_path = os.fspath(archive_abs_path)
    if os.path.exists(orig_path):
        raise SchemaValidationError(
            f"Original active article still exists on disk after retirement: {orig_path}"
        )
    if not os.path.isfile(arch_path):
        raise SchemaValidationError(
            f"Archived article missing on disk at expected path: {arch_path}"
        )

    head_before = before_text[:2000]
    head_arch = archived_text[:2500]

    title_m = re.search(r"^#\s+(.+?)\s*$", head_arch, flags=re.MULTILINE)
    if not title_m:
        raise SchemaValidationError("Archived article is missing a top-level '# Title' heading.")
    arch_title = title_m.group(1).strip()

    arch_date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head_arch, flags=re.MULTILINE)
    if not arch_date_m:
        raise SchemaValidationError("Archived article is missing immutable '**Date:** Month Day, Year' header.")
    arch_date = arch_date_m.group(1).strip()
    try:
        datetime.strptime(arch_date, "%B %d, %Y")
    except ValueError as exc:
        raise SchemaValidationError(
            f"Invalid archived '**Date:**' format {arch_date!r}; expected 'Month Day, Year'."
        ) from exc

    before_date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head_before, flags=re.MULTILINE)
    if before_date_m:
        before_date = before_date_m.group(1).strip()
        if arch_date != before_date:
            raise SchemaValidationError(
                f"Immutable '**Date:**' was altered during archival: expected {before_date!r}, got {arch_date!r}."
            )

    status_m = re.search(
        r"^\*\*Status:\*\*\s*(Retired \((?:Superseded|Archived)\))\s*$",
        head_arch,
        flags=re.MULTILINE,
    )
    if not status_m:
        raise SchemaValidationError(
            "Archived article must include '**Status:** Retired (Superseded)' or '**Status:** Retired (Archived)'."
        )
    arch_status = status_m.group(1).strip()

    retired_m = re.search(r"^\*\*Retired:\*\*\s*(.+?)\s*$", head_arch, flags=re.MULTILINE)
    if not retired_m:
        raise SchemaValidationError("Archived article is missing '**Retired:** Month Day, Year' header.")
    retired_date = retired_m.group(1).strip()
    try:
        datetime.strptime(retired_date, "%B %d, %Y")
    except ValueError as exc:
        raise SchemaValidationError(
            f"Invalid '**Retired:**' format {retired_date!r}; expected 'Month Day, Year'."
        ) from exc

    superseded_link: str | None = None
    sup_m = re.search(
        r"^\*\*Superseded By:\*\*\s*\[[^\]]+\]\(([^)]+\.md)\)\s*$",
        head_arch,
        flags=re.MULTILINE,
    )
    if superseded_by_rel:
        if arch_status != "Retired (Superseded)":
            raise SchemaValidationError(
                f"Superseded article must declare '**Status:** Retired (Superseded)', got {arch_status!r}."
            )
        if not sup_m:
            raise SchemaValidationError(
                "Superseded article must include '**Superseded By:** [Title](../../articles/<category>/<slug>.md)'."
            )
        superseded_link = sup_m.group(1).strip()
        resolved_sup = os.path.normpath(os.path.join(os.path.dirname(arch_path), superseded_link))
        expected_sup = (
            os.path.normpath(os.path.join(os.fspath(repo_root), superseded_by_rel))
            if repo_root is not None
            else os.path.normpath(superseded_by_rel)
        )
        if not os.path.isfile(resolved_sup):
            raise SchemaValidationError(
                f"'**Superseded By:**' target does not exist on disk: {superseded_link} -> {resolved_sup}"
            )
        if repo_root is not None and os.path.realpath(resolved_sup) != os.path.realpath(expected_sup):
            raise SchemaValidationError(
                f"'**Superseded By:**' resolves to {resolved_sup}, expected {expected_sup}"
            )

    if not re.search(r"^>\s*\*\*Archived:\*\*\s+.+$", head_arch, flags=re.MULTILINE):
        raise SchemaValidationError(
            "Archived article must include an archival notice blockquote ('> **Archived:** ...') beneath the header."
        )

    cleaned_for_headings = _strip_code_blocks(archived_text)
    cl_m = re.search(r"^## Changelog\s*$", cleaned_for_headings, flags=re.MULTILINE)
    if not cl_m:
        raise SchemaValidationError("Archived article is missing required '## Changelog' section at the bottom.")
    after_cl = cleaned_for_headings[cl_m.end():]
    trailing_h2 = re.search(r"^##\s+(.+)$", after_cl, flags=re.MULTILINE)
    if trailing_h2:
        raise SchemaValidationError(
            f"'## Changelog' must be the bottom-most section in archived file, found '## {trailing_h2.group(1).strip()}'."
        )
    if not re.search(r"^\s*[-*]\s+\*\*[^*]+:\*\*\s+.+$", after_cl, flags=re.MULTILINE):
        raise SchemaValidationError("Archived '## Changelog' must contain at least one '- **Mon DD, YYYY:** <summary>' entry.")

    arch_dir = os.path.dirname(arch_path)
    broken_links: list[str] = []
    for raw_link in sorted(extract_markdown_links(archived_text)):
        target = raw_link.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")) or not target.endswith(".md"):
            continue
        resolved = os.path.normpath(os.path.join(arch_dir, target))
        if not os.path.isfile(resolved):
            broken_links.append(f"{raw_link} -> {resolved}")
    if broken_links:
        raise SchemaValidationError(
            f"Archived article contains broken relative .md links: {broken_links}"
        )

    return {
        "title": arch_title,
        "date": arch_date,
        "status": arch_status,
        "retired_date": retired_date,
        "superseded_by_link": superseded_link,
    }


def _resolve_union_type(value: Any, allowed_types: list[str], path: str) -> str:
    """Select the matching Draft-07 type from a union list like ['string', 'null']."""
    if value is None:
        if "null" in allowed_types:
            return "null"
        raise SchemaValidationError(f"{path}: expected {allowed_types}, got NoneType")
    for candidate in allowed_types:
        if candidate == "object" and isinstance(value, dict):
            return candidate
        if candidate == "array" and isinstance(value, list):
            return candidate
        if candidate == "string" and isinstance(value, str):
            return candidate
        if candidate == "integer" and not isinstance(value, bool) and isinstance(value, int):
            return candidate
        if candidate == "number" and not isinstance(value, bool) and isinstance(value, (int, float)):
            return candidate
        if candidate == "boolean" and isinstance(value, bool):
            return candidate
    raise SchemaValidationError(f"{path}: value of type {type(value).__name__} does not match {allowed_types}")


SUPPORTED_SCHEMA_KEYWORDS: frozenset[str] = frozenset(
    {
        "$schema",
        "type",
        "required",
        "properties",
        "additionalProperties",
        "items",
        "minItems",
        "maxItems",
        "minLength",
        "enum",
        "pattern",
        "minimum",
        "maximum",
        "if",
        "then",
    }
)


def validate_against_schema(
    value: Any,
    schema: dict[str, Any],
    path: str = "$",
) -> None:
    """Validate a Python object against a strict Draft-07 JSON Schema subset."""
    unknown_kw = set(schema.keys()) - SUPPORTED_SCHEMA_KEYWORDS
    if unknown_kw:
        raise SchemaValidationError(
            f"{path}: unsupported schema keyword(s): {sorted(unknown_kw)}"
        )

    expected_type = schema.get("type")
    if isinstance(expected_type, list):
        expected_type = _resolve_union_type(value, expected_type, path)
        if expected_type == "null":
            return
    elif expected_type == "null":
        if value is not None:
            raise SchemaValidationError(f"{path}: expected null, got {type(value).__name__}")
        return

    if expected_type == "object" or (
        expected_type is None
        and isinstance(value, dict)
        and any(k in schema for k in ("required", "properties", "additionalProperties", "if"))
    ):
        if not isinstance(value, dict):
            raise SchemaValidationError(f"{path}: expected object, got {type(value).__name__}")
        for req in schema.get("required", []):
            if req not in value:
                raise SchemaValidationError(f"{path}: missing required key '{req}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra_keys = sorted(set(value.keys()) - set(props.keys()))
            if extra_keys:
                raise SchemaValidationError(
                    f"{path}: unexpected additional property/properties: {extra_keys}"
                )
        for key, prop_schema in props.items():
            if key in value:
                validate_against_schema(value[key], prop_schema, f"{path}.{key}")
        if "if" in schema and "then" in schema:
            if_matched = True
            try:
                validate_against_schema(value, schema["if"], path)
            except SchemaValidationError:
                if_matched = False
            if if_matched:
                validate_against_schema(value, schema["then"], path)
    elif expected_type == "array":
        if not isinstance(value, list):
            raise SchemaValidationError(f"{path}: expected array, got {type(value).__name__}")
        min_items = schema.get("minItems")
        max_items = schema.get("maxItems")
        if min_items is not None and len(value) < min_items:
            raise SchemaValidationError(f"{path}: expected at least {min_items} items, got {len(value)}")
        if max_items is not None and len(value) > max_items:
            raise SchemaValidationError(f"{path}: expected at most {max_items} items, got {len(value)}")
        item_schema = schema.get("items")
        if item_schema:
            for idx, item in enumerate(value):
                validate_against_schema(item, item_schema, f"{path}[{idx}]")
    elif expected_type == "string":
        if not isinstance(value, str):
            raise SchemaValidationError(f"{path}: expected string, got {type(value).__name__}")
        min_length = schema.get("minLength")
        if min_length is not None and len(value) < min_length:
            raise SchemaValidationError(f"{path}: string length {len(value)} < minLength {min_length}")
        if "enum" in schema and value not in schema["enum"]:
            raise SchemaValidationError(f"{path}: value {value!r} not in {schema['enum']}")
        pattern = schema.get("pattern")
        if pattern and not re.match(pattern, value):
            raise SchemaValidationError(f"{path}: value {value!r} does not match pattern {pattern!r}")
    elif expected_type == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise SchemaValidationError(f"{path}: expected integer, got {type(value).__name__}")
        if "minimum" in schema and value < schema["minimum"]:
            raise SchemaValidationError(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            raise SchemaValidationError(f"{path}: {value} > maximum {schema['maximum']}")
    elif expected_type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SchemaValidationError(f"{path}: expected number, got {type(value).__name__}")
        if "minimum" in schema and value < schema["minimum"]:
            raise SchemaValidationError(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            raise SchemaValidationError(f"{path}: {value} > maximum {schema['maximum']}")
    elif expected_type == "boolean":
        if not isinstance(value, bool):
            raise SchemaValidationError(f"{path}: expected boolean, got {type(value).__name__}")

    if "enum" in schema and value not in schema["enum"]:
        raise SchemaValidationError(f"{path}: value {value!r} not in {schema['enum']}")


def compute_idea_score(scores: dict[str, Any]) -> float:
    """Deterministically compute the weighted 0-10 priority score for an idea record."""
    if not isinstance(scores, dict):
        raise SchemaValidationError(f"scores: expected object, got {type(scores).__name__}")
    missing = [key for key in IDEA_SCORE_WEIGHTS if key not in scores]
    if missing:
        raise SchemaValidationError(f"scores: missing required rubric key(s): {missing}")
    extra = [key for key in scores if key not in IDEA_SCORE_WEIGHTS]
    if extra:
        raise SchemaValidationError(f"scores: unexpected rubric key(s): {extra}")

    total = 0.0
    for key, weight in IDEA_SCORE_WEIGHTS.items():
        val = scores[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise SchemaValidationError(f"scores.{key}: expected numeric score, got {type(val).__name__}")
        fval = float(val)
        if fval < 0.0 or fval > 10.0:
            raise SchemaValidationError(f"scores.{key}: score {fval} out of bounds [0.0, 10.0]")
        total += fval * weight
    return round(total, 1)


def validate_idea_item_invariants(item: dict[str, Any], path: str = "$.idea") -> None:
    """Validate an idea item against IDEA_ITEM_SCHEMA plus lifecycle & Invariant 1 rules."""
    validate_against_schema(item, IDEA_ITEM_SCHEMA, path)

    try:
        created_dt = datetime.strptime(item["created_date"], "%Y-%m-%d").date()
        updated_dt = datetime.strptime(item["last_updated"], "%Y-%m-%d").date()
    except ValueError as exc:
        raise SchemaValidationError(f"{path}: invalid ISO date: {exc}") from exc
    if updated_dt < created_dt:
        raise SchemaValidationError(
            f"{path}: last_updated ({item['last_updated']}) is earlier than created_date ({item['created_date']})"
        )

    scores = item["scores"]
    if scores:
        expected_score = compute_idea_score(scores)
        if item["priority_score"] is None:
            raise SchemaValidationError(f"{path}: priority_score must be populated when scores are present")
        if abs(round(float(item["priority_score"]), 1) - expected_score) > 1e-9:
            raise SchemaValidationError(
                f"{path}: priority_score {item['priority_score']} != deterministic compute_idea_score() {expected_score}"
            )

    status = item["status"]
    oss_status = item["oss_compliance_status"]
    requires_oss = item["requires_oss_mandate"]

    if status in {"ready", "in_progress"}:
        if oss_status == "blocked_proprietary":
            raise SchemaValidationError(
                f"{path}: status {status!r} cannot have oss_compliance_status='blocked_proprietary' (Invariant 1)"
            )
        if not scores or item["priority_score"] is None:
            raise SchemaValidationError(f"{path}: status {status!r} requires complete rubric scores and priority_score")
        if float(item["priority_score"]) < 7.5:
            raise SchemaValidationError(
                f"{path}: status {status!r} requires priority_score >= 7.5, got {item['priority_score']}"
            )
        if not item["thesis"].strip() or not item["outline_points"]:
            raise SchemaValidationError(f"{path}: status {status!r} requires non-empty thesis and outline_points")
        if requires_oss and oss_status != "verified":
            raise SchemaValidationError(
                f"{path}: requires_oss_mandate=True requires oss_compliance_status='verified' before entering {status!r}"
            )
        if not requires_oss and oss_status not in {"not_applicable", "verified"}:
            raise SchemaValidationError(
                f"{path}: oss_compliance_status must be 'not_applicable' or 'verified' for {status!r}, got {oss_status!r}"
            )

    if status == "published" and not item.get("published_article_path"):
        raise SchemaValidationError(f"{path}: status 'published' requires published_article_path")

    if status in {"parked", "merged", "rejected"}:
        reason = item.get("disposition_reason")
        if not reason or not str(reason).strip():
            raise SchemaValidationError(f"{path}: status {status!r} requires non-empty disposition_reason")


def compute_triage_score(scores: dict[str, Any]) -> float:
    """Deterministically compute the weighted 0-10 urgency score for a triage record."""
    if not isinstance(scores, dict):
        raise SchemaValidationError(f"scores: expected object, got {type(scores).__name__}")
    missing = [key for key in TRIAGE_SCORE_WEIGHTS if key not in scores]
    if missing:
        raise SchemaValidationError(f"scores: missing required triage key(s): {missing}")
    extra = [key for key in scores if key not in TRIAGE_SCORE_WEIGHTS]
    if extra:
        raise SchemaValidationError(f"scores: unexpected triage key(s): {extra}")

    total = 0.0
    for key, weight in TRIAGE_SCORE_WEIGHTS.items():
        val = scores[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise SchemaValidationError(f"scores.{key}: expected numeric score, got {type(val).__name__}")
        fval = float(val)
        if fval < 0.0 or fval > 10.0:
            raise SchemaValidationError(f"scores.{key}: score {fval} out of bounds [0.0, 10.0]")
        total += fval * weight
    return round(total, 1)


def validate_triage_item_invariants(item: dict[str, Any], path: str = "$.triage_item") -> None:
    """Validate a triage item against TRIAGE_ITEM_SCHEMA plus lifecycle & scoring invariants."""
    validate_against_schema(item, TRIAGE_ITEM_SCHEMA, path)

    try:
        detected_dt = datetime.strptime(item["detected_date"], "%Y-%m-%d").date()
        updated_dt = datetime.strptime(item["last_updated"], "%Y-%m-%d").date()
        resolved_raw = item.get("resolved_date")
        resolved_dt = datetime.strptime(resolved_raw, "%Y-%m-%d").date() if resolved_raw else None
    except ValueError as exc:
        raise SchemaValidationError(f"{path}: invalid ISO date: {exc}") from exc

    if updated_dt < detected_dt:
        raise SchemaValidationError(
            f"{path}: last_updated ({item['last_updated']}) is earlier than detected_date ({item['detected_date']})"
        )
    if resolved_dt is not None and resolved_dt < detected_dt:
        raise SchemaValidationError(
            f"{path}: resolved_date ({resolved_raw}) is earlier than detected_date ({item['detected_date']})"
        )

    expected_prefix = f"articles/{item['category']}/"
    if not item["article_path"].startswith(expected_prefix):
        raise SchemaValidationError(
            f"{path}: article_path {item['article_path']!r} does not match category prefix {expected_prefix!r}"
        )

    scores = item["scores"]
    if scores:
        expected_urgency = compute_triage_score(scores)
        if item["urgency_score"] is None:
            raise SchemaValidationError(f"{path}: urgency_score must be populated when scores are present")
        if abs(round(float(item["urgency_score"]), 1) - expected_urgency) > 1e-9:
            raise SchemaValidationError(
                f"{path}: urgency_score {item['urgency_score']} != deterministic compute_triage_score() {expected_urgency}"
            )

    status = item["status"]
    disposition = item["disposition"]

    if (status == "exempt") != (disposition == "exempt"):
        raise SchemaValidationError(
            f"{path}: status 'exempt' and disposition 'exempt' must match (got status={status!r}, disposition={disposition!r})"
        )

    if status == "resolved":
        if not item.get("resolved_date") or not item.get("resolution_ref"):
            raise SchemaValidationError(f"{path}: status 'resolved' requires resolved_date and resolution_ref")

    if status in {"exempt", "deferred"}:
        reason = item.get("disposition_reason")
        if not reason or not str(reason).strip():
            raise SchemaValidationError(f"{path}: status {status!r} requires non-empty disposition_reason")

    if status in {"queued", "in_progress"} and not item.get("target_skill"):
        raise SchemaValidationError(f"{path}: status {status!r} requires non-null target_skill")


def migrate_review_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize v1 philosophy_alignment_notes aliases to Dec 2026 keys without dropping legacy fields."""
    out = dict(payload)
    notes = out.get("philosophy_alignment_notes")
    if isinstance(notes, dict):
        migrated_notes = dict(notes)
        if (
            "logic_and_emotion" in migrated_notes
            and "inner_architecture_and_presence" not in migrated_notes
        ):
            migrated_notes["inner_architecture_and_presence"] = migrated_notes["logic_and_emotion"]
        if (
            "interconnectivity_and_metadata" in migrated_notes
            and "sovereignty_and_connective_tissue" not in migrated_notes
        ):
            migrated_notes["sovereignty_and_connective_tissue"] = migrated_notes[
                "interconnectivity_and_metadata"
            ]
        out["philosophy_alignment_notes"] = migrated_notes
    return out


def count_words(markdown_text: str) -> int:
    """Count prose/content words outside fenced code blocks."""
    cleaned = _strip_code_blocks(markdown_text)
    return len(re.findall(r"\b\w+\b", cleaned))


def check_liquid_safety(markdown_text: str) -> list[str]:
    """Verify Jekyll/GitHub Pages Liquid safety (Check 12 parity)."""
    findings: list[str] = []
    liquid_token_re = re.compile(r"\{%-?\s*(raw|endraw)\s*-?%\}|\{%|\{\{")
    in_raw = False
    raw_open_line = 0
    for m in liquid_token_re.finditer(markdown_text):
        line_no = markdown_text.count("\n", 0, m.start()) + 1
        tag_kind = m.group(1)
        if tag_kind == "raw":
            if in_raw:
                findings.append(f"Nested Liquid raw tag at line {line_no} (already opened at line {raw_open_line}).")
            else:
                in_raw = True
                raw_open_line = line_no
        elif tag_kind == "endraw":
            if not in_raw:
                findings.append(f"Unmatched Liquid endraw tag at line {line_no}.")
            else:
                in_raw = False
                raw_open_line = 0
        elif not in_raw:
            snippet = markdown_text[m.start() : m.start() + 30].replace("\n", " ")
            findings.append(f"Unguarded Liquid delimiter at line {line_no}: {snippet!r}.")
    if in_raw:
        findings.append(f"Unclosed Liquid raw tag opened at line {raw_open_line}.")
    return findings


def _count_fenced_code_blocks(markdown_text: str) -> tuple[int, bool, int]:
    """Count fenced code blocks and Mermaid diagram blocks."""
    blocks = re.findall(
        r"^[ \t]*(?:`{3,}|~{3,})([^\n]*)\n.*?^[ \t]*(?:`{3,}|~{3,})[ \t]*$",
        markdown_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    mermaid_count = sum(1 for lang in blocks if lang.strip().lower().startswith("mermaid"))
    return len(blocks), mermaid_count > 0, mermaid_count


def _extract_local_image_links(markdown_text: str) -> list[tuple[str, str]]:
    """Return (alt_text, target) pairs for non-remote Markdown image embeds outside code blocks."""
    cleaned = _strip_code_blocks(markdown_text)
    cleaned = re.sub(r"(`+)(?!`)(?:(?!\1)[^\n])+\1", "", cleaned)
    images: list[tuple[str, str]] = []
    for alt_raw, target_raw in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", cleaned):
        without_title = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", target_raw.strip())
        target = without_title.split("#", 1)[0].split("?", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "data:")):
            continue
        images.append((alt_raw.strip(), target))
    return images


_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def verify_image_asset(repo_root: Path | str, image_rel_path: str) -> dict[str, Any]:
    """Deterministically verify generated article PNG path safety, existence, non-zero size, and magic bytes."""
    if not isinstance(image_rel_path, str) or not re.match(
        r"^assets/images/[a-z0-9-]+/[a-z0-9-]+\.png$", image_rel_path
    ):
        raise SchemaValidationError(
            f"Generated image path must match 'assets/images/<category>/<kebab-case>.png', got: {image_rel_path!r}"
        )
    abs_path = safe_repo_path(repo_root, image_rel_path)
    if not abs_path.is_file():
        raise SchemaValidationError(f"Generated image file does not exist on disk: {image_rel_path}")
    size_bytes = abs_path.stat().st_size
    if size_bytes < len(_PNG_MAGIC):
        raise SchemaValidationError(f"Generated image file is empty or truncated ({size_bytes} bytes): {image_rel_path}")
    with abs_path.open("rb") as fh:
        header = fh.read(len(_PNG_MAGIC))
    if header != _PNG_MAGIC:
        raise SchemaValidationError(
            f"Generated image file does not start with valid PNG signature bytes: {image_rel_path}"
        )
    return {"image_path": image_rel_path, "size_bytes": size_bytes}


def _read_trails_membership(repo_root: Path, article_rel_path: str) -> list[str]:
    """Return sorted ARC-XX and TRAIL-XX IDs containing article_rel_path in articles/trails.json."""
    trails_path = repo_root / "articles" / "trails.json"
    if not trails_path.is_file():
        return []
    try:
        data = json.loads(trails_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    membership: list[str] = []
    for arc in data.get("arcs", []):
        if article_rel_path in arc.get("articles", []):
            membership.append(str(arc.get("id", "")))
    for trail in data.get("trails", []):
        if article_rel_path in trail.get("articles", []):
            membership.append(str(trail.get("id", "")))
    return sorted(m for m in membership if m)


def _detect_fable_structure(cleaned_headings: str) -> dict[str, bool]:
    """Detect opt-in fable/allegory headings and decoding bridge tables outside code blocks."""
    has_fable_heading = bool(
        re.search(r"^##\s+(?:The\s+)?Fable\b.*$", cleaned_headings, flags=re.MULTILINE | re.IGNORECASE)
    )
    has_moral_heading = bool(
        re.search(
            r"^###\s+(?:The\s+)?Moral(?:\s+of\s+the\s+Story)?\b.*$",
            cleaned_headings,
            flags=re.MULTILINE | re.IGNORECASE,
        )
    )
    has_decoding_bridge = bool(
        re.search(
            r"^###?\s+.*(?:Decoding|Mapping|Translating).*(?:Fable|Allegory|Story).*$",
            cleaned_headings,
            flags=re.MULTILINE | re.IGNORECASE,
        )
        or re.search(
            r"^\|\s*(?:Fable|Story|Allegory)\s+Element\b.*\|",
            cleaned_headings,
            flags=re.MULTILINE | re.IGNORECASE,
        )
    )
    return {
        "has_fable_heading": has_fable_heading,
        "has_moral_heading": has_moral_heading,
        "has_decoding_bridge": has_decoding_bridge,
    }


def run_preflight_gate(
    repo_root: Path | str,
    article_rel_path: str,
    *,
    archetype_override: str | None = None,
    roles_override: list[str] | None = None,
    check_post_review_headers: bool = False,
    expected_image_path: str | None = None,
    expect_fable_section: bool = False,
) -> dict[str, Any]:
    """Execute Stage 0 deterministic compliance checks, static signals, and archetype routing."""
    root = Path(repo_root)
    rel_norm = article_rel_path.strip().removeprefix("./")
    abs_article = safe_repo_path(root, rel_norm)
    if not abs_article.is_file():
        raise FileNotFoundError(f"Target article does not exist on disk: {abs_article}")

    m = re.match(r"^articles/([a-z0-9-]+)/([a-z0-9-]+)\.md$", rel_norm)
    if not m:
        raise SchemaValidationError(
            f"Article path must match Invariant 2 'articles/<category>/<kebab-case>.md', got {article_rel_path!r}"
        )
    category, slug = m.group(1), m.group(2)

    text = abs_article.read_text(encoding="utf-8")
    findings: list[str] = []

    head = text[:2500]
    if not re.search(r"^#\s+.+?$", head, flags=re.MULTILINE):
        findings.append("Missing top-level '# Title' heading.")

    date_m = re.search(r"^\*\*Date:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
    if not date_m:
        findings.append("Missing immutable '**Date:** Month Day, Year' header.")
    else:
        try:
            datetime.strptime(date_m.group(1).strip(), "%B %d, %Y")
        except ValueError:
            findings.append(f"Invalid '**Date:**' format {date_m.group(1).strip()!r}.")

    if check_post_review_headers:
        lu_m = re.search(r"^\*\*Last Updated:\*\*\s*(.+?)\s*$", head, flags=re.MULTILINE)
        if not lu_m:
            findings.append("Missing '**Last Updated:** Month Day, Year' header.")
        else:
            try:
                datetime.strptime(lu_m.group(1).strip(), "%B %d, %Y")
            except ValueError:
                findings.append(f"Invalid '**Last Updated:**' format {lu_m.group(1).strip()!r}.")
        if not re.search(
            r"^\*\*Review:\*\*\s*\[[^\]]+\]\([^)]+-review\.md\)\s*$",
            head,
            flags=re.MULTILINE,
        ):
            findings.append("Missing '**Review:** [Expert & Architecture Review Report](../../reviews/<category>/<slug>-review.md)' header.")

    cleaned_headings = _strip_code_blocks(text)
    cl_m = re.search(r"^## Changelog\s*$", cleaned_headings, flags=re.MULTILINE)
    rel_m = re.search(r"^## Related Articles\s*$", cleaned_headings, flags=re.MULTILINE)
    ref_m = re.search(r"^## References\s*$", cleaned_headings, flags=re.MULTILINE)
    if not cl_m:
        findings.append("Missing bottom '## Changelog' section.")
    else:
        after_cl = cleaned_headings[cl_m.end():]
        trailing_h2 = re.search(r"^##\s+(.+)$", after_cl, flags=re.MULTILINE)
        if trailing_h2:
            findings.append(
                f"'## Changelog' must be the bottom-most section (found '## {trailing_h2.group(1).strip()}' after it)."
            )
        if not re.search(r"^\s*[-*]\s+\*\*[^*]+:\*\*\s+.+$", after_cl, flags=re.MULTILINE):
            findings.append("'## Changelog' lacks a '- **Mon DD, YYYY:** <summary>' entry.")
        if rel_m and rel_m.start() > cl_m.start():
            findings.append("'## Related Articles' must precede '## Changelog'.")
        if ref_m and ref_m.start() > cl_m.start():
            findings.append("'## References' must precede '## Changelog'.")
    if rel_m and ref_m and rel_m.start() > ref_m.start():
        findings.append("'## Related Articles' must precede '## References' per Invariant 3.")

    findings.extend(check_liquid_safety(text))

    for bare_url in find_bare_urls(text):
        findings.append(
            f"Bare URL (use Markdown '[Title](url)' for Jekyll/Kramdown clickable links): {bare_url}"
        )
    findings.extend(find_broken_same_page_anchors(text))

    all_links = extract_markdown_links(text)
    article_dir = Path("articles") / category
    outbound_article_links: list[str] = []
    for link in sorted(all_links):
        if link.startswith(("http://", "https://", "mailto:")):
            continue
        norm_target = os.path.normpath(os.path.join(article_dir.as_posix(), link)).replace("\\", "/")
        if norm_target == "scratch" or norm_target.startswith("scratch/"):
            findings.append(f"Published article links into unvalidated scratch/ zone: {link}")
        if norm_target.startswith("articles/") and norm_target.endswith(".md") and norm_target != rel_norm:
            outbound_article_links.append(norm_target)

    related_count = 0
    if rel_m:
        rel_end = ref_m.start() if ref_m else (cl_m.start() if cl_m else len(cleaned_headings))
        rel_block = cleaned_headings[rel_m.end() : rel_end]
        related_count = len(re.findall(r"\[[^\]]+\]\([^)]+\.md(?:#[^)]+)?\)", rel_block))

    fenced_blocks, has_mermaid, mermaid_count = _count_fenced_code_blocks(text)
    raw_local_images = _extract_local_image_links(text)
    local_image_links_set: set[str] = set()
    root_resolved = root.resolve()
    embedded_images_by_norm: dict[str, list[str]] = {}
    for alt_text, raw_img_target in raw_local_images:
        norm_img = os.path.normpath(os.path.join(article_dir.as_posix(), raw_img_target)).replace("\\", "/")
        if norm_img == "scratch" or norm_img.startswith("scratch/"):
            findings.append(f"Published article embeds image from unvalidated scratch/ zone: {raw_img_target}")
            continue
        candidate_abs = (root_resolved / norm_img).resolve()
        if not candidate_abs.is_relative_to(root_resolved):
            findings.append(f"Published article embeds image escaping repository root: {raw_img_target}")
            continue
        local_image_links_set.add(norm_img)
        embedded_images_by_norm.setdefault(norm_img, []).append(alt_text)
        if not candidate_abs.is_file():
            findings.append(f"Broken local image embed in article: {raw_img_target} -> {norm_img}")
    local_image_links = sorted(local_image_links_set)
    has_generated_image = any(p.startswith("assets/images/") for p in local_image_links)

    if expected_image_path is not None:
        exp_norm = expected_image_path.strip().removeprefix("./").replace("\\", "/")
        try:
            verify_image_asset(root, exp_norm)
        except SchemaValidationError as exc:
            findings.append(str(exc))
        if exp_norm not in embedded_images_by_norm:
            findings.append(
                f"Expected generated content image '{exp_norm}' is not embedded in article Markdown."
            )
        elif not any(alt.strip() for alt in embedded_images_by_norm[exp_norm]):
            findings.append(
                f"Embedded generated content image '{exp_norm}' is missing accessible alt text."
            )
    fable_signals = _detect_fable_structure(cleaned_headings)
    if expect_fable_section:
        if not fable_signals["has_fable_heading"]:
            findings.append("Expected opt-in Reader Mode '## The Fable' section is missing.")
        if not fable_signals["has_moral_heading"]:
            findings.append("Expected '### The Moral of the Story' subsection under '## The Fable' is missing.")
        if not fable_signals["has_decoding_bridge"]:
            findings.append("Expected fable-to-concept decoding bridge (heading or mapping table) is missing.")

    prose_without_code = _strip_code_blocks(text)
    volatile_date_mentions = len(
        re.findall(r"\b(?:202[4-9]|203[0-5]|v?\d+\.\d+(?:\.\d+)?)\b", prose_without_code)
    )
    tool_signal_matches = re.findall(
        r"\b(?:Apache-2\.0|GPL-\d(?:\.\d)?(?:-or-later)?|LGPL-\d(?:\.\d)?(?:-or-later)?|"
        r"BSD-[23]-Clause|MIT\b|ISC\b|MPL-2\.0|SPDX|CLI|SDK|Docker|Kubernetes|Helm|"
        r"Prometheus|OpenTelemetry|OTLP|Terraform|PostgreSQL|Redis|Kafka|React|Neovim|"
        r"WezTerm|Python|Rust|Golang|OpenAPI|OAuth|OIDC|Cosign|TUF|OSTree|Flatpak|Nix)\b",
        prose_without_code,
    )
    software_tool_signals = len(tool_signal_matches)

    has_scope_note = SCOPE_LICENSING_NOTE_TEXT in text
    word_count = count_words(text)
    trails_membership = _read_trails_membership(root, rel_norm)

    if archetype_override is not None:
        if archetype_override not in ARCHETYPE_PROFILES:
            raise SchemaValidationError(
                f"Invalid archetype_override {archetype_override!r}; expected one of {list(ARCHETYPE_PROFILES.keys())}"
            )
        archetype = archetype_override
        archetype_reason = f"Explicit archetype override '{archetype_override}'."
    elif category == "licensing":
        archetype = "comparative-licensing"
        archetype_reason = "Category 'licensing' defaults to comparative-licensing."
    elif category in {"travel", "environment"}:
        archetype = "practical-field-guide"
        archetype_reason = f"Category '{category}' defaults to practical-field-guide."
    elif category == "philosophy":
        archetype = "reflective-philosophical"
        archetype_reason = "Category 'philosophy' defaults to reflective-philosophical."
    elif category == "design":
        if fenced_blocks >= 1 or software_tool_signals >= 2 or has_mermaid:
            archetype = "systems-tooling"
            archetype_reason = (
                f"Category 'design' classified as systems-tooling "
                f"(code_blocks={fenced_blocks}, tool_signals={software_tool_signals}, mermaid={has_mermaid})."
            )
        else:
            archetype = "reflective-philosophical"
            archetype_reason = "Category 'design' without heavy tooling signals defaults to reflective-philosophical."
    elif (
        ("vs" in slug.split("-") or "comparison" in slug or "licensing" in slug)
        and software_tool_signals >= 2
        and "|" in prose_without_code
    ):
        archetype = "comparative-licensing"
        archetype_reason = f"Category '{category}' matched comparative decision-matrix heuristics."
    else:
        archetype = "systems-tooling"
        archetype_reason = f"Category '{category}' defaults to systems-tooling."

    profile = ARCHETYPE_PROFILES[archetype]
    non_mermaid_fenced_blocks = max(0, fenced_blocks - mermaid_count)
    requires_oss_mandate = bool(profile["requires_oss_default"]) or (
        non_mermaid_fenced_blocks >= 2 or software_tool_signals >= 3
    )

    if roles_override is not None:
        cleaned_roles = [r.strip() for r in roles_override if r.strip()]
        if len(cleaned_roles) < 3 or len(cleaned_roles) > 4:
            raise SchemaValidationError(
                f"roles_override must select 3–4 roles, got {len(cleaned_roles)}: {cleaned_roles}"
            )
        if len(set(cleaned_roles)) != len(cleaned_roles):
            raise SchemaValidationError(f"roles_override contains duplicate roles: {cleaned_roles}")
        invalid_roles = [r for r in cleaned_roles if r not in V2_ROLE_SPECS]
        if invalid_roles:
            raise SchemaValidationError(f"Unknown v2 role(s) in roles_override: {invalid_roles}")
        active_roles = cleaned_roles
    else:
        active_roles = list(profile["roles"])
        if requires_oss_mandate and "OSS Licensing Auditor" not in active_roles:
            active_roles[-1] = "OSS Licensing Auditor"

    if requires_oss_mandate and not has_scope_note:
        findings.append("Missing verbatim Invariant 1 'Scope & Licensing Note' callout.")

    payload = {
        "schema_version": 1,
        "article_path": rel_norm,
        "category": category,
        "slug": slug,
        "word_count": word_count,
        "archetype": archetype,
        "archetype_reason": archetype_reason,
        "compliance_gate": "PASS" if not findings else "FAIL",
        "compliance_findings": findings,
        "requires_oss_mandate": requires_oss_mandate,
        "has_scope_licensing_note": has_scope_note,
        "active_roles": active_roles,
        "static_signals": {
            "fenced_code_blocks": fenced_blocks,
            "has_mermaid": has_mermaid,
            "mermaid_count": mermaid_count,
            "local_image_links": local_image_links,
            "has_generated_image": has_generated_image,
            "has_fable_section": fable_signals["has_fable_heading"],
            "has_references_section": bool(ref_m),
            "has_related_articles": bool(rel_m),
            "related_articles_count": related_count,
            "outbound_article_links": outbound_article_links,
            "trails_membership": trails_membership,
            "volatile_date_mentions": volatile_date_mentions,
            "software_tool_signals": software_tool_signals,
        },
    }
    validate_against_schema(payload, PREFLIGHT_GATE_SCHEMA, "preflight_gate")
    return payload


def format_delta(before: float, after: float) -> str:
    """Format a signed 1-decimal delta cleanly without -0.0 artifacts."""
    diff = round(after - before, 1)
    if abs(diff) < 1e-9:
        return "0.0"
    return f"{diff:+.1f}"


def _index_persona_payloads(
    payloads: list[dict[str, Any]],
    schema: dict[str, Any],
    label: str,
    expected_order: list[str] | None = None,
    param_map: Mapping[str, tuple[int, ...]] | None = None,
) -> dict[str, dict[str, Any]]:
    order = expected_order if expected_order is not None else PERSONA_ORDER
    pmap: Mapping[str, tuple[int, ...]] = (
        param_map if param_map is not None else PERSONA_PARAM_IDS
    )
    by_persona: dict[str, dict[str, Any]] = {}
    for raw_payload in payloads:
        payload = migrate_review_payload(raw_payload)
        validate_against_schema(payload, schema, label)
        persona = payload["persona"]
        if persona in by_persona:
            raise SchemaValidationError(f"{label}: duplicate persona {persona!r}")
        if persona not in pmap:
            raise SchemaValidationError(f"{label}: unexpected persona {persona!r} for expected {order}")
        expected_ids = set(pmap[persona])
        actual_ids = {item["param_id"] for item in payload["scores"]}
        if actual_ids != expected_ids:
            raise SchemaValidationError(
                f"{label}.{persona}: expected param_ids {sorted(expected_ids)}, got {sorted(actual_ids)}"
            )
        by_persona[persona] = payload
    missing = [p for p in order if p not in by_persona]
    if missing:
        raise SchemaValidationError(f"{label}: missing personas {missing}")
    return by_persona


def compute_scorecard(
    before_list: list[dict[str, Any]],
    after_list: list[dict[str, Any]],
    *,
    active_roles: list[str] | None = None,
    post_compliance_gate: str | None = None,
    subtractor_audit: dict[str, Any] | None = None,
    enable_web_verification: bool = False,
    rubric_version: str | None = None,
) -> dict[str, Any]:
    """Validate Stage 1/Stage 4 payloads, enforce anti-inflation & ceiling clamps,
    and deterministically compute parameter rows, sub-averages, composite scores, and deltas.
    """
    before_personas = {p.get("persona") for p in before_list if isinstance(p, dict)}
    is_v2 = bool(
        rubric_version == RUBRIC_VERSION
        or active_roles is not None
        or post_compliance_gate is not None
        or subtractor_audit is not None
        or (before_personas and before_personas != set(PERSONA_ORDER))
    )

    param_map: Mapping[str, tuple[int, ...]]
    if is_v2:
        roles_order = list(active_roles) if active_roles else [p["persona"] for p in before_list]
        for role in roles_order:
            if role not in V2_ROLE_SPECS:
                raise SchemaValidationError(f"Unknown v2 review role: {role!r}")
        param_map = {
            role: tuple(V2_ROLE_SPECS[role]["param_ids"]) for role in roles_order
        }
        param_names = V2_PARAMETER_NAMES
        resolved_version = RUBRIC_VERSION
    else:
        roles_order = list(PERSONA_ORDER)
        param_map = PERSONA_PARAM_IDS
        param_names = PARAMETER_NAMES
        resolved_version = "1.0"

    before_by_persona = _index_persona_payloads(
        before_list, BEFORE_SCORECARD_SCHEMA, "before", expected_order=roles_order, param_map=param_map
    )
    after_by_persona = _index_persona_payloads(
        after_list, AFTER_SCORECARD_SCHEMA, "after", expected_order=roles_order, param_map=param_map
    )

    outcome_by_id: dict[str, dict[str, str]] = {}
    for persona in roles_order:
        for outcome in after_by_persona[persona]["recommendation_outcomes"]:
            outcome_by_id[outcome["id"]] = outcome

    all_param_ids = [pid for persona in roles_order for pid in param_map[persona]]
    recs_by_param: dict[int, list[dict[str, Any]]] = {pid: [] for pid in all_param_ids}
    all_recommendations: list[dict[str, Any]] = []
    for persona in roles_order:
        for rec in before_by_persona[persona]["recommendations"]:
            pid = rec["param_id"]
            if pid not in recs_by_param:
                recs_by_param[pid] = []
            recs_by_param[pid].append(rec)
            all_recommendations.append({"persona": persona, **rec})

    parameters: list[dict[str, Any]] = []
    persona_summaries: dict[str, dict[str, Any]] = {}
    anti_inflation_clamps: list[dict[str, Any]] = []
    ceiling_gates_triggered: list[str] = []

    bloat_active = bool(subtractor_audit and subtractor_audit.get("bloat_flag"))
    if bloat_active:
        ceiling_gates_triggered.append(
            "Stage 3.5 Subtractor bloat_flag=true: Reader Mode Params 1–2 capped <= 8.0 and Overall After capped <= 8.5."
        )

    for persona in roles_order:
        before_scores = {s["param_id"]: s for s in before_by_persona[persona]["scores"]}
        after_scores = {s["param_id"]: s for s in after_by_persona[persona]["scores"]}

        p_before_vals: list[float] = []
        p_after_vals: list[float] = []

        for pid in param_map[persona]:
            b_val = round(float(before_scores[pid]["score"]), 1)
            raw_a_val = round(float(after_scores[pid]["score"]), 1)
            a_val = raw_a_val
            clamp_notes: list[str] = []

            param_recs = recs_by_param.get(pid, [])
            if param_recs:
                statuses = [
                    outcome_by_id.get(r["id"], {}).get("status", "Deferred")
                    for r in param_recs
                ]
                if all(st == "Deferred" for st in statuses) and a_val > b_val:
                    a_val = b_val
                    clamp_notes.append("Score held at Before baseline: linked recommendations Deferred.")
                    anti_inflation_clamps.append(
                        {
                            "param_id": pid,
                            "persona": persona,
                            "raw_after": raw_a_val,
                            "clamped_after": a_val,
                            "reason": "All Stage 1 recommendations for parameter remained Deferred.",
                        }
                    )

            if is_v2 and pid == 30 and not enable_web_verification and a_val > 9.0:
                prev_val = a_val
                a_val = 9.0
                clamp_notes.append("Capped <= 9.0 in offline verification mode.")
                anti_inflation_clamps.append(
                    {
                        "param_id": pid,
                        "persona": persona,
                        "raw_after": prev_val,
                        "clamped_after": a_val,
                        "reason": "Offline verification mode caps Param 30 at <= 9.0.",
                    }
                )
                if "Offline Param 30 citation cap <= 9.0." not in ceiling_gates_triggered:
                    ceiling_gates_triggered.append("Offline Param 30 citation cap <= 9.0.")

            if bloat_active and pid in {1, 2} and a_val > 8.0:
                prev_val = a_val
                a_val = 8.0
                clamp_notes.append("Capped <= 8.0 due to Stage 3.5 Subtractor bloat_flag.")
                anti_inflation_clamps.append(
                    {
                        "param_id": pid,
                        "persona": persona,
                        "raw_after": prev_val,
                        "clamped_after": a_val,
                        "reason": "Stage 3.5 Subtractor bloat_flag=true caps Reader Mode Params 1–2 at <= 8.0.",
                    }
                )

            p_before_vals.append(b_val)
            p_after_vals.append(a_val)
            improvement_note = after_scores[pid]["key_improvement_applied"].strip()
            if clamp_notes:
                improvement_note = f"{improvement_note} *({' '.join(clamp_notes)})*"

            parameters.append(
                {
                    "param_id": pid,
                    "persona": persona,
                    "name": param_names[pid],
                    "before": b_val,
                    "after": a_val,
                    "delta": format_delta(b_val, a_val),
                    "key_improvement": improvement_note,
                    "rationale": before_scores[pid]["rationale"].strip(),
                }
            )

        sub_before = round(sum(p_before_vals) / float(len(p_before_vals)), 1)
        sub_after = round(sum(p_after_vals) / float(len(p_after_vals)), 1)
        persona_summaries[persona] = {
            "before": sub_before,
            "after": sub_after,
            "delta": format_delta(sub_before, sub_after),
        }

    overall_before = round(sum(row["before"] for row in parameters) / float(len(parameters)), 1)
    overall_after = round(sum(row["after"] for row in parameters) / float(len(parameters)), 1)

    if bloat_active and overall_after > 8.5:
        anti_inflation_clamps.append(
            {
                "param_id": 0,
                "persona": "Overall",
                "raw_after": overall_after,
                "clamped_after": 8.5,
                "reason": "Stage 3.5 Subtractor bloat_flag=true caps Overall After at <= 8.5.",
            }
        )
        overall_after = 8.5

    if is_v2 and "Devil's Advocate" in before_by_persona:
        da_deferred_high = [
            rec
            for rec in before_by_persona["Devil's Advocate"]["recommendations"]
            if rec["priority"] in {"Critical", "High"}
            and outcome_by_id.get(rec["id"], {}).get("status", "Deferred") == "Deferred"
        ]
        if da_deferred_high:
            ceiling_gates_triggered.append(
                "Deferred Critical/High Devil's Advocate finding: Overall After capped <= 8.5."
            )
            if overall_after > 8.5:
                anti_inflation_clamps.append(
                    {
                        "param_id": 0,
                        "persona": "Devil's Advocate",
                        "raw_after": overall_after,
                        "clamped_after": 8.5,
                        "reason": "Deferred Critical/High Devil's Advocate finding caps Overall After at <= 8.5.",
                    }
                )
                overall_after = 8.5

    if is_v2 and post_compliance_gate == "FAIL":
        ceiling_gates_triggered.append(
            "Stage 0/4 Compliance Gate FAIL: Overall After capped <= 6.9."
        )
        if overall_after > 6.9:
            anti_inflation_clamps.append(
                {
                    "param_id": 0,
                    "persona": "Compliance Gate",
                    "raw_after": overall_after,
                    "clamped_after": 6.9,
                    "reason": "Compliance Gate FAIL caps Overall After at <= 6.9.",
                }
            )
            overall_after = 6.9

    priority_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    execution_log: list[dict[str, str]] = []
    for rec in sorted(all_recommendations, key=lambda r: (priority_rank.get(r["priority"], 9), r["id"])):
        outcome = outcome_by_id.get(rec["id"], {})
        execution_log.append(
            {
                "id": rec["id"],
                "persona": rec["persona"],
                "priority": rec["priority"],
                "change": rec["change"],
                "status": outcome.get("status", "Deferred"),
                "article_section_updated": outcome.get("article_section_updated", rec["target_section"]),
            }
        )

    review_followups: list[dict[str, Any]] = []
    freshness_horizon: str | None = None
    for persona in roles_order:
        for src in (before_by_persona[persona], after_by_persona[persona]):
            for item in src.get("review_followups", []):
                if item not in review_followups:
                    review_followups.append(item)
            if src.get("freshness_horizon"):
                freshness_horizon = str(src["freshness_horizon"])

    return {
        "rubric_version": resolved_version,
        "active_roles": roles_order,
        "parameters": parameters,
        "persona_summaries": persona_summaries,
        "overall": {
            "before": overall_before,
            "after": overall_after,
            "delta": format_delta(overall_before, overall_after),
        },
        "before_by_persona": before_by_persona,
        "after_by_persona": after_by_persona,
        "execution_log": execution_log,
        "anti_inflation_clamps": anti_inflation_clamps,
        "ceiling_gates_triggered": ceiling_gates_triggered,
        "review_followups": review_followups,
        "freshness_horizon": freshness_horizon,
    }


def _escape_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def render_review_report(
    article_title: str,
    category: str,
    slug: str,
    review_date: str,
    remediation: dict[str, Any],
    scorecard: dict[str, Any],
) -> str:
    """Render reviews/<category>/<slug>-review.md matching report-template.md and Check 7."""
    validate_against_schema(remediation, REMEDIATION_RESULT_SCHEMA, "remediation")

    overall = scorecard["overall"]
    ps = scorecard["persona_summaries"]
    before_by_p = scorecard["before_by_persona"]
    after_by_p = scorecard["after_by_persona"]

    lines: list[str] = [
        f"# Verification & Review Report: {article_title}",
        "",
        f"**Target Article:** [{article_title}](../../articles/{category}/{slug}.md)",
        f"**Category:** `{category}`",
        f"**Review Date:** {review_date}",
        f"**Overall Score:** `{overall['before']:.1f} / 10` (Before) → `{overall['after']:.1f} / 10` (After) | **Delta:** `{overall['delta']}`",
        "",
        "---",
        "",
        "## 1. Executive Summary & Architectural Verdict",
        "",
        f"* **Verdict:** `{remediation['verdict_label']}` — {remediation['verdict_summary']}",
        f"* **Repo Concept Alignment Status:** `{remediation['alignment_status']}` with the *ThoughtsInWords* philosophy and Digital Garden model.",
        "* **Sub-Scores Summary:**",
        f"  * **Reader Mode:** `{ps['Reader Mode']['before']:.1f} / 10` → `{ps['Reader Mode']['after']:.1f} / 10` (`{ps['Reader Mode']['delta']}`)",
        f"  * **Subject Matter Expert (SME):** `{ps['Subject Expert']['before']:.1f} / 10` → `{ps['Subject Expert']['after']:.1f} / 10` (`{ps['Subject Expert']['delta']}`)",
        f"  * **Technical Architect & Repo Concept:** `{ps['Technical Architect']['before']:.1f} / 10` → `{ps['Technical Architect']['after']:.1f} / 10` (`{ps['Technical Architect']['delta']}`)",
        "",
        "---",
        "",
        "## 2. Before vs. After Scorecard (0–10)",
        "",
        "| Persona Lens | # | Parameter | Before (0–10) | After (0–10) | Delta | Key Improvement Applied |",
        "| :--- | :-: | :--- | :---: | :---: | :---: | :--- |",
    ]

    for persona in PERSONA_ORDER:
        p_rows = [r for r in scorecard["parameters"] if r["persona"] == persona]
        for row in p_rows:
            lines.append(
                f"| **{persona}** | {row['param_id']} | {_escape_cell(row['name'])} | "
                f"{row['before']:.1f} | {row['after']:.1f} | {row['delta']} | "
                f"{_escape_cell(row['key_improvement'])} |"
            )
        sub = ps[persona]
        lines.append(
            f"| **{persona}** | — | **{persona} Sub-Average** | "
            f"**{sub['before']:.1f}** | **{sub['after']:.1f}** | **{sub['delta']}** | — |"
        )

    lines.append(
        f"| **Composite** | **All** | **Overall Composite Score (0–10)** | "
        f"**{overall['before']:.1f}** | **{overall['after']:.1f}** | **{overall['delta']}** | "
        "**Verified via multi-persona schema re-evaluation & `verify_links.sh`** |"
    )

    # Section 3: Reader Mode Review
    rm_b = before_by_p["Reader Mode"]
    rm_a = after_by_p["Reader Mode"]
    lines.extend([
        "",
        "---",
        "",
        "## 3. Reader Mode Review",
        "",
        "### Initial Assessment (Before)",
        f"* **Strengths:** {'; '.join(rm_b['strengths'])}",
        f"* **Friction Points:** {'; '.join(rm_b['gaps'])}",
        "",
        "### Verified Improvements (After)",
    ])
    for item in rm_a["verified_improvements"]:
        lines.append(f"* {item}")

    # Section 4: Subject Matter Expert (SME) Review
    sme_b = before_by_p["Subject Expert"]
    sme_a = after_by_p["Subject Expert"]
    lines.extend([
        "",
        "---",
        "",
        "## 4. Subject Matter Expert (SME) Review",
        "",
        "### Initial Assessment (Before)",
        f"* **Technical Accuracy & Depth Check:** {'; '.join(sme_b['strengths'])}",
        f"* **Missing Edge Cases / Citations / Currency Gaps:** {'; '.join(sme_b['gaps'])}",
        "",
        "### Verified Improvements (After)",
    ])
    for item in sme_a["verified_improvements"]:
        lines.append(f"* {item}")

    # Section 5: Technical Architect & Repo Concept Review
    ta_b = before_by_p["Technical Architect"]
    ta_a = after_by_p["Technical Architect"]
    notes = ta_b.get("philosophy_alignment_notes", {})
    oss_audit = ta_b.get("pure_oss_audit") or "Audited against Invariant 1 (Pure Open-Source Systems Mandate & Scope & Licensing Note)."
    logic_emotion = notes.get("logic_and_emotion") or "; ".join(ta_b["strengths"])
    eng_check = notes.get("engineers_philosophy_check") or "; ".join(ta_b["gaps"])
    interconn = notes.get("interconnectivity_and_metadata") or "Verified ## Related Articles cross-links and Invariants 2–3 lifecycle metadata."

    lines.extend([
        "",
        "---",
        "",
        "## 5. Technical Architect & Repo Concept Review",
        "",
        "### Architecture & Trade-Off Verification",
        f"* **Solution Viability, NFRs & Failure Modes:** {'; '.join(ta_b['strengths'])}",
        f"* **Pure Open-Source Systems & Scope Note Audit:** {oss_audit}",
        "",
        "### ThoughtsInWords Concept & Philosophy Alignment",
        f"* **Logic & Emotion / Intellectual Humility:** {logic_emotion}",
        f"* **Engineer's Philosophy Pitfall Check (Anti-Oversimplification):** {eng_check}",
        f"* **Digital Garden Interconnectivity & Metadata Compliance:** {interconn}",
        "",
        "### Verified Improvements (After)",
    ])
    for item in ta_a["verified_improvements"]:
        lines.append(f"* {item}")

    # Section 6: Recommended Changes & Execution Log
    lines.extend([
        "",
        "---",
        "",
        "## 6. Recommended Changes & Execution Log",
        "",
        "| ID | Lens | Priority | Recommendation | Status | Article Section Updated |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for entry in scorecard["execution_log"]:
        lines.append(
            f"| `{entry['id']}` | {_escape_cell(entry['persona'])} | {entry['priority']} | "
            f"{_escape_cell(entry['change'])} | {entry['status']} | "
            f"{_escape_cell(entry['article_section_updated'])} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_review_report_v2(
    article_title: str,
    category: str,
    slug: str,
    review_date: str,
    remediation: dict[str, Any],
    scorecard: dict[str, Any],
    preflight: dict[str, Any],
    subtractor_audit: dict[str, Any] | None = None,
    post_compliance_gate: str | None = None,
    visual_asset: dict[str, Any] | None = None,
    post_mermaid_count: int | None = None,
    fable_included: bool = False,
) -> str:
    """Render Rubric v2.0 reviews/<category>/<slug>-review.md compatible with Dual-Format Check 7 and reconcile_indexes.py."""
    validate_against_schema(remediation, REMEDIATION_RESULT_SCHEMA, "remediation")
    validate_against_schema(preflight, PREFLIGHT_GATE_SCHEMA, "preflight")
    if subtractor_audit is not None:
        validate_against_schema(subtractor_audit, SUBTRACTOR_AUDIT_SCHEMA, "subtractor_audit")
    if visual_asset is not None:
        validate_against_schema(visual_asset, VISUAL_ASSET_RESULT_SCHEMA, "visual_asset")

    overall = scorecard["overall"]
    ps = scorecard["persona_summaries"]
    before_by_p = scorecard["before_by_persona"]
    after_by_p = scorecard["after_by_persona"]
    roles_order: list[str] = list(scorecard.get("active_roles") or preflight["active_roles"])
    compliance_status = post_compliance_gate or preflight["compliance_gate"]
    archetype = preflight["archetype"]
    ceiling_gates = scorecard.get("ceiling_gates_triggered", [])

    lines: list[str] = [
        f"# Verification & Review Report: {article_title}",
        "",
        f"**Target Article:** [{article_title}](../../articles/{category}/{slug}.md)",
        f"**Category:** `{category}`",
        f"**Review Date:** {review_date}",
        f"**Overall Score:** `{overall['before']:.1f} / 10` (Before) → `{overall['after']:.1f} / 10` (After) | **Delta:** `{overall['delta']}`",
        "**Rubric Version:** v2",
        f"**Archetype:** `{archetype}`",
        f"**Compliance Gate:** `{compliance_status}`",
        "",
        "---",
        "",
        "## 1. Executive Summary & Architectural Verdict",
        "",
        f"* **Verdict:** `{remediation['verdict_label']}` — {remediation['verdict_summary']}",
        f"* **Repo Concept Alignment Status:** `{remediation['alignment_status']}` with the *ThoughtsInWords* philosophy and Digital Garden model.",
        f"* **Archetype Routing:** `{archetype}` ({preflight['archetype_reason']})",
        "* **Sub-Scores Summary:**",
    ]
    for role in roles_order:
        sub = ps[role]
        lines.append(
            f"  * **{role}:** `{sub['before']:.1f} / 10` → `{sub['after']:.1f} / 10` (`{sub['delta']}`)"
        )
    if visual_asset is not None:
        mermaid_n = (
            post_mermaid_count
            if post_mermaid_count is not None
            else preflight["static_signals"]["mermaid_count"]
        )
        mermaid_label = "post-review" if post_mermaid_count is not None else "baseline"
        lines.append(
            f"* **Visual Assets (Reader Mode):** Generated content illustration "
            f"[`{visual_asset['image_path']}`](../../{visual_asset['image_path']}) placed at "
            f"`{visual_asset['placement_section']}` alongside `{mermaid_n}` Mermaid diagram(s) ({mermaid_label})."
        )
    if fable_included:
        lines.append(
            "* **Fable / Allegory Section (Reader Mode):** Included `## The Fable` + "
            "`### The Moral of the Story` + decoding bridge (benchmarked on `vendor-lock-in-fable.md`)."
        )
    if ceiling_gates:
        lines.append(f"* **Ceiling / Anti-Inflation Gates Triggered:** {'; '.join(ceiling_gates)}")

    lines.extend([
        "",
        "---",
        "",
        "## 2. Before vs. After Scorecard (0–10)",
        "",
        "| Role Lens | # | Parameter | Before (0–10) | After (0–10) | Delta | Key Improvement Applied |",
        "| :--- | :-: | :--- | :---: | :---: | :---: | :--- |",
    ])

    for role in roles_order:
        r_rows = [r for r in scorecard["parameters"] if r["persona"] == role]
        for row in r_rows:
            lines.append(
                f"| **{role}** | {row['param_id']} | {_escape_cell(row['name'])} | "
                f"{row['before']:.1f} | {row['after']:.1f} | {row['delta']} | "
                f"{_escape_cell(row['key_improvement'])} |"
            )
        sub = ps[role]
        lines.append(
            f"| **{role}** | — | **{role} Sub-Average** | "
            f"**{sub['before']:.1f}** | **{sub['after']:.1f}** | **{sub['delta']}** | — |"
        )

    lines.append(
        f"| **Composite** | **All** | **Overall Composite Score (0–10)** | "
        f"**{overall['before']:.1f}** | **{overall['after']:.1f}** | **{overall['delta']}** | "
        "**Verified via Rubric v2.0 archetype audit, Stage 0/3.5 gates & `verify_links.sh`** |"
    )

    sec_num = 3
    for role in roles_order:
        b_pay = before_by_p[role]
        a_pay = after_by_p[role]
        lines.extend([
            "",
            "---",
            "",
            f"## {sec_num}. {role} Review",
            "",
            "### Initial Assessment (Before)",
            f"* **Strengths:** {'; '.join(b_pay['strengths'])}",
            f"* **Gaps & Friction Points:** {'; '.join(b_pay['gaps'])}",
        ])
        if b_pay.get("pure_oss_audit"):
            lines.append(f"* **Pure Open-Source & Licensing Audit:** {b_pay['pure_oss_audit']}")
        notes = b_pay.get("philosophy_alignment_notes") or {}
        if notes:
            inner = notes.get("inner_architecture_and_presence") or notes.get("logic_and_emotion")
            eng = notes.get("engineers_philosophy_check")
            conn = notes.get("sovereignty_and_connective_tissue") or notes.get("interconnectivity_and_metadata")
            if inner:
                lines.append(f"* **Inner Architecture & Presence:** {inner}")
            if eng:
                lines.append(f"* **Engineer's Philosophy Anti-Oversimplification Check:** {eng}")
            if conn:
                lines.append(f"* **Sovereignty & Connective Tissue:** {conn}")
        lines.extend(["", "### Verified Improvements (After)"])
        for item in a_pay["verified_improvements"]:
            lines.append(f"* {item}")
        sec_num += 1

    lines.extend([
        "",
        "---",
        "",
        f"## {sec_num}. Stage 3.5: Voice, Concision & Anti-Bloat Audit",
        "",
    ])
    if subtractor_audit is not None:
        red_text = "; ".join(subtractor_audit["redundancy_findings"]) if subtractor_audit["redundancy_findings"] else "None"
        lines.extend([
            f"* **Bloat Flag:** `{str(subtractor_audit['bloat_flag']).lower()}` | **Genre Fit OK:** `{str(subtractor_audit['genre_fit_ok']).lower()}` | **Voice Preservation Score:** `{subtractor_audit['voice_preservation_score']:.1f} / 10`",
            f"* **Word Count Delta:** `{subtractor_audit['word_count_before']}` → `{subtractor_audit['word_count_after']}` (`{subtractor_audit['word_delta_pct']:+.1f}%`)",
            f"* **Redundancy Findings:** {red_text}",
            f"* **Editorial Summary:** {subtractor_audit['summary']}",
        ])
    else:
        lines.append("* **Status:** Skipped (`skip_subtractor=true`).")
    sec_num += 1

    signals = preflight["static_signals"]
    trails_text = ", ".join(signals["trails_membership"]) if signals["trails_membership"] else "Standalone (not yet in `articles/trails.json`)"
    horizon = scorecard.get("freshness_horizon") or "Not specified"
    followups = scorecard.get("review_followups", [])
    lines.extend([
        "",
        "---",
        "",
        f"## {sec_num}. Garden Cartographer & Follow-Up Signals",
        "",
        f"* **Stage 0 `articles/trails.json` Membership:** {trails_text}",
        f"* **Outbound Article Links / `## Related Articles`:** `{len(signals['outbound_article_links'])}` total outbound (`{signals['related_articles_count']}` in `## Related Articles`)",
        f"* **Declared Freshness Horizon:** `{horizon}`",
    ])
    if followups:
        lines.extend([
            "",
            "| Target Ledger | Suggested Target | Summary | Freshness Horizon |",
            "| :--- | :--- | :--- | :--- |",
        ])
        for fu in followups:
            fh = fu.get("freshness_horizon") or "—"
            lines.append(
                f"| `{fu['target_ledger']}` | `{_escape_cell(fu['suggested_target'])}` | "
                f"{_escape_cell(fu['summary'])} | `{_escape_cell(fh)}` |"
            )
    else:
        lines.append("* **Read-Only Ledger Follow-Ups:** None queued during this audit.")
    sec_num += 1

    lines.extend([
        "",
        "---",
        "",
        f"## {sec_num}. Recommended Changes & Execution Log",
        "",
        "| ID | Role | Priority | Recommendation | Status | Article Section Updated |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for entry in scorecard["execution_log"]:
        lines.append(
            f"| `{entry['id']}` | {_escape_cell(entry['persona'])} | {entry['priority']} | "
            f"{_escape_cell(entry['change'])} | {entry['status']} | "
            f"{_escape_cell(entry['article_section_updated'])} |"
        )
    lines.append("")
    return "\n".join(lines)


def _run_self_test() -> None:
    before_sample = [
        {
            "persona": "Reader Mode",
            "scores": [
                {"param_id": 1, "name": "Clarity", "score": 7.0, "rationale": "Good summary"},
                {"param_id": 2, "name": "Flow", "score": 7.5, "rationale": "Steady pacing"},
                {"param_id": 3, "name": "Visuals", "score": 6.5, "rationale": "Needs Mermaid diagram"},
                {"param_id": 4, "name": "Takeaway", "score": 7.0, "rationale": "Solid checklist"},
            ],
            "strengths": ["Clear opening hook"],
            "gaps": ["Missing architecture flow diagram"],
            "recommendations": [
                {
                    "id": "R-01",
                    "param_id": 3,
                    "priority": "High",
                    "target_section": "## Architecture",
                    "change": "Add Mermaid topology diagram",
                    "invariant1_violation": False,
                },
                {
                    "id": "R-02",
                    "param_id": 1,
                    "priority": "Low",
                    "target_section": "## Summary",
                    "change": "Tighten opening sentence",
                    "invariant1_violation": False,
                },
            ],
        },
        {
            "persona": "Subject Expert",
            "scores": [
                {"param_id": 5, "name": "Accuracy", "score": 8.0, "rationale": "Sound claims"},
                {"param_id": 6, "name": "Edge Cases", "score": 6.0, "rationale": "Missing timeout mode"},
                {"param_id": 7, "name": "Citations", "score": 7.5, "rationale": "Primary RFC linked"},
                {"param_id": 8, "name": "Currency", "score": 8.0, "rationale": "Up to date"},
            ],
            "strengths": ["Accurate RFC citations"],
            "gaps": ["Missing backpressure failure mode"],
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
        },
        {
            "persona": "Technical Architect",
            "scores": [
                {"param_id": 9, "name": "Trade-Offs", "score": 7.0, "rationale": "Open-core tool mentioned"},
                {"param_id": 10, "name": "Philosophy", "score": 8.0, "rationale": "Acknowledges legacy cost"},
                {"param_id": 11, "name": "Interconnectivity", "score": 7.0, "rationale": "Only 1 link"},
                {"param_id": 12, "name": "Lifecycle", "score": 7.0, "rationale": "Missing Scope Note"},
            ],
            "strengths": ["Candid migration cost framing"],
            "gaps": ["Included non-pure-OSS option and missing Scope & Licensing Note"],
            "pure_oss_audit": "Replaced open-core reference with pure Apache-2.0 engine and added Scope & Licensing Note.",
            "philosophy_alignment_notes": {
                "logic_and_emotion": "Balances latency metrics with operator cognitive load.",
                "engineers_philosophy_check": "Addresses team adoption friction realistically.",
                "interconnectivity_and_metadata": "Added 3 cross-category links and Review header.",
            },
            "recommendations": [
                {
                    "id": "A-01",
                    "param_id": 9,
                    "priority": "Critical",
                    "target_section": "## Comparison",
                    "change": "Replace open-core option with pure OSS equivalent",
                    "invariant1_violation": True,
                }
            ],
        },
    ]

    after_sample = [
        {
            "persona": "Reader Mode",
            "scores": [
                # param_id 1 had R-02 which is Deferred below -> must clamp from 8.0 back to 7.0!
                {"param_id": 1, "score": 8.0, "key_improvement_applied": "Attempted minor tightening"},
                {"param_id": 2, "score": 7.5, "key_improvement_applied": "Preserved steady pacing"},
                {"param_id": 3, "score": 8.5, "key_improvement_applied": "Added Mermaid topology diagram"},
                {"param_id": 4, "score": 7.0, "key_improvement_applied": "Checklist intact"},
            ],
            "verified_improvements": ["Added Mermaid architecture diagram in ## Architecture."],
            "recommendation_outcomes": [
                {"id": "R-01", "status": "Applied", "article_section_updated": "## Architecture"},
                {"id": "R-02", "status": "Deferred", "article_section_updated": "## Summary"},
            ],
        },
        {
            "persona": "Subject Expert",
            "scores": [
                {"param_id": 5, "score": 8.0, "key_improvement_applied": "Verified technical claims"},
                {"param_id": 6, "score": 8.5, "key_improvement_applied": "Added bounded queue backpressure analysis"},
                {"param_id": 7, "score": 7.5, "key_improvement_applied": "Preserved all primary citations"},
                {"param_id": 8, "score": 8.0, "key_improvement_applied": "Verified 2026 currency"},
            ],
            "verified_improvements": ["Documented bounded queue backpressure and drop thresholds."],
            "recommendation_outcomes": [
                {"id": "S-01", "status": "Applied", "article_section_updated": "## Failure Modes"},
            ],
        },
        {
            "persona": "Technical Architect",
            "scores": [
                {"param_id": 9, "score": 9.0, "key_improvement_applied": "Pure Apache-2.0 stack & trade-off bounds"},
                {"param_id": 10, "score": 8.0, "key_improvement_applied": "Preserved socio-technical nuance"},
                {"param_id": 11, "score": 8.0, "key_improvement_applied": "Added cross-category garden links"},
                {"param_id": 12, "score": 9.0, "key_improvement_applied": "Added Scope & Licensing Note and Review link"},
            ],
            "verified_improvements": ["Enforced Invariant 1 pure-OSS compliance and Scope & Licensing Note."],
            "recommendation_outcomes": [
                {"id": "A-01", "status": "Applied", "article_section_updated": "## Comparison"},
            ],
        },
    ]

    remediation_sample = {
        "article_path": "articles/devops/sample-article.md",
        "article_title": "Sample Architecture Article",
        "date": "November 18, 2026",
        "last_updated": "November 19, 2026",
        "verdict_label": "Production-Ready",
        "verdict_summary": "Resolved Invariant 1 licensing drift, added failure-mode boundaries, and improved visual scannability.",
        "alignment_status": "Partially Aligned → Aligned",
        "changelog_summary": "Applied multi-persona audit, pure-OSS replacements, and Mermaid topology.",
        "applied_recommendation_ids": ["R-01", "S-01", "A-01"],
    }

    handoff_sample = {
        "action": "Reviewed & Updated",
        "article_path": "articles/devops/sample-article.md",
        "title": "Sample Architecture Article",
        "date": "November 18, 2026",
        "last_updated": "November 19, 2026",
        "changelog_summary": remediation_sample["changelog_summary"],
        "review_move": {
            "report_path": "reviews/devops/sample-article-review.md",
            "before_score": 7.2,
            "after_score": 8.2,
            "delta": "+1.0",
            "review_date": "Nov 19, 2026",
        },
    }
    validate_against_schema(handoff_sample, INDEX_HANDOFF_SCHEMA, "handoff")

    result = compute_scorecard(before_sample, after_sample)
    # Verify anti-inflation clamp on param_id 1 (8.0 -> clamped to 7.0)
    p1 = next(r for r in result["parameters"] if r["param_id"] == 1)
    assert p1["after"] == 7.0, f"Expected param 1 clamped to 7.0, got {p1['after']}"
    assert len(result["anti_inflation_clamps"]) == 1

    # Reader Mode: before=(7+7.5+6.5+7)/4=7.0, after=(7+7.5+8.5+7)/4=7.5, delta=+0.5
    assert result["persona_summaries"]["Reader Mode"] == {"before": 7.0, "after": 7.5, "delta": "+0.5"}
    # SME: before=(8+6+7.5+8)/4=7.375->7.4, after=(8+8.5+7.5+8)/4=8.0, delta=+0.6
    assert result["persona_summaries"]["Subject Expert"] == {"before": 7.4, "after": 8.0, "delta": "+0.6"}
    # TA: before=(7+8+7+7)/4=7.25->7.2, after=(9+8+8+9)/4=8.5, delta=+1.3
    assert result["persona_summaries"]["Technical Architect"] == {"before": 7.2, "after": 8.5, "delta": "+1.3"}

    report_md = render_review_report(
        article_title="Sample Architecture Article",
        category="devops",
        slug="sample-article",
        review_date="November 19, 2026",
        remediation=remediation_sample,
        scorecard=result,
    )

    required_headings = [
        r"^## 2\. Before vs\. After Scorecard \(0[–-]10\)\s*$",
        r"^## 3\. Reader Mode Review\s*$",
        r"^## 4\. Subject Matter Expert \(SME\) Review\s*$",
        r"^## 5\. Technical Architect & Repo Concept Review\s*$",
    ]
    for pattern in required_headings:
        assert re.search(pattern, report_md, flags=re.MULTILINE), f"Missing required Check 7 heading: {pattern}"

    content_mutation_sample = {
        "action": "Updated",
        "article_path": "articles/devops/sample-article.md",
        "title": "Sample Architecture Article",
        "date": "November 18, 2026",
        "last_updated": "November 20, 2026",
        "changelog_summary": "Expanded failure-mode trade-offs and reciprocal links.",
        "reciprocal_articles_touched": ["articles/devops/sibling-article.md"],
    }
    validate_against_schema(content_mutation_sample, CONTENT_MUTATION_RESULT_SCHEMA, "content_mutation")

    before_md = (
        "# Sample Architecture Article\n\n"
        "**Date:** November 18, 2026\n\n"
        "Body with [RFC 9110](https://example.org/rfc9110) and [Sibling](sibling-article.md).\n\n"
        "## Related Articles\n\n"
        "- [Sibling](sibling-article.md) — context.\n\n"
        "## References\n\n"
        "- [RFC 9110](https://example.org/rfc9110)\n\n"
        "## Changelog\n\n"
        "- **Nov 18, 2026:** Initial publication.\n"
    )
    after_md_ok = (
        "# Sample Architecture Article\n\n"
        "**Date:** November 18, 2026\n"
        "**Last Updated:** November 20, 2026\n\n"
        "Body with [RFC 9110](https://example.org/rfc9110) and [Sibling](sibling-article.md).\n\n"
        "## Related Articles\n\n"
        "- [Sibling](sibling-article.md) — context.\n\n"
        "## References\n\n"
        "- [RFC 9110](https://example.org/rfc9110)\n\n"
        "## Changelog\n\n"
        "- **Nov 20, 2026:** Simplified structure.\n"
        "- **Nov 18, 2026:** Initial publication.\n"
    )
    assert extract_markdown_links(before_md) == {"https://example.org/rfc9110", "sibling-article.md"}
    gate_res = verify_article_mutation(before_md, after_md_ok, "Simplified", enforce_link_retention=True)
    assert gate_res["retained_links_count"] == 2 and gate_res["dropped_links"] == []

    # Negative check 1: altered immutable **Date:** must raise SchemaValidationError
    bad_date_md = after_md_ok.replace("**Date:** November 18, 2026", "**Date:** November 19, 2026")
    try:
        verify_article_mutation(before_md, bad_date_md, "Updated")
        raise AssertionError("Expected SchemaValidationError when immutable **Date:** was altered")
    except SchemaValidationError:
        pass

    # Negative check 2: dropped citation/link must raise SchemaValidationError
    dropped_link_md = after_md_ok.replace("[RFC 9110](https://example.org/rfc9110)", "RFC 9110")
    try:
        verify_article_mutation(before_md, dropped_link_md, "Simplified", enforce_link_retention=True)
        raise AssertionError("Expected SchemaValidationError when link was dropped")
    except SchemaValidationError:
        pass

    # Audit check: enforce_link_retention=False must surface dropped URLs in dropped_links without raising
    audit_gate = verify_article_mutation(before_md, dropped_link_md, "Updated", enforce_link_retention=False)
    assert audit_gate["dropped_links"] == ["https://example.org/rfc9110"], (
        f"Expected dropped URL in dropped_links audit field, got {audit_gate}"
    )

    # Verify retirement schemas & verify_retirement_mutation()
    retire_audit_sample = {
        "article_path": "articles/cloud-native/legacy-tool.md",
        "title": "Legacy Tool Overview",
        "date": "July 20, 2026",
        "retirement_reason": "Superseded by pure open-source replacement (Invariant 1).",
        "core_concepts": ["Ephemeral microVM isolation"],
        "oss_alignment_mapping": ["Proprietary sandbox -> Firecracker + Kata Containers"],
        "inbound_article_links": ["articles/cloud-native/sibling.md"],
        "reading_trail_references": ["Air-Gapped & Isolated Compute"],
        "has_review_report": False,
    }
    validate_against_schema(retire_audit_sample, RETIREMENT_AUDIT_SCHEMA, "retire_audit")

    retire_result_sample = {
        "action": "Retired",
        "article_path": "articles/cloud-native/legacy-tool.md",
        "archive_path": "archive/cloud-native/legacy-tool.md",
        "title": "Legacy Tool Overview",
        "date": "July 20, 2026",
        "retired_date": "December 3, 2026",
        "retirement_reason": "Superseded by pure open-source replacement.",
        "superseded_by": "articles/cloud-native/open-source-sandbox.md",
        "changelog_summary": "Retired proprietary article and superseded with pure open-source guide.",
        "reciprocal_articles_touched": ["articles/cloud-native/sibling.md"],
    }
    validate_against_schema(retire_result_sample, RETIREMENT_RESULT_SCHEMA, "retire_result")
    validate_against_schema(retire_result_sample, INDEX_HANDOFF_SCHEMA, "retire_handoff")

    import tempfile

    with tempfile.TemporaryDirectory() as tmp_retire:
        tmp_path = os.path.join(tmp_retire)
        os.makedirs(os.path.join(tmp_path, "articles", "cloud-native"), exist_ok=True)
        os.makedirs(os.path.join(tmp_path, "archive", "cloud-native"), exist_ok=True)
        rep_abs = os.path.join(tmp_path, "articles", "cloud-native", "open-source-sandbox.md")
        with open(rep_abs, "w", encoding="utf-8") as fh:
            fh.write("# Open-Source Sandbox\n\n**Date:** December 3, 2026\n")
        arch_abs = os.path.join(tmp_path, "archive", "cloud-native", "legacy-tool.md")
        orig_abs = os.path.join(tmp_path, "articles", "cloud-native", "legacy-tool.md")
        before_retire_md = "# Legacy Tool Overview\n\n**Date:** July 20, 2026\n\nBody.\n"
        archived_ok_md = (
            "# Legacy Tool Overview\n\n"
            "**Date:** July 20, 2026\n"
            "**Status:** Retired (Superseded)\n"
            "**Retired:** December 3, 2026\n"
            "**Superseded By:** [Open-Source Sandbox](../../articles/cloud-native/open-source-sandbox.md)\n\n"
            "> **Archived:** This article was retired for Invariant 1 pure open-source alignment.\n\n"
            "Body.\n\n"
            "## Changelog\n\n"
            "- **Dec 3, 2026:** Retired and archived; superseded by Open-Source Sandbox.\n"
            "- **Jul 20, 2026:** Initial publication.\n"
        )
        with open(arch_abs, "w", encoding="utf-8") as fh:
            fh.write(archived_ok_md)
        retire_gate = verify_retirement_mutation(
            before_retire_md,
            archived_ok_md,
            arch_abs,
            orig_abs,
            superseded_by_rel="articles/cloud-native/open-source-sandbox.md",
            repo_root=tmp_path,
        )
        assert retire_gate["status"] == "Retired (Superseded)"
        # Negative check: missing archival callout must fail
        try:
            verify_retirement_mutation(
                before_retire_md,
                archived_ok_md.replace("> **Archived:**", "Archived note:"),
                arch_abs,
                orig_abs,
                superseded_by_rel="articles/cloud-native/open-source-sandbox.md",
                repo_root=tmp_path,
            )
            raise AssertionError("Expected SchemaValidationError when archival callout is missing")
        except SchemaValidationError:
            pass

    ensure_dependencies(["json", "re"])
    ver_cmd = build_python_cmd("--version")
    assert ver_cmd[-2:] == ["-B", "--version"], f"Unexpected build_python_cmd: {ver_cmd}"
    ver_proc = subprocess.run(ver_cmd, env=get_uv_env(), capture_output=True, text=True, check=True)
    assert "Python" in (ver_proc.stdout or ver_proc.stderr)

    # Verify Phase 7 Idea Curation schemas, compute_idea_score(), and invariant gates
    sample_scores = {
        "garden_pillar_alignment": 9.0,
        "novelty_non_overlap": 8.5,
        "invariant1_oss_readiness": 10.0,
        "cross_link_trail_leverage": 8.0,
        "evergreen_durability": 9.0,
        "scope_source_readiness": 8.5,
    }
    computed_idea_score = compute_idea_score(sample_scores)
    # 9.0*0.2 + 8.5*0.2 + 10.0*0.15 + 8.0*0.15 + 9.0*0.15 + 8.5*0.15 = 1.8 + 1.7 + 1.5 + 1.2 + 1.35 + 1.275 = 8.825 -> 8.8
    assert computed_idea_score == 8.8, f"Expected 8.8, got {computed_idea_score}"

    idea_sample = {
        "id": "IDEA-001",
        "title": "Property-Based & Contract Testing for OpenAPI Specs",
        "proposed_slug": "property-based-contract-testing-openapi",
        "proposed_category": "testing",
        "thesis": "Combining OpenAPI schemas with pure OSS property-based fuzzing catches edge-case drift before integration suites run.",
        "angle": "Bridges the thin testing category with OpenAPI design-first architecture.",
        "origin": "garden_gap",
        "source_urls": ["https://schemathesis.io/"],
        "outline_points": [
            "Why static schema linting misses stateful contract violations",
            "Running Schemathesis & Hypothesis in air-gapped CI",
        ],
        "related_articles": ["articles/testing/balancing-reuse-vs-functional-steps.md"],
        "requires_oss_mandate": True,
        "oss_compliance_status": "verified",
        "garden_pillars": ["gaps-and-craft", "digital-sovereignty-oss"],
        "scores": sample_scores,
        "priority_score": computed_idea_score,
        "effort": "standard-essay",
        "status": "ready",
        "created_date": "2026-12-05",
        "last_updated": "2026-12-05",
        "published_article_path": None,
        "disposition_reason": None,
        "brief_path": None,
    }
    validate_idea_item_invariants(idea_sample)
    validate_against_schema(
        {
            "schema_version": 1,
            "updated_date": "2026-12-05",
            "ready_queue_cap": 15,
            "ideas": [idea_sample],
        },
        IDEA_BACKLOG_SCHEMA,
        "idea_backlog",
    )
    validate_against_schema(
        {
            "scout": "Garden Gap Analyst",
            "candidates": [
                {
                    "title": idea_sample["title"],
                    "proposed_slug": idea_sample["proposed_slug"],
                    "proposed_category": idea_sample["proposed_category"],
                    "thesis": idea_sample["thesis"],
                    "angle": idea_sample["angle"],
                    "origin": "garden_gap",
                    "source_urls": [],
                    "outline_points": idea_sample["outline_points"],
                    "related_articles": idea_sample["related_articles"],
                    "requires_oss_mandate": True,
                    "oss_compliance_status": "verified",
                    "garden_pillars": ["gaps-and-craft"],
                    "effort": "standard-essay",
                }
            ],
            "notes": ["Thin testing category candidate"],
        },
        IDEA_SCOUT_RESULT_SCHEMA,
        "idea_scout_result",
    )
    validate_against_schema(
        {
            "idea_id": "IDEA-001",
            "title": idea_sample["title"],
            "proposed_slug": idea_sample["proposed_slug"],
            "proposed_category": "testing",
            "thesis": idea_sample["thesis"],
            "outline_points": idea_sample["outline_points"],
            "related_articles": idea_sample["related_articles"],
            "requires_oss_mandate": True,
            "source_urls": [],
            "brief_path": None,
        },
        IDEA_PICK_HANDOFF_SCHEMA,
        "idea_pick_handoff",
    )

    # Negative check 3: proprietary/blocked idea cannot enter ready status (Invariant 1)
    bad_oss_idea = dict(idea_sample, oss_compliance_status="blocked_proprietary")
    try:
        validate_idea_item_invariants(bad_oss_idea)
        raise AssertionError("Expected SchemaValidationError when blocked_proprietary idea enters ready")
    except SchemaValidationError:
        pass

    # Negative check 4: mismatched priority_score must fail deterministic scoring check
    bad_score_idea = dict(idea_sample, priority_score=9.9)
    try:
        validate_idea_item_invariants(bad_score_idea)
        raise AssertionError("Expected SchemaValidationError on priority_score mismatch")
    except SchemaValidationError:
        pass

    # Negative check 5: published status without published_article_path must fail
    bad_pub_idea = dict(idea_sample, status="published", published_article_path=None)
    try:
        validate_idea_item_invariants(bad_pub_idea)
        raise AssertionError("Expected SchemaValidationError when published idea lacks published_article_path")
    except SchemaValidationError:
        pass

    # Verify Phase 8 Triage schemas, compute_triage_score(), and invariant gates
    triage_scores = {
        "invariant1_oss_severity": 9.5,
        "structural_metadata_severity": 4.0,
        "overlap_redundancy": 8.5,
        "depth_durability_gap": 7.5,
        "blast_radius_visibility": 7.0,
    }
    computed_triage = compute_triage_score(triage_scores)
    # 9.5*0.30 + 4.0*0.20 + 8.5*0.20 + 7.5*0.15 + 7.0*0.15 = 2.85 + 0.80 + 1.70 + 1.125 + 1.05 = 7.525 -> 7.5
    assert computed_triage == 7.5, f"Expected 7.5, got {computed_triage}"

    triage_item_sample = {
        "id": "TRIAGE-001",
        "article_path": "articles/ai/legacy-proprietary-guide.md",
        "title": "Legacy Proprietary Guide",
        "category": "ai",
        "word_count": 329,
        "inbound_links": 3,
        "disposition": "supersede",
        "static_signals": ["oss_core_violation", "thin_stub"],
        "overlap_targets": [],
        "scores": triage_scores,
        "urgency_score": computed_triage,
        "recommended_action": "Supersede with pure OSS replacement.",
        "recommended_replacement_slug": "open-source-replacement-guide",
        "target_skill": "retire_article",
        "status": "queued",
        "content_sha256": "a" * 64,
        "detected_date": "2026-12-05",
        "last_updated": "2026-12-05",
        "resolved_date": None,
        "resolution_ref": None,
        "disposition_reason": "Centered on proprietary SaaS tools (Invariant 1 violation).",
    }
    validate_triage_item_invariants(triage_item_sample)
    validate_against_schema(
        {
            "schema_version": 1,
            "updated_date": "2026-12-05",
            "corpus_snapshot": {
                "active_articles": 122,
                "reviewed_articles": 14,
                "archived_articles": 1,
                "missing_related_articles": 69,
            },
            "items": [triage_item_sample],
            "related_articles_backlog": [],
        },
        TRIAGE_QUEUE_SCHEMA,
        "triage_queue",
    )
    triage_verdict_sample = {
        "triage_id": "TRIAGE-001",
        "article_path": triage_item_sample["article_path"],
        "disposition": "supersede",
        "scores": triage_scores,
        "recommended_action": triage_item_sample["recommended_action"],
        "disposition_reason": triage_item_sample["disposition_reason"],
        "recommended_replacement_slug": "open-source-replacement-guide",
        "overlap_targets": [],
        "is_false_positive": False,
    }
    validate_against_schema(triage_verdict_sample, TRIAGE_VERDICT_SCHEMA, "triage_verdict")
    validate_against_schema(
        {
            "analyst": "Sovereignty & Invariant Auditor",
            "verdicts": [triage_verdict_sample],
            "notes": ["Confirmed Invariant 1 violation."],
        },
        TRIAGE_ANALYSIS_RESULT_SCHEMA,
        "triage_analysis_result",
    )
    validate_against_schema(
        {
            "triage_id": "TRIAGE-001",
            "article_path": triage_item_sample["article_path"],
            "disposition": "supersede",
            "target_skill": "retire_article",
            "execution_args": {
                "mode": "supersede",
                "article_path": triage_item_sample["article_path"],
                "replacement_path": "articles/ai/open-source-replacement-guide.md",
                "retirement_reason": triage_item_sample["disposition_reason"],
                "triage_id": "TRIAGE-001",
            },
            "urgency_score": computed_triage,
            "static_signals": triage_item_sample["static_signals"],
            "overlap_targets": [],
            "recommended_action": triage_item_sample["recommended_action"],
        },
        TRIAGE_PICK_HANDOFF_SCHEMA,
        "triage_pick_handoff",
    )

    # Negative check 6: urgency_score mismatch must fail
    try:
        validate_triage_item_invariants(dict(triage_item_sample, urgency_score=9.9))
        raise AssertionError("Expected SchemaValidationError on urgency_score mismatch")
    except SchemaValidationError:
        pass

    # Negative check 7: resolved status without resolution_ref must fail
    try:
        validate_triage_item_invariants(dict(triage_item_sample, status="resolved", resolved_date="2026-12-06", resolution_ref=None))
        raise AssertionError("Expected SchemaValidationError when resolved item lacks resolution_ref")
    except SchemaValidationError:
        pass

    # Negative check 8: exempt status without disposition_reason must fail
    try:
        validate_triage_item_invariants(dict(triage_item_sample, status="exempt", disposition="exempt", disposition_reason=""))
        raise AssertionError("Expected SchemaValidationError when exempt item lacks disposition_reason")
    except SchemaValidationError:
        pass

    # Negative check 9: queued status with disposition='exempt' must fail
    try:
        validate_triage_item_invariants(dict(triage_item_sample, status="queued", disposition="exempt"))
        raise AssertionError("Expected SchemaValidationError when queued item has disposition='exempt'")
    except SchemaValidationError:
        pass

    # Verify atomic_write_text writes/overwrites cleanly, fsyncs, and cleans up temp files on error
    with tempfile.TemporaryDirectory() as atomic_tmp:
        atomic_root = Path(atomic_tmp)
        atomic_target = atomic_root / "nested" / "atomic-check.txt"
        atomic_write_text(atomic_target, "first\n")
        assert atomic_target.read_text(encoding="utf-8") == "first\n"
        atomic_write_text(atomic_target, "second\n")
        assert atomic_target.read_text(encoding="utf-8") == "second\n"
        assert [p.name for p in atomic_target.parent.iterdir()] == ["atomic-check.txt"]

        # Simulated write failure must remove temp file rather than leaking .tmp
        try:
            atomic_write_text(atomic_target, 12345)  # type: ignore[arg-type]
            raise AssertionError("Expected TypeError on non-str atomic write")
        except TypeError:
            pass
        assert [p.name for p in atomic_target.parent.iterdir()] == ["atomic-check.txt"]

        # Verify repo_write_lock places locks outside repo_root and releases cleanly
        with repo_write_lock(atomic_root, "self-test-lock") as lock_file:
            assert lock_file.is_file()
            assert not lock_file.resolve().is_relative_to(atomic_root.resolve())

        # Verify safe_repo_path accepts valid paths and blocks traversal/symlinks
        ok_path = safe_repo_path(atomic_root, "nested/atomic-check.txt")
        assert ok_path == atomic_target.resolve()
        for bad_rel in ("", "/etc/passwd", "../escape.md", "nested/../../escape.md", "a\x00b"):
            try:
                safe_repo_path(atomic_root, bad_rel)
                raise AssertionError(f"Expected SchemaValidationError for unsafe path: {bad_rel!r}")
            except SchemaValidationError:
                pass
        outside_file = Path(tempfile.gettempdir()) / "tiw_symlink_escape_test.txt"
        outside_file.write_text("x", encoding="utf-8")
        symlink_path = atomic_root / "nested" / "escape-link.md"
        try:
            symlink_path.symlink_to(outside_file)
            try:
                safe_repo_path(atomic_root, "nested/escape-link.md")
                raise AssertionError("Expected SchemaValidationError for out-of-repo symlink")
            except SchemaValidationError:
                pass
        finally:
            symlink_path.unlink(missing_ok=True)
            outside_file.unlink(missing_ok=True)

    # Verify sanitize_inline_markdown strips newlines, control chars, and raw HTML
    dirty = "Fixed <script>alert(1)</script> bug\n## Injected\tline\x07"
    assert sanitize_inline_markdown(dirty) == "Fixed alert(1) bug ## Injected line"

    # Verify extract_markdown_links ignores tilde fences, strips titles, and drops #fragment-only anchors,
    # while inline `~~~` and ```` ``` ```` spans do not swallow headings or links between lines.
    fenced_md = (
        "Valid [Spec](https://example.org/spec \"Spec Title\") and [Anchor](#sec) and "
        "[Doc](sibling.md#part 'Part').\n"
        "Mentioning `~~~` and ```` ``` ```` inline must not start a fence.\n"
        "## Section Between Inline Fences\n"
        "[Kept](kept.md) after inline mention of `~~~`.\n"
        "~~~\n[IgnoredTilde](https://ignored.example/tilde)\n~~~\n"
        "```\n[IgnoredBacktick](https://ignored.example/backtick)\n```\n"
    )
    assert "## Section Between Inline Fences" in _strip_code_blocks(fenced_md)
    assert extract_markdown_links(fenced_md) == {"https://example.org/spec", "sibling.md", "kept.md"}

    # Verify bare URL detection and GFM/Kramdown dual-slug same-page anchor checks
    bare_sample = (
        "Good [Title](https://example.org/ok), <https://example.org/auto>, and bad https://example.org/bare.\n"
        "[ref]: https://example.org/def\n"
        "```\nhttps://example.org/code\n```\n"
    )
    assert find_bare_urls(bare_sample) == ["https://example.org/bare"]

    anchor_bad = (
        "### Threat Model & Trust Boundaries\n\n"
        "See [Mismatched](#threat-model--trust-boundaries) and [Missing](#missing-sec).\n"
    )
    anchor_bad_issues = find_broken_same_page_anchors(anchor_bad)
    assert any("GFM/Kramdown-mismatched" in msg and "#threat-model--trust-boundaries" in msg for msg in anchor_bad_issues)
    assert any("Broken same-page anchor '#missing-sec'" in msg for msg in anchor_bad_issues)

    anchor_ok = (
        "### Threat Model and Trust Boundaries\n\n"
        "See [Matching](#threat-model-and-trust-boundaries).\n"
    )
    assert find_broken_same_page_anchors(anchor_ok) == []

    bare_doc_md = after_md_ok.replace("[RFC 9110](https://example.org/rfc9110)", "https://example.org/rfc9110")
    try:
        verify_article_mutation(None, bare_doc_md, action="Added")
        raise AssertionError("Expected SchemaValidationError for bare URL")
    except SchemaValidationError:
        pass

    mismatch_anchor_md = after_md_ok + "\n### A & B\n\nSee [Jump](#a--b).\n"
    try:
        verify_article_mutation(None, mismatch_anchor_md, action="Added")
        raise AssertionError("Expected SchemaValidationError for GFM/Kramdown-mismatched anchor")
    except SchemaValidationError:
        pass

    # Verify strict Draft-07 subset checks: unsupported keyword, additionalProperties, and if/then
    try:
        validate_against_schema({"a": 1}, {"type": "object", "allOf": []}, "bad_kw")
        raise AssertionError("Expected SchemaValidationError for unsupported keyword")
    except SchemaValidationError:
        pass
    try:
        validate_against_schema(
            dict(handoff_sample, unexpected_key="oops"),
            INDEX_HANDOFF_SCHEMA,
            "handoff_extra",
        )
        raise AssertionError("Expected SchemaValidationError for additionalProperties=False")
    except SchemaValidationError:
        pass
    try:
        validate_against_schema(
            {
                "action": "Updated",
                "article_path": "articles/devops/sample-article.md",
                "title": "Sample",
                "date": "November 18, 2026",
                "changelog_summary": "Updated without last_updated.",
            },
            INDEX_HANDOFF_SCHEMA,
            "handoff_missing_lu",
        )
        raise AssertionError("Expected SchemaValidationError when Updated handoff lacks last_updated")
    except SchemaValidationError:
        pass

    # Verify TRAILS_MANIFEST_SCHEMA positive and negative cases
    trails_sample = {
        "schema_version": 1,
        "arcs": [
            {
                "id": "ARC-01",
                "title": "Sample Arc",
                "slug": "sample-arc",
                "status": "active",
                "thesis": "Two connected essays.",
                "articles": [
                    "articles/philosophy/part-one.md",
                    "articles/philosophy/part-two.md",
                ],
                "triage_dependencies": ["TRIAGE-010"],
                "planned_idea_slots": ["IDEA-001"],
            }
        ],
        "trails": [
            {
                "id": "TRAIL-01",
                "title": "Sample Trail",
                "status": "active",
                "thesis": "Cross-category journey.",
                "audience": "Systems engineers",
                "arc_refs": ["ARC-01"],
                "articles": [
                    "articles/philosophy/part-one.md",
                    "articles/philosophy/part-two.md",
                    "articles/design/bridge-note.md",
                    "articles/devops/ops-note.md",
                ],
            }
        ],
    }
    validate_against_schema(trails_sample, TRAILS_MANIFEST_SCHEMA, "trails_manifest")
    for bad_label, bad_payload in (
        ("extra_top_key", dict(trails_sample, extra_field=True)),
        (
            "bad_arc_id",
            {
                "schema_version": 1,
                "arcs": [dict(trails_sample["arcs"][0], id="ARC-1")],
                "trails": trails_sample["trails"],
            },
        ),
        (
            "arc_too_few_articles",
            {
                "schema_version": 1,
                "arcs": [dict(trails_sample["arcs"][0], articles=["articles/philosophy/part-one.md"])],
                "trails": trails_sample["trails"],
            },
        ),
        (
            "trail_too_few_articles",
            {
                "schema_version": 1,
                "arcs": trails_sample["arcs"],
                "trails": [dict(trails_sample["trails"][0], articles=trails_sample["trails"][0]["articles"][:3])],
            },
        ),
    ):
        try:
            validate_against_schema(bad_payload, TRAILS_MANIFEST_SCHEMA, bad_label)
            raise AssertionError(f"Expected SchemaValidationError for {bad_label}")
        except SchemaValidationError:
            pass

    # Phase 11 (Plan 10): Verify Rubric v2.0 schemas, Stage 0 preflight, migration,
    # all 5 ceiling/anti-inflation clamps, and render_review_report_v2()
    migrated_legacy = migrate_review_payload(
        {
            "persona": "Technical Architect",
            "philosophy_alignment_notes": {
                "logic_and_emotion": "Emotional signal intact.",
                "engineers_philosophy_check": "Names org constraints.",
                "interconnectivity_and_metadata": "Linked to 3 notes.",
            },
        }
    )
    assert (
        migrated_legacy["philosophy_alignment_notes"]["inner_architecture_and_presence"]
        == "Emotional signal intact."
    )
    assert (
        migrated_legacy["philosophy_alignment_notes"]["sovereignty_and_connective_tissue"]
        == "Linked to 3 notes."
    )

    with tempfile.TemporaryDirectory() as v2_tmp:
        v2_root = Path(v2_tmp)
        (v2_root / "articles" / "philosophy").mkdir(parents=True, exist_ok=True)
        (v2_root / "articles" / "devops").mkdir(parents=True, exist_ok=True)
        (v2_root / "articles" / "trails.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "arcs": [
                        {
                            "id": "ARC-01",
                            "title": "Test Arc",
                            "slug": "test-arc",
                            "status": "active",
                            "thesis": "Arc thesis.",
                            "articles": [
                                "articles/philosophy/fable-note.md",
                                "articles/philosophy/other-note.md",
                            ],
                        }
                    ],
                    "trails": [],
                }
            ),
            encoding="utf-8",
        )
        phil_path = v2_root / "articles" / "philosophy" / "fable-note.md"
        phil_path.write_text(
            "# A Fable About Quiet Tools\n\n"
            "**Date:** December 16, 2026\n\n"
            "Short reflective essay without software tool inventories.\n\n"
            "## Related Articles\n\n"
            "- [Other](other-note.md) — sibling.\n\n"
            "## Changelog\n\n"
            "- **Dec 16, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        preflight_phil = run_preflight_gate(v2_root, "articles/philosophy/fable-note.md")
        assert preflight_phil["archetype"] == "reflective-philosophical"
        assert preflight_phil["compliance_gate"] == "PASS"
        assert preflight_phil["requires_oss_mandate"] is False
        assert preflight_phil["static_signals"]["trails_membership"] == ["ARC-01"]
        assert preflight_phil["active_roles"] == [
            "Reader Mode",
            "Human-Systems Reviewer",
            "Devil's Advocate",
            "Garden Cartographer",
        ]

        # Non-tooling practical-field-guide with 2 Mermaid diagrams must NOT trigger Invariant 1 Scope Note
        travel_path = v2_root / "articles" / "travel" / "visa-flow-guide.md"
        travel_path.parent.mkdir(parents=True, exist_ok=True)
        travel_path.write_text(
            "# Visa Flow Guide\n\n"
            "**Date:** December 16, 2026\n\n"
            "Step-by-step border process guide without software tooling.\n\n"
            "```mermaid\nflowchart TD\n    A[Start] --> B[Apply]\n```\n\n"
            "```mermaid\nflowchart TD\n    C[Arrive] --> D[Clear]\n```\n\n"
            "## Related Articles\n\n"
            "- [Other](../philosophy/fable-note.md) — sibling.\n\n"
            "## Changelog\n\n"
            "- **Dec 16, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        preflight_travel = run_preflight_gate(v2_root, "articles/travel/visa-flow-guide.md")
        assert preflight_travel["archetype"] == "practical-field-guide"
        assert preflight_travel["requires_oss_mandate"] is False
        assert preflight_travel["compliance_gate"] == "PASS"
        assert preflight_travel["static_signals"]["mermaid_count"] == 2
        assert "Evidence & Freshness Verifier" in preflight_travel["active_roles"]

        # Unguarded Liquid + missing Scope Note on systems-tooling triggers FAIL
        sys_path = v2_root / "articles" / "devops" / "broken-guide.md"
        sys_path.write_text(
            "# Broken Guide\n\n"
            "**Date:** December 16, 2026\n\n"
            "Uses OpenTelemetry and Prometheus with {{ unguarded }}.\n\n"
            "## Changelog\n\n"
            "- **Dec 16, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        preflight_sys = run_preflight_gate(v2_root, "articles/devops/broken-guide.md")
        assert preflight_sys["archetype"] == "systems-tooling"
        assert preflight_sys["compliance_gate"] == "FAIL"
        assert any("Liquid" in f for f in preflight_sys["compliance_findings"])
        assert any("Scope & Licensing Note" in f for f in preflight_sys["compliance_findings"])

        # Reader Mode visual schemas, PNG verification, and Stage 0 image checks
        visual_brief_sample = {
            "target_image_path": "assets/images/devops/broken-guide.png",
            "image_prompt": "Clean editorial isometric diagram of an open-source telemetry pipeline with calm indigo tones.",
            "visual_style": "editorial minimalist vector illustration",
            "alt_text": "Conceptual illustration of a self-hosted open-source observability pipeline",
            "caption": "Self-hosted observability flow without external telemetry egress.",
            "placement_section": "## Summary",
            "essence_alignment": "Captures the local-first telemetry boundary and calm control-plane theme.",
        }
        validate_against_schema(visual_brief_sample, VISUAL_BRIEF_SCHEMA, "visual_brief_sample")
        try:
            validate_against_schema(
                dict(visual_brief_sample, target_image_path="assets/images/devops/Bad_Name.jpg"),
                VISUAL_BRIEF_SCHEMA,
                "bad_visual_brief",
            )
            raise AssertionError("Expected SchemaValidationError for invalid target_image_path")
        except SchemaValidationError:
            pass

        visual_asset_sample = {
            "article_path": "articles/devops/broken-guide.md",
            "image_path": "assets/images/devops/broken-guide.png",
            "markdown_embed": "![Conceptual illustration of a self-hosted open-source observability pipeline](../../assets/images/devops/broken-guide.png)",
            "alt_text": "Conceptual illustration of a self-hosted open-source observability pipeline",
            "caption": "Self-hosted observability flow without external telemetry egress.",
            "placement_section": "## Summary",
            "prompt_summary": "Editorial isometric open-source telemetry pipeline illustration.",
        }
        validate_against_schema(visual_asset_sample, VISUAL_ASSET_RESULT_SCHEMA, "visual_asset_sample")
        try:
            validate_against_schema(
                dict(visual_asset_sample, extra_key=True),
                VISUAL_ASSET_RESULT_SCHEMA,
                "bad_visual_asset",
            )
            raise AssertionError("Expected SchemaValidationError for extra_key in visual_asset")
        except SchemaValidationError:
            pass

        img_file = v2_root / "assets" / "images" / "devops" / "broken-guide.png"
        # Negative: missing image
        try:
            verify_image_asset(v2_root, "assets/images/devops/broken-guide.png")
            raise AssertionError("Expected SchemaValidationError for missing image")
        except SchemaValidationError:
            pass
        # Negative: invalid path
        try:
            verify_image_asset(v2_root, "articles/devops/broken-guide.png")
            raise AssertionError("Expected SchemaValidationError for invalid image path")
        except SchemaValidationError:
            pass
        # Negative: non-PNG magic bytes
        img_file.parent.mkdir(parents=True, exist_ok=True)
        img_file.write_bytes(b"NOTAPNGDATA12345")
        try:
            verify_image_asset(v2_root, "assets/images/devops/broken-guide.png")
            raise AssertionError("Expected SchemaValidationError for non-PNG bytes")
        except SchemaValidationError:
            pass
        # Valid minimal PNG bytes
        img_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
        verified_img = verify_image_asset(v2_root, "assets/images/devops/broken-guide.png")
        assert verified_img["size_bytes"] == 24

        # Stage 0 checks: expected_image_path missing embed
        pf_missing_embed = run_preflight_gate(
            v2_root,
            "articles/devops/broken-guide.md",
            expected_image_path="assets/images/devops/broken-guide.png",
        )
        assert any("not embedded" in f for f in pf_missing_embed["compliance_findings"])

        # Stage 0 checks: empty alt text, broken link, scratch link
        img_test_art = v2_root / "articles" / "devops" / "visual-ok.md"
        img_test_art.write_text(
            "# Visual Check\n\n"
            "**Date:** December 16, 2026\n\n"
            f"{SCOPE_LICENSING_NOTE_TEXT}\n\n"
            "![](../../assets/images/devops/broken-guide.png)\n\n"
            "![Bad](../../scratch/draft.png)\n\n"
            "![Missing](../../assets/images/devops/nope.png)\n\n"
            "```mermaid\nflowchart LR\n  A --> B\n```\n\n"
            "## Changelog\n\n"
            "- **Dec 16, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        pf_img_bad = run_preflight_gate(
            v2_root,
            "articles/devops/visual-ok.md",
            expected_image_path="assets/images/devops/broken-guide.png",
        )
        assert pf_img_bad["static_signals"]["mermaid_count"] == 1
        assert pf_img_bad["static_signals"]["has_generated_image"] is True
        assert any("alt text" in f for f in pf_img_bad["compliance_findings"])
        assert any("scratch/" in f for f in pf_img_bad["compliance_findings"])
        assert any("Broken local image" in f for f in pf_img_bad["compliance_findings"])

        # Stage 0 check: clean pass with expected_image_path
        img_test_art.write_text(
            "# Visual Check\n\n"
            "**Date:** December 16, 2026\n\n"
            f"{SCOPE_LICENSING_NOTE_TEXT}\n\n"
            "![Self-hosted telemetry diagram](../../assets/images/devops/broken-guide.png)\n\n"
            "```mermaid\nflowchart LR\n  A --> B\n```\n\n"
            "## Changelog\n\n"
            "- **Dec 16, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        pf_img_ok = run_preflight_gate(
            v2_root,
            "articles/devops/visual-ok.md",
            expected_image_path="assets/images/devops/broken-guide.png",
        )
        assert pf_img_ok["compliance_gate"] == "PASS", pf_img_ok["compliance_findings"]

        # Fable brief schema & Stage 0/4 expect_fable_section checks
        fable_brief_sample = {
            "fable_title": "The Watchers of the Borrowed Tower",
            "setting_and_characters": "In a coastal town, watchkeepers rent lanterns from a single tower steward.",
            "core_tension": "When the steward locks the tower gate overnight, the watchkeepers lose sight of incoming storms.",
            "moral_points": [
                "Do not leave critical visibility behind one party's lock.",
                "Open tools matter most when rules shift unexpectedly.",
            ],
            "decoding_mappings": [
                {
                    "fable_element": "Watchkeepers",
                    "real_world_equivalent": "Engineering and operations teams",
                    "mechanism_or_lesson": "Depend on uninterrupted telemetry during incidents.",
                },
                {
                    "fable_element": "Borrowed Tower",
                    "real_world_equivalent": "Proprietary SaaS platform",
                    "mechanism_or_lesson": "Couples workflows, alerts, and history in one vendor silo.",
                },
                {
                    "fable_element": "Town Workshop",
                    "real_world_equivalent": "Pure open-source standards stack",
                    "mechanism_or_lesson": "Removes gatekeeper lock-in while shifting maintenance labor in-house.",
                },
            ],
            "placement_section": "## Key Points",
            "simplification_caveat": "The allegory compresses real migration debt, alert rewrites, and ongoing maintenance toil.",
        }
        validate_against_schema(fable_brief_sample, FABLE_BRIEF_SCHEMA, "fable_brief_sample")
        try:
            validate_against_schema(
                dict(fable_brief_sample, decoding_mappings=fable_brief_sample["decoding_mappings"][:2]),
                FABLE_BRIEF_SCHEMA,
                "bad_fable_brief_short",
            )
            raise AssertionError("Expected FABLE_BRIEF_SCHEMA to reject < 3 decoding_mappings")
        except SchemaValidationError:
            pass
        try:
            validate_against_schema(
                dict(fable_brief_sample, unexpected_field="x"),
                FABLE_BRIEF_SCHEMA,
                "bad_fable_brief_extra",
            )
            raise AssertionError("Expected FABLE_BRIEF_SCHEMA to reject unexpected keys")
        except SchemaValidationError:
            pass

        pf_fable_missing = run_preflight_gate(
            v2_root,
            "articles/devops/visual-ok.md",
            expect_fable_section=True,
        )
        assert pf_fable_missing["compliance_gate"] == "FAIL"
        assert pf_fable_missing["static_signals"]["has_fable_section"] is False
        assert any("## The Fable" in f for f in pf_fable_missing["compliance_findings"])
        assert any("### The Moral of the Story" in f for f in pf_fable_missing["compliance_findings"])
        assert any("decoding bridge" in f for f in pf_fable_missing["compliance_findings"])

        fable_test_art = v2_root / "articles" / "philosophy" / "fable-check.md"
        fable_test_art.write_text(
            "# Fable Check\n\n"
            "**Date:** December 16, 2026\n\n"
            "## The Fable\n\n"
            "### The Watchers of the Borrowed Tower\n\n"
            "A short story about owning your own lanterns.\n\n"
            "### The Moral of the Story\n\n"
            "1. Keep an open exit boundary.\n\n"
            "### Decoding the Fable: Where Friction Lives\n\n"
            "| Fable Element | Real-World Equivalent | Mechanism & Failure Mode |\n"
            "| :--- | :--- | :--- |\n"
            "| Watchers | Operators | Need steady visibility. |\n\n"
            "## Changelog\n\n"
            "- **Dec 16, 2026:** Initial publication.\n",
            encoding="utf-8",
        )
        pf_fable_ok = run_preflight_gate(
            v2_root,
            "articles/philosophy/fable-check.md",
            expect_fable_section=True,
        )
        assert pf_fable_ok["compliance_gate"] == "PASS", pf_fable_ok["compliance_findings"]
        assert pf_fable_ok["static_signals"]["has_fable_section"] is True

    v2_before = [
        {
            "persona": "Reader Mode",
            "scores": [
                {"param_id": 1, "name": "Clarity", "score": 7.5, "rationale": "Clear"},
                {"param_id": 2, "name": "Flow", "score": 7.5, "rationale": "Smooth"},
                {"param_id": 3, "name": "Visuals", "score": 8.0, "rationale": "Fable tone ok"},
                {"param_id": 4, "name": "Takeaway", "score": 7.5, "rationale": "Memorable"},
            ],
            "strengths": ["Crisp narrative"],
            "gaps": ["Summary could sharpen stake"],
            "recommendations": [
                {
                    "id": "R-01",
                    "param_id": 1,
                    "priority": "Medium",
                    "target_section": "## Summary",
                    "change": "Sharpen opening stake",
                    "invariant1_violation": False,
                }
            ],
        },
        {
            "persona": "Human-Systems Reviewer",
            "scores": [
                {"param_id": 22, "name": "Emotional Signal", "score": 8.0, "rationale": "Honest"},
                {"param_id": 23, "name": "Structural Limits", "score": 7.5, "rationale": "Realistic"},
                {"param_id": 24, "name": "Boundaries", "score": 8.0, "rationale": "Clear agency"},
            ],
            "strengths": ["Treats emotion as signal"],
            "gaps": ["Name structural fatigue constraints"],
            "philosophy_alignment_notes": {
                "inner_architecture_and_presence": "Respects quiet presence.",
                "engineers_philosophy_check": "Avoids silver-bullet framing.",
                "sovereignty_and_connective_tissue": "Connects to ARC-01.",
            },
            "recommendations": [
                {
                    "id": "H-01",
                    "param_id": 23,
                    "priority": "Medium",
                    "target_section": "## Constraints",
                    "change": "Add real-world fatigue context",
                    "invariant1_violation": False,
                }
            ],
        },
        {
            "persona": "Devil's Advocate",
            "scores": [
                {"param_id": 25, "name": "Counter-Argument", "score": 7.0, "rationale": "Thin rebuttal"},
                {"param_id": 26, "name": "Anti-Oversimplification", "score": 8.0, "rationale": "Grounded"},
                {"param_id": 27, "name": "Falsifiability", "score": 7.5, "rationale": "Needs bounds"},
            ],
            "strengths": ["Honest framing"],
            "gaps": ["Needs steelmanned counter-argument"],
            "recommendations": [
                {
                    "id": "D-01",
                    "param_id": 25,
                    "priority": "High",
                    "target_section": "## Counterpoints",
                    "change": "Address strongest opposing case",
                    "invariant1_violation": False,
                }
            ],
        },
        {
            "persona": "Garden Cartographer",
            "scores": [
                {"param_id": 19, "name": "Interconnectivity", "score": 7.5, "rationale": "1 link"},
                {"param_id": 20, "name": "Arc/Trail", "score": 8.5, "rationale": "In ARC-01"},
                {"param_id": 21, "name": "Canon Coherence", "score": 8.0, "rationale": "Aligned"},
            ],
            "strengths": ["ARC-01 fit"],
            "gaps": ["Add second cross-category link"],
            "review_followups": [
                {
                    "target_ledger": "trails",
                    "summary": "Consider linking into TRAIL-04",
                    "suggested_target": "TRAIL-04",
                    "freshness_horizon": "evergreen",
                }
            ],
            "freshness_horizon": "evergreen",
            "recommendations": [
                {
                    "id": "G-01",
                    "param_id": 19,
                    "priority": "Low",
                    "target_section": "## Related Articles",
                    "change": "Add 2nd cross-category link",
                    "invariant1_violation": False,
                }
            ],
        },
    ]
    v2_after = [
        {
            "persona": "Reader Mode",
            "scores": [
                {"param_id": 1, "score": 9.5, "key_improvement_applied": "Sharpened hook"},
                {"param_id": 2, "score": 9.5, "key_improvement_applied": "Clean flow"},
                {"param_id": 3, "score": 9.0, "key_improvement_applied": "Preserved fable tone"},
                {"param_id": 4, "score": 9.0, "key_improvement_applied": "Clear mental model"},
            ],
            "verified_improvements": ["Sharpened summary without forcing diagrams."],
            "recommendation_outcomes": [
                {"id": "R-01", "status": "Applied", "article_section_updated": "## Summary"}
            ],
        },
        {
            "persona": "Human-Systems Reviewer",
            "scores": [
                {"param_id": 22, "score": 9.0, "key_improvement_applied": "Grounded signal"},
                {"param_id": 23, "score": 9.0, "key_improvement_applied": "Added fatigue context"},
                {"param_id": 24, "score": 9.0, "key_improvement_applied": "Preserved agency"},
            ],
            "verified_improvements": ["Added lived fatigue constraints."],
            "recommendation_outcomes": [
                {"id": "H-01", "status": "Applied", "article_section_updated": "## Constraints"}
            ],
        },
        {
            "persona": "Devil's Advocate",
            "scores": [
                {"param_id": 25, "score": 9.5, "key_improvement_applied": "Attempted rebuttal"},
                {"param_id": 26, "score": 9.0, "key_improvement_applied": "Anti-oversimplification"},
                {"param_id": 27, "score": 9.0, "key_improvement_applied": "Named failure bounds"},
            ],
            "verified_improvements": ["Deferred D-01 counter-argument."],
            "recommendation_outcomes": [
                {"id": "D-01", "status": "Deferred", "article_section_updated": "## Counterpoints"}
            ],
        },
        {
            "persona": "Garden Cartographer",
            "scores": [
                {"param_id": 19, "score": 9.0, "key_improvement_applied": "Added 2nd link"},
                {"param_id": 20, "score": 9.0, "key_improvement_applied": "ARC-01 verified"},
                {"param_id": 21, "score": 9.0, "key_improvement_applied": "Consistent canon"},
            ],
            "verified_improvements": ["Added cross-category related link."],
            "recommendation_outcomes": [
                {"id": "G-01", "status": "Applied", "article_section_updated": "## Related Articles"}
            ],
        },
    ]
    subtractor_sample = {
        "persona": "Voice & Anti-Bloat Editor",
        "bloat_flag": True,
        "voice_preservation_score": 7.5,
        "word_count_before": 400,
        "word_count_after": 950,
        "word_delta_pct": 137.5,
        "genre_fit_ok": False,
        "redundancy_findings": ["Repeated summary thesis twice."],
        "trim_recommendations": [
            {"id": "V-01", "target_section": "## Summary", "change": "Trim redundant restatement"}
        ],
        "summary": "Expansion introduced unnecessary bloat on a short fable.",
    }
    validate_against_schema(subtractor_sample, SUBTRACTOR_AUDIT_SCHEMA, "subtractor_sample")

    v2_sc = compute_scorecard(
        v2_before,
        v2_after,
        active_roles=preflight_phil["active_roles"],
        post_compliance_gate="PASS",
        subtractor_audit=subtractor_sample,
        rubric_version="2.0",
    )
    # Bloat clamp caps Reader Mode Params 1-2 <= 8.0, and deferred High D-01 + bloat caps overall <= 8.5
    v2_p1 = next(r for r in v2_sc["parameters"] if r["param_id"] == 1)
    assert v2_p1["after"] == 8.0, f"Expected bloat clamp on param 1 (<= 8.0), got {v2_p1['after']}"
    assert v2_sc["overall"]["after"] <= 8.5, f"Expected ceiling clamp <= 8.5, got {v2_sc['overall']['after']}"
    assert len(v2_sc["ceiling_gates_triggered"]) >= 2

    # Compliance Gate FAIL must cap overall <= 6.9
    v2_fail_sc = compute_scorecard(
        v2_before,
        v2_after,
        active_roles=preflight_phil["active_roles"],
        post_compliance_gate="FAIL",
        subtractor_audit=dict(subtractor_sample, bloat_flag=False, genre_fit_ok=True),
        rubric_version="2.0",
    )
    assert v2_fail_sc["overall"]["after"] <= 6.9

    # Offline Param 30 cap <= 9.0
    ev_before = [
        {
            "persona": "Evidence & Freshness Verifier",
            "scores": [
                {"param_id": 28, "name": "Grounding", "score": 8.0, "rationale": "Ok"},
                {"param_id": 29, "name": "Temporal", "score": 8.0, "rationale": "Ok"},
                {"param_id": 30, "name": "External", "score": 7.5, "rationale": "Offline"},
            ],
            "strengths": ["Dates explicit"],
            "gaps": ["Offline unverified"],
            "recommendations": [
                {
                    "id": "E-01",
                    "param_id": 30,
                    "priority": "Low",
                    "target_section": "## References",
                    "change": "Verify primary URLs",
                    "invariant1_violation": False,
                }
            ],
        }
    ]
    ev_after = [
        {
            "persona": "Evidence & Freshness Verifier",
            "scores": [
                {"param_id": 28, "score": 9.0, "key_improvement_applied": "Grounded"},
                {"param_id": 29, "score": 9.0, "key_improvement_applied": "As-of dated"},
                {"param_id": 30, "score": 10.0, "key_improvement_applied": "Applied URL check"},
            ],
            "verified_improvements": ["Updated citations."],
            "recommendation_outcomes": [
                {"id": "E-01", "status": "Applied", "article_section_updated": "## References"}
            ],
        }
    ]
    ev_sc = compute_scorecard(
        ev_before,
        ev_after,
        active_roles=["Evidence & Freshness Verifier"],
        post_compliance_gate="PASS",
        enable_web_verification=False,
        rubric_version="2.0",
    )
    assert next(r for r in ev_sc["parameters"] if r["param_id"] == 30)["after"] == 9.0

    v2_report_md = render_review_report_v2(
        article_title="A Fable About Quiet Tools",
        category="philosophy",
        slug="fable-note",
        review_date="December 16, 2026",
        remediation={
            **remediation_sample,
            "article_path": "articles/philosophy/fable-note.md",
            "article_title": "A Fable About Quiet Tools",
            "applied_recommendation_ids": ["R-01", "H-01", "G-01"],
        },
        scorecard=v2_sc,
        preflight=preflight_phil,
        subtractor_audit=dict(subtractor_sample, bloat_flag=False, genre_fit_ok=True),
        post_compliance_gate="PASS",
    )
    assert "**Rubric Version:** v2" in v2_report_md
    assert "**Archetype:** `reflective-philosophical`" in v2_report_md
    assert "**Compliance Gate:** `PASS`" in v2_report_md
    assert "## 7. Stage 3.5: Voice, Concision & Anti-Bloat Audit" in v2_report_md
    assert "## 9. Recommended Changes & Execution Log" in v2_report_md
    assert re.search(
        r"\*\*Overall Score:\*\*\s*`[0-9.]+\s*/\s*10`\s*\(Before\)\s*→\s*`[0-9.]+\s*/\s*10`\s*\(After\)\s*\|\s*\*\*Delta:\*\*\s*`[^`]+`",
        v2_report_md,
    )
    assert check_liquid_safety(v2_report_md) == []

    v2_report_with_img = render_review_report_v2(
        article_title="A Fable About Quiet Tools",
        category="philosophy",
        slug="fable-note",
        review_date="December 16, 2026",
        remediation={
            **remediation_sample,
            "article_path": "articles/philosophy/fable-note.md",
            "article_title": "A Fable About Quiet Tools",
            "applied_recommendation_ids": ["R-01", "H-01", "G-01"],
            "generated_image_path": "assets/images/philosophy/fable-note.png",
        },
        scorecard=v2_sc,
        preflight=preflight_phil,
        subtractor_audit=dict(subtractor_sample, bloat_flag=False, genre_fit_ok=True),
        post_compliance_gate="PASS",
        visual_asset={
            "article_path": "articles/philosophy/fable-note.md",
            "image_path": "assets/images/philosophy/fable-note.png",
            "markdown_embed": "![Minimal editorial illustration of quiet tools](../../assets/images/philosophy/fable-note.png)",
            "alt_text": "Minimal editorial illustration of quiet tools",
            "caption": "Quiet tools keep attention calm and local-first.",
            "placement_section": "## Summary",
            "prompt_summary": "Minimalist calm editorial illustration of quiet tools.",
        },
        post_mermaid_count=2,
        fable_included=True,
    )
    assert "**Visual Assets (Reader Mode):**" in v2_report_with_img
    assert "assets/images/philosophy/fable-note.png" in v2_report_with_img
    assert "`2` Mermaid diagram(s) (post-review)" in v2_report_with_img
    assert "**Fable / Allegory Section (Reader Mode):**" in v2_report_with_img
    assert check_liquid_safety(v2_report_with_img) == []

    print(
        "✅ schemas.py self-test passed (24 schemas, Reader Mode fable brief & visual asset validation, Rubric v2.0 Stage 0 preflight & 5 ceiling clamps, "
        "Invariant 3 & Invariant 5 mutation gates, Phase 7 idea & Phase 8 triage scoring/invariants, Phase 10 trails manifest, locking/traversal/sanitization, anti-inflation clamp, math & Dual-Format Check 7 renderer verified)."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Review workflow JSON schemas and scorecard utilities.")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic unit self-tests.")
    args = parser.parse_args()
    if args.self_test:
        _run_self_test()
    else:
        parser.print_help()
