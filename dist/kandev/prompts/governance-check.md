GOVERNANCE CHECK — operator-owned rules for deciding how a run governs a repo and whether to offer governance setup. Maintained in the agent-field-guide repo (src/prompts/governance-check.md) and synced into Kandev as a saved prompt; never copy it into product repos. Read-only: it inventories and asks; the setup itself runs later as a batch.

1. INVENTORY (read-only, minutes not an audit):
   - Governance files: REQUIREMENTS.md, SPEC.md (and ROADMAP.md if present) — §req:/§spec: slug usage, `*Status:*` lines, and whether Constraints records a deployment status.
   - Native governance the repo uses instead: docs/adr/ or an ADR index, docs/rfcs/, docs/decisions/, DESIGN.md/ARCHITECTURE.md, conventions described in CONTRIBUTING.
   - Tooling: tools/governance-lint.sh, a CI workflow running it, .markdownlint.json, .vale.ini with styles/, .githooks/pre-push (an existing .githooks/pre-commit is the repo's own: leave it alone and don't count it as the hook), and a governance section in the agent guidance file (AGENTS.md / CLAUDE.md / CONTRIBUTING.md).
   - The `Local check:` line in the agent guidance file: the command, or that it is missing and which command, if any, already runs the repo's checks.
   - The check plan, in either home principle "CI MINUTES ARE NOT FREE" names: whether it exists, and what its governance lint row says. No plan or no such row means the lint's location is local, because a broken governance file costs time, not data; a missing CI workflow is then not a gap, and an existing one stays.
   - The OPT-OUT line: a line starting `Governance: none` in the agent guidance file.
   - A repo-local PRINCIPLES.md: development principles live in the "principles" shared prompt, never in repos; flag it as drift-prone and recommend removing it.
   - Drift in existing governance files: missing slugs, missing status lines, dangling or duplicate references.
   - For projects with a user interface: the platform, theme/token setup, component library, screenshot or golden tests, and design guidelines — and whether guidelines and shipped screens visibly disagree (report it; resolving it belongs on "AFG - Design").

2. CLASSIFY into exactly one state, and settle the governance mode and setup offer for it. The task description may already settle either; then don't ask.
   - OPTED OUT (the opt-out line exists): mode EPHEMERAL to the PR body. Offer nothing and don't mention setup.
   - NATIVE (ADRs, RFCs, or design docs, and no REQUIREMENTS.md/SPEC.md): mode EPHEMERAL, converting to the native format at publish. Offer no setup; migrating the repo to these files happens only if the operator asks for it.
   - GOVERNED (REQUIREMENTS.md or SPEC.md exist): mode IN-REPO. If tooling is missing or drift exists, offer to add the missing components and fix the mechanical drift; skip the offer when nothing is missing.
   - NONE (no governance of any kind — every greenfield repo, and brownfield repos that never had any): offer setup with three choices:
     - Set it up (recommended for greenfield): mode IN-REPO — REQUIREMENTS.md and SPEC.md ship with this run — plus a setup batch with the components chosen.
     - Not now: mode EPHEMERAL to the PR body; the next run asks again.
     - Never for this repo: as "Not now", and the setup batch adds only the opt-out line to the agent guidance file (creating AGENTS.md if the repo has none), so later runs skip the offer: `Governance: none — don't offer governance setup. Agent runs keep REQUIREMENTS.md and SPEC.md out of PRs.`

3. ASK — fold everything into ONE question round, alongside any other question the step is asking, with the recommended option first. Open with the state found in one plain sentence. Describe each bundle by what it adds, never by file name alone.
   - NONE: Q1 "Set up project governance?" — Set it up / Not now / Never for this repo, as in step 2. Q2 "What should the setup include?" (applies only to "Set it up") — the bundles below.
   - GOVERNED with gaps: ONE question naming what is missing or drifting — "Fix it and add the checks" (Recommended bundle, minus what exists, plus the drift fixes) / "Fix the files only" (drift fixes, no new tooling) / "Leave it".
   CHECK PLAN — only when this run adds or changes CI: fill the rows it touches as the check plan in principle "CI MINUTES ARE NOT FREE" says, and put the ones you can't settle in this same round, never in a round of their own. Governance lint gets a row located in CI only when the operator asks for it there.
   BUNDLES — the operator may type a custom mix instead; honour it:
   - Recommended: governance lint script, markdown lint config, governance section with the `Local check:` line in the agent guidance file, a pre-push hook that runs only the checks the pushed files need (the operator turns it on), and the UI harness when the project has a user interface. Add the CI workflow that runs the governance lint on PRs only when the check plan's governance lint row says CI. When no command runs the repo's checks yet, name the one you propose for the `Local check:` line.
   - Recommended plus extras: the above, plus prose lint (Vale).
   - Files only: no tooling; this run's REQUIREMENTS.md and SPEC.md ship on their own.
   File skeletons are never offered: this run writes both files.

4. RECORD in REQUIREMENTS.md Constraints, where later steps read them:
   - "Governance: in-repo", or "Governance: ephemeral — convert to <native format and location> at publish; remove REQUIREMENTS.md/SPEC.md before PR", or "Governance: ephemeral — record decisions in the PR body; remove REQUIREMENTS.md/SPEC.md before PR".
   - "Governance setup: <components>", naming each component the chosen bundle includes (lint script, CI workflow, markdown lint, agent guidance section, pre-push hook, UI harness, Vale) so the setup batch builds exactly those, plus `Local check: <command>` when the repo has no such line yet; or "Governance setup: drift fixes only"; or "Governance setup: opt-out line only"; or "Governance setup: none" (Files only, Leave it, or no offer). Add the drift items to fix, one clause each, when there are any.
   - The check plan rows this run filled, under `### Check plan`. When the mode is ephemeral, put them under `## Check plan` in the agent guidance file instead: REQUIREMENTS.md doesn't survive to the PR.
