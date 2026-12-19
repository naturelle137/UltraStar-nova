# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-productrun analysis: known answers on synthetic captures, traces and logs (WP-M2-07).
The host part (null sinks, product process) needs PipeWire and is not run here."""

import json
import os
import shutil
import subprocess

import numpy as np
import pytest

from usn import fixtures, latency, productrun

RATE = 48000
OUT_T0, MIC_T0 = 5000.0, 5000.25  # clock time of sample 0 of the two recordings
SONG_ORIGIN = 5001.0
OUTPUT_DELAY = 0.040  # the audio reaches the monitor this much after the nominal song time


@pytest.fixture(scope="module")
def sync():
    song = fixtures.sync_song()
    buf, marks = fixtures.render_clicks(song)
    notes = [(m["time_s"], m["time_s"] + song.sec_per_beat) for m in marks]
    return np.asarray(buf), notes


def lines(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def trace_of(notes, pitch_s=()):
    """1 ms frame grid: every note is presented at its nominal time."""
    origin = SONG_ORIGIN * 1000
    ev = [
        {"kind": "note_start", "note": i, "song_ms": s * 1000, "t_ms": round(origin + s * 1000)}
        for i, (s, _) in enumerate(notes)
    ]
    ev += [{"kind": "pitch_update", "t_ms": round(t * 1000)} for t in pitch_s]
    ev.sort(key=lambda e: e["t_ms"])
    head = {
        "kind": "header", "version": 0, "clock": "monotonic_ms", "frame_period_ms": 1.0,
        "frame_origin_ms": 0.0, "song_origin_ms": origin, "notes": len(notes), "lines": 0,
    }  # fmt: skip
    return lines([head, *ev, {"kind": "end", "t_ms": ev[-1]["t_ms"]}])


def recording(signal, at_s, length_s):
    out = np.zeros(round(length_s * RATE))
    i = round(at_s * RATE)
    out[i : i + len(signal)] += signal[: len(out) - i]
    return out


def run(sync, out_signal, detect=lambda song_s: song_s + 0.025):
    ref, notes = sync
    length = len(ref) / RATE
    tones = productrun.tone_bursts(int(length - 0.5), productrun.SCORE_PERIOD_S)
    mic = recording(tones, SONG_ORIGIN - MIC_T0, length + 3)
    out = recording(out_signal, SONG_ORIGIN - OUT_T0 + OUTPUT_DELAY, length + 3)
    # song time (audio timeline) at which each tone entered the microphone, and its detection
    injected = [productrun.LEAD_S + k - OUTPUT_DELAY for k in range(int(length - 0.5))]
    rows = [
        {"t_ms": 0, "kind": "log_start", "schema": "usn.eventlog/0"},
        {"t_ms": 5000900, "kind": "t_sel", "song": "song-0123", "rep": 1},
        {"t_ms": 5001000, "kind": "t_play"},
        *(
            {"t_ms": 5001001, "kind": "onset_detected", "pos_ms": round(detect(s) * 1000)}
            for s in injected
        ),
        {"t_ms": round((SONG_ORIGIN + length) * 1000), "kind": "readiness", "state": "song.end"},
    ]
    return productrun.analyse_song(
        ref, notes, out, OUT_T0, mic, MIC_T0, lines(rows), trace_of(notes), None
    )


def test_clean_run_gives_every_quantity_and_zero_events(sync):
    res = run(sync, sync[0])
    assert res["song_id"] == "song-0123" and res["completed"]
    assert res["tl_k5"]["events"] == 0
    assert set(res["tl_k5"]["missing_sources"]) == {"capture_timestamps"}
    display, scoring = res["tl_k7"]["display"], res["tl_k7"]["scoring"]
    # display - audio: the picture is OUTPUT_DELAY ahead of the audio (negative); tolerance 1 ms
    assert display["offsets_ms"] == pytest.approx([-40.0] * 10, abs=1.0)
    assert display["accumulated_drift_ms"] == pytest.approx(0.0, abs=0.5)
    assert display["every_event_within_f_window"] is True and "verdict" not in display
    assert scoring["matched"] == scoring["injected_tones"] >= 5
    assert scoring["offsets_ms"] == pytest.approx([25.0] * scoring["matched"], abs=1.5)
    assert scoring["accumulated_drift_ms"] == pytest.approx(0.0, abs=1.0)
    assert "/" not in json.dumps(res["tl_k7"]["scoring"])


def test_shifted_marker_is_recovered(sync):
    ref, notes = sync
    shifted = ref.copy()
    i, n = round(notes[4][0] * RATE), 240
    click = shifted[i : i + n].copy()
    shifted[i : i + n] = shifted[i - n : i]
    shifted[i + 1440 : i + 1440 + n] = click  # 30 ms late
    display = run(sync, shifted)["tl_k7"]["display"]
    expected = [-40.0] * 10
    expected[4] = -70.0
    assert display["offsets_ms"] == pytest.approx(expected, abs=1.0)


def test_scoring_drift_is_recovered(sync):
    res = run(sync, sync[0], detect=lambda s: s * 1.004 + 0.025)  # 4 ms per second
    scoring = res["tl_k7"]["scoring"]
    assert scoring["slope_ms_per_min"] == pytest.approx(240.0, abs=15.0)


def test_delayed_tone_response_is_the_feedback_latency():
    tones = productrun.tone_bursts(5, productrun.FB_PERIOD_S)
    mic = recording(tones, 1.0, 10.0)
    gap = round((1.0 + productrun.LEAD_S + 0.08) * RATE)
    mic[gap : gap + 2400] = 0.0  # 50 ms lost inside the first tone: still one stimulus
    onsets = [MIC_T0 + 1.0 + productrun.LEAD_S + k * productrun.FB_PERIOD_S for k in range(5)]
    shown = [t + 0.083 + d for t in onsets for d in (0.0, 0.016, 0.032)]
    got_onsets, presented, hz = productrun.fb_session(
        trace_of([(0.0, 1.0)], sorted(shown)), mic, MIC_T0
    )
    assert got_onsets == pytest.approx(onsets, abs=0.001) and hz == 1000.0
    res = latency.fb_report([(got_onsets, presented)])
    assert res["matched"] == 5 and res["median_ms"] == pytest.approx(83.0, abs=1.5)


def test_markers_mixed_into_any_song_are_found():
    music = np.random.default_rng(3).uniform(-1, 1, 4 * RATE)
    times = [0.5, 0.52, 1.5, 3.0]  # the second is too close to the first for its own marker
    marked = productrun.add_markers(music, times)
    assert np.abs(marked).max() <= 1.0
    found = productrun.bursts(marked, RATE, productrun.MARKER_THRESHOLD)
    assert found == pytest.approx([0.5, 1.5, 3.0], abs=0.003)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no host ffmpeg")
def test_song_audio_in_a_corpus_format_is_decoded_to_the_run_rate(tmp_path):
    src = tmp_path / "-in 44k.flac"
    make = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:r=44100:d=1", "-ac", "2"]
    subprocess.run([*make, str(src)], check=True)
    music = productrun.song_music(src)
    assert abs(len(music) - productrun.RATE) <= 2 and 0.05 < np.abs(music).max() <= 1
    with pytest.raises(productrun.RunError, match="cannot be decoded") as e:
        productrun.song_music(tmp_path / "absent.mp3")
    assert str(tmp_path) not in str(e.value)


def test_recording_start_is_the_least_delayed_chunk():
    chunks = [(100.0 + n / RATE + d, n) for n, d in ((1024, 0.01), (2048, 0.001), (3072, 0.02))]
    assert productrun.capture_t0(chunks) == pytest.approx(100.001)
    with pytest.raises(productrun.RunError):
        productrun.capture_t0([])


def test_totals_and_missing_reasons(sync):
    songs = [run(sync, sync[0]), {"missing_reason": "no reply to start"}]
    k5 = productrun.tl_k5_total(songs)
    assert k5["events"] == 0 and k5["failed_passes"] == 1
    assert k5["verdict"] == "insufficient_exposure"
    assert productrun.tl_k7_total(songs, 1)["display_verdict"] == "insufficient"
    assert productrun.tl_k7_total(songs, 6)["display_verdict"] == "incomplete"
    assert productrun.tl_k7_total(songs[:1], 6)["display_verdict"] == "pass"
    missing = productrun.missing_quantities({"songs": songs})
    assert {"quantity": "songs[1]", "reason": "no reply to start"} in missing
    assert any(m["quantity"] == "songs[0].tl_k5.capture_timestamps" for m in missing)


def test_control_replies_are_found_in_a_shared_stdout():
    assert productrun.reply_in('{"ok":true}\n') == {"ok": True}
    assert productrun.reply_in('Godot Engine v4{"error":"x","ok":false}\n')["ok"] is False
    assert productrun.reply_in('{"ok":true,"state":{"screen":"menu"}}trailing')["ok"]
    for noise in ("Godot Engine v4.7\n", '{"ok":tr', '{"error":"only"}'):
        assert productrun.reply_in(noise) is None


def test_calibration_navigation_reaches_product_screen(tmp_path):
    if not (productrun.PROJECT / ".godot/extension_list.cfg").exists():
        pytest.skip("product not built; exercised by product tests after build")
    with productrun.Product(tmp_path / "run", "headless", "test", ["--usn-mic=device:test"]) as p:
        for cmd in productrun.TO_CALIBRATION:
            p.do(**cmd)
        assert p.state()["screen"] == "calibration"


def test_without_a_work_dir_nothing_is_written(monkeypatch, capsys):
    monkeypatch.delenv("USN_WORK_DIR", raising=False)
    assert productrun.main([]) == 2
    assert json.loads(capsys.readouterr().out)["var"] == "USN_WORK_DIR"


@pytest.mark.skipif(
    not shutil.which("busctl")
    or subprocess.run(
        ["busctl", "--system", "status", productrun.RTKIT], capture_output=True
    ).returncode,
    reason="needs rtkit",
)
def test_a_child_is_made_realtime_for_recording():
    child = subprocess.Popen(["sleep", "30"])
    try:
        assert productrun.make_realtime(child.pid)
        policy = os.sched_getscheduler(child.pid) & ~os.SCHED_RESET_ON_FORK
        assert policy in (os.SCHED_RR, os.SCHED_FIFO)
    finally:
        child.kill()
        child.wait()


def test_realtime_refusal_is_reported_not_raised():
    assert productrun.make_realtime(2**22 + 1) is False  # above pid_max: no such process


def test_injected_signal_outlasts_the_song(tmp_path):
    # the injector exiting inside the capture window drops a capture buffer (TL-K5 xrun, #647)
    tones = productrun.tone_bursts(19, productrun.SCORE_PERIOD_S)  # a 9.5 s song's tones
    padded = productrun.with_tail(tones)
    assert len(padded) / RATE == pytest.approx(len(tones) / RATE + productrun.INJECT_TAIL_S)
    assert not padded[len(tones) :].any() and (padded[: len(tones)] == tones).all()


def test_sweep_stale_sinks_unloads_only_dead_usn_pr_owners(monkeypatch):
    dead = subprocess.Popen(["true"])
    dead.wait()
    live = os.getpid()
    listing = "\n".join(
        [
            f"11\tmodule-null-sink\tsink_name=usn_pr_out_{dead.pid}_abc123 rate=48000",
            f"12\tmodule-null-sink\tsink_name=usn_pr_mic_{live}_abc123 rate=48000",
            "13\tmodule-null-sink\tsink_name=usn_at02_mic rate=48000",
            f"14\tmodule-null-sink\tsink_name=usn_pr_out_{dead.pid}_abc123x rate=48000",
            f"15\tmodule-loopback\tsink_name=usn_pr_out_{dead.pid}_abc123",
        ]
    )
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        out = listing if cmd[:3] == ["pactl", "list", "short"] else ""
        return subprocess.CompletedProcess(cmd, 0, out, "")

    monkeypatch.setattr(productrun.audio, "_need", lambda tool: None)
    monkeypatch.setattr(productrun.audio, "_run", fake_run)
    assert productrun.sweep_stale_sinks() == ["11"]
    assert [c for c in calls if c[1] == "unload-module"] == [["pactl", "unload-module", "11"]]


def stem(path, left, right, rate=RATE):
    pcm = np.round(np.clip(np.stack((left, right), 1), -1, 1) * 32767).astype("<i2").tobytes()
    cmd = ["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(rate), "-ac", "2", "-i", "-"]
    subprocess.run([*cmd, str(path)], input=pcm, check=True)


def stem_store(root, inst, vocals, rate=RATE):
    entry = root / "key"
    entry.mkdir(parents=True)
    names = {"instrumental": "a [INSTR].flac", "vocals": "a [VOC].flac"}
    stem(entry / names["instrumental"], inst, -inst, rate)  # channel 0 counts, not a downmix
    stem(entry / names["vocals"], vocals, vocals, rate)
    rec = {"schema": productrun.STEMS_SCHEMA, "stems": names}
    (entry / "prep.json").write_text(json.dumps(rec))
    # a prepared background song of the same store is not the gate song's stems
    other = root / "background"
    other.mkdir()
    (other / "prep.json").write_text(json.dumps({"schema": "usn.prep/0", "stems": names}))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no host ffmpeg")
def test_the_reference_of_a_stem_play_is_what_the_product_mixes(tmp_path):
    t = np.arange(RATE) / RATE
    inst, voc = 0.4 * np.sin(2 * np.pi * 220 * t), 0.8 * np.sin(2 * np.pi * 330 * t)
    stem_store(tmp_path, inst, voc[: RATE // 2])  # shorter vocals: silence after their end
    full = productrun.stem_reference(tmp_path, 100, 0)
    assert len(full) == RATE
    mix = np.clip(inst + np.where(t < 0.5, voc, 0), -1, 32767 / 32768)
    assert np.abs(full - mix).max() < 3 / 32768
    half = productrun.stem_reference(tmp_path, 50, 0)
    assert np.abs(half - inst - np.where(t < 0.5, voc / 2, 0)).max() < 3 / 32768
    assert np.abs(productrun.stem_reference(tmp_path, 0, 0) - inst).max() < 2 / 32768
    with pytest.raises(productrun.RunError, match="player voice"):
        productrun.stem_reference(tmp_path, 100, 3)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no host ffmpeg")
def test_a_stem_reference_that_cannot_be_exact_is_refused(tmp_path):
    with pytest.raises(productrun.RunError, match="0 stem entries"):
        productrun.stem_reference(tmp_path, 100, 0)
    x = np.zeros(4410)
    stem_store(tmp_path, x, x, rate=44100)  # the product would resample: no exact reference
    with pytest.raises(productrun.RunError, match="not at 48000 Hz") as e:
        productrun.stem_reference(tmp_path, 100, 0)
    assert str(tmp_path) not in str(e.value)


def test_tl_k5_compares_the_capture_with_the_played_reference(sync):
    ref, notes = sync
    # a separated song: the product renders something else than the song audio
    hum = 0.05 * np.sin(2 * np.pi * 97 * np.arange(len(ref)) / RATE)
    length = len(ref) / RATE
    out = recording(ref + hum, SONG_ORIGIN - OUT_T0 + OUTPUT_DELAY, length + 3)
    mic = np.zeros(round((length + 3) * RATE))
    rows = [
        {"t_ms": 0, "kind": "log_start", "schema": "usn.eventlog/0"},
        {"t_ms": 5001000, "kind": "t_play"},
    ]
    args = (ref, notes, out, OUT_T0, mic, MIC_T0, lines(rows), trace_of(notes), None)
    assert productrun.analyse_song(*args)["tl_k5"]["events"] > 0
    k5 = productrun.analyse_song(*args, played_ref=ref + hum)["tl_k5"]
    assert k5["events"] == 0 and "captured_output" not in k5["missing_sources"]
