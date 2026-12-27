# Agent Field Guide

Development rules and workflows for coding agents. Drop the starter files
into any repo, run the pipeline with Symphonize, or run the full workflows
on Kandev.

This repo is built for its maintainers' use. Issues are welcome, but no
support is promised.

## Installation

All three ways use the same rules. What changes is how much of the process
runs for you.

### Starter files

Copy two files into a repo and keep working as you do now. Any agent that
reads `AGENTS.md` picks up the rules and follows them as best it can.
Nothing checks the work, but the output uses the same file formats as the
other two options, so a repo can move up later.

Best for trying it out, contributors who use neither tool, and repos you
don't control.

Claude Code reads `CLAUDE.md`, which imports `AGENTS.md`; Codex and most
other agents read `AGENTS.md` directly. The guide sits in `AGENTS.md`
between two markers. Your own rules go above or below them and win where
they differ, except for the guide's "Always" rules.

The quickest way: copy [`dist/agents-md/AGENTS.md`](dist/agents-md/AGENTS.md)
and [`dist/agents-md/CLAUDE.md`](dist/agents-md/CLAUDE.md) into your repo's
root. Don't copy the `AGENTS.md` at the root of this repo: it holds rules
for working on this repo.

To set up with the script instead, clone this repo, read
`dist/agents-md/sync.sh`, then run it from your repo's root. You need only
git:

```shell
afg_dir=$(mktemp -d) && git clone -q --depth 1 --branch main \
  https://github.com/Fuse-Technical-Group/agent-field-guide.git "$afg_dir" &&
sh "$afg_dir/dist/agents-md/sync.sh"
```

The script fetches the guide over HTTPS with no login. Set `AFG_REMOTE` to
fetch from a different URL.

With no `AGENTS.md`, it installs the starter. With one, it adds the guide
as a block at the end, leaving your text alone. It also adds `CLAUDE.md` if
the repo has none. Commit the result like any other change.

To update, run the script again. Your agent also checks for a new version
once at the start of each session and offers to update the block itself.
If it can't reach this repo, for example offline, it skips the check for
that session.

### Symphonize

[Symphonize](https://github.com/repentsinner/symphonize) is a separate
project: a plugin that runs the planning-to-PR pipeline inside Claude Code
or Codex, one command at a time. It interviews you, writes the requirements
and spec, breaks the work into batches, and delivers each batch as a PR.
The Kandev boards adapted its pipeline, and both use the same governance
files, so a repo can switch between them.

Best for working solo in one agent session with a guided pipeline. The
repo needs Conventional Commits, changes through PRs rather than direct
pushes to main, and an authenticated `gh`.

Symphonize doesn't yet carry every rule in this guide, so add the starter
files alongside it.

To set up in Claude Code:

```shell
/plugin marketplace add repentsinner/symphonize
/plugin install symphonize@repentsinner-symphonize
```

Or in Codex:

```shell
codex plugin marketplace add repentsinner/symphonize
codex plugin add symphonize@symphonize
```

Then run `/notation:init` once in the repo and start with
`/compose:discover`. Symphonize's README covers the rest.

### Kandev boards

Kandev runs the workflows as boards, with agents working tasks in parallel
and questions to you at each approval gate. Every step carries the rules,
and review steps judge the work against them. Start feature work on
"AFG - Planning". Beyond planning, there are boards for design, security
audits, triage, and reviewing PRs from outside contributors. The security
audit board runs the
[security-audit](https://github.com/cloudflare/security-audit-skill) skill,
so install it first.
"AFG - Batches" is where Planning and Design run their batches; don't start
tasks on it yourself.

When Planning builds in a repo with no requirements or spec files, it
offers to set them up, with a lint script and CI check, as the first batch
of the same PR. Choosing "never for this repo" adds a `Governance: none`
line to the repo's `AGENTS.md`, and later runs stop offering.

Best for running many agents at once with review and approval gates. It
needs Kandev installed and running.

To set up:

1. **Install and start Kandev.** With Homebrew on macOS or Linux:

   ```shell
   brew install kdlbs/kandev/kandev
   kandev
   ```

   Kandev opens in your browser. For Windows and other options, see
   [Kandev's quick start](https://github.com/kdlbs/kandev#quick-start).
   Kandev runs the coding agents you already have installed, such as
   Claude Code or Codex.
2. **Connect the workspace to GitHub.** In **Settings → Workspaces**,
   pick the workspace, then **Integrations → GitHub**. Add a personal
   access token, a `gh` login, or a GitHub App installation.
3. **Connect Workflow Sync.** In the same workspace, open **Workflows →
   Workflow Sync**, choose **GitHub**, and enter:

   | Field | Value |
   | --- | --- |
   | Repository | `https://github.com/Fuse-Technical-Group/agent-field-guide` |
   | Branch | `main` |
   | Directory | `dist/kandev/workflows` |
   | Auto-sync | On (checks every 5 minutes by default) |

4. **Save, then select Sync now.** Saving alone doesn't fetch anything.
   The status card shows how many boards were created, and the "AFG - …"
   boards appear in the workspace.
5. **Connect Prompt Sync.** The boards' steps pull in shared rules by
   `@name`, and Kandev fills them in from its saved prompts when a step
   runs. Open **Settings → Prompts → Prompt Sync**, select **Set up**,
   choose the workspace from step 2 as the credential workspace, and enter
   the same repository and branch with the directory `dist/kandev/prompts`
   (or `dist/overlays/<github-username>/kandev/prompts` for an overlay). If you
   already have saved prompts with the same names, Kandev asks which
   version to keep; choose **Repository** to use this guide's.

After that, Kandev picks up changes merged here within a few minutes.
Synced boards and prompts are read-only in Kandev, so change them through
this repo.

Repos worked on through Kandev don't need the starter files, but keep them
if other people contribute without Kandev.

### Compare

| | Starter files | Symphonize | Kandev boards |
| --- | :---: | :---: | :---: |
| Agents | Any | Claude Code, Codex | Kandev's |
| Install | None | Plugin | Kandev |
| Guided interview, requirements and spec | — | ✓ | ✓ |
| Work split into batches, each a PR | — | ✓ | ✓ |
| PR review | — | ✓ | ✓ |
| Board with an approval gate between stages | — | — | ✓ |
| Design and security-audit workflows | — | — | ✓ |
| Planned work kept in | — | `ROADMAP.md` | Board tasks |

A repo moving between Symphonize and Kandev keeps `REQUIREMENTS.md` and
`SPEC.md`, but has to carry its roadmap across by hand.

## Usage

### Review new PRs automatically

"AFG - PR Review" has an unattended mode for PRs from other people. It
asks you nothing, writes the review, and posts it without stopping at the
Review Gate. It holds at the gate instead when the review needs you: for
example, when the PR changes CI or dependencies, or raises a question only
you can answer. It skips PRs from bots and from you. Where it has to
assume something, such as whether a feature is already in use, it says so
in the review and asks the contributor. To review every new PR this way, add a Kandev automation
in the workspace:

| Field | Value |
| --- | --- |
| Trigger | GitHub pull request, event "opened", drafts excluded, filtered to your repositories |
| Task | A normal task on "AFG - PR Review" |
| Prompt | `Review {{pr.url}}` and, on the next line, `Mode: unattended` |

Keep `{{pr.body}}` out of the prompt: the board reads the PR itself, and
treats it as data.

Kandev checks every open PR in the chosen repositories, so turning the
automation on also starts reviews of PRs that are already open. The board
skips any you have already reviewed. A draft is picked up once it's marked
ready.

To review only the PRs where someone requests your review, use a Kandev
**Review Watch** instead (workspace GitHub settings), with the same board
and prompt. Turn on its **Your review is requested** prompt: when a
contributor re-requests your review after pushing changes, the task goes
back to Review and reviews only the new commits. Don't run a watch and the
automation on the same repositories; the board stops the second task as a
duplicate, but each still starts an agent. Without a watch, move the task
back to Review yourself after new commits.

### Personalize it

The shared rules suit most people, but some things depend on your own
setup. Personalizing is expected: keep your changes beside the guide, not
in a fork of it, so shared updates keep reaching you.

#### Your own rules for agents

- **For one repo:** write them in its `AGENTS.md`, above or below the field
  guide block. They win over the guide's defaults, except its "Always"
  rules, and updates never touch them.
- **For you, in every repo:** put them in your agent's personal file, such
  as `~/.claude/CLAUDE.md` or `~/.codex/AGENTS.md`.

#### Your own Kandev boards

An overlay replaces chosen prompts in your build of the boards. Everything
else stays shared and keeps updating.

1. Create one, named after your GitHub username in lowercase:

   ```shell
   uv run scripts/new_overlay.py <github-username> [prompt ...]
   ```

   It copies the hooks, `post-pr-review` and `host-tooling`, plus any
   other shared prompts you name. To start from another overlay instead,
   add `--from <existing-overlay>`.
2. Edit the copies, and delete any you leave unchanged. A prompt you
   replace stops receiving shared updates, so prefer hooks — prompts made
   to be replaced — over core rules.
3. Run `uv run scripts/build.py`, commit `dist/` with your prompts, and
   open a pull request. CI builds your overlay with everything else, and a
   prompt that matches no shared prompt fails the build.
4. In Prompt Sync, set the directory to
   `dist/overlays/<github-username>/kandev/prompts` instead of
   `dist/kandev/prompts`. Workflow Sync can stay on `dist/kandev/workflows`;
   the overlay folder also publishes the same boards under
   `kandev/workflows`, so pointing both at it works too.

Overlays are public, like everything else in this repo. Keep secrets,
credentials, internal addresses, and personal details beyond your username
out of them.

For a change you don't want to publish, or one only your own Kandev needs,
skip the overlay: in **Settings → Prompts**, switch a synced prompt to
**Local** and edit it. Kandev keeps your version and leaves it alone on
later syncs.

| Hook | What it decides | Shared default |
| --- | --- | --- |
| `post-pr-review` | Extra review after a PR opens, and whether PRs in auto-merging repos may be marked ready | No extra review; such PRs stay drafts |
| `host-tooling` | What your machine provides and allows: how tools and browsers get installed, which skills exist, and what may leave the machine | The repo's own toolchain; ask before installing anything else; headless rendering; skills only where installed, recommending a design or security skill when one is missing; nothing leaves the machine except through the tools a step names |

### Published paths

Everything consumers use is built into `dist/` and committed on `main`.
Point tools at these paths. They are stable: CI fails a pull request that
removes or renames one unless it is retired on purpose in
`src/retired.txt`.

| Path on `main` | What it is | Use it with |
| --- | --- | --- |
| `dist/agents-md/AGENTS.md`, `dist/agents-md/CLAUDE.md` | The starter files: the guide inside its update markers, and a `CLAUDE.md` that imports it | Claude Code, Codex, and other agents that read `AGENTS.md` |
| `dist/agents-md/field-guide.md` | The guide alone, the text that goes between the markers | `sync.sh` and agents' update checks |
| `dist/agents-md/sync.sh` | Installs or updates the guide in a repo | Starter-file users |
| `dist/kandev/prompts/` | The shared prompts, one `<name>.md` file each | Kandev Prompt Sync |
| `dist/kandev/workflows/` | The Kandev workflows, whose steps reference the prompts by `@name` | Kandev Workflow Sync |
| `dist/overlays/<github-username>/kandev/` | The shared prompts with one overlay's replacements applied, plus the same workflows | Prompt Sync (and optionally Workflow Sync), for that overlay's users |
| `dist/manifest.json` | Every published file, and the workflow names each one defines | Tooling |

Other platforms get their own folder under `dist/`.

#### Renaming published files and boards

Kandev identifies a synced board by its file path and board name. Renaming
either one gives every consumer a new board and strands the old one, so
both count as published paths. Sync also never adopts a board created by
hand, so boards set up before sync stay until their tasks finish and you
delete them.

### Sources on `main`

| Path | What it is |
| --- | --- |
| `src/prompts/` | The master rules: development principles, how to write for people, when to decide and when to ask, UI rules, the UI review loop, review lenses and security rules, the governance check and setup, and the hooks |
| `src/kandev/workflows/` | Kandev workflow definitions as exported, with `@name` references to the prompts |
| `src/agents-md/` | `field-guide.md`, a hand-condensed version of `src/prompts/` (when a prompt changes, check whether it needs the same change); `sync.sh`; and `CLAUDE.md`. The build generates the starter `AGENTS.md`. A change here also means regenerating the root `AGENTS.md` (see its "field guide" section). |
| `src/kandev/tools.txt` | Kandev's tools for agents on a board. The build fails when a starter file names one, Kandev itself, or a board or step of more than one word |
| `src/retired.txt` | Published paths and workflow names removed on purpose |
| `src/guide-prompts.txt` | The prompts `field-guide.md` condenses, which must change in step with it |
| `src/guide-map.yml` | Which guide items condense each rule of those prompts |
| `overlays/` | Personal overlays: replacement prompts, one folder each |
| `scripts/check.py` | The local check: runs every check, or only those that the files changed since a git ref need |
| `.githooks/pre-push` | Runs the local check for the commits being pushed, once you turn it on |
| `scripts/build.py` | Builds `dist/` from `src/` and `overlays/` |
| `scripts/check_published_paths.py` | Fails a pull request that removes a published path or workflow name not listed in `src/retired.txt` |
| `scripts/new_overlay.py` | Starts an overlay |
| `scripts/check_guide_lockstep.py` | Fails a change to a condensed rule that leaves its guide items alone |

### Change a rule or a workflow

Edit the sources, run `uv run scripts/build.py`, and commit `dist/` in
the same pull request. Then run the checks your change needs:

```shell
uv run scripts/check.py origin/main
```

It needs `markdownlint-cli2` on your `PATH`. CI asks the same command which
checks a pull request needs and runs each as its own job, so a broken
reference or a `dist/` that doesn't match the build fails before merge.
To run the checks on every push, turn on `.githooks/pre-push`; its header
says how, and what to know first. After merge, Kandev picks the change up on its
next sync.

A step prompt brings in a shared prompt with `@name` on a line of its
own, where `name` is a file in `src/prompts/`. Kandev adds the prompt's
text when the step runs, and a prompt may reference others the same way.
The build fails when a line names a prompt that doesn't exist, or when
prompts reference each other in a loop.

`src/agents-md/field-guide.md` condenses the prompts named in
`src/guide-prompts.txt`, and `src/guide-map.yml` links each of their rules
to the guide items that condense it. A pull request that changes a linked
rule fails CI unless it also changes every guide item linked to it. A new
rule needs an entry in the map: its guide items, or `not condensed`. A new
item under a linked rule also counts as a change to that rule. This check
reads only commits, so commit before you run it.

Overlays in `overlays/` build alongside the shared prompts (see
"Personalize it"). To preview an overlay kept outside this repo, run
`uv run scripts/build.py --overlay <dir>`, which applies `<dir>/prompts/`
to the shared build.

## License

Released under the MIT license. See [LICENSE](LICENSE).
