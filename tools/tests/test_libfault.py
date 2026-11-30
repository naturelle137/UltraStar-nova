# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import os
from pathlib import Path

import pytest

from usn import codec, fixtures, libfault
from usn.paths import REPO_ROOT


@pytest.fixture
def work(tmp_path, monkeypatch):
    w = tmp_path / "work"
    w.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(w))
    return w


@pytest.fixture
def lib(work):
    out = work / "lib"
    libfault.write(out, 1)
    yield out
    libfault.cleanup(out)


def _oracle(out: Path) -> dict:
    return json.loads((out / "oracle.json").read_text())


def test_every_catalogue_item_has_entry_and_verdict(lib):
    o = _oracle(lib)
    by_id = {e["id"]: e for e in o["entries"]}
    steps = {f"step-{s['step']}" for s in o["steps"]}
    assert set(o["catalogue"]) == set(libfault.CATALOGUE)
    for item, ids in o["catalogue"].items():
        assert ids, item
        for i in ids:
            if i in by_id:
                assert by_id[i]["verdict"] in ("valid", "invalid") and item in by_id[i]["catalogue"]
            else:
                assert i in steps and item.startswith("scan-")
    assert all(e["reasons"] or e["verdict"] == "valid" for e in o["entries"])


def test_catalogue_matches_metrics_row():
    row = next(
        ln
        for ln in (REPO_ROOT / "docs/strategy/metrics.md").read_text().splitlines()
        if ln.startswith("| DS-LIB-FAULT")
    )
    for token in ("missing audio", "duplicate songs", "non-UTF-8", "malformed headers/notes"):
        assert token in row
    for token in ("unreadable files", "symlink loops", "zero-length audio", "added/removed"):
        assert token in row


def test_codec_reproduces_every_txt_level_verdict(lib):
    o = _oracle(lib)
    checked = 0
    for e in o["entries"]:
        if e["txt_expect"] is None:
            continue
        res = codec.parse((lib / "library" / e["txt"]).read_bytes())
        assert res.status == e["txt_expect"]["status"], e["id"]
        assert sorted({r.code for r in res.reasons}) == sorted(e["txt_expect"]["reasons"]), e["id"]
        fatal = res.status == "fatal" or any(
            libfault.LIB_REASONS.get(c) == "fatal" for c in e["reasons"] if c.startswith("LIB-")
        )
        assert e["verdict"] == ("invalid" if fatal else "valid"), e["id"]
        checked += 1
    assert checked >= len(fixtures.DEFECTS)


def test_deterministic_per_seed(work):
    def tree(seed):
        out = work / f"s{seed}"
        libfault.write(out, seed)
        snap = {
            str(p.relative_to(out)): p.read_bytes() if p.is_file() and not p.is_symlink() else None
            for p in sorted(out.rglob("*"))
            if os.access(p, os.R_OK) or p.is_symlink()
        }
        libfault.cleanup(out)
        return snap

    assert tree(1) == tree(1)
    assert tree(1) != tree(2)


def _songs(lib: Path) -> set[str]:
    found = set()
    for d, _dirs, files in os.walk(lib / "library"):
        if any(f.endswith(".txt") for f in files):
            found.add(Path(d).relative_to(lib / "library").as_posix())
    return found


def test_tree_matches_initial_state_and_mutations(lib):
    o = _oracle(lib)
    assert _songs(lib) == {r["path"] for r in o["initial_state"]}
    script = json.loads((lib / "mutations.json").read_text())["steps"]
    assert {s["op"] for s in script} == {"add", "remove", "modify", "rename"}
    for step, exp in zip(script, o["steps"], strict=True):
        libfault.apply_step(lib, step)
        assert _songs(lib) == {r["path"] for r in exp["state"]}, step
        if step["step"] in (3, 4):
            txt = lib / "library" / step["path"]
            audio = next(
                line[7:] for line in txt.read_text().splitlines() if line.startswith("#AUDIO:")
            )
            assert not (txt.parent / audio).exists()
            row = next(r for r in exp["state"] if r["path"] == txt.parent.name)
            assert row["verdict"] == "invalid" and "LIB-AUDIO-MISSING" in row["reasons"]
    final = {r["path"]: r for r in o["steps"][-1]["state"]}
    assert final["Renamed Song"]["verdict"] == "valid"
    assert final["duplicate-a"]["reasons"] == []  # canonical after Duplicate-B was removed
    assert final["added-song-copy"]["reasons"] == ["LIB-DUPLICATE"]
    assert final["malformed-note"]["verdict"] == "invalid"
    assert final["ok-basic"]["verdict"] == "invalid"
    assert "unreadable-txt" not in final


def test_fault_files_exist(lib):
    L = lib / "library"
    assert (L / "unreadable-txt/unreadable-txt.txt").stat().st_mode & 0o777 == 0
    assert (L / "symlink-loop-dir/loop").is_symlink()
    verdicts = {e["id"]: e["verdict"] for e in _oracle(lib)["entries"]}
    assert verdicts["symlink-loop-dir"] == "valid" and verdicts["symlink-loop-txt"] == "invalid"
    with pytest.raises(OSError):
        (L / "symlink-loop-txt/self.txt").read_bytes()
    assert (L / "zero-length-audio/zero-length-audio.wav").stat().st_size == 0
    assert any(len(p.as_posix()) > 400 for p in (L / "x").parent.glob("a" * 200 + "/*/*"))
    assert (L / "Duplicate-B/duplicate.txt").read_bytes() == (
        L / "duplicate-a/duplicate.txt"
    ).read_bytes()


def test_cleanup_leaves_nothing_and_cli_guard(work, capsys, tmp_path):
    out = work / "x"
    assert fixtures.main(["library-fault", "--seed", "3", "--out", str(out)]) == 0
    res = json.loads(capsys.readouterr().out)
    assert res["ok"] and res["entries"] > 20
    libfault.cleanup(out)
    assert list(work.iterdir()) == []
    for bad in (tmp_path / "outside", work, REPO_ROOT / "tmp-lib"):
        assert fixtures.main(["library-fault", "--out", str(bad)]) == 2
        assert not json.loads(capsys.readouterr().out)["ok"]
    assert not (REPO_ROOT / "tmp-lib").exists()


def test_cli_rejects_repository_output_when_work_is_parent(monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(Path(REPO_ROOT.anchor)))
    out = REPO_ROOT / "tmp-lib"
    assert fixtures.main(["library-fault", "--out", str(out)]) == 2
    assert not json.loads(capsys.readouterr().out)["ok"]
    assert not out.exists()
