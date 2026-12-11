# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-bundle-notices: licence check, third-party notices and SBOM of the bundled worker runtime.

Reads every distribution installed in the bundled Python (ADR-0027 (a), DR-REL-R3), resolves its
licence to SPDX ids, and fails unless every package satisfies the AGPL-3.0-compatible list
(`scripts/agpl-compatible-licences.txt`, the list `scripts/check.sh` guards the repo with).
Writes `NOTICES.md`, the licence texts and `sbom.cdx.json` (CycloneDX 1.5) to `--out`. Standard
library only: the bundle runs it with its own interpreter. Licence data that cannot be resolved is
a violation.
"""

import argparse
import json
import re
import shutil
import sys
from importlib.metadata import Distribution, distributions
from pathlib import Path

# Free-text licence names of package metadata (License field, classifiers) -> SPDX id.
TEXT_IDS = {
    "mit": "MIT",
    "mit license": "MIT",
    "bsd": "BSD-3-Clause",
    "bsd license": "BSD-3-Clause",
    "3-clause bsd license": "BSD-3-Clause",
    "apache 2.0": "Apache-2.0",
    "apache software license": "Apache-2.0",
    "isc license (iscl)": "ISC",
    "mozilla public license 2.0 (mpl 2.0)": "MPL-2.0",
    "python software foundation license": "PSF-2.0",
}
LICENCE_FILE = re.compile(r"(^|/)(licen[sc]e|copying|notice|authors)[^/]*$", re.IGNORECASE)
TOKEN = re.compile(r"\(|\)|[^\s()]+")


def read_list(path: Path) -> set[str]:
    return {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()}


def accepted(expression: str, allowed: set[str]) -> bool:
    """SPDX expression (AND, OR, WITH, parentheses) satisfied by the allowed ids."""
    toks = TOKEN.findall(expression)
    pos = 0

    def atom() -> bool:
        nonlocal pos
        if pos >= len(toks):
            raise ValueError(expression)
        t = toks[pos]
        pos += 1
        if t == "(":
            v = disjunction()
            if pos >= len(toks) or toks[pos] != ")":
                raise ValueError(expression)
            pos += 1
            return v
        if t in (")", "AND", "OR", "WITH"):
            raise ValueError(expression)
        if pos < len(toks) and toks[pos] == "WITH":  # an exception only widens the licence
            pos += 2
        return t.removesuffix("+") in allowed or t in allowed

    def conjunction() -> bool:
        nonlocal pos
        v = atom()
        while pos < len(toks) and toks[pos] == "AND":
            pos += 1
            v = atom() and v
        return v

    def disjunction() -> bool:
        nonlocal pos
        v = conjunction()
        while pos < len(toks) and toks[pos] == "OR":
            pos += 1
            v = conjunction() or v
        return v

    ok = disjunction()
    if pos != len(toks):
        raise ValueError(expression)
    return ok


def licence_expression(dist: Distribution) -> str:
    md = dist.metadata
    if expr := (md.get("License-Expression") or "").strip():
        return expr
    texts = []
    lic = (md.get("License") or "").strip()
    if lic and len(lic) < 200:  # longer values are embedded licence texts
        texts.append(lic)
    texts += [
        c.split("::")[-1].strip()
        for c in md.get_all("Classifier") or []
        if c.startswith("License ::")
    ]
    for t in texts:
        if (i := TEXT_IDS.get(t.lower())) is not None:
            return i
        # a bare SPDX id or expression in the License field (tqdm: `MPL-2.0 AND MIT`)
        if re.fullmatch(r"[A-Za-z0-9.+-]+( (AND|OR) [A-Za-z0-9.+-]+)*", t):
            return t
    return ""


def licence_files(dist: Distribution) -> list[tuple[str, Path]]:
    out = []
    for f in dist.files or []:
        if ".." not in f.parts and LICENCE_FILE.search(f.as_posix()):
            p = Path(dist.locate_file(f))
            if p.is_file():
                out.append((f.name, p))
    return out


WORKER_TITLE = "song preparation worker runtime"
WORKER_WEIGHTS = (
    "No model weights are part of the bundle (their notices are written by `install-models`)."
)


def build(
    site: list[str],
    python_dir: Path | None,
    allowed: set[str],
    out: Path,
    title: str = WORKER_TITLE,
    weights: str = WORKER_WEIGHTS,
) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    comps, violations = [], []
    for d in sorted(distributions(path=site), key=lambda d: d.metadata["Name"].lower()):
        name, version = d.metadata["Name"], d.version
        expr = licence_expression(d)
        try:
            ok = bool(expr) and accepted(expr, allowed)
        except ValueError:
            ok = False
        if not ok:
            violations.append({"package": name, "licence": expr or "unknown"})
        dest = out / "licenses" / f"{name.lower().replace('_', '-')}-{version}"
        for fname, src in licence_files(d):
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest / fname)
        comps.append({"name": name, "version": version, "licence": expr or "unknown"})
    if python_dir is not None:  # the interpreter itself (CPython, PSF-2.0)
        text = next(iter(python_dir.glob("lib/python3*/LICENSE.txt")), None)
        version = text.parent.name.removeprefix("python") if text is not None else "unknown"
        if text is not None:
            dest = out / "licenses" / "cpython"
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(text, dest / "LICENSE.txt")
        comps.append({"name": "cpython", "version": version, "licence": "PSF-2.0"})
        if "PSF-2.0" not in allowed:
            violations.append({"package": "cpython", "licence": "PSF-2.0"})
    lines = [
        f"# Third-party notices of the {title}",
        "",
        "Generated by `usn-bundle-notices` (ADR-0027 (a)). Licence texts: `licenses/<package>/`.",
        "The standalone CPython is python-build-standalone; its statically linked C libraries are",
        "listed in the upstream notes (https://github.com/astral-sh/python-build-standalone).",
        weights,
        "",
        "| Package | Version | Licence |",
        "|---|---|---|",
        *(f"| {c['name']} | {c['version']} | {c['licence']} |" for c in comps),
        "",
    ]
    (out / "NOTICES.md").write_text("\n".join(lines), encoding="utf-8")
    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "components": [
            {
                "type": "library",
                "name": c["name"],
                "version": c["version"],
                "purl": f"pkg:pypi/{c['name'].lower().replace('_', '-')}@{c['version']}",
                "licenses": [{"expression": c["licence"]}],
            }
            for c in comps
        ],
    }
    (out / "sbom.cdx.json").write_text(json.dumps(sbom, indent=1) + "\n", encoding="utf-8")
    return {"packages": len(comps), "violations": violations}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", action="append", required=True, help="site-packages directory")
    ap.add_argument("--python-dir", type=Path, help="root of the bundled interpreter")
    ap.add_argument("--licences", type=Path, required=True, help="AGPL-compatible id list")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = build(a.site, a.python_dir, read_list(a.licences), a.out)
    print(json.dumps(res))
    return 1 if res["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
