# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-audio: AT-02 virtual-loopback tooling (WP-M1-32, DR-EX03, VM-04).

Pure-stdlib WAV stimulus generation, latency extraction and capture-discontinuity
detection; PipeWire glue (pactl/pw-cat on the host, not inside usn-dev) for the
virtual microphone. Output: one-line JSON, exit code.
"""

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from pathlib import Path

from usn.paths import PathError, fail_json, resolve

RATE = 48000
QUANTUM = 1024  # default PipeWire quantum in samples; self-test tolerance
MIC_NAME = "usn_at02_mic"  # null sink; the product records from "<MIC_NAME>.monitor"
TONE_HZ = 1000.0
Samples = list[list[float]]  # channels x frames, float in [-1, 1]


# ---------------------------------------------------------------- WAV I/O
def write_wav(path: Path, chans: Samples, rate: int = RATE) -> None:
    n = len(chans[0])
    frames = bytearray()
    for i in range(n):
        for ch in chans:
            frames += struct.pack("<h", round(max(-1.0, min(1.0, ch[i])) * 32767))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(len(chans))
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))


def read_wav(path: Path) -> tuple[Samples, int]:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("only 16-bit PCM WAV supported")
        nch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
        data = struct.unpack(f"<{n * nch}h", w.readframes(n))
    return [[v / 32768 for v in data[c::nch]] for c in range(nch)], rate


# ---------------------------------------------------------------- stimuli
def clicks(duration_s: float, period_s: float = 0.5, rate: int = RATE) -> list[float]:
    """Unit impulses (3 samples wide) every period_s, first at period_s/2."""
    out = [0.0] * round(duration_s * rate)
    t = period_s / 2
    while (i := round(t * rate)) + 3 <= len(out):
        out[i : i + 3] = [0.9, -0.9, 0.9]
        t += period_s
    return out


def tone(duration_s: float, freq: float = TONE_HZ, amp: float = 0.5, rate: int = RATE):
    return [amp * math.sin(2 * math.pi * freq * i / rate) for i in range(round(duration_s * rate))]


def delayed(x: list[float], delay_s: float, rate: int = RATE) -> list[float]:
    d = round(delay_s * rate)
    return ([0.0] * d + x)[: len(x)]


# ---------------------------------------------------------------- analysis
def onsets(x: list[float], rate: int = RATE, threshold: float = 0.3, hold_s: float = 0.05):
    """Times (s) where |x| first exceeds threshold, ignoring re-triggers within hold_s."""
    hold, last, out = round(hold_s * rate), -(10**12), []
    for i, v in enumerate(x):
        if abs(v) >= threshold and i - last >= hold:
            out.append(i / rate)
            last = i
    return out


def latency(ref: list[float], cap: list[float], rate: int = RATE) -> dict:
    """Delay of cap relative to ref from paired click onsets (median, ms)."""
    a, b = onsets(ref, rate), onsets(cap, rate)
    n = min(len(a), len(b))
    if n == 0 or len(a) != len(b):
        return {"ok": False, "error": f"onset count mismatch ref={len(a)} cap={len(b)}"}
    diffs = sorted((b[i] - a[i]) * 1000 for i in range(n))
    return {
        "ok": True,
        "latency_ms": round(diffs[n // 2], 3),
        "min_ms": round(diffs[0], 3),
        "max_ms": round(diffs[-1], 3),
        "onsets": n,
    }


def discontinuities(
    x: list[float],
    freq: float = TONE_HZ,
    rate: int = RATE,
    tol: float = 0.02,
    min_zero_run: int = 16,
) -> dict:
    """Flag gaps/phase jumps in a captured steady tone.

    A pure sine obeys x[n+1] = 2cos(w)x[n] - x[n-1]; deviations above tol are phase
    events (drop/insert/glitch). Runs of >= min_zero_run near-zero samples are dropouts.
    """
    c = 2 * math.cos(2 * math.pi * freq / rate)
    quiet = 0.5 * 2 * math.pi * freq / rate * max((abs(v) for v in x), default=0.0) * 0.02
    events: list[dict] = []
    for n in range(1, len(x) - 1):
        if abs(x[n + 1] - c * x[n] + x[n - 1]) > tol:
            t = (n + 1) / rate
            if events and events[-1]["kind"] == "phase" and t - events[-1]["end_s"] < 0.002:
                events[-1]["end_s"] = t
            else:
                events.append({"kind": "phase", "start_s": t, "end_s": t})
    run = 0
    for n, v in enumerate(x + [1.0]):
        if abs(v) <= max(quiet, 1e-4):
            run += 1
            continue
        if run >= min_zero_run:
            events.append(
                {"kind": "dropout", "start_s": (n - run) / rate, "end_s": n / rate, "samples": run}
            )
        run = 0
    events.sort(key=lambda e: e["start_s"])
    for e in events:
        e["start_s"], e["end_s"] = round(e["start_s"], 6), round(e["end_s"], 6)
    return {"ok": not events, "count": len(events), "events": events}


# ---------------------------------------------------------------- PipeWire
def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def _need(tool: str) -> None:
    if shutil.which(tool) is None:
        raise RuntimeError(f"{tool} not found; AT-02 needs host PipeWire (not usn-dev)")


def module_ids(name: str = MIC_NAME) -> list[str]:
    """Ids of loaded null-sink modules whose sink_name argument equals name exactly."""
    _need("pactl")
    r = _run(["pactl", "list", "short", "modules"])
    return [
        f.split("\t")[0]
        for f in r.stdout.splitlines()
        if f.count("\t") >= 2 and f"sink_name={name}" in f.split("\t")[2].split()
    ]


def _load(name: str, channels: int, rate: int = RATE) -> tuple[str | None, str]:
    """Load a null sink; returns (module id, error)."""
    r = _run(
        [
            "pactl",
            "load-module",
            "module-null-sink",
            f"sink_name={name}",
            f"rate={rate}",
            f"channels={channels}",
            f"sink_properties=device.description={name}",
        ]
    )
    mid = r.stdout.strip()
    if r.returncode != 0 or not mid.isdigit():
        return None, r.stderr.strip() or "pactl load-module returned no module id"
    _run(["pactl", "set-sink-mute", name, "0"])  # null sinks load muted -> silent monitor
    return mid, ""


def setup(channels: int = 2) -> dict:
    """Create the virtual mic (idempotent): sink MIC_NAME; mic source is its monitor."""
    ids = module_ids()
    if not ids:
        mid, err = _load(MIC_NAME, channels)
        if mid is None:
            return {"ok": False, "error": err}
        ids = module_ids()
    else:
        _run(["pactl", "set-sink-mute", MIC_NAME, "0"])
    return {"ok": True, "source": f"{MIC_NAME}.monitor", "sink": MIC_NAME, "modules": ids}


def teardown() -> dict:
    """Unload the virtual mic; no-op when absent (idempotent)."""
    ids = module_ids()
    for i in ids:
        _run(["pactl", "unload-module", i])
    return {"ok": not module_ids(), "unloaded": ids}


def inject(wav: Path, name: str = MIC_NAME) -> subprocess.Popen:
    """Play a WAV into the virtual mic."""
    _need("pw-cat")
    return subprocess.Popen(
        ["pw-cat", "--playback", "--target", name, str(wav)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def record(out: Path, seconds: float, channels: int = 2, name: str = MIC_NAME) -> subprocess.Popen:
    """Record the sink monitor (what the product would hear) to a WAV."""
    _need("pw-cat")
    return subprocess.Popen(
        [
            "pw-cat",
            "--record",
            "--target",
            name,
            "-P",
            "stream.capture.sink=true",
            "--rate",
            str(RATE),
            "--channels",
            str(channels),
            "-n",
            str(round(seconds * RATE)),
            str(out),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def selftest(delay_ms: float = 100.0, quantum: int = QUANTUM, work: Path | None = None) -> dict:
    """Inject stereo clicks (R delayed by delay_ms vs L) and recover the delay from the monitor.

    The L/R offset is independent of capture start time, so the result is deterministic.
    """
    dur = 3.0
    ref = clicks(dur)
    stim = [ref, delayed(ref, delay_ms / 1000)]
    with tempfile.TemporaryDirectory(dir=work) as td:
        wav_in, wav_out = Path(td) / "stim.wav", Path(td) / "cap.wav"
        write_wav(wav_in, stim)
        name = f"{MIC_NAME}_{os.getpid()}_{uuid.uuid4().hex[:8]}"  # private sink per run
        mid, err = _load(name, 2)
        if mid is None:
            return {"ok": False, "error": err}
        try:
            if name not in _run(["pactl", "list", "short", "sinks"]).stdout.split():
                return {"ok": False, "error": f"sink {name} not found after load"}
            rec = record(wav_out, dur + 1.0, name=name)
            time.sleep(0.5)
            player = inject(wav_in, name)
            player.wait(timeout=30)
            rec.wait(timeout=30)
            cap, _ = read_wav(wav_out)
        except (RuntimeError, subprocess.TimeoutExpired, OSError, wave.Error) as e:
            return {"ok": False, "error": str(e)}
        finally:
            _run(["pactl", "unload-module", mid])  # only the module this run loaded
    meas = latency(cap[0], cap[1])
    if not meas["ok"]:
        return meas
    err = abs(meas["latency_ms"] - delay_ms)
    tol = quantum / RATE * 1000
    return {
        **meas,
        "injected_ms": delay_ms,
        "error_ms": round(err, 3),
        "quantum_ms": round(tol, 3),
        "ok": err <= tol,
    }


# ---------------------------------------------------------------- CLI
def _out(res: dict) -> int:
    print(json.dumps(res))
    return 0 if res.get("ok") else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-audio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen", help="write a synthetic stimulus WAV (mono)")
    g.add_argument("kind", choices=["clicks", "tone"])
    g.add_argument("out", type=Path)
    g.add_argument("--seconds", type=float, default=3.0)
    g.add_argument("--freq", type=float, default=TONE_HZ)
    lt = sub.add_parser("latency", help="delay of capture vs reference click WAV (ms)")
    lt.add_argument("ref", type=Path)
    lt.add_argument("capture", type=Path)
    d = sub.add_parser("discontinuity", help="flag gaps in a captured steady tone WAV")
    d.add_argument("capture", type=Path)
    d.add_argument("--freq", type=float, default=TONE_HZ)
    a2 = sub.add_parser("at02", help="virtual microphone (host PipeWire)")
    a2s = a2.add_subparsers(dest="at02_cmd", required=True)
    a2s.add_parser("setup")
    a2s.add_parser("teardown")
    inj = a2s.add_parser("inject", help="play a WAV into the virtual mic and wait")
    inj.add_argument("wav", type=Path)
    st = a2s.add_parser("selftest", help="recover an injected delay; fail beyond one quantum")
    st.add_argument("--delay-ms", type=float, default=100.0)
    st.add_argument("--quantum", type=int, default=QUANTUM)
    dr = sub.add_parser("dropouts", help="TL-K5 event union of one captured playback")
    rp = sub.add_parser("replay", help="replay a validated DS-REC-R recording")
    rp.add_argument("--manifest", type=Path, required=True)
    rp.add_argument("--out", type=Path)
    from usn import dropouts  # imports this module

    dropouts.add_arguments(dr)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "gen":
            x = clicks(a.seconds) if a.kind == "clicks" else tone(a.seconds, a.freq)
            write_wav(a.out, [x])
            return _out({"ok": True, "wav": str(a.out), "seconds": a.seconds})
        if a.cmd == "latency":
            (r, rr), (c, cr) = read_wav(a.ref), read_wav(a.capture)
            if rr != cr:
                return _out({"ok": False, "error": "sample rate mismatch"})
            return _out(latency(r[0], c[0], rr))
        if a.cmd == "discontinuity":
            c, cr = read_wav(a.capture)
            return _out(discontinuities(c[0], a.freq, cr))
        if a.cmd == "dropouts":
            return _out(dropouts.run(a))
        if a.cmd == "replay":
            from usn.replay import replay

            work = resolve("USN_WORK_DIR")
            out = a.out or work / f"replay-{uuid.uuid4().hex}.json"
            return _out(replay(a.manifest, work, out))
        if a.at02_cmd == "setup":
            return _out(setup())
        if a.at02_cmd == "teardown":
            return _out(teardown())
        if a.at02_cmd == "inject":
            res = setup()
            if res["ok"]:
                p = inject(a.wav)
                res["ok"] = p.wait() == 0
            return _out(res)
        return _out(selftest(a.delay_ms, a.quantum, resolve("USN_WORK_DIR")))
    except PathError as e:
        return fail_json(e)
    except (RuntimeError, OSError, ValueError, wave.Error, subprocess.TimeoutExpired) as e:
        return _out({"ok": False, "error": str(e)})


if __name__ == "__main__":
    sys.exit(main())
