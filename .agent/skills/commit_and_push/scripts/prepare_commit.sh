#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../../.." && pwd)"

usage() {
  cat <<'EOF'
Usage:
  bash .agent/skills/commit_and_push/scripts/prepare_commit.sh [OPTIONS] "<commit_message>" [bookmark]
  bash .agent/skills/commit_and_push/scripts/prepare_commit.sh --verify-only

Options:
  --verify-only         Run verify_links.sh (Checks 1-11) from repo root and exit without touching jj.
  --skip-verify         Skip verify_links.sh (use only immediately after --verify-only passed with zero edits).
  --allow-empty         Allow staging when working copy (@) has no file changes.
  --allow-new-bookmark  Allow creating a new local bookmark if [bookmark] does not already exist.
  --dry-run             Run preflight guards and print planned jj actions without mutating VCS state.
  -h, --help            Show this help message and exit.
EOF
}

VERIFY_ONLY="false"
SKIP_VERIFY="false"
ALLOW_EMPTY="false"
ALLOW_NEW_BOOKMARK="false"
DRY_RUN="false"

POSITIONAL=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --verify-only)
      VERIFY_ONLY="true"
      shift
      ;;
    --skip-verify)
      SKIP_VERIFY="true"
      shift
      ;;
    --allow-empty)
      ALLOW_EMPTY="true"
      shift
      ;;
    --allow-new-bookmark)
      ALLOW_NEW_BOOKMARK="true"
      shift
      ;;
    --dry-run)
      DRY_RUN="true"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      while [[ $# -gt 0 ]]; do
        POSITIONAL+=("$1")
        shift
      done
      ;;
    -*)
      echo "❌ Error: Unknown option '$1'." >&2
      usage >&2
      exit 2
      ;;
    *)
      POSITIONAL+=("$1")
      shift
      ;;
  esac
done

if [[ "$VERIFY_ONLY" == "true" && "$SKIP_VERIFY" == "true" ]]; then
  echo "❌ Error: --verify-only and --skip-verify cannot be combined." >&2
  exit 2
fi

if [[ ${#POSITIONAL[@]} -gt 2 ]]; then
  echo "❌ Error: Expected at most 2 positional arguments (<commit_message> [bookmark]), got ${#POSITIONAL[@]}." >&2
  usage >&2
  exit 2
fi

cd "$REPO_ROOT"
if [[ ! -f "$REPO_ROOT/verify_links.sh" ]]; then
  echo "❌ Error: Could not locate verify_links.sh at resolved repo root: $REPO_ROOT" >&2
  exit 2
fi

COMMIT_MSG="${POSITIONAL[0]:-}"
BOOKMARK="${POSITIONAL[1]:-main}"

if [[ "$VERIFY_ONLY" != "true" ]]; then
  if [[ -z "${COMMIT_MSG// }" ]]; then
    echo "❌ Error: Commit message is required." >&2
    usage >&2
    exit 2
  fi
  if [[ -z "${BOOKMARK// }" ]]; then
    echo "❌ Error: Bookmark name cannot be blank." >&2
    exit 2
  fi
fi

if [[ "$SKIP_VERIFY" == "true" ]]; then
  echo "⏭️  [Step 1/3] Verification skipped (--skip-verify); ensure verify_links.sh Checks 1-11 just passed with zero edits."
else
  echo "🔍 [Step 1/3] Running repository verification gate (verify_links.sh Checks 1-11)..."
  bash "$REPO_ROOT/verify_links.sh"
fi

if [[ "$VERIFY_ONLY" == "true" ]]; then
  echo "✅ Verification gate passed (Checks 1-11). Ready for jj staging."
  exit 0
fi

if ! command -v jj >/dev/null 2>&1; then
  echo "❌ Error: 'jj' executable not found on PATH." >&2
  exit 2
fi

echo "🛡️  [Preflight] Checking working copy (@) state and bookmark '${BOOKMARK}'..."

IS_CONFLICT="$(jj log --no-graph -r @ -T 'if(conflict, "true", "false")')"
if [[ "$IS_CONFLICT" == "true" ]]; then
  echo "❌ Error: Working copy (@) has unresolved conflicts. Resolve conflicts before staging." >&2
  exit 5
fi

IS_EMPTY="$(jj log --no-graph -r @ -T 'if(empty, "true", "false")')"
if [[ "$IS_EMPTY" == "true" && "$ALLOW_EMPTY" != "true" ]]; then
  echo "❌ Error: Working copy (@) has no file changes. Pass --allow-empty to override." >&2
  exit 3
fi

if [[ "$ALLOW_NEW_BOOKMARK" != "true" ]]; then
  LOCAL_BOOKMARKS="$(jj bookmark list -T 'if(!remote && present, name ++ "\n")')"
  if ! printf '%s\n' "$LOCAL_BOOKMARKS" | grep -Fxq -- "$BOOKMARK"; then
    echo "❌ Error: Local bookmark '${BOOKMARK}' does not exist. Check for typos or pass --allow-new-bookmark to create it." >&2
    exit 4
  fi
fi

if [[ "$DRY_RUN" == "true" ]]; then
  echo "🧪 [Dry Run] Preflight guards passed. Planned VCS actions:"
  echo "   - jj describe -m \"$COMMIT_MSG\""
  echo "   - jj bookmark set \"$BOOKMARK\" -r @"
  exit 0
fi

echo "📝 [Step 2/3] Describing working copy revision (@)..."
jj describe -m "$COMMIT_MSG"

echo "🔖 [Step 3/3] Advancing bookmark '${BOOKMARK}' to current revision (@)..."
jj bookmark set "$BOOKMARK" -r @

echo "✅ Pre-push gate passed and bookmark '${BOOKMARK}' staged at @. Ready for: jj git push --bookmark ${BOOKMARK}"
