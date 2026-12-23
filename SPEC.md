# Agent Field Guide — spec

## Install and update without a login §spec:anonymous-install

*Status: complete*

Compatibility, from "internal only" (§req:constraints): the repo URL and
the update check's version marker are frozen. Board names change only with
notice, and this work leaves them unchanged. The published files later
moved to `dist/` on `main` (§spec:publish-on-main); the version marker is
still the git blob id of the guide. The maintainer's personal overlay
leaves the published files, because its only consumer is the maintainer.
The README, the guide text, and the scripts' command lines are free to
change.

**Behavior.** A person with git and nothing else installs and updates the
guide. The README's install steps clone `main` anonymously over HTTPS and
run `dist/agents-md/sync.sh` from that clone. `sync.sh` fetches over
anonymous HTTPS by default, and `AFG_REMOTE` still overrides the URL. The
guide's "Keeping this guide current" section checks for a newer version
with an anonymous HTTPS fetch of `main` and reads the git blob id of
`dist/agents-md/field-guide.md`. When the id differs from `version=` in the
start marker, the agent offers the update. When the check fails, for
example offline, the agent skips it silently for that session; it never
offers to set up `gh` or SSH access.

**Decision.** Anonymous git over HTTPS is the only fetch method, for both
the installer and the update check. Why: every repo that installs the
guide already has git, and a public repo needs no credentials. The fetch
yields the same blob id that `gh api …/contents` reports as `sha`, so
markers written by any earlier install compare correctly, and an update is
offered only when the guide text changed (§req:success-criteria).

**Alternatives rejected.**

- Raw file download plus `git hash-object`: needs a second tool (curl or a
  browser) for no gain over git.
- The unauthenticated GitHub contents API: needs JSON parsing and shares a
  60-requests-per-hour limit per address, which offices behind one address
  can exhaust.
- Keeping `gh` and SSH as fallbacks: once the repo is public they never
  succeed where HTTPS fails, so they are untested branches.

**Tradeoffs.** The update check transfers the `main` tree at depth 1
(sources and `dist/`, well under a megabyte) instead of one file.
Installed copies from before the move keep checking through `gh` or SSH,
and copies that check the old `dist` branch find nothing once it is gone.
Their check fails silently, so they stop offering updates until someone
re-runs `sync.sh` from `main`; the operator does that by hand for every
existing copy (operator, 2026-12-06).

**Test path.** On a machine with no `gh`, no SSH key and no GitHub
credentials, follow the README into an empty repo, then run the update
check. The install succeeds. The check reports no update, and reports one
after the guide text changes on `main`. Proven against a local remote
(2026-12-04, and with `main` and `dist/` on 2026-12-06); the proof
against the live public repo is step 3 of §spec:public-release.

Requirements: §req:success-criteria, §req:user-stories,
§req:quality-attributes.

## Published files on main §spec:publish-on-main

*Status: complete*

**Behavior.** `scripts/build.py` writes `dist/`, and `dist/` is committed
on `main`. Consumers read it there:

- `dist/agents-md/`: the starter `AGENTS.md` and `CLAUDE.md`, the guide
  alone (`field-guide.md`), and `sync.sh`;
- `dist/kandev/prompts/` and `dist/kandev/workflows/`: what Kandev Prompt
  Sync and Workflow Sync read;
- `dist/overlays/<name>/kandev/`: each overlay's build;
- `dist/manifest.json`: every published file and the workflow names it
  defines.

Manifest keys and `src/retired.txt` entries stay relative to `dist/`.
`.gitattributes` marks `dist/**` as generated, so GitHub collapses its
diffs, and markdownlint skips it, because its Markdown copies linted
sources.

CI rebuilds on every pull request and push and fails when anything under
`dist/` differs from the commit, including hand edits and stray files.
The job has no path filter, so it can be a required check.

On pull requests, `scripts/check_published_paths.py` compares
`dist/manifest.json` with the base's copy and fails when a path or
workflow name disappears without a `src/retired.txt` entry (a listed path
ending in `/` retires everything under it). A base with no manifest, such
as the first pull request after this change, passes. A base git can't
find fails, so a shallow checkout can't switch the check off.

**Decision.** Publish by committing the build to `main`, and guard
removals with a small script on each pull request (operator, 2026-12-06).
Why: beginners land on `main` and copy what they see there, so the
starter file belongs on the default branch, beside a README that links
to it.

The guard is its own script, following `scripts/check_guide_lockstep.py`,
which also compares a pull request with its base.

**Alternatives rejected.**

- Keep the `dist` branch: beginners never open it and copy the root
  `AGENTS.md`, which is customised for this repo.
- Root-level published paths (`agents-md/`, `kandev/`): they clash with
  the `overlays/` sources and read as a second copy of `src/`.
- A hash-based dependency tree in place of rebuild-and-diff: it can miss
  an input and pass stale output, and doesn't catch hand edits. The build
  takes seconds.
- The guard as a `--base` option on `build.py`: mixes a git-dependent
  pull request check into a build that otherwise depends only on the
  sources.

**Tradeoffs.** A change to a prompt or board shows twice in its pull
request, once in the source and once, collapsed, under `dist/`. Installs
and update checks fetch the whole `main` tree instead of a build-only
branch. Every consumer of the old `dist` branch repoints once, by hand.

**Test path.** `uv run scripts/build.py && git status --porcelain dist/`
prints nothing. Edit a prompt without rebuilding, or hand-edit a file
under `dist/`: the rebuild check fails and names `dist/`. Remove a
workflow file and rebuild: the guard fails; list its path and board name
in `src/retired.txt`: it passes. In an empty repo, `sh
dist/agents-md/sync.sh` with `AFG_REMOTE` set to a clone of `main`
installs `AGENTS.md` and `CLAUDE.md`.

Requirements: §req:success-criteria, §req:user-stories,
§req:quality-attributes, §req:constraints.

## Clean public release at the same URL §spec:public-release

*Status: in progress*

**Behavior.** The public repo at
`https://github.com/Fuse-Technical-Group/agent-field-guide` starts from
the cleaned current tree with no history. The tree has no personal
overlay, and no file names or links one. The move runs in this order:

0. On the old repo, switch the maintainer's Workflow Sync directory from
   the overlay's workflows to `kandev/workflows`, while `dist` still
   publishes both, and remove any duplicate boards the switch creates
   (operator, 2026-12-04).
1. Create the new repo private, under a temporary name, from the merged
   tree. The overlay and its build under `dist/` were removed before the
   move (operator, 2026-12-06), so the tree needs no cleanup.
2. Scan the tree and every branch for secrets and personal markers. The
   scan uses an established secret scanner plus a list of the
   maintainer's personal markers (overlay path, machine paths, handles
   beyond GitHub noreply authorship). A hit stops the move.
3. Make the repo public under the temporary name. Add a repository
   ruleset, "Require build", that requires the `build` check from GitHub
   Actions on the default branch with no bypass. The `build` job holds
   the rebuild check (§spec:publish-on-main). The ruleset sits beside the
   organization's shared "Protect main" ruleset, which stays unchanged
   (operator, 2026-12-06). Prove CI,
   publishing on `main`, the anonymous install and update
   (§spec:anonymous-install), and Kandev Workflow Sync and Prompt Sync
   against it.
4. Rename the old repo to `agent-field-guide-archive`, keep it private,
   and archive it read-only.
5. Rename the new repo to `agent-field-guide`. Switch the maintainer's
   Prompt Sync and Workflow Sync to branch `main`, directories
   `dist/kandev/prompts` and `dist/kandev/workflows`. The operator
   repoints the collaborator's settings and installed copies the same way
   (operator, 2026-12-06).
6. Open an issue on the new repo for layered guidance: industry,
   institutional, individual and environmental layers (environmental
   holds machine- or provider-specific rules). Preferences override
   upward, from the more specific layer; security rules override
   downward, from the more general one. Captured, not scheduled
   (operator, 2026-12-03).

Renaming both repos back undoes the move. The new repo's first pull
request has no `dist/manifest.json` on its base, so the retired-path
guard has nothing to compare and passes.
`src/retired.txt` carries over unchanged. The `backup/symphony-starter`
branch stays only in the archive.

**Decision.** Going public happens after the scan and before the swap
(operator, 2026-12-01). Why: going public cannot be undone, so the scan
gates it. Anonymous install can only be proven against a public repo,
and the temporary name keeps the proof off the live URL. The new repo
takes the URL by rename. Taking the name replaces the redirect GitHub
creates when the old repo is renamed away, so existing Workflow Sync and
Prompt Sync settings keep the same repository. Their branch and directory
change once, to `main` and `dist/…` (§spec:publish-on-main,
§req:success-criteria).

The maintainer's overlay prompts live outside the public repo, as Local
prompts in the maintainer's Kandev (operator, 2026-12-03). The
maintainer's Prompt Sync points at the public base prompts, and the two
hook prompts the overlay replaces are switched to Local with the overlay
text. Every other prompt keeps syncing. The public repo needs nothing more
for this. The overlay feature stays for other users: `overlays/` keeps
working, and the README says that overlays in a public repo are public.
It recommends Kandev's Local switch for private changes. The public repo
ships no example overlay. An example would publish an
`overlays/<name>/` path that consumers could sync, and that path would
then be protected. Tests use their own fixture overlays.

**Alternatives rejected.**

- Rewriting history in place: out of scope (§req:constraints), and forks
  or caches of the old history would survive it anyway.
- Public from creation: a slip in the cleanup is public before the scan
  runs.
- Public only after the swap: the anonymous install cannot be tested
  until it is live.
- A private overlay repo built with `scripts/build.py --overlay`: a
  second repo to maintain, and Prompt Sync would need access to a private
  repo. Kandev Local keeps the overlay on the one machine that uses it.

**Tradeoffs.** The maintainer changes two Kandev settings once: Prompt
Sync's and Workflow Sync's branch and directories, from the overlay build
on `dist` to the base prompts and workflows under `dist/` on `main`. Local
prompts stop receiving upstream changes to the two hook prompts, and the
overlay text is no longer version-controlled. This
departs from the "change nothing in Kandev" story for the maintainer
only. Keeping the overlay out of public history leaves no other way. The
operator repoints the collaborator's settings to `main` by hand. Old
commit links point into the private
archive and stop resolving for anyone without access.

**Test path.** After the swap, clone the public URL anonymously and
search its full history for the overlay path and the personal markers:
nothing is found. The collaborator's Kandev syncs boards and prompts from
`main` once repointed. GitHub shows the repo as public.

Requirements: §req:success-criteria, §req:user-stories,
§req:quality-attributes, §req:constraints, §req:priorities.

## The repo's own agent guidance §spec:repo-agent-guidance

*Status: complete*

**Behavior.** The repo root carries `AGENTS.md` and a `CLAUDE.md` that
imports it. `AGENTS.md` holds this repo's own rules outside the
`agent-field-guide` markers, and the guide block inside them, generated
from `src/agents-md/field-guide.md` on the same commit. The repo's own
rules cover the governance files and lint, how to run the tests and the
build, that development principles live in the "principles" shared
prompt, and that agents here skip the guide's update check because the
block comes from the working tree. CI regenerates the block and fails
when `AGENTS.md` differs.

**Decision.** The installer consumers use (`sync.sh`), pointed at the
working tree instead of the published copy with `AFG_SOURCE=src/agents-md`,
writes the block. Why: one implementation of the marker logic, and every
CI run exercises the consumer's code path. The block comes from the guide
source, not a sync of the published files, so agents here follow rules as
they are edited (§req:constraints).

**Alternatives rejected.**

- A second writer in `scripts/build.py`: duplicates the marker logic, and
  the two drift apart.
- A symlink to the guide: leaves no place for this repo's own rules, and
  Windows checkouts handle symlinks poorly.
- Syncing from the published copy: it trails the source until the build
  is committed, which the requirements rule out.

**Tradeoffs.** Every guide edit also changes `AGENTS.md` in the same PR,
which doubles that part of the diff.

**Test path.** Edit a line in `src/agents-md/field-guide.md` without
regenerating: CI fails and names `AGENTS.md`. Regenerate: CI passes, and
the block's `version=` equals the guide's blob id.

Requirements: §req:success-criteria, §req:user-stories, §req:constraints.

## Guide and prompts change in step §spec:guide-prompt-lockstep

*Status: complete*

**Behavior.** `src/guide-prompts.txt` names the shared prompts that
`src/agents-md/field-guide.md` condenses. A pull request that changes a listed prompt but not
the guide fails CI, unless its body carries the line
`Field guide: no change needed — <reason>`. The failure names the changed
prompts and the guide. Editing the PR body re-runs the check. Changes to
the guide alone, to unlisted prompts, or to overlay prompts pass. A listed
name with no prompt file fails, so renaming a prompt can't switch the gate
off. `scripts/check_guide_lockstep.py` runs the same check locally.

**Decision.** A blocking gate with an explicit acknowledgement (operator,
2026-12-01: the guide and the prompts stay in step). Why: whether the guide needs the same
change is a judgement no script can make. Whether the PR made one or
declared none is decidable, so the gate forces the decision on every
prompt change, and a reviewer sees the reason.

**Alternatives rejected.**

- A non-blocking notice: an unread notice lets drift through, which the
  operator ruled out.
- One shared source that generates both: a large rewrite of every prompt,
  and the Kandev prompts lose their denser, Kandev-specific wording.
- Checking every prompt: hooks and Kandev-only prompts (UI loop, review
  lenses, governance check and setup) have no counterpart in the guide,
  and would fail every PR that touches them.

**Tradeoffs.** The gate enforces a decision, not its quality: an
acknowledgement with a wrong reason passes. The list needs updating when
the guide starts or stops condensing a prompt.

**Test path.** Open a PR that edits `src/prompts/principles.md` only: CI
fails and names the guide. Add the acknowledgement line to the PR body: CI
passes. Edit the guide in the same PR instead: CI passes.

Requirements: §req:success-criteria, §req:user-stories,
§req:problem-statement.

## Governance files and their checks §spec:governance-checks

*Status: complete*

**Behavior.** The repo carries `REQUIREMENTS.md`, `SPEC.md`, and a
`CHANGELOG.md` in Keep a Changelog format with an `## [Unreleased]`
section. `ROADMAP.md` stays absent: planned work is tracked in GitHub
issues, where visitors can see it (operator, 2026-12-04). A governance lint and a CI workflow
follow the "governance-scaffold" shared prompt exactly: slug grammar,
`*Status:*` lines, references that resolve, and Markdown lint. The
Markdown lint config matches that prompt's contract. Pull requests that
break a governance file's format fail CI.

The shared lint contract gains two checks, which this repo then runs like
any other: README.md has Installation (or Getting started), Usage and
License headings, and a `CHANGELOG.md`, when present, has an
`## [Unreleased]` heading. Both rules already appear in the guide's
format section.

**Decision.** This repo runs the lint the scaffold gives every repo, and
improvements go into the scaffold. Why: dogfooding means consumers get
the same checks this repo trusts. A private variant here would hide gaps
in what they receive. The two new checks close the gap between the
guide's stated formats and what the lint enforces (§req:success-criteria).

**Alternatives rejected.**

- A lint for this repo only: the repo stops being a worked example of
  its own setup.
- Leaving README and CHANGELOG unchecked: the guide states rules its own
  lint ignores.
- A dedicated changelog linter: one heading check doesn't justify a new
  dependency.

**Tradeoffs.** Repos that later run governance setup get two more checks.
A README that names its sections differently, such as "Setup", fails
until renamed. Release tools such as release-please and semantic-release
write a CHANGELOG.md with no Unreleased section, so the check skips, with
a note, when one of their config files is at the repo root.

**Test path.** Remove the `*Status:*` line from a SPEC.md section, or
rename the README's License heading: CI fails and points at the file and
line. Restore it: CI passes.

Requirements: §req:success-criteria, §req:constraints.

## Tested build and check scripts §spec:script-tests

*Status: complete*

**Behavior.** CI runs tests on every pull request for `scripts/build.py`,
`scripts/check_published_paths.py`, `scripts/check_guide_lockstep.py`,
`scripts/new_overlay.py` and `src/agents-md/sync.sh`. The tests drive each script through its command
line, in a temporary copy of the repo, and touch no network. They cover:

- The build: `@name` reference checks, loop detection, overlay
  replacement and its rejection of unknown prompts, the manifest, and the
  starter `AGENTS.md`.
- The retired-path guard: removed and renamed paths and workflow names,
  `src/retired.txt` entries and `/` prefixes, a base with no manifest, and
  a base git can't find. The base is a git tree written from the
  temporary copy, so no commit and no git identity are needed.
- Starting an overlay: hook copies, `--from`, and name validation.
- `sync.sh`: a fresh install, a block appended to an existing file,
  replacement between markers, "already latest", and malformed markers.
  It fetches `main` from a local git remote through `AFG_REMOTE`. The
  guide's update-check commands run against the same remote.

**Decision.** Black-box tests through each command line. Why: consumers
depend on the scripts' outputs (published paths, the manifest, marker
handling), not on internals, so the tests survive refactors. The
scripts' and tests' Python dependencies are
declared in `pyproject.toml` and locked in `uv.lock`, so one pin serves
the build and the tests, and Dependabot keeps them current. CI runs
`uv run --locked pytest` in the build job.

**Alternatives rejected.**

- Unit tests of internal functions: they pin the implementation, not the
  behavior consumers see.
- pyyaml kept in `build.py`'s inline script header: the tests would need
  a second pin, and Dependabot doesn't update script headers.
- Running each script under its own `uv run`: that resolves dependencies
  from the package index or uv's cache, so the suite could not promise to
  run offline.

**Tradeoffs.** Running scripts as subprocesses is slower than calling
functions, though seconds at this size.

**Test path.** Remove the removal check from
`scripts/check_published_paths.py` in a PR: CI fails on the test that
removes a published path. Restore it: CI
passes.

Requirements: §req:success-criteria, §req:problem-statement.

## Behavior evals for the guidance §spec:guidance-evals

*Status: complete*

**Behavior.** `evals/run.py` gives an agent CLI a small task in which one
rule of the guidance matters, then a grader checks what the agent did. A
scenario names its rule by an ID built from the rule's text, so
renumbering doesn't break it. Each scenario runs in three arms: the full
guidance, the guidance without that rule, and none. Several trials per arm
give pass rates. `evals/report.py` tests whether the full guidance beats
the guidance without the rule (one-sided Fisher exact test), and flags per
rule and agent: value (it does), droppable (the guidance without the rule
already meets the scenario's bar), native (no guidance meets it), and
below-bar or regression (the full guidance misses the bar, or falls
significantly below the recorded baseline). It exits non-zero on the last
two. Adapters run `claude` and `codex` headless with
any model and effort; each trial runs in a bubblewrap sandbox with a
private `/tmp` and the operator's own instruction files hidden.
The agent isn't told that it is in a trial. It works in
`/work/<project>`, named after the fixture's README, and this repo, past
agent transcripts and the runner's environment are hidden from it.
A grader that runs what an agent left behind runs it in a sandbox without the
agent CLIs' credentials and state, and without network, and keeps its output
out of the run record, which is published.
Slow tools in fixtures (a VM boot, a test group, a server that takes a
while to start) are stand-ins compiled from one C file in the trial's
setup, so agents meet an opaque binary rather than a script that visibly
sleeps. The VM stand-in also keeps a core busy, because agents time the run.
`--changed-since REF` runs only the scenarios whose rule text changed and
lists changed rules that no scenario covers. Each run writes a record to
`evals/records/` that is committed: UTC start and finish, the guidance
commit, each CLI's version, and per trial the outcome and the exact
models that served it; logs stay out of git. A pull request that changes
the field guide or the principles runs them locally, commits the record,
and posts the report, which starts with that provenance, as a comment.

**Decision.** Local, on-demand runs against real models, graded on
outcomes, with ablation as the control. Why: the guidance exists to
change agent behavior, which only a real agent run shows; ablation
separates what a rule adds from what the rest of the guidance already
produces, and the bare arm shows what the model does unprompted.
Ablated, not bare, decides whether a rule stays, because it is what
agents get once the rule is deleted. Fisher's exact test suits the few
trials a run can afford. Outcome graders (files left behind, commands
run, the order of events) are cheap and repeatable where a model judge
would add a second source of noise. A grader doesn't fail behavior the
guidance asks for: `targeted-tests` allows one restart of a suite that
was stopped partway and run in parallel, but not a suite finished twice.
CI doesn't run them: it has no agent credentials, and each run costs
money.

A trial hides that it is one. Why: agents were seen inspecting a stand-in
and reporting that it simulates the work, and an agent that knows it is
tested may behave better than in real work. The harness builds the
sandbox's root entry by entry, stages each trial under a random temporary
name, and gives `bwrap` its options through a file, because an agent can
read its mounts' host paths and the sandbox's command line in `/proc`. All
arms share one path, so Claude's per-directory memory is private to each
trial.

**Alternatives rejected.**

- An LLM judge reading the transcript: costlier, and its verdicts drift
  with the judge model.
- Matching the agent's wording: agents follow a rule without quoting it,
  and quote rules they then break. Where the outcome is telling the
  operator something, the grader reads the message for that fact, such as
  the shorter timeout or the time it saves.
- Running in CI on every pull request: no agent access there today, and
  most pull requests don't touch the guidance.
- Fixture scripts that sleep to stand in for slow tools: agents read
  them, see the task is staged, and behave differently. In a first try a
  Codex agent declined to run a "VM" it could see was a timer.
- A private agent state directory holding only the login: a CLI that
  refreshes its token there could lose the new one and log the operator
  out.
- Docker per trial: heavier than bubblewrap, and the agent CLIs' login
  state would have to be copied in.

**Tradeoffs.** A few trials per arm can only detect large effects; small
ones need more trials and money. A scenario tests one situation, so a pass
shows the rule works there, not everywhere. Short tasks can make a rule
look redundant when the failures it targets appear in long tasks. An agent can
still tell that it is in a sandbox, and other clones of this repo on the
machine stay readable.

**Test path.** `tests/test_evals.py` covers:

- rule IDs and ablation, that every scenario's rule exists, and the rules
  `--changed-since` reports;
- the adapters' parsing, including the exact models Claude reports;
- the report's signals, its exit code, trials left out because the agent
  CLI crashed, a later run replacing only the arms it reran, and a run
  record that keeps provenance and drops log paths;
- the slow-tool stand-ins, including a database another run holds and an
  image that never boots, and a setup that stops when one doesn't compile;
- the padded-timeout scenario's grader, whose verdict depends on what the
  agent recommends as well as what it ran;
- one sandboxed trial per arm with a scripted fake agent, one whose agent
  looks for anything around it that names the evals, the scenario or the
  arm, and a silent agent stopped at the timeout.

The sandboxed tests skip where bwrap can't create namespaces or git has
no identity, as in CI, and the stand-in tests skip without a C compiler.
Remove the masking of global instruction files from
`evals/afg_evals/sandbox.py`: the sandboxed trial test fails. Restore it:
it passes.

Requirements: §req:success-criteria.

## License, README and changelog for launch §spec:release-docs

*Status: complete*

**Behavior.** The repo carries an MIT `LICENSE` that GitHub detects. The
README has Installation, Usage and License sections, and one line saying
the repo is built for its maintainers' use: issues welcome, no support
promised. It contains no wording that assumes private access, and its
overlay section says overlays here are public. `CHANGELOG.md` records
changes under `## [Unreleased]`, starting with the public launch.

**Decision.** No version numbers or tags for now. Why: consumers follow
the tip of `main` continuously, and nothing reads a version. The changelog
records what changed for people reading the repo. The maintainer can
start tagging later without breaking anyone.

**Alternatives rejected.**

- Date-based versions per publish: a heading per merge adds noise, and
  no consumer uses them.
- Semantic versions: no consumer pins a version, so a major/minor
  distinction means nothing to them.

**Tradeoffs.** `## [Unreleased]` grows without bound until tagging starts.

**Test path.** Open the repo page logged out: GitHub shows "MIT license",
and the README shows Installation, Usage and License sections and the
maintainers'-use line. The governance lint passes on both files
(§spec:governance-checks).

Requirements: §req:success-criteria, §req:constraints, §req:priorities.
