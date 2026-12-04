# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-refscreen: result-independent GAP/BPM plausibility screen of reference .txt (SP-C3).

A reference with a wrong GAP or BPM must never count as a model or player error. The screen reads
only the song's own .txt and its own audio (never any candidate or player output): the notes the
file's BPM/GAP imply are correlated with the audio over a window of GAP offsets and a set of BPM
scale ratios. Frozen methods (`refscreen-vN.toml`):
  v1  note onsets vs audio onset novelty (RMS rise, as in `usn.beatgrid`); drums dominate real
      mixes, so it finds no evidence there (525/525 unknown on the owner corpus).
  v2  note pitch classes (one-hot while a note sounds) vs the vocal-band chroma of the mix.

Verdict per song (`ok` | `flagged` | `unknown`):
  ok       the declared (GAP, BPM) peak is evidence (>= z_min sigma) and no alternative beats it.
  flagged  an alternative (offset, scale) peak is clearly stronger than the declared one;
           reason RC-REF-GAP (scale ~ 1, offset elsewhere) or RC-REF-BPM (scale differs).
  unknown  anything else: too few notes/short or silent audio, unsupported audio, no peak above
           z_min, or an ambiguous pair of peaks. Ambiguity is never resolved to ok.
Flagged and unknown references are excluded from DS-GATE-C and DS-CUR until independently resolved
(`usn-corpus gate-c/screen --refscreen FILE`); the original files are never modified.

Output (`refscreen-vN.json`, exclusive creation): ids with verdict and reason codes plus counts;
no titles, lyrics, audio or paths. Audio: 16-bit PCM WAV directly; mp3/flac/m4a etc. decoded to
mono PCM by a host ffmpeg piped to memory (arm's length, eval-only, see
docs/legal/third-party.md); undecodable: unknown.

Prototype assumptions: R-1 the mix stands in for the vocal (a wrong reference shifts all notes
together, so the mix suffices when the melody is audible in it); R-2 note times are
the notes' start_s/duration_s from the declared BPM/GAP; R-3 one constant tempo, so a BPM error
is a global scale of the note times about 0 (the GAP offset is searched jointly); R-4 sigma = std
of the correlation over the offset window excluding +-declared_tol_s around the peak.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tomllib
import wave
from collections import Counter
from pathlib import Path

import numpy as np

from usn import codec, corpus
from usn.corpus import CorpusError
from usn.paths import PathError, fail_json, resolve

CONFIG_DIR = Path(__file__).parent
REASONS = {
    "RC-REF-GAP": "audio supports a clearly different GAP than the file declares",
    "RC-REF-BPM": "audio supports a clearly different BPM (time scale) than the file declares",
    "RC-REF-AUDIO-UNSUPPORTED": (
        "audio missing, undecodable (no PCM WAV, ffmpeg failing) or too short"
    ),
    "RC-REF-NOTES-FEW": "fewer note onsets than [verdict] min_notes",
    "RC-REF-NO-EVIDENCE": "no declared or alternative peak reaches z_min (silent, unrelated audio)",
    "RC-REF-AMBIGUOUS": "an alternative peak rivals the declared one without clearly beating it",
}


def load_config(version: str, directory: Path = CONFIG_DIR) -> tuple[dict, str]:
    path = directory / f"refscreen-{version}.toml"
    try:
        raw = path.read_bytes()
    except OSError:
        raise CorpusError(f"no frozen refscreen config {path.name}") from None
    return tomllib.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


DECODE_RATE = 22050
DECODE_TIMEOUT_S = 300


def _decode_ffmpeg(path: Path, rate: int = DECODE_RATE) -> tuple[np.ndarray, int] | None:
    """Any audio as mono 16-bit PCM via host ffmpeg piped to stdout (no copy written)."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", "1"]
    cmd += ["-ar", str(rate), "-f", "s16le", "-"]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=DECODE_TIMEOUT_S, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    data = np.frombuffer(p.stdout[: len(p.stdout) // 2 * 2], dtype="<i2")
    return (data.astype(np.float32) / 32768, rate) if data.size else None


def read_mono(path: Path) -> tuple[np.ndarray, int] | None:
    """Audio as mono float: 16-bit PCM WAV directly, others via host ffmpeg; None if unusable."""
    return _read_wav(path) or _decode_ffmpeg(path)


def _read_wav(path: Path) -> tuple[np.ndarray, int] | None:
    try:
        with wave.open(str(path), "rb") as w:
            if w.getsampwidth() != 2 or w.getcomptype() != "NONE":
                return None
            nch, rate = w.getnchannels(), w.getframerate()
            data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    except (wave.Error, EOFError, OSError):
        return None
    if nch < 1 or rate < 1 or data.size < nch:
        return None
    x = data[: data.size // nch * nch].reshape(-1, nch).astype(np.float32).mean(axis=1) / 32768
    return x, rate


def novelty(x: np.ndarray, rate: int, cfg: dict) -> np.ndarray:
    """Smoothed positive RMS rise per hop, normalised to unit peak (zeros if silent)."""
    hop = max(1, round(cfg["audio"]["hop_s"] * rate))
    n = len(x) // hop
    if n < 4:
        return np.zeros(0)
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    nov = np.maximum(np.diff(rms, prepend=0.0), 0.0)
    w = max(1, round(cfg["audio"]["smooth_s"] / cfg["audio"]["hop_s"]))
    kern = np.bartlett(2 * w + 1)
    nov = np.convolve(nov, kern / kern.sum(), mode="same")
    peak = nov.max()
    return nov / peak if peak > 0 else nov


def _scores(onsets: np.ndarray, nov: np.ndarray, scale: float, cfg: dict):
    """-> (lags_s, z) of the onset train (times * scale) against the novelty."""
    hop, m = cfg["audio"]["hop_s"], len(nov)
    idx = np.round(onsets * scale / hop).astype(int)
    idx = idx[(idx >= 0) & (idx < m)]
    x = np.zeros(m)
    np.add.at(x, idx, 1.0)
    size = 1 << (2 * m - 1).bit_length()
    corr = np.fft.irfft(np.conj(np.fft.rfft(x, size)) * np.fft.rfft(nov, size), size)
    k = round(cfg["search"]["offset_max_s"] / hop)
    lags = np.arange(-k, k + 1)
    c = corr[lags % size]
    return lags * hop, c


def _peak(lags: np.ndarray, c: np.ndarray, lo: float, hi: float, tol: float):
    """Best (z, offset_s) with offset in [lo, hi]; sigma from the lags outside +-tol of it."""
    sel = (lags >= lo) & (lags <= hi)
    i = int(np.argmax(np.where(sel, c, -np.inf)))
    rest = c[np.abs(lags - lags[i]) > tol]
    sd = rest.std() if rest.size > 1 else 0.0
    if sd <= 1e-12:
        return 0.0, float(lags[i])
    return float((c[i] - rest.mean()) / sd), float(lags[i])


def evaluate(onsets: list[float], x: np.ndarray, rate: int, cfg: dict) -> dict:
    """refscreen/1: note onsets against audio onset novelty (RMS rise)."""
    nov = novelty(x, rate, cfg)
    t = np.asarray(onsets, dtype=float)
    return _decide(
        len(onsets), len(nov) * cfg["audio"]["hop_s"], lambda sc: _scores(t, nov, sc, cfg), cfg
    )


def chroma(x: np.ndarray, rate: int, cfg: dict) -> tuple[np.ndarray, float]:
    """Vocal-band pitch-class energy per frame, (frames, 12) and the hop in s.

    Log-compressed STFT magnitudes summed per pitch class (C = 0), standardised per frame; the
    2 s moving average per class is removed so sustained key/bass tones do not mask notes.
    """
    a = cfg["audio"]
    nfft, hop = a["nfft"], max(1, round(a["hop_s"] * rate))
    n = (len(x) - nfft) // hop
    if n < 4:
        return np.zeros((0, 12)), hop / rate
    f = np.fft.rfftfreq(nfft, 1 / rate)
    band = (f >= a["fmin_hz"]) & (f <= a["fmax_hz"])
    pc = np.round(69 + 12 * np.log2(f[band] / 440)).astype(int) % 12
    win, out = np.hanning(nfft), np.zeros((n, 12))
    for s0 in range(0, n, 256):
        idx = np.arange(nfft)[None, :] + hop * np.arange(s0, min(n, s0 + 256))[:, None]
        mag = np.log1p(a["compress"] * np.abs(np.fft.rfft(x[idx] * win, axis=1))[:, band])
        for k in range(12):
            out[s0 : s0 + len(idx), k] = mag[:, pc == k].sum(axis=1)
    out -= out.mean(axis=1, keepdims=True)
    out /= out.std(axis=1, keepdims=True) + 1e-9
    w = max(1, round(a["trend_s"] / (hop / rate)) | 1)
    kern = np.ones(w) / w
    out -= np.stack([np.convolve(out[:, k], kern, mode="same") for k in range(12)], axis=1)
    return out, hop / rate


def evaluate_notes(
    notes: list[tuple[float, float, int]], x: np.ndarray, rate: int, cfg: dict
) -> dict:
    """refscreen/2: (start_s, duration_s, pitch) notes against the mix's pitch-class energy.

    The score of a (scale, offset) hypothesis is the correlation of the notes' pitch-class
    template (one-hot per frame while a note sounds) with the chroma of the mix.
    """
    c12, hop = chroma(x, rate, cfg)
    n = len(c12)
    size = 1 << (2 * max(n, 1) - 1).bit_length()
    fc = np.fft.rfft(c12, size, axis=0) if n else None
    k = round(cfg["search"]["offset_max_s"] / hop)
    lags = np.arange(-k, k + 1)

    def scores(scale: float):
        tpl = np.zeros((n, 12))
        for st, du, p in notes:
            a = round(st * scale / hop)
            if a < n:
                tpl[a : min(n, max(a + 1, round((st + du) * scale / hop))), p % 12] = 1
        corr = np.fft.irfft((np.conj(np.fft.rfft(tpl, size, axis=0)) * fc).sum(axis=1), size)
        return lags * hop, corr[lags % size]

    return _decide(len(notes), n * hop, scores, cfg)


def _decide(n_notes: int, audio_s: float, scores, cfg: dict) -> dict:
    """Verdict of one song: {verdict, reasons, z_declared, z_alt, alt_offset_s, alt_scale}."""
    v, s = cfg["verdict"], cfg["search"]
    out = {"verdict": "unknown", "reasons": [], "z_declared": None, "z_alt": None}
    if n_notes < v["min_notes"]:
        out["reasons"] = ["RC-REF-NOTES-FEW"]
        return out
    if audio_s < v["min_audio_s"]:
        out["reasons"] = ["RC-REF-AUDIO-UNSUPPORTED"]
        return out
    fine = np.arange(-s["fine_scale_max"], s["fine_scale_max"] + 1e-9, s["fine_scale_step"]) + 1
    scales = sorted({1.0, *(round(float(f), 4) for f in fine), *s["scales"]})
    tol, big = s["declared_tol_s"], s["offset_max_s"]
    gap_min = s.get("gap_min_offset_s", tol)
    z_decl, z_alt, alt = 0.0, 0.0, (0.0, 1.0)
    for sc in scales:
        lags, c = scores(sc)
        if abs(sc - 1) <= s["scale_tol"]:
            z, _ = _peak(lags, c, -tol, tol, tol)
            z_decl = max(z_decl, z)
            # same-scale alternative: a different GAP offset
            za, off = max(_peak(lags, c, -big, -gap_min, tol), _peak(lags, c, gap_min, big, tol))
            cand = (za, sc, off)
        else:
            z, o = _peak(lags, c, -big, big, tol)
            cand = (z, sc, o)
        if cand[0] > z_alt:
            z_alt, alt = cand[0], (cand[2], cand[1])
    out |= {"z_declared": round(z_decl, 2), "z_alt": round(z_alt, 2)}
    out |= {"alt_offset_s": round(alt[0], 3), "alt_scale": alt[1]}
    if (
        z_alt >= v["z_min"]
        and z_alt >= v["alt_ratio"] * z_decl
        and z_alt - z_decl >= v["alt_margin"]
    ):
        out["verdict"] = "flagged"
        out["reasons"] = ["RC-REF-GAP" if abs(alt[1] - 1) <= s["scale_tol"] else "RC-REF-BPM"]
    elif max(z_decl, z_alt) < v["z_min"]:
        out["reasons"] = ["RC-REF-NO-EVIDENCE"]
    elif z_decl >= v["z_min"] and (z_alt < v["z_min"] or z_decl >= z_alt):
        out["verdict"] = "ok"
    else:
        out["reasons"] = ["RC-REF-AMBIGUOUS"]
    return out


def note_onsets(model: dict) -> list[float]:
    return sorted(n["start_s"] for v in model["voices"] for ln in v["lines"] for n in ln["notes"])


def note_list(model: dict) -> list[tuple[float, float, int]]:
    notes = [n for v in model["voices"] for ln in v["lines"] for n in ln["notes"]]
    return sorted((n["start_s"], n["duration_s"], n["pitch"]) for n in notes)


def screen_record(root: Path, rec: dict, cfg: dict) -> dict:
    """Verdict of one manifest record (re-parses the .txt; hash must match the manifest)."""
    data = (root / rec["txt"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != rec["txt_sha256"]:
        raise CorpusError("corpus changed since the manifest was written; rebuild the manifest")
    res = codec.parse(data)
    if res.model is None:
        return {"verdict": "unknown", "reasons": ["RC-REF-NOTES-FEW"]}
    audio = read_mono(root / rec["audio"]) if rec["audio"] else None
    if audio is None:
        return {"verdict": "unknown", "reasons": ["RC-REF-AUDIO-UNSUPPORTED"]}
    if cfg["procedure"] == "refscreen/1":
        return evaluate(note_onsets(res.model), *audio, cfg)
    return evaluate_notes(note_list(res.model), *audio, cfg)


def run(version: str, manifest: Path, root: Path | None = None) -> dict:
    cfg, cfg_sha = load_config(version)
    recs, man_sha = corpus.load_manifest(manifest)
    root = root or resolve("USN_CORPUS_DIR")
    if not root.is_dir():
        raise CorpusError("USN_CORPUS_DIR is not a directory")
    songs, seen = {}, set()
    for rec in sorted(recs, key=lambda r: (r["id"] or "", r["txt"])):
        if rec["id"] is None or rec["id"] in seen:
            continue
        seen.add(rec["id"])
        r = screen_record(root, rec, cfg)
        songs[rec["id"]] = {"verdict": r["verdict"], "reasons": r["reasons"]}
    counts = Counter(s["verdict"] for s in songs.values())
    by_reason = Counter(c for s in songs.values() for c in s["reasons"])
    doc = {"version": version, "procedure": cfg["procedure"], "config_sha256": cfg_sha}
    doc |= {"manifest_sha256": man_sha, "reasons": REASONS, "counts": dict(sorted(counts.items()))}
    doc |= {"by_reason": dict(sorted(by_reason.items())), "songs": songs}
    name = f"refscreen-{version}.json"
    corpus.write_frozen(corpus.SPLIT_DIR / name, doc)
    return {"written": f"docs/evidence/splits/{name}", **doc["counts"]}


def load_verdicts(path: Path) -> dict[str, dict]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not str(doc.get("procedure", "")).startswith("refscreen/"):
        raise CorpusError(f"{path}: not a refscreen result")
    return doc["songs"]


def not_ok_ids(path: Path) -> set[str]:
    """Ids whose reference is flagged or unknown: excluded until independently resolved."""
    return {i for i, s in load_verdicts(path).items() if s["verdict"] != "ok"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-refscreen", description=__doc__.split("\n")[0])
    ap.add_argument("--version", required=True, help="frozen refscreen-vN.toml, e.g. v1")
    ap.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus.jsonl")
    a = ap.parse_args(argv)
    try:
        man = a.manifest or resolve("USN_WORK_DIR") / "manifests" / "corpus.jsonl"
        out = run(a.version, man)
    except PathError as e:
        return fail_json(e)
    except (CorpusError, OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps({"ok": True, **out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
