# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import libscale, metacov


def library(tmp_path):
    root = tmp_path / "lib"
    manifest = libscale.write_library(root, 8, 3)
    surfaced = {
        s["id"]: {
            f: {"value": s[f], "origin": "source"}
            for f in ("title", "artist", "genre", "language", "year")
        }
        for s in manifest["songs"]
    }
    for s in manifest["songs"]:
        surfaced[s["id"]]["decade"] = {"value": s["year"] // 10 * 10, "origin": "derived"}
    return root, surfaced


def test_generated_library_preserved_and_mutants(tmp_path):
    root, surfaced = library(tmp_path)
    report = metacov.check(root, surfaced)
    assert report["ok"] and report["accepted"] == 8
    assert report["fields"]["title"]["source_available"]["share"] == 1
    assert report["fields"]["title"]["preservation"]["share"] == 1
    assert report["fields"]["decade"]["derived"]["share"] == 1
    assert report["derived_language_accuracy"]["share"] is None
    sid = next(iter(surfaced))
    original = surfaced[sid]["title"]
    for mutant in (
        None,
        {"value": "changed", "origin": "source"},
        {"value": original["value"].encode().decode("latin1"), "origin": "source"},
        {"value": original["value"], "origin": "derived"},
    ):
        surfaced[sid]["title"] = mutant
        if mutant is None:
            del surfaced[sid]["title"]
        report = metacov.check(root, surfaced)
        assert {"id": sid, "field": "title"} in report["preservation_failures"]
        assert report["fields"]["title"]["preservation"]["share"] == 7 / 8
    surfaced[sid]["title"] = original


def test_rejected_language_and_decade(tmp_path, capsys):
    root, surfaced = library(tmp_path)
    ids = list(surfaced)
    (root / ids[0] / "song.txt").write_bytes(b"bad")
    surfaced[ids[1]]["language"]["origin"] = "derived"
    surfaced[ids[2]]["language"] = {"origin": "derived", "value": "wrong"}
    surfaced[ids[3]]["decade"]["value"] = 1
    report = metacov.check(root, surfaced)
    assert report["accepted"] == 7 and report["rejected"][0]["id"] == ids[0]
    assert report["rejected_by_reason"]["RC-TXT-HDR-BPM-MISSING"] == 1
    assert report["derived_language_accuracy"] == {"compared": 2, "correct": 1, "share": 0.5}
    assert {"id": ids[3], "field": "decade"} in report["preservation_failures"]
    path = tmp_path / "surface.json"
    path.write_text(json.dumps(surfaced))
    assert metacov.main(["--library", str(root), "--surfaced", str(path)]) == 1
    output = capsys.readouterr().out
    assert "voices" not in output and "lyrics" not in output


def test_bad_surface_is_error(tmp_path):
    root, surfaced = library(tmp_path)
    surfaced["unknown"] = {}
    with pytest.raises(ValueError):
        metacov.check(root, surfaced)
