PR READY — operator-owned rules for marking a pull request ready for review. Maintained in the agent-field-guide repo (src/prompts/pr-ready.md) and synced into Kandev as a saved prompt; never copy it into product repos.

1. WHEN: only when every check is green and the post-pr-review work is complete, timed out, or skipped.
2. AUTO-MERGE CHECK, before marking ready: decide whether marking this PR ready can merge it without a human. Look for any of:
   - a workflow under .github/workflows that merges pull requests once they are ready or their checks pass (for example flywheel, `gh pr merge --auto`, `enablePullRequestAutoMerge`, or a merge bot);
   - repo agent guidance, CONTRIBUTING, or README saying ready PRs merge automatically;
   - auto-merge already enabled on this PR (`gh pr view <number> --json autoMergeRequest`).
   If none is found, mark it ready: `gh pr ready <number>`. If one is found and the post-pr-review prompt carries the line "Auto-merge repos: mark ready", mark it ready. Otherwise leave the PR as a draft and tell the operator, in one plain line in the report, that this repo merges ready PRs automatically, so they should mark it ready themselves when they are satisfied. Never enable auto-merge yourself.
3. AFTER: never push to the branch after marking ready. If a late fix is unavoidable, `gh pr ready --undo <number>` first, push, re-watch checks until green, then repeat this check.
