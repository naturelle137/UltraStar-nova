# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-audio dropouts: TL-K5 event union of one playback (metrics.md TL-K5 procedure).

Sources: (1) `xrun` events of the product event log (`usn.eventlog/0`, playback and capture);
(2) gaps and sample discontinuities of a sink-monitor capture aligned to the rendered reference
audio; (3) discontinuities of the product's capture buffer timestamps (`usn.capture-log/0`,
`--usn-capture-log`). Union and rate: `usn.syncdrop` (events within 100 ms merged).

Alignment: unlike `syncdrop.output_events` (constant lag), a dropout shifts everything after it,
so the lag is re-acquired after every event. The result is the piecewise lag, which also gives the
audio timeline of the capture (TL-K7).

Prototype assumptions (choices the block leaves open, not decisions; metrics.md unchanged):
  P-1 the path is digital with one constant gain (estimated, median over 10 ms blocks): a sample
      differing from gain x reference by more than TOL (0.002 full scale) starts an event.
  P-2 an event is a `dropout` if the capture there holds >= 1 ms of digital silence where the
      reference is not silent, else a `discontinuity` (also: gain change, foreign signal).
  P-3 after an event the lag is searched within +-0.5 s of the old one, from the event on in 10 ms
      steps up to 2 s, verified over 2 s of reference, or over 0.1 s if no 2 s match starts within
      the following 0.1 s (a further event close by). A window shorter than 2 s counts only if it
      fits one lag (within 32 samples). Longer disturbances give one event per 2 s.
      Reference silence cannot show a lag change; it appears when signal returns.
  P-4 a capture ending before the analysed reference makes the source `missing`, never clean.
  P-5 source (3): the interval between two buffer timestamps differs from the earlier buffer's
      duration by more than half of that duration. Buffers whose stamps were lost make the source
      `missing`. A repeated stamp in the start burst of a stream (the backend delivers its first
      buffers at once) is not a discontinuity: among the first STARTUP_BUFFERS buffers, until two
      consecutive intervals are regular (the product's startup rule). Later repeats and every
      other irregular interval count.
  P-6 only events between `t_play` and the readiness state `song.end` count (playback hours);
      exposure is the analysed reference duration.
  P-7 lag and gain come from the first of up to 10 windows of 3 s (1 s apart, from the first signal
      on; later ones only in full length) that appears unchanged in the capture (none: the first
      one's best correlation), so an event in one window cannot bias them. The lag at the reference
      start is where, within +-0.5 s, the capture turns from digital silence (50 ms) into the
      reference head (up to 10 ms past its first signal above TOL); without such a place the window
      lag holds from the start.
"""

import argparse
import json
import wave
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

from usn import eventlog, syncdrop

TOL = 0.002
SILENCE = syncdrop.SILENCE
MIN_SILENCE_S = syncdrop.MIN_SILENCE_S
BLOCK_S = 0.01
SEARCH_S = 0.5
MAX_SKIP_S = 2.0
VERIFY_S = (2.0, 0.1)
UNIQUE_SAMPLES = 32
ANCHOR_S = 3.0
ANCHOR_STEP_S = 1.0
ANCHOR_TRIES = 10
STARTUP_BUFFERS = 8  # as in the product, usn-core capture.rs
PRE_SILENCE_S = 0.05
MIN_SCORE = 0.5
CAPTURE_LOG = "usn.capture-log/0"


class AlignError(ValueError):
    """The reference cannot be found in the capture."""


def read_mono(path: Path) -> tuple[np.ndarray, int]:
    """Channel 0 of a 16-bit PCM WAV as floats in [-1, 1)."""
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("only 16-bit PCM WAV supported")
        nch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
        data = np.frombuffer(w.readframes(n), dtype="<i2")
    return data[::nch].astype(np.float64) / 32768, rate


def _lags(ref: np.ndarray, cap: np.ndarray, lo: int, hi: int):
    """(lags, correlation, capture energy) for every lag in [lo, hi] that fits into cap."""
    lo, hi = max(lo, 0), min(hi, len(cap) - len(ref))
    if hi < lo:
        return None
    seg = cap[lo : hi + len(ref)]
    corr = fftconvolve(seg, ref[::-1], mode="valid")
    total = np.concatenate(([0.0], np.cumsum(seg * seg)))
    return np.arange(lo, hi + 1), corr, np.maximum(total[len(ref) :] - total[: -len(ref)], 0.0)


def _dot(a: np.ndarray, b: np.ndarray) -> float:
    """a . b without BLAS: its worker threads spin on after the call and would be counted as CPU
    of whatever the process does next (`usn.rcsim` harness accounting)."""
    return float(np.sum(a * b))


def _gain(ref: np.ndarray, cap: np.ndarray, rate: int) -> float:
    block = max(1, round(BLOCK_S * rate))
    ratios = []
    for i in range(0, len(ref) - block + 1, block):
        r = ref[i : i + block]
        power = _dot(r, r)
        if power > block * 1e-6:
            ratios.append(_dot(r, cap[i : i + block]) / power)
    return float(np.median(ratios)) if ratios else 0.0


def _anchor(ref: np.ndarray, cap: np.ndarray, rate: int, tol: float) -> tuple[int, float]:
    """(lag = capture index - reference index, gain) of an anchor window (P-7)."""
    loud = np.flatnonzero(np.abs(ref) > syncdrop.SPEECH)
    if not len(loud):
        raise AlignError("reference is silent")
    first = None  # (lag, gain) of the first window
    for k in range(ANCHOR_TRIES):
        i = np.searchsorted(loud, loud[0] + k * round(ANCHOR_STEP_S * rate))
        # a later window cut short by the reference end fits a wrong place too easily
        if k and (i == len(loud) or loud[i] + round(ANCHOR_S * rate) > len(ref)):
            break
        start = int(loud[i])
        win = ref[start : start + round(ANCHOR_S * rate)]
        found = _lags(win, cap, 0, len(cap))
        if found is None:
            continue
        lags, corr, energy = found
        score = corr / np.sqrt(np.maximum(energy, 1e-12) * _dot(win, win))
        score[energy < 1e-9] = 0.0
        top = int(np.argmax(score))
        if score[top] < MIN_SCORE:
            continue
        at = int(lags[top])
        gain = _gain(win, cap[at : at + len(win)], rate)
        if gain < 0.05:
            continue
        lag = at - start
        if _bad(ref, cap, start, start + len(win), lag, gain, tol * max(gain, 1.0)) is None:
            return lag, gain
        if k == 0:
            first = lag, gain
    if first is None:
        if len(cap) < len(ref[loud[0] : loud[0] + round(ANCHOR_S * rate)]):
            raise AlignError("capture shorter than the reference window")
        raise AlignError("reference not found in the capture")
    return first


def _start_lag(ref, cap, lag: int, gain: float, rate: int, tol: float) -> int:
    """Lag at the reference start (P-7); `lag` is that of the anchor window."""
    signal = np.flatnonzero(np.abs(gain * ref) > tol)
    if not len(signal):
        return lag
    win = ref[: int(signal[0]) + round(BLOCK_S * rate)]
    reach = round(SEARCH_S * rate)
    found = _lags(win, cap, lag - reach, lag + reach)
    if found is None:
        return lag
    at, corr, energy = found
    sse = energy - 2 * gain * corr + gain * gain * _dot(win, win)
    loud = np.concatenate(([0], np.cumsum(np.abs(cap) > SILENCE)))
    onset = loud[at] == loud[np.maximum(at - round(PRE_SILENCE_S * rate), 0)]
    for k in np.flatnonzero(onset)[np.argsort(sse[onset])]:
        if sse[k] > len(win) * tol**2:
            break
        if _bad(ref, cap, 0, len(win), int(at[k]), gain, tol) is None:
            return int(at[k])
    return lag


def _bad(ref: np.ndarray, cap: np.ndarray, i: int, end: int, lag: int, gain: float, tol: float):
    """First reference index in [i, end) where the capture differs, or None."""
    over = np.abs(cap[i + lag : end + lag] - gain * ref[i:end]) > tol
    return i + int(np.argmax(over)) if over.any() else None


def _match(ref, cap, r: int, seconds: float, lag: int, gain: float, rate: int, tol: float):
    """The lag nearest to `lag` at which `seconds` of reference from r appear unchanged, or None."""
    win = ref[r : r + round(seconds * rate)]
    reach = round(SEARCH_S * rate)
    if len(win) < round(BLOCK_S * rate):
        return None
    found = _lags(win, cap, r + lag - reach, r + lag + reach)
    if found is None:
        return None
    at, corr, energy = found
    sse = energy - 2 * gain * corr + gain * gain * _dot(win, win)
    if len(win) < round(VERIFY_S[0] * rate):  # a short window must fit one place only
        fits = at[sse <= sse.min() + len(win) * tol**2]
        if fits[-1] - fits[0] > UNIQUE_SAMPLES:
            return None
    near = at[sse <= sse.min() + len(win) * (tol / 4) ** 2]
    new = int(near[np.argmin(np.abs(near - r - lag))]) - r
    return new if _bad(ref, cap, r, r + len(win), new, gain, tol) is None else None


def _resync(ref, cap, j: int, lag: int, gain: float, rate: int, tol: float):
    """(reference index, lag) where reference and capture agree again after an event at j (P-3).
    A long match wins over a short one starting up to 0.1 s earlier: periodic material lets a
    short window agree at a wrong lag."""
    short = None
    for r in range(j, min(len(ref), j + round(MAX_SKIP_S * rate)), round(BLOCK_S * rate)):
        if (new := _match(ref, cap, r, VERIFY_S[0], lag, gain, rate, tol)) is not None:
            return r, new
        if (
            short is None
            and (new := _match(ref, cap, r, VERIFY_S[1], lag, gain, rate, tol)) is not None
        ):
            short = r, new
        if short and r - short[0] >= round(VERIFY_S[1] * rate):
            break
    return short


def align(ref: np.ndarray, cap: np.ndarray, rate: int, tol: float = TOL) -> dict:
    """Piecewise alignment of cap to ref. Returns events, segments [(ref index, lag)], gain and
    `truncated` (the capture ends before the reference does)."""
    lag, gain = _anchor(ref, cap, rate, tol)
    tol = tol * max(gain, 1.0)
    lag = _start_lag(ref, cap, lag, gain, rate, tol)
    min_run = round(MIN_SILENCE_S * rate)
    events, segments, truncated = [], [(0, lag)], False
    i = max(0, -lag)
    while i < len(ref):
        end = min(len(ref), len(cap) - lag)
        j = _bad(ref, cap, i, end, lag, gain, tol) if end > i else None
        if j is None:
            truncated = end < len(ref)
            break
        # extent of the digital silence in the capture around the first differing sample
        a = b = j + lag
        while a > i + lag and abs(cap[a - 1]) <= SILENCE:
            a -= 1
        while b < len(cap) and abs(cap[b]) <= SILENCE:
            b += 1
        expected = np.abs(ref[a - lag : b - lag]) if b > a else np.zeros(0)
        gap = b - a >= min_run and expected.size and expected.max() > tol
        at = a - lag if gap else j
        found = _resync(ref, cap, j, lag, gain, rate, tol)
        events.append(
            {
                "kind": "dropout" if gap else "discontinuity",
                "ref_s": round(at / rate, 6),
                "cap_s": round((at + lag) / rate, 6),
                "silence_ms": round((b - a) * 1000 / rate, 3) if gap else 0.0,
            }
        )
        if found is None:
            i = j + round(MAX_SKIP_S * rate)
            continue
        shift = found[1] - lag
        events[-1]["lag_change_ms"] = round(shift * 1000 / rate, 3)
        lag = found[1]
        segments.append((at, lag))
        i = max(found[0], j + 1)
    return {"events": events, "segments": segments, "gain": gain, "truncated": truncated}


def capture_position_s(segments: list[tuple[int, int]], ref_s: float, rate: int) -> float:
    """Time in the capture (s) at which reference time ref_s was output."""
    i = round(ref_s * rate)
    lag = [lag for start, lag in segments if start <= i] or [segments[0][1]]
    return (i + lag[-1]) / rate


def read_capture_log(text: str) -> tuple[list[tuple[int, int]], int, int]:
    """(stamps [(capture_ns, frames)], rate, lost) of a `usn.capture-log/0`."""
    rows = [json.loads(x) for x in text.splitlines()]
    if not rows or rows[0].get("schema") != CAPTURE_LOG:
        raise ValueError(f"not a {CAPTURE_LOG}")
    head = rows[0]
    return [(r["capture_ns"], r["frames"]) for r in rows[1:]], head["rate"], head["lost"]


def stamp_events(stamps: list[tuple[int, int]], rate: int) -> list[float]:
    """Source (3): times (s) of capture buffer timestamp discontinuities (P-5)."""
    out = []
    regular = 0  # consecutive regular intervals; 2 end the startup
    for i, ((t0, n0), (t1, _)) in enumerate(zip(stamps, stamps[1:], strict=False), start=1):
        period = n0 / rate
        startup = regular < 2 and i < STARTUP_BUFFERS
        if abs((t1 - t0) / 1e9 - period) <= period / 2:
            regular += 1
            continue
        if regular < 2:
            regular = 0
        if not (startup and t1 == t0):
            out.append(t1 / 1e9)
    return out


def playback_window(events: list[dict]) -> tuple[float | None, float | None]:
    """(t_play, song.end) of an event log in s; None where absent."""
    play = next((e["t_ms"] / 1000 for e in events if e["kind"] == "t_play"), None)
    end = next(
        (e["t_ms"] / 1000 for e in events if e["kind"] == "readiness" and e["state"] == "song.end"),
        None,
    )
    return play, end


def analyse(
    ref: np.ndarray,
    cap: np.ndarray,
    rate: int,
    capture_t0_s: float | None = None,
    event_log: str | None = None,
    capture_log: str | None = None,
    level: str = "F",
) -> dict:
    """TL-K5 of one playback. `capture_t0_s`: time of capture sample 0 on the clock of the logs
    (needed with either log). `ref` is the audio the product rendered, cut at the song end."""
    if (event_log or capture_log) and capture_t0_s is None:
        raise ValueError("logs need the capture start time on their clock (--capture-t0-ms)")
    t0 = capture_t0_s or 0.0
    sources: dict[str, list[float]] = {}
    missing: dict[str, str] = {}
    window = (None, None)
    if event_log is None:
        missing["backend_xruns"] = "no product event log"
    else:
        events, errors = eventlog.read(event_log)
        if errors:
            raise ValueError(f"invalid event log: {errors[0]}")
        window = playback_window(events)

    def inside(times):
        lo, hi = window
        return [t for t in times if (lo is None or t >= lo) and (hi is None or t <= hi)]

    if event_log is not None:
        if window[0] is None:
            missing["backend_xruns"] = "event log has no t_play"
        else:
            sources["backend_xruns"] = syncdrop.xrun_events(
                inside(e["t_ms"] / 1000 for e in events if e["kind"] == "xrun")
            )
    output = None
    try:
        output = align(ref, cap, rate)
    except AlignError as e:
        missing["captured_output"] = str(e)
    if output is not None:
        sources["captured_output"] = [t0 + e["cap_s"] for e in output["events"]]
        if output["truncated"]:
            missing["captured_output"] = "capture ends before the reference does"
    if capture_log is None:
        missing["capture_timestamps"] = "no capture log (the product captured from no device)"
    else:
        stamps, cap_rate, lost = read_capture_log(capture_log)
        if len(stamps) < 2:
            missing["capture_timestamps"] = "fewer than two capture buffers"
        else:
            sources["capture_timestamps"] = inside(stamp_events(stamps, cap_rate))
            if lost:
                missing["capture_timestamps"] = f"{lost} buffer stamps lost"
    res = syncdrop.tl_k5(sources, len(ref) / rate / 3600, level)
    if missing and res["verdict"] == "pass":
        res["verdict"] = "incomplete"
    res["missing_sources"] = missing
    res["output_events"] = output["events"] if output else []
    res["gain"] = round(output["gain"], 4) if output else None
    return res


def add_arguments(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("ref", type=Path, help="rendered reference WAV (16-bit PCM)")
    ap.add_argument("capture", type=Path, help="sink-monitor capture WAV")
    ap.add_argument("--event-log", type=Path)
    ap.add_argument("--capture-log", type=Path)
    ap.add_argument("--capture-t0-ms", type=float, help="time of capture sample 0 on the log clock")
    ap.add_argument("--until-s", type=float, help="analyse the reference up to here (song end)")


def run(a: argparse.Namespace) -> dict:
    ref, rate = read_mono(a.ref)
    cap, cap_rate = read_mono(a.capture)
    if rate != cap_rate:
        raise ValueError("sample rate mismatch")
    if a.until_s is not None:
        ref = ref[: round(a.until_s * rate)]
    res = analyse(
        ref,
        cap,
        rate,
        None if a.capture_t0_ms is None else a.capture_t0_ms / 1000,
        a.event_log.read_text(encoding="utf-8") if a.event_log else None,
        a.capture_log.read_text(encoding="utf-8") if a.capture_log else None,
    )
    return {"ok": not res["events"] and "captured_output" not in res["missing_sources"], **res}
