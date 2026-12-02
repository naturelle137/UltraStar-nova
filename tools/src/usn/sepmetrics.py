# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""SP-K1 (c) separation diagnostic (DR-EX07 tooling part): python -m usn.sepmetrics MANIFEST.

SI-SDR and SDR per song from a reference stem and an estimate, as arrays (channels x frames, or
1-D mono) or 16-bit PCM WAV (usn.audio.read_wav). Eval-only diagnostic should DS-MT be admitted
(R-14, ML-C11, KPI-12); no dataset is fetched or admitted, tests generate their own signals.

Formulas (s = reference, s_hat = estimate, inner products over all samples):
  SDR    = 10 log10( <s,s> / <s - s_hat, s - s_hat> )
  SI-SDR = 10 log10( <s_t,s_t> / <e,e> ), s_t = a s, a = <s_hat,s> / <s,s>, e = s_hat - s_t
Source: Le Roux, Wisdom, Erdogan, Hershey, "SDR - half-baked or well done?", ICASSP 2019
(arXiv:1811.02508), eq. (2)-(8); SDR in the plain energy-ratio form (no filter fitting, not the
BSS Eval distortion filter of Vincent et al. 2006).

MANIFEST is JSON Lines, one object per song: song (nonempty opaque id), reference and estimate
(WAV paths). Output (JSON, diagnostic only, no threshold, no verdict): per-song values first
(si_sdr_db, sdr_db or a reason code), then the macro aggregation over songs (KPI-G08: per-song
values first, then the mean over songs with a song-level bootstrap 95 % interval via
usn.stats.bootstrap, the recorded seed, usn.stats.RESAMPLES resamples). Changes no file.

Reason codes (a value is never silently trimmed, resampled or invented): rate_mismatch,
channel_mismatch, length_mismatch (no trim, no padding), empty_signal, nonfinite_sample,
silent_reference (<s,s> = 0: both metrics undefined), silent_estimate (SI-SDR undefined since
a = 0; SDR is defined and equals 0 dB), orthogonal_estimate (|<s_hat,s>| <= 1e-12 |s| |s_hat|:
SI-SDR is -inf, no number), perfect_estimate (error energy <= 1e-24 of the estimate's: +inf, no
number). A song with a reason for a metric is left out of that metric's aggregation and listed
in "excluded"; if no song remains the aggregate is null with reason no_defined_songs.

Prototype assumptions, not decisions: stereo is scored jointly (one inner product over all
channels, not a per-channel mean); inputs are not mean-centred, not resampled, not aligned; the
macro aggregate is the arithmetic mean of dB values over the defined songs. The tool credits no
maturity level, sets no threshold and makes no product-stack choice (DR-AD01).
"""

import argparse
import json
import math
import sys
import wave
from pathlib import Path

import numpy as np

from usn import audio, stats

DEFAULT_SEED = 1
TINY = 1e-12  # relative float tolerance for exact-zero tests of SI-SDR
METRICS = ("si_sdr_db", "sdr_db")


def _prep(x) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 1:
        a = a[None, :]
    if a.ndim != 2:
        raise ValueError("signal must be 1-D or channels x frames")
    return a


def _db(num: float, den: float) -> float:
    return 10.0 * math.log10(num / den)


def song_metrics(ref, est, ref_rate: int | None = None, est_rate: int | None = None) -> dict:
    """Per-song SI-SDR and SDR: si_sdr_db, sdr_db (float or None), reasons {metric: code}."""
    out: dict = {"si_sdr_db": None, "sdr_db": None, "reasons": {}}

    def refuse(code: str) -> dict:
        out["reasons"] = {m: code for m in METRICS}
        return out

    if ref_rate != est_rate:
        return refuse("rate_mismatch")
    s, e = _prep(ref), _prep(est)
    if s.shape[0] != e.shape[0]:
        return refuse("channel_mismatch")
    if s.shape[1] != e.shape[1]:
        return refuse("length_mismatch")
    if s.size == 0:
        return refuse("empty_signal")
    if not (np.isfinite(s).all() and np.isfinite(e).all()):
        return refuse("nonfinite_sample")
    ss = float(np.sum(s * s))
    if ss == 0.0:
        return refuse("silent_reference")
    se = float(np.sum(e * e))
    diff = float(np.sum((s - e) ** 2))
    if diff == 0.0:
        out["reasons"]["sdr_db"] = "perfect_estimate"
    else:
        out["sdr_db"] = _db(ss, diff)
    if se == 0.0:
        out["reasons"]["si_sdr_db"] = "silent_estimate"
        return out
    dot = float(np.sum(e * s))
    alpha = dot / ss
    target = alpha * s
    noise = float(np.sum((e - target) ** 2))
    if noise <= TINY**2 * se:
        out["reasons"]["si_sdr_db"] = "perfect_estimate"
    elif abs(dot) <= TINY * math.sqrt(ss * se):
        out["reasons"]["si_sdr_db"] = "orthogonal_estimate"  # target 0: -inf dB
    else:
        out["si_sdr_db"] = _db(float(np.sum(target * target)), noise)
    return out


def aggregate(songs: list[dict], seed: int) -> dict:
    """Macro mean over songs with a defined value, song-level bootstrap 95 % interval."""
    agg = {}
    for m in METRICS:
        vals = [[s[m]] for s in songs if s[m] is not None]
        if not vals:
            agg[m] = {"reason": "no_defined_songs", "songs": 0}
            continue
        flat = [v[0] for v in vals]
        agg[m] = {
            "macro_mean": stats.mean(flat),
            "bootstrap95": stats.bootstrap(vals, stats.mean, seed),
            "songs": len(vals),
        }
    return agg


def report(entries: list[dict], seed: int = DEFAULT_SEED) -> dict:
    """entries: {"song", "reference", "estimate"} with WAV paths. Per-song first, then macro."""
    songs = []
    for e in entries:
        ref, rr = audio.read_wav(Path(e["reference"]))
        est, er = audio.read_wav(Path(e["estimate"]))
        songs.append({"song": e["song"], **song_metrics(ref, est, rr, er)})
    return {
        "diagnostic": True,
        "threshold": None,
        "verdict": None,
        "songs": songs,
        "macro": aggregate(songs, seed),
        "excluded": {
            m: [{"song": s["song"], "reason": s["reasons"][m]} for s in songs if m in s["reasons"]]
            for m in METRICS
        },
        "seed": seed,
        "resamples": stats.RESAMPLES,
    }


def parse(text: str) -> list[dict]:
    if not text or not text.endswith("\n"):
        raise ValueError("empty or truncated manifest")
    entries, seen = [], set()
    for no, line in enumerate(text.splitlines(), 1):
        try:
            r = json.loads(line)
            if not isinstance(r, dict):
                raise ValueError("record is not an object")
            for k in ("song", "reference", "estimate"):
                if not isinstance(r.get(k), str) or not r[k]:
                    raise ValueError(f"{k} must be a nonempty string")
            if r["song"] in seen:
                raise ValueError("duplicate song")
            seen.add(r["song"])
        except ValueError as exc:
            raise ValueError(f"line {no}: {exc}") from exc
        entries.append(r)
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)
    try:
        res = report(parse(args.manifest.read_text(encoding="utf-8")), args.seed)
    except (ValueError, OSError, EOFError, wave.Error) as exc:
        print(f"{args.manifest}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
