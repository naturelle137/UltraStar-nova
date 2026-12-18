# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-miclab: microphone measurement lab for karaoke mics (SingStar PS2 wired, PS3 wireless).

devices   PipeWire capture sources, their software volume (cubic % and linear factor) and the
          ALSA capture mixer of USB cards: is a ceiling at ~0.52 FS software scaling after a
          hardware clip?
tuner     live terminal tuner (YIN pitch, cents bar, level meter with CLIP warning, hold timer).
session   guided German protocol (step table STEPS): distance series, proximity, loudness,
          plosives, sibilants, breath, handling noise, mouth noise, song, round-trip latency.
          Raw 48 kHz s16 WAVs + manifest.json under $USN_WORK_DIR/miclab/<LABEL>-<UTC>/.
analyze   per-take metrics (clipping ceiling, DC, noise floor, SNR, band levels, bandwidth,
          low-frequency bursts, pitch stability, latency) -> analysis.json + German bericht.md;
          --compare puts two mics side by side.
guide     full German test instructions.

Audio stays in USN_WORK_DIR, never in the repository. Every command ends with one-line JSON.
"""

import argparse
import json
import math
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import threading
import time
import wave
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from usn import audio
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

RATE = audio.RATE
WIN = 2048  # pitch window, ~43 ms at 48 kHz
HOP = 2400  # tuner update, 50 ms = 20 Hz
CEILING = 0.52  # hardware ceiling observed on the owner's SingStar takes (-5.7 dBFS)
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
BANDS = ((50, 150), (150, 500), (500, 2000), (2000, 5000), (5000, 10000))
VOICES = {"low": ("A2", "D3", "A3"), "mid": ("D3", "A3", "D4"), "high": ("A3", "D4", "A4")}
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


class MiclabError(Exception):
    pass


# ---------------------------------------------------------------- notes and pitch
def parse_note(s: str) -> int:
    """'A3', 'F#2', 'Bb3', German 'H3' -> MIDI number (C4 = 60)."""
    m = re.fullmatch(r"\s*([A-Ha-h])([#b]?)(-?\d)\s*", s)
    if not m:
        raise ValueError(f"unknown note name {s!r} (e.g. A3, F#2, Bb3)")
    letter = m[1].upper().replace("H", "B")
    pc = NOTE_NAMES.index(letter) + {"#": 1, "b": -1, "": 0}[m[2]]
    return 12 * (int(m[3]) + 1) + pc


def note_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def midi_hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def hz_midi(hz: float) -> float:
    return 69 + 12 * math.log2(hz / 440.0)


def cents(hz: float, ref_hz: float, any_octave: bool = False) -> float:
    c = 1200 * math.log2(hz / ref_hz)
    return (c + 600) % 1200 - 600 if any_octave else c


def yin(
    x: np.ndarray, rate: int = RATE, fmin: float = 60.0, fmax: float = 1100.0, thresh: float = 0.15
) -> tuple[float | None, float]:
    """YIN f0 of one window -> (Hz or None if unvoiced, aperiodicity 0..1)."""
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    n = x.size
    tmax, tmin = min(int(rate / fmin), n // 2), max(2, int(rate / fmax))
    w = n - tmax
    if w <= tmin or np.sqrt(np.mean(x**2)) < 3e-4:
        return None, 1.0
    nfft = 1 << (n + w).bit_length()
    acf = np.fft.irfft(np.fft.rfft(x, nfft) * np.conj(np.fft.rfft(x[:w], nfft)), nfft)[: tmax + 1]
    cs = np.concatenate([[0.0], np.cumsum(x**2)])
    taus = np.arange(tmax + 1)
    d = cs[w] + (cs[taus + w] - cs[taus]) - 2 * acf
    d[0] = 0.0
    cm = np.ones_like(d)
    run = np.cumsum(d[1:])
    cm[1:] = d[1:] * taus[1:] / np.where(run > 0, run, 1e-12)
    below = np.nonzero(cm[tmin:tmax] < thresh)[0]
    if below.size:
        t = tmin + below[0]
        while t + 1 < tmax and cm[t + 1] < cm[t]:
            t += 1
    else:
        t = tmin + int(np.argmin(cm[tmin:tmax]))
        if cm[t] >= 0.35:
            return None, float(cm[t])
    if 0 < t < tmax:  # parabolic interpolation
        a, b, c = cm[t - 1], cm[t], cm[t + 1]
        den = a - 2 * b + c
        t = t + (0.5 * (a - c) / den if den > 0 else 0.0)
    return rate / t, float(cm[int(round(t))])


def pitch_track(x: np.ndarray, rate: int = RATE, hop: int = 1024) -> np.ndarray:
    """f0 per hop (NaN = unvoiced)."""
    out = [yin(x[i : i + WIN], rate)[0] for i in range(0, max(0, x.size - WIN), hop)]
    return np.array([np.nan if f is None else f for f in out])


# ---------------------------------------------------------------- tuner (pure parts)
def _c(s: str, code: str, color: bool) -> str:
    return f"\x1b[{code}m{s}\x1b[0m" if color else s


def zone(c: float | None, tol: float) -> str:
    if c is None:
        return "none"
    return "green" if abs(c) <= tol else "yellow" if abs(c) <= 2 * tol else "red"


def render_bar(
    c: float | None, tol: float = 50, width: int = 41, span: float = 200, color: bool = False
) -> str:
    """Horizontal cents bar -span..+span; '=' tolerance zone, '|' centre, '●' detected pitch."""
    step = 2 * span / (width - 1)
    cells = []
    for i in range(width):
        v = -span + i * step
        ch = "|" if i == width // 2 else "=" if abs(v) <= tol else "·"
        cells.append(_c(ch, "32", color) if abs(v) <= tol else ch)
    if c is not None:
        if c < -span:
            cells[0] = "<"
        elif c > span:
            cells[-1] = ">"
        else:
            cells[round((c + span) / step)] = _c(
                "●", {"green": "1;32", "yellow": "1;33"}.get(zone(c, tol), "1;31"), color
            )
    return f"-{span:.0f} [" + "".join(cells) + f"] +{span:.0f}"


def render_level(peak: float, width: int = 24, color: bool = False) -> str:
    db = 20 * math.log10(max(peak, 1e-6))
    n = round(width * min(1.0, max(0.0, (db + 60) / 60)))
    return (
        "["
        + _c("█" * n, "33" if db > -6 else "32", color)
        + "░" * (width - n)
        + f"] {db:6.1f} dBFS"
    )


def clip_flag(block: np.ndarray, ceiling: float = CEILING) -> str:
    """'' or a German warning: full scale, or close to the observed hardware ceiling."""
    peak = float(np.max(np.abs(block))) if block.size else 0.0
    if peak >= 0.98:
        return "CLIP (Vollaussteuerung)"
    if ceiling and peak >= ceiling * 0.97 and np.count_nonzero(np.abs(block) >= peak * 0.99) >= 8:
        return f"CLIP? (Grenze {ceiling:.2f})"
    return ""


class Tuner:
    """Pitch/cents/hold state over consecutive capture blocks (no device access)."""

    def __init__(
        self,
        note: int | None = None,
        tol: float = 50,
        any_octave: bool = False,
        rate: int = RATE,
        ceiling: float = CEILING,
    ):
        self.note, self.tol, self.any_octave, self.rate, self.ceiling = (
            note,
            tol,
            any_octave,
            rate,
            ceiling,
        )
        self.buf = np.zeros(WIN, dtype=np.float32)
        self.t = self.held = self.best = self.in_tol = self.gap = self.voiced_t = 0.0
        self.last_note: int | None = None
        self.cents_log: list[float] = []
        self.clips = 0

    def update(self, block: np.ndarray) -> dict:
        dt = block.size / self.rate
        self.t += dt
        self.buf = np.concatenate([self.buf, block])[-WIN:]
        hz, _ = yin(self.buf, self.rate)
        r = {"t": self.t, "hz": hz, "note": None, "target": self.note, "cents": None}
        if hz is not None:
            self.voiced_t += dt
            tgt = self.note if self.note is not None else round(hz_midi(hz))
            if self.note is None:
                c = cents(hz, midi_hz(tgt))
            else:
                c = cents(hz, midi_hz(tgt), self.any_octave)
            r.update(note=round(hz_midi(hz)), target=tgt, cents=c)
            self.cents_log.append(c)
            ok = abs(c) <= self.tol and (
                self.note is not None or tgt == self.last_note or self.held == 0
            )
            self.last_note = tgt
            if ok:
                self.held += dt
                self.in_tol += dt
            else:
                self.held = 0.0
            self.gap = 0.0
        else:
            self.gap += dt
            if self.gap > 0.15:
                self.held = 0.0
        self.best = max(self.best, self.held)
        r["peak"] = float(np.max(np.abs(block))) if block.size else 0.0
        r["clip"] = clip_flag(block, self.ceiling)
        self.clips += bool(r["clip"])
        r["held"], r["best"], r["zone"] = self.held, self.best, zone(r["cents"], self.tol)
        return r

    def summary(self) -> dict:
        c = np.array(self.cents_log)
        med = float(np.median(c)) if c.size else None
        return {
            "seconds": round(self.t, 2),
            "voiced_s": round(self.voiced_t, 2),
            "in_tolerance_s": round(self.in_tol, 2),
            "best_hold_s": round(self.best, 2),
            "median_cents": None if med is None else round(med, 1),
            "median_abs_cents": round(float(np.median(np.abs(c))), 1) if c.size else None,
            "stability_cents": round(float(np.median(np.abs(c - med))), 1) if c.size else None,
            "clip_updates": self.clips,
        }


def render_tuner(r: dict, tol: float, any_octave: bool = False, color: bool = False) -> list[str]:
    tgt = r.get("target")
    if tgt is None:
        head = "Ziel:   (nächster Halbton)"
    else:
        head = f"Ziel:   {note_name(tgt):4s} {midi_hz(tgt):7.1f} Hz" + (
            "   (jede Oktave zählt)" if any_octave else ""
        )
    c, hz = r.get("cents"), r.get("hz")
    if c is None or hz is None:
        tone = "Ton:    –  (kein Ton erkannt)"
    else:
        z = zone(c, tol)
        hint = "✓ passt" if z == "green" else "zu hoch ↑" if c > 0 else "zu tief ↓"
        col = {"green": "1;32", "yellow": "1;33"}.get(z, "1;31")
        tone = f"Ton:    {note_name(r['note']):4s} {hz:7.1f} Hz  {c:+5.0f} ct  " + _c(
            hint, col, color
        )
    clip = _c(" " + r["clip"], "1;41;97", color) if r.get("clip") else ""
    return [
        head,
        tone,
        render_bar(c, tol, color=color),
        "Pegel:  " + render_level(r.get("peak", 0.0), color=color) + clip,
        f"gehalten: {r.get('held', 0.0):4.1f} s   (bester Wert: {r.get('best', 0.0):4.1f} s)",
    ]


class Screen:
    """Redraws a block of lines in place (plain ANSI)."""

    def __init__(self, out=sys.stdout):
        self.out, self.n = out, 0

    def draw(self, lines: list[str]) -> None:
        s = f"\x1b[{self.n}F" if self.n else ""
        s += "".join(f"\x1b[2K{ln}\n" for ln in lines)
        self.out.write(s)
        self.out.flush()
        self.n = len(lines)

    def done(self) -> None:
        self.n = 0


# ---------------------------------------------------------------- PipeWire glue
def _run(cmd: list[str], timeout: float = 10) -> subprocess.CompletedProcess:
    env = {**os.environ, "LC_ALL": "C.UTF-8"}
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)


def capture_cmd(target: str | None = None, channels: int = 1, monitor: bool = False) -> list[str]:
    """Raw s16 capture to stdout: pw-cat if present, else parec."""
    if shutil.which("pw-cat"):
        cmd = [
            "pw-cat",
            "--record",
            "--raw",
            "--rate",
            str(RATE),
            "--channels",
            str(channels),
            "--format",
            "s16",
            "--latency",
            "10ms",
        ]
        if target:
            cmd += ["--target", target]
        if monitor:
            cmd += ["-P", "stream.capture.sink=true"]
        return cmd + ["-"]
    if shutil.which("parec"):
        cmd = [
            "parec",
            "--raw",
            f"--rate={RATE}",
            f"--channels={channels}",
            "--format=s16le",
            "--latency-msec=10",
        ]
        return cmd + (
            [f"--device={target}.monitor" if monitor else f"--device={target}"] if target else []
        )
    raise MiclabError("weder pw-cat noch parec gefunden (PipeWire nötig)")


class Capture:
    """Context manager around a raw capture process; read(n) -> float32 (n, channels).

    A target "<sink>.monitor" records that sink's monitor. Raises MiclabError when the process
    ends or no data arrives for `stall_s` (unplugged mic, wrong node).
    """

    def __init__(
        self,
        target: str | None = None,
        channels: int = 1,
        monitor: bool = False,
        stall_s: float = 3.0,
    ):
        if target and target.endswith(".monitor") and shutil.which("pw-cat"):
            target, monitor = target.removesuffix(".monitor"), True
        self.channels, self.stall_s, self.carry = channels, stall_s, b""
        self.proc = subprocess.Popen(
            capture_cmd(target, channels, monitor),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            process_group=0,  # Ctrl-C reaches only us; we stop it
        )
        self.fd = self.proc.stdout.fileno()

    def _fail(self, why: str) -> MiclabError:
        err = b""
        if self.proc.poll() is not None:
            err = self.proc.stderr.read() or b""
        tail = err.decode(errors="replace").strip().splitlines()[-1:] or [""]
        return MiclabError(f"{why} {tail[0]}".strip())

    def read(self, n: int) -> np.ndarray:
        want = n * 2 * self.channels
        buf = self.carry
        while len(buf) < want:
            if not select.select([self.fd], [], [], self.stall_s)[0]:
                raise self._fail(
                    "Mikrofon liefert keine Daten (ausgesteckt, stumm oder falsche Quelle?)."
                )
            chunk = os.read(self.fd, want - len(buf))
            if not chunk:
                raise self._fail("Aufnahmeprozess beendet.")
            buf += chunk
        self.carry = buf[want:]
        x = np.frombuffer(buf[:want], dtype="<i2").astype(np.float32) / 32768
        return x.reshape(-1, self.channels)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.proc.send_signal(signal.SIGINT)
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        return False


def _stop(p: subprocess.Popen) -> None:
    """End a helper process that may still run (no orphaned pw-cat)."""
    if p.poll() is None:
        p.kill()
        p.wait(timeout=5)


def play_raw(x: np.ndarray, target: str | None = None) -> subprocess.Popen:
    """Play mono float samples on the default (or target) output via pw-cat stdin (non-blocking)."""
    cmd = (
        ["pw-cat", "--playback", "--raw", "--rate", str(RATE), "--channels", "1", "--format", "s16"]
        + (["--target", target] if target else [])
        + ["-"]
    )
    p = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        process_group=0,  # Ctrl-C reaches only us; we stop it
    )
    pcm = np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tobytes()

    def feed() -> None:  # in a thread: a blocking pipe write must not stall a running capture
        try:
            p.stdin.write(pcm)
            p.stdin.close()
        except OSError:
            pass

    threading.Thread(target=feed, daemon=True).start()
    return p


def sources(include_monitors: bool = False) -> list[dict]:
    """Capture sources with software volume (pactl JSON, fallback pw-dump)."""
    out = []
    try:
        r = _run(["pactl", "--format=json", "list", "sources"])
        data = json.loads(r.stdout)
        for s in data:
            if not include_monitors and (s.get("monitor_of") or s["name"].endswith(".monitor")):
                continue
            vols = [v["value"] / 65536 for v in s.get("volume", {}).values()]
            p = s.get("properties", {})
            out.append(
                {
                    "name": s["name"],
                    "description": s.get("description", ""),
                    "mute": s.get("mute", False),
                    "cubic": vols,
                    "card": p.get("alsa.card"),
                    "bus": p.get("device.bus"),
                    "rate_format": s.get("sample_specification", ""),
                }
            )
        return out
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        pass
    try:  # pw-dump: channelVolumes are linear
        for o in json.loads(_run(["pw-dump"], timeout=20).stdout):
            info = o.get("info") or {}
            props = info.get("props") or {}
            if props.get("media.class") != "Audio/Source":
                continue
            lin = next(
                (
                    pp.get("channelVolumes")
                    for pp in (info.get("params") or {}).get("Props", [])
                    if pp.get("channelVolumes")
                ),
                [1.0],
            )
            out.append(
                {
                    "name": props.get("node.name"),
                    "description": props.get("node.description", ""),
                    "mute": False,
                    "cubic": [v ** (1 / 3) for v in lin],
                    "card": props.get("alsa.card") or props.get("api.alsa.card"),
                    "bus": props.get("device.bus"),
                    "rate_format": "",
                }
            )
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return out


def default_node(kind: str) -> str | None:
    try:
        r = _run(["pactl", f"get-default-{kind}"])
        return r.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def source_info(name: str | None) -> dict:
    name = name or default_node("source")
    s = next((s for s in sources(True) if s["name"] == name), None)
    if s is None:
        return {"name": name}
    return {**s, **volume_view(s["cubic"])}


def volume_view(cubic: list[float]) -> dict:
    c = max(cubic) if cubic else 1.0
    return {
        "volume_percent": round(100 * c, 1),
        "linear_factor": round(c**3, 4),
        "volume_db": round(60 * math.log10(c), 2) if c > 0 else None,
    }


def mixer_controls(card: str) -> list[dict]:
    """ALSA simple controls with capture capability of one card (amixer -c N)."""
    try:
        txt = _run(["amixer", "-c", str(card)]).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    out = []
    for blk in re.split(r"(?m)^Simple mixer control ", txt)[1:]:
        name = blk.split("\n", 1)[0].strip()
        if "capture" not in blk.lower():
            continue
        lim = re.search(r"Limits:.*?(-?\d+) - (-?\d+)", blk)
        vals = re.findall(
            r"(?m)^\s+[\w ]+: (?:Capture )?(-?\d+) \[(\d+)%\]"
            r"(?: \[(-?[\d.]+)dB\])?(?: \[(on|off)\])?",
            blk,
        )
        out.append(
            {
                "control": name,
                "limits": [int(lim[1]), int(lim[2])] if lim else None,
                "values": [
                    {
                        "raw": int(v),
                        "percent": int(p),
                        "db": float(d) if d else None,
                        "switch": sw or None,
                    }
                    for v, p, d, sw in vals
                ],
            }
        )
    return out


def device_hints(src: dict) -> list[str]:
    v = volume_view(src["cubic"])
    hints = []
    lin = v["linear_factor"]
    if v["volume_percent"] < 99.5:
        hints.append(
            f"Software-Pegel {v['volume_percent']} % = Faktor {lin:.2f} ({v['volume_db']} dB). "
            "Ein Hardware-Clip vor dieser Skalierung erscheint in der Aufnahme als Grenze bei "
            f"{lin:.2f} FS statt 1,0."
        )
        if abs(lin - CEILING) < 0.04:
            hints.append(
                f"Das erklärt die beobachtete Grenze bei ~{CEILING} FS: das Mikro clippt in der "
                "Hardware, die Software skaliert danach nur herunter."
            )
        hints.append(f"Zum Messen auf 100 % stellen: pactl set-source-volume {src['name']} 100%")
    elif src.get("bus") == "usb":
        hints.append("Software-Pegel 100 %: eine Grenze unter 1,0 FS kommt aus Mikro/Adapter.")
    if src.get("mute"):
        hints.append("Quelle ist stummgeschaltet.")
    return hints


# ---------------------------------------------------------------- signal metrics
def db(v: float) -> float | None:
    return round(20 * math.log10(v), 2) if v > 0 else None


def clip_stats(
    x: np.ndarray,
    rate: int = RATE,
    band: float = 0.03,
    ratio_min: float = 4.0,
    min_frac: float = 5e-4,
) -> dict:
    """Clipping per polarity by amplitude pile-up at the top.

    For each polarity the samples within `band` (relative) below the peak are compared with the
    next band below. A steady unclipped sine gives a ratio of ~2.4 (arcsine density), varying
    voice less; a hard or drooping ceiling piles up far above that. Plateaus = runs of samples in
    the top band (droop included).
    """
    x = np.asarray(x, dtype=np.float64)
    n = max(x.size, 1)
    res: dict = {
        "clipped": False,
        "fraction": 0.0,
        "fullscale_samples": int(np.count_nonzero(np.abs(x) >= 0.999)),
    }
    runs: list[int] = []
    for name, sgn in (("pos", 1), ("neg", -1)):
        v = x * sgn
        peak = float(v.max()) if v.size else 0.0
        if peak < 0.05:
            res[name] = {"peak": round(peak, 4), "ceiling": None}
            continue
        top_mask = v >= peak * (1 - band)
        top = int(np.count_nonzero(top_mask))
        nxt = int(np.count_nonzero((v >= peak * (1 - 2 * band)) & ~top_mask))
        ratio = top / max(nxt, 1)
        hit = ratio >= ratio_min and top / n >= min_frac
        res[name] = {
            "peak": round(peak, 4),
            "pileup_ratio": round(ratio, 2),
            "ceiling": round(peak, 4) if hit else None,
            "ceiling_dbfs": db(peak) if hit else None,
        }
        if hit:
            res["clipped"] = True
            res["fraction"] += top / n
            m = np.concatenate([[0], top_mask.astype(np.int8), [0]])
            e = np.diff(m)
            runs += list(np.nonzero(e == -1)[0] - np.nonzero(e == 1)[0])
    res["fraction"] = round(res["fraction"], 5)
    if runs:
        r = np.array(runs) / rate * 1000
        res["plateau_ms"] = {
            "p50": round(float(np.percentile(r, 50)), 3),
            "p90": round(float(np.percentile(r, 90)), 3),
            "max": round(float(r.max()), 3),
            "count": len(runs),
        }
    return res


def psd(x: np.ndarray, rate: int = RATE, nfft: int = 4096) -> tuple[np.ndarray, np.ndarray]:
    """Welch-style mean power spectrum (Hann, 50 % overlap)."""
    x = np.asarray(x, dtype=np.float64)
    if x.size < nfft:
        x = np.pad(x, (0, nfft - x.size))
    w = np.hanning(nfft)
    frames = np.lib.stride_tricks.sliding_window_view(x, nfft)[:: nfft // 2]
    p = np.mean(np.abs(np.fft.rfft(frames * w, axis=1)) ** 2, axis=0)
    return np.fft.rfftfreq(nfft, 1 / rate), p


def band_levels(x: np.ndarray, rate: int = RATE) -> dict:
    """Energy per band relative to the 50 Hz..10 kHz total (dB)."""
    f, p = psd(x, rate)
    tot = p[(f >= BANDS[0][0]) & (f < BANDS[-1][1])].sum()
    return {
        f"{lo}-{hi}": db(math.sqrt(p[(f >= lo) & (f < hi)].sum() / tot)) if tot > 0 else None
        for lo, hi in BANDS
    }


def bandwidth(x: np.ndarray, rate: int = RATE, drop_db: float = 30) -> list[float] | None:
    """[lo, hi] Hz where the smoothed spectrum stays within drop_db of its maximum."""
    f, p = psd(x, rate)
    k = 9
    ps = np.convolve(p, np.ones(k) / k, mode="same")
    sel = (f >= 40) & (f <= 20000)
    if not ps[sel].any():
        return None
    pdb = 10 * np.log10(np.maximum(ps, 1e-20))
    ok = sel & (pdb >= pdb[sel].max() - drop_db)
    idx = np.nonzero(ok)[0]
    return [round(float(f[idx[0]]), 0), round(float(f[idx[-1]]), 0)]


def block_rms(x: np.ndarray, rate: int = RATE, ms: float = 20) -> np.ndarray:
    b = max(1, round(rate * ms / 1000))
    n = x.size // b
    return np.sqrt(np.mean(x[: n * b].reshape(n, b).astype(np.float64) ** 2, axis=1))


def lf_bursts(
    x: np.ndarray, rate: int = RATE, floor_db: float | None = None, share: float = 0.5
) -> int:
    """Count bursts of 20 ms blocks where < 150 Hz carries >= `share` of the energy."""
    if x.size < rate // 10:
        return 0
    lf = sosfiltfilt(butter(4, 150, "low", fs=rate, output="sos"), x.astype(np.float64))
    tot, low = block_rms(x, rate), block_rms(lf, rate)
    gate = 10 ** ((floor_db + 15 if floor_db is not None else -45) / 20)
    hit = (tot >= gate) & (low**2 >= share * tot**2)
    return int(np.count_nonzero(np.diff(np.concatenate([[0], hit.astype(np.int8)])) == 1))


def pitch_summary(x: np.ndarray, rate: int = RATE, target: int | None = None) -> dict:
    f = pitch_track(x, rate)
    v = f[~np.isnan(f)]
    res: dict = {"voiced_pct": round(100 * v.size / max(f.size, 1), 1)}
    if v.size:
        if target is not None:
            c = np.array([cents(h, midi_hz(target), True) for h in v])
        else:
            m = np.array([hz_midi(h) for h in v])
            c = 100 * (m - np.median(m))
        med = float(np.median(c))
        res.update(
            median_hz=round(float(np.median(v)), 2),
            median_cents=round(med, 1),
            stability_cents=round(float(np.median(np.abs(c - med))), 1),
        )
    return res


def click_latency(mic: np.ndarray, ref: np.ndarray, rate: int = RATE, max_ms: float = 450) -> dict:
    """Round-trip latency per click: ref onsets (audio.onsets) vs first strong mic onset after."""
    ref, mic = np.asarray(ref, dtype=np.float64), np.asarray(mic, dtype=np.float64)
    pr = np.max(np.abs(ref)) if ref.size else 0.0
    if pr <= 0:
        return {"ok": False, "error": "Referenzspur leer"}
    t_ref = audio.onsets(list(ref / pr), rate, threshold=0.3, hold_s=0.2)
    mic = mic - np.median(mic)
    hits = []
    win = round(max_ms / 1000 * rate)
    for t in t_ref:
        a = round(t * rate)
        seg = np.abs(mic[a : a + win])
        if seg.size < win // 2:
            continue
        noise = np.median(np.abs(mic[max(0, a - win // 4) : a])) if a > 0 else 0.0
        pk = seg.max()
        if pk < 4 * noise + 1e-4:
            continue
        i = int(np.argmax(seg >= 0.3 * pk))
        hits.append((t, i / rate * 1000))
    if len(hits) < 3:
        return {
            "ok": False,
            "error": f"zu wenige Klicks erkannt ({len(hits)}/{len(t_ref)})",
            "clicks": len(t_ref),
            "found": len(hits),
        }
    t, lat = np.array(hits).T
    q1, q3 = np.percentile(lat, [25, 75])
    return {
        "ok": True,
        "clicks": len(t_ref),
        "found": len(hits),
        "median_ms": round(float(np.median(lat)), 2),
        "std_ms": round(float(np.std(lat)), 2),
        "iqr_ms": round(float(q3 - q1), 2),
        "min_ms": round(float(lat.min()), 2),
        "max_ms": round(float(lat.max()), 2),
        "drift_ms_per_min": round(float(np.polyfit(t, lat, 1)[0] * 60), 3),
    }


# ---------------------------------------------------------------- WAV I/O (numpy)
def write_wav(path: Path, x: np.ndarray, rate: int = RATE) -> None:
    x = np.asarray(x, dtype=np.float32)
    x = x.reshape(-1, 1) if x.ndim == 1 else x
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tobytes())


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """-> (frames x channels float32, rate); 16-bit PCM only (as audio.read_wav)."""
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("only 16-bit PCM WAV supported")
        nch, rate = w.getnchannels(), w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
    return x.reshape(-1, nch), rate


def _write_json(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _utc() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- session protocol
@dataclass(frozen=True)
class Step:
    id: str
    title: str
    seconds: float
    text: str
    distances: tuple = (None,)  # cm from lips to mic basket; None = preferred distance
    variants: tuple = (("", ""),)  # (slug, German instruction addition)
    notes: str = ""  # "" none, "all" every voice note, "mid" middle voice note
    tuner: bool = False
    latency: bool = False


STEPS = (
    Step(
        "S0",
        "Raumruhe",
        10,
        "Mikro ruhig 10 cm vor den Mund halten. Nicht sprechen, leise "
        "durch die Nase atmen, nichts bewegen. Gemessen wird das Grundrauschen.",
        (10,),
    ),
    Step(
        "S1",
        "Abstandsreihe",
        4,
        "Ein gleichmäßiges „aaa“ auf dem Zielton singen und halten, "
        "normale Lautstärke. Der Balken zeigt, ob du den Ton triffst (grün = passt).",
        (30, 20, 10, 5, 2, 0),
        notes="all",
        tuner=True,
    ),
    Step(
        "S2",
        "Abstandsfahrt",
        12,
        "„aaa“ auf dem Zielton halten und dabei das Mikro langsam "
        "von 30 cm bis an den Mund führen (6 s) und wieder zurück auf 30 cm (6 s).",
        notes="mid",
        tuner=True,
    ),
    Step(
        "S3",
        "Lautstärke",
        4,
        "Ein „aaa“ in bequemer Tonhöhe halten.",
        (5, 0),
        (
            ("leise", "Ganz leise, fast gehaucht."),
            ("normal", "Normale Lautstärke."),
            ("laut", "Laut, wie beim Mitsingen im Refrain."),
            ("sehrlaut", "So laut du kannst, ohne zu schreien."),
        ),
    ),
    Step(
        "S4",
        "Plosive",
        8,
        "Langsam sprechen: „Papa, Baby, Puppe, Tante, Kakao, Bauch“.",
        (5, 0),
        (("normal", "Normal betont."), ("betont", "Die P, B, T, K stark betonen.")),
    ),
    Step(
        "S5", "Zischlaute", 8, "Deutlich sprechen: „Sissi, Zischen, Schatz, Fisch, Tasse“.", (5, 0)
    ),
    Step(
        "S6",
        "Atmen",
        8,
        "Viermal hörbar ein- und ausatmen, wie zwischen zwei Gesangszeilen.",
        (5, 0),
    ),
    Step(
        "S7",
        "Körperschall",
        8,
        "Nicht sprechen.",
        (None,),
        (
            ("tippen", "Mit dem Finger mehrmals auf das Mikrofongehäuse tippen."),
            (
                "kabel",
                "Kabelmikro: am Kabel reiben und es schütteln. Funkmikro: das Mikro leicht "
                "schütteln.",
            ),
            ("bart", "Das Mikro über Bart, Kinn und Wange reiben."),
            ("griff", "Das Mikro mehrmals umgreifen, von einer Hand in die andere."),
        ),
    ),
    Step(
        "S8",
        "Mundgeräusche",
        6,
        "Mikro 5 cm vor dem Mund.",
        (5,),
        (
            ("schmatzen", "Mehrmals mit den Lippen schmatzen."),
            ("schnalzen", "Mehrmals mit der Zunge schnalzen."),
        ),
    ),
    Step(
        "S9",
        "Gesang",
        25,
        "Ein kurzes bekanntes Lied singen (z. B. „Alle meine Entchen“), "
        "normale Lautstärke, Mikro so halten, wie du es beim Karaoke halten würdest.",
        tuner=True,
    ),
    Step(
        "L1",
        "Latenz",
        12,
        "Mikro 1–2 cm vor EINEN Lautsprecher des PCs halten und ruhig "
        "halten. Der PC spielt Klicks ab. Leise sein. Lautstärke am PC mittel.",
        (1,),
        latency=True,
    ),
)


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_#-]+", "", s.replace("#", "is"))


def plan(voice: str = "low", only: set[str] | None = None) -> list[dict]:
    """Expand STEPS into the ordered list of takes (one WAV each)."""
    notes = VOICES[voice]
    takes = []
    for st in STEPS:
        if only and st.id not in only:
            continue
        nl = notes if st.notes == "all" else (notes[1],) if st.notes == "mid" else (None,)
        for note in nl:
            for d in st.distances:
                for slug, vtext in st.variants:
                    parts = [st.id, note and _slug(note), d is not None and f"{d}cm", slug]
                    key = "-".join(str(p) for p in parts if p)
                    dist = (
                        "Abstand: nach Gefühl, wie beim Singen"
                        if d is None
                        else "Abstand: Mikro berührt die Lippen"
                        if d == 0
                        else f"Abstand: {d} cm vom Mund bis zum Mikrofonkorb"
                    )
                    if st.id in ("S2", "L1"):
                        dist = ""
                    text = " ".join(p for p in (st.text, vtext) if p)
                    if note:
                        text += f" Zielton: {note} ({midi_hz(parse_note(note)):.0f} Hz)."
                    takes.append(
                        {
                            "key": key,
                            "step": st.id,
                            "title": st.title,
                            "seconds": st.seconds,
                            "distance_cm": d,
                            "variant": slug or None,
                            "note": note,
                            "instruction": text,
                            "distance_text": dist,
                            "tuner": st.tuner,
                            "latency": st.latency,
                        }
                    )
    return takes


def _key_ready() -> str:
    try:
        return input().strip().lower()
    except EOFError:
        return "q"


def _countdown(cap: Capture, seconds: int = 3) -> None:
    scr = Screen()
    for k in range(seconds, 0, -1):
        t0 = time.monotonic()
        while time.monotonic() - t0 < 1.0:
            blk = cap.read(HOP)[:, 0]
            scr.draw(
                [
                    f"  … {k}",
                    "Pegel:  "
                    + render_level(float(np.max(np.abs(blk))) if blk.size else 0.0, color=COLOR),
                ]
            )
    scr.draw(["  ● Aufnahme läuft", ""])


def record_take(take: dict, target: str | None, ceiling: float) -> tuple[np.ndarray, dict]:
    """Record one take live (tuner or level view) -> (mono samples, live summary)."""
    note = parse_note(take["note"]) if take["note"] else None
    tun = Tuner(note, 50, True, ceiling=ceiling)
    out = []
    with Capture(target) as cap:
        _countdown(cap)
        scr = Screen()
        need = round(take["seconds"] * RATE)
        got = 0
        while got < need:
            blk = cap.read(min(HOP, need - got))[:, 0]
            out.append(blk)
            got += blk.size
            r = tun.update(blk)
            rest = f"noch {(need - got) / RATE:4.1f} s"
            if take["tuner"]:
                scr.draw(render_tuner(r, 50, True, COLOR) + [rest])
            else:
                clip = _c(" " + r["clip"], "1;41;97", COLOR) if r["clip"] else ""
                scr.draw(["Pegel:  " + render_level(r["peak"], color=COLOR) + clip, rest])
    return np.concatenate(out), tun.summary()


def _ports(node: str, kind: str) -> list[str]:
    r = _run(["pw-link", "-o" if kind == "out" else "-i"])
    return sorted(p for p in r.stdout.split("\n") if p.startswith(node + ":"))


def record_latency(take: dict, target: str | None) -> tuple[np.ndarray, dict]:
    """Click train on the default output while recording mic (L) and output monitor (R) in one
    stream through a private null sink, so both share one graph clock."""
    src = target or default_node("source")
    sink = default_node("sink")
    sec = take["seconds"]
    ref = np.array(audio.clicks(sec, period_s=0.5), dtype=np.float32) * 0.5
    name = f"usn_miclab_{os.getpid()}"
    mid, err = audio._load(name, 2)
    if mid is None:
        raise MiclabError(f"Null-Sink nicht ladbar: {err}")
    try:
        mic_p = [p for p in _ports(src, "out") if ":capture_" in p or ":monitor_" in p]
        mon_p = [p for p in _ports(sink, "out") if ":monitor_" in p]
        sink_in = _ports(name, "in")
        if not (mic_p and mon_p and len(sink_in) >= 2):
            raise MiclabError(f"Ports nicht gefunden (Mikro {src}, Ausgang {sink})")
        for a, b in ((mic_p[0], sink_in[0]), (mon_p[0], sink_in[1])):
            if _run(["pw-link", a, b]).returncode:
                raise MiclabError(f"pw-link {a} -> {b} fehlgeschlagen")
        time.sleep(0.3)
        with Capture(name, channels=2, monitor=True) as cap:
            cap.read(RATE // 2)
            player = play_raw(ref, sink)
            try:
                x = cap.read(round((sec + 1.0) * RATE))
                player.wait(timeout=30)
            finally:
                _stop(player)
    finally:
        _run(["pactl", "unload-module", mid])
    res = click_latency(x[:, 0], x[:, 1])
    res.update(method="graph", source=src, sink=sink)
    return x, res


def _session_dir(label: str, out: Path | None, new: bool, work: Path | None) -> Path:
    if out:
        if out.resolve().is_relative_to(REPO_ROOT):
            raise MiclabError("--out liegt im Repository; Audio gehört nach $USN_WORK_DIR")
        return out
    root = (work or resolve("USN_WORK_DIR")) / "miclab"
    olds = sorted(p for p in root.glob(f"{label}-*") if (p / "manifest.json").exists())
    if olds and not new:
        return olds[-1]
    return root / f"{label}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"


def session(
    label: str,
    target: str | None = None,
    out: Path | None = None,
    only: set[str] | None = None,
    voice: str = "low",
    redo: bool = False,
    new: bool = False,
    ceiling: float = CEILING,
    work: Path | None = None,
) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", label):
        raise MiclabError("--mic: nur Buchstaben, Ziffern, - und _ (z. B. ps2, ps3, ps2-schaum)")
    d = _session_dir(label, out, new, work)
    mf = d / "manifest.json"
    man = (
        json.loads(mf.read_text())
        if mf.exists()
        else {
            "schema": "usn.miclab/0",
            "mic": label,
            "created_utc": _utc(),
            "voice": voice,
            "rate": RATE,
            "takes": {},
        }
    )
    man["device"] = {
        "target": target,
        "source": source_info(target),
        "sink": default_node("sink"),
        "checked_utc": _utc(),
    }
    _write_json(mf, man)
    takes = plan(man.get("voice", voice), only)
    print(
        f"Sitzung: {d}\nMikro: {label}   Quelle: {man['device']['source'].get('name')}   "
        f"Software-Pegel: {man['device']['source'].get('volume_percent', '?')} %\n"
    )
    done = skipped = 0
    for i, tk in enumerate(takes, 1):
        wav = d / f"{tk['key']}.wav"
        if tk["key"] in man["takes"] and wav.exists() and not redo:
            skipped += 1
            continue
        while True:
            print(_c(f"── {i}/{len(takes)}  {tk['step']} {tk['title']}  [{tk['key']}]", "1", COLOR))
            print(tk["instruction"])
            if tk["distance_text"]:
                print(_c(tk["distance_text"], "1;36", COLOR))
            print(
                f"Dauer: {tk['seconds']:.0f} s.  Enter = Start"
                + ("  t = Zielton anhören" if tk["note"] else "")
                + "  s = überspringen  q = beenden"
            )
            k = _key_ready()
            if k == "q":
                return _session_result(d, man, takes, done, skipped, stopped=True)
            if k == "s":
                break
            if k == "t" and tk["note"]:
                f = midi_hz(parse_note(tk["note"]))
                tt = np.arange(round(1.5 * RATE)) / RATE
                tone = play_raw(
                    (0.3 * np.sin(2 * np.pi * f * tt) * np.minimum(1, (1.5 - tt) * 8)).astype(
                        np.float32
                    )
                )
                try:
                    tone.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
                finally:
                    _stop(tone)
                continue
            t0 = _utc()
            if tk["latency"]:
                x, live = record_latency(tk, target)
                ch = 2
            else:
                x, live = record_take(tk, target, ceiling)
                ch = 1
            write_wav(wav, x)
            mono = x[:, 0] if x.ndim == 2 else x
            peak = float(np.max(np.abs(mono))) if mono.size else 0.0
            cs = clip_stats(mono)
            man["takes"][tk["key"]] = {
                **{
                    k2: tk[k2]
                    for k2 in (
                        "step",
                        "title",
                        "instruction",
                        "distance_cm",
                        "variant",
                        "note",
                        "seconds",
                        "tuner",
                        "latency",
                    )
                },
                "file": wav.name,
                "channels": ch,
                "started_utc": t0,
                "ended_utc": _utc(),
                "peak_dbfs": db(peak),
                "clipped": cs["clipped"],
                "live": live,
            }
            _write_json(mf, man)
            done += 1
            msg = f"Gespeichert. Spitze {_f(db(peak))} dBFS"
            if cs["clipped"]:
                msg += _c(f"  – CLIPPING {100 * cs['fraction']:.1f} %", "1;31", COLOR)
            if tk["latency"]:
                msg += (
                    f"  Latenz {live.get('median_ms')} ms (±{live.get('std_ms')})"
                    if live.get("ok")
                    else f"  Latenz: {live.get('error')}"
                )
            print(msg + "   Enter = weiter, w = wiederholen")
            if _key_ready() != "w":
                break
    return _session_result(d, man, takes, done, skipped)


def _session_result(
    d: Path, man: dict, takes: list, done: int, skipped: int, stopped: bool = False
) -> dict:
    pending = [t["key"] for t in takes if t["key"] not in man["takes"]]
    return {
        "ok": True,
        "dir": str(d),
        "recorded": done,
        "skipped_existing": skipped,
        "pending": len(pending),
        "stopped": stopped,
    }


# ---------------------------------------------------------------- analysis
def take_metrics(x: np.ndarray, rate: int, meta: dict, floor_db: float | None) -> dict:
    mono = x[:, 0].astype(np.float64)
    peak = float(np.max(np.abs(mono))) if mono.size else 0.0
    br = block_rms(mono, rate)
    m = {
        "seconds": round(mono.size / rate, 2),
        "peak_dbfs": db(peak),
        "rms_dbfs": db(float(np.sqrt(np.mean(mono**2)))) if mono.size else None,
        "active_dbfs": db(float(np.percentile(br, 90))) if br.size else None,
        "dc_offset": round(float(mono.mean()), 5) if mono.size else None,
        "clip": clip_stats(mono, rate),
        "bands_rel_db": band_levels(mono, rate),
        "bw_30db_hz": bandwidth(mono, rate),
        "lf_bursts": lf_bursts(mono, rate, floor_db),
    }
    if floor_db is not None and m["active_dbfs"] is not None:
        m["snr_db"] = round(m["active_dbfs"] - floor_db, 1)
    if meta.get("tuner") or meta.get("note"):
        tgt = parse_note(meta["note"]) if meta.get("note") else None
        m["pitch"] = pitch_summary(mono, rate, tgt)
    if meta.get("step") == "S2":  # 6 segments: far -> near -> far
        segs = np.array_split(mono, 6)
        m["segments"] = [
            {
                "peak_dbfs": db(float(np.max(np.abs(s)))) if s.size else None,
                "bands_rel_db": band_levels(s, rate),
            }
            for s in segs
        ]
    if meta.get("latency") and x.shape[1] >= 2:
        m["latency"] = click_latency(x[:, 0], x[:, 1], rate)
    return m


def _takes_of(d: Path) -> tuple[dict, dict]:
    mf = d / "manifest.json"
    man = json.loads(mf.read_text()) if mf.exists() else {"mic": d.name, "takes": {}}
    takes = dict(man.get("takes", {}))
    for w in sorted(d.glob("*.wav")):  # WAVs without manifest entry: infer from file name
        k = w.stem
        if k not in takes:
            st = k.split("-")[0]
            dm = re.search(r"-(\d+)cm", k)
            takes[k] = {
                "step": st,
                "file": w.name,
                "distance_cm": int(dm[1]) if dm else None,
                "latency": st == "L1",
                "tuner": st in ("S1", "S2", "S9"),
            }
    return man, takes


def analyze(d: Path) -> dict:
    man, takes = _takes_of(d)
    floor = None
    order = sorted(takes, key=lambda k: (k != "S0-10cm" and not k.startswith("S0"), k))
    res: dict = {
        "schema": "usn.miclab.analysis/0",
        "mic": man.get("mic", d.name),
        "device": man.get("device"),
        "analyzed_utc": _utc(),
        "takes": {},
        "missing": [],
    }
    for k in order:
        meta = takes[k]
        wav = d / meta.get("file", f"{k}.wav")
        if not wav.exists():
            res["missing"].append(k)
            continue
        try:
            x, rate = read_wav(wav)
        except (OSError, ValueError, wave.Error) as e:
            res["missing"].append(k)
            res.setdefault("errors", {})[k] = str(e)
            continue
        m = take_metrics(x, rate, meta, floor)
        if meta.get("step") == "S0" and floor is None:
            floor = m["rms_dbfs"]
        res["takes"][k] = {
            "step": meta.get("step"),
            "distance_cm": meta.get("distance_cm"),
            "variant": meta.get("variant"),
            "note": meta.get("note"),
            **m,
        }
    res["summary"] = summarize(res["takes"], floor)
    _write_json(d / "analysis.json", res)
    (d / "bericht.md").write_text(report_md(res), encoding="utf-8")
    return res


def summarize(tk: dict, floor: float | None) -> dict:
    ceil = [
        c for m in tk.values() for p in ("pos", "neg") if (c := m["clip"].get(p, {}).get("ceiling"))
    ]
    clipped = [k for k, m in tk.items() if m["clip"]["clipped"]]
    s: dict = {
        "noise_floor_dbfs": floor,
        "clipped_takes": clipped,
        "ceiling_median": round(float(np.median(ceil)), 4) if ceil else None,
        "ceiling_dbfs": db(float(np.median(ceil))) if ceil else None,
    }
    prox = {}
    for m in tk.values():
        if m["step"] == "S1" and m.get("distance_cm") is not None:
            b = m["bands_rel_db"]
            e = {k: 10 ** (v / 10) for k, v in b.items() if v is not None}
            lo, mid = e.get("50-150", 0) + e.get("150-500", 0), e.get("500-2000", 0)
            if lo <= 0 or mid <= 0:
                continue
            low = 10 * math.log10(lo / mid)  # bass vs. mids; rises with the proximity effect
            prox.setdefault(m.get("note") or "-", {})[m["distance_cm"]] = round(low, 2)
    for byd in prox.values():
        if len(byd) >= 2:
            byd["delta_near_far_db"] = round(byd[min(byd)] - byd[max(byd)], 2)
    s["proximity_bass_mid_db"] = prox
    lat = next((m["latency"] for m in tk.values() if m.get("latency")), None)
    s["latency"] = lat
    return s


def _f(v, fmt: str = "{:.1f}") -> str:
    return "–" if v is None else fmt.format(v)


def report_md(a: dict) -> str:
    s, tk = a["summary"], a["takes"]
    src = (a.get("device") or {}).get("source") or {}
    L = [
        f"# Mikrofon-Messung: {a['mic']}",
        "",
        f"Ausgewertet: {a['analyzed_utc']}. Quelle: `{src.get('name', '?')}`, Software-Pegel "
        f"{src.get('volume_percent', '?')} % (Faktor {src.get('linear_factor', '?')}).",
        "",
        "## Wichtigste Befunde",
        "",
    ]
    if s["ceiling_median"]:
        L.append(
            f"- **Clipping-Grenze** bei {s['ceiling_median']} FS ({s['ceiling_dbfs']} dBFS) "
            f"in {len(s['clipped_takes'])} von {len(tk)} Aufnahmen. Lauter als das geht das "
            "Mikro nicht; alles darüber wird abgeschnitten."
        )
    else:
        L.append("- Kein Clipping erkannt.")
    L.append(f"- Grundrauschen (S0): {_f(s['noise_floor_dbfs'])} dBFS.")
    for note, byd in s["proximity_bass_mid_db"].items():
        if "delta_near_far_db" in byd:
            L.append(
                f"- Nahbesprechung ({note}): Bass (50–500 Hz) gegenüber Mitten (500–2000 Hz), "
                f"nah minus fern "
                f"{byd['delta_near_far_db']:+.1f} dB."
            )
    lat = s.get("latency")
    if lat and lat.get("ok"):
        L.append(
            f"- Latenz (Ausgabe + Eingabe): Median {lat['median_ms']} ms, Streuung "
            f"±{lat['std_ms']} ms (IQR {lat['iqr_ms']} ms), Drift "
            f"{lat['drift_ms_per_min']} ms/min."
        )
    elif lat:
        L.append(f"- Latenz: nicht messbar ({lat.get('error')}).")
    if a.get("missing"):
        L.append(f"- Fehlende Aufnahmen: {', '.join(a['missing'])}.")
    L += [
        "",
        "## Je Aufnahme",
        "",
        "| Aufnahme | Spitze dBFS | Clip % | Grenze dBFS | Plateau p90 ms | SNR dB | "
        + " | ".join(f"{lo}–{hi}" for lo, hi in BANDS)
        + " | Bandbreite Hz | Tiefton-Stöße | Ton stabil ct |",
        "|---" * (11 + len(BANDS)) + "|",
    ]
    for k, m in tk.items():
        c = m["clip"]
        cd = next(
            (c[p]["ceiling_dbfs"] for p in ("pos", "neg") if c.get(p, {}).get("ceiling")), None
        )
        bw = m.get("bw_30db_hz")
        L.append(
            "| "
            + " | ".join(
                [
                    k,
                    _f(m["peak_dbfs"]),
                    _f(100 * c["fraction"], "{:.2f}"),
                    _f(cd),
                    _f(c.get("plateau_ms", {}).get("p90"), "{:.2f}"),
                    _f(m.get("snr_db")),
                    *(_f(m["bands_rel_db"].get(f"{lo}-{hi}")) for lo, hi in BANDS),
                    f"{bw[0]:.0f}–{bw[1]:.0f}" if bw else "–",
                    str(m["lf_bursts"]),
                    _f((m.get("pitch") or {}).get("stability_cents")),
                ]
            )
            + " |"
        )
    L += [
        "",
        "## Erklärung",
        "",
        "- Clip %: Anteil der Samples an der Grenze. Grenze: Pegel, an dem sich die Samples "
        "stauen (Hardware-Begrenzung). Plateau: Dauer eines abgeschnittenen Wellenbergs.",
        "- Bänder: Energieanteil je Frequenzband in dB relativ zur Gesamtenergie. Steigt "
        "50–500 Hz beim Näherkommen, ist das der Nahbesprechungseffekt (Bassanhebung).",
        "- Tiefton-Stöße: kurze Blöcke, in denen < 150 Hz dominiert (Plosive, Griff- und "
        "Kabelgeräusche). Bei tiefen gesungenen Tönen (A2) zählt auch der Grundton mit.",
        "- Ton stabil: mittlere Abweichung vom eigenen Median in Cent (kleiner = ruhiger).",
        "- Latenz: absoluter Wert = Ausgabe- plus Eingabekette dieses PCs. Die Zusatzlatenz "
        "des Funkmikros = L1(Funk) − L1(Kabel), gemessen im selben Aufbau.",
    ]
    return "\n".join(L) + "\n"


def compare(a: dict, b: dict) -> str:
    keys = list(dict.fromkeys(list(a["takes"]) + list(b["takes"])))
    ma, mb = a["mic"], b["mic"]
    L = [
        f"# Vergleich {ma} ↔ {mb}",
        "",
        f"| Aufnahme | Spitze {ma} | Spitze {mb} | Clip % {ma} | Clip % {mb} | SNR {ma} | "
        f"SNR {mb} | 50–150 {ma} | 50–150 {mb} | Bandbreite {ma} | Bandbreite {mb} |",
        "|---" * 11 + "|",
    ]

    def cells(m: dict | None) -> list[str]:
        if m is None:
            return ["–"] * 5
        bw = m.get("bw_30db_hz")
        return [
            _f(m["peak_dbfs"]),
            _f(100 * m["clip"]["fraction"], "{:.2f}"),
            _f(m.get("snr_db")),
            _f(m["bands_rel_db"].get("50-150")),
            f"{bw[1]:.0f}" if bw else "–",
        ]

    for k in keys:
        ca, cb = cells(a["takes"].get(k)), cells(b["takes"].get(k))
        L.append(
            "| " + " | ".join([k] + [v for pair in zip(ca, cb, strict=True) for v in pair]) + " |"
        )
    for lab, an in ((ma, a), (mb, b)):
        s = an["summary"]
        L.append(
            f"\n- {lab}: Clipping-Grenze {_f(s['ceiling_dbfs'])} dBFS, Grundrauschen "
            f"{_f(s['noise_floor_dbfs'])} dBFS."
        )
    la, lb = a["summary"].get("latency") or {}, b["summary"].get("latency") or {}
    if la.get("ok") and lb.get("ok"):
        L.append(
            f"- Latenz: {ma} {la['median_ms']} ms, {mb} {lb['median_ms']} ms, Differenz "
            f"{lb['median_ms'] - la['median_ms']:+.1f} ms (= Zusatzlatenz von {mb} "
            f"gegenüber {ma}, wenn beide im selben Aufbau gemessen wurden)."
        )
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- guide
GUIDE = """\
MIKROFON-MESSUNG – Anleitung
============================

Ziel: beide SingStar-Mikros (Kabel = PS2-USB-Adapter, Funk = PS3) vermessen:
Abstand, Nahbesprechung, Clipping, Plosive, Atmen, Griffgeräusche, Zischlaute, Latenz.
Dauer: pro Mikro etwa 20–25 Minuten.

Vorbereitung
- Ruhiger Raum, Fenster zu, keine Musik. Für BEIDE Mikros derselbe Raum, derselbe Platz,
  dieselbe Haltung (am besten im Sitzen).
- Ein Lineal oder Maßband (30 cm) bereitlegen. Abstand = Mund bis Mikrofonkorb.
- Nur das zu messende Mikro einstecken bzw. einschalten.
- Für die Latenzmessung (Schritt L1): PC-Lautsprecher an, Lautstärke mittel, KEIN Kopfhörer.

1. Gerät prüfen
     usn-miclab devices
   Zeigt Software-Pegel und Hardware-Regler. Steht der Pegel nicht auf 100 %, zeigt das
   Werkzeug den Befehl zum Umstellen. Für die Messung 100 % verwenden.

2. Stimmgerät ausprobieren (optional, zum Eingewöhnen)
     usn-miclab tuner --note A3 --any-octave
   Grün = richtiger Ton (±50 Cent), gelb = knapp daneben. „gehalten“ zählt, wie lange du
   im grünen Bereich bleibst. Beenden mit Strg+C.

3. Messung Kabelmikro
     usn-miclab session --mic ps2 --voice low
   (--voice low für tiefe Männerstimme, mid für mittel, high für Frauenstimme.)
   Das Werkzeug führt Schritt für Schritt: Anweisung lesen, Enter drücken, 3-2-1, sprechen
   bzw. singen. Nach jeder Aufnahme: Enter = weiter, w = wiederholen. q beendet; ein
   späterer Aufruf mit demselben --mic macht dort weiter, wo du aufgehört hast.
   Bei Zieltönen: t drücken, um den Ton vorher anzuhören.

4. Messung Funkmikro
     usn-miclab session --mic ps3 --voice low
   Gleiche Reihenfolge, gleicher Platz, gleiche Lautsprecher-Lautstärke.

5. Optional: Schaumstoff-Windschutz als eigene Messung
     usn-miclab session --mic ps2-schaum --only S1,S3,S4,S6
6. Einzelne Schritte nachholen oder wiederholen
     usn-miclab session --mic ps2 --only L1 --redo

7. Auswerten und vergleichen
     usn-miclab analyze <Ordner von ps2> --compare <Ordner von ps3>
   Danach steht in jedem Ordner ein bericht.md, im ersten zusätzlich vergleich-ps3.md.
   Die Ordner liegen unter $USN_WORK_DIR/miclab/ (Name = Mikro + Uhrzeit).

Ablauf einer Sitzung
  S0 Raumruhe – S1 Abstandsreihe (30/20/10/5/2/0 cm, 3 Zieltöne) – S2 Abstandsfahrt –
  S3 Lautstärke – S4 Plosive – S5 Zischlaute – S6 Atmen – S7 Körperschall –
  S8 Mundgeräusche – S9 Gesang – L1 Latenz

Tipps
- Nicht anstrengen: lieber bequem und gleichmäßig singen als laut.
- Beim Clipping-Hinweis NICHT leiser werden in S3 („sehr laut“) – genau das wird gemessen.
- Latenz: Die Zahl enthält Lautsprecher- und Mikrofonweg des PCs. Die Zusatzlatenz des
  Funkmikros ist der Unterschied zwischen Funk- und Kabelmessung im selben Aufbau.
"""


# ---------------------------------------------------------------- CLI
def cmd_devices(all_: bool) -> dict:
    srcs = sources(all_)
    out = []
    for s in srcs:
        v = volume_view(s["cubic"])
        rec = {**s, **v, "hints": device_hints(s)}
        if s.get("card") is not None and s.get("bus") == "usb":
            rec["mixer"] = mixer_controls(s["card"])
        out.append(rec)
        print(_c(f"● {s['description'] or s['name']}", "1", COLOR) + f"\n  {s['name']}")
        print(
            f"  Software-Pegel: {v['volume_percent']} % (kubisch) = Faktor "
            f"{v['linear_factor']} linear ({v['volume_db']} dB)"
            + ("  STUMM" if s.get("mute") else "")
        )
        for mx in rec.get("mixer", []):
            vals = (
                ", ".join(
                    f"{x['raw']} [{x['percent']} %"
                    + (f", {x['db']} dB" if x["db"] is not None else "")
                    + "]"
                    for x in mx["values"]
                )
                or "–"
            )
            print(f"  ALSA-Regler „{mx['control']}“: {vals}  Bereich {mx['limits']}")
        for h in rec["hints"]:
            print(f"  → {h}")
    if not srcs:
        print("Keine Aufnahmequellen gefunden (pactl/pw-dump nicht verfügbar?).")
    print(f"Standard-Quelle: {default_node('source')}")
    return {"ok": bool(srcs), "sources": out, "default_source": default_node("source")}


def cmd_tuner(
    note: str | None, target: str | None, tol: float, any_octave: bool, ceiling: float
) -> dict:
    tun = Tuner(parse_note(note) if note else None, tol, any_octave, ceiling=ceiling)
    scr = Screen()
    print("Stimmgerät – Strg+C beendet.\n")
    try:
        with Capture(target) as cap:
            while True:
                blk = cap.read(HOP)[:, 0]
                scr.draw(render_tuner(tun.update(blk), tol, any_octave, COLOR))
    except KeyboardInterrupt:
        pass
    return {"ok": True, "target": note, "tolerance_cents": tol, **tun.summary()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-miclab", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    dv = sub.add_parser("devices", help="capture sources, software volume, ALSA capture mixer")
    dv.add_argument("--all", action="store_true", help="include monitor sources")
    tu = sub.add_parser("tuner", help="live terminal tuner")
    tu.add_argument("--note", help="target note, e.g. A3 (default: nearest semitone)")
    tu.add_argument("--target", help="PipeWire node (default: default source)")
    tu.add_argument("--tolerance-cents", type=float, default=50)
    tu.add_argument("--any-octave", action="store_true")
    tu.add_argument("--ceiling", type=float, default=CEILING, help="hardware ceiling (0 = off)")
    se = sub.add_parser("session", help="guided recording protocol")
    se.add_argument("--mic", required=True)
    se.add_argument("--target")
    se.add_argument("--out", type=Path)
    se.add_argument("--only", help="comma-separated step ids, e.g. S1,S3,L1")
    se.add_argument("--voice", choices=list(VOICES), default="low")
    se.add_argument("--redo", action="store_true", help="re-record existing takes")
    se.add_argument("--new", action="store_true", help="start a new session directory")
    se.add_argument("--ceiling", type=float, default=CEILING)
    an = sub.add_parser("analyze", help="metrics + German report for a session directory")
    an.add_argument("dir", type=Path)
    an.add_argument("--compare", type=Path)
    sub.add_parser("guide", help="German test instructions")
    sub.add_parser("steps", help="session step table as JSON")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "devices":
            res = cmd_devices(a.all)
        elif a.cmd == "tuner":
            res = cmd_tuner(a.note, a.target, a.tolerance_cents, a.any_octave, a.ceiling)
        elif a.cmd == "session":
            only = {s.strip().upper() for s in a.only.split(",")} if a.only else None
            if only and (bad := only - {s.id for s in STEPS}):
                raise MiclabError(f"unbekannte Schritte: {', '.join(sorted(bad))}")
            res = session(a.mic, a.target, a.out, only, a.voice, a.redo, a.new, a.ceiling)
        elif a.cmd == "analyze":
            if not a.dir.is_dir():
                raise MiclabError(f"kein Ordner: {a.dir}")
            r1 = analyze(a.dir)
            res = {
                "ok": True,
                "analysis": str(a.dir / "analysis.json"),
                "report": str(a.dir / "bericht.md"),
                "takes": len(r1["takes"]),
                "missing": r1["missing"],
                "ceiling_dbfs": r1["summary"]["ceiling_dbfs"],
            }
            if a.compare:
                if not a.compare.is_dir():
                    raise MiclabError(f"kein Ordner: {a.compare}")
                r2 = analyze(a.compare)
                cmp_md = a.dir / f"vergleich-{r2['mic']}.md"
                cmp_md.write_text(compare(r1, r2), encoding="utf-8")
                res["compare"] = str(cmp_md)
            print(Path(res["report"]).read_text(encoding="utf-8"))
        elif a.cmd == "guide":
            print(GUIDE)
            res = {"ok": True}
        else:
            res = {"ok": True, "voices": VOICES, "takes": plan("low")}
    except PathError as e:
        return fail_json(e)
    except (MiclabError, ValueError, OSError, subprocess.SubprocessError) as e:
        res = {"ok": False, "error": str(e)}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
