# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""SP-K6.R runner on recorded DS-REC-I takes (WP-M4-10, DR-M20, VM-09; a pilot judges nothing).

run     Reads `$USN_WORK_DIR/ds-rec-i/takes.json`, tracks every take that survived the specific
        bleed check (`--bleed-verdicts`), shifts take time to song time (`song_start_s`) and scores
        it with usn.scoring, rules v1: against the classic chart, and against the auto data of
        the product chain in contour mode (as shipped, ADR-0040) and in notes mode. Per take
        delta = auto - classic in % of max. sigma_take / rho_take come from the two takes of a
        singer-song (VM-09), SP-K6.R from usn.metrics.sp_k6_r. False positives: share of generated
        notes and contour ticks outside the sung regions of the take. Per-take rows stay in
        USN_WORK_DIR; the report holds aggregates and song ids as the first 8 hex digits only.
--aggregate OUT  Aggregate the per-song rows of the `usn-eval run --candidate usn.k6r` pass.

The bleed check of #757 is an input, not part of this module: a take with `bleed_suspect` and no
verdict stops the run. Rejected takes are listed with count and reason, never deleted. No threshold
or chain parameter is read from or changed by these figures; F and Q are not judged (n < 30,
KPI-13): the report calls sp_k6_r without sigma_take.
"""

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from usn import chainscore, fixtures, gt, metrics, scoring, selfcheck
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.k6r-pilot/0"
RULES = scoring.PRODUCT_RULES
MIN_CONFIDENCE = 0.5
REGION_TOL_S = 0.25  # a time counts as sung when a voiced take frame lies this close
MAX_FRAME_GAP_S = 0.1  # voiced frames further apart start a new sung region


class K6rError(ValueError):
    """Input that the pilot cannot score (stops the run)."""


def song_key(song_id: str) -> str:
    """DS-HO songs appear as the first 8 hex digits only."""
    return song_id[:8]


def select_takes(doc: dict, verdicts: dict[str, str | None]) -> tuple[list[dict], list[dict]]:
    """Takes to score and takes excluded by the specific bleed check: `verdicts` maps a take
    file to None (clean) or a reason. A flagged take without verdict is an error."""
    kept, excluded = [], []
    for t in doc["takes"]:
        if t["file"] in verdicts:
            reason = verdicts[t["file"]]
        elif t.get("bleed_suspect"):
            raise K6rError(f"take {t['file']!r} is bleed_suspect and has no verdict (#757)")
        else:
            reason = None
        (excluded if reason else kept).append({**t, "excluded_reason": reason} if reason else t)
    return kept, excluded


def song_track(frames: list[dict], song_start_s: float) -> tuple:
    """Loaded pitch track in song time from usn.reftrack frames {t_s, f0_hz, confidence}."""
    rows = [
        [f["t_s"] - song_start_s, f["f0_hz"], f["confidence"]]
        for f in frames
        if f["t_s"] >= song_start_s
    ]
    return scoring.load_track({"schema": scoring.PITCH_TRACK_SCHEMA, "frames": rows})


def pct(result: dict) -> float:
    return 100.0 * result["total"] / result["max_total"]


def sung_regions(track: tuple) -> list[tuple[float, float]]:
    """Regions of the take with voiced frames (confidence >= 0.5), padded by REGION_TOL_S."""
    times, f0s, confs = track
    out: list[list[float]] = []
    for t, f, c in zip(times, f0s, confs, strict=True):
        if f is None or c < MIN_CONFIDENCE:
            continue
        if out and t - out[-1][1] <= MAX_FRAME_GAP_S:
            out[-1][1] = t
        else:
            out.append([t, t])
    return [(a - REGION_TOL_S, b + REGION_TOL_S) for a, b in out]


def _merge(spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def false_positives(
    gen_notes: list[dict], contour_frames: list[dict], take_track: tuple, duration: float
) -> dict:
    """Generated notes and contour ticks outside the sung regions of the take. `outside`: share of
    generated note time; `contour_outside`: share of voiced contour frames; `gap` / `gap_inner`:
    share of the take's unsung pauses (>= chainscore.GAP_S; inner = between sung parts) that
    generated notes cover (instrumental sections)."""
    regions = sung_regions(take_track)
    total = sum(n["offset_s"] - n["onset_s"] for n in gen_notes)
    inside = sum(
        max(0.0, min(n["offset_s"], b) - max(n["onset_s"], a))
        for n in gen_notes
        for a, b in _merge(regions)
    )
    pauses, inner, last = [], [], None
    for a, b in _merge(regions):
        if a - (0.0 if last is None else last) >= chainscore.GAP_S:
            pauses.append((0.0 if last is None else last, a))
            if last is not None:
                inner.append(pauses[-1])
        last = b
    if last is not None and duration - last >= chainscore.GAP_S:
        pauses.append((last, duration))

    def covered(spans: list[tuple[float, float]]) -> float | None:
        length = sum(b - a for a, b in spans)
        cover = sum(
            max(0.0, min(n["offset_s"], b) - max(n["onset_s"], a))
            for n in gen_notes
            for a, b in spans
        )
        return cover / length if length else None

    notes = {
        "outside": (total - inside) / total if total else 0.0,
        "gap": covered(pauses),
        "gap_inner": covered(inner),
    }
    voiced = [f["t_s"] for f in contour_frames if (f["confidence"] or 0) >= MIN_CONFIDENCE]
    outside = [t for t in voiced if not any(a <= t <= b for a, b in regions)]
    return {
        **notes,
        "contour_outside": len(outside) / len(voiced) if voiced else None,
        "contour_voiced": len(voiced),
    }


def contour_frames(raw: dict | None) -> list[dict]:
    """Voiced frames of a persisted reference contour (`[t_s, f0_hz | null, null]` rows)."""
    return [
        {"t_s": t, "f0_hz": f0, "confidence": 1.0}
        for t, f0, _ in (raw["frames"] if raw else [])
        if f0 is not None
    ]


def score_take(classic: dict, auto: dict, contour: tuple | None, track: tuple) -> dict:
    """Score of one take in % of max: classic chart, auto notes mode, auto contour mode."""
    row = {"classic": pct(scoring.score(classic, track, rules=RULES))}
    row["notes"] = pct(scoring.score(auto, track, rules=RULES))
    if contour is not None:
        row["contour"] = pct(scoring.score(auto, track, rules=RULES, contour=contour))
    return row


def sigma_rho(pairs: list[tuple[float, float]]) -> dict:
    """VM-09: sample SD of the differences between the two takes of a singer-song and Spearman
    rho of take 1 against take 2; None below 2 pairs."""
    diffs = [a - b for a, b in pairs]
    return {
        "n": len(pairs),
        "sigma_take": statistics.stdev(diffs) if len(diffs) > 1 else None,
        "rho_take": metrics.spearman([a for a, _ in pairs], [b for _, b in pairs]),
    }


def take_pairs(rows: list[dict], key: str = "classic") -> list[tuple[float, float]]:
    """(take 1, take 2) scores per singer-song that has both takes."""
    by: dict[tuple, dict[int, float]] = defaultdict(dict)
    for r in rows:
        by[(r["singer"], r["song"])][r["take"]] = r[key]
    return [(v[1], v[2]) for _, v in sorted(by.items()) if 1 in v and 2 in v]


def _mean(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def aggregate(rows: list[dict], excluded: list[dict]) -> dict:
    """Lyric-free aggregates: sigma_take / rho_take (classic side, per song and pooled), per mode
    SP-K6.R without sigma_take (nothing judged), false positives. No verdict."""
    songs = sorted({r["song"] for r in rows})
    per_song = {s: sigma_rho(take_pairs([r for r in rows if r["song"] == s])) for s in songs}
    modes = {}
    for mode in ("contour", "notes"):
        have = [r for r in rows if mode in r]
        modes[mode] = {
            "delta_pct_of_max": [round(r[mode] - r["classic"], 3) for r in have],
            "sp_k6_r": metrics.sp_k6_r([r[mode] for r in have], [r["classic"] for r in have]),
        }
    fp = {
        k: _mean([r["fp"][k] for r in rows if r.get("fp")])
        for k in ("outside", "gap", "gap_inner", "contour_outside")
    }
    reasons: dict[str, int] = defaultdict(int)
    for e in excluded:
        reasons[e["excluded_reason"]] += 1
    return {
        "schema": SCHEMA,
        "rules": scoring.RULESETS[RULES][0],
        "verdict": None,
        "judged": {"F": False, "Q": False, "reason": "pilot: n below 30 pairs (KPI-13)"},
        "takes_scored": len(rows),
        "songs": [song_key(s) if len(s) > 8 else s for s in songs],
        "excluded": {"count": len(excluded), "reasons": dict(sorted(reasons.items()))},
        "sigma_rho_take": {
            "pooled": sigma_rho(take_pairs(rows)),
            "per_song": {song_key(s): v for s, v in per_song.items()},
        },
        "modes": modes,
        "false_positives_mean": fp,
        "false_positives_note": "mean over takes; per take outside the sung regions of that take",
    }


def run(
    work: Path, songs: dict[str, dict], verdicts: dict, track_fn=None, only: str | None = None
) -> tuple[list, dict]:
    """Score all takes under `work`/ds-rec-i (those of song `only` when given). `songs`: song id ->
    {classic_txt, auto_txt, auto_contour (optional)}; `track_fn(wav) -> usn.reftrack dict`
    (default usn.reftrack.track)."""
    if track_fn is None:
        from usn import reftrack

        track_fn = reftrack.track
    base = work / "ds-rec-i"
    doc = json.loads((base / "takes.json").read_text(encoding="utf-8"))
    kept, excluded = select_takes(doc, verdicts)
    if only is not None:
        kept = [t for t in kept if t["song_id"] == only]
        excluded = [t for t in excluded if t["song_id"] == only]
    models: dict[str, tuple] = {}
    rows = []
    for t in kept:
        sid = t["song_id"]
        if sid not in songs:
            raise K6rError(f"no song data for {song_key(sid)}")
        if sid not in models:
            s = songs[sid]
            first = lambda m: m | {"voices": m["voices"][:1]}  # noqa: E731
            classic = first(fixtures.load_model(Path(s["classic_txt"])))
            auto = first(fixtures.load_model(Path(s["auto_txt"])))
            cpath = s.get("auto_contour")
            raw = json.loads(Path(cpath).read_text("utf-8")) if cpath else None
            contour = scoring.load_track(raw, scoring.CONTOUR_SCHEMA) if raw else None
            notes = selfcheck.voices(gt.derive_file(Path(s["auto_txt"])))[0]
            models[sid] = (classic, auto, contour, notes, contour_frames(raw))
        classic, auto, contour, notes, cframes = models[sid]
        ref = track_fn(base / t["file"])
        track = song_track(ref["frames"], t["song_start_s"])
        row = score_take(classic, auto, contour, track)
        dur = max((n["offset_s"] for n in notes), default=0.0)
        fp = false_positives(notes, cframes, track, max(dur, track[0][-1] if track[0] else 0))
        rows.append(row | {"song": sid, "singer": t["singer"], "take": t["take"], "fp": fp})
    return rows, aggregate(rows, excluded)


# --- usn-eval candidate (held-out ledger, KPI-G41) ------------------------------------------

NAME = "k6r"
VERSION = "2"
MODELS = ["spleeter-2stems-onnx"]
ARM = "gated"  # chaingen arm of the shipped worker steps (lead gate, clean-up), reference lyrics
GEN_RUN = "k6r-pilot"  # generated song files hold the reference lyrics: USN_WORK_DIR only


def rows_dir(wd: Path) -> Path:
    return wd / "ds-rec-i" / "k6r-rows"


def evaluate(song: dict, ctx: dict) -> list[float] | None:
    """usn-eval candidate: for a manifest song that has takes, prepare it with the product chain
    (known lyrics, contour as the worker persists it), score its takes, keep per-take rows in
    USN_WORK_DIR and return the contour-mode deltas (auto - classic, % of max); others: None."""
    wd = Path(ctx["work_dir"])
    doc = json.loads((wd / "ds-rec-i" / "takes.json").read_text(encoding="utf-8"))
    if song["id"] not in {t["song_id"] for t in doc["takes"]}:
        return None
    from usn_prep import chaingen

    from usn import rcsim

    out = wd / "runs" / GEN_RUN / "songs"
    out.mkdir(parents=True, exist_ok=True)
    with rcsim.host_lock(3600):
        row = chaingen.one_song((song, GEN_RUN))
    if row.get("arms", {}).get(ARM, {}).get("status") != "ok":
        raise K6rError(f"song {song_key(song['id'])}: preparation failed ({row})")
    root = resolve("USN_CORPUS_DIR")
    paths = {
        "classic_txt": str(root / song["txt"]),
        "auto_txt": str(out / f"{song['id']}.{ARM}.txt"),
        "auto_contour": str(out / f"{song['id']}.{ARM}.contour.json"),
    }
    rows, _ = run(wd, {song["id"]: paths}, {}, only=song["id"])
    rdir = rows_dir(wd)
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / f"{song_key(song['id'])}.json").write_text(
        json.dumps(rows, sort_keys=True, indent=1) + "\n", encoding="utf-8"
    )
    return [round(r["contour"] - r["classic"], 6) for r in rows]


def aggregate_dir(wd: Path) -> dict:
    """Aggregate report of the per-song row files written by `evaluate` (no verdict)."""
    rows = [
        r for f in sorted(rows_dir(wd).glob("*.json")) for r in json.loads(f.read_text("utf-8"))
    ]
    doc = json.loads((wd / "ds-rec-i" / "takes.json").read_text(encoding="utf-8"))
    kept, excluded = select_takes(doc, {})
    if len(rows) != len(kept):
        raise K6rError(f"{len(rows)} scored takes, {len(kept)} expected")
    return aggregate(rows, excluded)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aggregate", type=Path, metavar="REPORT_OUT", help="aggregate row files")
    ap.add_argument("--songs", type=Path, help="JSON: song id -> paths (work dir)")
    ap.add_argument("--bleed-verdicts", type=Path, help="JSON: take file -> reason|null")
    ap.add_argument("--rows-out", type=Path, help="per-take rows (work dir only)")
    ap.add_argument("--report-out", type=Path)
    args = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        if args.aggregate:
            args.aggregate.write_text(
                json.dumps(aggregate_dir(work), sort_keys=True, indent=1) + "\n", "utf-8"
            )
            return 0
        if not (args.songs and args.bleed_verdicts and args.rows_out and args.report_out):
            ap.error("--songs, --bleed-verdicts, --rows-out and --report-out are required")
        songs = json.loads(args.songs.read_text(encoding="utf-8"))
        verdicts = json.loads(args.bleed_verdicts.read_text(encoding="utf-8"))
        rows, rep = run(work, songs, verdicts)
        args.rows_out.write_text(json.dumps(rows, sort_keys=True, indent=1) + "\n", "utf-8")
        args.report_out.write_text(json.dumps(rep, sort_keys=True, indent=1) + "\n", "utf-8")
    except (PathError, OSError, ValueError, KeyError) as e:
        return fail_json(e) if isinstance(e, PathError) else _err(e)
    return 0


def _err(e: Exception) -> int:
    print(f"usn.k6r: {e}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
