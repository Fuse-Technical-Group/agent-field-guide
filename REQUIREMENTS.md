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

Nothing stops a rule that only makes sense on a Kandev board from
reaching the field guide, which people install without Kandev.

The guide's condensed starter text is a hand-written copy of the
prompts. Nothing told the maintainer when the two drifted apart.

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
- A pull request that changes a prompt shall show the maintainer whether
  the condensed guide needs the same change, before merge.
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
  condensed guide or the repo's own `AGENTS.md` falls out of step.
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
    on `next`. It closes issue #20, comes before `next` ships to `main`,
    and is the first change to `evals/baselines.json` (operator,
    2026-12-24). The rules that miss their bar are reworded, and those that
    change nothing are removed, before it, so that it measures the final
    guidance (operator, 2026-12-24).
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
- The maintainer's personal overlay stays private and out of the public
  repo. The overlay feature stays available to other users.
- Out of scope: changes to Kandev or Symphonize; any contributor process
  beyond the README note (no CONTRIBUTING guide, issue templates, or PR
  review automation for this repo); moving to another organization or
  account; rewriting history in place; deleting the archived repo.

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
