# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""A hand-made chart beside a plain file, fitted to our own audio (issue #826, PFS-53).

The player saved a chart `.txt` (for example from USDB) next to a plain audio or video file. The
chart's times belong to the audio it was made on, not necessarily to this file. The chart is used
only when it passes a fit check against the pitch of our own vocal stem, and then with `#GAP`,
`#BPM` and `#VIDEOGAP` refitted:

- F-1 Candidates: `.txt` files of the plain file's folder whose `#MP3`/`#AUDIO` names no existing
  file, or names the plain file itself. Single voice, pitched notes only count (freestyle and rap
  have no sung pitch).
- F-2 Offset, then tempo: a chart time `tau` maps to our time `t = m + s * (tau - pivot)` (`pivot` =
  middle of the sung span of the chart, so offset and tempo hardly interact). A coarse grid over
  `m` (OFFSET_RANGE_S) and `s` (TEMPO_RANGE) finds the best candidates by *pitch agreement*: the
  share of the chart's sung frames in which our vocal stem sings the same pitch class (octaves
  do not count, as in scoring) within PITCH_TOL; the best few are refined on a fine grid. The
  fine fit is then moved onto the rise of the vocal stem's loudness at the chart's note starts
  (a note start is a syllable start; this places a hand-made chart to about 25 ms where the pitch
  alone leaves 60 ms), plus ONSET_BIAS_S: a hand-made chart starts its notes that long after the
  rise.
- F-3 Accepted only when all three hold at the fit: pitch agreement >= MIN_PITCH_AGREEMENT, onset
  agreement (share of the chart's note starts with a rise of our stem within ONSET_TOL_S)
  >= MIN_ONSET_AGREEMENT, and a per-section check: sections of about SECTION_S of sung chart time
  each need MIN_SECTION_AGREEMENT at the fitted times (a local shift of up to SECTION_SHIFT_S is
  allowed, nothing more), together at least MIN_SECTION_SHARE of the sung time. A chart of
  another song, another mix, or one with an extra or missing part fails here.
- F-4 The chart must end inside our audio.
- F-5 Result: the chart as a classic song of our audio (`#AUDIO` = the plain file, the kept stems),
  its text and notes unchanged, `#GAP`/`#BPM` (and `#START`, `#END`, `#PREVIEWSTART`,
  `#VIDEOGAP`) refitted, every other header (`#PROVIDEDBY`, `#CREATOR`, ...) kept.

The thresholds were set on the 7 DS-DEV reference charts before any held-out song was read
(KPI-G40; `docs/evidence/reports/chart-fit.md`).
"""

import copy
import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from usn import codec, songmodel

from usn_prep import song

OFFSET_RANGE_S = 20.0
TEMPO_RANGE = 0.04
COARSE_OFFSET_STEP_S = 0.025
COARSE_TEMPO_STEP = 0.01
COARSE_SKIP = 5
SAMPLE_S = 0.01
ENV_HOP_S = 0.005
PITCH_TOL = 1.0  # semitones, on the circle of pitch classes
ONSET_TOL_S = 0.06
ONSET_MIN_RISE = 0.5  # dB per ENV_HOP_S that counts as a rise of the vocal stem
ENV_SMOOTH = 5  # frames of the loudness-rise envelope
REFINE_OFFSET_S = 0.1
REFINE_STEP_S = 0.005
REFINE_SMOOTH_S = 0.03
ONSET_BIAS_S = 0.010  # a chart's note starts this long after the rise of the sung syllable
SECTION_S = 15.0
SECTION_SHIFT_S = 0.3
MIN_NOTES = 20
MIN_PITCH_AGREEMENT = 0.6
MIN_ONSET_AGREEMENT = 0.6
MIN_SECTION_AGREEMENT = 0.3
MIN_SECTION_SHARE = 0.8
END_TOL_S = 0.05
PITCHED = ("normal", "golden")


class Rejected(Exception):
    def __init__(self, reason: str, **facts):
        super().__init__(reason)
        self.reason, self.facts = reason, facts


@dataclass
class Track:
    """Our vocal stem: pitch per analysis frame (NaN where nothing is sung) and its length."""

    t0: float
    hop: float
    midi: np.ndarray
    duration: float
    env: np.ndarray = field(default_factory=lambda: np.zeros(0))  # smoothed loudness rise
    env_hop: float = ENV_HOP_S
    peaks: np.ndarray = field(default_factory=lambda: np.zeros(0))  # times of the rises

    @classmethod
    def from_frames(cls, times, f0_hz, duration: float, env, env_hop: float = ENV_HOP_S):
        """`times` and `f0_hz` (NaN or None: unvoiced) of the pitch frames of the vocal stem and its
        loudness-rise envelope `env` (`onset_envelope`)."""
        t = np.asarray(times, dtype=float)
        f0 = np.array([np.nan if v is None else v for v in f0_hz], dtype=float)
        env = np.asarray(env, dtype=float)
        if len(t) < 3 or len(env) < 3:
            raise Rejected("no_audio_pitch")
        midi = np.full(len(t), np.nan)
        ok = np.isfinite(f0) & (f0 > 0)
        midi[ok] = 69.0 + 12.0 * np.log2(f0[ok] / 440.0)
        w = np.hanning(ENV_SMOOTH + 2)[1:-1]
        env = np.convolve(env, w / w.sum(), mode="same")
        top = (env[1:-1] > env[:-2]) & (env[1:-1] >= env[2:])
        peaks = (np.flatnonzero(top & (env[1:-1] >= ONSET_MIN_RISE)) + 1) * env_hop
        return cls(float(t[0]), float(np.median(np.diff(t))), midi, float(duration), env,
                   env_hop, peaks)  # fmt: skip


def onset_envelope(x: np.ndarray, rate: int) -> tuple[np.ndarray, float]:
    """Rise of the loudness of the vocal stem (mono samples), per ENV_HOP_S: (envelope, hop)."""
    import librosa

    hop = max(1, round(rate * ENV_HOP_S))
    rms = librosa.feature.rms(y=x.astype(np.float32), frame_length=4 * hop, hop_length=hop)[0]
    db = 20.0 * np.log10(np.maximum(rms, 1e-5))
    db = np.convolve(db, np.ones(3) / 3.0, mode="same")
    return np.maximum(np.diff(db, prepend=db[0]), 0.0), hop / rate


@dataclass
class Chart:
    """The sung part of a chart (seconds of the chart's own audio)."""

    model: dict
    start: np.ndarray  # pitched notes
    end: np.ndarray
    midi: np.ndarray
    lines: list  # (first_s, last_s) per line of pitched notes

    @classmethod
    def from_model(cls, model: dict) -> "Chart":
        if len(model["voices"]) != 1:
            raise Rejected("duet")
        notes, lines = [], []
        for line in model["voices"][0]["lines"]:
            sung = [n for n in line["notes"] if n["kind"] in PITCHED]
            if not sung:
                continue
            for n in sung:
                notes.append((n["start_s"], n["start_s"] + n["duration_s"], n["pitch"]))
            lines.append((sung[0]["start_s"], notes[-1][1]))
        if len(notes) < MIN_NOTES:
            raise Rejected("too_few_notes", notes=len(notes))
        arr = np.array(notes, dtype=float)
        order = np.argsort(arr[:, 0], kind="stable")
        arr = arr[order]
        return cls(model, arr[:, 0], arr[:, 1], arr[:, 2], lines)

    def samples(self) -> tuple[np.ndarray, np.ndarray]:
        """Chart times (every SAMPLE_S inside a pitched note) and the note pitch there."""
        tau, pitch = [], []
        for a, b, p in zip(self.start, self.end, self.midi, strict=True):
            n = max(1, int((b - a) / SAMPLE_S))
            tau.append(a + (np.arange(n) + 0.5) * SAMPLE_S)
            pitch.append(np.full(n, p))
        return np.concatenate(tau), np.concatenate(pitch)


def _agreement(track: Track, tau, pitch, m: float, s: float, pivot: float) -> float:
    """Share of chart-sung frames (inside our audio) where we sing the same pitch class."""
    t = m + s * (tau - pivot)
    i = np.rint((t - track.t0) / track.hop).astype(int)
    inside = (i >= 0) & (i < len(track.midi))
    if inside.sum() < 0.5 * len(tau):
        return 0.0
    ours = track.midi[i[inside]]
    d = np.abs(((ours - pitch[inside] + 6.0) % 12.0) - 6.0)
    return float(np.sum(d <= PITCH_TOL)) / float(inside.sum())  # NaN <= x is False


def _grid(centre: float, half: float, step: float) -> np.ndarray:
    return centre + step * np.arange(-round(half / step), round(half / step) + 1)


def search(track: Track, chart: Chart) -> dict:
    """F-2: the best (m, s) and its pitch agreement; `pivot` is the middle of the sung chart."""
    tau, pitch = chart.samples()
    pivot = 0.5 * (chart.start[0] + chart.end.max())
    coarse = []
    for s in _grid(1.0, TEMPO_RANGE, COARSE_TEMPO_STEP):
        for m in _grid(pivot, OFFSET_RANGE_S, COARSE_OFFSET_STEP_S):
            # every COARSE_SKIP-th sample: the grid is coarse, the answer need not be exact
            coarse.append((_agreement(track, tau[::COARSE_SKIP], pitch[::COARSE_SKIP], m, s, pivot),
                           m, s))  # fmt: skip
    coarse.sort(reverse=True)
    peaks: list[tuple[float, float, float]] = []
    for c in coarse:  # best few, at least 1 s apart in offset
        if all(abs(c[1] - p[1]) > 1.0 for p in peaks):
            peaks.append(c)
        if len(peaks) == 3:
            break
    best = (-1.0, 0.0, 1.0)
    for _a, m0, s0 in peaks:
        cur = (_agreement(track, tau, pitch, m0, s0, pivot), m0, s0)
        for half_m, step_m, half_s, step_s in (
            (0.15, 0.01, 0.0075, 0.0005),
            (0.02, 0.002, 0.001, 0.0001),
        ):
            for s in _grid(cur[2], half_s, step_s):
                for m in _grid(cur[1], half_m, step_m):
                    a = _agreement(track, tau, pitch, m, s, pivot)
                    # equal agreement (a plateau): the tempo nearest to the chart's own wins
                    if a > cur[0] + 1e-9 or (
                        a > cur[0] - 1e-9 and abs(s - 1.0) < abs(cur[2] - 1.0) - 1e-12
                    ):
                        cur = (max(a, cur[0]), m, s)
        best = max(best, cur)
    a, m, s = best
    if abs(s - 1.0) < 2e-4:  # no tempo change worth a rewritten #BPM
        s = 1.0
        a = max(a, _agreement(track, tau, pitch, m, s, pivot))
    return {"pitch_agreement": float(a), "m": float(m), "s": float(s), "pivot": float(pivot)}


def _env_at(track: Track, t: np.ndarray) -> np.ndarray:
    i = np.clip(np.rint(t / track.env_hop).astype(int), 0, len(track.env) - 1)
    return track.env[i]


def refine(track: Track, chart: Chart, fit: dict) -> dict:
    """F-2b: the loudness rise of our stem places the chart more exactly than its pitch (a note
    start is a syllable start): the offset at the note starts of the chart, over a small range
    around the pitch fit (the tempo of the pitch fit stays: it is the more exact one). The score of
    an offset is smoothed over REFINE_SMOOTH_S, so a plateau of equally good offsets gives its
    middle, not a random edge. Then the bias of how a chart's note starts follow the rise."""
    m0, s, pivot = fit["m"], fit["s"], fit["pivot"]
    ms = _grid(m0, REFINE_OFFSET_S, REFINE_STEP_S)
    kernel = np.hanning(2 * round(REFINE_SMOOTH_S / REFINE_STEP_S) + 3)[1:-1]
    kernel /= kernel.sum()
    raw = np.array([_env_at(track, m + s * (chart.start - pivot)).mean() for m in ms])
    smooth = np.convolve(np.pad(raw, len(kernel) // 2, mode="edge"), kernel, mode="valid")
    return {**fit, "m": float(ms[int(np.argmax(smooth))]) + ONSET_BIAS_S}


def onset_agreement(track: Track, chart: Chart, fit: dict) -> float:
    """Share of the chart's note starts with a rise of our stem within ONSET_TOL_S."""
    if not len(track.peaks):
        return 0.0
    t = fit["m"] + fit["s"] * (chart.start - fit["pivot"])
    j = np.searchsorted(track.peaks, t)
    near = np.minimum(
        np.abs(t - track.peaks[np.clip(j - 1, 0, len(track.peaks) - 1)]),
        np.abs(t - track.peaks[np.clip(j, 0, len(track.peaks) - 1)]),
    )
    return float(np.mean(near <= ONSET_TOL_S))


def sections(chart: Chart) -> list[tuple[float, float]]:
    """Groups of whole lines of about SECTION_S sung chart time (the last one may be shorter)."""
    out, first, last = [], None, None
    for a, b in chart.lines:
        if first is None:
            first = a
        last = b
        if last - first >= SECTION_S:
            out.append((first, last))
            first = None
    if first is not None:
        if out and last - first < 0.5 * SECTION_S:
            out[-1] = (out[-1][0], last)
        else:
            out.append((first, last))
    return out


def section_check(track: Track, chart: Chart, fit: dict) -> dict:
    """F-3: agreement per section at the fitted times, allowing a local shift."""
    tau, pitch = chart.samples()
    good = total = 0.0
    rows = []
    for a, b in sections(chart):
        pick = (tau >= a) & (tau < b)
        if not pick.any():
            continue
        best = (-1.0, 0.0)
        for d in _grid(0.0, SECTION_SHIFT_S, 0.02):
            v = _agreement(track, tau[pick], pitch[pick], fit["m"] + d, fit["s"], fit["pivot"])
            if v > best[0] + 1e-9 or (abs(v - best[0]) <= 1e-9 and abs(d) < abs(best[1])):
                best = (v, d)
        weight = float(pick.sum())
        total += weight
        ok = best[0] >= MIN_SECTION_AGREEMENT
        good += weight if ok else 0.0
        rows.append({"from_s": round(a, 2), "agreement": round(best[0], 3),
                     "shift_s": round(float(best[1]), 3), "ok": ok})  # fmt: skip
    return {"share": good / total if total else 0.0, "sections": rows}


def check(track: Track, chart: Chart) -> dict:
    """F-2, F-3, F-4: the fit and its verdict; `accepted` or `reason`."""
    fit = refine(track, chart, search(track, chart))
    fit["pitch_agreement"] = float(
        _agreement(track, *chart.samples(), fit["m"], fit["s"], fit["pivot"])
    )
    onset = onset_agreement(track, chart, fit)
    sec = section_check(track, chart, fit)
    end = float(fit["m"] + fit["s"] * (chart.end.max() - fit["pivot"]))
    start = float(fit["m"] + fit["s"] * (chart.start[0] - fit["pivot"]))
    out = {**fit, "onset_agreement": onset, "section_share": sec["share"],
           "sections": sec["sections"], "end_s": end, "start_s": start}  # fmt: skip
    if fit["pitch_agreement"] < MIN_PITCH_AGREEMENT:
        out["reason"] = "pitch_disagrees"
    elif onset < MIN_ONSET_AGREEMENT:
        out["reason"] = "onsets_disagree"
    elif sec["share"] < MIN_SECTION_SHARE:
        out["reason"] = "section_disagrees"
    elif start < -END_TOL_S or end > track.duration + END_TOL_S:
        out["reason"] = "outside_audio"
    out["accepted"] = "reason" not in out
    return out


def _clip(v: float | None, limit: float) -> float | None:
    return None if v is None else round(min(max(v, 0.0), limit), 3)


def refit(model: dict, fit: dict, source: Path, stems: dict | None, duration: float) -> dict:
    """F-5: the chart model with our timing; its notes (beats and text) stay as they are."""
    m = copy.deepcopy(model)
    t = m["timing"]
    s = fit["s"]
    a = fit["m"] - s * fit["pivot"]  # our time = a + s * chart time
    beat_s = t["beat_s"] if s == 1.0 else round(s * t["beat_s"], 9)
    bpm = t["bpm"] if s == 1.0 else round(15.0 / beat_s, 4)
    beat_s = 15.0 / bpm
    gap = a + s * t["gap_s"]
    # #GAP is never negative: the first `k` beats go into the gap instead
    k = max(0, math.ceil(round(-gap / beat_s, 6)))
    shift = -k
    gap = round(gap + k * beat_s, 3)

    medley = t["medley"]
    if medley:
        b0 = round((medley["start_s"] - t["gap_s"]) / t["beat_s"]) + shift
        b1 = round((medley["end_s"] - t["gap_s"]) / t["beat_s"]) + shift
        medley = {"start_s": gap + b0 * beat_s, "end_s": gap + b1 * beat_s}
    video_gap = t["video_gap_s"]
    t.update(bpm=bpm, beat_s=beat_s, gap_s=gap, medley=medley,
             start_s=_clip(None if t["start_s"] is None else a + s * t["start_s"], duration),
             end_s=_clip(None if t["end_s"] is None else a + s * t["end_s"], duration),
             preview_start_s=_clip(None if t["preview_start_s"] is None
                                   else a + s * t["preview_start_s"], duration),
             video_gap_s=None if video_gap is None else round(video_gap - a, 3))  # fmt: skip
    for voice in m["voices"]:
        for line in voice["lines"]:
            for n in line["notes"]:
                n["start_beat"] += shift
                n["start_s"] = round(gap + n["start_beat"] * beat_s, codec.TIME_DIGITS)
                n["duration_s"] = round(n["duration_beat"] * beat_s, codec.TIME_DIGITS)
    media = m["media"]
    media["audio"] = source.name
    media["accompaniment"] = stems["instrumental"] if stems else None
    media.pop("vocals", None)
    if stems:
        media["vocals"] = stems["vocals"]
    own_video = source.suffix.lower() in (".mp4", ".m4v", ".mov")
    folder = source.parent
    if own_video:  # the plain video file belongs to its own audio: no gap
        media["video"], t["video_gap_s"] = source.name, None
    elif not (media["video"] and (folder / media["video"]).is_file()):
        media["video"], t["video_gap_s"] = None, None
    if media["cover"] and not (folder / media["cover"]).is_file():
        media["cover"] = None
    m["provenance"] = {"origin": "classic", "stamp": None,
                       "source": m["provenance"]["source"]}  # fmt: skip
    if errs := songmodel.verify_model(m):
        raise Rejected("model_invalid", detail="; ".join(errs[:3]))
    return m


# the game's own files: what it generated, and what the player exported from it for correction
OWN_HEADERS = (b"#USNOVA-GENERATED:", b"#USNOVA-EXPORT:")


def _ours(data: bytes) -> bool:
    """A song file this game wrote or exported: never a hand-made chart."""
    head = []
    for line in data.split(b"\n"):
        if not line.startswith((b"#", b"\xef\xbb\xbf#")):
            break
        head.append(line.removeprefix(b"\xef\xbb\xbf"))
    return any(line.startswith(OWN_HEADERS) for line in head)


def candidates(source: Path) -> list[Path]:
    """F-1: the `.txt` files beside `source` that are no song of another audio file."""
    out = []
    try:
        names = sorted(source.parent.iterdir(), key=lambda p: p.name)
    except OSError:
        return out
    for p in names:
        if p.suffix.lower() != ".txt" or not p.is_file():
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        if _ours(data):
            continue
        res = codec.parse(data)
        name = res.model["media"]["audio"] if res.model else ""
        if res.model is None or not name:
            continue
        target = source.parent / Path(name).name
        if Path(name).name == source.name or not target.is_file():
            out.append(p)
    return out


def coverage(model: dict) -> list[list[int]]:
    """`note_coverage` of `prep.json`: whole 50 ms steps that a note covers (the core checks that
    the stored song covers them)."""
    out = []
    for line in model["voices"][0]["lines"]:
        for n in line["notes"]:
            a = math.ceil(n["start_s"] / song.BEAT_S - 1e-9)
            b = math.floor((n["start_s"] + n["duration_s"]) / song.BEAT_S + 1e-9)
            if a < b:
                out.append([a, b])
    return out


def use(source: Path, track: Track, stems: dict | None) -> tuple[bytes | None, dict | None, dict]:
    """The first candidate chart that fits: (song file, model, stamp for `prep.json`) or, without
    one, (None, None, stamp). The stamp lists every candidate with its verdict."""
    data = ((path.name, path.read_bytes()) for path in candidates(source))
    return use_data(source, track, stems, data)


def use_data(source: Path, track: Track, stems: dict | None, candidates_data):
    """Fit in-memory chart candidates using the same checks as local charts."""
    stamp: dict = {"candidates": []}
    for name, data in candidates_data:
        row: dict = {"file": name, "sha256": hashlib.sha256(data).hexdigest()}
        stamp["candidates"].append(row)
        try:
            res = codec.parse(data)
            if res.model is None:
                raise Rejected("unreadable")
            chart = Chart.from_model(res.model)
            verdict = check(track, chart)
            row.update({k: round(v, 4) if isinstance(v, float) else v for k, v in verdict.items()
                        if k != "sections"})  # fmt: skip
            if not verdict["accepted"]:
                row["rejected"] = verdict["reason"]
                continue
            model = refit(res.model, verdict, source, stems, track.duration)
            txt = codec.write(model)
            if not pipeline_ok(model, txt):
                raise Rejected("reimport_failed")
        except Rejected as e:
            row["rejected"] = e.reason
            continue
        except MemoryError:
            raise
        except Exception as e:  # noqa: BLE001 - malformed charts are rejected
            row["rejected"] = f"error:{type(e).__name__}"
            continue
        row["accepted"] = True
        stamp["chart"] = row
        return txt, model, stamp
    return None, None, stamp


def pipeline_ok(model: dict, txt: bytes) -> bool:
    from usn import pipeline

    return bool(pipeline.reimport(model, txt)["ok"])
