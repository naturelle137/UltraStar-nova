# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.syncdrop: measurement procedures TL-K5 (audio dropouts) and TL-K7 (sync offset/drift).

Library, no CLI, no capture: inputs are WAV samples (lists of floats, see `usn.audio`), xrun
counter timestamps and timestamp lists produced elsewhere. Definitions: docs/strategy/metrics.md
(TL-K5, TL-K7 blocks). Deterministic, stdlib plus `usn.stats` and `usn.audio`.

Prototype assumptions (choices the blocks leave open, not decisions; see tools/README.md):
  P-1 events of all sources are merged by single linkage: an event within 100 ms of the previous
      event joins its cluster; the cluster time is its first event.
  P-2 source (2) assumes unity gain and a known constant `lag_s` between rendered reference and
      capture. A dropout is a run of >= 1 ms of |capture| <= SILENCE where the lagged reference
      peak over the run exceeds SPEECH (authored silence is not an event). A sample discontinuity is
      a first difference of the capture differing from the lagged reference difference by > JUMP.
  P-3 source (3): a capture buffer timestamp interval deviating from the nominal period by more
      than half a period is one event at the later timestamp.
  P-4 F verdict: point rate <= 1 event/h at >= 2 h exposure; Q verdict: zero events at >= 10 h.
      Less exposure never passes (`insufficient_exposure`).
  P-5 TL-K7: expected markers are matched to the nearest observed timestamp within `window_s`
      (0.4 s) on each timeline, one-to-one; a marker without a match on a timeline is `missing`
      and the verdict is `incomplete`. Offset = other - audio (+ = audio ahead of picture).
      A timeline whose times are known per marker (`paired`, the presentation trace: note i is
      shown at `other[i]`) is not matched by value: a late or early presentation is an offset
      (and fails the window), never a missing marker, and it cannot take the time of a
      neighbouring note.
  P-6 accumulated drift = |slope| x (last - first matched expected time); jitter = SD of the
      offsets after removing the linear trend (population SD).
"""

import math

from usn import audio, stats

MERGE_S = 0.1
MIN_SILENCE_S = 0.001
SILENCE = 1e-4
SPEECH = 0.01
JUMP = 0.1
EXPOSURE_H = {"F": 2.0, "Q": 10.0}
RATE_F = 1.0
WINDOW_S = 0.4
OFFSET_WINDOW_MS = {"F": (-185.0, 90.0), "Q": (-125.0, 45.0)}
DRIFT_MS = {"F": 25.0, "Q": 10.0}


# ---------------------------------------------------------------- TL-K5
def xrun_events(timestamps_s: list[float]) -> list[float]:
    """Source (1): backend xrun/error counter increments, as event times."""
    return sorted(timestamps_s)


def capture_timestamp_events(timestamps_s: list[float], period_s: float) -> list[float]:
    """Source (3): capture buffer timestamp discontinuities (P-3)."""
    return [
        b
        for a, b in zip(timestamps_s, timestamps_s[1:], strict=False)
        if abs(b - a - period_s) > period_s / 2
    ]


def output_events(
    ref: list[float], cap: list[float], rate: int = audio.RATE, lag_s: float = 0.0
) -> list[float]:
    """Source (2): dropouts and sample discontinuities of capture vs reference (P-2)."""
    lag = round(lag_s * rate)
    n = min(len(cap), len(ref) + lag)
    min_run = max(1, math.ceil(MIN_SILENCE_S * rate))
    out: list[float] = []
    for i in range(max(lag, 0) + 1, n):
        if abs((cap[i] - cap[i - 1]) - (ref[i - lag] - ref[i - lag - 1])) > JUMP:
            out.append(i / rate)
    run = 0
    for i in range(lag, n + 1):
        if i < n and abs(cap[i]) <= SILENCE:
            run += 1
            continue
        if run >= min_run:
            seg = ref[i - run - lag : i - lag]
            if max(abs(v) for v in seg) > SPEECH:
                out.append((i - run) / rate)
        run = 0
    return sorted(out)


def merge(*sources: list[float], window_s: float = MERGE_S) -> list[float]:
    """Union of the sources, events within window_s merged (P-1)."""
    out: list[float] = []
    last = -math.inf
    for t in sorted(t for s in sources for t in s):
        if t - last > window_s:
            out.append(t)
        last = t
    return out


def tl_k5(sources: dict[str, list[float]], exposure_h: float, level: str = "F") -> dict:
    """Rate over total exposure with exact Poisson CI; verdict per P-4."""
    events = merge(*sources.values())
    res = {
        "kpi": "TL-K5",
        "level": level,
        "exposure_h": exposure_h,
        "required_exposure_h": EXPOSURE_H[level],
        "per_source": {k: len(v) for k, v in sources.items()},
        "events": len(events),
        "event_times_s": events,
        "rate_per_h": len(events) / exposure_h,
        "ci": stats.poisson_rate(len(events), exposure_h),
    }
    if exposure_h < EXPOSURE_H[level]:
        res["verdict"] = "insufficient_exposure"
    elif level == "Q":
        res["verdict"] = "pass" if not events else "fail"
    else:
        res["verdict"] = "pass" if res["rate_per_h"] <= RATE_F else "fail"
    return res


# ---------------------------------------------------------------- TL-K7
def marker_onsets(
    x: list[float], rate: int = audio.RATE, threshold: float = 0.3, hold_s: float = 0.05
) -> list[float]:
    """Marker onset times (s) in a captured signal."""
    return audio.onsets(x, rate, threshold, hold_s)


def match(expected: list[float], observed: list[float], window_s: float = WINDOW_S) -> list:
    """Nearest observed time per expected marker within window_s, one-to-one; else None (P-5)."""
    used: set[int] = set()
    out: list[float | None] = []
    for e in expected:
        best = min(
            (j for j in range(len(observed)) if j not in used and abs(observed[j] - e) <= window_s),
            key=lambda j: abs(observed[j] - e),
            default=None,
        )
        if best is not None:
            used.add(best)
        out.append(None if best is None else observed[best])
    return out


def timeline(
    expected: list[float],
    audio_t: list[float],
    other_t: list[float],
    window_s: float = WINDOW_S,
    frame_hz: float = 60.0,
    paired: bool = False,
) -> dict:
    """Offsets other - audio (ms, + = audio ahead), drift slope (ms/min), max |offset|, jitter.

    `paired`: `other_t[i]` is the time of marker i itself (P-5), not an anonymous timestamp list.
    """
    a = match(expected, audio_t, window_s)
    if paired and len(other_t) != len(expected):
        raise ValueError("paired timeline needs one time per marker")
    o = list(other_t) if paired else match(expected, other_t, window_s)
    pairs = [
        (e, y - x)
        for e, x, y in zip(expected, a, o, strict=True)
        if x is not None and y is not None
    ]
    missing = [
        {"marker": i, "t_s": e, "audio": x is None, "other": y is None}
        for i, (e, x, y) in enumerate(zip(expected, a, o, strict=True))
        if x is None or y is None
    ]
    off = [round(d * 1000, 3) for _, d in pairs]
    res = {
        "kpi": "TL-K7",
        "markers": len(expected),
        "matched": len(pairs),
        "missing": missing,
        "offsets_ms": off,
        "max_abs_offset_ms": max(map(abs, off)) if off else None,
        "min_offset_ms": min(off, default=None),
        "max_offset_ms": max(off, default=None),
        "slope_ms_per_min": None,
        "accumulated_drift_ms": None,
        "jitter_ms": None,
        "resolution_ms": 1.0,
        "presentation_uncertainty_ms": round(1000 / frame_hz, 1),
    }
    ts = [e for e, _ in pairs]
    if len(pairs) >= 2 and ts[-1] > ts[0]:
        tm, om = stats.mean(ts), stats.mean(off)
        slope = sum((t - tm) * (v - om) for t, v in zip(ts, off, strict=True)) / sum(
            (t - tm) ** 2 for t in ts
        )
        res["slope_ms_per_min"] = round(slope * 60, 6)
        res["accumulated_drift_ms"] = round(abs(slope) * (ts[-1] - ts[0]), 6)
        resid = [v - om - slope * (t - tm) for t, v in zip(ts, off, strict=True)]
        res["jitter_ms"] = round(math.sqrt(math.fsum(r * r for r in resid) / len(resid)), 6)
    return res


def judge_display(res: dict, level: str = "F") -> dict:
    """Every event within the BT.1359 window (F +90/-185, Q +45/-125 ms); missing -> incomplete."""
    lo, hi = OFFSET_WINDOW_MS[level]
    res = dict(res, level=level, window_ms=[lo, hi])
    if res["missing"] or not res["offsets_ms"]:
        res["verdict"] = "incomplete"
    else:
        ok = all(lo <= v <= hi for v in res["offsets_ms"])
        res["verdict"] = "pass" if ok else "fail"
    return res


def judge_scoring(res: dict, level: str = "F") -> dict:
    """Accumulated audio-scoring drift <= 25 ms (F) or 10 ms (Q); missing -> incomplete."""
    res = dict(res, level=level, limit_ms=DRIFT_MS[level])
    if res["missing"] or res["accumulated_drift_ms"] is None:
        res["verdict"] = "incomplete"
    else:
        res["verdict"] = "pass" if res["accumulated_drift_ms"] <= DRIFT_MS[level] else "fail"
    return res
