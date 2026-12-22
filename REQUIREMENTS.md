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

## Quality attributes §req:quality-attributes

- Compatibility: the published paths under `dist/` on `main`, board
  names, the repo URL, and the update check's version marker should stay
  stable once the repo is public.
- Privacy: public history shall contain no personal identifiers or
  machine-specific details; a scan should confirm this before the move.
- Setup accessibility: a non-developer should complete installation
  from the README alone.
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
- Governance setup: lint script, CI workflow, agent guidance section
  (the markdown lint config already exists).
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
- The maintainer's personal overlay stays private and out of the public
  repo. The overlay feature stays available to other users.
- Out of scope: changes to Kandev or Symphonize; any contributor process
  beyond the README note (no CONTRIBUTING guide, issue templates, or PR
  review automation for this repo); moving to another organization or
  account; rewriting history in place; deleting the archived repo.

## Priorities §req:priorities

Keeping the overlay private and starting from a clean history come
first, because going public cannot be undone. Installing and updating
without a login comes next: it unlocks the real goal, sharing with
collaborators who are not developers. The maintainer chose to dogfood
before launch, so the governance files, the repo's own `AGENTS.md`, the
script tests and the drift check land before the move; confidence in
them is high and the effort moderate. The license and README cleanup
are cheap and required for launch. The same-URL move comes last; it is
small but needs care.
