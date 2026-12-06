# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-dsrecr: DS-REC-R v1 synthetic-voice takes on DS-GATE-C songs (WP-M2-19, DR-N24).

An additive formant synthesiser written for this project: harmonics of a time-varying f0
shaped by textbook vowel formants, plus vibrato, pitch wander, scoops, timing jitter and
breath noise. Only note timing and pitch are read from the song .txt; no lyric text is
read into the audio or any output. All outputs go to USN_WORK_DIR/runs/ds-rec-r-v1.

  generate   render takes, generator truth and take list (needs USN_CORPUS_DIR)
  track      run the frozen reference tracker, write replay manifests, spot-check
  replay     one AT-02 replay record per take (host PipeWire, quiet host)
  summary    lyric-free evidence JSON (ids, hashes, parameters, spot-check, replay)
"""

import argparse
import hashlib
import json
import random
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from usn import codec, corpus, reftrack, replay
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

VERSION = "ds-rec-r/v1"
RUN = "runs/ds-rec-r-v1"
SEED = 20261205
RATE = 48000
GATE = REPO_ROOT / "docs/evidence/splits/gate-c-v1.json"
PITCHED = ("normal", "golden")
SONGS = 5
MAX_NOTES_END_S = 240.0  # bounds the real-time replay of one take
MAX_RAP_SHARE = 0.05
LEAD_OUT_S = 1.0
CENTRE_MIDI = 60  # songs are moved by whole octaves towards this singer register
QUANTUM = 1024
REALISM = (
    "Additive formant synthesis (random vowels, no words, no consonant articulation), modelled "
    "vibrato, pitch wander, scoops, timing jitter and breath noise; one synthetic voice, dry, "
    "no room or bleed. Under-represents real singing (R-35)."
)

# Per take family. cents: SD of the per-note pitch error; wrong: share of notes sung
# 2..max_semi semitones off; miss: share of notes not sung; onset_ms: SD of onset error;
# flat: constant pitch offset in cents; breath: aspiration noise relative to the voice.
FAMILIES = {
    "perfect": dict(cents=8, wrong=0.0, max_semi=0, miss=0.0, onset_ms=10, flat=0, breath=0.02),
    "deviating": dict(
        cents=45, wrong=0.2, max_semi=2, miss=0.03, onset_ms=60, flat=-10, breath=0.03
    ),
    "poor": dict(cents=90, wrong=0.6, max_semi=6, miss=0.2, onset_ms=150, flat=-40, breath=0.06),
}
VOICE = dict(
    vibrato_hz=(5.0, 6.2),
    vibrato_cents=(25, 60),
    vibrato_onset_s=0.25,
    wander_cents=9,
    scoop_cents=(-180, -40),
    scoop_s=0.06,
    attack_s=0.025,
    release_s=0.05,
    tilt=1.1,
    max_harmonic_hz=7000,
    level=0.2,
    noise_floor=0.0006,
    # (centre Hz, bandwidth Hz, gain) per formant; adult vowels, textbook values
    vowels=(
        ((800, 90, 1.0), (1150, 100, 0.5), (2900, 130, 0.15)),  # a
        ((400, 70, 1.0), (1700, 100, 0.3), (2600, 130, 0.2)),  # e
        ((300, 60, 1.0), (2200, 110, 0.2), (3000, 130, 0.15)),  # i
        ((450, 70, 1.0), (800, 90, 0.5), (2800, 130, 0.08)),  # o
        ((325, 60, 1.0), (700, 90, 0.25), (2550, 130, 0.05)),  # u
    ),
)


def _seed(*parts) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "big")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rap_share(model: dict) -> float:
    notes = [n for v in model["voices"] for line in v["lines"] for n in line["notes"]]
    return 1 - sum(n["kind"] in PITCHED for n in notes) / len(notes) if notes else 1.0


def candidates(records: list[dict], gate_ids: list[str], seed: int) -> list[dict]:
    """Seeded order of the single-voice, short gate songs; one song per decade comes first."""
    ids = set(gate_ids)
    pool = sorted(
        (
            r
            for r in records
            if r["id"] in ids
            and r["status"] != "fatal"
            and r["voices"] == 1
            and r["notes_end_s"] <= MAX_NOTES_END_S
        ),
        key=lambda r: r["id"],
    )
    random.Random(seed).shuffle(pool)
    first, rest, seen = [], [], set()
    for r in pool:
        decade = corpus.decade(r)
        (rest if decade in seen else first).append(r)
        seen.add(decade)
    return first + rest


def notes_of(model: dict) -> list[dict]:
    notes = [n for line in model["voices"][0]["lines"] for n in line["notes"]]
    return sorted((n for n in notes if n["kind"] in PITCHED), key=lambda n: n["start_s"])


def plan(model: dict, family: str, seed: int) -> tuple[list[dict], int]:
    """What the synthetic singer intends per pitched note: -> (sung notes, octave shift)."""
    p, notes = FAMILIES[family], notes_of(model)
    if not notes:
        raise ValueError("song has no pitched notes")
    transpose = 12 * round((CENTRE_MIDI - float(np.median([n["pitch"] for n in notes]))) / 12)
    rng = np.random.default_rng(seed)
    count = len(notes)
    order = rng.permutation(count)
    wrong = set(order[: round(p["wrong"] * count)].tolist())
    missed = set(rng.permutation(count)[: round(p["miss"] * count)].tolist())
    out, prev_end = [], 0.0
    for i, n in enumerate(notes):
        semis = 0
        if i in wrong:
            semis = int(rng.integers(2, p["max_semi"] + 1)) * int(rng.choice((-1, 1)))
        cents = float(rng.normal(0, p["cents"])) + p["flat"] + 100 * semis
        shift = float(rng.normal(0, p["onset_ms"])) / 1000
        start = max(prev_end, n["start_s"] + shift)
        end = n["start_s"] + n["duration_s"] + shift
        if i + 1 < count:  # keep room for a following legato note
            end = min(end, max(notes[i + 1]["start_s"], start + 0.06))
        end = max(end, start + 0.06)
        prev_end = end
        if i in missed:
            continue
        out.append(
            {
                "index": i,
                "ref_start_s": n["start_s"],
                "ref_pitch": n["pitch"] + transpose,
                "start_s": round(start, 6),
                "end_s": round(end, 6),
                "error_cents": round(cents, 3),
                "f0_hz": round(440 * 2 ** ((n["pitch"] + transpose - 69 + cents / 100) / 12), 6),
            }
        )
    return out, transpose


def render(notes: list[dict], duration_s: float, family: str, seed: int):
    """-> (int16 samples, f0 per sample; 0 where unvoiced)."""
    p, v = FAMILIES[family], VOICE
    rng = np.random.default_rng(seed + 1)
    total = int(round(duration_s * RATE))
    audio = rng.normal(0, v["noise_floor"], total)
    f0_track = np.zeros(total, dtype=np.float32)
    for n in notes:
        s0, s1 = int(round(n["start_s"] * RATE)), min(total, int(round(n["end_s"] * RATE)))
        size = s1 - s0
        if size <= 0:
            continue
        t = np.arange(size) / RATE
        depth = rng.uniform(*v["vibrato_cents"])
        rate = rng.uniform(*v["vibrato_hz"])
        ramp = np.clip((t - v["vibrato_onset_s"]) / 0.2, 0, 1)
        cents = depth * ramp * np.sin(2 * np.pi * rate * t + rng.uniform(0, 2 * np.pi))
        cents += rng.uniform(*v["scoop_cents"]) * np.exp(-t / v["scoop_s"])
        knots = rng.normal(0, v["wander_cents"], int(size / RATE * 8) + 2)  # slow pitch wander
        cents += np.interp(t, np.linspace(0, t[-1] if size > 1 else 1, len(knots)), knots)
        f0 = n["f0_hz"] * 2 ** (cents / 1200)
        phase = 2 * np.pi * np.cumsum(f0) / RATE
        formants = v["vowels"][rng.integers(len(v["vowels"]))]
        voice = np.zeros(size)
        for k in range(1, int(v["max_harmonic_hz"] / f0.max()) + 1):
            hz = k * f0
            shape = sum(g / (1 + ((hz - c) / bw) ** 2) for c, bw, g in formants) + 0.01
            voice += shape * k ** -v["tilt"] * np.sin(k * phase)
        voice *= v["level"] / max(np.sqrt(np.mean(voice**2)) * 2.5, 1e-9)
        noise = np.diff(rng.normal(0, 1, size + 1))  # high-passed aspiration
        voice += noise * p["breath"] * v["level"] * (1 + 3 * np.exp(-t / 0.015))
        attack = np.clip(t / v["attack_s"], 0, 1)
        release = np.clip((t[-1] - t) / v["release_s"], 0, 1)
        swell = 1 + 0.08 * np.sin(2 * np.pi * rng.uniform(0.7, 2.0) * t)
        audio[s0:s1] += voice * attack * release * swell
        f0_track[s0:s1] = f0
    peak = float(np.max(np.abs(audio)))
    if peak > 0.9:
        audio *= 0.9 / peak
    return np.round(audio * 32767).astype("<i2"), f0_track


def write_wav(path: Path, pcm: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def make_take(model: dict, song_id: str, family: str, seed: int, out: Path) -> dict:
    take_id = f"{song_id[:12]}.{family}"
    take_seed = _seed(VERSION, seed, song_id, family)
    notes, transpose = plan(model, family, take_seed)
    last = max(n["start_s"] + n["duration_s"] for n in notes_of(model))
    pcm, f0 = render(notes, max(last, notes[-1]["end_s"]) + LEAD_OUT_S, family, take_seed)
    wav = out / f"{take_id}.wav"
    write_wav(wav, pcm)
    hop = RATE // 100
    truth = {
        "schema": "usn.dsrecr-synth/1",
        "version": VERSION,
        "take_id": take_id,
        "seed": take_seed,
        "transpose_semitones": transpose,
        "notes": notes,
        "f0_100hz": [round(float(x), 3) for x in f0[::hop]],
    }
    (out / f"{take_id}.synth.json").write_text(json.dumps(truth, separators=(",", ":")) + "\n")
    return {
        "take_id": take_id,
        "song_id": song_id,
        "family": family,
        "seed": take_seed,
        "wav_sha256": sha256(wav),
        "synth_truth_sha256": sha256(out / f"{take_id}.synth.json"),
        "duration_s": round(len(pcm) / RATE, 3),
        "transpose_semitones": transpose,
        "pitched_notes": len(notes_of(model)),
        "sung_notes": len(notes),
    }


def generate(
    corpus_dir: Path, work: Path, manifest: Path, seed: int, take_seed: int | None = None,
    run: str = RUN,
) -> dict:  # fmt: skip
    gate = json.loads(GATE.read_text())
    records, digest = corpus.load_manifest(manifest)
    if digest != gate["manifest_sha256"]:
        raise ValueError("corpus manifest does not match the one gate-c/v1 was frozen on")
    out = work / run
    out.mkdir(parents=True, exist_ok=True)
    takes, songs = [], []
    for r in candidates(records, gate["ids"], seed):
        if len(songs) == SONGS:
            break
        txt = corpus_dir / r["txt"]
        if sha256(txt) != r["txt_sha256"]:
            raise ValueError(f"song .txt changed since the manifest: {r['id']}")
        model = codec.parse(txt.read_bytes()).model
        if model is None:
            raise ValueError(f"cannot parse song {r['id']}")
        if rap_share(model) > MAX_RAP_SHARE:
            continue
        songs.append({"song_id": r["id"], "txt_sha256": r["txt_sha256"]})
        takes += [make_take(model, r["id"], f, take_seed or seed, out) for f in FAMILIES]
        print(f"rendered {r['id'][:12]}", file=sys.stderr)
    if len(songs) < SONGS:
        raise ValueError(f"only {len(songs)} eligible gate songs, need {SONGS}")
    index = {
        "schema": "usn.dsrecr-index/1",
        "version": VERSION,
        "seed": take_seed or seed,
        **({"selection_seed": seed} if take_seed else {}),
        "gate": "gate-c/v1",
        "gate_file_sha256": sha256(GATE),
        "corpus_manifest_sha256": digest,
        "generator_sha256": sha256(Path(__file__)),
        "families": FAMILIES,
        "voice": VOICE,
        "songs": songs,
        "takes": takes,
    }
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    return {"ok": True, "songs": len(songs), "takes": len(takes), "out": str(out)}


def compare(ref: dict, synth: dict, seed: int, sample: int = 10) -> dict:
    """Spot-check reference truth against the generator's own f0 contour and onsets."""
    f0 = np.asarray(synth["f0_100hz"])

    def cents(frame):
        i = round(frame["t_s"] * 100)
        if i >= len(f0) or f0[i] <= 0:
            return None
        return 1200 * float(np.log2(frame["f0_hz"] / f0[i]))

    def frame_stats(frames):
        errors = [cents(f) for f in frames]
        voiced = np.abs([e for e in errors if e is not None])
        return {
            "frames": len(frames),
            "on_unvoiced_truth": sum(e is None for e in errors),
            "within_50_cents": int(np.sum(voiced <= 50)),
            "octave_errors": int(np.sum(np.abs(voiced - 1200) <= 50)),
            "median_abs_cents": round(float(np.median(voiced)), 2) if len(voiced) else None,
            "p95_abs_cents": round(float(np.percentile(voiced, 95)), 2) if len(voiced) else None,
        }

    true_onsets = np.asarray([n["start_s"] for n in synth["notes"]])
    found = np.asarray(ref["onsets_s"])

    def near(xs, ys):
        return int(sum(len(ys) > 0 and np.min(np.abs(ys - x)) <= 0.05 for x in xs))

    rng = random.Random(seed)
    frames = rng.sample(ref["frames"], min(sample, len(ref["frames"])))
    onsets = rng.sample(ref["onsets_s"], min(sample, len(ref["onsets_s"])))
    tracked = {round(f["t_s"] * 100) for f in ref["frames"]}
    return {
        "sample_seed": seed,
        "sample": {
            **frame_stats(frames),
            "onsets": len(onsets),
            "onsets_within_50_ms": near(onsets, true_onsets),
        },
        "all": frame_stats(ref["frames"]),
        "voiced_coverage": round(
            sum(i in tracked for i in np.flatnonzero(f0 > 0)) / max(1, int(np.sum(f0 > 0))), 4
        ),
        "onsets_reference": len(found),
        "onsets_truth": len(true_onsets),
        "onset_precision_50ms": round(near(found, true_onsets) / max(1, len(found)), 4),
        "onset_recall_50ms": round(near(true_onsets, found) / max(1, len(true_onsets)), 4),
    }


def _index(work: Path) -> tuple[Path, dict]:
    out = work / RUN
    return out, json.loads((out / "index.json").read_text())


def _track_take(work: Path, take: dict) -> str:
    out, tid = work / RUN, take["take_id"]
    wav = out / f"{tid}.wav"
    ref = reftrack.track(wav)
    ref_path = out / f"{tid}.ref.json"
    ref_path.write_text(json.dumps(ref, sort_keys=True, separators=(",", ":")) + "\n")
    manifest = {
        "schema": "usn.replay/0",
        "song_id": take["song_id"],
        "wav": f"{RUN}/{tid}.wav",
        "wav_sha256": take["wav_sha256"],
        "truth": f"{RUN}/{tid}.ref.json",
        "tracker_version": ref["parameter_version"],
        "source_kind": "synthetic",
        "realism_note": REALISM,
        "settings": {"quantum": QUANTUM},
    }
    path = out / f"{tid}.manifest.json"
    path.write_text(json.dumps(manifest, indent=1) + "\n")
    replay.validate(path, work)
    synth = json.loads((out / f"{tid}.synth.json").read_text())
    check = compare(ref, synth, take["seed"])
    (out / f"{tid}.check.json").write_text(json.dumps(check, indent=1) + "\n")
    return tid


def track(work: Path, jobs: int) -> dict:
    index = _index(work)[1]
    with ProcessPoolExecutor(jobs) as pool:
        for tid in pool.map(_track_take, [work] * len(index["takes"]), index["takes"]):
            print(f"tracked {tid}", file=sys.stderr, flush=True)
    return {"ok": True, "takes": len(index["takes"])}


def replay_all(work: Path) -> dict:
    """Replay every take without a clean record; failed attempts are kept and counted."""
    out, index = _index(work)
    clean = failed = 0
    for take in index["takes"]:
        tid = take["take_id"]
        record = out / f"{tid}.record.json"
        if not record.exists():
            attempt = 1 + len(list(out.glob(f"{tid}.failed-*.json")))
            try:
                result = replay.replay(out / f"{tid}.manifest.json", work, record)
            except (OSError, ValueError, RuntimeError) as e:
                result = {"ok": False, "error": str(e)}
            print(f"replayed {tid} attempt {attempt}: {result}", file=sys.stderr, flush=True)
            if not result["ok"]:
                failed += 1
                target = out / f"{tid}.failed-{attempt}.json"
                if record.exists():
                    record.rename(target)
                else:
                    target.write_text(json.dumps(result) + "\n")
                continue
        clean += 1
    return {"ok": failed == 0, "clean": clean, "failed_this_pass": failed}


def summary(work: Path) -> dict:
    out, index = _index(work)
    takes = []
    for take in index["takes"]:
        tid = take["take_id"]
        ref = json.loads((out / f"{tid}.ref.json").read_text())
        record = out / f"{tid}.record.json"
        entry = {
            **take,
            "truth_sha256": sha256(out / f"{tid}.ref.json"),
            "manifest_sha256": sha256(out / f"{tid}.manifest.json"),
            "tracker_version": ref["parameter_version"],
            "tracker_parameter_sha256": ref["parameter_sha256"],
            "spot_check": json.loads((out / f"{tid}.check.json").read_text()),
            "failed_replays": [
                json.loads(p.read_text()) for p in sorted(out.glob(f"{tid}.failed-*.json"))
            ],
            "record_sha256": None,
        }
        if record.exists():
            data = json.loads(record.read_text())
            entry["record_sha256"] = sha256(record)
            entry["discontinuities"] = len(data["discontinuities"])
            entry["capture_offset_samples"] = data["capture_offset_samples"]
            entry["play_started_unix_ns"] = data["play_started_unix_ns"]
        takes.append(entry)
    return {**index, "takes": takes, "realism_note": REALISM, "quantum": QUANTUM}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--manifest", type=Path, help="full corpus manifest (default: in work dir)")
    gen.add_argument("--seed", type=int, default=SEED, help="song selection seed")
    gen.add_argument("--take-seed", type=int, help="take seed (default: --seed); take 2 of VM-09")
    gen.add_argument("--run", default=RUN, help="output under USN_WORK_DIR")
    sub.add_parser("track").add_argument("--jobs", type=int, default=4)
    sub.add_parser("replay")
    summ = sub.add_parser("summary")
    summ.add_argument("--out", type=Path, required=True, help="lyric-free JSON, committable")
    args = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        if args.cmd == "generate":
            manifest = args.manifest or work / "manifests/corpus.jsonl"
            result = generate(
                resolve("USN_CORPUS_DIR"), work, manifest, args.seed, args.take_seed, args.run
            )
        elif args.cmd == "track":
            result = track(work, args.jobs)
        elif args.cmd == "replay":
            result = replay_all(work)
        else:
            data = summary(work)
            args.out.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
            result = {"ok": True, "out": str(args.out)}
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError, RuntimeError, corpus.CorpusError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
