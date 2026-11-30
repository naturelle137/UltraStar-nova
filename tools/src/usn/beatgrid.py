# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.beatgrid: classical tempo and beat-grid estimate on the mix (SP-A2.4, DR-TE08 tooling).

Run: `python -m usn.beatgrid mix.wav` (one JSON object on stdout; exit 0 = grid, 1 = no grid or
unreadable input). Library: `estimate(samples, rate) -> Result`, `estimate_wav(path)`.

Method (numpy only, no new dependency): block RMS envelope (HOP_S) -> half-wave rectified
difference as onset novelty -> peak picking -> autocorrelation of the novelty over the tempo range
-> candidate period -> least-squares fit of onset times onto a regular grid (refines period and
phase beyond the envelope resolution) -> beat times.

Result (`Result.as_dict()`):
  status "ok" | "no-grid"; reasons [{code, message}] (RC-BG-*, empty when ok)
  tempo_bpm, period_s, first_beat_s, beat_times_s, confidence (0..1: share of grid beats between
  first and last matched beat that have an onset within MATCH_FRAC of a period)
  ambiguity: ["half"] / ["double"] when the half-/double-tempo reading is supported nearly as
  strongly as the reported one (score ratio >= AMBIG_RATIO); `candidates` lists the scores of all
  three readings. The estimate never picks a reading as "the" truth silently: any periodic pulse
  supports the half-tempo reading, so `ambiguity` is the norm and consumers must decide.
  beat_grid {bpm, gap_s}: parameters of the .txt beat grid in the contract of `assemble.py`
  (`usn.strands/0` field `beat_grid`; its beat_s = 15 / bpm); only present when status is "ok".

Accuracy (known-answer tests, tolerances in tests/test_beatgrid.py): beat times within 10 ms on
clean click and pulse audio, tempo within 0.5 %.

Prototype assumptions (spec gaps, none is a decision, no ADR):
- B-1 The .txt grid is a quarter-beat grid: SUBDIVISION = 4 grid steps per estimated beat, so
  beat_grid.bpm equals tempo_bpm and gap_s is the first beat time. Notes are quantised to
  1/4 beat.
- B-2 Tempo search range TEMPO_MIN..TEMPO_MAX = 60..200 BPM; constant tempo over the clip
  (no tempo changes, no meter or downbeat estimate).
- B-3 Multi-channel input is averaged to mono; only 16-bit PCM WAV (usn.audio.read_wav).
- B-4 Onset time is the start of the HOP_S block with the largest envelope rise (resolution 5 ms,
  before the fit); a pulse needs at least MIN_ONSETS onsets and confidence >= MIN_CONFIDENCE,
  otherwise the result is the explicit no-grid result.
- B-5 Silence is no pulse: RMS below SILENCE_RMS everywhere gives RC-BG-SILENT.
- B-6 gap_s is the first matched beat, so a silent lead-in is not part of the grid; negative
  gap and pick-up beats before the first onset are not estimated.
Tooling only: no maturity credit, no product-stack choice (DR-AD01).
"""

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from usn import audio

HOP_S = 0.005
TEMPO_MIN, TEMPO_MAX = 60.0, 200.0
SUBDIVISION = 4
MIN_ONSETS = 6
MIN_CONFIDENCE = 0.6
ONSET_REL = 0.3  # onset peak must reach this share of the largest novelty
MATCH_FRAC = 0.1  # onset belongs to a grid beat within this share of a period
AMBIG_RATIO = 0.6
SILENCE_RMS = 1e-3

REASONS = {
    "RC-BG-INPUT-INVALID": "audio unreadable, empty or shorter than MIN_ONSETS beats at TEMPO_MIN",
    "RC-BG-SILENT": "signal is silent",
    "RC-BG-NO-PULSE": "no regular pulse found (too few onsets or too irregular)",
}


@dataclass
class Result:
    status: str = "no-grid"
    reasons: list[dict] = field(default_factory=list)
    tempo_bpm: float | None = None
    period_s: float | None = None
    first_beat_s: float | None = None
    beat_times_s: list[float] = field(default_factory=list)
    confidence: float = 0.0
    ambiguity: list[str] = field(default_factory=list)
    candidates: list[dict] = field(default_factory=list)
    beat_grid: dict | None = None

    def as_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


def _fail(code: str, msg: str) -> Result:
    return Result(reasons=[{"code": code, "severity": "fatal", "message": msg}])


def _novelty(x: np.ndarray, rate: int) -> np.ndarray:
    hop = max(1, round(HOP_S * rate))
    n = len(x) // hop
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    return np.maximum(np.diff(rms, prepend=0.0), 0.0), rms


def _onsets(nov: np.ndarray) -> np.ndarray:
    """Indices of local novelty maxima >= ONSET_REL * max, at least 40 ms apart."""
    if nov.max() <= 0:
        return np.array([], dtype=int)
    cand = np.flatnonzero(
        (nov >= ONSET_REL * nov.max()) & (nov >= np.roll(nov, 1)) & (nov > np.roll(nov, -1))
    )
    out: list[int] = []
    for i in cand:
        if not out or (i - out[-1]) * HOP_S >= 0.04:
            out.append(int(i))
        elif nov[i] > nov[out[-1]]:
            out[-1] = int(i)
    return np.array(out, dtype=int)


def _acf_scores(nov: np.ndarray) -> np.ndarray:
    """Normalised autocorrelation, each lag summed over +-1 block (onset quantisation jitter)."""
    v = nov - nov.mean()
    size = 1 << (2 * len(v) - 1).bit_length()
    f = np.fft.rfft(v, size)
    acf = np.fft.irfft(f * np.conj(f), size)[: len(v)]
    if acf[0] <= 0:
        return np.zeros(len(v))
    acf = acf / acf[0]
    return acf + np.roll(acf, 1) + np.roll(acf, -1)


def _fit(times: np.ndarray, period: float) -> tuple[float, float, np.ndarray, np.ndarray]:
    """Least-squares grid t = phase + k * period over onsets within MATCH_FRAC; two passes."""
    phase = times[0]
    for _ in range(3):
        k = np.round((times - phase) / period)
        ok = np.abs(times - (phase + k * period)) <= MATCH_FRAC * period
        if ok.sum() < 2 or len(np.unique(k[ok])) < 2:
            break
        period, phase = np.polyfit(k[ok], times[ok], 1)
    k = np.round((times - phase) / period)
    ok = np.abs(times - (phase + k * period)) <= MATCH_FRAC * period
    return float(period), float(phase), k, ok


def estimate(samples, rate: int) -> Result:
    """Mono (or channel-list) float samples -> tempo, beats, confidence, ambiguity, grid."""
    x = np.asarray(samples, dtype=float)
    if x.ndim == 2:
        x = x.mean(axis=0)
    if x.ndim != 1 or len(x) < 2 * rate or rate <= 0:
        return _fail("RC-BG-INPUT-INVALID", "need >= 2 s of audio")
    nov, rms = _novelty(x, rate)
    if rms.max() < SILENCE_RMS:
        return _fail("RC-BG-SILENT", f"max block RMS {rms.max():.2g} < {SILENCE_RMS}")
    on = _onsets(nov)
    lo, hi = int(60 / TEMPO_MAX / HOP_S), int(60 / TEMPO_MIN / HOP_S)
    if len(on) < MIN_ONSETS or hi + 2 >= len(nov):
        return _fail("RC-BG-NO-PULSE", f"{len(on)} onsets, need {MIN_ONSETS}")
    sc = _acf_scores(nov)
    lag = lo + int(np.argmax(sc[lo : hi + 1]))
    best = float(sc[lag])
    period0 = lag * HOP_S
    times = on * HOP_S
    period, phase, k, ok = _fit(times, period0)
    matched = np.unique(k[ok])
    if best <= 0 or len(matched) < MIN_ONSETS:
        return _fail("RC-BG-NO-PULSE", f"{len(matched)} onsets on the grid, need {MIN_ONSETS}")
    k0, k1 = int(matched.min()), int(matched.max())
    confidence = len(matched) / (k1 - k0 + 1)
    if confidence < MIN_CONFIDENCE:
        return _fail("RC-BG-NO-PULSE", f"confidence {confidence:.2f} < {MIN_CONFIDENCE}")
    # Half/double readings: score of the autocorrelation at 2x / 0.5x the lag.
    cands = [{"reading": "reported", "bpm": 60 / period, "score": best}]
    amb = []
    for name, l2 in (("half", 2 * lag), ("double", round(lag / 2))):
        s = float(sc[max(l2 - 2, 0) : l2 + 3].max()) if 0 < l2 < len(sc) else 0.0
        bpm2 = 60 / period * (0.5 if name == "half" else 2)
        cands.append({"reading": name, "bpm": bpm2, "score": s})
        if s >= AMBIG_RATIO * best:
            amb.append(name)
    beats = [float(phase + i * period) for i in range(k0, k1 + 1)]
    bpm = 60 / period
    return Result(
        status="ok", tempo_bpm=bpm, period_s=period, first_beat_s=beats[0], beat_times_s=beats,
        confidence=confidence, ambiguity=amb, candidates=cands,
        beat_grid={"bpm": bpm * SUBDIVISION / 4, "gap_s": beats[0]},
    )  # fmt: skip


def estimate_wav(path: Path) -> Result:
    try:
        chans, rate = audio.read_wav(path)
    except (OSError, ValueError, EOFError, audio.wave.Error) as e:
        return _fail("RC-BG-INPUT-INVALID", f"{path.name}: {e}")
    return estimate(chans, rate)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.beatgrid", description=__doc__.split("\n")[0])
    ap.add_argument("wav", type=Path, help="mono 16-bit PCM WAV of the mix")
    res = estimate_wav(ap.parse_args(argv).wav)
    print(json.dumps(res.as_dict(), indent=2))
    return 0 if res.status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
