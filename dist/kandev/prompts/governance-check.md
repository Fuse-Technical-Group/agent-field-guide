GOVERNANCE CHECK — operator-owned rules for deciding how a run governs a repo and whether to offer governance setup. Maintained in the agent-field-guide repo (src/prompts/governance-check.md) and synced into Kandev as a saved prompt; never copy it into product repos. Read-only: it inventories and asks; the setup itself runs later as a batch.

1. INVENTORY (read-only, minutes not an audit):
   - Governance files: REQUIREMENTS.md, SPEC.md (and ROADMAP.md if present) — §req:/§spec: slug usage, `*Status:*` lines, and whether Constraints records a deployment status.
   - Native governance the repo uses instead: docs/adr/ or an ADR index, docs/rfcs/, docs/decisions/, DESIGN.md/ARCHITECTURE.md, conventions described in CONTRIBUTING.
   - Tooling: tools/governance-lint.sh, a CI workflow running it, .markdownlint.json, .vale.ini with styles/, .githooks/pre-commit, and a governance section in the agent guidance file (AGENTS.md / CLAUDE.md / CONTRIBUTING.md).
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
   BUNDLES — the operator may type a custom mix instead; honour it:
   - Recommended: governance lint script, CI workflow running it on PRs, markdown lint config, governance section in the agent guidance file, and the UI harness when the project has a user interface.
   - Recommended plus extras: the above, plus prose lint (Vale) and the pre-commit hook.
   - Files only: no tooling; this run's REQUIREMENTS.md and SPEC.md ship on their own.
   File skeletons are never offered: this run writes both files.

4. RECORD in REQUIREMENTS.md Constraints, where later steps read them:
   - "Governance: in-repo", or "Governance: ephemeral — convert to <native format and location> at publish; remove REQUIREMENTS.md/SPEC.md before PR", or "Governance: ephemeral — record decisions in the PR body; remove REQUIREMENTS.md/SPEC.md before PR".
   - "Governance setup: <components>", naming each component the chosen bundle includes (lint script, CI workflow, markdown lint, agent guidance section, UI harness, Vale, pre-commit hook) so the setup batch builds exactly those; or "Governance setup: drift fixes only"; or "Governance setup: opt-out line only"; or "Governance setup: none" (Files only, Leave it, or no offer). Add the drift items to fix, one clause each, when there are any.
