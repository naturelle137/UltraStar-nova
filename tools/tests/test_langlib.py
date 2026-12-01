# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import random
import shutil
import subprocess
import sys

import pytest

from usn import collect, langlib, libindex, libscale, metacov


@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    root = tmp_path / "library"
    manifest = libscale.write_library(root, 30, 42)
    return root, manifest


def edit(root, index, text, header=None):
    path = root / f"S{index:05d}" / "song.txt"
    lines = path.read_text().splitlines()
    lines = [line for line in lines if not line.startswith("#LANGUAGE:")]
    if header:
        lines.insert(0, f"#LANGUAGE:{header}")
    pos = next(i for i, line in enumerate(lines) if line.startswith(": "))
    parts = lines[pos].split(" ", 4)
    lines[pos] = " ".join(parts[:4] + [text])
    for i in range(pos + 1, len(lines)):
        if lines[i].startswith((": ", "* ", "F ", "G ")):
            lines[i] = " ".join(lines[i].split(" ", 4)[:4] + [""])
    path.write_text("\n".join(lines) + "\n")


def test_precedence_limits_invalid_and_preservation(library):
    root, manifest = library
    cases = [
        ("I see the clouds and my little cat", "German", "de", "header", "en"),
        ("I see the clouds and my little cat", None, "en", "detected", "en"),
        ("Ich sehe die Wolken and you see the sky", None, None, "none", "unknown"),
        ("ich und", None, None, "none", "unknown"),
        ("Nous regardons les nuages dans le ciel bleu", None, None, "none", "unknown"),
    ]
    for i, (text, header, *_) in enumerate(cases):
        edit(root, i, text, header)
    (root / "S00005" / "song.txt").write_text("invalid")
    surfaced = {s["id"]: {} for s in manifest["songs"]}
    before = metacov.check(root, surfaced)
    libindex.scan(root.resolve(), True)
    index_before = libindex._index_path(root.resolve()).read_bytes()
    source_before = {p: p.read_bytes() for p in root.glob("*/song.txt")}
    lib = langlib.Library(root)
    lib.rescan()
    for i, (_, header, value, origin, detected) in enumerate(cases):
        assert lib.records[f"S{i:05d}"] == {
            "header": header,
            "detected": detected,
            "language": value,
            "origin": origin,
        }
    assert "S00005" not in lib.records
    assert metacov.check(root, surfaced) == before
    assert libindex._index_path(root.resolve()).read_bytes() == index_before
    assert {p: p.read_bytes() for p in source_before} == source_before


def test_rescan_and_filter_oracle(library):
    root, _ = library
    rng = random.Random(12)
    for i in range(30):
        edit(
            root,
            i,
            rng.choice(
                [
                    "I see the clouds and my little cat",
                    "ich und du sie wir",
                    "Nous regardons les nuages dans le ciel bleu",
                ]
            ),
            None,
        )
    lib = langlib.Library(root)
    for step in range(4):
        lib.rescan()
        entries = [v["meta"] for v in lib.store.state["songs"].values() if not v["missing"]]
        for language in (None, "en", "de"):
            assert lib.filter(language=language) == collect.oracle_filter(
                entries, language=language
            )
        if step == 0:
            edit(root, 0, "I see the clouds and my little cat", None)
        elif step == 1:
            (root / "S00000").rename(root / "renamed")
        elif step == 2:
            shutil.rmtree(root / "renamed")
    assert "S00000" not in lib.records and "renamed" not in lib.records
    assert "renamed" not in lib.filter(language="en")


def test_cli(library):
    root, _ = library
    run = subprocess.run(
        [sys.executable, "-m", "usn.langlib", str(root)], capture_output=True, text=True, check=True
    )
    assert json.loads(run.stdout)["ok"]
