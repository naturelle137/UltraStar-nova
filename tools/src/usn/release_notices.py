# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-release-notices: NOTICES and SBOM of the whole release build (WP-M3-14, DR-REL-R3, ADR-0027).

Merges four sources into one `NOTICES.md`, `sbom.cdx.json` (CycloneDX 1.5) and `licenses/`:
the Rust crates in the normal-dependency closure of `usn-gdext` (`cargo metadata`), the
non-crate components of `product/release-components.toml` (engine, fonts, ported code, brand
assets), the preparation environment (the output of `usn-bundle-notices`), and the AGPL-3.0-or-later
mark with the corresponding-source pointer. Fails (exit 1) on a component whose licence is missing
or not on `scripts/agpl-compatible-licences.txt`, and on a shipped font, image, audio file or
shared library that no component covers. R-36 (AAC patent exposure) is named in the notices.
"""

import argparse
import glob
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from usn.bundle_notices import accepted, read_list
from usn.paths import REPO_ROOT

CRATE_TARGET = "x86_64-unknown-linux-gnu"
SOURCE_URL = "https://github.com/naturelle137/UltraStar-nova"
OWN_LIB = "libusn_gdext.so"
# Files of the game folder that carry third-party material; each needs a manifest component.
SHIPPED_GLOBS = ("godot/**/*.ttf", "godot/**/*.otf", "godot/**/*.png", "godot/**/*.svg",
                 "godot/**/*.ogg", "godot/**/*.wav", "godot/bin/*.so*")  # fmt: skip
R36 = (
    "R-36 (open): the product decodes AAC-LC (M4A) with Symphonia; its MPL-2.0 licence grants no "
    "clearance of third-party AAC patents. No patent screening has been done; builds are "
    "distributed unscreened: docs/registers/risks.md, docs/planning/owner-bundle-03.md."
)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9.+]+", "-", s.lower()).strip("-")


def spdx(expr: str) -> str:
    """Cargo's `A/B` means `A OR B`."""
    return re.sub(r"\s*/\s*", " OR ", expr.strip())


def standard_texts(expr: str) -> list[Path]:
    """Texts of `LICENSES/` for the licences named in an SPDX expression (those that exist)."""
    ids = re.findall(r"[A-Za-z0-9.+-]+", re.sub(r"\b(?:OR|AND|WITH)\b", " ", spdx(expr)))
    return [f for i in dict.fromkeys(ids) if (f := REPO_ROOT / "LICENSES" / f"{i}.txt").is_file()]


def crate_components(meta: dict) -> list[dict]:
    pk = {p["id"]: p for p in meta["packages"]}
    nodes = {n["id"]: n for n in meta["resolve"]["nodes"]}
    todo = [p["id"] for p in meta["packages"] if p["name"] == "usn-gdext"]
    if not todo:
        raise SystemExit("release_notices: usn-gdext not in the cargo metadata")
    seen: set[str] = set()
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        todo += [
            d["pkg"] for d in nodes[i]["deps"] if any(k["kind"] is None for k in d["dep_kinds"])
        ]
    out = []
    for i in sorted(seen, key=lambda i: (pk[i]["name"], pk[i]["version"])):
        p = pk[i]
        root = Path(p["manifest_path"]).parent
        texts = [
            f
            for f in (sorted(root.iterdir()) if root.is_dir() else [])
            if f.is_file() and LICENCE_FILE.search(f.name)
        ]
        if p.get("license_file"):
            texts.append(root / p["license_file"])
        if not texts:  # package ships no licence file: the standard text of each declared licence
            texts = standard_texts(p["license"] or "")
        if p["source"] is None:  # own crate: the EUPL-1.2 text
            texts = [REPO_ROOT / "LICENSES" / "EUPL-1.2.txt"]
        out.append({
            "name": p["name"], "version": p["version"], "type": "library",
            "licence": spdx(p["license"] or ""), "purl": f"pkg:cargo/{p['name']}@{p['version']}",
            "texts": list(dict.fromkeys(texts)),
            "own": p["source"] is None,
        })  # fmt: skip
    return out


LICENCE_FILE = re.compile(r"^(licen[sc]e|copying|notice|unlicense)", re.IGNORECASE)


def manifest_components(manifest: dict, root: Path, engine_version: str) -> list[dict]:
    out = []
    for c in manifest["component"]:
        version = engine_version if c["type"] == "engine" else c["version"]
        out.append({
            "name": c["name"], "version": version, "type": c["type"], "licence": c["licence"],
            "purl": f"pkg:generic/{slug(c['name'])}@{slug(version)}",
            "texts": [root / t for t in c.get("texts", [])], "notice": c.get("notice", ""),
            "url": c.get("url", ""), "covers": c.get("covers", []),
        })  # fmt: skip
    return out


def uncovered(game: Path, comps: list[dict]) -> list[str]:
    """Shipped third-party files (fonts, images, sounds, libraries) that no component covers."""
    covered: set[Path] = set()
    for c in comps:
        for g in c.get("covers", []):
            covered |= {Path(p) for p in glob.glob(str(game / g), recursive=True)}
    found: set[Path] = set()
    for g in SHIPPED_GLOBS:
        found |= {Path(p) for p in glob.glob(str(game / g), recursive=True)}
    found = {p for p in found if p.name != OWN_LIB and ".godot" not in p.parts
             and "usn-prep-env" not in p.parts}  # fmt: skip
    return sorted(str(p.relative_to(game)) for p in found - covered)


def prep_components(prep: Path | None) -> list[dict]:
    if prep is None:
        return []
    sbom = json.loads((prep / "sbom.cdx.json").read_text(encoding="utf-8"))
    out = []
    for c in sbom["components"]:
        d = prep / "licenses" / f"{c['name'].lower().replace('_', '-')}-{c['version']}"
        if c["name"] == "cpython":
            d = prep / "licenses" / "cpython"
        texts = sorted(d.iterdir()) if d.is_dir() else []
        if not texts:  # wheel without a licence file (ctranslate2, our own): the standard text
            texts = standard_texts(c["licenses"][0]["expression"])
        out.append({
            "name": c["name"], "version": c["version"], "type": "preparation environment",
            "licence": c["licenses"][0]["expression"], "purl": c["purl"], "texts": texts,
        })  # fmt: skip
    return out


def build(
    meta: dict,
    manifest: dict,
    allowed: set[str],
    out: Path,
    *,
    root: Path = REPO_ROOT,
    game: Path | None = None,
    prep: Path | None = None,
    engine_version: str = "unknown",
    commit: str = "unknown",
) -> dict:
    comps = crate_components(meta)
    mcomps = manifest_components(manifest, root, engine_version)
    comps += mcomps + prep_components(prep)
    violations = []
    for c in comps:
        try:
            ok = c["licence"] not in ("", "unknown") and accepted(c["licence"], allowed)
        except ValueError:
            ok = False
        if not ok:
            violations.append({"component": c["name"], "licence": c["licence"] or "unknown"})
        elif not any(t.is_file() for t in c["texts"]):
            violations.append({"component": c["name"], "licence": "no licence text"})
        else:
            violations += [{"component": c["name"], "licence": f"missing text {t.name}"}
                           for t in c["texts"] if not t.is_file()]  # fmt: skip
    if game is not None:
        violations += [{"component": f, "licence": "unlisted"} for f in uncovered(game, mcomps)]
    shutil.rmtree(out / "licenses", ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    for c in comps:
        dest = out / "licenses" / f"{slug(c['type'])}-{slug(c['name'])}-{slug(c['version'])}"
        for i, t in enumerate(c["texts"]):
            if t.is_file():
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(
                    t, dest / (t.name if not (dest / t.name).exists() else f"{i}-{t.name}")
                )
    shutil.copyfile(root / "LICENSE-AGPL-3.0", out / "LICENSE-AGPL-3.0")
    lines = [
        "# Third-party notices of UltraStar nova (release build)",
        "",
        "UltraStar nova is licensed AGPL-3.0-or-later as a whole (`LICENSE-AGPL-3.0`). Own",
        "code is EUPL-1.2. Corresponding source of exactly this build, with the build scripts:",
        f"{SOURCE_URL} at commit `{commit}` (`product/build.sh --release`).",
        "Generated by `usn-release-notices` (DR-REL-R3, ADR-0027). Licence texts: `licenses/`.",
        "The song preparation environment ships no model weights; the models are installed beside",
        "the game and listed in docs/legal/third-party.md.",
        "",
        "## Open review items",
        "",
        f"- {R36}",
        "",
        "## Components",
        "",
        "| Component | Version | Type | Licence |",
        "|---|---|---|---|",
        *(f"| {c['name']} | {c['version']} | {c['type']} | {c['licence'] or 'unknown'} |"
          for c in comps),
        "",
    ]  # fmt: skip
    notes = [f"- {c['name']}: {c['notice']}" for c in mcomps if c.get("notice")]
    (out / "NOTICES.md").write_text("\n".join(lines + ["## Notices", "", *notes, ""]), "utf-8")
    sbom = {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
        "metadata": {"component": {"type": "application", "name": "UltraStar nova",
                                   "version": commit,
                                   "licenses": [{"expression": "AGPL-3.0-or-later"}],
                                   "externalReferences": [{"type": "vcs", "url": SOURCE_URL}]}},
        "components": [
            {"type": {"engine": "framework", "font": "file"}.get(c["type"], "library"),
             "name": c["name"], "version": c["version"], "purl": c["purl"],
             "licenses": [{"expression": c["licence"] or "unknown"}]}
            for c in comps
        ],
    }  # fmt: skip
    (out / "sbom.cdx.json").write_text(json.dumps(sbom, indent=1) + "\n", encoding="utf-8")
    return {"components": len(comps), "violations": violations}


def main(argv: list[str] | None = None) -> int:
    import tomllib

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--metadata", type=Path, help="`cargo metadata` JSON (default: runs cargo)")
    ap.add_argument("--manifest", type=Path, default=REPO_ROOT / "product/release-components.toml")
    ap.add_argument(
        "--licences", type=Path, default=REPO_ROOT / "scripts/agpl-compatible-licences.txt"
    )
    ap.add_argument("--game", type=Path, help="product directory whose shipped files are checked")
    ap.add_argument("--prep-notices", type=Path, help="output of usn-bundle-notices (prep env)")
    ap.add_argument("--engine-version", default="unknown")
    ap.add_argument("--commit", default="unknown")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.metadata:
        meta = json.loads(a.metadata.read_text(encoding="utf-8"))
    else:
        cmd = ["cargo", "metadata", "--format-version", "1", "--locked", "--filter-platform",
               CRATE_TARGET]  # fmt: skip
        meta = json.loads(subprocess.run(cmd, cwd=REPO_ROOT / "product", check=True,
                                         capture_output=True, text=True).stdout)  # fmt: skip
    manifest = tomllib.loads(a.manifest.read_text(encoding="utf-8"))
    res = build(meta, manifest, read_list(a.licences), a.out, game=a.game, prep=a.prep_notices,
                engine_version=a.engine_version, commit=a.commit)  # fmt: skip
    print(json.dumps(res))
    return 1 if res["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
