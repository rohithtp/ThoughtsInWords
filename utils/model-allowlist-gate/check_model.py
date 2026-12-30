#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Fail-closed model digest allowlist gate for open-weight AI governance.

Checks candidate SHA-256 model digests (or local artifact files / Ollama
GET /api/tags payloads) against a human-audited, Git-versioned JSON allowlist:
  - Digest normalization & fail-closed lookup
  - Unpinned ':latest' and ':cloud'/'-cloud' rejection
  - OSI-approved weight SPDX verification (and optional patent-grant check)
  - Openness Tier 3 (permissive weights) vs. Tier 4 (OSAID 1.0-aligned) gate
  - EU AI Act Article 53(2) & 10^25 FLOPs systemic-risk threshold checks
  - Recursive companion artifact (e.g., mmproj / adapter) digest checks
  - Day-2 Cosign verification, EOL date, and review-age staleness checks

Licensed under the MIT License (LICENSE-CODE). Zero external dependencies.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Any, Final
from urllib.parse import urlparse
import urllib.request

CURRENT_SCHEMA_VERSION: Final[int] = 1
SYSTEMIC_RISK_FLOPS_THRESHOLD: Final[float] = 1e25
FILE_CHUNK_SIZE: Final[int] = 1024 * 1024  # 1 MiB streaming buffer

OSI_APPROVED_WEIGHT_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "Apache-2.0",
        "MIT",
        "BSD-3-Clause",
        "BSD-2-Clause",
        "ISC",
        "MPL-2.0",
    }
)
EXPLICIT_PATENT_GRANT_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "Apache-2.0",
        "MPL-2.0",
    }
)
NON_OSI_RESTRICTED_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "BSL-1.1",
        "SSPL-1.0",
        "ELv2",
        "OpenRAIL",
        "RAIL",
        "Gemma-ToU",
        "Llama-Community",
        "Custom-MAU",
        "Proprietary",
    }
)
LOOPBACK_HOSTS: Final[frozenset[str]] = frozenset({"127.0.0.1", "localhost", "::1"})

DIGEST_RE: Final[re.Pattern[str]] = re.compile(r"^sha256:[0-9a-f]{64}$", re.ASCII)
HEX64_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{64}$", re.ASCII)
ISO_DATE_RE: Final[re.Pattern[str]] = re.compile(r"^\d{4}-\d{2}-\d{2}$", re.ASCII)

ALLOWED_TOP_LEVEL_KEYS: Final[frozenset[str]] = frozenset(
    {"schema_version", "description", "models"}
)
REQUIRED_MODEL_KEYS: Final[frozenset[str]] = frozenset(
    {
        "digest",
        "model_ref",
        "openness_tier",
        "weight_spdx",
        "dataset_license",
        "osaid_data_info_url",
        "training_flops",
        "eu_ai_act",
        "cosign_verified",
        "reviewed_at",
        "eol_date",
        "companion_digests",
        "provenance_caveats",
    }
)
REQUIRED_EU_KEYS: Final[frozenset[str]] = frozenset(
    {
        "art53_2_exemption_claimed",
        "copyright_policy_url",
        "training_data_summary_url",
        "systemic_risk_art55",
    }
)


class AllowlistError(ValueError):
    """Raised when an allowlist file, schema, or input reference is invalid."""


@dataclass(frozen=True)
class GatePolicy:
    min_tier: int = 3
    require_patent_grant: bool = False
    eu_market: bool = False
    allow_unknown_flops: bool = False
    reject_systemic_risk: bool = False
    require_cosign: bool = False
    fail_on_caveats: bool = False
    max_review_age_days: int | None = None
    today: date = date.today()


@dataclass(frozen=True)
class GateDecision:
    digest: str
    model_ref: str | None
    passed: bool
    openness_tier: int | None
    weight_spdx: str | None
    reasons: tuple[str, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "digest": self.digest,
            "model_ref": self.model_ref,
            "status": "PASS" if self.passed else "REJECT",
            "openness_tier": self.openness_tier,
            "weight_spdx": self.weight_spdx,
            "reasons": list(self.reasons),
            "warnings": list(self.warnings),
        }


def _parse_iso_date(raw: str, field_name: str) -> date:
    if not isinstance(raw, str) or not raw.isascii() or not ISO_DATE_RE.match(raw):
        raise AllowlistError(f"Invalid ISO date for '{field_name}': {raw!r} (expected YYYY-MM-DD).")
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise AllowlistError(f"Calendar-invalid ISO date for '{field_name}': {raw!r}.") from exc


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_cloud_or_latest_ref(ref: str) -> tuple[bool, bool]:
    lowered = ref.strip().lower()
    if "@" in lowered:
        name_part = lowered.split("@", 1)[0]
    else:
        name_part = lowered
    is_cloud = name_part.endswith(":cloud") or name_part.endswith("-cloud")
    is_latest = name_part.endswith(":latest")
    return is_cloud, is_latest


def normalize_digest(raw: str) -> str:
    """Normalize a SHA-256 digest into canonical 'sha256:<64-lowercase-hex>' form."""
    if not isinstance(raw, str):
        raise ValueError("Digest must be a string.")
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Digest cannot be empty.")
    if not cleaned.isascii():
        raise ValueError("Digest must contain ASCII characters only.")
    lowered = cleaned.lower()
    if lowered.endswith(":cloud") or lowered.endswith("-cloud"):
        raise ValueError(f"Cloud stub reference is not a pinned local digest: {raw!r}.")
    if lowered.endswith(":latest"):
        raise ValueError(f"Unpinned ':latest' tag is rejected; supply an exact sha256 digest: {raw!r}.")
    if "@sha256:" in lowered:
        lowered = "sha256:" + lowered.split("@sha256:", 1)[1]
    if HEX64_RE.match(lowered):
        lowered = f"sha256:{lowered}"
    if not DIGEST_RE.match(lowered):
        raise ValueError(f"Malformed SHA-256 digest (expected 'sha256:<64-hex>'): {raw!r}.")
    return lowered


def compute_file_digest(file_path: Path) -> str:
    """Stream-hash a local model artifact into canonical 'sha256:<64-hex>' format."""
    if not file_path.is_file():
        raise AllowlistError(f"Artifact file not found: {file_path}")
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(FILE_CHUNK_SIZE):
            hasher.update(chunk)
    return f"sha256:{hasher.hexdigest()}"


def validate_allowlist_document(doc: Any) -> dict[str, dict[str, Any]]:
    """Validate an allowlist JSON document and return a digest-keyed lookup map."""
    if not isinstance(doc, dict):
        raise AllowlistError("Allowlist root must be a JSON object.")

    unknown_top = sorted(set(doc.keys()) - ALLOWED_TOP_LEVEL_KEYS)
    if unknown_top:
        raise AllowlistError(f"Unknown top-level allowlist key(s): {unknown_top}")

    version = doc.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool) or version != CURRENT_SCHEMA_VERSION:
        raise AllowlistError(
            f"Unsupported schema_version: {version!r} (expected integer {CURRENT_SCHEMA_VERSION})."
        )

    models = doc.get("models")
    if not isinstance(models, list):
        raise AllowlistError("Allowlist 'models' field must be a JSON array.")

    index: dict[str, dict[str, Any]] = {}
    for pos, entry in enumerate(models):
        ctx = f"models[{pos}]"
        if not isinstance(entry, dict):
            raise AllowlistError(f"{ctx} must be a JSON object.")

        missing = sorted(REQUIRED_MODEL_KEYS - set(entry.keys()))
        extra = sorted(set(entry.keys()) - REQUIRED_MODEL_KEYS)
        if missing:
            raise AllowlistError(f"{ctx} missing required key(s): {missing}")
        if extra:
            raise AllowlistError(f"{ctx} contains unknown key(s): {extra}")

        raw_digest = entry["digest"]
        if not isinstance(raw_digest, str) or not DIGEST_RE.match(raw_digest):
            raise AllowlistError(
                f"{ctx}.digest must match canonical lowercase 'sha256:<64-hex>': {raw_digest!r}."
            )
        if raw_digest in index:
            raise AllowlistError(f"Duplicate digest in allowlist: {raw_digest}")

        if not _is_non_empty_str(entry["model_ref"]):
            raise AllowlistError(f"{ctx}.model_ref must be a non-empty string.")

        tier = entry["openness_tier"]
        if not isinstance(tier, int) or isinstance(tier, bool) or tier not in {1, 2, 3, 4}:
            raise AllowlistError(f"{ctx}.openness_tier must be an integer in {{1, 2, 3, 4}}: {tier!r}.")

        if not _is_non_empty_str(entry["weight_spdx"]):
            raise AllowlistError(f"{ctx}.weight_spdx must be a non-empty string.")

        for opt_str_key in ("dataset_license", "osaid_data_info_url"):
            val = entry[opt_str_key]
            if val is not None and not isinstance(val, str):
                raise AllowlistError(f"{ctx}.{opt_str_key} must be a string or null.")

        flops = entry["training_flops"]
        if flops is not None:
            if not isinstance(flops, (int, float)) or isinstance(flops, bool) or flops < 0:
                raise AllowlistError(
                    f"{ctx}.training_flops must be a non-negative number or null: {flops!r}."
                )

        eu = entry["eu_ai_act"]
        if not isinstance(eu, dict):
            raise AllowlistError(f"{ctx}.eu_ai_act must be a JSON object.")
        missing_eu = sorted(REQUIRED_EU_KEYS - set(eu.keys()))
        extra_eu = sorted(set(eu.keys()) - REQUIRED_EU_KEYS)
        if missing_eu:
            raise AllowlistError(f"{ctx}.eu_ai_act missing required key(s): {missing_eu}")
        if extra_eu:
            raise AllowlistError(f"{ctx}.eu_ai_act contains unknown key(s): {extra_eu}")
        for bool_key in ("art53_2_exemption_claimed", "systemic_risk_art55"):
            if not isinstance(eu[bool_key], bool):
                raise AllowlistError(f"{ctx}.eu_ai_act.{bool_key} must be a boolean.")
        for url_key in ("copyright_policy_url", "training_data_summary_url"):
            if eu[url_key] is not None and not isinstance(eu[url_key], str):
                raise AllowlistError(f"{ctx}.eu_ai_act.{url_key} must be a string or null.")

        if not isinstance(entry["cosign_verified"], bool):
            raise AllowlistError(f"{ctx}.cosign_verified must be a boolean.")

        _parse_iso_date(entry["reviewed_at"], f"{ctx}.reviewed_at")
        if entry["eol_date"] is not None:
            _parse_iso_date(entry["eol_date"], f"{ctx}.eol_date")

        companions = entry["companion_digests"]
        if not isinstance(companions, list):
            raise AllowlistError(f"{ctx}.companion_digests must be an array.")
        for c_idx, c_dig in enumerate(companions):
            if not isinstance(c_dig, str) or not DIGEST_RE.match(c_dig):
                raise AllowlistError(
                    f"{ctx}.companion_digests[{c_idx}] must match 'sha256:<64-hex>': {c_dig!r}."
                )

        caveats = entry["provenance_caveats"]
        if not isinstance(caveats, list) or not all(isinstance(c, str) for c in caveats):
            raise AllowlistError(f"{ctx}.provenance_caveats must be an array of strings.")

        index[raw_digest] = entry

    return index


def load_allowlist(path: Path) -> dict[str, dict[str, Any]]:
    if not path.is_file():
        raise AllowlistError(f"Allowlist file not found: {path}")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AllowlistError(f"Failed to read allowlist JSON '{path}': {exc}") from exc
    return validate_allowlist_document(doc)


def evaluate_candidate(
    raw_digest: str,
    allowlist: dict[str, dict[str, Any]],
    policy: GatePolicy,
    _visited: frozenset[str] | None = None,
) -> GateDecision:
    """Evaluate a single candidate model digest against the allowlist and GatePolicy."""
    visited = _visited if _visited is not None else frozenset()
    reasons: list[str] = []
    warnings: list[str] = []

    try:
        digest = normalize_digest(raw_digest)
    except ValueError as exc:
        return GateDecision(
            digest=str(raw_digest),
            model_ref=None,
            passed=False,
            openness_tier=None,
            weight_spdx=None,
            reasons=(str(exc),),
            warnings=(),
        )

    if digest in visited:
        return GateDecision(
            digest=digest,
            model_ref=None,
            passed=False,
            openness_tier=None,
            weight_spdx=None,
            reasons=(f"Cyclic companion_digests reference detected for {digest}.",),
            warnings=(),
        )

    entry = allowlist.get(digest)
    if entry is None:
        return GateDecision(
            digest=digest,
            model_ref=None,
            passed=False,
            openness_tier=None,
            weight_spdx=None,
            reasons=("Digest not found in allowlist (fail-closed).",),
            warnings=(),
        )

    model_ref: str = entry["model_ref"]
    tier: int = entry["openness_tier"]
    weight_spdx: str = entry["weight_spdx"]
    eu: dict[str, Any] = entry["eu_ai_act"]
    training_flops: float | None = entry["training_flops"]

    # 1. Model reference hygiene
    is_cloud, is_latest = _is_cloud_or_latest_ref(model_ref)
    if is_cloud:
        reasons.append(f"model_ref '{model_ref}' is a cloud stub (:cloud/-cloud), not a local weight.")
    if is_latest:
        reasons.append(f"model_ref '{model_ref}' uses mutable ':latest' tag; pin an explicit version.")

    # 2. Openness tier gate
    if tier not in {3, 4}:
        reasons.append(
            f"Openness Tier {tier} is rejected (only Tier 3 permissive weights or Tier 4 OSAID 1.0-aligned models allowed)."
        )
    elif tier < policy.min_tier:
        reasons.append(
            f"Openness Tier {tier} is below policy --min-tier {policy.min_tier}."
        )

    # 3. SPDX & patent-grant gate
    if weight_spdx not in OSI_APPROVED_WEIGHT_LICENSES:
        if weight_spdx in NON_OSI_RESTRICTED_LICENSES:
            reasons.append(
                f"weight_spdx '{weight_spdx}' is a known non-OSI / restricted license."
            )
        else:
            reasons.append(
                f"weight_spdx '{weight_spdx}' is not in the OSI-approved weight SPDX allowlist."
            )
    elif policy.require_patent_grant and weight_spdx not in EXPLICIT_PATENT_GRANT_LICENSES:
        reasons.append(
            f"weight_spdx '{weight_spdx}' lacks an explicit patent grant required by --require-patent-grant."
        )

    # 4. Tier 4 OSAID 1.0 & provenance caveats
    if tier == 4:
        if not _is_non_empty_str(entry["osaid_data_info_url"]):
            reasons.append("Tier 4 model is missing required 'osaid_data_info_url'.")
        if not _is_non_empty_str(entry["dataset_license"]):
            reasons.append("Tier 4 model is missing required 'dataset_license'.")

    for caveat in entry["provenance_caveats"]:
        cleaned = caveat.strip()
        if not cleaned:
            continue
        if policy.fail_on_caveats:
            reasons.append(f"Provenance caveat rejected (--fail-on-caveats): {cleaned}")
        else:
            warnings.append(f"Provenance caveat: {cleaned}")

    # 5. EU AI Act Art. 53(2) & 10^25 FLOPs systemic-risk threshold checks
    exceeds_threshold = (
        training_flops is not None and training_flops >= SYSTEMIC_RISK_FLOPS_THRESHOLD
    ) or bool(eu["systemic_risk_art55"])

    if exceeds_threshold and eu["art53_2_exemption_claimed"]:
        reasons.append(
            "Contradictory EU AI Act record: Art. 53(2) partial open-source exemption cannot be claimed "
            "at or above the 10^25 FLOPs systemic-risk threshold (Art. 51(2) / Art. 55)."
        )
    if exceeds_threshold and policy.reject_systemic_risk:
        reasons.append(
            "Model meets/exceeds EU AI Act systemic-risk threshold (10^25 FLOPs or Art. 55 flag) "
            "and --reject-systemic-risk is enabled."
        )
    if policy.eu_market:
        if not _is_non_empty_str(eu["copyright_policy_url"]):
            reasons.append("Missing EU AI Act Art. 53(1)(c) 'copyright_policy_url' (--eu-market).")
        if not _is_non_empty_str(eu["training_data_summary_url"]):
            reasons.append("Missing EU AI Act Art. 53(1)(d) 'training_data_summary_url' (--eu-market).")
        if training_flops is None and not policy.allow_unknown_flops:
            reasons.append(
                "Undisclosed 'training_flops' rejected under --eu-market "
                "(pass --allow-unknown-flops only after manual legal sign-off)."
            )

    # 6. Day-2 signing, EOL, and review staleness checks
    if policy.require_cosign and entry["cosign_verified"] is not True:
        reasons.append("Model is not marked cosign_verified=true (--require-cosign).")

    if entry["eol_date"] is not None:
        eol = _parse_iso_date(entry["eol_date"], "eol_date")
        if eol < policy.today:
            reasons.append(f"Model reached end-of-life on {eol.isoformat()} (as of {policy.today.isoformat()}).")

    reviewed_at = _parse_iso_date(entry["reviewed_at"], "reviewed_at")
    if policy.max_review_age_days is not None:
        age_days = (policy.today - reviewed_at).days
        if age_days > policy.max_review_age_days:
            reasons.append(
                f"Allowlist review is stale ({age_days} days old > max {policy.max_review_age_days} days)."
            )

    # 7. Recursive companion artifact checks (e.g., mmproj / adapters)
    next_visited = visited | {digest}
    for comp_digest in entry["companion_digests"]:
        comp_decision = evaluate_candidate(comp_digest, allowlist, policy, _visited=next_visited)
        if not comp_decision.passed:
            joined = "; ".join(comp_decision.reasons)
            reasons.append(f"Companion artifact {comp_digest} rejected: {joined}")
        for comp_warn in comp_decision.warnings:
            warnings.append(f"Companion {comp_digest}: {comp_warn}")

    return GateDecision(
        digest=digest,
        model_ref=model_ref,
        passed=not reasons,
        openness_tier=tier,
        weight_spdx=weight_spdx,
        reasons=tuple(reasons),
        warnings=tuple(warnings),
    )


def evaluate_ollama_tags_payload(
    payload: Any,
    allowlist: dict[str, dict[str, Any]],
    policy: GatePolicy,
    skip_remote_stubs: bool = False,
) -> list[GateDecision]:
    """Evaluate every model entry in an Ollama GET /api/tags JSON payload."""
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        raise AllowlistError("Ollama tags payload must be a JSON object containing a 'models' array.")

    decisions: list[GateDecision] = []
    for pos, item in enumerate(payload["models"]):
        if not isinstance(item, dict):
            decisions.append(
                GateDecision(
                    digest=f"models[{pos}]",
                    model_ref=None,
                    passed=False,
                    openness_tier=None,
                    weight_spdx=None,
                    reasons=("Malformed Ollama tag entry (expected JSON object).",),
                    warnings=(),
                )
            )
            continue

        name = str(item.get("name") or item.get("model") or "").strip()
        is_cloud, _ = _is_cloud_or_latest_ref(name)
        is_remote = is_cloud or bool(item.get("remote_host"))
        raw_digest = str(item.get("digest") or "")

        if is_remote:
            if skip_remote_stubs:
                continue
            decisions.append(
                GateDecision(
                    digest=raw_digest or name or f"models[{pos}]",
                    model_ref=name or None,
                    passed=False,
                    openness_tier=None,
                    weight_spdx=None,
                    reasons=(
                        f"Remote/cloud stub '{name or 'unknown'}' rejected "
                        "(pass --skip-remote-stubs to ignore remote stubs).",
                    ),
                    warnings=(),
                )
            )
            continue

        decision = evaluate_candidate(raw_digest, allowlist, policy)
        if decision.model_ref is None and name:
            decision = GateDecision(
                digest=decision.digest,
                model_ref=name,
                passed=decision.passed,
                openness_tier=decision.openness_tier,
                weight_spdx=decision.weight_spdx,
                reasons=decision.reasons,
                warnings=decision.warnings,
            )
        decisions.append(decision)
    return decisions


def fetch_ollama_tags(url: str, allow_non_loopback: bool = False) -> Any:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise AllowlistError(f"Unsupported URL scheme for --ollama-api: {parsed.scheme!r}.")
    host = (parsed.hostname or "").lower()
    if host not in LOOPBACK_HOSTS and not allow_non_loopback:
        raise AllowlistError(
            f"Refusing non-loopback --ollama-api host '{host}' without --allow-non-loopback."
        )
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AllowlistError(f"Failed to query Ollama tags API '{url}': {exc}") from exc


def _format_human(decisions: list[GateDecision]) -> str:
    lines: list[str] = []
    for d in decisions:
        status = "PASS" if d.passed else "REJECT"
        label = f"{d.model_ref} " if d.model_ref else ""
        tier_str = f"Tier {d.openness_tier}" if d.openness_tier is not None else "Tier ?"
        spdx_str = d.weight_spdx or "unknown"
        lines.append(f"[{status}] {label}({d.digest}) [{tier_str}, {spdx_str}]")
        for reason in d.reasons:
            lines.append(f"  - REJECT: {reason}")
        for warning in d.warnings:
            lines.append(f"  - WARN: {warning}")
    passed = sum(1 for d in decisions if d.passed)
    rejected = len(decisions) - passed
    lines.append(f"Summary: {passed} passed, {rejected} rejected ({len(decisions)} evaluated).")
    return "\n".join(lines)


def _d(idx: int) -> str:
    return f"sha256:{idx:064x}"


def run_self_test() -> int:
    """Offline deterministic self-test exercising all policy and schema branches."""
    example_path = Path(__file__).resolve().parent / "allowlist.example.json"
    allowlist = load_allowlist(example_path)
    as_of = date(2026, 12, 31)
    base_policy = GatePolicy(today=as_of)

    # 1. Tier 3 Apache-2.0 pass
    d1 = evaluate_candidate(_d(1), allowlist, base_policy)
    assert d1.passed, f"Expected qwen2.5-coder:7b pass, got {d1}"

    # 2. Digest normalization (bare hex & ref@sha256:)
    assert normalize_digest(f"qwen2.5-coder@{_d(1).upper()}") == _d(1)
    assert normalize_digest(f"{1:064x}") == _d(1)
    for bad in ("", "qwen2.5-coder:latest", "my-model:cloud", "my-model-cloud", "sha256:xyz", "sha256:\u0661" * 1):
        try:
            normalize_digest(bad)
            raise AssertionError(f"Expected normalize_digest to reject {bad!r}")
        except ValueError:
            pass

    # 3. Tier 4 OLMo 2 pass under --min-tier 4 --eu-market
    eu_t4_policy = GatePolicy(min_tier=4, eu_market=True, require_patent_grant=True, today=as_of)
    d2 = evaluate_candidate(_d(2), allowlist, eu_t4_policy)
    assert d2.passed, f"Expected OLMo 2 Tier 4 EU pass, got {d2}"

    # 4. Tier 3 rejected under --min-tier 4
    d1_t4 = evaluate_candidate(_d(1), allowlist, GatePolicy(min_tier=4, today=as_of))
    assert not d1_t4.passed and any("--min-tier 4" in r for r in d1_t4.reasons)

    # 5. Tier 4 Pythia Books3 caveat warns by default, rejects on --fail-on-caveats
    d3_warn = evaluate_candidate(_d(3), allowlist, base_policy)
    assert d3_warn.passed and d3_warn.warnings, f"Expected Pythia warning pass, got {d3_warn}"
    d3_fail = evaluate_candidate(_d(3), allowlist, GatePolicy(fail_on_caveats=True, today=as_of))
    assert not d3_fail.passed and any("Books3" in r for r in d3_fail.reasons)

    # 6. MIT passes default, rejects under --require-patent-grant
    d4_ok = evaluate_candidate(_d(4), allowlist, base_policy)
    assert d4_ok.passed
    d4_pat = evaluate_candidate(_d(4), allowlist, GatePolicy(require_patent_grant=True, today=as_of))
    assert not d4_pat.passed and any("patent grant" in r for r in d4_pat.reasons)

    # 7. Tier 2 non-OSI Gemma-ToU rejected
    d5 = evaluate_candidate(_d(5), allowlist, base_policy)
    assert not d5.passed and any("Tier 2" in r for r in d5.reasons) and any("non-OSI" in r for r in d5.reasons)

    # 8. >= 1e25 FLOPs with Art. 53(2) exemption claimed rejected
    d6 = evaluate_candidate(_d(6), allowlist, base_policy)
    assert not d6.passed and any("Art. 53(2)" in r for r in d6.reasons)

    # 9. --eu-market checks Art. 53(1)(c)/(d) and undisclosed training_flops
    d1_eu_strict = evaluate_candidate(_d(1), allowlist, GatePolicy(eu_market=True, today=as_of))
    assert not d1_eu_strict.passed and any("training_flops" in r for r in d1_eu_strict.reasons)
    d1_eu_allow = evaluate_candidate(
        _d(1), allowlist, GatePolicy(eu_market=True, allow_unknown_flops=True, today=as_of)
    )
    assert d1_eu_allow.passed
    d4_eu = evaluate_candidate(_d(4), allowlist, GatePolicy(eu_market=True, allow_unknown_flops=True, today=as_of))
    assert not d4_eu.passed and any("Art. 53(1)(c)" in r for r in d4_eu.reasons) and any(
        "Art. 53(1)(d)" in r for r in d4_eu.reasons
    )

    # 10. Unknown digest fails closed
    d_unknown = evaluate_candidate(_d(999), allowlist, base_policy)
    assert not d_unknown.passed and any("not found" in r for r in d_unknown.reasons)

    # 11. Multimodal companion mmproj pass
    d7 = evaluate_candidate(_d(7), allowlist, base_policy)
    assert d7.passed, f"Expected vision-8b + companion mmproj pass, got {d7}"

    # 12. Tier 4 missing OSAID fields, companion fail, cycle detection, EOL & stale review
    synthetic_doc = {
        "schema_version": 1,
        "models": [
            {
                "digest": _d(10),
                "model_ref": "bad-t4:1b",
                "openness_tier": 4,
                "weight_spdx": "Apache-2.0",
                "dataset_license": None,
                "osaid_data_info_url": None,
                "training_flops": 1e20,
                "eu_ai_act": {
                    "art53_2_exemption_claimed": False,
                    "copyright_policy_url": None,
                    "training_data_summary_url": None,
                    "systemic_risk_art55": False,
                },
                "cosign_verified": False,
                "reviewed_at": "2026-01-01",
                "eol_date": "2026-12-01",
                "companion_digests": [_d(11)],
                "provenance_caveats": [],
            },
            {
                "digest": _d(11),
                "model_ref": "cycle-a:1b",
                "openness_tier": 3,
                "weight_spdx": "Apache-2.0",
                "dataset_license": None,
                "osaid_data_info_url": None,
                "training_flops": 1e20,
                "eu_ai_act": {
                    "art53_2_exemption_claimed": False,
                    "copyright_policy_url": None,
                    "training_data_summary_url": None,
                    "systemic_risk_art55": False,
                },
                "cosign_verified": True,
                "reviewed_at": "2026-12-30",
                "eol_date": None,
                "companion_digests": [_d(12)],
                "provenance_caveats": [],
            },
            {
                "digest": _d(12),
                "model_ref": "cycle-b:1b",
                "openness_tier": 3,
                "weight_spdx": "Apache-2.0",
                "dataset_license": None,
                "osaid_data_info_url": None,
                "training_flops": 1e20,
                "eu_ai_act": {
                    "art53_2_exemption_claimed": False,
                    "copyright_policy_url": None,
                    "training_data_summary_url": None,
                    "systemic_risk_art55": False,
                },
                "cosign_verified": True,
                "reviewed_at": "2026-12-30",
                "eol_date": None,
                "companion_digests": [_d(11)],
                "provenance_caveats": [],
            },
        ],
    }
    syn_idx = validate_allowlist_document(synthetic_doc)
    d10 = evaluate_candidate(_d(10), syn_idx, GatePolicy(require_cosign=True, max_review_age_days=90, today=as_of))
    assert not d10.passed
    assert any("osaid_data_info_url" in r for r in d10.reasons)
    assert any("dataset_license" in r for r in d10.reasons)
    assert any("cosign_verified" in r for r in d10.reasons)
    assert any("end-of-life" in r for r in d10.reasons)
    assert any("stale" in r for r in d10.reasons)
    assert any("Cyclic" in r for r in d10.reasons)

    # 13. --file streaming SHA-256 & --ollama-tags-file batch check
    with tempfile.TemporaryDirectory() as tmpdir:
        sample_file = Path(tmpdir) / "weights.gguf"
        sample_bytes = b"thoughtsinwords-model-allowlist-self-test"
        sample_file.write_bytes(sample_bytes)
        expected_digest = f"sha256:{hashlib.sha256(sample_bytes).hexdigest()}"
        assert compute_file_digest(sample_file) == expected_digest

        tags_payload = {
            "models": [
                {"name": "qwen2.5-coder:7b", "digest": _d(1).removeprefix("sha256:")},
                {"name": "remote-model:cloud", "digest": _d(1), "remote_host": "https://ollama.com"},
                {"name": "gemma3:4b", "digest": _d(5)},
            ]
        }
        batch_all = evaluate_ollama_tags_payload(tags_payload, allowlist, base_policy, skip_remote_stubs=False)
        assert len(batch_all) == 3
        assert batch_all[0].passed and not batch_all[1].passed and not batch_all[2].passed
        batch_skip = evaluate_ollama_tags_payload(tags_payload, allowlist, base_policy, skip_remote_stubs=True)
        assert len(batch_skip) == 2

    print("✅ check_model.py self-test passed (all 13 policy, schema, EU AI Act, companion & batch checks verified).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fail-closed open-weight model digest allowlist gate (SPDX, Tier 3/4, EU AI Act Art. 53(2))."
    )
    parser.add_argument("--allowlist", type=Path, help="Path to allowlist JSON manifest.")

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--digest", action="append", help="Candidate sha256 digest (repeatable).")
    mode.add_argument("--file", type=Path, help="Local artifact file to stream-hash and check.")
    mode.add_argument("--ollama-tags-file", type=Path, help="Saved Ollama GET /api/tags JSON file.")
    mode.add_argument(
        "--ollama-api",
        nargs="?",
        const="http://127.0.0.1:11434/api/tags",
        help="Query local Ollama tags endpoint (defaults to http://127.0.0.1:11434/api/tags).",
    )
    mode.add_argument("--validate-allowlist", action="store_true", help="Validate allowlist schema only.")
    mode.add_argument("--self-test", action="store_true", help="Run offline deterministic self-test suite.")

    parser.add_argument("--min-tier", type=int, choices=(3, 4), default=3, help="Minimum openness tier (default: 3).")
    parser.add_argument("--require-patent-grant", action="store_true", help="Require explicit patent grant (e.g., Apache-2.0).")
    parser.add_argument("--eu-market", action="store_true", help="Enforce EU AI Act Art. 53(1)(c)/(d) & FLOPs disclosure.")
    parser.add_argument("--allow-unknown-flops", action="store_true", help="Permit null training_flops under --eu-market.")
    parser.add_argument("--reject-systemic-risk", action="store_true", help="Reject models >= 10^25 FLOPs or flagged Art. 55.")
    parser.add_argument("--require-cosign", action="store_true", help="Require cosign_verified=true.")
    parser.add_argument("--fail-on-caveats", action="store_true", help="Treat provenance_caveats as rejections.")
    parser.add_argument("--max-review-age-days", type=int, default=None, help="Reject reviews older than N days.")
    parser.add_argument("--as-of", type=str, default=None, help="Override evaluation date (YYYY-MM-DD).")
    parser.add_argument("--skip-remote-stubs", action="store_true", help="Ignore :cloud / remote_host entries in tags payloads.")
    parser.add_argument("--allow-non-loopback", action="store_true", help="Allow non-loopback --ollama-api host.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.self_test:
        try:
            return run_self_test()
        except Exception as exc:  # noqa: BLE001
            print(f"❌ self-test failed: {exc}", file=sys.stderr)
            return 2

    if args.allowlist is None:
        print("❌ Error: --allowlist is required (unless running --self-test).", file=sys.stderr)
        return 2

    try:
        allowlist = load_allowlist(args.allowlist)
        if args.validate_allowlist:
            if args.json:
                print(json.dumps({"status": "VALID", "model_count": len(allowlist)}, indent=2))
            else:
                print(f"✅ Allowlist valid: {args.allowlist} ({len(allowlist)} model entries).")
            return 0

        if args.max_review_age_days is not None and args.max_review_age_days < 0:
            raise AllowlistError("--max-review-age-days must be non-negative.")

        today = _parse_iso_date(args.as_of, "--as-of") if args.as_of else date.today()
        policy = GatePolicy(
            min_tier=args.min_tier,
            require_patent_grant=args.require_patent_grant,
            eu_market=args.eu_market,
            allow_unknown_flops=args.allow_unknown_flops,
            reject_systemic_risk=args.reject_systemic_risk,
            require_cosign=args.require_cosign,
            fail_on_caveats=args.fail_on_caveats,
            max_review_age_days=args.max_review_age_days,
            today=today,
        )

        if args.digest:
            decisions = [evaluate_candidate(raw, allowlist, policy) for raw in args.digest]
        elif args.file is not None:
            digest = compute_file_digest(args.file)
            decisions = [evaluate_candidate(digest, allowlist, policy)]
        elif args.ollama_tags_file is not None:
            payload = json.loads(args.ollama_tags_file.read_text(encoding="utf-8"))
            decisions = evaluate_ollama_tags_payload(
                payload, allowlist, policy, skip_remote_stubs=args.skip_remote_stubs
            )
        elif args.ollama_api is not None:
            payload = fetch_ollama_tags(args.ollama_api, allow_non_loopback=args.allow_non_loopback)
            decisions = evaluate_ollama_tags_payload(
                payload, allowlist, policy, skip_remote_stubs=args.skip_remote_stubs
            )
        else:
            print(
                "❌ Error: Specify one of --digest, --file, --ollama-tags-file, --ollama-api, "
                "--validate-allowlist, or --self-test.",
                file=sys.stderr,
            )
            return 2
    except (AllowlistError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"❌ Error: {exc}", file=sys.stderr)
        return 2

    all_passed = bool(decisions) and all(d.passed for d in decisions)
    if args.json:
        out = {
            "status": "PASS" if all_passed else "REJECT",
            "as_of": policy.today.isoformat(),
            "evaluated": len(decisions),
            "passed": sum(1 for d in decisions if d.passed),
            "rejected": sum(1 for d in decisions if not d.passed),
            "results": [d.to_dict() for d in decisions],
        }
        print(json.dumps(out, indent=2))
    else:
        if not decisions:
            print("[REJECT] No candidate models found to evaluate.")
        else:
            print(_format_human(decisions))

    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
