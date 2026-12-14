# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-03 through the product (DR-N25, DS-LIB-FAULT, VM-12, ML-C6): the initial state and every
mutation step of the fault-injection library must reach the oracle verdicts in the song list, both
on a rescan on request and across a restart with the persisted index. Persistence is counted (the
number of `.txt` files parsed), not timed. The tree is generated in the test's temporary directory;
no corpus, media or real lyrics. Oracle: tests/conformance/library/README.md (unchanged).
"""

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from usn import libfault

from test_headless import PROJECT, read_po, send, start
from test_songlist import open_songs, quit_clean, songs, wait_ready

SEED = 5


@pytest.fixture
def fault(tmp_path):
    out = tmp_path / "fault"
    libfault.write(out, SEED)
    try:
        yield out, json.loads((out / "oracle.json").read_text()), json.loads((out / "mutations.json").read_text())
    finally:
        libfault.cleanup(out)


def all_rows(p):
    s = songs(p)
    while s["first"]:
        assert send(p, cmd="page", dir="up")["ok"]
        s = songs(p)
    rows = list(s["rows"])
    while len(rows) < s["total"]:
        assert send(p, cmd="page", dir="down")["ok"]
        s = songs(p)
        rows += s["rows"][len(rows) - s["first"] :]
    assert len(rows) == s["total"]
    return rows


def assert_state(p, want, where):
    rows = all_rows(p)
    # the fault tree holds no plain audio outside song folders: such a row would conflict with the oracle
    assert [r["path"] for r in rows if r["audio_only"]] == [], where
    got = sorted((r["path"], "valid" if r["valid"] else "invalid", sorted(r["reasons"])) for r in rows)
    assert got == sorted((e["path"], e["verdict"], sorted(e["reasons"])) for e in want), where


def tree(root):
    """Every file, folder and link below `root` with what a write would change."""
    found = {}
    for dirpath, dirs, files in os.walk(root, followlinks=False):
        for name in ["", *dirs, *files]:
            p = Path(dirpath, name)
            m = p.lstat()
            found[str(p)] = (m.st_mode, m.st_size, m.st_mtime_ns, m.st_ctime_ns)
    return found


def readable_texts(oracle_entries):
    return sum(e["txt_expect"] is not None for e in oracle_entries)


def test_rescan_on_request_reaches_the_oracle_after_every_mutation_step(tmp_path, fault):
    out, oracle, script = fault
    lib = out / "library"
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(lib))["ok"]
    assert send(p, cmd="rescan") == {"ok": False, "error": "not-on-songs-screen"}
    open_songs(p)
    before = tree(lib)
    assert wait_ready(p)["parsed"] == readable_texts(oracle["entries"])
    assert_state(p, oracle["initial_state"], "initial")
    assert send(p, cmd="rescan")["ok"]
    assert wait_ready(p)["parsed"] == 0  # unchanged: nothing is parsed again
    assert_state(p, oracle["initial_state"], "unchanged")
    assert tree(lib) == before, "the product wrote into the song folder"
    for step, expect in zip(script["steps"], oracle["steps"], strict=True):
        libfault.apply_step(out, step)
        before = tree(lib)
        assert send(p, cmd="rescan")["ok"]
        s = wait_ready(p)
        assert s["parsed"] <= 1, step  # only the touched song text
        assert s["index_error"] is None
        assert_state(p, expect["state"], step)
        assert tree(lib) == before, step
    quit_clean(p)


def test_restart_shows_the_index_first_and_reaches_the_oracle(tmp_path, fault):
    out, oracle, script = fault
    lib = out / "library"
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(lib))["ok"]
    open_songs(p)
    wait_ready(p)
    quit_clean(p)
    index = [f for f in (tmp_path / "cfg" / "library-index").iterdir() if f.is_file()]  # `covers/` holds extracted pictures
    assert len(index) == 1 and not index[0].is_relative_to(lib)
    previous = oracle["initial_state"]
    for step, expect in zip([None, *script["steps"]], [{"state": previous}, *oracle["steps"]], strict=True):
        if step:
            libfault.apply_step(out, step)
        before = tree(lib)
        p, log = start(tmp_path, "--usn-scan-delay-ms=2000")
        open_songs(p)
        s = songs(p)
        while s["status"] == "scanning":  # reading the index takes a moment; the rescan has not begun
            s = songs(p)
        assert (s["status"], s["rescanning"], s["parsed"]) == ("ready", True, None), step
        assert_state(p, previous, ("cached", step))
        s = wait_ready(p)
        assert s["parsed"] == 0 if step is None else s["parsed"] <= 1, step
        assert_state(p, expect["state"], step)
        assert tree(lib) == before, step
        quit_clean(p)
        text = log.read_text()
        assert text.index('"songs.cached"') < text.rindex('"songs.ready"')
        log.unlink()
        previous = expect["state"]


def test_plain_audio_is_listed_as_not_prepared_and_undecodable_fails_to_prepare(tmp_path):
    root = tmp_path / "music"
    (root / "album").mkdir(parents=True)
    for name in ("album/Second.flac", "album/Third.wav", "First.mp3", "album/notes.pdf"):
        (root / name).write_bytes(b"synthetic")
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    s = wait_ready(p)
    assert [r["path"] for r in s["rows"]] == ["First.mp3", "album/Second.flac", "album/Third.wav"]
    assert all(r["audio_only"] and not r["valid"] and r["reason"] == "SONG_NOT_PREPARED" for r in s["rows"])
    r = s["readiness"]
    assert (r["state"], r["reason"], r["offers"]) == ("not-prepared", None, [])
    # choosing it prepares it (test_prepare.py); these files are not audio, so it fails
    assert send(p, cmd="select")["ok"]
    deadline = time.time() + 60
    while (r := songs(p)["readiness"])["state"] == "preparing":
        assert time.time() < deadline, r
        time.sleep(0.1)
    assert (r["state"], r["reason"]) == ("failed", "DECODE"), r
    st = send(p, cmd="state")["state"]
    assert (st["screen"], st["selected_song"]) == ("songs", None)
    assert send(p, cmd="search", query="seco")["ok"]
    assert [r["path"] for r in songs(p)["rows"]] == ["album/Second.flac"]
    quit_clean(p)
    for locale in ("de", "en"):
        texts = {e["id"]: e["text"] for e in read_po(PROJECT / "i18n" / f"{locale}.po")}
        assert texts["SONG_NOT_PREPARED"] and texts["SONGS_RESCANNING"]


@pytest.mark.parametrize("reason", ["MISSING_LYRICS", "LOW_CONFIDENCE", "INCOMPLETE", "missing-output"])
def test_worker_failure_reason_reaches_the_running_product(tmp_path, monkeypatch, reason):
    from test_prepare import tune_wav

    root = tmp_path / "music"
    root.mkdir()
    tune_wav(root / "Synthetic - Tune.wav")
    script = tmp_path / "worker.sh"
    if reason == "missing-output":
        script.write_text("echo '{\"event\":\"done\"}'\nexit 0\n")
        reason = "INCOMPLETE"
    else:
        script.write_text(f"echo '{{\"event\":\"failed\",\"reason\":\"{reason}\"}}'\nexit 1\n")
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    p, _ = start(tmp_path)
    try:
        assert send(p, cmd="folder", path=str(root))["ok"]
        open_songs(p)
        wait_ready(p)
        assert send(p, cmd="select")["ok"]
        deadline = time.time() + 60
        while (r := songs(p)["readiness"])["state"] == "preparing":
            assert time.time() < deadline, r
            time.sleep(0.1)
        assert (r["state"], r["reason"], r["offers"]) == (
            "failed", reason, ["CLASSIC", "RETRY"]
        )
    finally:
        quit_clean(p)


@pytest.mark.parametrize("locale", ["de", "en"])
@pytest.mark.parametrize("resolution", ["1280x720", "1440x900"])
def test_failure_reason_fits_in_the_real_song_list(tmp_path, monkeypatch, locale, resolution):
    from test_headless import godot
    from test_prepare import tune_wav

    root = tmp_path / "music"
    root.mkdir()
    tune_wav(root / "Synthetic - Test.wav")
    script = tmp_path / "worker.sh"
    script.write_text("echo '{\"event\":\"failed\",\"reason\":\"LOW_CONFIDENCE\"}'\nexit 1\n")
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    probe = PROJECT.parent / "tests" / "failure_probe.gd"
    p = subprocess.run(
        [godot(), "--headless", "--resolution", resolution, "--path", str(PROJECT),
         "--script", str(probe), "--", "--usn-audio=null", "--usn-skip-start",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-event-log={tmp_path / 'events'}",
         f"--usn-lib={root}", f"--usn-locale={locale}", f"--usn-res={resolution}"],
        capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip
    line = next((x for x in p.stdout.splitlines() if x.startswith("FAILURE ")), None)
    assert p.returncode == 0 and line and "ERROR" not in p.stderr, p.stdout + p.stderr
    result = json.loads(line[8:])
    catalogue = {e["id"]: e["text"] for e in read_po(PROJECT / "i18n" / f"{locale}.po")}
    assert result["state"]["reason"] == "LOW_CONFIDENCE"
    assert catalogue["LOW_CONFIDENCE"] in result["suffix"] and result["fits"]
    assert not result["overlaps"] and result["hidden_lines"] == 0
    assert result["notice_font"] >= 16
    assert result["notice_right"] <= result["view"][0] and result["notice_bottom"] <= result["view"][1]
