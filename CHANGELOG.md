# Changelog

Notable changes to this repo are recorded here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed

- **Breaking:** the published files moved from the `dist` branch to
  `dist/` on `main`. Point Kandev Workflow Sync and Prompt Sync at branch
  `main`, directories `dist/kandev/workflows` and `dist/kandev/prompts`
  (or `dist/overlays/<name>/kandev/prompts`), and re-run `sync.sh` from
  `main` in repos that installed the starter files.

### Added

- Principle 16, fast feedback at equal quality, and a matching field guide
  rule. Agents use the machine's hardware acceleration and cores, run
  independent proofs in parallel, run targeted tests while iterating,
  wait on conditions instead of fixed timers, and tell the operator when
  a small change on their side would save a lot of time. Batches run the
  full CI command once after their last workstream instead of after each
  one, Verify & Harden skips a CI run on a commit that already passed, and
  fan-out rules for sharing the machine queue only for resources that
  cannot be shared.
- Agents clean up their scratch when their work is done: the field guide
  says so, batches delete theirs before handing off, and the Open PR steps
  delete what is left. Each keeps only what someone may still use, and
  says what it kept.
- Public release under the MIT license. The starter files install and
  update without a GitHub login.
- The governance lint checks that README.md has Installation, Usage and
  License headings, and that CHANGELOG.md has an Unreleased heading.
