# Changelog

Notable changes to this repo are recorded here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Security

- Governance setup's lint workflow installs markdownlint-cli2 with install
  scripts off and checks out without keeping a token in the git config.
  Repos that already have the workflow can add `--ignore-scripts` to its
  install step and `persist-credentials: false` to its checkout.

### Changed

- **Breaking:** the published files moved from the `dist` branch to
  `dist/` on `main`. Point Kandev Workflow Sync and Prompt Sync at branch
  `main`, directories `dist/kandev/workflows` and `dist/kandev/prompts`
  (or `dist/overlays/<name>/kandev/prompts`), and re-run `sync.sh` from
  `main` in repos that installed the starter files.
- Three field guide rules got a bold label from their own opening words:
  "Copy answers the question at that spot", "Summaries are short" and
  "When you need a decision". No word changed, but repos that installed the
  guide are offered an update.
- The nine field guide rules that still had no bold label got one from their
  own opening words, in "Before building", "Changes and delivery" and
  "Anything users see". No word changed, but repos that installed the guide
  are offered an update.
- The Batches board's Implement step labels one instruction "Checks per
  workstream", so that an eval can name it. What it asks for is the same.

### Added

- Behavior evals for the guidance (`evals/`): scenarios that check a rule
  changes what Claude and Codex agents do, comparing the full guidance,
  the guidance without that rule, and none. The report shows which rules
  add value, which a model no longer needs, and which regressed. Run them
  locally before a pull request that changes the guidance; each run's
  record, with its time, guidance commit, CLI versions and exact models,
  is committed and its report posted on the pull request. Nothing in a
  trial's paths, environment or tools tells the agent that it is a test.
  Each trial has its own home directory, so your logins stay out of reach,
  except those of the agent CLIs.
- The build fails when a starter file in `src/agents-md/` names Kandev, one
  of its tools (`src/kandev/tools.txt`), or a board or board step of more
  than one word, because people install those files without Kandev. Overlays
  aren't affected: prompts may name Kandev. In a fork, the names of your own
  boards count too.
- `evals/COVERAGE.md` shows which field guide rules and principles have a
  behavior eval, which can't have one for now and why, and which still need
  one.
- Evals can name an instruction in a step of a Kandev board, and
  `evals/run.py --changed-since` lists the board instructions a change touches.
  The first scenarios cover three behaviors of the Batches board's Implement
  step: checks between workstreams, the signal at the end, and no signal while
  work waits.
- The eval report lists the rules that change nothing, and says whether each
  can be removed or what is missing. A removed rule's scenarios stay as
  guards, which check that agents still behave well without it.
- Principle 15, fast feedback at equal quality, and a matching field
  guide rule. Agents diagnose slow runs, run VMs hardware-accelerated,
  run independent work in parallel and give each run its own copy of a
  resource the repo shares by default, size timeouts from observed
  durations, and tell the operator when a small change on their side
  would save a lot of time. They shorten the timeout of a check that
  passes by timing out, or say what a shorter one would save. Principle 8
  no longer calls agent time cheap. Batches and Triage run the full CI
  command once per step instead of after every workstream or fix, and
  skip it on a commit that already passed. After a rebase onto a base
  that moved, every Open PR step runs the local checks covering the
  incoming changes before publishing: those that run on every change, and
  any local once-per-PR check whose paths they touch. Fan-out rules for
  sharing the machine queue only for resources that cannot be shared.
- The field guide has the user put secrets in the environment or a
  secret store instead of pasting them in chat.
- The `kandev-workspace` prompt gives the boards' code-writing steps the
  Kandev-specific rules: the operator sees only the task's worktree,
  credentials come from a Workspace secret bound to the repository, shared
  settings sit in one `.env` that new worktrees link to, and scratch goes
  under `/tmp/<task-slug>/`.
- Agents clean up their scratch when their work is done: the field guide
  says so, batches delete theirs before handing off, and the Open PR steps
  delete what is left. Each keeps only what someone may still use, and
  says what it kept. In the field guide this covers what piles up over
  long work, and the deliverable, as the user sees it, is left alone.
- Public release under the MIT license. The starter files install and
  update without a GitHub login.
- The governance lint checks that README.md has Installation, Usage and
  License headings, and that CHANGELOG.md has an Unreleased heading.
