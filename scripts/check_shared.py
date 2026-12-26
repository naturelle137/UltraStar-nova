#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Guards that keep parallel branches mergeable (#909).

1. No conflict marker in a tracked text file.
2. changelog.d/ holds well-formed fragments; [Unreleased] in CHANGELOG.md gets no line that main lacks.
3. A new translation key stands directly after its alphabetical predecessor (before it, if that is the
   last entry of the file). Existing entries keep their order.

"main" is USN_BASE_REF (default origin/main), together with its merge base with HEAD where the history
reaches it. A shallow checkout without that ref fetches it. Stdlib only.
"""
import ast
import importlib.util
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

CATALOGUES = ("product/godot/i18n/de.po", "product/godot/i18n/en.po")
# "=======" alone is not listed: it underlines Markdown headings; a conflict always has the other two.
MARKER = r"^(<{7}|>{7}|\|{7})( |$)"


class Failed(Exception):
    pass


def git(root: Path, *args: str, ok: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8")
    if result.returncode not in ok:
        raise Failed(f"git {' '.join(args)} failed ({result.returncode}): {result.stderr.strip()}")
    return result


def release_tool():
    spec = importlib.util.spec_from_file_location("changelog_release", Path(__file__).with_name("changelog-release.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def conflict_markers(root: Path) -> list[str]:
    found = set()
    for where in ((), ("--cached",)):  # working tree and index
        out = git(root, "grep", *where, "-I", "-n", "-E", MARKER, ok=(0, 1)).stdout
        found.update(out.splitlines())
    return [f"conflict marker: {line}" for line in sorted(found)]


def base_revisions(root: Path) -> list[str]:
    ref = os.environ.get("USN_BASE_REF") or "origin/main"
    exists = ("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if git(root, *exists, ok=(0, 1)).returncode:
        if not ref.startswith("origin/"):
            raise Failed(f"base ref '{ref}' does not exist")
        branch = ref.removeprefix("origin/")
        shallow = git(root, "rev-parse", "--is-shallow-repository").stdout.strip() == "true"
        depth = ["--depth=1"] if shallow else []
        git(root, "fetch", "--quiet", "--no-tags", *depth, "origin", f"+refs/heads/{branch}:refs/remotes/{ref}")
    merge_base = git(root, "merge-base", "HEAD", ref, ok=(0, 1)).stdout.strip()
    return [ref, *([merge_base] if merge_base else [])]


def show(root: Path, revision: str, path: str) -> str:
    """The file at a revision; empty when the revision does not have it."""
    if not git(root, "ls-tree", "--name-only", revision, "--", path).stdout.strip():
        return ""
    return git(root, "show", f"{revision}:{path}").stdout


def unreleased(tool, text: str) -> Counter:
    return Counter(line.rstrip() for line in tool.split(text)[1].splitlines() if line.strip()) if text else Counter()


def changelog(root: Path, bases: list[str]) -> list[str]:
    tool = release_tool()
    try:
        tool.fragments(root)
        allowed = Counter()
        for revision in bases:
            allowed |= unreleased(tool, show(root, revision, "CHANGELOG.md"))
        new = unreleased(tool, (root / "CHANGELOG.md").read_text(encoding="utf-8")) - allowed
    except tool.Invalid as error:
        return [str(error)]
    return [
        f"CHANGELOG.md: new line under [Unreleased], write it to changelog.d/<issue>.md instead: {line}"
        for line in new
    ]


def keys(text: str) -> list[str]:
    """The msgids in file order, without the gettext header."""
    found = (ast.literal_eval(line[6:].strip()) for line in text.splitlines() if line.startswith("msgid "))
    return [key for key in found if key]


def expected_order(current: list[str], new: set[str]) -> list[str]:
    order = [key for key in current if key not in new]
    for key in sorted(new):
        before = max((other for other in order if other < key), default=None)
        if before is None:
            order.insert(0, key)
        else:
            at = order.index(before)
            order.insert(at if at == len(order) - 1 else at + 1, key)
    return order


def translations(root: Path, bases: list[str]) -> list[str]:
    errors = []
    for path in CATALOGUES:
        current = keys((root / path).read_text(encoding="utf-8"))
        old = {key for revision in bases for key in keys(show(root, revision, path))}
        new = set(current) - old
        if not old or len(current) != len(set(current)):
            continue  # a new catalogue has no order to keep; duplicates fail in test_catalogue.py
        order = expected_order(current, new)
        for actual, wanted in zip(current, order, strict=True):
            if actual != wanted:
                key = wanted if wanted in new else actual
                at = order.index(key)
                place = f"directly after {order[at - 1]}" if at else f"directly before {order[1]}"
                if at and at == len(order) - 2 and order[-1] < key:
                    place = f"directly before {order[-1]}, the last entry"
                errors.append(f"{path}: new key {key} must stand {place}")
                break
    return errors


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    errors = []
    try:
        errors += conflict_markers(root)
        bases = base_revisions(root)
        errors += changelog(root, bases)
        errors += translations(root, bases)
    except Failed as error:
        errors.append(str(error))
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if not errors:
        print("shared lists OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
