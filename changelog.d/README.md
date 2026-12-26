# Changelog fragments

A change with user-visible lines writes them into `changelog.d/<issue>.md`, never under `[Unreleased]` in [CHANGELOG.md](../CHANGELOG.md). Only these headings, one `- ` line per entry:

```markdown
### Added
- What the player can now do.

### Changed
- What behaves differently.

### Fixed
- What works now.
```

Release: `scripts/changelog-release.py <version>` moves `[Unreleased]` and all fragments into the section of that version and removes the fragments.
