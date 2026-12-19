# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Headless product tests (WP-M1-52): start/quit, control interface, event log against the
conformance schema, no network socket, i18n catalogue check (DR-IF10, DR-IF15, DR-TV03).

Needs a Godot 4.7 binary (USN_GODOT or ~/.local/share/usn-godot/Godot_v*) and a built extension
(product/build.sh). Run: uv run --project tools --locked python -I -m pytest product/tests
"""

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from usn import eventlog, fixtures, i18ncheck, presentcontract

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "product" / "godot"


def godot() -> str:
    env = os.environ.get("USN_GODOT")
    if env:
        return env
    found = sorted((Path.home() / ".local/share/usn-godot").glob("Godot_v*_linux.x86_64"))
    if not found:
        pytest.fail("Godot not found: set USN_GODOT")
    return str(found[-1])


@pytest.fixture(scope="module", autouse=True)
def built():
    assert (PROJECT / "bin" / "libusn_gdext.so").exists(), "run product/build.sh first"
    assert (PROJECT / ".godot" / "extension_list.cfg").exists(), "run product/build.sh first"


def start(tmp_path, *extra, control=True, skip_start=True):
    log = tmp_path / "events.jsonl"
    args = [godot(), "--headless", "--path", str(PROJECT), "--"]
    # tests never touch the real user configuration
    args += ["--usn-audio=null", f"--usn-event-log={log}", f"--usn-config-dir={tmp_path / 'cfg'}"]
    if control:
        args.append("--usn-control")
    if skip_start:
        args.append("--usn-skip-start")  # the tests begin at the menu; test_start.py covers the start screen
    args += list(extra)
    p = subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    return p, log


def open_mic(tmp_path):
    """Store the mode Open Mic: a top-list score then asks for the name (UID-S5)."""
    (tmp_path / "cfg").mkdir(exist_ok=True)
    players = [{"name": "", "colour": "turquoise", "avatar": "comet"}]
    (tmp_path / "cfg" / "players.json").write_text(json.dumps({"version": 1, "mode": "open-mic", "players": players}))


def send(p, **cmd):
    p.stdin.write(json.dumps(cmd) + "\n")
    p.stdin.flush()
    while True:
        line = p.stdout.readline()
        assert line, "process ended before replying"
        if line.startswith("{"):
            return json.loads(line)


def inet_sockets(pid: int) -> list[str]:
    inodes = set()
    for fd in Path(f"/proc/{pid}/fd").iterdir():
        try:
            m = re.fullmatch(r"socket:\[(\d+)\]", os.readlink(fd))
        except OSError:
            continue
        if m:
            inodes.add(m.group(1))
    found = []
    for table in ("tcp", "tcp6", "udp", "udp6", "raw", "raw6"):
        for row in Path(f"/proc/net/{table}").read_text().splitlines()[1:]:
            if row.split()[9] in inodes:
                found.append(f"{table}:{row.split()[1]}")
    return found


def test_headless_start_and_quit_without_control(tmp_path):
    p, log = start(tmp_path, control=False)
    p.stdin.close()
    for _ in range(300):  # slow hosts: wait for the app to come up (log_start + first screen)
        if log.exists() and log.read_text().count("\n") >= 2:
            break
        time.sleep(0.1)
    time.sleep(0.5)
    assert p.poll() is None, "app must keep running until told to quit"
    p.terminate()
    p.wait(timeout=10)
    # headless exit through the scene's own quit path is covered by the control test below
    events, errors = eventlog.read(log.read_text())
    assert errors == [] and events[0]["kind"] == "log_start"


def test_missing_extension_prints_message_and_exits_nonzero(tmp_path):
    """#662: without the library the game says why and ends with a failure code; it does not hang."""
    proj = tmp_path / "proj"
    proj.mkdir()
    for name in ("project.godot", "boot.gd", "boot.tscn", "main.tscn", "main.gd"):
        shutil.copy(PROJECT / name, proj / name)
    shutil.copytree(PROJECT / "i18n", proj / "i18n")
    # no usn.gdextension, no bin/: the class UsnApp does not exist
    p = subprocess.run(
        [godot(), "--headless", "--path", str(proj), "--", "--usn-control", "--usn-skip-start"],
        input='{"cmd":"state"}\n{"cmd":"quit"}\n', capture_output=True, text=True, timeout=60,
    )
    assert p.returncode == 1, p.stderr
    assert "UltraStar nova:" in p.stderr and "libusn_gdext.so" in p.stderr, p.stderr


def test_scripted_user_flow_event_log_and_no_network(tmp_path):
    p, log = start(tmp_path)
    st = send(p, cmd="state")
    assert st["state"]["screen"] == "menu" and st["state"]["locale"] == "de"
    assert st["state"]["schema"] == "usn.state/0"
    assert send(p, cmd="folder", path="/songs")["ok"]
    assert send(p, cmd="setting", key="locale", value="en")["ok"]
    assert send(p, cmd="state")["state"]["locale"] == "en"
    assert send(p, cmd="setting", key="locale", value="xx") == {"ok": False, "error": "unsupported-locale"}
    assert send(p, cmd="nope") == {"ok": False, "error": "unknown-command"}
    assert send(p, cmd="start") == {"ok": False, "error": "not-on-play-screen"}
    assert send(p, cmd="select")["ok"]  # menu item "play"
    assert send(p, cmd="start")["ok"]
    time.sleep(0.6)
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "play" and st["playing"] and st["audio_backend"] == "null"
    assert st["clock_ms"] >= 300, st  # the Rust audio clock reaches the scene tree
    assert st["folder"] == "/songs"
    assert inet_sockets(p.pid) == [], "no network socket by default (DR-IF10)"
    assert send(p, cmd="abort")["ok"]
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    assert send(p, cmd="quit")["ok"]
    assert p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    kinds = [e["kind"] for e in events]
    assert kinds[0] == "log_start"
    for k in ("t_sel", "t_play", "readiness", "ui_presented"):
        assert k in kinds, (k, kinds)
    sel = next(e for e in events if e["kind"] == "t_sel")
    assert sel["song"] == "tone-440" and sel["rep"] == 1
    assert kinds.index("t_sel") < kinds.index("t_play")


def test_product_times_are_the_system_monotonic_clock(tmp_path):
    """External measurement tooling compares product times with its own (usn-productrun P-1)."""
    before = time.clock_gettime(time.CLOCK_MONOTONIC) * 1000
    p, log = start(tmp_path)
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    after = time.clock_gettime(time.CLOCK_MONOTONIC) * 1000
    events, errors = eventlog.read(log.read_text())
    assert errors == [] and all(before - 1 <= e["t_ms"] <= after + 1 for e in events)


def test_ui_input_path_switches_locale_through_settings(tmp_path):
    # the same commands the controller/keyboard produce: down, select (settings), select (open the
    # topic General), select (locale)
    p, _ = start(tmp_path)
    for c in ({"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, {"cmd": "select"}, {"cmd": "select"}):
        assert send(p, **c)["ok"]
    st = send(p, cmd="state")["state"]
    assert (st["screen"], st["locale"]) == ("settings", "en")
    send(p, cmd="quit")
    assert p.wait(timeout=10) == 0


# --- i18n (DR-IF15, DR-AP07/KPI-09 check) -------------------------------------------------


# readiness reasons of plain audio files (songlist.rs, prepare.rs), shown through tr(reason)
RUNTIME_REASONS = {"SONG_NOT_PREPARED", "SONG_PREPARING", "STAGE_CRASH", "INPUT_INVALID", "PREP_UNAVAILABLE",
                   "MISSING_LYRICS", "SONG_QUEUED", "TIMEOUT", "WORKER_OOM", "INTERRUPTED", "CACHE_CORRUPT", "DECODE",
                   "INCOMPLETE", "LOW_CONFIDENCE",
                   "SONG_EXPORT_NOT_PREPARED", "SONG_EXPORT_READ_ONLY", "SONG_EXPORT_SHARED", "SONG_EXPORT_EXISTS", "SONG_EXPORT_FAILED"}


def read_po(path: Path) -> list[dict]:
    entries, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("msgid ") and line != 'msgid ""':
            cur = json.loads(line[6:])
        elif line.startswith("msgstr ") and cur is not None:
            entries.append({"id": cur, "text": json.loads(line[7:])})
            cur = None
    return entries

def test_ui_shows_no_scoring_rules_id_or_version():
    """#586: the rules stay in the stored data; no UI script reads them to display them."""
    reads = re.compile(r"""["']rules?(_version)?["']""")
    offenders = [f.name for f in PROJECT.rglob("*.gd") if reads.search(f.read_text())]
    assert offenders == []


def test_catalogues_are_complete_and_scene_has_no_user_facing_literal():
    cats = {loc: read_po(PROJECT / "i18n" / f"{loc}.po") for loc in ("de", "en")}
    strings = []
    for f in sorted(PROJECT.rglob("*.gd")):
        src = f.read_text(encoding="utf-8")
        for lit in re.findall(r'(?<!get_environment\()"([A-Z][A-Z0-9_]+)"', src):  # environment names are no ids
            if f.name == "storage_panel.gd" and lit in {"MB", "GB", "TB"}:
                continue  # Standard byte-unit symbols, identical in both locales.
            strings.append({"kind": "user-facing", "id": lit, "where": f.name})
        for m in re.finditer(r'\b(?:text|tooltip_text|title|placeholder_text)\s*=\s*"([^"]*)"', src):
            strings.append({"kind": "user-facing", "literal": m.group(1), "where": f.name})
    # the song list shows reason codes of unusable songs as catalogue ids chosen at run time
    strings += [{"kind": "user-facing", "id": e["id"]} for e in cats["en"] if e["id"].startswith(("LIB-", "RC-")) or e["id"] in RUNTIME_REASONS]
    for f in sorted(PROJECT.rglob("*.tscn")):
        for m in re.finditer(r'^\s*(?:text|tooltip_text|title)\s*=\s*"([^"]*)"', f.read_text(), re.M):
            strings.append({"kind": "user-facing", "literal": m.group(1), "where": f.name})
    # ids referenced through constants resolve to catalogue ids; internal ids ("menu", ...) are lowercase
    findings = i18ncheck.check({"catalogues": cats, "strings": strings}, scope=("de", "en"))
    assert findings == []
    assert len(cats["de"]) == len(cats["en"]) > 5


def sync_song_files(tmp_path):
    """DS-FIX sync song: classic .txt (committed fixture) + generated click audio and markers."""
    fixtures.write_audio_set(tmp_path)
    shutil.copy(ROOT / "tests" / "fixtures" / "txt" / "sync-song" / "input.txt", tmp_path / "sync-song.txt")
    return tmp_path / "sync-song.txt", json.loads((tmp_path / "sync-song.markers.json").read_text())


def test_sync_song_plays_end_to_end_and_tl_k7_first_value(tmp_path):
    """WP-M1-54: song read through the song model, shown from the audio clock, presentation
    events and trace logged; TL-K7 first value from the trace (no threshold at L1)."""
    txt, markers = sync_song_files(tmp_path)
    trace = tmp_path / "trace.jsonl"
    p, log = start(tmp_path, f"--usn-song={txt}", f"--usn-present-trace={trace}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    deadline = time.time() + 60
    while send(p, cmd="state")["state"]["playing"]:
        assert time.time() < deadline, "song did not end"
        time.sleep(0.25)
    st = send(p, cmd="state")["state"]
    # the song ended: the result screen follows (no microphone: nothing sung, no points)
    assert st["screen"] == "result" and st["song"]["notes"] == 10 and st["song_error"] is None
    assert st["score"]["rule"] == "1" and st["score"]["points"] == 0
    assert st["clock_ms"] >= markers["markers"][-1]["time_s"] * 1000  # played to the end
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    kinds = [e["kind"] for e in events]
    assert kinds.count("note_shown") == 10 and kinds.count("line_shown") == 1
    assert kinds.index("t_sel") < kinds.index("t_play") and "xrun" not in kinds
    assert any(e["kind"] == "readiness" and e["state"] == "song.end" for e in events)
    assert all("Synthetic" not in line for line in log.read_text().splitlines()), "no titles in the log"
    text = trace.read_text()
    assert presentcontract.validate(text) == []
    head = json.loads(text.splitlines()[0])
    onsets = [head["song_origin_ms"] / 1000 + m["time_s"] for m in markers["markers"]]
    k7 = presentcontract.tl_k7(text, onsets, "F")
    assert k7["verdict"] != "invalid" and k7["matched"] == len(onsets) and not k7["missing"], k7
    print("TL-K7 first value:", {k: k7[k] for k in ("max_abs_offset_ms", "slope_ms_per_min", "accumulated_drift_ms", "jitter_ms", "verdict")})


def test_unloadable_song_is_refused_with_a_code(tmp_path):
    txt, _ = sync_song_files(tmp_path)
    (tmp_path / "sync-song.wav").unlink()
    p, _ = start(tmp_path, f"--usn-song={txt}")
    assert send(p, cmd="select")["ok"]
    assert send(p, cmd="start") == {"ok": False, "error": "audio-unreadable"}
    assert send(p, cmd="state")["state"]["song_error"] == "audio-unreadable"
    send(p, cmd="quit")
    assert p.wait(timeout=10) == 0


MIC_SONG = (
    "#VERSION:1.0.0\n#TITLE:Mic Song\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
    ": 0 8 0 la\n: 8 8 4 la\n: 16 8 7 la\n- 24\n: 32 8 -5 la\n: 40 8 2 la\nE\n"
)


def mic_run(tmp_path, tag, wav, name="pitch"):
    """Play the song with `wav` injected as the microphone (AT-02 injection, replay mode); return
    (pitch-frames document, event list, stderr)."""
    pitch_log = tmp_path / f"{name}.{tag}.json"
    (tmp_path / tag).mkdir()  # one event log per run
    trace = tmp_path / tag / "trace.jsonl"
    p, log = start(
        tmp_path / tag, f"--usn-song={tmp_path / 'mic-song.txt'}", f"--usn-mic={wav}", f"--usn-pitch-log={pitch_log}",
        f"--usn-present-trace={trace}",
    )
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    deadline = time.time() + 60
    while send(p, cmd="state")["state"]["playing"]:
        assert time.time() < deadline, "song did not end"
        time.sleep(0.25)
    st = send(p, cmd="state")["state"]
    assert st["mic"] is None  # stopped with the song
    assert st["screen"] == "result"
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    err = p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    return json.loads(pitch_log.read_text()), events, err, st["score"]


def test_injected_syn_performance_gives_live_pitch_frames_and_tl_k4s_first_value(tmp_path):
    """WP-M1-56: DS-SYN tone sequence as the microphone -> DR-IF07 frames in song time, logged,
    deterministic, onsets in the event log; TL-K4.S first value (WP-M1-42 metric) vs the truth."""
    from usn import frames as frames_mod
    from usn import metrics

    fixtures.write_audio_set(tmp_path)
    (tmp_path / "mic-song.txt").write_text(MIC_SONG)
    model = fixtures.load_model(tmp_path / "mic-song.txt")
    perfect = fixtures.write_synth(tmp_path, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)
    silent = fixtures.write_synth(tmp_path, "mic", model, "silence", None)
    doc, events, err, _ = mic_run(tmp_path, "a", perfect["wav"])
    again, _, _, _ = mic_run(tmp_path, "b", perfect["wav"])
    assert "ERROR" not in err
    # every newly shown voiced pitch is a pitch_update of the trace (KPI-01.FB)
    shown = (tmp_path / "a" / "trace.jsonl").read_text()
    assert presentcontract.validate(shown) == []
    assert sum(e["kind"] == "pitch_update" for e in presentcontract.parse(shown)[1]) > 5
    assert doc == again, "same input, same frames (DR-IF07 deterministic replay)"
    assert frames_mod.validate(doc) == [], "origin 0, no latency: a valid DR-IF07 stream"
    kinds = [e["kind"] for e in events]
    onsets = [e["pos_ms"] for e in events if e["kind"] == "onset_detected"]
    assert "xrun" not in kinds and onsets, kinds
    for start_ms in (0, 2000):  # the two voiced runs of the song (line 1 and line 2)
        assert any(abs(o - start_ms) <= 100 for o in onsets), (start_ms, onsets)
    print("onsets (song ms):", onsets)
    truth = json.loads((tmp_path / "mic.perfect.truth.json").read_text())
    grid = [f["t_s"] for f in doc["frames"]]

    def truth_frames(t):
        out = []
        for ts in grid:
            hit = [n for n in t["notes"] if n["sung"] and n["start_s"] <= ts < n["end_s"]]
            out.append({"t_s": ts, "f0_hz": hit[0]["f0_hz"] if hit else None})
        return {"frames": out}

    k4 = metrics.tl_k4s_perf(truth_frames(truth), doc["frames"])
    print("TL-K4.S first value (perfect):", k4)
    assert k4["rpa"] is not None and k4["rpa"] > 0.8 and k4["voicing_false_alarm"] < 0.2, k4
    quiet, _, _, _ = mic_run(tmp_path, "s", silent["wav"], name="silence")
    assert not any(f["voiced"] for f in quiet["frames"]), "silence is never voiced"


def test_playable_loop_end_to_end_orders_perfect_detuned_silence(tmp_path):
    """WP-M1-57 / DR-TV04 (ML-E5): headless start -> load the song -> inject a DS-SYN WAV as the
    microphone -> sing to the end -> result screen with the rules v0 score -> quit. Deterministic."""
    fixtures.write_audio_set(tmp_path)
    (tmp_path / "mic-song.txt").write_text(MIC_SONG)
    model = fixtures.load_model(tmp_path / "mic-song.txt")
    wavs = {
        "perfect": fixtures.write_synth(tmp_path, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0),
        "detuned": fixtures.write_synth(tmp_path, "mic", model, "detune", 50, timbre="pure", vibrato_cents=0.0),
        "silence": fixtures.write_synth(tmp_path, "mic", model, "silence", None),
    }
    scores = {}
    for name, w in wavs.items():
        _, _, err, scores[name] = mic_run(tmp_path, name, w["wav"], name=name)
        assert "ERROR" not in err
    again = mic_run(tmp_path, "again", wavs["perfect"]["wav"])[3]
    print("rules v0 scores:", scores)
    assert again == scores["perfect"], "same input, same score"
    assert all((s["rules"], s["rule"]) == ("usn.scoring-rules/1", "1") for s in scores.values())
    assert scores["perfect"]["points"] > scores["detuned"]["points"] > scores["silence"]["points"] == 0, scores


def test_result_screen_leads_back_to_the_menu(tmp_path):
    fixtures.write_audio_set(tmp_path)
    (tmp_path / "mic-song.txt").write_text(MIC_SONG)
    p, _ = start(tmp_path, f"--usn-song={tmp_path / 'mic-song.txt'}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    deadline = time.time() + 60
    while send(p, cmd="state")["state"]["screen"] != "result":
        assert time.time() < deadline, "song did not end"
        time.sleep(0.25)
    assert send(p, cmd="select")["ok"]  # focused item: back
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    send(p, cmd="quit")
    assert p.wait(timeout=10) == 0


def test_live_points_rise_while_singing_and_the_result_keeps_them(tmp_path):
    """#565: the score is shown live during the song (state `live_points`, none outside a song) and
    the result screen holds at least what was shown last."""
    fixtures.write_audio_set(tmp_path)
    (tmp_path / "mic-song.txt").write_text(MIC_SONG)
    model = fixtures.load_model(tmp_path / "mic-song.txt")
    wav = fixtures.write_synth(tmp_path, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)["wav"]
    p, _ = start(tmp_path, f"--usn-song={tmp_path / 'mic-song.txt'}", f"--usn-mic={wav}")
    assert send(p, cmd="state")["state"]["live_points"] is None
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    seen = []
    deadline = time.time() + 60
    while (st := send(p, cmd="state")["state"])["playing"]:
        assert time.time() < deadline, "song did not end"
        seen.append(st["live_points"])
        time.sleep(0.1)
    result = st["score"]["points"]
    assert st["live_points"] is None and result > 0, st
    shown = [v for v in seen if v is not None]
    assert shown == sorted(shown), f"live points never fall: {shown}"
    assert max(shown, default=0) > 0 and max(shown) <= result, (shown, result)
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0


def test_the_song_itself_in_the_microphone_scores_nothing(tmp_path):
    """#797, ADR-0044: the microphone holds nothing but the song with its original vocals."""
    from test_live_score import _bleed_song

    txt, wav = _bleed_song(tmp_path)
    p, _ = start(tmp_path, f"--usn-song={txt}", f"--usn-mic={wav}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    deadline = time.time() + 60
    while (st := send(p, cmd="state")["state"])["playing"]:
        assert time.time() < deadline, "song did not end"
        time.sleep(0.2)
    assert st["score"]["points"] == 0, st["score"]
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
