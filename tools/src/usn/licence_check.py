# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-licence-check: fail on NC, ND, unknown or proprietary licences among locked packages.

Package set = uv.lock (direct and transitive); licence data = installed distribution
metadata (run after `uv sync`). Exceptions: tools/licence-allowlist.toml (ADR-0027 (b)).
"""

import argparse
import json
import re
import sys
import tomllib
from importlib.metadata import PackageNotFoundError, distribution, distributions
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2]
BAD = re.compile(
    r"non[- ]?commercial|\bNC\b|-NC\b|no[- ]?deriv|-ND\b|\bND\b|proprietary|commercial use|"
    r"all rights reserved|research[- ]only|\bSSPL\b|\bBUSL\b|business source",
    re.IGNORECASE,
)
# Anything non-empty that does not match BAD is accepted.


def locked_packages(lock: Path) -> list[str]:
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    out = []
    for p in data.get("package", []):
        src = p.get("source", {})
        if "editable" in src or "virtual" in src:  # the project itself
            continue
        out.append(p["name"])
    return sorted(out)


def licence_text(dist) -> str:
    md = dist.metadata
    parts = [md.get("License-Expression") or ""]
    parts += [c for c in (md.get_all("Classifier") or []) if c.startswith("License ::")]
    lic = md.get("License") or ""
    if lic and len(lic) < 200:  # long values are embedded licence texts
        parts.append(lic)
    return "; ".join(p for p in parts if p).strip()


def load_allowlist(path: Path) -> set[str]:
    if not path.exists():
        return set()
    entries = tomllib.loads(path.read_text(encoding="utf-8")).get("allow", [])
    for e in entries:
        if not e.get("reason"):
            raise SystemExit(f"allowlist entry {e.get('package')!r} lacks a reason")
    return {e["package"].lower().replace("_", "-") for e in entries}


def check(lock: Path, allowlist: Path, search_path: list[str] | None = None) -> dict:
    allowed = load_allowlist(allowlist)
    found = {
        d.metadata["Name"].lower().replace("_", "-"): d
        for d in (distributions(path=search_path) if search_path else distributions())
    }
    violations = []
    names = locked_packages(lock)
    for name in names:
        key = name.lower().replace("_", "-")
        if key in allowed:
            continue
        d = found.get(key)
        if d is None:
            try:
                d = distribution(name) if not search_path else None
            except PackageNotFoundError:
                d = None
        text = licence_text(d) if d else ""
        if not text:
            violations.append({"package": name, "licence": text or "unknown"})
        elif BAD.search(text):
            violations.append({"package": name, "licence": text})
    return {"checked": len(names), "violations": violations}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lock", type=Path, default=TOOLS / "uv.lock")
    ap.add_argument("--allowlist", type=Path, default=TOOLS / "licence-allowlist.toml")
    ap.add_argument("--metadata-path", action="append", help="dir with *.dist-info (default: env)")
    a = ap.parse_args(argv)
    res = check(a.lock, a.allowlist, a.metadata_path)
    print(json.dumps(res))
    return 1 if res["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
