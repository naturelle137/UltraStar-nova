#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only
"""Check that relative links/images in tracked Markdown files resolve to existing files.

Anchors are ignored; http(s)/mailto and other schemes are ignored. Stdlib only.
"""
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
SRC = re.compile(r"""(?:src|srcset|href)\s*=\s*["']([^"']+)["']""")
FENCE = re.compile(r"^\s*(```|~~~)")


def tracked_markdown(root: Path):
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=root, check=True, capture_output=True, text=True,
    ).stdout.split("\n")
    return [root / p for p in out if p]


def targets(text: str):
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = re.sub(r"`[^`]*`", "", line)
        for m in LINK.finditer(line):
            yield lineno, m.group(1)
        for m in SRC.finditer(line):
            yield lineno, m.group(1)


def main() -> int:
    root = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], check=True,
                               capture_output=True, text=True).stdout.strip())
    errors = 0
    for md in tracked_markdown(root):
        if not md.exists():
            continue
        for lineno, target in targets(md.read_text(encoding="utf-8")):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                continue
            path = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not path:
                continue
            base = root if path.startswith("/") else md.parent
            if not (base / path.lstrip("/")).exists():
                print(f"{md.relative_to(root)}:{lineno}: broken link -> {target}")
                errors += 1
    if errors:
        print(f"{errors} broken link(s)")
        return 1
    print("links OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
