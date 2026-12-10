# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Stage `pitch`, lead-voice gate (#589): evidence per analysis frame of the two stems.

The vocal stem also holds leaked instruments and everybody else who sings. `features` measures
both stems on the frame grid of `usn.contour`, `gate` keeps the notes with lead-voice evidence:

- G-1 The note's score is its level against the song's vocal level (75th percentile of the note
  time, dB) plus the energy at its partials in the vocals against the instrumental (dB, capped).
  Half of it is the median of the phrase, so a quiet note inside a sung phrase stays.
- G-2 A note far quieter than the vocal level is dropped.
- G-3 A note far from the song's register is dropped, and so is a phrase that sits well below it
  while pYIN hardly believes in its pitch.
- G-4 A note whose energy is mostly side signal is not the lead voice (stage centre).

No stereo information (mono source) leaves G-4 without effect. Constants: chosen on 20 DS-DEV
songs and three named ones, wp-m2-34-lead-gate report.
"""

from collections.abc import Sequence

import librosa
import numpy as np
from usn import contour

SR = contour.PARAMS["sample_rate"]
HOP = contour.PARAMS["hop_length"]
FRAME = contour.PARAMS["frame_length"]
HARMONICS = 6
EPS = 1e-12
LEVEL_PERCENTILE = 0.75
HARMONIC_CAP_DB = 15.0
PHRASE_GAP_S = 1.5  # notes closer than this share the phrase score (G-1)
MIN_SCORE_DB = -10.0
MIN_LEVEL_DB = -16.0
REGISTER = 19  # semitones from the song's median pitch
LOW_PHRASE = 9  # semitones a phrase may sit below the median
LOW_PHRASE_GAP_S = 0.5
LOW_PHRASE_CONFIDENCE = 0.03  # such a phrase stays when pYIN believes in its pitch
MAX_SIDE = 0.6


def _spectra(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Stereo [samples, 2] -> (mid, side) STFT magnitudes^2 [bins, frames] on the contour grid."""
    y = librosa.resample(x.T.astype(np.float32), orig_sr=rate, target_sr=SR)
    mid, side = (y[0] + y[1]) / 2, (y[0] - y[1]) / 2
    return tuple(
        (np.abs(librosa.stft(s, n_fft=FRAME, hop_length=HOP)) ** 2).astype(np.float32)
        for s in (mid, side)
    )


def _harmonic(power: np.ndarray, f0: np.ndarray) -> np.ndarray:
    """Energy of the first HARMONICS partials of f0 per frame (0 where f0 is unknown)."""
    out = np.zeros(len(f0))
    frames = np.arange(len(f0))
    for h in range(1, HARMONICS + 1):
        bins = np.where(np.isfinite(f0), h * np.nan_to_num(f0) * FRAME / SR, 0.0)
        centre = np.rint(bins).astype(int)
        for d in (-1, 0, 1):
            k = centre + d
            ok = (bins > 0) & (k >= 0) & (k < power.shape[0])
            out[ok] += power[k[ok], frames[ok]]
    return out


def features(vocals: np.ndarray, instrumental: np.ndarray, rate: int, f0: np.ndarray) -> dict:
    """Stereo stems at `rate` and f0 per contour frame (NaN: unknown) -> arrays per frame."""
    vm, vs = _spectra(vocals, rate)
    im, is_ = _spectra(instrumental, rate)
    n = min(len(f0), vm.shape[1], im.shape[1])
    vm, vs, im, is_, f0 = vm[:, :n], vs[:, :n], im[:, :n], is_[:, :n], np.asarray(f0[:n], float)
    band = slice(int(80 * FRAME / SR), int(5000 * FRAME / SR))
    return {
        "voc": vm.sum(0) + vs.sum(0),
        "inst": im.sum(0) + is_.sum(0),
        "side": vs.sum(0),
        "voc_h": _harmonic(vm, f0) + _harmonic(vs, f0),
        "inst_h": _harmonic(im, f0) + _harmonic(is_, f0),
        "flat": np.exp(np.log(vm[band] + EPS).mean(0)) / (vm[band].mean(0) + EPS),
    }


def _weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values)
    cum = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(cum, q * cum[-1])])


def _phrase_median(notes: Sequence[dict], values: np.ndarray, gap_s: float) -> np.ndarray:
    """Per note the median of `values` over its phrase (notes with pauses of at most gap_s)."""
    out, a = values.astype(float).copy(), 0
    for j in range(1, len(notes) + 1):
        if j == len(notes) or notes[j]["onset_s"] - notes[j - 1]["offset_s"] > gap_s:
            out[a:j] = np.median(values[a:j])
            a = j
    return out


def gate(notes: list[dict], ft: dict) -> list[dict]:
    """The notes {onset_s, offset_s, pitch} (ordered) of `usn.contour` that the lead voice sings."""
    if not notes:
        return []
    spans = []
    for n in notes:
        a = min(int(round(n["onset_s"] * SR / HOP)), len(ft["voc"]) - 1)
        spans.append(slice(a, max(a + 1, int(round(n["offset_s"] * SR / HOP)))))
    energy = {k: np.array([ft[k][s].sum() for s in spans], float) for k in ft if k != "flat"}
    frames = np.array([len(ft["voc"][s]) for s in spans])
    level = 10 * np.log10(energy["voc"] / frames + EPS)
    harmonic = 10 * np.log10((energy["voc_h"] + EPS) / (energy["inst_h"] + EPS))
    side = energy["side"] / (energy["voc"] + EPS)
    time = np.array([n["offset_s"] - n["onset_s"] for n in notes])
    pitch = np.array([n["pitch"] for n in notes], float)
    confidence = np.array([n["confidence"] for n in notes], float)
    rel = level - _weighted_quantile(level, time, LEVEL_PERCENTILE)
    score = rel + np.minimum(harmonic, HARMONIC_CAP_DB)
    score = (score + _phrase_median(notes, score, PHRASE_GAP_S)) / 2
    register = pitch - _weighted_quantile(pitch, time, 0.5)
    keep = (
        (score >= MIN_SCORE_DB)
        & (rel >= MIN_LEVEL_DB)
        & (np.abs(register) <= REGISTER)
        & (
            (_phrase_median(notes, register, LOW_PHRASE_GAP_S) >= -LOW_PHRASE)
            | (_phrase_median(notes, confidence, LOW_PHRASE_GAP_S) >= LOW_PHRASE_CONFIDENCE)
        )
        & (side <= MAX_SIDE)
    )
    return [n for n, k in zip(notes, keep, strict=True) if k]


def lead_notes(
    result: dict, vocals: np.ndarray, instrumental: np.ndarray, rate: int
) -> tuple[list[dict], dict]:
    """`usn.contour` result and the stereo stems -> (notes of the lead voice, stamp)."""
    f0 = np.array([f["f0_hz"] or np.nan for f in result["frames"]], float)
    kept = gate(result["notes"], features(vocals, instrumental, rate, f0))
    return kept, {"notes": len(result["notes"]), "dropped": len(result["notes"]) - len(kept)}
