# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import os
import subprocess
import sys

import pytest

from usn import libfault, libindex, libscale, libsuite

IMPL = [sys.executable, "-m", "usn.libindex"]


@pytest.fixture
def work(tmp_path, monkeypatch):
    w = tmp_path / "work"
    w.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(w))
    return w


@pytest.fixture(scope="module")
def scale(tmp_path_factory):
    out = tmp_path_factory.mktemp("scale")
    manifest = libscale.write_library(out, 30, 1)
    queries = libscale.make_queries(manifest, per_class=2)
    return out, queries


def mutant(code):
    """Adapter command with a deliberately broken scanner (patch applied before main)."""
    return [
        sys.executable,
        "-c",
        f"import sys\nfrom usn import libindex\n{code}\nsys.exit(libindex.main())",
    ]


def suite(impl, work, scale, seed=1):
    return libsuite.run(impl, scale[0], scale[1], work, seed=seed, timeout=60)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_suite_passes_for_three_seeds(work, scale, seed):
    report = suite(IMPL, work, scale, seed)
    assert report["fault_failures"] == {}
    assert report["ok"] and report["kpi06_ok"]


MUTANTS = {
    "missing-file": ("libindex._ref_problem = lambda *a: None", "scan"),
    "duplicate": ("libindex._dup_flags = lambda songs: set()", "scan"),
    "rename": (
        "libindex._carry = lambda rec, path: {**rec, 'verdict': 'invalid'}",
        "step-6-rename",
    ),
}


@pytest.mark.parametrize("name", MUTANTS)
def test_mutants_fail_suite(work, scale, name):
    code, case = MUTANTS[name]
    report = suite(mutant(code), work, scale)
    assert not report["ok"] and case in report["fault_failures"]


def request(op, root, **kw):
    p = subprocess.run(
        IMPL, input=json.dumps({"op": op, "root": str(root), **kw}), capture_output=True,
        text=True, check=False, encoding="utf-8",
    )  # fmt: skip
    return p.returncode, json.loads(p.stdout)


@pytest.fixture
def fault(work):
    root = work / "fault"
    libfault.generate(root, 1)
    yield root
    libfault.cleanup(root)


def test_audio_only_entries_and_readiness(work, tmp_path):
    lib = tmp_path / "lib"
    (lib / "a").mkdir(parents=True)
    for n in ("a/one.mp3", "a/two.FLAC", "a/three.wav", "a/note.dat"):
        (lib / n).write_bytes(b"x")
    code, out = request("scan", lib)
    assert code == 0 and out["entries"] == []
    assert out["audio_only"] == [
        {"path": f"a/{n}", "readiness": "not-prepared"}
        for n in ("one.mp3", "three.wav", "two.FLAC")
    ]


def test_incremental_rescan_counts_and_reuse(work, fault):
    root = fault / "library"
    _, first = request("scan", root)
    assert first["changes"]["added"] == len(first["entries"])
    _, again = request("rescan", root)
    assert again["changes"] == {**again["changes"], "unchanged": len(first["entries"]), "added": 0}
    steps = libfault.mutations()
    for i, expect in enumerate(
        ("added", "added", "modified", "modified", "modified", "renamed", "removed", "removed")
    ):
        libfault.apply_step(fault, steps[i])
        _, out = request("rescan", root)
        assert out["changes"][expect] >= 1, (steps[i], out["changes"])


def test_deleted_index_and_full_scan_equal_rescan(work, fault):
    root = fault / "library"
    _, a = request("scan", root)
    _, b = request("rescan", root)
    assert a["entries"] == b["entries"]


@pytest.mark.parametrize(
    "garbage",
    [
        "not json",
        "[]",
        '{"format": "x"}',
        "",
        "\ud800".encode("utf-8", "surrogatepass").decode("latin-1"),
    ],
)
def test_corrupt_index_gives_reason_not_crash(work, tmp_path, garbage):
    lib = tmp_path / "lib"
    lib.mkdir()
    request("scan", lib)
    (idx,) = (work / "libindex").glob("*.json")
    idx.write_text(garbage)
    code, out = request("rescan", lib)
    assert code == 0 and out["index"] == {"status": "rebuilt", "reason": "LIB-INDEX-CORRUPT"}
    assert json.loads(idx.read_text())["format"] == libindex.FORMAT


def test_structurally_invalid_index_is_corrupt(work, fault):
    root = fault / "library"
    request("scan", root)
    (idx,) = (work / "libindex").glob("*.json")
    data = json.loads(idx.read_text())
    next(iter(data["songs"].values()))["verdict"] = "maybe"
    idx.write_text(json.dumps(data))
    _, out = request("rescan", root)
    assert out["index"]["reason"] == "LIB-INDEX-CORRUPT"


def test_unreadable_index_and_missing_root(work, tmp_path):
    lib = tmp_path / "lib"
    lib.mkdir()
    request("scan", lib)
    (idx,) = (work / "libindex").glob("*.json")
    idx.unlink()
    idx.mkdir()  # reading a directory fails with an OS error
    _, out = request("rescan", lib)
    assert out["index"]["reason"] == "LIB-INDEX-UNREADABLE"
    assert {"path": ".", "code": "LIB-INDEX-WRITE-FAILED"} in out["errors"]
    code, out = request("scan", tmp_path / "absent")
    assert code == 0 and out["errors"] == [{"path": ".", "code": "LIB-ROOT-MISSING"}]


def test_killed_commit_keeps_old_state(work, fault, monkeypatch):
    root = fault / "library"
    libindex.scan(root, False)
    (idx,) = (work / "libindex").glob("*.json")
    before = idx.read_bytes()
    libfault.apply_step(fault, libfault.mutations()[6])  # remove Duplicate-B

    def killed(src, dst):
        raise KeyboardInterrupt  # process killed after the temporary file was written

    with monkeypatch.context() as m:
        m.setattr(os, "replace", killed)
        with pytest.raises(KeyboardInterrupt):
            libindex.scan(root, True)
    assert idx.read_bytes() == before
    assert idx.with_name(idx.name + ".tmp").exists()
    out = libindex.scan(root, True)  # stale temporary file is overwritten
    assert out["index"]["reason"] is None and out["changes"]["removed"] == 1


def test_hard_kill_during_write_keeps_old_state(work, tmp_path):
    lib = tmp_path / "lib"
    lib.mkdir()
    request("scan", lib)
    (idx,) = (work / "libindex").glob("*.json")
    before = idx.read_bytes()
    code = (
        "import os, signal\nfrom usn import libindex\n"
        "os.replace = lambda a, b: os.kill(os.getpid(), signal.SIGKILL)\n"
        f"libindex.scan({str(lib)!r}, False)"
    )
    (lib / "new").mkdir()
    (lib / "new" / "x.mp3").write_bytes(b"x")
    p = subprocess.run([sys.executable, "-c", code], check=False)
    assert p.returncode == -9 and idx.read_bytes() == before
    _, out = request("rescan", lib)
    assert out["index"]["reason"] is None and len(out["audio_only"]) == 1


def test_symlink_loops_and_unreadable_files_report_codes(fault, work):
    _, out = request("scan", fault / "library")
    rows = {r["path"]: r for r in out["entries"]}
    assert rows["symlink-loop-txt"]["reasons"] == ["LIB-SYMLINK-LOOP"]
    assert rows["symlink-loop-dir"]["reasons"] == ["LIB-SYMLINK-LOOP-SKIPPED"]
    assert rows["unreadable-txt"]["reasons"] == ["LIB-FILE-UNREADABLE"]
    assert rows["unreadable-audio"]["verdict"] == "invalid"


def test_unreadable_directory_and_bad_requests(work, tmp_path):
    lib = tmp_path / "lib"
    (lib / "locked").mkdir(parents=True)
    (lib / "locked").chmod(0)
    try:
        _, out = request("scan", lib)
        assert {"path": "locked", "code": "LIB-DIR-UNREADABLE"} in out[
            "errors"
        ] or os.geteuid() == 0
    finally:
        (lib / "locked").chmod(0o700)
    p = subprocess.run(IMPL, input="{", capture_output=True, text=True, check=False)
    assert p.returncode == 2 and "LIB-REQUEST-INVALID" in p.stdout


def test_search_keeps_a_title_prefix_beside_a_prolific_artist(work, tmp_path):
    root = tmp_path / "fjord"
    names = [("Fjord", f"Lantern {i:02d}") for i in range(12)] + [("Willow", "Fjordland")]
    for i, (artist, title) in enumerate(names):
        d = root / f"S{i:02d}"
        d.mkdir(parents=True)
        e = {"id": d.name, "artist": artist, "title": title, "genre": "Pop"}
        (d / "song.txt").write_bytes(libscale._txt({**e, "language": "English", "year": 2000}, 7))
        (d / "song.wav").write_bytes(b"RIFF")
    _, out = request("search", root, query="Fjord")
    assert "S12" in out["ids"][:10], out


def test_search_ranks_exact_before_fuzzy(work, scale):
    root = scale[0]
    request("scan", root)
    q = next(x for x in scale[1]["queries"] if x["class"] == "exact-title")
    _, out = request("search", root, query=q["query"])
    assert out["ids"][0] in q["oracle"]
