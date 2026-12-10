# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-bundle-notices (WP-M2-38): licence resolution against the AGPL-compatible list, notices and
SBOM; the non-editable `usn` wheel carries the song model schema."""

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from usn import bundle_notices as bn
from usn import songmodel
from usn.paths import REPO_ROOT

LIST = REPO_ROOT / "scripts" / "agpl-compatible-licences.txt"


def dist(site: Path, name: str, version: str, **meta: str) -> None:
    d = site / f"{name}-{version}.dist-info"
    d.mkdir(parents=True)
    lines = [f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}"]
    lines += [f"{k.replace('_', '-')}: {v}" for k, v in meta.items()]
    (d / "METADATA").write_text("\n".join(lines) + "\n")
    (d / "LICENSE").write_text(f"licence text of {name}\n")
    (d / "RECORD").write_text(f"{d.name}/LICENSE,,\n")


@pytest.mark.parametrize(
    ("expr", "ok"),
    [
        ("MIT", True),
        ("BSD-2-Clause AND Apache-2.0 WITH LLVM-exception", True),
        ("Apache-2.0 OR BSD-2-Clause", True),
        ("GPL-3.0-only OR MIT", True),
        ("LicenseRef-Proprietary OR MIT", True),
        ("(MIT OR Foo) AND Bar", False),
        ("MIT AND LicenseRef-NC", False),
        ("CC-BY-NC-4.0", False),
        ("", False),
    ],
)
def test_expression_against_the_list(expr, ok):
    allowed = bn.read_list(LIST)
    assert (bool(expr) and bn.accepted(expr, allowed)) is ok


def test_list_covers_what_check_sh_guards():
    allowed = bn.read_list(LIST)
    assert {"EUPL-1.2", "AGPL-3.0-or-later", "MPL-2.0", "MIT", "PSF-2.0"} <= allowed
    assert "CC-BY-NC-4.0" not in allowed


def test_notices_sbom_and_violations(tmp_path):
    site, out = tmp_path / "site", tmp_path / "out"
    dist(site, "good", "1.0", License_Expression="MIT")
    dist(site, "old_style", "2.0", License="BSD 3-Clause License".replace(" License", " License"),
         Classifier="License :: OSI Approved :: BSD License")  # fmt: skip
    dist(site, "bare", "3.0", License="Apache-2.0")
    dist(site, "two", "1.0", License="MPL-2.0 AND MIT")
    res = bn.build([str(site)], None, bn.read_list(LIST), out)
    assert res["violations"] == [] and res["packages"] == 4
    assert (out / "licenses" / "good-1.0" / "LICENSE").read_text() == "licence text of good\n"
    sbom = json.loads((out / "sbom.cdx.json").read_text())
    assert {c["name"]: c["licenses"][0]["expression"] for c in sbom["components"]} == {
        "bare": "Apache-2.0", "good": "MIT", "old_style": "BSD-3-Clause",
        "two": "MPL-2.0 AND MIT"}  # fmt: skip
    assert "| good | 1.0 | MIT |" in (out / "NOTICES.md").read_text()

    dist(site, "nc", "1.0", License_Expression="CC-BY-NC-4.0")
    dist(site, "nolic", "1.0")
    res = bn.build([str(site)], None, bn.read_list(LIST), tmp_path / "out2")
    assert {v["package"] for v in res["violations"]} == {"nc", "nolic"}
    r = subprocess.run(
        [sys.executable, "-I", "-m", "usn.bundle_notices", "--site", str(site), "--licences",
         str(LIST), "--out", str(tmp_path / "out3")],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert r.returncode == 1 and "nolic" in r.stdout


def test_wheel_carries_the_song_model_schema(tmp_path):
    """A non-editable install has no checkout: the schema is package data (moved release bundle)."""
    subprocess.run(
        ["uv", "build", "--wheel", "--quiet", str(REPO_ROOT / "tools"), "-o", str(tmp_path)],
        check=True,
    )
    wheel = next(tmp_path.glob("usn-*.whl"))
    with zipfile.ZipFile(wheel) as z:
        packed = json.loads(z.read("usn/data/song-model-schema-v0.json"))
    assert packed == songmodel.load_schema()
