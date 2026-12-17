---
{"description":"Push committed work and merge its pull request after CI passes. Use when asked to ship or merge a branch. NOT for creating commits (committing-code), removing worktrees (cleanup-git), publishing releases (releasing-code), or coordinating developers (crew-net).","name":"shipping-pr"}
---
<!-- Codex platform guidance -->
<!-- Use this platform's installed tool names exactly for shell, file reads, and search. If a referenced helper or optional tool is unavailable, say so and continue with built-in tools. -->


# Ship a Pull Request

Ship one committed branch. A request to ship or merge authorizes the merge, not a tag or release.

1. Push the branch. Query open PRs with explicit repository, head and base; accept only successful, valid JSON and verify the returned PR matches. Only `[]` means none. Create a PR if none exists; if creation fails, query again and verify before reuse. An empty response or API error proves nothing.
2. Verify the PR head SHA matches the commit to ship. From this skill's directory, run `python3 scripts/wait-for-ci.py OWNER/REPO NUMBER SHA` (10-minute default); repeat `--require-check 'NAME'` for each expected check. `passed` requires two consecutive green polls with the same checks and all named checks present. Stability alone cannot prove that unnamed checks won't register later. Merge only with `passed` and the project's expected checks accounted for.
3. Take the branch update and merge method from project instructions, then recent merged PRs. Preserve both sides' entries on changelog conflicts. After updating the branch, push and repeat CI for the new head.
4. Merge with one plain command using literal values: `gh pr merge NUMBER -R OWNER/REPO --match-head-commit SHA` plus the project's merge-method flag if needed. Do not use `cd`, variables or pipes into a shell. If a guard or permission blocks it, report the block without a workaround.
5. Confirm the PR state is `MERGED`, then hand off to cleanup-git.
