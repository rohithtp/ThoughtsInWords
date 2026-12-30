# Model Allowlist Gate CLI (`utils/model-allowlist-gate/`)

**Navigation:** [Companion Utilities Index](../README.md) | [Root Overview](../../README.md) | [Plan 13](../../plan/13-companion-utilities-structure-plan.md)  
**Companion Essays:** [Open-Weight Models](../../articles/ai/open-weight-models.md) | [Local LLM Lifecycle in Ollama](../../articles/ai/local-llm-lifecycle-ollama-model-management.md)  
**License:** [MIT (`LICENSE-CODE`)](../../LICENSE-CODE) · **Runtime:** Python 3.11+ stdlib (`dependencies = []`)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Purpose & Honest Scope Boundary

[`check_model.py`](./check_model.py) is a **fail-closed policy gate** that bridges the gap between manual prose governance in [Open-Weight Models](../../articles/ai/open-weight-models.md) (Section 5) and tag-only allowlist scripts in [Local LLM Lifecycle in Ollama](../../articles/ai/local-llm-lifecycle-ollama-model-management.md) (Section 3).

> **Important Reality Check:** A raw `sha256:` digest **cannot** self-prove its SPDX license, OSAID 1.0 dataset lineage, or training FLOPs. This CLI enforces policy strictly against a **human-audited, Git-versioned JSON allowlist**—it is **not** legal advice, automated license parsing, or automatic compute-threshold inference. All digests in [`allowlist.example.json`](./allowlist.example.json) are deterministic template values for illustration and testing only.

---

## Policy Checks Enforced

1. **Fail-Closed Digest & Ref Hygiene:** Normalizes `sha256:<64-hex>` (accepting bare 64-hex or `name@sha256:...`), rejects malformed digests, rejects `:cloud`/`-cloud` stubs and mutable `:latest` tags, and rejects any digest absent from the allowlist.
2. **SPDX & Patent-Grant Gate:** Requires `weight_spdx` to match an OSI-approved allowlist (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `BSD-2-Clause`, `ISC`, `MPL-2.0`), explicitly flagging known non-OSI terms (`BSL-1.1`, `SSPL-1.0`, `ELv2`, `OpenRAIL`, `RAIL`, `Gemma-ToU`, `Llama-Community`, `Custom-MAU`, `Proprietary`). Optional `--require-patent-grant` limits acceptance to `Apache-2.0` and `MPL-2.0`.
3. **Openness Tier 3 / Tier 4 Gate:** Hard-rejects Tier `1` and Tier `2`. Default `--min-tier 3` accepts permissive OSI weights; `--min-tier 4` additionally requires non-empty `osaid_data_info_url` and `dataset_license`. Entries in `provenance_caveats` (such as `Books3` takedown notices) emit warnings by default or reject with `--fail-on-caveats`.
4. **EU AI Act Article 53(2) & `10^25` FLOPs Threshold:** Rejects contradictory records claiming `art53_2_exemption_claimed: true` when `training_flops >= 1e25` or `systemic_risk_art55: true`. Under `--eu-market`, requires non-empty `copyright_policy_url` (`Art. 53(1)(c)`) and `training_data_summary_url` (`Art. 53(1)(d)`), and rejects undisclosed `training_flops: null` unless `--allow-unknown-flops` is explicitly passed.
5. **Companion Artifact Recursion:** Recursively validates every digest listed in `companion_digests` (e.g., multimodal `mmproj` projectors or adapters) with cycle detection.
6. **Day-2 Hygiene:** Optional `--require-cosign`, `--max-review-age-days`, and automatic rejection when `eol_date` precedes `--as-of` (default: today).

---

## CLI Usage

Run via the repository's zero-bytecode runner (or directly with `python3 -B`):

```bash
# 1. Offline deterministic self-test
bash .agent/skills/organize_readme/scripts/run_python.sh utils/model-allowlist-gate/check_model.py --self-test

# 2. Validate an allowlist manifest schema
bash .agent/skills/organize_readme/scripts/run_python.sh utils/model-allowlist-gate/check_model.py \
  --allowlist utils/model-allowlist-gate/allowlist.example.json --validate-allowlist

# 3. Check a single pinned digest (JSON output)
bash .agent/skills/organize_readme/scripts/run_python.sh utils/model-allowlist-gate/check_model.py \
  --allowlist utils/model-allowlist-gate/allowlist.example.json \
  --digest sha256:0000000000000000000000000000000000000000000000000000000000000001 \
  --json

# 4. Require Tier 4 (OSAID 1.0-aligned) + explicit patent grant + EU AI Act disclosures
bash .agent/skills/organize_readme/scripts/run_python.sh utils/model-allowlist-gate/check_model.py \
  --allowlist utils/model-allowlist-gate/allowlist.example.json \
  --digest sha256:0000000000000000000000000000000000000000000000000000000000000002 \
  --min-tier 4 --require-patent-grant --eu-market

# 5. Audit a saved Ollama GET /api/tags JSON snapshot (skipping :cloud / remote_host stubs)
bash .agent/skills/organize_readme/scripts/run_python.sh utils/model-allowlist-gate/check_model.py \
  --allowlist ./my-allowlist.json \
  --ollama-tags-file ./tags.json --skip-remote-stubs

# 6. Stream-hash a local .gguf / .safetensors file and verify its digest
bash .agent/skills/organize_readme/scripts/run_python.sh utils/model-allowlist-gate/check_model.py \
  --allowlist ./my-allowlist.json \
  --file ./model.gguf
```

### Pre-Pull Hook for Ollama Section 3 Scripts

Gate a candidate digest before running `ollama pull`:

```bash
MODEL_REF="qwen2.5-coder@sha256:<verified-64-hex>"
python3 -B utils/model-allowlist-gate/check_model.py \
  --allowlist ./my-allowlist.json \
  --digest "$MODEL_REF" \
  --require-cosign --max-review-age-days 180
ollama pull "$MODEL_REF"
```

---

## Exit Codes

| Code | Meaning |
| :---: | :--- |
| `0` | All evaluated candidate digests passed policy (or allowlist schema / `--self-test` passed). |
| `1` | One or more candidate digests were rejected by policy (fail-closed). |
| `2` | Usage error, invalid allowlist JSON/schema, missing file, or non-loopback API refusal. |

---

## Allowlist Schema Summary (`schema_version: 1`)

See [`allowlist.example.json`](./allowlist.example.json) for all 7 policy-branch examples (`qwen2.5-coder:7b`, `ai2-olmo-2-7b`, `eleutherai-pythia-6.9b`, `example-mit-small-3b`, `gemma3:4b`, `example-frontier-405b`, and multimodal `example-vision-8b` + `mmproj`).

Each entry under `models[]` requires exact keys: `digest`, `model_ref`, `openness_tier` (`1`–`4`), `weight_spdx`, `dataset_license`, `osaid_data_info_url`, `training_flops`, `eu_ai_act` (`art53_2_exemption_claimed`, `copyright_policy_url`, `training_data_summary_url`, `systemic_risk_art55`), `cosign_verified`, `reviewed_at` (`YYYY-MM-DD`), `eol_date`, `companion_digests`, and `provenance_caveats`.
