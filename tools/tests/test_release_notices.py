# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-release-notices (WP-M3-14): NOTICES and SBOM of the whole release build; an unlisted or
incompatible component fails the build."""

import json
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from usn import bundle_notices as bn
from usn import release_notices as rn
from usn.paths import REPO_ROOT

ALLOWED = bn.read_list(REPO_ROOT / "scripts" / "agpl-compatible-licences.txt")
MANIFEST = tomllib.loads((REPO_ROOT / "product" / "release-components.toml").read_text("utf-8"))


def crate(tmp: Path, name: str, licence: str | None, source: str | None = "registry") -> dict:
    d = tmp / name
    d.mkdir(exist_ok=True)
    (d / "LICENSE-MIT").write_text(f"text of {name}\n")
    return {"id": name, "name": name, "version": "1.0.0", "license": licence, "source": source,
            "license_file": None, "manifest_path": str(d / "Cargo.toml")}  # fmt: skip


def meta(*crates: dict) -> dict:
    deps = [{"pkg": c["id"], "dep_kinds": [{"kind": None}]} for c in crates]
    root = {"id": "gdext", "name": "usn-gdext", "version": "0.0.1", "license": "EUPL-1.2",
            "source": None, "license_file": None, "manifest_path": "/x/Cargo.toml"}  # fmt: skip
    nodes = [{"id": "gdext", "deps": deps}] + [{"id": c["id"], "deps": []} for c in crates]
    return {"packages": [root, *crates], "resolve": {"nodes": nodes}}


def run(tmp: Path, m: dict, game: Path | None = None, prep: Path | None = None) -> dict:
    return rn.build(m, MANIFEST, ALLOWED, tmp / "out", game=game, prep=prep, commit="abc123")


def test_notices_and_sbom_cover_crates_engine_fonts_ported_and_brand(tmp_path):
    res = run(
        tmp_path, meta(crate(tmp_path, "serde", "MIT/Apache-2.0")), game=REPO_ROOT / "product"
    )
    assert res["violations"] == []
    out = tmp_path / "out"
    text = (out / "NOTICES.md").read_text()
    for needle in ["AGPL-3.0-or-later", "github.com/naturelle137/UltraStar-nova", "abc123",
                   "R-36", "| serde | 1.0.0 | library | MIT OR Apache-2.0 |", "Nunito", "Exo 2",
                   "Godot Engine", "FidelityFX", "UltraStar Deluxe", "brand assets"]:  # fmt: skip
        assert needle in text, needle
    sbom = json.loads((out / "sbom.cdx.json").read_text())
    assert sbom["metadata"]["component"]["licenses"] == [{"expression": "AGPL-3.0-or-later"}]
    assert {"serde", "Godot Engine", "usn-gdext"} <= {c["name"] for c in sbom["components"]}
    assert (out / "LICENSE-AGPL-3.0").is_file()
    assert (out / "licenses" / "library-serde-1.0.0" / "LICENSE-MIT").is_file()
    assert any(out.glob("licenses/font-nunito*/OFL-Nunito.txt"))


@pytest.mark.parametrize("licence", ["CC-BY-NC-4.0", "MIT AND LicenseRef-NC", None, ""])
def test_unlisted_or_incompatible_crate_fails(tmp_path, licence):
    res = run(tmp_path, meta(crate(tmp_path, "badcrate", licence)))
    assert [v["component"] for v in res["violations"]] == ["badcrate"]


def test_injected_unlisted_library_and_font_fail(tmp_path):
    game = tmp_path / "game"
    (game / "godot" / "bin").mkdir(parents=True)
    (game / "godot" / "fonts").mkdir()
    (game / "godot" / "bin" / "libusn_gdext.so").write_bytes(b"own")
    (game / "godot" / "fonts" / "Nunito-Variable.ttf").write_bytes(b"listed")
    assert run(tmp_path, meta(), game=game)["violations"] == []
    (game / "godot" / "bin" / "libx264.so.165").write_bytes(b"injected")
    (game / "godot" / "fonts" / "Comic.ttf").write_bytes(b"injected")
    res = run(tmp_path, meta(), game=game)
    assert {v["component"] for v in res["violations"]} == {
        "godot/bin/libx264.so.165",
        "godot/fonts/Comic.ttf",
    }


def test_prep_environment_is_merged(tmp_path):
    prep = tmp_path / "prep"
    (prep / "licenses" / "numpy-2.0").mkdir(parents=True)
    (prep / "licenses" / "numpy-2.0" / "LICENSE.txt").write_text("numpy\n")
    (prep / "sbom.cdx.json").write_text(json.dumps({"components": [
        {"name": "numpy", "version": "2.0", "purl": "pkg:pypi/numpy@2.0",
         "licenses": [{"expression": "BSD-3-Clause"}]}]}))  # fmt: skip
    res = run(tmp_path, meta(), prep=prep)
    assert res["violations"] == []
    assert (
        "| numpy | 2.0 | preparation environment | BSD-3-Clause |"
        in (tmp_path / "out" / "NOTICES.md").read_text()
    )


def test_prep_wheel_without_a_licence_file_gets_the_standard_text(tmp_path):
    """ctranslate2, tokenizers, flatbuffers and our wheel ship no licence file (the real bundle):
    the standard text of the declared licence stands in; an undeclared one still fails."""
    prep = tmp_path / "prep"
    prep.mkdir()
    comps = [("ctranslate2", "MIT"), ("tokenizers", "Apache-2.0"), ("usn-prep", "EUPL-1.2")]
    comps.append(("odd", "LicenseRef-x"))
    (prep / "sbom.cdx.json").write_text(json.dumps({"components": [
        {"name": n, "version": "1", "purl": f"pkg:pypi/{n}@1", "licenses": [{"expression": e}]}
        for n, e in comps]}))  # fmt: skip
    res = run(tmp_path, meta(), prep=prep)
    assert [v["component"] for v in res["violations"]] == ["odd"]
    assert (tmp_path / "out/licenses/preparation-environment-ctranslate2-1/MIT.txt").is_file()


def test_real_product_closure_passes_with_cargo(tmp_path):
    """The locked crates of the product all carry an admissible licence (needs cargo metadata)."""

    cargo = REPO_ROOT / "scripts" / "dev" / "with-cargo.sh"
    if shutil.which("cargo") is None and shutil.which("distrobox") is None:
        pytest.skip("no cargo")
    r = subprocess.run([str(cargo), "cargo", "metadata", "--format-version", "1", "--locked",
                        "--filter-platform", rn.CRATE_TARGET], cwd=REPO_ROOT / "product",
                       capture_output=True, text=True, check=True)  # fmt: skip
    res = run(tmp_path, json.loads(r.stdout), game=REPO_ROOT / "product")
    assert res["violations"] == [] and res["components"] > 50


def test_component_without_licence_text_fails(tmp_path):
    c = crate(tmp_path, "notext", "BSD-3-Clause")
    (tmp_path / "notext" / "LICENSE-MIT").unlink()
    res = run(tmp_path, meta(c))
    assert res["violations"] == [{"component": "notext", "licence": "no licence text"}]


def test_missing_manifest_text_fails(tmp_path):
    manifest = {"component": [{"name": "X", "version": "1", "type": "font", "licence": "MIT",
                               "texts": ["nope/LICENSE"]}]}  # fmt: skip
    (tmp_path / "LICENSE-AGPL-3.0").write_text("agpl\n")
    res = rn.build(meta(), manifest, ALLOWED, tmp_path / "out", root=tmp_path)
    assert {"component": "X", "licence": "no licence text"} in res["violations"]


def test_unlisted_image_inside_covered_directory_fails(tmp_path):
    game = tmp_path / "game"
    for d in ("start", "fonts"):
        (game / "godot" / d).mkdir(parents=True)
    (game / "godot" / "start" / "logo-stacked-dark.png").write_bytes(b"listed")
    assert run(tmp_path, meta(), game=game)["violations"] == []
    (game / "godot" / "start" / "unlisted-third-party.png").write_bytes(b"injected")
    (game / "godot" / "fonts" / "Nunito-Other.ttf").write_bytes(b"injected")
    res = run(tmp_path, meta(), game=game)
    assert {v["component"] for v in res["violations"]} == {
        "godot/start/unlisted-third-party.png",
        "godot/fonts/Nunito-Other.ttf",
    }


def test_ffmpeg_libraries_and_dav1d_are_covered_and_noticed(tmp_path):
    game = tmp_path / "game"
    (game / "godot" / "bin").mkdir(parents=True)
    for n in ("libavcodec.so.63", "libavformat.so.63", "libavutil.so.61", "libswscale.so.10"):
        (game / "godot" / "bin" / n).write_bytes(b"lib")
    res = run(tmp_path, meta(), game=game)
    assert res["violations"] == []
    out = tmp_path / "out"
    text = (out / "NOTICES.md").read_text()
    for needle in ["FFmpeg", "LGPL-2.1-or-later", "dav1d", "BSD-2-Clause", "build-ffmpeg.sh"]:
        assert needle in text, needle
    assert any(out.glob("licenses/library-ffmpeg*/LGPL-2.1.txt"))
    assert any(out.glob("licenses/library-dav1d*/BSD-2-Clause-dav1d.txt"))
