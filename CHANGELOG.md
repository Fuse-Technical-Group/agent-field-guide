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
- "Proportionate defenses", in the principles and the field guide, says to treat
  passwords and tokens as random: check that one is set, never what it says.
  The Triage, Batches and Review boards say the same. Repos that installed the
  guide are offered an update.
- Principle "Spend cheap time to buy expensive time" is two sentences: before
  work reaches a person, scripts and agents do all of it they can, and the
  person gets a decision, not a dataset.
- Principles "Boring edges, novel core" and "Ship on current dependencies" and
  five field guide rules have new wording, because agents often ignored them.
  Every change to code includes the dependency upgrade, once per PR, also when
  nobody asks for it. A standard format is used for everything it has a place
  for. UI copy stops after one sentence. Each value in a real person's record is
  personal, also without the name. A new screen counts as design work, even when
  the request says nothing about looks. What the rules ask for is otherwise the
  same, with two additions for design work: a skill that only makes images
  doesn't count as a design skill, and an agent that has no design skill says so
  in its report. Repos that installed the guide are offered an update.
- Principle "CI minutes are not free" and the field guide's "CI minutes cost
  money" rule say what
  CI is for: other platforms, deploys that need CI's secrets, special
  infrastructure or hardware, and enforcing a check where a bad merge would
  break production. Everything else runs in the repo's local check command.
  Six wasteful patterns need a recorded reason, and PR review lens B flags
  them. That a check is required to merge is not such a reason.
- "Fast feedback at equal quality", in the principles and the field guide, says
  to share one instance across tests that only read, isolate tests that write,
  and cache slow installs and builds. New tests don't copy one that starts its
  own slow instance, and runs the docs keep apart go in parallel when each can
  have its own copy of what they share.
- The principles and "Fast feedback at equal quality" say to run only named tests
  until the one full run is expected to pass, and not to run everything before a
  change as a baseline. "Test first" says to run only the new test to see it fail.
  When runs took minutes or had to take turns, the last line of the report says what
  would make the next one shorter, with an estimate for exactly that change. Repos
  that installed the guide are offered an update.
- Governance setup offers a pre-push hook that runs the local check command
  for the pushed files, in place of the pre-commit hook. An existing
  pre-commit hook stays, and a `Governance setup:` line that names one now
  builds the pre-push hook. Setup adds the governance lint CI workflow only
  when the repo's check plan puts that lint in CI, and the workflow installs
  its linter with install scripts off and keeps no token in the git config.
- Boards run the command on a repo's `Local check:` line, carry it to batches
  in a `Local check:` footer, and read `.github/workflows` only when a repo
  has no such line. The older `CI command:` footer still works.
- Batches finish with the done signal alone. The Batches board no longer tells
  agents to set a task's state with `update_task_state`, which Kandev doesn't
  offer them. When all batches of a Planning or Design task are in Done and it
  hasn't moved on, start it: it now moves itself to "Integrate & Review".
- The Batches board's Implement step spells out the order of work, under the label
  "Checks per workstream": a workstream's failing tests, code, checks and commit,
  and only then the failing tests of the next one. Claude often wrote several
  workstreams first and tested them together. The summary now names the command
  that checked each workstream.
- The field guide's "Clean up scratch" keeps agents from deleting what they didn't
  make. They list what is already there before the first run. At the end they print
  the exact names, check them, and only then delete. What the user asked for stays,
  and so does a log that a project's own tool keeps about its runs.
  The rule also says that build cache outlives its image. Claude used to delete the
  user's own containers and volumes, because a name prefix matched them too. Both
  agents still often leave build cache behind. Repos that installed the guide are
  offered an update.
- The clean-up at the end of the Batches, Planning, Design and Triage boards keeps
  agents from deleting containers and files that others made. They first list what
  is there, then delete their own by full name, never by a prefix, pattern, filter
  or prune. In trials Claude deleted the user's containers there too.
- **Breaking:** rules that change nothing are gone. In the evals, Claude and Codex
  did the same without them. Their scenarios stay, to show when that changes.
  Repos that installed the guide are offered an update. To keep a rule, add it to
  your `AGENTS.md` outside the guide's markers.
  - Field guide: "A failing test is evidence", "Compatibility depends on who
    relies on it", "Don't rebuild what others maintain", "Summaries are short",
    "Use the project's design tokens and components" and "When a feature request
    or bug report leaves out something".
  - Principles: "Compatibility is set per task, defaulted from deployment status",
    "Velocity batching", "Simplify the leaves, keep the edges dense", "Don't
    rebuild what others maintain" and "A failing test is evidence, not an
    obstacle".
- **Breaking:** two field guide rules are gone because agents ignored them: "Build
  the thinnest end-to-end slice" and "One name per thing".
- **Breaking:** the principles have new numbers: 3 is now 2, 4 is 3, 7 is 4, 8 is 5,
  10 is 6, 12 is 7, 13 is 8, 14 is 9 and 15 is 10. The prompts and boards cite a
  principle by its title. If a text of yours cites a number, use the title too.
- The Batches board's Implement step no longer has its own instruction to
  signal, because agents signalled the same without it in the evals. The step
  still waits for the signal, and Kandev itself asks agents for it. If tasks
  stall in Implement or move on unfinished after this update, look here first.

### Added

- `Local check: <command>`: one line in a repo's agent guidance file names
  the command that runs its local checks. Given a git ref, the command runs
  only the checks that the files changed since that ref need. Agents run it
  given a ref before every push, and once with no argument on the pull
  request's final tree.
- The check plan: a table in REQUIREMENTS.md, or in the agent guidance file,
  with one row per CI job and per expensive local check. It records what each
  guards, how bad a miss would be, the evidence, how often it runs and where.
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
- Principle "Fast feedback at equal quality" and a matching field guide rule.
  Agents diagnose slow runs, run VMs hardware-accelerated, run independent work
  in parallel and give each run its own copy of a resource the repo shares by
  default, size timeouts from observed durations, and tell the operator when a
  small change on their side would save a lot of time. They shorten the timeout
  of a check that passes by timing out, or say what a shorter one would save.
  Batches and Triage run the full CI command once per step instead of after
  every workstream or fix, and skip it on a commit that already passed. After a
  rebase onto a base that moved, every Open PR step runs the local checks
  covering the incoming changes before publishing: those that run on every
  change, and any local once-per-PR check whose paths they touch. Fan-out rules
  for sharing the machine queue only for resources that cannot be shared.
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
