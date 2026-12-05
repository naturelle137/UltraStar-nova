# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""(dir, file, sha256) triples of models.yaml without a YAML dependency (disposable, ADR-0022)."""

import re
from pathlib import Path


def files(path: Path) -> list[tuple[str, str, str]]:
    out, folder, name = [], None, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"\s+dir: (\S+)$", line):
            folder = m[1]
        if m := re.search(r"\bfile: ([^,}\s]+)", line):
            name = m[1]
        if (m := re.search(r"\bsha256: ([0-9a-f]{64})", line)) and name:
            out.append((folder, name, m[1]))
            name = None
    if not out:
        raise ValueError("empty model manifest")
    return out
