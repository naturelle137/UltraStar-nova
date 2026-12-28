# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-productrun: TL-K5, TL-K7 and KPI-01 (software path) from scripted runs of the product on
AT-02 (metrics.md procedures, VM-04). Host PipeWire, not inside usn-dev.

The product runs against two private null sinks: its output goes to the `out` sink, whose monitor
is recorded; its microphone is the monitor of the `mic` sink, into which tones are injected (and
which is recorded too). For KPI-01.RTL the microphone is the `out` monitor instead (software
loopback) and the product's own calibration screen is driven. Recordings, logs and the report are
written to `$USN_WORK_DIR/runs/<id>/` only. The report holds ids and numbers, no path and no song
text; it is tool output, never threshold evidence by itself. With `USN_PRODUCTRUN_FRAME_LOG=1`
each song pass also writes `frames.json` (per-frame intervals, `--usn-frame-log`) to find the
frame behind a late presentation; the extra render-time queries make it a diagnosis run, not a
measurement run.

Prototype assumptions (choices the blocks leave open, not decisions; metrics.md unchanged):
  P-1 clock: product logs and traces use CLOCK_MONOTONIC. A recording is placed on it by the
      smallest (arrival time of a chunk - duration recorded so far); delivery delay makes
      recorded times late by an unknown amount below one recorder chunk (about 21 ms), the same
      for all events of a recording.
  P-2 TL-K7 audio timeline: onsets of click markers in the out capture. The DS-FIX sync song has
      them; any other song (corpus formats, decoded by the host ffmpeg) is played from a 48 kHz
      copy (mono downmix at 0.25) with a click mixed in at every note start of voice 0. The
      detector's own delay, measured on the reference, is subtracted.
  P-3 TL-K7 scoring timeline: tones injected every 1 s; their song time is read from the audio
      timeline (linear fit of the captured markers) and compared with the song time of the
      product's `onset_detected` events. The constant part holds capture and detector delay;
      the drift is the judged quantity.
  P-4 TL-K7 needs the sync song and >= 5 further songs; fewer give `insufficient`, no verdict.
  P-5 KPI-01.RTL per session: median offset proposed by the product's calibration over as many
      runs as give the stimulus count. KPI-01.FB: tones every 1.2 s into a silent song; the
      presented time is the first `pitch_update` of the trace (`usn.latency` P-3).
  P-6 headless display has no rendered frame: its present times are not render timestamps and the
      report says so.
  P-7 the recorders (pw-cat) ask rtkit for realtime scheduling: at normal priority host load
      makes them lose buffers, which TL-K5 would count as output events of the product (#510).
      `recorder_realtime` of a pass says whether it was granted; false: captured-output events
      under load cannot be told from recorder losses.
  P-8 the tone injector (pw-cat) is still playing when the song ends: the signal is followed by
      INJECT_TAIL_S of silence. The injector exiting inside the capture window cost the product one
      capture buffer and counted a TL-K5 xrun and a capture stamp event at the sync song's end
      (36 of 50 RC-SIM LC-1 chunks, #647).
"""

import argparse
import json
import math
import os
import queue
import re
import resource
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
import uuid
import wave
from pathlib import Path

import numpy as np

from usn import (
    audio,
    dropouts,
    eventlog,
    fixtures,
    latency,
    presentcontract,
    refscreen,
    syncdrop,
)
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

SCHEMA = "usn.productrun/0"
RATE = audio.RATE
PROJECT = REPO_ROOT / "product" / "godot"
SYNC_TXT = REPO_ROOT / "tests" / "fixtures" / "txt" / "sync-song" / "input.txt"
MARKER_THRESHOLD = 0.3
MARKED_MUSIC_GAIN = 0.25
SCORE_PERIOD_S = 1.0
FB_PERIOD_S = 1.2
TONE_S = 0.2
TONE_QUIET_S = 0.5  # a gap inside a tone (an underrun of the injection) starts no second stimulus
LEAD_S = 0.5
# Silence after the last tone, see P-8 in the module docstring.
INJECT_TAIL_S = 5.0
SONG_CUT_S = 0.1  # the last output buffers are dropped when the product stops the stream
MIN_K7_SONGS = 6  # sync song + >= 5 further songs
CHUNK = 65536
REPLY = re.compile(r'\{"(?:ok|error)":')


class RunError(RuntimeError):
    """A run that yields nothing; the message is path-free."""


def now_s() -> float:
    return time.clock_gettime(time.CLOCK_MONOTONIC)


# ---------------------------------------------------------------- signals
def write_wav(path: Path, mono: np.ndarray, rate: int = RATE) -> None:
    pcm = np.round(np.clip(mono, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def tone_bursts(count: int, period_s: float, rate: int = RATE) -> np.ndarray:
    """`count` 440 Hz tones of TONE_S, the first after LEAD_S, then every period_s."""
    out = np.zeros(round((LEAD_S + count * period_s) * rate))
    tone = 0.5 * np.sin(2 * math.pi * 440 * np.arange(round(TONE_S * rate)) / rate)
    for k in range(count):
        at = round((LEAD_S + k * period_s) * rate)
        out[at : at + len(tone)] = tone
    return out


def with_tail(tones: np.ndarray, rate: int = RATE) -> np.ndarray:
    """The injected signal followed by INJECT_TAIL_S of silence."""
    return np.concatenate((tones, np.zeros(round(INJECT_TAIL_S * rate))))


def bursts(x: np.ndarray, rate: int, threshold: float, quiet_s: float = 0.03) -> list[float]:
    """Times (s) where |x| reaches threshold after at least quiet_s below it."""
    loud = np.flatnonzero(np.abs(x) >= threshold)
    if not len(loud):
        return []
    first = np.concatenate(([True], np.diff(loud) > quiet_s * rate))
    return [float(i) / rate for i in loud[first]]


def add_markers(music: np.ndarray, times_s: list[float], rate: int = RATE) -> np.ndarray:
    """Music at MARKED_MUSIC_GAIN with a 5 ms Hann-windowed 2 kHz click at every time (P-2)."""
    out = MARKED_MUSIC_GAIN * music
    n = round(0.005 * rate)
    i = np.arange(n)
    click = 0.7 * (0.5 - 0.5 * np.cos(2 * math.pi * i / n)) * np.sin(2 * math.pi * 2000 * i / rate)
    last = -1.0
    for t in sorted(times_s):
        at = round(t * rate)
        if t - last >= 0.05 and at + n <= len(out):
            out[at : at + n] += click
            last = t
    return out


def capture_t0(chunks: list[tuple[float, int]], rate: int = RATE) -> float:
    """Clock time of sample 0 of a recording from (arrival time s, frames so far) (P-1)."""
    if not chunks:
        raise RunError("the recorder delivered nothing")
    return min(t - n / rate for t, n in chunks)


# ---------------------------------------------------------------- analysis
def analyse_song(
    ref: np.ndarray,
    notes_s: list[tuple[float, float]],
    out_cap: np.ndarray,
    out_t0: float,
    mic_cap: np.ndarray,
    mic_t0: float,
    event_log: str,
    trace: str,
    capture_log: str | None,
    rate: int = RATE,
    played_ref: np.ndarray | None = None,
) -> dict:
    """TL-K5 and TL-K7 of one song pass. `ref`: the song audio with the markers; `notes_s`:
    (start, end) of the sung voice; `*_t0`: clock time of sample 0 of each recording.
    `played_ref`: the audio the product rendered where that is not `ref` (a song played from its
    stems, `stem_reference`); TL-K5 compares the capture with it."""
    events, errors = eventlog.read(event_log)
    if errors:
        raise RunError(f"invalid event log: {errors[0]}")
    song_id = next((e["song"] for e in events if e["kind"] == "t_sel"), None)
    until = max(end for _, end in notes_s) - SONG_CUT_S
    played = (ref if played_ref is None else played_ref)[: round(until * rate)]
    k5 = dropouts.analyse(played, out_cap, rate, out_t0, event_log, capture_log)
    return {
        "song_id": song_id,
        "completed": dropouts.playback_window(events)[1] is not None,
        "tl_k5": k5,
        "tl_k7": _tl_k7(ref, notes_s, out_cap, out_t0, mic_cap, mic_t0, events, trace, rate),
    }


def _tl_k7(ref, notes_s, out_cap, out_t0, mic_cap, mic_t0, events, trace, rate) -> dict:
    starts = sorted(s for s, _ in notes_s)
    in_ref = bursts(ref, rate, MARKER_THRESHOLD)
    bias = [m - s for s, m in zip(starts, syncdrop.match(starts, in_ref, 0.02), strict=True) if m]
    if not bias:
        reason = "the reference holds no marker at a note start"
        return {"display": {"missing_reason": reason}, "scoring": {"missing_reason": reason}}
    level = MARKER_THRESHOLD
    captured = [
        out_t0 + t - statistics.median(bias) for t in bursts(out_cap, rate, level, quiet_s=0.03)
    ]
    display = presentcontract.tl_k7(trace, captured, "F")
    if display["verdict"] == "invalid":
        display = {
            "missing_reason": "invalid presentation trace",
            "violations": sorted({v[0] for v in display["violations"]}),
        }
    else:
        within = display.pop("verdict")
        display["every_event_within_f_window"] = (
            None if within == "incomplete" else within == "pass"
        )
    # audio timeline: clock time = a + b * song time, from the captured markers
    origin = None
    if display.get("offsets_ms"):
        head = presentcontract.parse(trace)[0]
        nominal = [head["song_origin_ms"] / 1000 + s for s in starts]
        pairs = [
            (s, m)
            for s, m in zip(starts, syncdrop.match(nominal, captured), strict=True)
            if m is not None
        ]
        if len(pairs) >= 2 and pairs[-1][0] > pairs[0][0]:
            fit = statistics.linear_regression(*zip(*pairs, strict=True))
            origin = (fit.slope, fit.intercept)
    detected = sorted(e["pos_ms"] / 1000 for e in events if e["kind"] == "onset_detected")
    if origin is None:
        scoring = {"missing_reason": "no audio timeline: fewer than two markers captured"}
    elif not detected:
        scoring = {"missing_reason": "the product detected no onset of the injected tones"}
    else:
        b, a = origin
        last = max(end for _, end in notes_s) - TONE_S
        injected = [(mic_t0 + t - a) / b for t in bursts(mic_cap, rate, 0.25, TONE_QUIET_S)]
        injected = [s for s in injected if 0 <= s <= last]
        if not injected:
            scoring = {"missing_reason": "no injected tone inside the song"}
        else:
            res = syncdrop.judge_scoring(syncdrop.timeline(injected, injected, detected), "F")
            res.pop("presentation_uncertainty_ms")
            res.pop("verdict")
            res["injected_tones"] = len(injected)
            scoring = res
    return {"display": display, "scoring": scoring}


def tl_k5_total(songs: list[dict]) -> dict:
    """TL-K5 over all passes: events add, exposures add."""
    done = [s["tl_k5"] for s in songs if "tl_k5" in s]
    if not done:
        return {"kpi": "TL-K5", "missing_reason": "no completed song pass"}
    names = sorted({n for r in done for n in r["per_source"]})
    hours = sum(r["exposure_h"] for r in done)
    res = syncdrop.tl_k5({"union": [t for r in done for t in r["event_times_s"]]}, hours, "F")
    res.pop("event_times_s")
    res["per_source"] = {n: sum(r["per_source"].get(n, 0) for r in done) for n in names}
    res["missing_sources"] = {k: v for r in done for k, v in r["missing_sources"].items()}
    failed = len(songs) - len(done) + sum(not s.get("completed") for s in songs if "tl_k5" in s)
    res["failed_passes"] = failed
    if res["verdict"] == "pass" and (failed or res["missing_sources"]):
        res["verdict"] = "incomplete"
    return res


def tl_k7_total(songs: list[dict], distinct: int) -> dict:
    shown = [s["tl_k7"]["display"] for s in songs if "tl_k7" in s]
    flags = [d.get("every_event_within_f_window") for d in shown]
    if distinct < MIN_K7_SONGS:
        verdict = "insufficient"
    elif len(shown) < len(songs) or any(f is None for f in flags):
        verdict = "incomplete"
    else:
        verdict = "pass" if all(flags) else "fail"
    drift = [s["tl_k7"]["scoring"].get("accumulated_drift_ms") for s in songs if "tl_k7" in s]
    off = [d["max_abs_offset_ms"] for d in shown if d.get("max_abs_offset_ms") is not None]
    known = [v for v in drift if v is not None]
    return {
        "kpi": "TL-K7",
        "songs": distinct,
        "required_songs": MIN_K7_SONGS,
        "display_verdict": verdict,
        "max_abs_offset_ms": max(off, default=None),
        "max_scoring_drift_ms": max(known, default=None),
    }


def missing_quantities(report: dict) -> list[dict]:
    """Every quantity without a value, with the stated reason."""
    out = []

    def walk(node, where):
        if isinstance(node, dict):
            if "missing_reason" in node:
                out.append({"quantity": where, "reason": node["missing_reason"]})
            for name, reason in node.get("missing_sources", {}).items():
                out.append({"quantity": f"{where}.{name}", "reason": reason})
            for k, v in node.items():
                walk(v, f"{where}.{k}" if where else k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{where}[{i}]")

    walk(report, "")
    return out


# ---------------------------------------------------------------- host glue
STALE_SINK = re.compile(r"sink_name=usn_pr_[a-z0-9]+_(\d+)_[0-9a-f]{6}(?:\s|$)")


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def sweep_stale_sinks() -> list[str]:
    """Unload usn_pr_<role>_<pid>_<hex> null sinks whose owner pid is gone (killed runs leak them).
    Live pids and other sink names (usn_at02_mic ...) stay untouched; returns the unloaded ids."""
    audio._need("pactl")
    gone = []
    for line in audio._run(["pactl", "list", "short", "modules"]).stdout.splitlines():
        f = line.split("\t")
        if len(f) < 3 or f[1] != "module-null-sink":
            continue
        m = STALE_SINK.search(f[2] + " ")
        if not (m and f[0].isdigit()) or _pid_alive(int(m.group(1))):
            continue
        if audio._run(["pactl", "unload-module", f[0]]).returncode == 0:
            gone.append(f[0])
    return gone


class NullSink:
    def __init__(self, role: str, channels: int = 2, rate: int = RATE):
        self.name = f"usn_pr_{role}_{os.getpid()}_{uuid.uuid4().hex[:6]}"
        self.channels, self.rate = channels, rate

    def __enter__(self):
        audio._need("pactl")
        sweep_stale_sinks()
        self.module, err = audio._load(self.name, self.channels, self.rate)
        if self.module is None:
            raise RunError(f"cannot load a null sink: {err}")
        return self

    def __exit__(self, *exc):
        audio._run(["pactl", "unload-module", self.module])


RTKIT = "org.freedesktop.RealtimeKit1"


def make_realtime(pid: int) -> bool:
    """Realtime scheduling for the main thread of `pid` through rtkit (P-7)."""
    try:
        resource.prlimit(pid, resource.RLIMIT_RTTIME, (200_000, 200_000))  # rtkit demands it
        cmd = ["busctl", "--system", "call", RTKIT, "/org/freedesktop/RealtimeKit1", RTKIT]
        cmd += ["MakeThreadRealtimeWithPID", "ttu", str(pid), str(pid), "10"]
        return subprocess.run(cmd, capture_output=True, timeout=10).returncode == 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


class Recorder:
    """Sink monitor to memory, each chunk stamped on arrival (P-1), realtime if granted (P-7)."""

    def __init__(self, sink: str):
        audio._need("pw-cat")
        cmd = ["pw-cat", "--record", "--raw", "--target", sink, "-P", "stream.capture.sink=true"]
        cmd += ["--rate", str(RATE), "--channels", "2", "--format", "s16", "--latency", "256", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.realtime = make_realtime(self.proc.pid)
        self.data, self.chunks = bytearray(), []
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        while b := os.read(self.proc.stdout.fileno(), CHUNK):
            t = now_s()
            self.data += b
            self.chunks.append((t, len(self.data) // 4))

    def halt(self) -> None:
        self.proc.terminate()
        self.proc.wait(timeout=10)
        self.thread.join(timeout=10)

    def result(self) -> tuple[np.ndarray, float]:
        """(channel 0, clock time of sample 0); after `halt`."""
        pcm = np.frombuffer(bytes(self.data[: len(self.data) // 4 * 4]), dtype="<i2")
        return pcm[::2].astype(np.float64) / 32768, capture_t0(self.chunks)


def godot() -> str:
    if env := os.environ.get("USN_GODOT"):
        return env
    found = sorted((Path.home() / ".local/share/usn-godot").glob("Godot_v*_linux.x86_64"))
    if not found:
        raise RunError("Godot not found: set USN_GODOT")
    return str(found[-1])


# switches that change what the product does by default; the harness removes them from its
# environment, an arm that wants one sets it again and names itself diagnostic
BYPASS_ENV = (
    "USN_SEPARATE_BACKGROUND",
    "USN_SEPARATE_READY",
    "USN_PREP_CMD",
    "USN_WORKER_PLAY_CPUS",
    "USN_EXPERIMENT_WORKER_POLICY",
)


def shipped_defaults() -> None:
    for name in BYPASS_ENV:
        os.environ.pop(name, None)


def command(display: str, user: list[str], size: tuple[int, int] = (1280, 720)) -> list[str]:
    engine = [godot(), "--path", str(PROJECT), "--audio-driver", "Dummy"]
    if display == "headless":
        return [*engine, "--headless", "--", *user]
    if display == "window":
        return [*engine, "--", *user]
    if shutil.which("gamescope") is None:
        raise RunError("gamescope not found (use --display window or headless)")
    w, h = map(str, size)
    wrap = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "-r", "60"]
    if gpu := os.environ.get("MESA_VK_DEVICE_SELECT"):  # RC-SIM: composite on its iGPU
        wrap += ["--prefer-vk-device", gpu.rstrip("!")]
    engine += ["--display-driver", "x11", "--resolution", f"{w}x{h}"]
    return [*wrap, "--", *engine, "--", *user]


def reply_in(line: str) -> dict | None:
    """The control reply of a stdout line. Engine and compositor share the stream, so their
    output can precede a reply on its line."""
    if (m := REPLY.search(line)) is None:
        return None
    try:
        reply = json.JSONDecoder().raw_decode(line, m.start())[0]
    except ValueError:
        return None
    return reply if "ok" in reply else None


class Product:
    """One product process on the control interface (DR-IF10)."""

    def __init__(
        self,
        run_dir: Path,
        display: str,
        out_sink: str,
        flags: list[str],
        size: tuple[int, int] = (1280, 720),
        skip_start: bool = True,
        audio_backend: str = "device",
    ):
        run_dir.mkdir(parents=True)
        self.log = run_dir / "events.jsonl"
        user = [f"--usn-audio={audio_backend}", "--usn-control"] + (
            ["--usn-skip-start"] if skip_start else []
        )
        user += [f"--usn-event-log={self.log}", f"--usn-config-dir={run_dir / 'cfg'}", *flags]
        # own user-data and state dirs: a run must never rotate the owner's Godot log ring or
        # write into their event and product logs (#565)
        env = dict(os.environ, USN_AUDIO_DEVICE=out_sink, XDG_DATA_HOME=str(run_dir / "xdg-data"))
        env["XDG_STATE_HOME"] = str(run_dir / "xdg-state")
        self.stderr = (run_dir / "stderr.log").open("w")
        self.proc = subprocess.Popen(
            command(display, user, size),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.stderr,
            text=True,
            start_new_session=True,
        )
        self.stdout = (run_dir / "stdout.log").open("w")
        self.replies: queue.Queue = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.proc.stdout:
            self.stdout.write(line)
            if found := reply_in(line):
                self.replies.put(found)
        self.replies.put(None)

    def send(self, timeout: float = 60.0, **cmd) -> dict:
        try:
            self.proc.stdin.write(json.dumps(cmd) + "\n")
            self.proc.stdin.flush()
            while True:
                reply = self.replies.get(timeout=timeout)
                if reply is None:
                    raise RunError(f"the product ended before replying to {cmd['cmd']}")
                return reply
        except (queue.Empty, BrokenPipeError):
            raise RunError(f"no reply to {cmd['cmd']}") from None

    def do(self, **cmd) -> dict:
        reply = self.send(**cmd)
        if not reply["ok"]:
            raise RunError(f"{cmd['cmd']} refused: {reply['error']}")
        return reply

    def state(self) -> dict:
        return self.do(cmd="state")["state"]

    def wait(self, done, timeout: float) -> dict:
        deadline = now_s() + timeout
        while True:
            st = self.state()
            if done(st):
                return st
            if now_s() > deadline:
                raise RunError("the product did not reach the expected state in time")
            time.sleep(0.2)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        try:
            if self.proc.poll() is None:
                self.send(timeout=10, cmd="quit")
                self.proc.wait(timeout=20)
        except (RunError, subprocess.TimeoutExpired):
            pass
        finally:
            if self.proc.poll() is None:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait()
            self.reader.join(timeout=5)
            self.stdout.close()
            self.stderr.close()


def play_with_tones(
    run_dir: Path, display: str, out: NullSink, mic: NullSink, txt: Path, ref: Path,
    tones: np.ndarray, duration_s: float,
) -> dict:  # fmt: skip
    """Play one song in a fresh product with `tones` injected into its microphone; returns the
    recordings and logs."""
    work = run_dir.parent
    tone_wav = work / f"{run_dir.name}-tones.wav"
    write_wav(tone_wav, with_tail(tones))
    rec_out, rec_mic, player = Recorder(out.name), None, None
    video: dict = {}
    try:
        rec_mic = Recorder(mic.name)
        flags = [f"--usn-song={txt}", f"--usn-song-audio={ref}", f"--usn-mic=device:{mic.name}"]
        flags += [f"--usn-present-trace={run_dir / 'trace.jsonl'}"]
        flags += [f"--usn-capture-log={run_dir / 'capture.jsonl'}"]
        if os.environ.get("USN_PRODUCTRUN_FRAME_LOG"):  # per-frame times of the song pass (#648)
            flags += [f"--usn-frame-log={run_dir / 'frames.json'}"]
        with Product(run_dir, display, out.name, flags) as p:
            p.do(cmd="select")
            p.do(cmd="start")
            st = p.state()
            if st["screen"] == "voice":  # a duet: the first offered voice, voice 0 of the model
                p.do(cmd="select")
                st = p.state()
            if st["audio_backend"] != "cpal" or st["mic"] is None:
                raise RunError("the product has no device output and device microphone")
            player = audio.inject(tone_wav, mic.name)

            def done(s: dict) -> bool:
                if s.get("play_video"):  # the song's video: its last state before the song ends
                    video.clear()
                    video.update(s["play_video"])
                return not s["playing"]

            p.wait(done, duration_s + 60)
            time.sleep(0.5)
    finally:
        if player is not None and player.poll() is None:
            player.kill()
            player.wait()
        for rec in filter(None, (rec_out, rec_mic)):
            rec.halt()
    got_out, got_mic = rec_out.result(), rec_mic.result()
    write_wav(run_dir / "out.wav", got_out[0])
    write_wav(run_dir / "mic.wav", got_mic[0])

    def text(name):
        path = run_dir / name
        return path.read_text(encoding="utf-8") if path.exists() else None

    trace = text("trace.jsonl")
    if trace is None:
        raise RunError("the product wrote no presentation trace")
    return {
        "recorder_realtime": rec_out.realtime and rec_mic.realtime,
        "out": got_out,
        "mic": got_mic,
        "events": text("events.jsonl"),
        "trace": trace,
        "capture_log": text("capture.jsonl"),
        "video": video_summary(video, text("stderr.log")),
    }


VIDEO_KEYS = (
    "state",
    "decode",
    "decode_steps",
    "decoded",
    "dropped",
    "shown",
    "seeks",
    "width",
    "height",
)


def video_summary(video: dict, stderr: str | None) -> dict | None:
    """The play screen's video as the control state last showed it (#822): the decode rung and
    every step down with its log line; None for a song without a video."""
    if not video:
        return None
    out = {k: video.get(k) for k in VIDEO_KEYS}
    out["logged_steps"] = [
        ln for ln in (stderr or "").splitlines() if "usn-video: decode step" in ln
    ]
    return out


def song_notes(txt: Path) -> list[tuple[float, float]]:
    voice = fixtures.load_model(txt)["voices"][0]
    return [
        (n["start_s"], n["start_s"] + n["duration_s"])
        for line in voice["lines"]
        for n in line["notes"]
    ]


def song_music(path: Path) -> np.ndarray:
    """Song audio in any corpus format as mono float at RATE, decoded by the host ffmpeg."""
    got = refscreen._decode_ffmpeg(path, RATE)
    if got is None:
        raise RunError("song audio cannot be decoded (host ffmpeg)")
    return got[0]


STEMS_SCHEMA = "usn.prep-stems/0"  # usn-core stems.rs: the entry of a song with its own `.txt`


def channel0(path: Path, rate: int = RATE) -> np.ndarray:
    """Channel 0 (the one the recorder keeps) of a file that already has `rate`, via host ffmpeg.
    Never resampled: the product's resampler would give other samples."""
    base = ["-v", "error"]
    probe = ["ffprobe", *base, "-select_streams", "a:0", "-show_entries", "stream=sample_rate"]
    try:
        got = subprocess.run(
            [*probe, "-of", "csv=p=0", str(path)], capture_output=True, timeout=60, check=True
        )
        if got.stdout.strip() != str(rate).encode():
            raise RunError(f"a stem is not at {rate} Hz")
        cmd = ["ffmpeg", *base, "-nostdin", "-i", str(path), "-af", "pan=mono|c0=c0"]
        pcm = subprocess.run(
            [*cmd, "-f", "s16le", "-"], capture_output=True, timeout=600, check=True
        ).stdout
    except (OSError, subprocess.SubprocessError):
        raise RunError("a stem cannot be decoded (host ffmpeg)") from None
    return np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2").astype(np.float64) / 32768


def stem_reference(prepared: Path, song_vocals: int, voice_level: int) -> np.ndarray:
    """What the product renders for a song it separated itself (PFS-44): instrumental plus vocals
    at the song-vocals level, clipped as a 16-bit sink clips. `prepared`: the product's store.
    Only with the player's own voice off: its output is not known to the harness."""
    if voice_level:
        raise RunError("the player voice is on: the captured output has no reference")
    found = []
    for f in sorted(prepared.glob("*/prep.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec.get("schema") == STEMS_SCHEMA:
            found.append((f.parent, rec["stems"]))
    if len(found) != 1:
        raise RunError(f"{len(found)} stem entries in the product store, expected 1")
    folder, stems = found[0]
    mix = channel0(folder / stems["instrumental"]).copy()
    vocals = channel0(folder / stems["vocals"])[: len(mix)]
    mix[: len(vocals)] += song_vocals / 100 * vocals
    return np.clip(mix, -1.0, 32767 / 32768)


def song_pass(work: Path, tag: str, display: str, out, mic, txt: Path, wav: Path | None) -> dict:
    """One pass of a song; `wav` None: the generated sync song, whose audio has the markers."""
    notes = song_notes(txt)
    if wav is None:
        music = song_music(txt.parent / fixtures.load_model(txt)["media"]["audio"])
        wav = work / f"{tag}-marked.wav"
        write_wav(wav, add_markers(music, [s for s, _ in notes]))
    ref, _ = dropouts.read_mono(wav)
    duration = len(ref) / RATE
    count = max(1, int((duration - LEAD_S) / SCORE_PERIOD_S))
    got = play_with_tones(
        work / tag, display, out, mic, txt, wav, tone_bursts(count, SCORE_PERIOD_S), duration
    )
    capture_log = got["capture_log"]
    res = analyse_song(
        ref, notes, *got["out"], *got["mic"], got["events"], got["trace"], capture_log
    )
    res["recorder_realtime"] = got["recorder_realtime"]
    if got["video"]:
        res["video"] = got["video"]
    if capture_log:
        stamps = dropouts.read_capture_log(capture_log)[0]
        if stamps:
            res["capture_buffer_frames"] = int(statistics.median(n for _, n in stamps))
    return res


def fb_song(work: Path, stimuli: int) -> tuple[Path, Path, float]:
    """A silent song long enough for the stimuli: one note over its whole length."""
    seconds = LEAD_S + stimuli * FB_PERIOD_S + 4.0  # room for the injector's start
    beats = int(seconds / 0.0625)  # 240 BPM: 62.5 ms per beat
    txt, wav = work / "fb-song.txt", work / "fb-song.wav"
    txt.write_text(
        "#VERSION:1.0.0\n#TITLE:fb\n#ARTIST:usn\n#AUDIO:fb-song.wav\n#BPM:240\n#GAP:0\n"
        f": 0 {beats} 0 la\nE\n",
        encoding="utf-8",
    )
    write_wav(wav, np.zeros(round((seconds + 0.5) * RATE)))
    return txt, wav, seconds


def fb_session(trace: str, mic_cap: np.ndarray, mic_t0: float) -> tuple[list, list, float]:
    """(injected tone onsets, pitch_update present times) in s on the trace clock, frame Hz."""
    if presentcontract.validate(trace):
        raise RunError("invalid presentation trace")
    head, events = presentcontract.parse(trace)
    onsets = [mic_t0 + t for t in bursts(mic_cap, RATE, 0.25, TONE_QUIET_S)]
    shown = [e["t_ms"] / 1000 for e in events if e["kind"] == "pitch_update"]
    return onsets, shown, 1000 / head["frame_period_ms"]


def kpi01_fb(work: Path, display: str, out, mic, sessions: int, stimuli: int) -> dict:
    txt, wav, seconds = fb_song(work, stimuli)
    got, failed, hz = [], [], 60.0
    for k in range(sessions):
        try:
            run = play_with_tones(
                work / f"fb-{k}", display, out, mic, txt, wav,
                tone_bursts(stimuli, FB_PERIOD_S), seconds,
            )  # fmt: skip
            onsets, shown, hz = fb_session(run["trace"], *run["mic"])
            got.append((onsets, shown))
        except (RunError, subprocess.SubprocessError) as e:
            failed.append(
                {"session": k, "reason": str(e) if isinstance(e, RunError) else "timeout"}
            )
    res = latency.fb_report(got, "F", hz) if got else {"kpi": "KPI-01.FB"}
    res["failed_sessions"] = failed
    if not res.get("matched"):
        res["missing_reason"] = "no pitch_update matched an injected tone"
    if failed and res.get("verdict") == "pass":
        res["verdict"] = "incomplete"
    if display == "headless":
        res["presentation"] = "headless: nothing is rendered, not a render presentation timestamp"
    return res


TO_CALIBRATION = [  # menu -> settings -> calibration, as the keyboard does it
    {"cmd": "navigate", "dir": "down"},
    {"cmd": "select"},
    {"cmd": "navigate", "dir": "down"},  # topics: Audio
    {"cmd": "navigate", "dir": "down"},
    {"cmd": "select"},  # opens its column
    *[{"cmd": "navigate", "dir": "down"}] * 4,  # rows: microphones, listening, output, input delay
    {"cmd": "select"},
]


def rtl_session(p: Product, stimuli: int) -> dict:
    for c in TO_CALIBRATION:
        p.do(**c)
    offsets, spreads, heard = [], [], 0
    while heard < stimuli:
        p.do(cmd="calibrate")
        cal = p.wait(lambda s: s["calibration"]["phase"] != "running", 60)["calibration"]
        if cal["phase"] != "proposed":
            return {"ok": False, "stimuli": heard, "reason": f"calibration: {cal['reason']}"}
        offsets.append(cal["proposed_ms"])
        spreads.append(cal["spread_ms"])
        heard += len(cal["cues_s"])
    return {
        "ok": True,
        "latency_ms": statistics.median(offsets),
        "max_spread_ms": max(spreads),
        "stimuli": heard,
    }


def kpi01_rtl(work: Path, display: str, out, sessions: int, stimuli: int) -> dict:
    got = []
    for k in range(sessions):
        try:
            with Product(
                work / f"rtl-{k}", display, out.name, [f"--usn-mic=device:{out.name}"]
            ) as p:
                got.append(rtl_session(p, stimuli))
        except RunError as e:
            got.append({"ok": False, "stimuli": 0, "reason": str(e)})
    res = latency.rtl_report(got, "F")
    res["session_detail"] = got
    if not res["latency_ms"]:
        res["missing_reason"] = got[0]["reason"] if got else "no session"
    elif res["sd_ms"] is None:
        res["missing_reason"] = "the SD over sessions needs two sessions"
    return res


# ---------------------------------------------------------------- CLI
def commit() -> str | None:
    r = audio._run(["git", "-C", str(REPO_ROOT), "describe", "--always", "--dirty", "--abbrev=12"])
    return r.stdout.strip() or None


def run(a: argparse.Namespace, work_root: Path) -> dict:
    if not (PROJECT / "bin" / "libusn_gdext.so").exists():
        raise RunError("product not built: run product/build.sh")
    run_id = f"productrun-{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"
    work = work_root / "runs" / run_id
    work.mkdir(parents=True)
    fixtures.write_audio_set(work / "sync")
    sync_txt = work / "sync" / "sync-song.txt"
    shutil.copy(SYNC_TXT, sync_txt)
    songs = [(sync_txt, work / "sync" / "sync-song.wav"), *((t, None) for t in a.song)]
    report = {
        "schema": SCHEMA,
        "run_id": run_id,
        "threshold_evidence": False,
        "note": "tool output of a scripted run; no value is threshold evidence by itself",
        "commit": commit(),
        "audio": {"condition": "AT-02", "rate": RATE, "path": latency.PATH_NOTE},
        "display": a.display,
        "sessions_requested": a.sessions,
        "stimuli_requested": a.stimuli,
    }
    passes = []
    with NullSink("out") as out, NullSink("mic") as mic:
        for n in range(a.passes):
            for i, (txt, wav) in enumerate(songs):
                try:
                    res = song_pass(work, f"song-{n}-{i}", a.display, out, mic, txt, wav)
                except (RunError, subprocess.SubprocessError, ValueError, OSError) as e:
                    why = str(e) if isinstance(e, RunError) else type(e).__name__
                    res = {"missing_reason": why}
                passes.append({"pass": n, "song": i, "sync_song": wav is not None, **res})
        report["songs"] = passes
        report["tl_k5"] = tl_k5_total(passes)
        report["tl_k7"] = tl_k7_total(passes, len({p["song_id"] for p in passes if "tl_k7" in p}))
        skipped = {"missing_reason": "skipped on request"}
        rtl = skipped if "rtl" in a.skip else kpi01_rtl(work, a.display, out, a.sessions, a.stimuli)
        fb = (
            skipped
            if "fb" in a.skip
            else kpi01_fb(work, a.display, out, mic, a.sessions, a.stimuli)
        )
    report["kpi01"] = {"rtl": rtl, "fb": fb}
    report["missing"] = missing_quantities(report)
    report["ok"] = any("tl_k5" in p for p in passes)
    (work / "report.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-productrun", description=__doc__.split("\n")[0])
    ap.add_argument(
        "--song", type=Path, action="append", default=[],
        help="further classic .txt besides the DS-FIX sync song (read only); repeatable",
    )  # fmt: skip
    ap.add_argument("--passes", type=int, default=1, help="times the song list is played (TL-K5)")
    ap.add_argument("--sessions", type=int, default=latency.MIN_SESSIONS, help="KPI-01 sessions")
    ap.add_argument("--stimuli", type=int, default=latency.MIN_STIMULI, help="per session")
    ap.add_argument("--display", choices=("gamescope", "window", "headless"), default="gamescope")
    ap.add_argument("--skip", choices=("rtl", "fb"), action="append", default=[])
    a = ap.parse_args(argv)
    if min(a.passes, a.sessions, a.stimuli) < 1:
        ap.error("--passes, --sessions and --stimuli must be positive")
    # a terminated run still unloads its sinks and stops its processes
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    shipped_defaults()
    try:
        report = run(a, resolve("USN_WORK_DIR"))
    except PathError as e:
        return fail_json(e)
    except (RunError, RuntimeError, OSError) as e:
        why = str(e) if isinstance(e, RuntimeError) else type(e).__name__
        print(json.dumps({"ok": False, "error": why}))
        return 1
    print(json.dumps(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
