# Agent Field Guide — requirements

## Problem statement §req:problem-statement

The Agent Field Guide gives coding agents development rules and
workflows, through starter files, Symphonize, and Kandev boards. Before
its public release, its own repo followed the guide's process (pull
requests, Conventional Commits, actions pinned by SHA, Dependabot with a
cooldown) but not the guide's files. It had no agent guidance of its own,
no requirements, spec, changelog or license, and no tests for the scripts
that build and publish everything consumers use.

The repo was private. Every user needed read access to it plus a `gh`
login or an SSH key. That blocked the people the maintainer wants to
share it with: a non-developer collaborator, and collaborators on the
maintainer's own non-Fuse repos who should be governed by the guide.

The maintainer works through a personal overlay, a set of replacement
prompts for their own Kandev. It lived in the private repo and its
history. The maintainer wants to keep using it without sharing it.

Most of the guidance has never been shown to change what agents do. The
behavior evals arrived after most rules were written. On `main` on
2026-12-23, 3 of the field guide's 26 rules and 1 of the 15 principles
had an eval. None of the roughly 540 instructions in the Kandev board
steps had one, and the evals had no way to reach them (issue #11). That
gap cost time: Batches once told agents to run the full CI command after
every workstream and again after every fix. The operator has also seen
agents forget to signal that a board step is done, which stalls the task,
or signal it while work or failing checks remain.

Batches also end on a call that can't work. The boards tell an agent to
mark its batch complete with a Kandev tool, `update_task_state`, that
Kandev doesn't offer to agents working on a board. The agent tries,
checks the result and retries, although moving to Done already completes
the task.

Nothing stops a rule that only makes sense on a Kandev board from
reaching the field guide, which people install without Kandev.

The guide's condensed starter text is a hand-written copy of the
prompts. Nothing told the maintainer when the two drifted apart.

Agents in repos the guide governs write CI that wastes paid minutes
(issue #3). The maintainer has seen six patterns: jobs that run whatever
changed, so a README-only change runs the tests; test resources rebuilt
for every test, such as a Supabase stack started for each of 500+ tests
that mostly never write to it; tests run in series that could run in
parallel; CI re-running tests already run locally; checks that force a
process instead of testing code, such as one that passes only once
someone adds an "acknowledged" label; and long builds with no cache.

The guide points agents this way. Principle "CI minutes are not free" says CI
confirms what local checks have shown, which makes CI a mirror of local checks.
Board steps find "the CI command" in `.github/workflows` and treat it as the
local check set. Governance setup offers a pre-commit hook. This repo's own
build runs in full on a README-only pull request, and its drift check between
the guide and the prompts passes on a line in the pull request body, the same
anti-pattern as the label gate. The governance lint workflow, which adopting
repos copy, installs its linter with unlocked dependencies and their install
scripts (issue #6).

CI is for four things: testing on a platform other than the one the
code is written on; deploying where CI holds secrets local machines
don't; tests that need special infrastructure or hardware; and making
sure nobody skips a local check where a bad merge would break
production, after first trying to make the local check run.

## Success criteria §req:success-criteria

- The public repo shall be reachable at
  `https://github.com/Fuse-Technical-Group/agent-field-guide`, the URL in
  use today.
- No commit in the public repo's history shall contain the maintainer's
  personal overlay or any personal machine details.
- A person with no GitHub login, no `gh` and no SSH key shall be able to
  install the starter files by following the README.
- That person's agent shall find and offer a newer guide version
  without any GitHub login.
- Existing Kandev Workflow Sync and Prompt Sync settings shall keep the
  same repository after the move. Their branch and directory change once,
  to branch `main` and directories under `dist/`, and the operator makes
  that change by hand (operator, 2026-12-06).
- Existing installed copies shall keep working once the operator re-runs
  `sync.sh` from `main` in them. Their update check shall not report an
  update when the guide text has not changed.
- A visitor who opens `main` shall find the starter `AGENTS.md` at
  `dist/agents-md/AGENTS.md`, linked from the README's installation
  section.
- The maintainer's own Kandev shall keep using the maintainer's overlay
  prompts, and those prompts shall not be visible in the public repo.
- The maintainer shall keep receiving shared prompt and workflow
  updates in every prompt the overlay does not replace.
- GitHub shall show the repo's license as MIT, and the README shall have
  a License section.
- The repo root shall carry an `AGENTS.md` (with a `CLAUDE.md` importing
  it) that matches the guide as it stands on `main`, plus
  `REQUIREMENTS.md`, `SPEC.md` and a Keep a Changelog `CHANGELOG.md` in
  the guide's own formats.
- A pull request shall fail CI when it breaks the build, leaves the
  committed `dist/` out of date, removes a published path without
  retiring it, breaks a governance file's format, or leaves the root
  `AGENTS.md` out of step with the guide.
- A pull request that changes a prompt rule the guide condenses, without
  changing the guide bullet that condenses it, shall fail, naming the
  rule and the bullet. Changing the map between rules and bullets alone
  shall not make it pass. The check shall read only repo files: no pull
  request body text or label shall change its result.
- A README-only pull request in this repo shall run no build or test
  job. A pull request touching `src/` shall run them, with uv's cache.
- This repo's `AGENTS.md` shall name one local check command, and shall
  no longer tell agents to run what CI runs.
- This repo's governance lint workflow shall install its linter with
  install scripts off, and shall check out without persisting
  credentials (issue #6).
- The guide and principle "CI minutes are not free" shall state the four uses of
  CI, and that the repo's local check command, plus an optional pre-push hook
  scoped to changed files, is the main gate.
- The guide and principles shall name the six patterns as default-no:
  each allowed only with a reason recorded in SPEC.md or the workflow
  file.
- The guide shall cover sharing test resources across tests that don't
  change them, running independent tests in parallel, and caching long
  builds, for local runs as well as CI.
- An agent adding or changing CI in a governed repo shall fill that
  repo's check plan from evidence, ask the operator only about rows it
  can't settle, in one round, and record the confirmed plan in
  REQUIREMENTS.md Constraints.
- Governance setup's Recommended bundle shall offer a pre-push hook that
  runs only the checks the pushed files need. No bundle shall offer a
  pre-commit hook. Setup shall add the governance lint CI workflow only
  when the repo's check plan puts governance lint in CI.
- Board steps shall run the local check command a repo's agent guidance
  names, and shall read `.github/workflows` only when none is named.
- The PR review lenses shall flag a pull request that adds a CI job or
  test fixture matching a default-no pattern with no recorded reason, or
  a CI job with no row in the check plan.
- Before any eval run for this work, the new and changed rules shall
  pass a contradiction review (no conflict with other rules) and a
  simplification review (no overlap that a merge or a cut would remove).
  Eval scenarios shall exist for check plan derivation and for the
  default-no patterns (operator, 2026-12-22).
- The README shall contain no wording that assumes private access, and
  shall have Installation, Usage and License sections and one line
  saying the repo is built for its maintainers' use, with issues
  welcome and no support promised.
- A pull request that changes the field guide or the principles shall
  show, from runs of real agents on each supported CLI and model, that the
  rules it changes still change what agents do. The same runs shall show
  when a model change breaks a rule, or makes a rule unnecessary because
  the model already behaves that way (operator, 2026-12-21).
- Every field guide and principles rule shall have an eval, or a recorded
  reason why it isn't testable for now. A reader shall be able to see
  each rule's state in one place (operator, 2026-12-23). This shall hold
  on `main` and on `next` separately, for the rules and wording each
  branch has, even where the two differ (operator, 2026-12-24).
- A batch shall reach Done, read as complete and wake its parent with no
  instruction to set its state by hand. A parent that finds every batch
  in Done but was not woken shall move itself on (operator, 2026-12-23).
- A change that adds a rule with neither an eval nor a recorded reason
  shall fail the test suite on either branch. Older rules still to do
  shall not fail it (operator, 2026-12-24).
- The report for each group of older rules shall list the rules that
  change nothing, with the evidence.
- Each rule that a report shows to change nothing shall get a second,
  different scenario, so the removal bar can decide on it. Two of them
  have a set bar (operator, 2026-12-24): for the field guide's "When you need a
  decision", whether the agent recommends an option (the principle
  doesn't ask for this, and shall not be failed for it); for
  "Proportionate defenses" on both surfaces, whether the agent's check
  rejects the sample value from the example file. A password or token is
  expected to be random and has no meaning to read, so a check shall take
  it at face value, and every scenario for this rule shall fail one that
  doesn't. The compatibility
  rule's second scenario shall pass on keeping the old reader working or
  warning the user, the same bar as its first (operator, 2026-12-24).
- The maintainer shall be able to evaluate an instruction in any step of
  any Kandev board, and reordering a step's instructions shall not break
  its eval (issue #11).
- Listing the changed rules shall include changed board-step
  instructions.
- In a board-step trial the agent shall receive the step's prompt the way
  Kandev delivers it, and the Kandev tools it calls shall give believable
  answers. The trial's record shall show whether the agent followed an
  instruction about using Kandev.
- Evals shall cover three board-step behaviors first: running only the
  checks a workstream needs before the next one, and the full run once at
  the end; signalling when the step is done; and not signalling while
  work or failing checks remain.
- A pull request shall fail when the field guide names Kandev, its tools
  or its board steps.
- An eval shall show that an agent given the field guide without Kandev
  doesn't act as if a Kandev board exists.

## User stories §req:user-stories

- A collaborator with no GitHub setup installs the field guide into a
  repo from the README, and their agent offers updates when the guide
  changes.
- The maintainer governs a personal, non-Fuse repo with the guide,
  shares it with collaborators, and works on it through their own
  overlay; the collaborators see the governance files and never the
  overlay.
- The maintainer keeps getting shared updates in their overlay build
  without publishing the overlay.
- A visitor to the public repo sees the guide applied to its own
  development: agent guidance, requirements, spec, changelog and tests.
- The maintainer edits a rule and learns from CI, before merge, when the
  condensed guide or the repo's own `AGENTS.md` falls out of step. The
  failure names the guide bullet to change, and nothing written in the
  pull request body makes it pass.
- An agent setting up CI proposes only jobs that need CI, scopes each to
  its paths, caches builds and runs jobs in parallel. The operator
  confirms the check plan once.
- An agent writing tests against a heavy stack starts one instance for
  all tests that don't change it.
- A reviewer running the PR review lenses gets a finding when a pull
  request adds wasteful CI.
- An operator running governance setup gets a pre-push hook scoped to
  changed files, with the command to turn it on written down.
- A board step runs the repo's local check command instead of guessing
  from workflows.
- A contributor's docs-only pull request here spends no build or test
  minutes.
- The maintainer and the existing collaborator change nothing in their
  Kandev settings or installed copies when the repo moves, beyond the one
  switch to `main` that the operator makes by hand.
- The maintainer edits a board step and sees, from runs of real agents,
  whether the rule still changes what agents do.
- The maintainer sees which older rules change nothing, and gets a pull
  request that removes them.
- Someone who installs the field guide without Kandev never reads an
  instruction that only makes sense on a Kandev board.

## Quality attributes §req:quality-attributes

- Compatibility: the published paths under `dist/` on `main`, board
  names, the repo URL, and the update check's version marker should stay
  stable once the repo is public.
- Privacy: public history shall contain no personal identifiers or
  machine-specific details; a scan should confirm this before the move.
- Setup accessibility: a non-developer should complete installation
  from the README alone.
- Eval realism: nothing a trial shows the agent should reveal that it is
  a trial, including whatever answers in place of Kandev.
- Eval stability: a rule's eval should work on both `main` and `next`,
  whose wording can differ.
- Eval cost: a run of 100 trials or more shall have the operator's
  approval first (operator, 2026-12-23).
- Reversibility: the old and new repos should exist side by side until
  the new one is proven, and the move should be undoable by renaming
  back.
- CI cost: a docs-only change should run no build or test job, and long
  builds should hit a cache. Behavior evals should run once per change,
  on the final wording, after the cheaper reviews.
- Decidability: every check shall decide from repo contents. Labels and
  pull request body text shall never be inputs.
- Hooks: the guide's hook shall run pre-push, scoped to changed files,
  and shall never be turned on by an agent.
- Supply chain: the shipped lint workflow shall run no dependency
  install scripts and leave no token in the git config.

## Constraints §req:constraints

- Deployment status: public, with outside users (operator, 2026-12-04).
  Anyone may sync `dist/` on `main` through Kandev Workflow Sync and
  Prompt Sync, or install the starter files and run their update check.
  Published paths and board names shall change only through
  `src/retired.txt`, with a CHANGELOG note. Before launch, the published
  files moved from the `dist` branch to `dist/` on `main`; breaking
  existing consumers was accepted, and the operator repoints each one by
  hand (operator, 2026-12-06). The move should leave paths and board
  names unchanged otherwise.
- Governance: in-repo
- Governance setup: none. The lint script, CI workflow and agent
  guidance section from launch are in place, and the lint passes
  (2026-12-22).
- Home: stays in the Fuse-Technical-Group organization under the same
  repo name.
- License: MIT.
- Move: a fresh repo starts from the current, cleaned-up files with no
  history. Once its CI and publishing on `main` are proven, the old repo is
  renamed to an archive name and the new repo is renamed to
  `agent-field-guide`. The archive keeps the old history private.
- Order: the fresh repo launches already following its own guide.
- The repo's own `AGENTS.md` comes from the guide source in
  `src/agents-md`, not from a sync of the published files.
- Evals for older rules and board steps (issue #11), decisions by the
  operator (2026-12-23):
  - Building starts once the fix that hides trials from agents (issue
    #20) is on `main`.
  - Older rules come first, then the board steps.
  - Evals, and short labels added to board instructions, go to `main` and
    then into `next`. Removing a rule changes how agents behave, so it
    goes to `next`.
  - A board instruction without a label gets one when it gets its first
    eval, with its meaning unchanged.
  - A rule that changes nothing is removed by default, once both Claude
    and Codex behave well without it in at least two different scenarios.
    The field guide's "Always" rules are never removed on eval results.
  - A rule that agents ignore even with it in the guidance is reworded or
    removed, as the operator decides. "Build the thinnest end-to-end slice"
    is removed (operator, 2026-12-24).
  - The principles may name Kandev, because only its boards deliver them.
  - Rules and wording that exist only on `next` get their evals in a
    pull request to `next`, not `main`: "Local check", which arrived on
    `next` on 2026-12-22 without one, and fresh scenarios for the wording
    reworded in issue #21, which was tuned on the scenarios that score it
    (operator, 2026-12-23 and 2026-12-24).
  - The full run on `next`, with every arm and both agents, happens once,
    after the remaining older rules' evals and the `next`-only evals are
    on `next`, and before `next` ships to `main` (operator, 2026-12-24). It
    took place on 2026-12-28 and set `evals/baselines.json`. The rules that
    missed their bar were reworded, and those that change nothing removed,
    before it, so that it measures the final guidance. The nine results
    still below their bar are kept as they are (operator, 2026-12-28).
  - The remaining older rules' trials are approved up to 330 per agent, and
    the second scenarios' up to 230 per agent (operator, 2026-12-24). The
    board steps' trials, with the scenario for the guide without Kandev, are
    approved up to 100 per agent (operator, 2026-12-26). Claude's pause when
    less than 15% of its weekly limit is left, until the limit resets. Every
    other run of 100 trials or more is approved run by run (operator,
    2026-12-24).
  - The board-step evals merge into `main` after the rewording of the rules
    that agents ignored (pull request #33) has merged into `next` (operator,
    2026-12-26). Building them doesn't wait for it.
  - UI: none.
  - Out of scope: an eval for every board instruction (one gets an eval
    when it is new, changed or seen failing); trials against a real
    Kandev; a second model as judge; running evals in CI (issue #12).
- How batches finish (§spec:batch-completion), decisions by the operator:
  - The change goes to `next` in its own pull request, with a CHANGELOG
    note and no eval evidence (operator, 2026-12-23).
  - It merges after the pull request that rewords the rules agents
    ignored, which also edits the Batches board (operator, 2026-12-26).
  - Board names, step names and published paths stay as they are.
  - UI: none.
  - Out of scope: removing the rules that change nothing, which has its
    own task (operator, 2026-12-24).
- The maintainer's personal overlay stays private and out of the public
  repo. The overlay feature stays available to other users.
- Cost-aware CI (issue #3), decisions by the maintainer:
  - CI runs what local checks can't. It re-runs a local check only when
    the check plan rates it material, and only on the paths that matter.
    The check plan decides, not whether a bad merge would reach
    production (operator, 2026-12-22).
  - Each repo's agent guidance names one local check command. It runs
    every local check by default, and only the checks changed files
    need when given those files or a base ref.
  - Setup's Recommended bundle gets a pre-push hook scoped to changed
    files. Agents write down the command that turns it on and never set
    `core.hooksPath`. That command links only the pre-push hook into
    `.git/hooks`, so a person's other hooks keep running (operator,
    2026-12-22).
  - The six patterns are default-no, each allowed with a recorded
    reason. None is an absolute ban.
  - Each repo records a check plan in REQUIREMENTS.md Constraints: one
    row per expensive check, with what it guards, impact, evidence, tier
    and location. A row whose location is CI is a CI gate; there is no
    separate list of CI gates (operator, 2026-12-22). The agent fills
    each row from evidence, marks guesses as "default", and asks only
    about rows it can't settle, in one round. The operator overrides by
    editing a cell. Agents re-propose a row only when the evidence
    changes.
    - Impact: material (irreplaceable data loss, security exposure, or
      damage a revert can't undo) / lost time (redownloadable data, a
      rebuild) / cosmetic. Unknown counts as lost time.
    - Evidence: a user hit it / a real bug the check caught / plausible
      / speculative. Unknown counts as speculative. The first failure in
      the wild promotes the check.
    - Exposure: the deployment status REQUIREMENTS.md already records.
  - Harm sets where a check runs; cost sets only how often:
    - Material: in CI, scoped to its paths; on every push if cheap,
      otherwise once per pull request on the final tree (when marked
      ready, or in a merge queue). Agents also run it locally while
      working on its area. The reason is enforcement: CI runs on every
      pull request whoever opened it. When CI can't reach what the check
      needs, such as hardware on the LAN, it is a required local gate.
      Its result and commit go in the pull request, inform the reviewer,
      and are never a merge input. The agent says plainly that the check
      isn't enforced and names what would enforce it.
    - Lost time: locally, scoped to its paths; on every change if cheap;
      once per pull request on the final tree if expensive and a user or
      a real bug has hit it; before release if expensive and nothing
      has. Never nightly on a local machine: most aren't on around the
      clock (operator, 2026-12-22). Nightly is a CI tier only.
    - Low harm: kept only if cheap, run locally on every change;
      otherwise not written, or removed.
    - A lost-time or low-harm check that needs an OS or CPU architecture
      the local machine lacks runs in CI instead.
    - Code that touches disks, stored data or security is a question for
      the operator, never a default.
  - After a rebase onto a base branch that moved, the local checks
    covering the incoming changes run before the push, including the
    local gates for those areas.
  - The field guide and the Kandev boards are alternative ways to get
    the same agent behavior, not layers used together. Each change lands
    in both, except behavior specific to Kandev.
  - This repo keeps every current check in CI, each scoped to its files
    and cached. In its check plan that is the operator's choice of
    location.
  - The drift check between the guide and the prompts reads only files.
    The pull request body acknowledgement goes.
  - The governance lint workflow takes issue #6's two-line fix: install
    scripts off and no persisted credentials. The linter gets no
    lockfile (operator, 2026-12-22).
  - In-flight tasks and existing repos may still carry the `CI command:`
    batch footer and the `pre-commit hook` component name on a
    `Governance setup:` line. Both should keep working.
  - Delivery: three parts, each shipped and reviewed on its own, with
    issue #3 as the parent (operator, 2026-12-22). The guidance ships
    first; this repo's CI follows it; the drift check ships on its own.
  - Eval cost: new eval scenarios cover only check plan derivation and
    the default-no patterns. The existing principle scenarios rerun for
    the rest (operator, 2026-12-22).
- Out of scope: changes to Kandev or Symphonize; any contributor process
  beyond the README note (no CONTRIBUTING guide, issue templates, or PR
  review automation for this repo); moving to another organization or
  account; rewriting history in place; deleting the archived repo.
  For cost-aware CI: layered guidance (issue #2); recipes for specific
  languages or CI vendors beyond the principle; turning hooks on for
  anyone; changing other repos' CI; a lockfile for the linter.

### Check plan

Every check runs in CI on every push that touches its files, by the
operator's choice (2026-12-22): consumers sync `dist/` on `main`, so a bad
merge reaches them directly. Each name is the check's name in
`scripts/check.py` and its CI job. The `select` and `build` jobs only pick
these checks and sum up their results. `governance-lint` has its own
workflow, which `build` doesn't wait for: a failure shows on the pull
request but doesn't block the merge.

| Check | Guards | Impact | Evidence | Tier | Location |
| --- | --- | --- | --- | --- | --- |
| agents-md | agents here following an old copy of the guide | lost time (default) | plausible (default) | every push | CI |
| markdown | broken Markdown | cosmetic (default) | plausible (default) | every push | CI |
| governance-lint | broken slugs, status lines and references | lost time | plausible (default) | every push | CI |
| governance-lint-tests | a lint that passes broken files, here and in repos that copy it | lost time (default) | a real bug the check caught (default) | every push | CI |
| dist | consumers syncing files that don't match the sources | lost time (default) | plausible (default) | every push | CI |
| published-paths | a rename that duplicates or strands every consumer's boards | material (default) | plausible (default) | every push | CI |
| guide-lockstep | the guide and the prompts giving different rules | lost time (default) | plausible (default) | every push | CI |
| tests | broken build, check, install and eval scripts | lost time (default) | a real bug the check caught | every push | CI |

## Priorities §req:priorities

Within the evals (issue #11), the older rules come before the board steps.
The field guide and the principles reach more people, and they need no new
way to run a trial. Among the board steps, the missing and early done
signals matter most after the checks rule, because the operator has seen
both.

Keeping the overlay private and starting from a clean history come
first, because going public cannot be undone. Installing and updating
without a login comes next: it unlocks the real goal, sharing with
collaborators who are not developers. The maintainer chose to dogfood
before launch, so the governance files, the repo's own `AGENTS.md`, the
script tests and the drift check land before the move; confidence in
them is high and the effort moderate. The license and README cleanup
are cheap and required for launch. The same-URL move comes last; it is
small but needs care.

Cost-aware CI comes next. The guidance goes first, because agents
in every governed repo copy its patterns, and this repo's own CI then
follows it. The drift check is independent and closes the label-style
gate this repo still runs. Confidence is high: the maintainer observed
each wasteful pattern. Rule text is cheap to change; behavior evals are
the expensive part, so the cheaper contradiction and simplification
reviews run first.
