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
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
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
def repo_write_lock(repo_root: Path | str, name: str = "control-plane") -> Iterator[Path]:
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
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(text))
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

BEFORE_SCORECARD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["persona", "scores", "strengths", "gaps", "recommendations"],
    "properties": {
        "persona": {
            "type": "string",
            "enum": ["Reader Mode", "Subject Expert", "Technical Architect"],
        },
        "scores": {
            "type": "array",
            "minItems": 4,
            "maxItems": 4,
            "items": {
                "type": "object",
                "required": ["param_id", "name", "score", "rationale"],
                "properties": {
                    "param_id": {"type": "integer", "minimum": 1, "maximum": 12},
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
                "engineers_philosophy_check": {"type": "string"},
                "interconnectivity_and_metadata": {"type": "string"},
            },
        },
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
                    "id": {"type": "string", "pattern": "^(R|S|A)-[0-9]{2}$"},
                    "param_id": {"type": "integer", "minimum": 1, "maximum": 12},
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
            "items": {"type": "string", "pattern": "^(R|S|A)-[0-9]{2}$"},
        },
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
            "enum": ["Reader Mode", "Subject Expert", "Technical Architect"],
        },
        "scores": {
            "type": "array",
            "minItems": 4,
            "maxItems": 4,
            "items": {
                "type": "object",
                "required": ["param_id", "score", "key_improvement_applied"],
                "properties": {
                    "param_id": {"type": "integer", "minimum": 1, "maximum": 12},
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
        "recommendation_outcomes": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["id", "status", "article_section_updated"],
                "properties": {
                    "id": {"type": "string", "pattern": "^(R|S|A)-[0-9]{2}$"},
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
) -> dict[str, dict[str, Any]]:
    by_persona: dict[str, dict[str, Any]] = {}
    for payload in payloads:
        validate_against_schema(payload, schema, label)
        persona = payload["persona"]
        if persona in by_persona:
            raise SchemaValidationError(f"{label}: duplicate persona {persona!r}")
        expected_ids = set(PERSONA_PARAM_IDS[persona])
        actual_ids = {item["param_id"] for item in payload["scores"]}
        if actual_ids != expected_ids:
            raise SchemaValidationError(
                f"{label}.{persona}: expected param_ids {sorted(expected_ids)}, got {sorted(actual_ids)}"
            )
        by_persona[persona] = payload
    missing = [p for p in PERSONA_ORDER if p not in by_persona]
    if missing:
        raise SchemaValidationError(f"{label}: missing personas {missing}")
    return by_persona


def compute_scorecard(
    before_list: list[dict[str, Any]],
    after_list: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate Stage 1/Stage 4 payloads, enforce anti-inflation clamping,
    and deterministically compute parameter rows, sub-averages, composite scores, and deltas.
    """
    before_by_persona = _index_persona_payloads(before_list, BEFORE_SCORECARD_SCHEMA, "before")
    after_by_persona = _index_persona_payloads(after_list, AFTER_SCORECARD_SCHEMA, "after")

    outcome_by_id: dict[str, dict[str, str]] = {}
    for persona in PERSONA_ORDER:
        for outcome in after_by_persona[persona]["recommendation_outcomes"]:
            outcome_by_id[outcome["id"]] = outcome

    # Group Stage 1 recommendations by parameter to enforce anti-inflation clamping.
    recs_by_param: dict[int, list[dict[str, Any]]] = {pid: [] for pid in range(1, 13)}
    all_recommendations: list[dict[str, Any]] = []
    for persona in PERSONA_ORDER:
        for rec in before_by_persona[persona]["recommendations"]:
            recs_by_param[rec["param_id"]].append(rec)
            all_recommendations.append({"persona": persona, **rec})

    parameters: list[dict[str, Any]] = []
    persona_summaries: dict[str, dict[str, Any]] = {}
    anti_inflation_clamps: list[dict[str, Any]] = []

    for persona in PERSONA_ORDER:
        before_scores = {s["param_id"]: s for s in before_by_persona[persona]["scores"]}
        after_scores = {s["param_id"]: s for s in after_by_persona[persona]["scores"]}

        p_before_vals: list[float] = []
        p_after_vals: list[float] = []

        for pid in PERSONA_PARAM_IDS[persona]:
            b_val = round(float(before_scores[pid]["score"]), 1)
            raw_a_val = round(float(after_scores[pid]["score"]), 1)
            a_val = raw_a_val

            param_recs = recs_by_param[pid]
            if param_recs:
                statuses = [
                    outcome_by_id.get(r["id"], {}).get("status", "Deferred")
                    for r in param_recs
                ]
                if all(st == "Deferred" for st in statuses) and a_val > b_val:
                    a_val = b_val
                    anti_inflation_clamps.append(
                        {
                            "param_id": pid,
                            "persona": persona,
                            "raw_after": raw_a_val,
                            "clamped_after": a_val,
                            "reason": "All Stage 1 recommendations for parameter remained Deferred.",
                        }
                    )

            p_before_vals.append(b_val)
            p_after_vals.append(a_val)
            improvement_note = after_scores[pid]["key_improvement_applied"].strip()
            if a_val == b_val and any(c["param_id"] == pid for c in anti_inflation_clamps):
                improvement_note = f"{improvement_note} *(Score held at Before baseline: linked recommendations Deferred.)*"

            parameters.append(
                {
                    "param_id": pid,
                    "persona": persona,
                    "name": PARAMETER_NAMES[pid],
                    "before": b_val,
                    "after": a_val,
                    "delta": format_delta(b_val, a_val),
                    "key_improvement": improvement_note,
                    "rationale": before_scores[pid]["rationale"].strip(),
                }
            )

        sub_before = round(sum(p_before_vals) / 4.0, 1)
        sub_after = round(sum(p_after_vals) / 4.0, 1)
        persona_summaries[persona] = {
            "before": sub_before,
            "after": sub_after,
            "delta": format_delta(sub_before, sub_after),
        }

    overall_before = round(sum(row["before"] for row in parameters) / 12.0, 1)
    overall_after = round(sum(row["after"] for row in parameters) / 12.0, 1)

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

    return {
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

    print(
        "✅ schemas.py self-test passed (18 schemas, Invariant 3 & Invariant 5 mutation gates, "
        "Phase 7 idea & Phase 8 triage scoring/invariants, Phase 10 trails manifest, locking/traversal/sanitization, anti-inflation clamp, math & Check 7 renderer verified)."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Review workflow JSON schemas and scorecard utilities.")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic unit self-tests.")
    args = parser.parse_args()
    if args.self_test:
        _run_self_test()
    else:
        parser.print_help()
