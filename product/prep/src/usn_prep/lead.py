# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Stage `pitch`, lead-voice evidence (#589): measured per analysis frame of the two stems.

The vocal stem also holds leaked instruments and everybody else who sings. `features` measures
both stems on the frame grid of `usn.contour`, `gate` keeps the notes with lead-voice evidence
and `fill` adds the singing that pYIN does not hear:

- G-1 The note's score is its level against the song's vocal level (75th percentile of the note
  time, dB) plus the energy at its partials in the vocals against the instrumental (dB, capped).
  Half of it is the median of the phrase, so a quiet note inside a sung phrase stays.
- G-2 A note far quieter than the vocal level is dropped.
- G-3 A note far from the song's register is dropped, and so is a phrase that sits well below it
  while pYIN hardly believes in its pitch.
- G-4 A note whose energy is mostly side signal is not the lead voice (stage centre).

Over a dense band or a singing crowd the vocal stem is polyphonic and pYIN calls the singer
unvoiced. F-1: where there is no pYIN note, the strongest harmonic series of the vocal stem makes
one, if the stem is loud enough there, not far below the instrumental, centred and in the song's
register.

No stereo information (mono source) leaves G-4 without effect. Constants: chosen on 40 DS-DEV
songs and three named ones, wp-m2-34-lead-gate report.
"""

from collections.abc import Sequence

import librosa
import numpy as np
from scipy.ndimage import median_filter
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
FILL_MAX_SIDE = 0.6
# F-1: harmonic salience of the vocal stem
SALIENCE_FFT = 4096
SALIENCE_MIDI = np.arange(45, 80, 0.25)
SALIENCE_PARTIALS = 8
SALIENCE_DECAY = 0.8
MIN_PROMINENCE = 2.0  # peak salience over the mean salience of the frame
FILL_MIN_LEVEL_DB = -9.0
FILL_MIN_RATIO_DB = -9.0  # vocals against instrumental
FILL_ABOVE = 14  # semitones from the median pitch
FILL_BELOW = 12
FILL_SMOOTH = 17  # frames
FILL_STEP = 0.7  # semitones that start a new note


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


def _salience(mono: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mono at SR -> per frame the MIDI pitch of the strongest harmonic series and its
    prominence."""
    bins = [
        np.rint(h * librosa.midi_to_hz(SALIENCE_MIDI) * SALIENCE_FFT / SR).astype(int)
        for h in range(1, SALIENCE_PARTIALS + 1)
    ]
    mag = np.abs(librosa.stft(mono, n_fft=SALIENCE_FFT, hop_length=HOP)[: bins[-1][-1] + 21])
    mag = np.sqrt(mag.astype(np.float32))
    mag = np.maximum(mag - median_filter(mag, size=(41, 1)), 0)  # remove the broadband floor
    salience = sum(SALIENCE_DECAY**h * mag[b] for h, b in enumerate(bins))
    midi = median_filter(SALIENCE_MIDI[salience.argmax(0)], size=9)
    return midi, salience.max(0) / (salience.mean(0) + EPS)


def features(vocals: np.ndarray, instrumental: np.ndarray, rate: int, f0: np.ndarray) -> dict:
    """Stereo stems at `rate` and f0 per contour frame (NaN: unknown) -> arrays per frame."""
    vm, vs = _spectra(vocals, rate)
    im, is_ = _spectra(instrumental, rate)
    n = min(len(f0), vm.shape[1], im.shape[1])
    vm, vs, im, is_, f0 = vm[:, :n], vs[:, :n], im[:, :n], is_[:, :n], np.asarray(f0[:n], float)
    band = slice(int(80 * FRAME / SR), int(5000 * FRAME / SR))
    mono = librosa.resample(vocals.mean(axis=1).astype(np.float32), orig_sr=rate, target_sr=SR)
    midi, prominence = _salience(mono)
    return {
        "midi": midi[:n],
        "prominence": prominence[:n],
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


def _spans(notes: Sequence[dict], frames: int) -> list[slice]:
    spans = []
    for n in notes:
        a = min(int(round(n["onset_s"] * SR / HOP)), frames - 1)
        spans.append(slice(a, max(a + 1, int(round(n["offset_s"] * SR / HOP)))))
    return spans


def _vocal_level(notes: Sequence[dict], voc: np.ndarray) -> tuple[np.ndarray, float]:
    """(level of every note in dB, the song's vocal level)."""
    level = np.array([10 * np.log10(voc[s].mean() + EPS) for s in _spans(notes, len(voc))])
    time = np.array([n["offset_s"] - n["onset_s"] for n in notes])
    return level, _weighted_quantile(level, time, LEVEL_PERCENTILE)


def gate(notes: list[dict], ft: dict) -> list[dict]:
    """The notes {onset_s, offset_s, pitch} (ordered) of `usn.contour` that the lead voice sings."""
    if not notes:
        return []
    spans = _spans(notes, len(ft["voc"]))
    keys = ("voc", "side", "voc_h", "inst_h")
    energy = {k: np.array([ft[k][s].sum() for s in spans], float) for k in keys}
    level, vocal_level = _vocal_level(notes, ft["voc"])
    harmonic = 10 * np.log10((energy["voc_h"] + EPS) / (energy["inst_h"] + EPS))
    side = energy["side"] / (energy["voc"] + EPS)
    time = np.array([n["offset_s"] - n["onset_s"] for n in notes])
    pitch = np.array([n["pitch"] for n in notes], float)
    confidence = np.array([n["confidence"] for n in notes], float)
    rel = level - vocal_level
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


def fill(notes: list[dict], ft: dict) -> list[dict]:
    """F-1: new notes {onset_s, offset_s, pitch} where none of `notes` (all of pYIN) lies."""
    if not notes:
        return []
    n = len(ft["voc"])
    _, vocal_level = _vocal_level(notes, ft["voc"])
    time = np.array([x["offset_s"] - x["onset_s"] for x in notes])
    register = _weighted_quantile(np.array([x["pitch"] for x in notes], float), time, 0.5)
    smooth = {
        k: median_filter(ft[k].astype(float), size=FILL_SMOOTH) for k in ("voc", "inst", "side")
    }
    midi = ft["midi"]
    free = (
        (10 * np.log10(smooth["voc"] + EPS) >= vocal_level + FILL_MIN_LEVEL_DB)
        & (10 * np.log10((smooth["voc"] + EPS) / (smooth["inst"] + EPS)) >= FILL_MIN_RATIO_DB)
        & (smooth["side"] <= FILL_MAX_SIDE * smooth["voc"])
        & (ft["prominence"] >= MIN_PROMINENCE)
        & (midi - register <= FILL_ABOVE)
        & (register - midi <= FILL_BELOW)
    )
    for s in _spans(notes, n):
        free[max(0, s.start - 2) : s.stop + 3] = False
    out, a = [], None
    for k in range(n + 1):
        if a is not None and (
            k == n or not free[k] or abs(midi[k] - np.median(midi[a:k])) > FILL_STEP
        ):
            if (k - a) * HOP / SR >= contour.PARAMS["min_note_s"]:
                pitch = int(round(float(np.median(midi[a:k]))))
                out.append({"onset_s": a * HOP / SR, "offset_s": k * HOP / SR, "pitch": pitch})
            a = None
        if a is None and k < n and free[k]:
            a = k
    return out


def lead_notes(
    result: dict, vocals: np.ndarray, instrumental: np.ndarray, rate: int
) -> tuple[list[dict], dict]:
    """`usn.contour` result and the stereo stems -> (notes of the lead voice, stamp)."""
    f0 = np.array([f["f0_hz"] or np.nan for f in result["frames"]], float)
    return select(result["notes"], features(vocals, instrumental, rate, f0))


def select(notes: list[dict], ft: dict) -> tuple[list[dict], dict]:
    """`gate` and `fill` together, ordered by onset."""
    kept, added = gate(notes, ft), fill(notes, ft)
    stamp = {"notes": len(notes), "dropped": len(notes) - len(kept), "added": len(added)}
    return sorted(kept + added, key=lambda n: n["onset_s"]), stamp
