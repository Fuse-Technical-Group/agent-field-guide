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

- Agents clean up their scratch when their work is done: the field guide
  says so, batches delete theirs before handing off, and the Open PR steps
  delete what is left. Each keeps only what someone may still use, and
  says what it kept.
- Public release under the MIT license. The starter files install and
  update without a GitHub login.
- The governance lint checks that README.md has Installation, Usage and
  License headings, and that CHANGELOG.md has an Unreleased heading.
