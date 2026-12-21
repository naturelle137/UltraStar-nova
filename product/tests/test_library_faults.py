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
import unicodedata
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
    # a chart beside the one plain file that is its audio is listed by that file (#826, PFS-55); the oracle
    # names the folder as a song with a missing audio file
    rows = [
        {"path": str(Path(r["path"]).parent), "valid": False, "reasons": ["LIB-AUDIO-MISSING"]} if r["audio_only"] else r
        for r in rows
    ]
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


# ---------- plain audio entries (WP-M4-11, ML-C6 L2:auto) ----------

AUDIO_SEED = 3


@pytest.fixture
def audio_fault(tmp_path):
    out = tmp_path / "audio-fault"
    libfault.write_audio(out, AUDIO_SEED)
    try:
        yield out, json.loads((out / "oracle.json").read_text()), json.loads((out / "mutations.json").read_text())
    finally:
        libfault.cleanup(out)


def nfc(path):
    return unicodedata.normalize("NFC", path)


def audio_state(p, states=None):
    """The library as the oracle states it: song folders and plain audio files (NFC paths); every
    audio row is listed once, is valid only once prepared and carries no library reason. `states` receives
    the readiness state of each audio row by path."""
    rows = all_rows(p)
    audio = [r for r in rows if r["audio_only"]]
    assert len({nfc(r["path"]) for r in audio}) == len(audio), "a file is listed twice"
    for r in audio:
        assert r["valid"] == (r["state"] in ("playable", "playable-reduced")) and r["reasons"] == [], r
        if states is not None:
            states[nfc(r["path"])] = r["state"]
    return {
        "songs": sorted(
            ({"path": r["path"], "verdict": "valid" if r["valid"] else "invalid", "reasons": sorted(r["reasons"])}
             for r in rows if not r["audio_only"]),
            key=lambda r: r["path"],
        ),
        "audio_only": sorted(nfc(r["path"]) for r in audio),
    }


def want_state(state):
    return {"songs": [{**s, "reasons": sorted(s["reasons"])} for s in state["songs"]], "audio_only": state["audio_only"]}


def test_audio_only_tree_reaches_the_oracle_on_scan_and_every_rescan_step(tmp_path, audio_fault):
    out, oracle, script = audio_fault
    lib = out / "library"
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(lib))["ok"]
    open_songs(p)
    before = tree(lib)
    wait_ready(p)
    states = {}
    assert audio_state(p, states) == want_state(oracle["initial_state"]), "initial"
    assert set(states.values()) == {"not-prepared"}
    assert send(p, cmd="rescan")["ok"]
    wait_ready(p)
    assert audio_state(p) == want_state(oracle["initial_state"]), "unchanged"
    assert tree(lib) == before, "the product wrote into the library"
    for step, expect in zip(script["steps"], oracle["steps"], strict=True):
        libfault.apply_step(out, step)
        before = tree(lib)
        assert send(p, cmd="rescan")["ok"]
        s = wait_ready(p)
        assert s["index_error"] is None
        assert audio_state(p) == want_state(expect["state"]), step
        assert tree(lib) == before, step
    quit_clean(p)


def test_audio_only_restart_shows_the_index_first_and_reaches_the_oracle(tmp_path, audio_fault):
    out, oracle, script = audio_fault
    lib = out / "library"
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(lib))["ok"]
    open_songs(p)
    wait_ready(p)
    quit_clean(p)
    previous = oracle["initial_state"]
    for step, expect in zip([None, *script["steps"]], [{"state": previous}, *oracle["steps"]], strict=True):
        if step:
            libfault.apply_step(out, step)
        p, log = start(tmp_path, "--usn-scan-delay-ms=2000")
        open_songs(p)
        s = songs(p)
        while s["status"] == "scanning":
            s = songs(p)
        assert (s["status"], s["rescanning"]) == ("ready", True), step
        assert audio_state(p) == want_state(previous), ("cached", step)
        wait_ready(p)
        assert audio_state(p) == want_state(expect["state"]), step
        quit_clean(p)
        log.unlink()
        previous = expect["state"]


def choose(p, path):
    """Choose the row `path` (search by its stem, move to the row, select)."""
    stem = Path(path).stem
    assert send(p, cmd="search", query=stem)["ok"]
    for _ in range(40):
        s = songs(p)
        if next((r["path"] for r in s["rows"] if r["focus"]), None) == path:
            break
        assert send(p, cmd="navigate", dir="down")["ok"]
    else:
        raise AssertionError(f"cannot reach {path}: {s['rows']}")
    assert send(p, cmd="select")["ok"]


def test_unpreparable_audio_fails_with_the_oracle_reason_and_the_list_stays_intact(tmp_path, audio_fault):
    out, oracle, _ = audio_fault
    lib = out / "library"
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(lib))["ok"]
    open_songs(p)
    wait_ready(p)
    cases = {path: want for e in oracle["entries"] for path, want in e["prepare"].items()}
    assert len(cases) >= 6
    for path, want in cases.items():
        choose(p, path)
        deadline = time.time() + 60
        while (r := songs(p)["readiness"])["state"] in ("preparing", "queued"):
            assert time.time() < deadline, r
            time.sleep(0.1)
        assert (r["state"], r["reason"]) == (want["state"], want["reason"]), path
        assert send(p, cmd="state")["state"]["screen"] == "songs"  # no crash, no start
        assert send(p, cmd="search", query="")["ok"]
    assert audio_state(p)["audio_only"] == oracle["initial_state"]["audio_only"]
    quit_clean(p)


def tone_file(path, hz):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
         f"sine=frequency={hz}:duration=0.5", str(path)],
        check=True,
    )  # fmt: skip


def test_prepared_state_follows_the_file_through_every_step_and_restart(tmp_path, monkeypatch, audio_fault):
    """A prepared entry keeps state and stored result while its bytes are unchanged (across rescans
    and restarts) and returns to `not-prepared` when the file changes; the worker runs once per
    preparation, never for a rescan (WP-M4-07 identity, WP-M4-11)."""
    from test_auto_library import runs, stub_worker, store_bytes
    from test_prepare import wait_verdict

    monkeypatch.delenv("USN_MODEL_DIR", raising=False)
    stub_worker(tmp_path, monkeypatch)
    out, oracle, script = audio_fault
    lib = out / "library"
    prepared = {"plain/First.mp3": 220, "plain/Second.WAV": 330, "plain/Third.flac": 440}
    for path, hz in prepared.items():
        tone_file(lib / path, hz)
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(lib))["ok"]
    open_songs(p)
    wait_ready(p)
    for path in prepared:
        choose(p, path)
        assert wait_verdict(p)[0]["state"] == "playable-reduced", path
        assert send(p, cmd="search", query="")["ok"]
    assert runs(tmp_path) == 3
    keep, changed = set(prepared), set()
    kept = store_bytes(tmp_path)
    assert len(kept) == 3

    def check(where, listed, restart=False):
        nonlocal p
        if restart:
            quit_clean(p)
            p, _ = start(tmp_path)
            open_songs(p)
            wait_ready(p)
        states = {}
        audio_state(p, states)
        assert set(states) == {nfc(x) for x in listed}, where
        for path in keep & set(states):
            assert states[path] == "playable-reduced", (where, path, states[path])
        for path, state in states.items():
            if path not in keep:
                assert state == "not-prepared", (where, path, state)
        assert runs(tmp_path) == 3, where  # nothing is prepared again by a scan
        assert {k: v for k, v in store_bytes(tmp_path).items() if k in kept} == kept, where

    check("initial", oracle["initial_state"]["audio_only"], restart=True)
    for step, expect in zip(script["steps"], oracle["steps"], strict=True):
        libfault.apply_step(out, step)
        assert send(p, cmd="rescan")["ok"]
        wait_ready(p)
        changed |= set(expect["changed"])
        # the result belongs to the file (path, size, change time): it stays through the stay outside
        # the library (step 10, 11), is lost when the bytes change and a renamed file is a new song
        keep = {k for k in keep - changed if os.path.lexists(lib / k)}
        check(step, expect["state"]["audio_only"], restart=step["step"] in (3, 5, 10, 11))
    quit_clean(p)


def tagged(path, title, artist, *flags):
    meta = [x for k, v in (("title", title), ("artist", artist)) if v is not None for x in ("-metadata", f"{k}={v}")]
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
         "sine=frequency=330:duration=0.3", *flags, *meta, str(path)],
        check=True,
    )  # fmt: skip


def test_tags_in_every_encoding_and_damaged_tags_list_each_file_once(tmp_path):
    """Title and artist come from the tags of an MP3 (ID3v2.3 UTF-16, ID3v2.4 UTF-8), FLAC (Vorbis
    comment) and M4A file, also non-Latin text; a damaged or empty tag, an invalid UTF-8
    comment and a tag cut off in the file leave the entry listed under its file name: no crash,
    no second row, no control character in the list."""
    root = tmp_path / "music"
    root.mkdir()
    good = {
        "v24.mp3": ("Café Ångström 歌", "Ünïcödé ☃", ("-id3v2_version", "4")),
        "v23.mp3": ("Café Ångström 歌", "Ünïcödé ☃", ("-id3v2_version", "3")),
        "vorbis.flac": ("Café Ångström 歌", "Ünïcödé ☃", ()),
        "atoms.m4a": ("Café Ångström 歌", "Ünïcödé ☃", ()),
        "latin1.mp3": ("Café", "Ångström", ("-id3v2_version", "3")),  # representable in ISO-8859-1
    }
    for name, (title, artist, flags) in good.items():
        tagged(root / name, title, artist, *flags)
    tagged(root / "info.wav", "Plain Title", "Plain Artist")  # RIFF INFO tags: not read (named by file)
    tagged(root / "long.flac", "L" * 500, "A")
    tagged(root / "blank.flac", "   ", "\t")
    tagged(root / "control.flac", "Tab\there\nline\x07bell", None)
    tagged(root / "bad-utf8.flac", "XXXXXXXX", "YYYYYYYY")
    data = (root / "bad-utf8.flac").read_bytes()
    assert b"XXXXXXXX" in data
    (root / "bad-utf8.flac").write_bytes(data.replace(b"XXXXXXXX", b"\xff\xfe\xc3\x28\xff\xfe\xc3\x28"))
    tagged(root / "cut.mp3", "Cut Title", "Cut Artist", "-id3v2_version", "3")
    full = (root / "cut.mp3").read_bytes()
    (root / "cut.mp3").write_bytes(full[:25])  # inside the tag
    (root / "junk.mp3").write_bytes(b"ID3\x04\x00\x00\xff\xff\xff\xff" + b"synthetic" * 20)
    p, _ = start(tmp_path)
    try:
        assert send(p, cmd="folder", path=str(root))["ok"]
        open_songs(p)
        wait_ready(p)
        rows = {r["path"]: r for r in all_rows(p)}
        assert sorted(rows) == sorted([*good, "info.wav", "long.flac", "blank.flac", "control.flac", "bad-utf8.flac", "cut.mp3", "junk.mp3"])
        for name, (title, artist, _) in good.items():
            assert (rows[name]["title"], rows[name]["artist"], rows[name]["tagged"]) == (title, artist, True), name
        assert (rows["long.flac"]["title"], rows["long.flac"]["tagged"]) == ("L" * 200, True)
        for name in ("info.wav", "blank.flac", "cut.mp3", "junk.mp3"):
            assert (rows[name]["title"], rows[name]["artist"], rows[name]["tagged"]) == (Path(name).stem, "", False), name
        for r in rows.values():
            assert r["audio_only"] and r["state"] == "not-prepared"
            assert not any(ord(c) < 32 or ord(c) == 0x7F for c in r["title"] + r["artist"]), r["path"]
            assert "\ufffd" not in r["title"] + r["artist"] or r["path"] == "bad-utf8.flac", r["path"]
        # the damaged comment is either read leniently or ignored: listed once, named by tag or file
        assert rows["control.flac"]["title"] == "Tab here line bell"  # one line, whatever the tag held
        assert rows["bad-utf8.flac"]["title"]
        assert send(p, cmd="rescan")["ok"]
        wait_ready(p)
        assert {r["path"]: (r["title"], r["artist"]) for r in all_rows(p)} == {k: (v["title"], v["artist"]) for k, v in rows.items()}
    finally:
        quit_clean(p)
