# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song preparation in the product (ADR-0032, DR-IF03): a plain audio file without a `.txt` is
prepared by the usn-prep worker that build.sh installs, then sung and scored; the result survives a
restart. Several songs queue behind each other and are prepared while the player uses the game; a
restart (quit or kill) resumes the queue (RDY-24); cancel leaves nothing behind; the list says when
the separation model is missing. Synthetic audio only; no model is installed, so the worker takes
its fallback separation (no quality claim).
"""

import json
import subprocess
import time
import wave
from pathlib import Path

import numpy as np
import pytest

from usn import eventlog

from test_headless import PROJECT, godot, send, start
from test_songlist import open_songs, prepare_focused, quit_clean, wait_ready, wait_screen

PROBE = PROJECT.parent / "tests" / "prepare_probe.gd"
RATE = 44100
# (start s, end s, MIDI pitch): two phrases of a plain tune.
TUNE = [(1.0, 1.6, 60), (1.7, 2.3, 62), (2.4, 3.2, 64), (4.0, 4.6, 65), (4.7, 5.3, 67), (5.4, 6.4, 64)]


@pytest.fixture(autouse=True)
def hermetic(monkeypatch):
    # the worker installed by build.sh, with the fallback separation (no model directory)
    monkeypatch.delenv("USN_PREP_CMD", raising=False)
    monkeypatch.delenv("USN_MODEL_DIR", raising=False)
    assert (PROJECT / "bin" / "usn-prep").is_file(), "build.sh installs the worker launcher"


def tune_wav(path, rate=RATE, octave=0):
    t = np.arange(int(7.5 * rate)) / rate
    x = np.zeros_like(t)
    for a, b, p in TUNE:
        f = 440.0 * 2 ** ((p - 69) / 12 + octave)
        m = (t >= a) & (t < b)
        x[m] = 0.3 * np.sin(2 * np.pi * f * t[m]) + 0.08 * np.sin(4 * np.pi * f * t[m])
    pcm = np.repeat(np.rint(x * 32767).astype("<i2"), 2)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def sung_take(tmp_path):
    """The microphone: the tune sung an octave higher, which scores alike. The song file itself
    would be speaker sound and score nothing (ADR-0044)."""
    path = tmp_path / "take.wav"
    tune_wav(path, octave=1)
    return path


def library(tmp_path):
    root = tmp_path / "songs"
    root.mkdir()
    tune_wav(root / "Testers - Plain Tune.wav")
    return root


def readiness(p):
    return send(p, cmd="state")["state"]["songs"]["readiness"]


def wait_verdict(p, timeout=240):
    deadline = time.time() + timeout
    seen = set()
    while (r := readiness(p))["state"] == "preparing":
        if r["preparation"]:
            seen.add(r["preparation"]["stage"])
        assert time.time() < deadline, f"preparation did not finish: {r}"
        time.sleep(0.2)
    return r, seen


def jobs(cfg):
    store = cfg / "prepared"
    return sorted(d.name for d in store.iterdir() if d.name.startswith(".job-")) if store.is_dir() else []


def test_plain_audio_is_prepared_sung_scored_and_kept(tmp_path):
    root = library(tmp_path)
    p, log = start(tmp_path, f"--usn-mic={sung_take(tmp_path)}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    s = wait_ready(p)
    assert s["rows"][0]["audio_only"] and s["rows"][0]["reason"] == "SONG_NOT_PREPARED"
    assert s["readiness"]["state"] == "not-prepared"
    prepare_focused(p)
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "songs" and st["songs"]["preparation"]["path"] == "Testers - Plain Tune.wav"
    assert send(p, cmd="select") == {"ok": False, "error": "song-preparing"}
    r, stages = wait_verdict(p)
    assert r["state"] == "playable-reduced" and r["flags"] == ["lyrics-free", "SCORING_CONTOUR"], r
    assert stages <= {"decode", "separate", "pitch", "lyrics", "assemble"} and stages, stages
    s = send(p, cmd="state")["state"]["songs"]
    assert s["rows"][0]["valid"] and s["rows"][0]["prepared"] and s["preparation"] is None
    # sing it: the tune itself is the microphone
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    st = wait_screen(p, "result")
    assert st["score"]["points"] > 0 and st["score"]["notes"] > 0, st["score"]
    # a song prepared from plain audio is scored by its contour, kept apart from note scores (ADR-0034)
    assert (st["score"]["mode"], st["score"]["rule"]) == ("contour", "1-contour"), st["score"]
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    states = [e["state"] for e in eventlog.read(log.read_text())[0] if e["kind"] == "readiness"]
    assert "songs.prepared" in states and "screen.result" in states
    assert jobs(tmp_path / "cfg") == []
    # a file in the library root has no folder of its own: nothing is written; a restart finds the song
    assert sorted(f.name for f in root.iterdir()) == ["Testers - Plain Tune.wav"]
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    s = wait_ready(p)
    assert s["readiness"]["state"] == "playable-reduced" and s["rows"][0]["valid"]
    quit_clean(p)



def test_damaged_store_is_reported_after_restart(tmp_path, monkeypatch):
    stub = tmp_path / "worker.sh"
    stub.write_text("""while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
mkdir -p "$out"
printf '#TITLE:t\\n#ARTIST:a\\n#AUDIO:x.wav\\n#BPM:300\\n#GAP:0\\n: 0 4 0 la \\nE\\n' > "$out/song.txt"
echo '{"schema":"usn.contour-ref/0","frames":[]}' > "$out/contour.json"
echo '{"pipeline":"usn-prep/8-contour","contour":{"file":"contour.json"},"duration_s":7.5,"note_coverage":[[0,4]],"flags":[]}' > "$out/prep.json"
echo '{"event":"done"}'
""")
    monkeypatch.setenv("USN_PREP_CMD", f"sh {stub}")
    root = library(tmp_path)
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    prepare_focused(p)
    assert wait_verdict(p)[0]["state"] == "playable-reduced"
    quit_clean(p)
    entry, = (tmp_path / "cfg" / "prepared").glob("*/prep.json")
    entry = entry.parent
    record = (entry / "prep.json").read_bytes()
    chart = (entry / "song.txt").read_bytes()
    for damage in ("record", "missing", "empty"):
        (entry / "prep.json").write_bytes(record)
        (entry / "song.txt").write_bytes(chart)
        if damage == "record":
            (entry / "prep.json").write_bytes(b"{")
        elif damage == "missing":
            (entry / "song.txt").unlink()
        else:
            (entry / "song.txt").write_bytes(b"")
        p, _ = start(tmp_path)
        assert send(p, cmd="folder", path=str(root))["ok"]
        open_songs(p)
        r = wait_ready(p)["readiness"]
        assert (r["state"], r["reason"], r["offers"]) == (
            "fallback-offered", "CACHE_CORRUPT", ["CLASSIC", "RETRY"]
        ), (damage, r)
        assert not wait_ready(p)["rows"][0]["valid"]
        if damage == "empty":
            prepare_focused(p)
            assert wait_verdict(p)[0]["state"] == "playable-reduced"
        quit_clean(p)

def test_the_prepared_txt_lands_in_the_song_folder_and_the_rescan_lists_the_song_once(tmp_path):
    """PFS-45: a bare file in its own folder becomes a classic song other UltraStar games read."""
    root = tmp_path / "songs"
    (root / "plain").mkdir(parents=True)
    audio = root / "plain" / "Testers - Plain Tune.wav"
    tune_wav(audio, 48_000)  # not the rate of the job WAV
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    prepare_focused(p)
    r, _stages = wait_verdict(p)
    assert r["state"] in ("playable-reduced", "classic-valid"), r
    written = root / "plain" / "Testers - Plain Tune.txt"
    text = written.read_text(encoding="utf-8")
    head = text.splitlines()[:3]
    assert head[0] == "#VERSION:1.1.0" and "#PROVIDEDBY:UltraStar nova" in text
    assert "#USNOVA-GENERATED:usn-prep/" in text and "#AUDIO:Testers - Plain Tune.wav" in text
    stems = ["Testers - Plain Tune [INSTR].flac", "Testers - Plain Tune [VOC].flac"]
    assert sorted(f.name for f in (root / "plain").iterdir()) == sorted([audio.name, written.name, *stems])
    assert f"#INSTRUMENTAL:{stems[0]}" in text and f"#VOCALS:{stems[1]}" in text
    for name in stems:  # PFS-43: stereo FLAC at the source rate
        head = (root / "plain" / name).read_bytes()[:26]
        assert head[:4] == b"fLaC" and head[4] & 0x7F == 0  # first metadata block: STREAMINFO
        packed = int.from_bytes(head[18:21], "big")
        assert (packed >> 4, ((packed >> 1) & 7) + 1) == (48_000, 2), name
    assert send(p, cmd="rescan")["ok"]
    deadline = time.time() + 30
    while not (s := send(p, cmd="state")["state"]["songs"]) or s["rescanning"] or s["rows"][0]["audio_only"]:
        assert time.time() < deadline, s
        time.sleep(0.1)
    assert [(row["path"], row["audio_only"], row["valid"]) for row in s["rows"]] == [("plain", False, True)]
    quit_clean(p)
    # a restart: one entry, the same song, nothing written twice
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    s = wait_ready(p)
    assert [(row["path"], row["valid"]) for row in s["rows"]] == [("plain", True)]
    quit_clean(p)
    assert written.read_text(encoding="utf-8") == text
    # the product decoder reads a kept stem: as a song of its own it is prepared again
    again = tmp_path / "stem-songs"
    again.mkdir()
    (again / "Testers - Stem Tune.flac").write_bytes((root / "plain" / stems[1]).read_bytes())
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(again))["ok"]
    open_songs(p)
    wait_ready(p)
    prepare_focused(p)
    r, _stages = wait_verdict(p)
    assert r["state"] == "playable-reduced", r
    quit_clean(p)


def chart_tune(path, octave=0):
    """A 27 s tune of 24 notes; (note starts, pitches) are those the chart beside it names."""
    starts = [1.0 + 1.0 * i + (1.0 if i >= 12 else 0.0) for i in range(24)]
    pitches = [60 + int(v) for v in np.random.default_rng(7).integers(-7, 8, 24)]  # no repeating phrase
    t = np.arange(int(27 * RATE)) / RATE
    x = np.zeros_like(t)
    for a, p in zip(starts, pitches, strict=True):
        f = 440.0 * 2 ** ((p - 69) / 12 + octave)
        m = (t >= a) & (t < a + 0.8)
        x[m] = 0.3 * np.sin(2 * np.pi * f * t[m]) + 0.08 * np.sin(4 * np.pi * f * t[m])
    pcm = np.repeat(np.rint(x * 32767).astype("<i2"), 2)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return starts, pitches


def test_a_chart_beside_a_plain_file_is_fitted_listed_by_its_label_and_scored_by_its_notes(tmp_path):
    """#826: the player's own chart, made on another file (it names an mp3 that is not here, its
    times are 0.8 s early), is checked against the file's audio when the file is prepared: it
    fits, so it is the song: playable, no reduced mode, scored by its notes."""
    folder = tmp_path / "songs" / "Testers - Chart Tune"
    folder.mkdir(parents=True)
    audio = folder / "Testers - Chart Tune.wav"
    starts, pitches = chart_tune(audio)
    # 300 BPM: one beat is 50 ms; #GAP 200 puts the first note at 1.0 - 0.8 s
    body = [f": {round((a - 0.8 - 0.2) / 0.05)} 16 {p - 60} la{i} " for i, (a, p) in enumerate(zip(starts, pitches, strict=True))]
    chart = "\n".join(["#VERSION:1.0.0", "#TITLE:Chart Tune", "#ARTIST:Testers", "#MP3:Original Release.mp3",
                       "#BPM:300", "#GAP:200", "#PROVIDEDBY:https://usdb.animux.de/", *body, "E", ""])
    (folder / "Testers - Chart Tune.txt").write_text(chart, encoding="utf-8")
    take = tmp_path / "take.wav"
    chart_tune(take, octave=1)
    p, _log = start(tmp_path, f"--usn-mic={take}")
    assert send(p, cmd="folder", path=str(tmp_path / "songs"))["ok"]
    open_songs(p)
    s = wait_ready(p)
    # the plain file is the song; the folder is not a song with a missing audio file
    assert [(r["path"], r["audio_only"], r["hand_made"]) for r in s["rows"]] == [
        ("Testers - Chart Tune/Testers - Chart Tune.wav", True, False)
    ]
    assert send(p, cmd="select")["ok"]
    assert send(p, cmd="navigate", dir="down")["ok"] and send(p, cmd="select")["ok"]  # the choice (#828): "prepare"
    r, _stages = wait_verdict(p)
    assert (r["state"], r["flags"]) == ("playable", []), r
    row = send(p, cmd="state")["state"]["songs"]["rows"][0]
    assert (row["hand_made"], row["contour"], row["prepared"]) == (True, False, True), row
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    st = wait_screen(p, "result")
    assert st["score"]["points"] > 0, st["score"]
    assert (st["score"]["mode"], st["score"]["rule"]) == ("notes", "1"), st["score"]
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    entry, = (tmp_path / "cfg" / "prepared").glob("*/prep.json")
    rec = json.loads(entry.read_text())
    assert rec["chart"]["file"] == "Testers - Chart Tune.txt" and "contour" not in rec
    stored = (entry.parent / "song.txt").read_text(encoding="utf-8")
    assert "#PROVIDEDBY:https://usdb.animux.de/" in stored and "#AUDIO:Testers - Chart Tune.wav" in stored
    gap = float(next(x for x in stored.splitlines() if x.startswith("#GAP:")).split(":")[1])
    assert abs(gap - 1000) <= 80, gap  # 200 ms in the chart + 800 ms of offset found (a sine through the separator starts late)
    # the folder keeps the player's chart and gets nothing of ours
    assert sorted(f.name for f in folder.iterdir()) == ["Testers - Chart Tune.txt", audio.name]
    assert (folder / "Testers - Chart Tune.txt").read_text(encoding="utf-8") == chart
    assert jobs(tmp_path / "cfg") == []


def test_cancel_ends_the_preparation_and_leaves_nothing(tmp_path):
    root = library(tmp_path)
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    prepare_focused(p)
    assert readiness(p)["state"] == "preparing"
    assert send(p, cmd="cancel")["ok"]
    r = readiness(p)
    assert r["state"] == "not-prepared" and r["preparation"] is None
    assert send(p, cmd="cancel") == {"ok": False, "error": "nothing-to-cancel"}
    deadline = time.time() + 15
    while jobs(tmp_path / "cfg"):
        assert time.time() < deadline, "job directory left behind"
        time.sleep(0.1)
    assert queue_file(tmp_path) == []
    assert not any(d.is_dir() for d in (tmp_path / "cfg" / "prepared").iterdir())
    quit_clean(p)


def queue_file(tmp_path):
    """(file name, state, reason) rows of the persisted queue."""
    q = json.loads((tmp_path / "cfg" / "prepared" / "queue.json").read_text())
    return [(Path(s["audio"]).name, s["state"], s["reason"]) for s in q["songs"]]


def gated_worker(tmp_path, monkeypatch):
    """The installed worker behind a gate: it waits while the returned file exists."""
    hold = tmp_path / "hold"
    hold.touch()
    script = tmp_path / "gate.sh"
    script.write_text(
        f"while [ -e '{hold}' ]; do sleep 0.05; done\nexec '{PROJECT / 'bin' / 'usn-prep'}' \"$@\"\n"
    )
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    return hold


def test_quit_while_the_worker_is_still_cleaning_up_exits_cleanly(tmp_path, monkeypatch):
    """Quitting ends the worker thread of a running job (it removes its job directory) before the
    extension is unloaded: a thread still running unloaded code killed the product with SIGSEGV."""
    script = tmp_path / "bulky.sh"
    # the job directory (beside --wav) holds many files: removing it takes the thread a while
    script.write_text(
        'while [ "$1" != "--wav" ]; do shift; done\n'
        'd=$(dirname "$2")/junk; mkdir "$d"; i=0\n'
        'while [ $i -lt 20000 ]; do : > "$d/$i"; i=$((i+1)); done\n'
        "sleep 600\n"
    )
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    root = three_songs(tmp_path)
    p, log = start(tmp_path)
    queue_all(p, root)
    assert send(p, cmd="abort")["ok"]
    time.sleep(3)  # the worker has filled its directory
    quit_clean(p)


SONGS = ["Testers - One.wav", "Testers - Three.wav", "Testers - Two.wav"]  # list order


def three_songs(tmp_path):
    root = tmp_path / "songs"
    root.mkdir()
    for name in SONGS:
        tune_wav(root / name)
    return root


def songs_state(p):
    return send(p, cmd="state")["state"]["songs"]


def queue_all(p, root):
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    for i in range(len(SONGS)):
        if i:
            assert send(p, cmd="navigate", dir="down")["ok"]
        prepare_focused(p)
    assert send(p, cmd="select") == {"ok": False, "error": "song-preparing"}


@pytest.mark.parametrize("end", ["quit", "kill"])
def test_queued_songs_run_in_the_background_and_resume_after_a_restart(tmp_path, monkeypatch, end):
    hold = gated_worker(tmp_path, monkeypatch)
    root = three_songs(tmp_path)
    p, log = start(tmp_path)
    queue_all(p, root)
    s = songs_state(p)
    assert [(r["reason"], r["queued"]) for r in s["rows"]] == [
        ("SONG_PREPARING", None), ("SONG_QUEUED", 1), ("SONG_QUEUED", 2)]
    assert s["preparation"]["waiting"] == 2
    assert s["separation_model_missing"] is True
    # leaving the list leaves the queue running
    assert send(p, cmd="abort")["ok"]
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    assert queue_file(tmp_path) == [
        (SONGS[0], "preparing", None), (SONGS[1], "queued", None), (SONGS[2], "queued", None)]
    if end == "quit":
        quit_clean(p)
    else:
        p.kill()
        p.wait(timeout=10)

    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    s = songs_state(p)
    assert (s["readiness"]["state"], s["readiness"]["reason"]) == ("preparing", "INTERRUPTED")
    assert s["preparation"]["waiting"] == 2
    assert queue_file(tmp_path)[0] == (SONGS[0], "preparing", "INTERRUPTED")
    # the player goes elsewhere; the queue is worked there
    assert send(p, cmd="abort")["ok"]
    hold.unlink()
    deadline = time.time() + 600
    while queue_file(tmp_path):
        assert time.time() < deadline, queue_file(tmp_path)
        assert send(p, cmd="state")["state"]["screen"] == "menu"
        time.sleep(0.2)
    open_songs(p)
    wait_ready(p)
    s = songs_state(p)
    assert all(r["valid"] and r["prepared"] and r["simple_separation"] for r in s["rows"]), s["rows"]
    # #611: no recognition model: every row says so instead of silently singing `la`
    assert s["recognition_model_missing"] and all(r["wordless"] for r in s["rows"]), s["rows"]
    quit_clean(p)
    states = [e["state"] for e in eventlog.read(log.read_text())[0] if e["kind"] == "readiness"]
    assert states.count("songs.prepared") == 3
    assert jobs(tmp_path / "cfg") == []


def test_an_installed_model_is_not_reported_missing(tmp_path):
    root = library(tmp_path)
    model = tmp_path / "cfg" / "models" / "spleeter-2stems-onnx" / "spleeter-2stems.onnx"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"present; the worker, not the list, checks its hash")
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert songs_state(p)["separation_model_missing"] is False
    quit_clean(p)


@pytest.mark.parametrize("locale", ["en", "de"])
def test_controller_only(tmp_path, locale):
    root = library(tmp_path)
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp_path / 'events.jsonl'}",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-lib={root}", f"--usn-locale={locale}",
         f"--usn-mic={sung_take(tmp_path)}"],
        capture_output=True, text=True, timeout=400, check=False,
    )  # fmt: skip
    line = next((x for x in r.stdout.splitlines() if x.startswith("PREP ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    out = json.loads(line[5:])
    assert (out["before"], out["offer"], out["after"], out["flags"]) == (
        "not-prepared", True, "playable-reduced", ["lyrics-free", "SCORING_CONTOUR"]), out
    assert out["playing"] and out["screen"] == "result" and out["score"]["points"] > 0, out
    # the song list and the result screen tell the player about the reduced mode (ADR-0034)
    assert ("Tonverlauf" if locale == "de" else "contour") in out["row"], out["row"]
    assert out["score"]["mode"] == "contour" and out["card"]["contour_label"], out
    card = out["card"]
    assert card["mode_inside"] and card["mode_below_tiles"] and card["singer_below_mode"], out
    # the label band takes 40 px of the card and the artist line (#824: "Testers" from the file name) ~1 px
    # more; the compact tiles stay legible
    assert card["tile_height"] >= 105, out
    assert card["mode_font"] >= 16 and card["note_font"] >= 16 and card["note"], out  # real containers, readable
    assert set(out["stages"]) <= {"decode", "separate", "pitch", "lyrics", "assemble"}, out


QUEUE_PROBE = PROJECT.parent / "tests" / "queue_probe.gd"


def queue_library(tmp_path):
    root = tmp_path / "songs"
    root.mkdir()
    # longer than 60 characters, sorted first: the file name the notice shows
    names = ["Aurora Test Choir - A Rather Long Synthetic Song Title For The List And Then Some More Words"]
    names += [f"Synthetic Singers - Song {i:02}" for i in range(1, 13)]
    for name in names:
        tune_wav(root / f"{name}.wav")
    return root


@pytest.mark.parametrize("locale", ["en", "de"])
@pytest.mark.parametrize("resolution", ["1280x720", "1440x900", "1920x1080"])
def test_queue_with_the_controller_and_a_full_page_fits(tmp_path, monkeypatch, locale, resolution):
    # a worker that stays in the separation stage
    stub = tmp_path / "stub.sh"
    stub.write_text("""echo '{"event":"progress","stage":"separate","progress":0.4}'\nexec sleep 300\n""")
    monkeypatch.setenv("USN_PREP_CMD", f"sh {stub}")
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(QUEUE_PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp_path / 'events.jsonl'}",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-lib={queue_library(tmp_path)}",
         f"--usn-locale={locale}", f"--usn-res={resolution}"],
        capture_output=True, text=True, timeout=200, check=False,
    )  # fmt: skip
    line = next((x for x in r.stdout.splitlines() if x.startswith("QUEUE ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    out = json.loads(line[6:])
    assert (out["before"], out["after"], out["waiting"]) == ("queued", "not-prepared", 1), out
    assert out["running"], out
    w, h = map(int, resolution.split("x"))
    assert out["queued"]["view"] == [1920, 1920 * h // w], out["queued"]  # the design space of that window
    for name in ("queued", "offer", "keyboard", "search", "preparing"):
        lay = out[name]
        assert lay["overlaps"] == [], (name, lay)
        assert lay["top"] >= 0 and lay["right"] <= lay["view"][0] and lay["bottom"] <= lay["view"][1], (name, lay)
        assert lay["font"] >= 16 and lay["hidden_lines"] == 0, (name, lay)
    # progress and queue length, the action for the focused song; the missing model in the status line
    queued = out["queued"]
    assert queued["lines"] == 2 and "…" in queued["notice"] and "%" in queued["notice"], queued
    # on the song being prepared its chip shows the progress, the notice does not repeat it
    preparing = out["preparing"]
    assert preparing["lines"] == 2 and "%" not in preparing["notice"] and "2" in preparing["notice"], preparing
    missing = {"en": "Models missing", "de": "Modelle fehlen"}[locale]
    assert all(missing in out[n]["status"] for n in ("queued", "offer", "search")), out


@pytest.mark.parametrize("fault", ["duration", "stem", "missing", "truncated"])
def test_incomplete_worker_output_is_not_playable(tmp_path, monkeypatch, fault):
    """RDY-36: exercise incomplete worker output through the running product."""
    root = library(tmp_path)
    script = tmp_path / "incomplete.sh"
    record = {
        "pipeline": "usn-prep/8-contour",
        "contour": {"file": "contour.json"},
        "duration_s": 0.5 if fault == "duration" else 7.5,
        "note_coverage": [[0, 4], [100, 104]] if fault == "truncated" else [[0, 4]],
        "flags": [],
    }
    chart = "#TITLE:t\n#ARTIST:a\n#AUDIO:tune.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n"
    if fault == "stem":
        record["stems"] = {"instrumental": "broken.wav"}
        chart = chart.replace("#BPM:", "#INSTRUMENTAL:broken.wav\n#BPM:")
    setup = "" if fault == "missing" else f"cat > \"$out/song.txt\" <<'CHART'\n{chart}CHART\n"
    script.write_text(
        'while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done\n'
        'mkdir -p "$out"\n'
        + setup
        + "printf garbage > \"$out/broken.wav\"\n"
        + "echo '{\"schema\":\"usn.contour-ref/0\",\"frames\":[]}' > \"$out/contour.json\"\n"
        + f"cat > \"$out/prep.json\" <<'RECORD'\n{json.dumps(record)}\nRECORD\n"
        + "echo '{\"event\":\"done\"}'\n"
    )
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    p, _log = start(tmp_path)
    try:
        assert send(p, cmd="folder", path=str(root))["ok"]
        open_songs(p)
        wait_ready(p)
        prepare_focused(p)
        verdict, _ = wait_verdict(p)
        assert (verdict["state"], verdict["reason"], verdict["offers"]) == (
            "failed", "INCOMPLETE", ["CLASSIC", "RETRY"]
        )
        assert not list((tmp_path / "cfg" / "prepared").glob("*/prep.json"))
    finally:
        quit_clean(p)
