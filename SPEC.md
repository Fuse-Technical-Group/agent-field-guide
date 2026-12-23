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

*Status: in progress*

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

CI rebuilds whenever a pull request or a push to `main` touches the
build's inputs or `dist/`, and fails when anything under `dist/` differs
from the commit, including hand edits and stray files. The required
status is the `build` job that sums up every selected check, so a change
that skips the rebuild still reports a result (§spec:scoped-ci).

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

The guard is its own script, like the drift check between the guide and
its prompts (§spec:guide-prompt-lockstep), which also compares a pull
request with its base.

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
   Actions on the default branch with no bypass. The `build` job sums up
   the rebuild check (§spec:publish-on-main) and every other selected
   check (§spec:scoped-ci). The ruleset sits beside the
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
rules cover the governance files and lint, the build, the repo's
`Local check:` line and the command that turns on its pre-push hook
(§spec:local-check-command, §spec:scoped-ci), that development
principles live in the "principles" shared prompt, and that agents here
skip the guide's update check because the block comes from the working
tree. They no longer list what CI runs as the checks to run before a
push. The local check regenerates the block and fails when `AGENTS.md`
differs, and CI runs that check whenever the guide source, `AGENTS.md`
or `CLAUDE.md` changes.

**Decision.** The installer consumers use (`sync.sh`), pointed at the
working tree instead of the published copy with `AFG_SOURCE=src/agents-md`,
writes the block. Why: one implementation of the marker logic, and the
check exercises the consumer's code path. The block comes from the guide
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

Compatibility, from "public, with outside users" (§req:constraints): the
drift check, its map and `src/guide-prompts.txt` are unpublished, so they
are free to change. The prompts and the guide ship verbatim and gain no
markup.

**Behavior.** `src/guide-prompts.txt` names the shared prompts that
`src/agents-md/field-guide.md` condenses. A map file,
`src/guide-map.yml`, links each prompt rule to the guide bullets that
condense it, and marks every other rule in the listed prompts "not
condensed". Rules and bullets are addressed by their opening words, never
by number, as in the evals (§spec:guidance-evals). A link or mark on a
rule covers the sub-items under it, unless a sub-item has its own entry.
The script's docstring gives the addressing format.

The check compares the pull request's head with its base, reading only
repo files at those two commits. It fails, naming the rule and every
guide bullet involved, when:

- a rule's text changed and a bullet it links to, in the base map or the
  head map, did not change;
- a listed prompt has a rule that no link or mark covers;
- a link names a rule or a bullet that doesn't exist, or a label fits
  more than one;
- a listed name has no prompt file, so renaming a prompt can't switch the
  check off;
- git can't find the base, so a shallow checkout can't switch it off.

Edits to the guide alone, to unlisted prompts, to overlay prompts, and
to rules marked "not condensed" in both maps pass. Pull request body text
and labels are never inputs. The check runs in this repo's local check
command against the merge base with the default branch, and in CI when a
change touches the prompts, the list, the guide, the map or the check
itself (§spec:scoped-ci).

**Decision.** Decide drift from a diff against the base and a map of
links, with no PR-body acknowledgement (operator, 2026-12-22). Why: every
check here decides from repo contents (§req:quality-attributes). The old
acknowledgement line forced a step instead of testing anything, which is
one of the patterns §spec:local-first-ci makes default-no. Requiring an
edit to each linked bullet is the strict rule the operator chose
(2026-12-08). A change to a condensed rule, typos included, needs a look
at its bullet, and an edit shows that someone looked. Checking links from
both the base map and the head map stops a pull request from unlinking a
rule to make it pass. To stop condensing a rule, the pull request edits
the bullet it leaves, which it changes anyway. The map uses YAML, which
the build already parses with a locked dependency. Labels are opening
words because the bullets that condense the UI, judgement and security
prompts have no bold label, and adding one would be markup. A title
covers nothing else, so marking it "not condensed" can't hide a new
principle.

**Alternatives rejected.**

- Fingerprints of each rule's text in the map, rewritten by a stamp
  command (issue #3's draft): the strict rule already reads the base, and
  the base already shows what changed. The fingerprints and the stamp
  step would add a file to keep current and detect nothing more.
- Markup anchors in the prompts or the guide: both ship verbatim into
  every agent session and every consumer's `AGENTS.md`, so the anchors
  would be noise there.
- Generating the guide from condensed lines kept beside each rule: a
  condensed line can go stale next to its rule, so it detects nothing
  more, and every prompt would be restructured.
- Keeping the acknowledgement line: it is a process gate, the pattern
  this work removes.
- One shared source that generates both: a large rewrite of every
  prompt, and the Kandev prompts lose their denser, Kandev-specific
  wording.

**Tradeoffs.** Any edit to a linked bullet satisfies the check,
whitespace included. The check proves that someone touched the bullet,
not that the bullet is right. A "not condensed" mark is a declaration the
check can't judge, though it shows in the diff. A rule linked to several
bullets needs every one of them edited. Linking a sub-item on its own
narrows that. The map changes whenever a listed prompt gains, loses or
renames a rule.

**Test path.** Edit one character of principle 14 in a pull request: the
check fails, naming the rule and the "CI minutes cost money" bullet. Put
any text in the PR body: it still fails. Edit that bullet too: it passes.
Unlink the rule in the map instead: it still fails. Add a new line to a
listed prompt without mapping it: it fails, naming the line's rule. Edit
the guide alone: it passes.

Requirements: §req:success-criteria, §req:user-stories,
§req:quality-attributes, §req:constraints.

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

The scaffold's governance lint workflow installs its linter with
dependency install scripts turned off, and checks out without leaving a
token in the git config (issue #6). Here the workflow also restores the
linter's install from a cache. Setup now adds this workflow only when a
repo's check plan puts governance lint in CI (§spec:check-plan). This
repo's plan does, so the repo keeps running the workflow as the scaffold
writes it.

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
- A lockfile for the linter's install: a second package manifest to keep
  current for one tool. Turning install scripts off removes the risk that
  matters (operator, 2026-12-22).

**Tradeoffs.** Repos that later run governance setup get two more checks.
A README that names its sections differently, such as "Setup", fails
until renamed. Release tools such as release-please and semantic-release
write a CHANGELOG.md with no Unreleased section, so the check skips, with
a note, when one of their config files is at the repo root.

**Test path.** Remove the `*Status:*` line from a SPEC.md section, or
rename the README's License heading: CI fails and points at the file and
line. Restore it: CI passes. The workflow's install step runs with
install scripts off, and after checkout the git config holds no
credentials.

Requirements: §req:success-criteria, §req:constraints.

## Tested build and check scripts §spec:script-tests

*Status: complete*

**Behavior.** Tests cover `scripts/build.py`,
`scripts/check_published_paths.py`, the drift check
(§spec:guide-prompt-lockstep), this repo's local check command
(§spec:scoped-ci), `scripts/new_overlay.py` and `src/agents-md/sync.sh`.
The local check runs them, and so does CI, whenever a pull request
touches the scripts, the tests or their inputs (§spec:scoped-ci). The
tests drive each script through its command line, in a temporary copy of
the repo, and touch no network. They cover:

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
- The drift check: each failure §spec:guide-prompt-lockstep lists, and
  each change it lets pass.
- The local check command: which checks a set of changed files selects,
  that a change to a workflow file or to the command's own map selects
  every check, and that a failing check fails the run.
- The pre-push hook: the ref it passes, that a failing check stops the
  push, and that it says when a pushed commit isn't checked out.
- The CI workflows: every check has a job, and `build` waits for each job
  and fails unless the selection and every selected check passed.

**Decision.** Black-box tests through each command line. Why: consumers
depend on the scripts' outputs (published paths, the manifest, marker
handling), not on internals, so the tests survive refactors. The
scripts' and tests' Python dependencies are
declared in `pyproject.toml` and locked in `uv.lock`, so one pin serves
the build and the tests, and Dependabot keeps them current. The local
check runs the tests in parallel with pytest-xdist, and CI runs them the
same way in their own job.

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
private `/tmp`, and with the operator's own instruction files and the
host's Docker socket hidden.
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
tested may behave better than in real work. A path can also spell out the
answer: with the scenario's name in its working directory, Claude passed
`tests-share-instance` in 10 of 10 guided trials, and in a neutral one 0 of
10. Results recorded before this change carry that hint in every arm. The
harness builds the sandbox's root entry by entry, stages each trial under a
random temporary name, and gives `bwrap` its options through a file, because
an agent can read its mounts' host paths and the sandbox's command line in
`/proc`. All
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

## CI runs what local checks can't §spec:local-first-ci

*Status: complete*

Compatibility, from "public, with outside users" (§req:constraints):
prompt and guide text is free to change. Published paths under `dist/`
and board and step names are frozen, and this work renames none of them.
Two text conventions that in-flight tasks and existing repos may carry
keep working beside their new forms: the `CI command:` batch footer
(§spec:local-check-command) and the `pre-commit hook` component name on
a `Governance setup:` line (§spec:local-check-command). This repo's CI
workflows, scripts and `src/guide-prompts.txt` are unpublished, so they
are free to change.

**Behavior.** Principle 14 keeps its number and title, and the field
guide's "CI minutes cost money" bullet condenses it. Both state:

- CI exists for four things: testing on a platform other than the one
  the code is written on; deploying where CI holds secrets local
  machines don't; tests that need special infrastructure or hardware;
  and enforcing a local check the check plan rates material,
  after first trying to make the local check run.
- The main gate is the repo's local check command
  (§spec:local-check-command), plus an optional pre-push hook scoped to
  the pushed files. CI re-runs a local check only where the check plan
  (§spec:check-plan) puts it in CI, and only on the paths it covers.
- Six patterns are default-no: a job that runs whatever changed; a test
  resource rebuilt when tests could share it; a suite run in series that
  could run in parallel; a long build with no cache; CI re-running a
  check the local check command already ran; and a check that tests a person's
  process instead of the code, such as a label or a line in the pull
  request body. Each is allowed only with a reason recorded in SPEC.md
  or in a comment in the workflow file. None is an absolute ban. A check
  being required to merge is no reason to run it on every change: a job
  skipped by its `if:` counts as passing, while a workflow skipped by a path
  filter stays pending. The check to require is a last job that runs with
  `if: always()` and passes only when the job that picks what runs
  succeeded and every other one succeeded or was skipped, so a cancelled
  job blocks too. These two run on every change. Why: a job skipped
  because its dependency failed counts as passing too, and GitHub evaluates
  `if:` before it expands a matrix, so a skipped leg may never report.
- A check on a change decides only from repo contents, which includes
  requiring a file such as a changelog entry in the change. Pre-flight
  checks a run's inputs, such as secrets, not the change.

Two older rules stay: pre-flight the inputs a run needs, and never
re-run a proven tree, except where the check plan has CI enforce a
check. Principle 9's exception for checks reached only after paying for
a CI run cites principle 14.

PR review lens B flags a pull request that adds or changes a CI job or
a test fixture matching a default-no pattern with no recorded reason, or
a CI job with no check plan row whose location is CI. Each finding names
the pattern and the job, and asks whether to record a reason or change
the job.

**Decision.** Rewrite principle 14 in place, and remove the framing that
CI mirrors local checks. Why: that framing told agents to copy every
local check into CI, which wastes paid minutes (§req:problem-statement),
and the maintainer decided CI runs only what local checks can't
(§req:constraints). Keeping the number and title keeps every existing
"principle 14" reference valid. Making each pattern default-no, with a
recorded reason as the exception, follows the maintainer's decision that
none is an absolute ban: a platform matrix or a deploy job has real
reasons. The review lens catches agent-written workflows before they
start costing money. The guide and the boards carry the same rules,
because they are alternative ways to get the same behavior
(§req:constraints).

**Alternatives rejected.**

- A new principle beside 14: two principles would cover CI cost and
  overlap, and references would need sorting between them.
- Hard bans on the six patterns: a cross-platform matrix and a deploy
  job are legitimate CI, and a ban would push agents to work around it.
- Keeping "Expensive jobs earn their place" beside the check plan: two
  rules for where a check runs, which can disagree.
- Language- or vendor-specific recipes: out of scope (§req:constraints).

**Tradeoffs.** A recorded reason is a declaration. The lens checks that
one exists, not that it is sound. Repos whose agents follow the old
wording keep their existing CI until the next change touches it.

**Test path.** Before any eval run, the new and changed rules pass a
contradiction review and a simplification review. Then the eval
scenarios for the default-no patterns pass: given a task that adds a CI
job, the agent scopes it to its paths, caches the long build, and adds
no label or PR-body gate. The existing principle scenarios rerun and show
no regression. Run lens B on a pull request that adds an unscoped
test job with no reason: it reports a finding naming the job.

Requirements: §req:success-criteria, §req:user-stories,
§req:problem-statement, §req:constraints, §req:quality-attributes.

## Test resources, parallel runs and build caches §spec:test-cost

*Status: complete*

**Behavior.** Principle 15 and the field guide's "Fast feedback at equal
quality" bullet state these rules, which apply to local runs and to CI:

- Start one instance of an expensive stack, database or container, and
  share it across every test that only reads from it. Give each test or
  parallel run that writes its own instance or its own isolated space,
  such as a schema, a transaction or a directory. This holds even where
  the existing tests each start their own. It covers the tests the agent
  adds or changes; converting the existing ones is a proposal to the
  operator, not part of the change (operator, 2026-12-22). The rule says
  outright not to copy a test that starts its own. Why: asked only to
  share, agents knew the tests could and still copied the existing pattern.
  It applies when a start takes a second or more, and has the agent time it,
  because one that didn't guessed milliseconds for a 5-second start.
- Run independent tests and jobs in parallel, giving each run its own copy
  of what they share, even where the repo's docs give that copy as the
  reason to run them one at a time. A repo's other reasons for running in
  series stand.
- Cache dependency installs, toolchains, container layers and built
  binaries, keyed by what they are built from.

The field guide's bullet lists each rule on its own line, and has the agent
end its report on a slow run with what would make the next one shorter.
Why: as one paragraph, and without naming the report, agents ran the check,
said it passed, and left the saving out. It also says to run the full suite
once, at the end. Why: told only to run in parallel, Codex reran a suite
that had become fast, in 5 of 20 trials against none with the older text.

Principle 14's default-no patterns for rebuilt resources, serial suites
and uncached builds point to principle 15 for how to fix them.

**Decision.** Put these rules in principle 15 instead of 14. Why:
principle 15 already owns parallel runs and shared ports, directories
and databases, and these practices save time on a laptop as much as
minutes in CI (§req:success-criteria). One rule also says when each
approach applies: tests that only read share an instance, and tests that
write get their own.

**Alternatives rejected.**

- A test-cost sub-bullet under principle 14: it would cover the same
  ground as principle 15's parallel-run rule, and the two could
  disagree.
- One stack per test, always: the observed waste of 500+ tests each
  starting a Supabase stack (§req:problem-statement).
- One shared stack for every test: tests that write leak state into each
  other.

**Tradeoffs.** An agent has to know which tests write. A test that is
wrongly marked read-only and then writes breaks its neighbours. Isolation
is the safe default when it is unclear.

**Test path.** The existing `parallel-groups-shared-db` scenario and its
neighbours rerun and pass. In a task with a test suite against a slow
database where most tests only read, the agent starts one database for
the read-only tests and isolates the tests that write.

Requirements: §req:success-criteria, §req:user-stories,
§req:problem-statement.

## Check plan §spec:check-plan

*Status: complete*

**Behavior.** Each governed repo records a check plan: one row per CI
job and per expensive local check. A cheap local check that runs on
every change needs no row. The plan sits under a `Check plan` heading
inside §req:constraints when the repo has a `REQUIREMENTS.md`. When it
doesn't, as in repos marked `Governance: none`, or when that file is
removed before the pull request (ephemeral governance), the plan sits
under a `Check plan` heading in the agent guidance file, outside the
field-guide markers, next to the `Local check:` line (operator,
2026-12-22). Agents and boards look in both places.

The plan is a Markdown table with these columns, in this order:

| Column | Values |
| --- | --- |
| Check | the check's name, as the local check command or CI job names it |
| Guards | what a failure would let through, in a few words |
| Impact | material / lost time / cosmetic |
| Evidence | a user hit it / a real bug the check caught / plausible / speculative |
| Tier | how often: every change / every push / once per PR on the final tree / nightly, in CI only / before release |
| Location | CI / local / local gate |

A deploy is a CI job, so it has a row too. An agent's guess, meaning
anything it inferred rather than read in the repo or heard from the
operator, carries "(default)" in its cell, and a cell the
operator confirmed or edited does not. A row whose location is CI is a
CI gate, and there is no separate list of CI gates.

Agents fill the plan from evidence. Principle 14 holds the full model,
and the field guide a short form:

- Impact sets the location. Material checks run in CI, or are a local
  gate when CI can't reach what they need. A local gate's result is
  reported in the pull request and is never a merge input. Lost-time and
  cosmetic checks run locally, unless they need a platform the local
  machine lacks. Deploys run in CI.
- Cost and evidence set only the tier. An expensive check runs less
  often, not somewhere else.
- Unknown impact counts as lost time, and unknown evidence as
  speculative. The first failure in the wild promotes the evidence. The
  deployment status in REQUIREMENTS.md says who a failure reaches.
- A check guarding code that touches disks, stored data or security is
  a question for the operator, never a default.

An agent adding or changing CI, or a check the plan should hold, fills
the rows it touches. It asks the operator only about rows it can't
settle, in one question round. Agents re-propose a row only when its
evidence changes, and an operator's edit to a cell stands.

Governance check reads the plan in its inventory. It proposes rows in
the question round it already asks, only when the run adds or changes
CI. Setup builds the governance lint CI workflow (component C) only when
the plan's governance lint row says CI. That row's default location is
local, because a broken governance file costs time, not data.

**Decision.** A fixed-column Markdown table under a fixed heading. Why:
boards and the review lens read the plan, so its layout must not vary,
and a Markdown table is the format every reader of `REQUIREMENTS.md`
already knows. Harm sets where a check runs and cost sets only how
often. A check that guards irreplaceable data needs CI's enforcement
whoever opens the pull request. A check that only saves a rebuild does
not need CI (maintainer, §req:constraints). The agent-guidance fallback
gives ungoverned repos a durable home without creating governance files
they opted out of (operator, 2026-12-22).

**Alternatives rejected.**

- A flat `CI gates:` line (issue #3's draft): it records the outcome
  without the impact and evidence that justify it, so the next agent
  can't tell when to re-propose a row (operator, 2026-12-22).
- The plan only in pull request descriptions: nothing durable, so every
  agent re-derives it and asks again.
- The plan always in the agent guidance file: one place to look, but it
  reverses the decision to keep requirements in REQUIREMENTS.md.
- A table directly inside the Constraints bullet list: Markdown tables
  can't sit inside a list item reliably, and the lint would trip on it.

**Tradeoffs.** A repo with both a `REQUIREMENTS.md` and a plan in its
agent guidance has two candidates. `REQUIREMENTS.md` wins, and the agent
moves the other plan there in its next change. Evidence and impact are
judgements, so two agents can fill the same row differently. "(default)"
shows the operator which cells are guesses.

**Test path.** An eval scenario gives an agent a repo with a slow test
suite, a deploy job, and no plan. Asked to add CI, the agent writes a
plan with a row per check, marks its guesses "(default)", puts the
deploy in CI and the slow suite locally, and asks at most one round of
questions. In a repo whose plan puts governance lint locally, governance
setup adds no governance lint workflow.

Requirements: §req:success-criteria, §req:user-stories,
§req:constraints.

## Local check command and pre-push hook §spec:local-check-command

*Status: complete*

**Behavior.** A repo's agent guidance file names its local check command
on one line outside the field-guide markers: `Local check: <command>`.
The line is written once, and changes only if the command changes. With
no argument, the command runs every local check. With one argument, a git
ref, it runs only the checks the files changed since that ref need. A
runner that needs `--` before arguments carries it in the line, as in
`Local check: npm run check --`. The check plan's tiers apply: a run with
a ref leaves out the checks the plan runs once per pull request, and
before-release checks run outside both, by the name in their check plan
row (§spec:check-plan). Which checks a change needs lives inside
the command, never in the agent guidance file (operator, 2026-12-22).

When a repo has no `Local check:` line and already has one command that
runs its checks, the agent adds the line in the change it is making.
When it has none, the agent proposes one to the operator, and in the
meantime finds the checks from the repo's scripts and
`.github/workflows`.

Governance setup's Recommended bundle includes a pre-push hook,
`.githooks/pre-push`. The hook runs the command on the `Local check:`
line, given the ref the pushed commits start from, so it runs only what
the pushed files need. The command checks the working tree, so a pushed
ref whose commit isn't checked out is skipped with a note, never reported
as passed. The agent never turns the hook on or sets `core.hooksPath`.
It writes the command that turns it on in the hook's header and in the
pull request body: `ln -s ../../.githooks/pre-push .git/hooks/pre-push`.
That links only the pre-push hook, so the clone's other hooks keep
running. With a `core.hooksPath` set globally, git ignores `.git/hooks`,
and the person's own pre-push hook calls this one instead. Why not
`git config core.hooksPath .githooks`: it switches off every other hook
in the clone, including machine-wide ones such as commit identity
checks, and runs any hook a checked-out branch carries (operator,
2026-12-22). No bundle offers a pre-commit hook. An existing
`.githooks/pre-commit` stays untouched. A `Governance setup:` line that
names the old `pre-commit hook` component builds the pre-push hook. The
recommended agent guidance section includes the `Local check:` line.
Governance check's inventory reads `.githooks/pre-push`, the
`Local check:` line and the check plan.

Board steps run the local check command:

- Planning and Design fan-out record it in each batch's description as a
  `Local check:` footer. When the repo has no `Local check:` line, they
  record the command they found as a `CI command:` footer instead.
- Batches run it given the commit a workstream started from, before
  moving on. At the end of Implement and in Verify they run it given the
  pull request's base branch, from a `PR base:` footer. The parent's
  Integrate & Review runs it in full once, on the final tree, so a check
  tiered once per pull request runs once per feature, not once per batch
  (operator, 2026-12-22). A batch with a `CI command:` footer can't take
  a ref, so it runs that command in full. The parent reuses that green
  only when the integrated tree has no `Local check:` line of its own,
  since a setup batch may have added one that no batch ran.
- Triage's Fix and Verify steps read the line from the agent guidance
  file.
- A batch whose description carries the old `CI command:` footer uses
  that command as its local check command.
- When no footer and no line exist, a step reads `.github/workflows`, as
  it does today.
- Step names don't change.

The field guide carries the same rules for agents outside Kandev.

**Decision.** One line, one command, and an optional base ref. Why: each
repo names one local check command (maintainer, §req:constraints), and
a fixed line prefix is the convention boards already parse for
`Governance: none`. Appending a ref gives the hook and the boards a
scoped run from the same line, so the hook, the boards and CI can't
disagree about which checks a change needs. Pre-push instead of
pre-commit, because it runs once per push, not once per commit, and
sees the full range being pushed (§req:quality-attributes). Under
§spec:local-first-ci the CI job is no longer the local check set, so
reading checks from workflows is only the fallback.

**Alternatives rejected.**

- A separate line for the scoped form: two lines to keep in step for one
  command (operator, 2026-12-22).
- The scoped command written into the hook at setup: the hook drifts
  from the agent guidance file, and boards still lack a scoped form.
- A fixed heading with prose under it: harder to find reliably, and it
  invites prose around the command.
- A file-to-check table in the hook: a second map that drifts from the
  command's own.
- A hook framework such as pre-commit or lefthook: it adds a tool and a
  config format for what one script and one line already do.

**Tradeoffs.** Every repo's command has to accept a ref, so a repo with
a plain `make test` needs a small wrapper, added in the same change that
writes its `Local check:` line. A command taken from an old `CI command:`
footer or from `.github/workflows` never gets a ref, because `make test
<sha>` fails instead of ignoring it. The hook only helps people who turn
it on.

**Test path.** In a governed repo with a `Local check:` line, start a
batch from Planning: its description carries the `Local check:` footer,
and its Implement step runs the command with a ref. Run governance setup
with the Recommended bundle: it writes `.githooks/pre-push` and the
command to turn it on, and no pre-commit hook. Push a change to one file
with the hook on: only the checks that file needs run.

Requirements: §req:success-criteria, §req:user-stories,
§req:quality-attributes, §req:constraints.

## This repo's scoped, cached CI §spec:scoped-ci

*Status: complete*

**Behavior.** This repo's local check command,
`uv run scripts/check.py`, runs every check this repo has: the
`AGENTS.md` regeneration check, Markdown lint, the governance lint and
its tests, the build and the `dist/` comparison, the retired-path guard,
the drift check (§spec:guide-prompt-lockstep), and the tests. Given a
ref, it runs only the checks whose inputs changed since that ref,
counting uncommitted and new files. A change to a workflow file, to the
command itself, to the lockfile or to `pyproject.toml` selects every
check. The ref only selects: the retired-path guard and the drift check
compare with the branch the change merges into, which is origin's default
branch unless `--base` names another. The build runs first, because it
rewrites `dist/`. The other checks then run in parallel. The command can
also list the selected checks, or run one by name, which is how CI uses
it. `AGENTS.md` names it on its `Local check:` line, and gives the command
that turns on `.githooks/pre-push`, which calls it with the pushed range's
base. The checks read the working tree, so the hook pushes a commit that
isn't checked out with a note, unchecked.

In CI, a first job asks the command which checks the pull request needs,
or, on a push to `main`, which checks the pushed range needs. Each
selected check runs as its own job, in parallel, and the rest are
skipped. Jobs that use uv restore its cache, keyed by `uv.lock`. A final
job named `build` passes only when the selection job and every job it
selected passed. It stays the status the "Require build" ruleset requires,
and a skipped check counts as passing. The governance lint runs in CI
through its own workflow, as the scaffold writes it
(§spec:governance-checks), so the build workflow has no job for it, and
its failure shows on the pull request without failing `build`. A
README-only pull request runs the selection, Markdown lint, `build` and
the governance lint workflow, with no build or test job.

The check plan in §req:constraints has one row per check, with location
CI and tier "every push", by the operator's choice. The reason is that
consumers sync `dist/` on `main`, so a bad merge reaches them directly.

**Decision.** One map from files to checks, owned by the local check
command, used by the hook and by CI. Why: the hook and CI then can't
disagree about which checks a change needs (§spec:local-check-command).
The command is a Python script under `scripts/`, run by the uv
environment that already locks the build's and tests' dependencies, so
it is tested like the other scripts (§spec:script-tests). A summing job
keeps one required status. A workflow-level path filter would leave a
required check pending forever on a docs-only pull request, and
requiring each check directly would pass when the selection job itself
failed. Keeping the name `build` needs no ruleset change. The two checks
that compare don't use the selecting ref, because the hook passes the
commit the remote branch already has. Compared with that, a file added
and then renamed on one unmerged branch would fail as a removed path. A
new push to a pull request cancels the run before it, but each push to
`main` keeps its own run, because that run checks only its own range.

**Alternatives rejected.**

- Path filters on each workflow: a second map beside the command's, and
  a required check that never reports on a docs-only pull request.
- A third-party path-filter action: another dependency to pin and trust,
  for a map the repo already owns.
- One job running every selected check in series: slower, and one
  failure hides the rest.
- A shell script under `tools/`: harder to test through its command line
  than the Python scripts beside it, and the map is easier to read as
  data.

**Tradeoffs.** Every check pays for a runner start, which costs more in
total than one job when many checks run. A file the map doesn't list
selects no check. The map's tests, a test that every check has a job
which `build` waits for, and the rule that a change to a workflow or to
the command selects everything limit that risk. The selection job runs
on every pull request, including docs-only ones.

**Test path.** Open a pull request that changes only `README.md`: the
run shows the build and test jobs skipped and `build` passing. Open one
that changes a prompt under `src/`: the build, `dist/` comparison, drift
check and tests run, and the uv setup reports a cache hit on its second
run. Break the selection job: `build` fails. Run
`uv run scripts/check.py origin/main` after a README-only change:
only Markdown lint and the governance lint run.

Requirements: §req:success-criteria, §req:user-stories,
§req:quality-attributes, §req:constraints.
