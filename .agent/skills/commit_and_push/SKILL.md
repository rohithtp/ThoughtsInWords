---
name: Commit and Push with JJ
description: Verify repository health (verify_links.sh Checks 1-11), commit working copy changes to a target bookmark (default main), and push to remote using Jujutsu (jj).
---

# Commit and Push (JJ)

This skill executes a **guarded publication workflow** using Jujutsu (`jj`) to prevent pushing broken links, orphan files, badge drift, empty/conflicted revisions, typo bookmarks, or invalid review scorecards.

## Usage

When you want to save your progress and sync with the remote repository:

1.  **Step 1 — Verify Repository Health (Local / Sandboxed)**:
    Run the verification gate inside the workspace (auto-resolves the repository root regardless of current directory):
    ```bash
    bash .agent/skills/commit_and_push/scripts/prepare_commit.sh --verify-only
    ```
    *(Equivalent to running `bash verify_links.sh` Checks 1–11 from the repo root.)*
    * **Hard Gate Rule:** If verification exits non-zero, **abort immediately**. Do **not** run `jj describe`, `jj bookmark set`, or `jj git push` manually to bypass the failure.
    * **Self-Healing Routing:** If `verify_links.sh` reports index, badge (`[NEW]`/`[UPDATED]`), count, or broken-link errors, run the [`organize_readme`](../organize_readme/SKILL.md) skill (or fix the reported check directly), then re-run Step 1 until it exits `0`.

2.  **Step 2 — Stage Revision & Bookmark (`jj` Metadata)**:
    Immediately after Step 1 passes with zero subsequent edits, stage `@` and advance the target bookmark (`main` by default; pass a second positional argument to override). Pass `--skip-verify` when running `jj` outside the sandbox so `verify_links.sh` remains sandbox-isolated:
    ```bash
    bash .agent/skills/commit_and_push/scripts/prepare_commit.sh --skip-verify "YOUR_COMMIT_MESSAGE" main
    ```
    * **Atomic Single-Command Option:** Omit `--skip-verify` to run Steps 1 and 2 together in a single command (`prepare_commit.sh "YOUR_COMMIT_MESSAGE" main`).
    * **Built-In Preflight Guards:** `prepare_commit.sh` auto-resolves the repo root and aborts before mutating VCS state if `@` has unresolved conflicts (`exit 5`), `@` is empty (`exit 3`; override with `--allow-empty`), or the target local bookmark does not exist (`exit 4`; override with `--allow-new-bookmark`). Use `--dry-run` to preview planned `jj` actions.

3.  **Step 3 — Push Staged Bookmark to Remote (Network Step)**:
    **Only after Steps 1 and 2 exit `0`**, push the staged bookmark to the git remote:
    ```bash
    jj git push --bookmark main
    ```

## Notes
- This workflow defaults to the `main` bookmark; pass a different bookmark name as the second positional argument to `prepare_commit.sh` and to `--bookmark` when targeting another branch.
- Separating `--verify-only` (sandboxed workspace verification), `--skip-verify` (`jj` repo metadata access), and `jj git push` (network) keeps each privilege boundary minimal.
- If `jj git push` causes a conflict, run `jj git fetch` and rebase first, then re-run Steps 1 and 2 before pushing.
