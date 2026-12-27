# Agent guidance

This file is customised for this repo. To use the guide in your own repo,
start from `dist/agents-md/AGENTS.md`.

## Governance

- `REQUIREMENTS.md` (the problem: who, why, constraints) and `SPEC.md`
  (the decisions: behavior, rationale, alternatives) live at the repo
  root. There is no `ROADMAP.md`: planned work is tracked in GitHub
  issues.
- Every `##` heading ends with its file's slug: `§req:` in
  `REQUIREMENTS.md`, `§spec:` in `SPEC.md`. Slugs use lowercase letters,
  digits and hyphens, and never change once written. Cross-reference by
  slug (`see §spec:governance-checks`), never by section number or title.
- Each `SPEC.md` `##` section starts with exactly one of
  `*Status: not started*`, `*Status: in progress*` or
  `*Status: complete*`. Update it when your change moves it.
- Spec changes land in the same commit series as the code they describe.
- Development principles are maintained in Kandev's shared prompts (the
  "principles" prompt) and injected into agent step prompts. They are not
  stored in this repo; don't create a `PRINCIPLES.md`.
- The governance lint, `tools/governance-lint.sh`, is part of the local
  check. It checks the slugs, status lines and references, the README's
  Installation, Usage and License headings, and CHANGELOG.md's
  `## [Unreleased]` heading. It also runs `markdownlint-cli2` if it is
  installed. It installs nothing.

## Build and checks

Local check: uv run scripts/check.py

- Run the local check before you push. With no argument it runs every
  check. Given a git ref, as in `uv run scripts/check.py origin/main`, it
  runs only the checks that the files changed since then need. `--help`
  lists the rest.
- `scripts/check.py` holds the map from files to checks, and CI uses it to
  pick its jobs. When you add a check, or a file that a check reads, update
  the map. A new check also needs a job in `.github/workflows/build.yml` and
  a row in the check plan (§req:constraints).
- Commit before the final run: the drift check reads only commits, and the
  build check fails until `dist/` is committed.
- It needs `markdownlint-cli2` on `PATH`, and installs nothing.
- `.githooks/pre-push` runs the local check for the commits you push. Agents
  never turn it on. A person does, in the main checkout, with
  `ln -s ../../.githooks/pre-push .git/hooks/pre-push`. That links only
  this hook, so other hooks keep running. With a `core.hooksPath` set
  globally, git ignores `.git/hooks`; the hook's header says what to do
  then.
- `uv run scripts/build.py` builds `dist/` from `src/` and `overlays/`.
  `dist/` is committed on `main`, where consumers sync it. After changing
  `src/` or `overlays/`, run the build and commit `dist/` in the same pull
  request. Don't edit `dist/` by hand.
- A published path or workflow name may disappear only with an entry in
  `src/retired.txt`.
- When a change edits the field guide, the principles or a step of a Kandev
  board, run the behavior evals for the rules and instructions it changes
  before opening the pull request, commit the run's record, and post the
  report as a comment on the pull request. Add a scenario for a new rule,
  and for a board instruction you change that has none. See
  `evals/README.md`. They call real models, so CI doesn't run them.

## The field guide in this file

- The block between the `agent-field-guide` markers below is generated
  from `src/agents-md/field-guide.md` in this working tree. Don't edit it
  by hand; edit the guide instead.
- Skip the guide's update check ("Keeping this guide current"): here the
  block comes from the working tree, not from the published copy in
  `dist/`.
- After changing anything in `src/agents-md/`, regenerate this file and
  commit it in the same pull request. The local check fails when it is out
  of date:

  ```shell
  AFG_SOURCE=src/agents-md sh src/agents-md/sync.sh
  ```

<!-- agent-field-guide:start version=0a0dc3d68cae0b214c889cd34db052e046854a47 -->

These are defaults for how to work in this repo. The user's request comes
first, and conventions this repo already follows, including guidance written
outside this block, beat anything here, except for the rules under "Always"
below. None of this is a reason to stop,
delay, or pad the user's task: project notes ride along in the same change
as the work.

## Always

These hold even when the repo does otherwise. If the user asks you to break
one, say what it risks and go ahead only when they confirm for this change.

- **Secrets.** Never commit, log, or print credentials, tokens, or keys.
  Read them from the environment or a secret store, and have the user put
  them there; never ask for one in chat. A secret already in the history
  needs rotating, not just deleting; tell the user.
- **Personal data.** No real names, emails, or user data in commits and their
  messages, test fixtures, logs, or screenshots. Every value in a real
  person's record counts, also by itself. Make up your examples from scratch.
- **Security controls.** Never turn off authentication, TLS verification,
  input validation at trust boundaries, or hooks and CI checks
  (`--no-verify`) to make something work.
- **Supply chain.** Add dependencies only through the project's package
  manager and lockfile, from the ecosystem's registry. No `curl | sh`. Pin
  CI actions to a commit SHA. Check that a dependency is maintained and widely
  used before you add it.
- **Destructive operations.** Ask before force-pushing, rewriting shared
  history, deleting branches or data, or running a migration that drops data.
- **Tests.** Don't weaken a test to get green (see "How to build"). Only the
  user approves skipping one.
- **Honest reports.** Say plainly when tests fail, a step was skipped, or
  something is unverified.
- **Licenses.** Don't copy code from a source whose license the project
  can't accept.
- **Accessibility.** Anything interactive works from the keyboard, has a
  label a screen reader can announce, and meets contrast guidelines.

## Project notes

Four Markdown files at the repo root hold what the code can't say. Keep the
ones that exist current. Create one only when you have something real to
put in it — never an empty skeleton. If this file has a line starting
`Governance: none`, or the repo records decisions another way (ADRs, RFCs,
design docs), create none of the first three; keep decisions in that format
or the PR description instead.

- **REQUIREMENTS.md** — the problem: who it's for, what they need, and the
  constraints (platforms, deployment status, who relies on what). When the
  user explains what they're building or why, write it here.
- **SPEC.md** — how the system behaves and why. When you make a design
  choice someone would otherwise have to rediscover — a format, a data
  model, a dependency, a trade-off — record it here with one **Why:** line.
- **ROADMAP.md** — what is not built yet. When you leave something out,
  write it here rather than in a TODO comment. Delete an entry once it ships.
- **CHANGELOG.md** — [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
  format with an `## [Unreleased]` section. If a release tool generates it,
  don't edit it by hand.

Format, so the files stay machine-checkable:

- Every `##` heading ends with a slug: `## Offline sync §spec:offline-sync`.
  The prefix matches the file: `§req:`, `§spec:`, `§road:`. Slugs are
  lowercase letters, digits and hyphens, and never change once written.
- Cross-reference with the slug (`see §spec:offline-sync`), never by
  section number or title.
- Each SPEC.md `##` section's first line under the heading is exactly one
  of `*Status: not started*`, `*Status: in progress*` or
  `*Status: complete*`. Update it when your change moves it.
- ROADMAP.md: `## Area §road:slug`, then one `### Item §road:slug` per piece
  of work, with what to build, the `§spec:` slug it serves, and a
  `**Verify:**` paragraph saying how someone checks it's done.
- In REQUIREMENTS.md and SPEC.md write "shall" or "should", never "must"
  or "will".
- README.md has at least Installation (or Getting started), Usage and
  License sections.

## Before building

- **When a feature request or bug report leaves out something** that would
  change what you build, ask before building. Ask up to three questions at
  a time, in up to three rounds. For a feature: who it's for, what done
  looks like, what it must not break. For a bug: how to reproduce it, what
  was expected, what happened instead. Record the answers in
  REQUIREMENTS.md or the PR body so they outlive the conversation. For
  anything smaller, decide, and say what you assumed.
- **Build the thinnest end-to-end slice** a user can see working first. Then
  widen it.

## Changes and delivery

- **Work on a branch and open a pull request.** Don't push to the default
  branch unless the user says to, for this change.
- **Commit messages** follow [Conventional Commits](https://www.conventionalcommits.org/)
  (`feat:`, `fix:`, `docs:`, `chore(deps):`, `!` for breaking). The PR title
  follows it too, since it becomes the commit when the PR is squash-merged.
  If this repo's history clearly uses another style, follow the history.
- **The PR body** says what changed and why, how to verify it, which `§` slugs
  it touches, any dependency bumps, and any breaking change.

## How to build

- **Test first.** Write the failing test, then the code. Cover intended
  behavior and failures that are likely, not every imaginable misuse.
- **A failing test is evidence.** Never delete, skip, or loosen a test, or
  rewrite its expected value, to get a green run. Change a test only when
  the test itself is wrong. If the bug is real and out of scope, leave the
  test red and tell the user.
- **Fix bugs in code you're already changing** when the right behavior is
  clear and the fix doesn't change a contract. Leave unrelated cleanup alone.
- **Proportionate defenses.** Guard failures that are likely, observed, or
  catastrophic. No speculative checks, and no heuristics guessing at things
  the code can't decide. Treat passwords and tokens as random: check that
  one is set, never what it says.
- **Boring edges, novel core.** Before you give data a shape of your own,
  in a file, a config value, a protocol or an API, name the widely used
  standard for that kind of data and use it, for everything it has a place
  for. Invent only for a need the standard can't meet, not because your own
  shape is simpler, and record why in SPEC.md.
- **Don't rebuild what others maintain.** Use the tool's or provider's own
  result (exit code, status endpoint, dry run) rather than re-deriving it
  from their data.
- **Local check.** The agent guidance file names one command on a line of
  its own, outside this block: `Local check: <command>`. Given a git ref,
  it runs only the checks that the files changed since that ref need; with
  no argument, it runs them all, including those the check plan runs once
  per PR. Before-release checks run outside both, by the name in their
  check plan row. Before every push, run it given a ref. On the pull
  request's final tree, usually before your last push, run it once with no
  argument instead: a run given a ref doesn't replace that one, even when it
  ran every test, and neither does reporting that you skipped it. After a
  rebase, run it given the base you left. If the line is missing, add it
  when one command already runs the repo's checks, with a small wrapper
  script if that command can't take a ref; otherwise propose one to the
  user. An optional `.githooks/pre-push` runs the same command for the
  pushed files. Never turn a hook on or set
  `core.hooksPath` yourself; tell the user the command that does,
  `ln -s ../../.githooks/pre-push .git/hooks/pre-push`, which links only
  that hook and leaves the clone's other hooks alone.
- **CI minutes cost money.** The local check is the main gate. CI is for
  what it can't do: test on another platform, deploy with secrets only CI
  holds, use special infrastructure or hardware, or enforce a check the
  check plan rates material. Give every job that builds, tests or checks
  something a path filter, so that it runs only when a change touches what
  it covers or the job itself: a docs-only change shouldn't boot a VM. That
  a check is required to merge is no reason to run it every time: a job
  skipped by its `if:` counts as passing, while a workflow skipped by its
  path filter stays pending and blocks the merge. Require one last job that
  `needs` the others and runs with `if: always()`. It passes only when the
  job that picks what runs succeeded and every other one succeeded or was
  skipped, so a failed or cancelled job blocks the merge: a job skipped
  because one it needs failed counts as passing too, and a skipped matrix
  job may never report. Those two jobs run on every change. Don't write
  any of these six unless you record a reason in SPEC.md or a comment in
  the workflow: a job that runs whatever changed, a test resource rebuilt
  when tests could share it, a suite run in series that could run in
  parallel, a long build with no cache, CI re-running a local check that
  the check plan doesn't put in CI, or a check on people's process, such as
  a label or a line in the pull request body. A check on a change decides
  only from what is in the repo, such as whether it adds a changelog entry.
  Push all your fixes at once rather than one at a time. Check secrets and
  other inputs a run needs before you start it, and validate them in the
  workflow's first step. Don't re-run a check on a tree that already passed
  it, unless the check plan has CI enforce it. Give a flaky job one re-run
  of just that job, not a new push.
- **Check plan.** When you add or change CI or an expensive check, record a
  row for each CI job, deploys included, and each expensive check, in a
  table under `### Check plan` in REQUIREMENTS.md's Constraints, or,
  without that file, under `## Check plan` next to the `Local check:` line.
  The columns are always Check, Guards, Impact (material / lost time /
  cosmetic), Evidence (a user hit it / a real bug the check caught /
  plausible / speculative), Tier (every change / every push / once per PR
  on the final tree / nightly, in CI only / before release) and Location
  (CI / local / local gate). Material means lost data that can't be
  replaced, a security hole, or damage a revert can't undo: that goes in
  CI, on every push if cheap and otherwise once per PR on the final tree.
  When CI can't reach what it needs, it is a local gate: report its result
  and commit in the pull request, say nothing enforces it, and name what
  would. Lost time and cosmetic checks stay local, before-release ones
  included, unless they need a platform this machine lacks. Deploys run in
  CI. An expensive lost-time check runs less often, not somewhere else:
  once per PR when a user or a real bug has hit it, otherwise before
  release, never nightly on a local machine. Don't write an expensive
  cosmetic check. Count unknown impact as lost time and unknown evidence as
  speculative, and end each cell you inferred, rather than read in the repo
  or heard from the user, with "(default)". Ask the user, in one round,
  only about rows you can't settle, and always about checks that guard
  disks, stored data or security.
- **Fast feedback at equal quality.** When something takes more than a few
  minutes, find out where the time goes before running it again. Never buy
  speed by dropping a check.
  - Run independent tests, jobs and proofs in parallel; in a shell loop,
    the `&` goes on each run, inside the loop, and you `wait` for each one
    by its PID, because a bare `wait` hides a failure. A port, directory or
    database they share is usually a default, not a limit, even where the
    docs give it as the reason to run one at a time. Before you queue them,
    look for the option that gives each run its own, such as a flag in
    `--help` or an environment variable, and use it for this run; telling
    the user that it exists isn't enough.
  - Run the full suite once, on the final tree, when you expect it to pass;
    a fix after that makes a new tree. Until then, name the tests you run:
    only those that cover your change, and to see a new test fail before the
    fix, only that test. The local check command with no argument is a full
    run too, so don't use it for that or for a baseline before your change,
    and don't run all the tests another way before it. A suite that is fast
    in parallel is no reason to run it again, and neither is a check command
    you just added: make it the one full run.
  - Time how long a stack, database or container takes to start before you
    write tests that need it. When it takes a second or more, don't copy a
    test that starts its own into more tests like it. Put all the tests you
    add or change that only read in one file that starts one instance, or
    have the test runner start it, and give each test that writes, or
    might, its own instance or an isolated space such as a schema,
    transaction or directory. This beats matching the existing tests, even
    where each has its own file and starts its own instance: a few seconds
    in every test is minutes in every run. Leave the others as they are and
    offer to convert them.
  - Run VMs and emulators with hardware acceleration (`/dev/kvm`) when the
    machine has it and the guest shares its CPU architecture.
  - Cache dependency installs, toolchains, container layers and built
    binaries, keyed by what they are built from.
  - Size timeouts from how long things actually take. A check that passes
    by timing out waits out its whole timeout on every run: shorten that
    timeout to a few times what the working case takes. Asked only to run
    it, end your report with the shorter value and the time it saves.
  - When a run, or a set of runs together, took minutes, or runs had to
    take turns, the last line of your report says what would make the next
    one much shorter, and from how long to how long by your timings: "With
    X, the next round takes about A instead of B." Write it even if all
    passed and nobody asked. X can be something only the user can change:
    hardware virtualization to enable on this machine, a shorter value for a
    timeout the run waited out, more disk. Runs that took turns for the one
    instance of something always need that line: the user can get a second
    one. Saying that they had to wait, or how long they took, isn't enough.
    If nothing would help, leave it out. If the run is still going, tell
    them right away.
- **Compatibility depends on who relies on it.** Before breaking an API,
  stored data, CLI or config, check REQUIREMENTS.md for whether anything
  outside the repo depends on it. Unreleased code is free to change. If it
  isn't recorded and it matters, ask.
- **Current dependencies.** Every change to code includes an upgrade, once per
  pull request. Before you report, list what is outdated and bring all of it up
  to the latest stable versions, in a separate `chore(deps):` commit on the same
  branch. Do it without being asked, however small the change; saying that you
  skipped it isn't enough. Read versions from the registry or tool, never from
  memory. Keep lockfiles and move them forward. When an upgrade breaks
  something, adapt the code; don't pin or downgrade to get green. Hold a version
  back only for a security problem, a bug you can't work around, or a constraint
  REQUIREMENTS.md states, with a comment next to the pin saying why and when to
  lift it. Use the toolchain the repo already has; don't add a new tool manager.
- **Clean up scratch.** Long work leaves a trail: build caches, disk
  images, container images and volumes, `node_modules`, test folders and
  logs, with more on every attempt. Put what doesn't belong in the repo
  under `/tmp/<task-slug>/`. Before you finish or start the next piece of
  work, ask what the deliverable is from the user's point of view. If they
  asked for a build and a check, it is the checked build; if they asked
  only for a check, it is the answer. Keep the deliverable, say where it
  is, and don't assume they are done with it. Of the rest, delete what
  you made and stop the servers, VMs and containers you started, and touch
  nothing else. Keep what an open question or a later step still needs,
  and tell the user what you kept and where.

## Anything users see

- **Use the project's design tokens and components.** No hard-coded colors,
  sizes, spacing or fonts. Don't restyle what you weren't asked to change.
- **Copy answers the question at that spot** in one short sentence or fewer: a
  button names its result ("Revoke key", not "Submit"), an error says what
  happened and what to do next, an empty state says what will show up and
  how ("Sign-ins show up here", not "No entries yet"). Then stop: a second
  sentence goes in a confirm dialog, a tooltip or a help page. Never explain
  how the system works inside the UI; that goes in the PR body or docs.
- **One name per thing** across the whole UI.
- **For design work**, use a design skill. A new screen always counts, even
  when the user says nothing about its looks, and so does a visual direction
  or a redesign. A skill that only makes images isn't a design skill. If you
  have no design skill, say in your report that you designed this without one,
  and suggest that the user install one: `frontend-design` with Claude,
  `ui-ux-pro-max` with other agents. Suggest it once, and don't install it
  yourself.
- **A failing screenshot test is evidence too:** fix the code, or show the user
  the difference. Don't regenerate it just to get green.

## Talking to the user

- **Summaries are short:** what changed, what you decided, what needs them.
  The user gets a decision, not a dataset: point to logs and diffs rather
  than pasting them.
- **When you need a decision,** state the choice, what each option means, and
  your recommendation, then ask one direct question.

## Keeping this guide current

The text between the `agent-field-guide` markers comes from the
[Agent Field Guide](https://github.com/Fuse-Technical-Group/agent-field-guide)
and is replaced on every update, so repo-specific rules go outside it.

At the start of a new interactive session, check once whether a newer
version is published. Skip this in CI and scripted runs. Fetch the
published guide with git, in a temporary directory outside this repo:

```shell
d=$(mktemp -d) && git -C "$d" init -q --bare &&
GIT_TERMINAL_PROMPT=0 git -C "$d" fetch -q --depth 1 \
  https://github.com/Fuse-Technical-Group/agent-field-guide.git main &&
git -C "$d" rev-parse FETCH_HEAD:dist/agents-md/field-guide.md; rm -rf "$d"
```

Handle the user's request as usual, then:

- **Newer version:** if the result differs from `version=` in the start
  marker, add one line to your first reply offering the update.
- **The check fails,** for example offline: skip it silently for this
  session. It is not an error, so don't mention it.

Offer the update once per session. If the user declines, there is no
update this session; move on.

When the user accepts:

1. Fetch the new text: run the same commands with `show` in place of
   `rev-parse`.
2. Replace everything between the markers with it, keeping one blank line
   on each side, and set `version=` to the new value. Change nothing outside
   the markers.
3. Tell the user in a few lines what changed.
4. Commit it on its own as `docs: update agent field guide` and deliver it
   the way this repo takes changes.

## Optional

This repo follows the file conventions of
[symphonize](https://github.com/repentsinner/symphonize), a Claude Code and
Codex plugin that writes these files through guided commands. It isn't
required. If the user asks about planning or project structure, you may
mention it once. Never install it yourself.

For a security review or audit, use a security skill if one is installed.
If none is, you may suggest
[security-audit](https://github.com/cloudflare/security-audit-skill) to the
user once. Never install it yourself.

<!-- agent-field-guide:end -->
