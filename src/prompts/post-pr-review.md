POST-PR REVIEW — a hook for extra review after a pull request opens. Maintained in the agent-field-guide repo (src/prompts/post-pr-review.md) and synced into Kandev as a saved prompt; never copy it into product repos. This shared default runs no extra review. A personal overlay may replace this prompt with its own (for example a Copilot review, or a second agent from another provider), and any replacement must follow these rules:
- Start it as soon as the draft PR is open, while the CI watch runs; never before the PR exists.
- Finish it, time out, or record that it was skipped before the PR is marked ready, and never mark the PR ready while it is still pending.
- Triage every finding: fix what is valid (run the affected checks locally, then commit, push every fix together, and re-watch checks), dismiss the rest with a one-line reason each, and ask the operator about genuine design decisions.
- Hand the report step one summary: the review run, findings fixed, dismissed (with reasons), and left open.
- It may add the line "Auto-merge repos: mark ready" when the operator has chosen to let PRs merge automatically; without that line, the auto-merge check in "pr-ready" keeps such PRs as drafts.

Default: no extra review runs. Nothing to start; the report says "Extra review: none".
