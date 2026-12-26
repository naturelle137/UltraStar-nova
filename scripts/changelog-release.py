#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Move [Unreleased] and all changelog.d/<issue>.md fragments into the section of a version.

Usage: changelog-release.py <version|vX.Y.Z> [--date YYYY-MM-DD] [--root DIR]

The fragments are removed. Nothing is written when a fragment is malformed, the version already has a
section or there is no entry to release. Stdlib only.
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

SECTIONS = ("Added", "Changed", "Fixed")
FRAGMENT = re.compile(r"[1-9][0-9]*\.md")
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?")


class Invalid(Exception):
    pass


def parse_fragment(path: Path) -> dict[str, list[str]]:
    """Heading -> entry lines of one fragment."""
    found: dict[str, list[str]] = {}
    heading = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("### "):
            heading = line[4:]
            if heading not in SECTIONS:
                raise Invalid(f"{path.name}:{number}: heading must be one of {', '.join(SECTIONS)}")
            found.setdefault(heading, [])
        elif heading and (line.startswith("- ") or (line.startswith("  ") and found[heading])):
            found[heading].append(line)
        else:
            raise Invalid(f"{path.name}:{number}: expected a '### ' heading followed by '- ' entries")
    if not found or not all(found.values()):
        raise Invalid(f"{path.name}: a heading without entries, or no entry at all")
    return found


def fragments(root: Path) -> list[tuple[Path, dict[str, list[str]]]]:
    """All fragments in issue order; every other file in changelog.d/ is an error."""
    directory = root / "changelog.d"
    paths = [p for p in directory.glob("*") if p.name != "README.md"]
    for p in paths:
        if not (p.is_file() and FRAGMENT.fullmatch(p.name)):
            raise Invalid(f"changelog.d/{p.name}: a fragment is named <issue>.md")
    return [(p, parse_fragment(p)) for p in sorted(paths, key=lambda p: int(p.stem))]


def split(text: str) -> tuple[str, str, str]:
    """(up to the [Unreleased] heading, its body, the released sections)."""
    match = re.search(r"^## \[Unreleased\][^\n]*\n", text, re.M)
    if not match:
        raise Invalid("CHANGELOG.md has no '## [Unreleased]' heading")
    rest = text[match.end() :]
    following = re.search(r"^## ", rest, re.M)
    cut = following.start() if following else len(rest)
    return text[: match.end()], rest[:cut], rest[cut:]


def release(root: Path, version: str, date: str) -> None:
    version = version.removeprefix("v")
    if not VERSION.fullmatch(version):
        raise Invalid(f"'{version}' is not a version (X.Y.Z or X.Y.Z-rc.N)")
    log = root / "CHANGELOG.md"
    head, body, tail = split(log.read_text(encoding="utf-8"))
    if re.search(rf"^## \[{re.escape(version)}\]", tail, re.M):
        raise Invalid(f"CHANGELOG.md already has a section '## [{version}]'")

    intro: list[str] = []
    sections: dict[str, list[str]] = {}
    heading = None
    for line in body.splitlines():
        if line.startswith("### "):
            heading = line[4:].strip()
            sections.setdefault(heading, [])
        elif heading is None:
            intro.append(line)
        elif line.strip():
            sections[heading].append(line)
    found = fragments(root)
    for _, part in found:
        for name, lines in part.items():
            sections.setdefault(name, []).extend(lines)
    if not any(line.startswith("- ") for lines in sections.values() for line in lines):
        raise Invalid("nothing to release: no entry under [Unreleased] and no fragment")

    blocks = ["\n".join(intro).strip()]
    order = [*SECTIONS, *(name for name in sections if name not in SECTIONS)]
    blocks += ["\n".join([f"### {name}", *sections[name]]) for name in order if sections.get(name)]
    section = f"## [{version}] - {date}\n\n" + "\n\n".join(b for b in blocks if b) + "\n"
    new = head + "\n" + section + (f"\n{tail}" if tail else "")
    temp = log.with_name("CHANGELOG.md.tmp")
    temp.write_text(new, encoding="utf-8")
    temp.replace(log)
    for path, _ in found:
        path.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version")
    parser.add_argument("--date", type=datetime.date.fromisoformat, default=datetime.datetime.now(datetime.UTC).date())
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        release(args.root, args.version, args.date.isoformat())
    except Invalid as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
