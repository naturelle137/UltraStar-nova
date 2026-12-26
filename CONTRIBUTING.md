# Contributing to UltraStar nova

Thanks for your interest! This file is the single source of truth for contribution rules, for humans and automated agents alike.

## Before you start

- Read the [Code of Conduct](CODE_OF_CONDUCT.md). It applies to all participation.
- The project is in the planning phase. The tech stack is not chosen yet; setup instructions will be added here once it is. Project documentation: [docs/README.md](docs/README.md).
- For larger changes, open an issue first (issue forms in the repository).

## Language

- English: code, identifiers, comments, technical docs, issues, PRs, commits.
- README: German primary, English secondary.
- Product UI: German for the MVP, English from the first regular release. UI strings must be translatable (no hard-coded user-facing text).

## Branching and commits

- `main` is the only long-lived branch; changes arrive via pull request from a feature branch.
- [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): description` (`feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`). Example: `docs: add roadmap`.
- Sign off every commit (DCO): `git commit -s`.

## Pull requests

- Small and focused; review your own diff first.
- Describe what and why; reference issues and IDs.
- Lists that parallel branches share (the gate enforces the first two):
  - User-visible changes go into `changelog.d/<issue>.md` ([format](changelog.d/README.md)), never under `[Unreleased]` in `CHANGELOG.md`.
  - A new translation key goes into `de.po` and `en.po` directly after the existing `msgid` that precedes it alphabetically (before it if that is the last entry); existing entries are not re-sorted.
  - Lists in `product/tests/test_catalogue.py` hold one item per line, sorted.
  - New `PFS-`, `CFG-` and ADR IDs: [docs/README.md](docs/README.md) §New IDs.
- Run `scripts/check.sh` locally; it must pass (REUSE licence lint, Markdown link check, media/model-weight guard, UltraStar song-file guard, AGPL-compatible-licence guard). CI runs the same gate (`ci-ok`). Its test files (about 3 GB at the peak) go to a directory on disk (`scripts/dev/with-disk-tmp.sh`), removed after a passing run.
- Decisions are documented as ADRs in `docs/decisions/`; change an existing decision in its ADR, never in a second one. Docs contain only the currently valid state: update affected docs and remove what is no longer valid in the same PR (git is the history).

## Licence of contributions

Inbound = outbound: code is licensed under [EUPL-1.2](LICENSE), documentation and brand assets under [CC BY-SA 4.0](LICENSE-CC-BY-SA-4.0); scopes in [docs/legal/licensing.md](docs/legal/licensing.md). By signing off with the [Developer Certificate of Origin](https://developercertificate.org/) you certify that you have the right to submit your contribution under that licence. You also permit your code contribution to be distributed as part of the product as a whole under [AGPL-3.0-or-later](LICENSE-AGPL-3.0); your files stay EUPL-1.2. Third-party code (copied, adapted, ported or translated, including GPL/AGPL code) is not your own contribution: it keeps its licence and must be marked as described in [docs/legal/licensing.md](docs/legal/licensing.md) §Third-party code.

## Third-party material and music

- Never commit copyrighted music, lyrics, song files, audio/video or covers.
- Never commit model weights without a register entry.
- Third-party additions in the register scope ([docs/legal/third-party.md](docs/legal/third-party.md) §Register scope, ADR-0027) need a register entry before use; dev/build/test tools are covered by the lockfile and the licence check.

## Bugs and feature proposals

Use the issue forms: bug report, work package, or decision request. Security issues: see [SECURITY.md](SECURITY.md), not public issues.

## Automated agents

Agents follow this file plus the additional agent-specific rules in [AGENTS.md](AGENTS.md).
