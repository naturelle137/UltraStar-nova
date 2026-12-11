# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-liveinput: AC-P2 rows 2 and 3 (TL-K4.S, TL-K3.S, TL-K6.D) in RC-SIM LC-1 (WP-M3-03).

  syn     render the DS-SYN takes (pure tones with vibrato, DS-FIX songs) with exact truth
  replay  one chunk: replay takes in parallel on the loopback path (run inside `usn-rcsim run`)
  drive   resumable chunks: quiet host -> `usn-rcsim run -- usn-liveinput replay ...`
  report  verdicts against F and Q as lyric-free JSON from the chunk logs

A replay is `usn.scorebase.replay_once` with `aligned` (AT-02): the product plays the take as song
audio, records the monitor of its own output and writes its pitch log and event log. One replay
gives the score (TL-K6.D), the pitch frames (TL-K4.S) and the detected onsets (TL-K3.S).

Prototype assumptions (choices the blocks leave open, not decisions; metrics.md unchanged):
  P-1 DS-SYN = the valid single-voice DS-FIX songs of seed 1 with
      distinct, non-overlapping note sequences,
      `fixtures.synth` family perfect, timbre pure, 20 cents vibrato at 5.5 Hz; truth per 10 ms is
      the synthesiser's instantaneous f0, onsets are the note starts; the WAV ends with
      LEAD_OUT_S of silence.
  P-2 TL-K6 is judged on every replay (busy chunks too, metrics.md §2.2 (a); no exclusion of
      displaced takes, the placed figure is a diagnostic); TL-K4.S and TL-K3.S use placed replays of
      hygiene-valid chunks only (§2.2 (b)).
  P-3 TL-K4.S: per take the mean over its replays, per song the mean over its takes, macro over
      songs with song-level bootstrap CI (KPI-G08). DS-REC-R reference = usn-reftrack frames
      (voiced only, so no false-alarm rate there; the generator f0 gives a diagnostic one).
  P-4 TL-K3.S: matched onset errors of all valid replays pooled over both data sets; onsets are
      the `onset_detected` events (song time, compensation already applied by the product).
  P-5 The Q form of TL-K4.S is judged on the macro value per data set, the false-alarm limit on
      DS-SYN (the only set whose reference marks unvoiced frames).
  P-6 The placement rule (scorebase P-5: displaced takes are excluded) applies to takes longer
      than its window; a DS-SYN take is shorter and every scored replay counts.
"""

import argparse
import json
import math
import statistics
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from usn import audio, codec, corpus, fixtures, metrics, repro, scorebase
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

SYN_SEED = 1
FRAME_S = 0.010
VIBRATO_CENTS = 20.0
INSTANCES = 3
LEAD_OUT_S = 1.0  # as DS-REC-R: the product logs no frames for the last ~0.35 s of a song
K4_Q = {"sung": 0.95, "synthetic": 0.99}
K4_F = {"sung": 0.90, "synthetic": 0.98}
K4_VFA_Q = 0.05
SHIFTS_MS = (-10, -5, 0, 5, 10)  # diagnostic: RPA with the frames moved earlier by this


def build_truth(notes: list[dict], end_s: float) -> dict:
    """Exact instantaneous f0 per 10 ms frame (vibrato and fade-in of `fixtures._add_note`)."""
    sung = sorted((n for n in notes if n["sung"]), key=lambda n: n["start_s"])
    frames, k, i = [], 0, 0
    while k * FRAME_S < end_s:
        t = k * FRAME_S
        while i < len(sung) and sung[i]["end_s"] - 1e-9 <= t:
            i += 1
        f0 = None
        if i < len(sung) and sung[i]["start_s"] - 1e-9 <= t:
            tau = t - sung[i]["start_s"]
            vib = VIBRATO_CENTS * min(1.0, tau / 0.15) * math.sin(2 * math.pi * 5.5 * tau)
            f0 = sung[i]["f0_hz"] * 2 ** (vib / 1200)
        frames.append({"t_s": round(t, 6), "f0_hz": f0})
        k += 1
    return {"frames": frames, "onsets_s": [n["start_s"] for n in sung]}


def syn(out: Path) -> dict:
    """Write DS-SYN takes and an index in the layout of a DS-REC-R take run."""
    songs_dir = out / "songs"
    fixtures.write_txt_set(songs_dir, SYN_SEED)
    takes, seen = [], set()
    for p in sorted(songs_dir.glob("*/*.txt")):
        res = codec.parse(p.read_bytes())
        m = res.model
        if m is None or res.status != "ok" or len(m["voices"]) != 1:
            continue
        sig = tuple(
            (n["start_s"], n["duration_s"], n["pitch"], n["kind"])
            for line in m["voices"][0]["lines"]
            for n in line["notes"]
        )
        if sig in seen or not any(s[3] in fixtures.PITCHED_KINDS for s in sig):
            continue
        spans = sorted((s[0], s[0] + s[1]) for s in sig if s[3] in fixtures.PITCHED_KINDS)
        if any(b[0] < a[1] - 1e-9 for a, b in zip(spans, spans[1:], strict=False)):
            continue  # overlapping notes: no monophonic truth
        seen.add(sig)
        tid = f"syn{len(takes) + 1:02d}"
        buf, truth = fixtures.synth(
            m, "perfect", seed=SYN_SEED, timbre="pure", vibrato_cents=VIBRATO_CENTS
        )
        buf = list(buf) + [0.0] * round(LEAD_OUT_S * fixtures.SAMPLE_RATE)
        wav = out / f"{tid}.wav"
        fixtures._write_wav(wav, fixtures._pcm_bytes(buf))
        duration = len(buf) / fixtures.SAMPLE_RATE
        ref = build_truth(truth["notes"], duration)
        (out / f"{tid}.ref.json").write_text(json.dumps(ref))
        side = {"notes": [n for n in truth["notes"] if n["sung"]]}
        side["f0_100hz"] = [f["f0_hz"] or 0.0 for f in ref["frames"]]
        (out / f"{tid}.synth.json").write_text(json.dumps(side))
        takes.append(
            {
                "take_id": tid,
                "song_id": tid,
                "txt": str(p.relative_to(out)),
                "duration_s": duration,
            }
        )
    index = {"schema": "usn.liveinput-syn/1", "seed": SYN_SEED, "takes": takes}
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    return {"ok": True, "takes": len(takes), "out": str(out)}


def _rows(path: Path) -> list[dict]:
    return scorebase._done(path)


def _takes(work: Path, take_run: str) -> tuple[Path, dict]:
    d = work / "runs" / take_run
    return d, json.loads((d / "index.json").read_text())


def replay(a: argparse.Namespace, work: Path) -> dict:
    """Replay `a.only` once each, in parallel; append to `runs/<run id>/replays.jsonl`."""
    take_dir, index = _takes(work, a.take_run)
    takes = [t for t in index["takes"] if t["take_id"] in a.only]
    out = work / "runs" / a.run_id
    out.mkdir(parents=True, exist_ok=True)
    log = out / "replays.jsonl"
    if all("txt" in t for t in takes):
        txts = {t["take_id"]: take_dir / t["txt"] for t in takes}
    else:
        corpus_dir = resolve("USN_CORPUS_DIR")
        records, _ = corpus.load_manifest(work / "manifests/corpus.jsonl")
        by_id = {r["id"]: r for r in records}
        txts = {t["take_id"]: scorebase.song_txt(corpus_dir, by_id, t["song_id"]) for t in takes}
    done = _rows(log)
    stamp = {"chunk": a.chunk, "commit": scorebase.commit(), "latency_ms": a.latency_ms}
    stamp["live_pitch"] = scorebase.live_pitch_method()
    lock = threading.Lock()

    def one(take: dict) -> bool:
        tid = take["take_id"]
        n = 1 + sum(1 for r in done if r["take_id"] == tid)
        while (out / f"{tid}.{n}").exists():  # left by an aborted chunk
            n += 1
        row = {"take_id": tid, "replay": n, "dir": f"{tid}.{n}", **stamp}
        try:
            row |= scorebase.replay_once(
                out / row["dir"],
                "gamescope",
                txts[tid],
                take_dir / f"{tid}.wav",
                take["duration_s"],
                aligned=True,
                latency_ms=a.latency_ms,
            )
        except (scorebase.RunError, subprocess.SubprocessError, OSError, KeyError, ValueError) as e:
            row["failed"] = str(e) if isinstance(e, scorebase.RunError) else type(e).__name__
        if take["duration_s"] < scorebase.WINDOW_S:
            row.pop("placement", None)  # P-6: too short for the placement rule of scorebase
        with lock, log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        return "failed" not in row

    with ThreadPoolExecutor(len(takes) or 1) as pool:
        ok = list(pool.map(one, takes))
    return {"ok": all(ok), "replays": len(ok), "failed": ok.count(False)}


def chunk_valid(work: Path, chunk: str) -> bool | None:
    """Validity of the RC-SIM run of a chunk; None: no record (aborted: nothing counts)."""
    path = work / "runs" / f"{chunk}-rcsim" / "rcsim.json"
    return json.loads(path.read_text())["valid"] if path.exists() else None


def counted(work: Path, rows: list[dict], valid_only: bool) -> list[dict]:
    """Placed replays of chunks that ran to their record; `valid_only` drops busy chunks."""
    seen = {c: chunk_valid(work, c) for c in {r["chunk"] for r in rows}}
    got = [r for r in rows if seen[r["chunk"]] is not None and (seen[r["chunk"]] or not valid_only)]
    return scorebase.placed(got)


def plan(
    index: dict, rows: list[dict], work: Path, replays: int, need_valid: int, size: int
) -> list[str]:
    """Next chunk: the takes furthest from their targets, of one duration first (a chunk lasts as
    long as its longest take)."""
    have = {t["take_id"]: 0 for t in index["takes"]}
    valid = dict(have)
    for r in counted(work, rows, False):
        have[r["take_id"]] += 1
    for r in counted(work, rows, True):
        valid[r["take_id"]] += 1
    open_ = [
        t for t in index["takes"]
        if have[t["take_id"]] < replays or valid[t["take_id"]] < need_valid
    ]  # fmt: skip
    open_.sort(key=lambda t: (have[t["take_id"]], -t["duration_s"], t["take_id"]))
    return [t["take_id"] for t in open_[:size]]


def quiet_host(max_pct: float = 8.0, sample_s: float = 15.0) -> bool:
    def read() -> tuple[int, int]:
        v = [int(x) for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
        return sum(v), v[3] + v[4]  # total, idle + iowait

    t0, i0 = read()
    time.sleep(sample_s)
    t1, i1 = read()
    return 100 * (1 - (i1 - i0) / max(t1 - t0, 1)) <= max_pct


def drive(a: argparse.Namespace, work: Path) -> dict:
    _, index = _takes(work, a.take_run)
    log = work / "runs" / a.run_id / "replays.jsonl"
    deadline = time.monotonic() + a.budget_s
    chunks = failed = 0
    while time.monotonic() < deadline:
        ids = plan(index, _rows(log), work, a.replays, a.need_valid, a.instances)
        if not ids:
            return {"ok": True, "complete": True, "chunks": chunks}
        # wait a while for a quiet host, then run anyway: TL-K6 counts busy chunks
        for _ in range(a.quiet_tries):
            if quiet_host():
                break
        chunk = f"{a.run_id}-c{int(time.time())}"
        cmd = [
            "uv", "run", "--project", "tools", "usn-rcsim", "run", "--lc", "LC-1",
            "--run-id", f"{chunk}-rcsim", "--wait-lock", "1800", "--",
            "uv", "run", "--project", "tools", "usn-liveinput", "replay",
            "--take-run", a.take_run, "--run-id", a.run_id, "--chunk", chunk,
            "--latency-ms", str(a.latency_ms),
        ]  # fmt: skip
        for tid in ids:
            cmd += ["--only", tid]
        before = len(_rows(log))
        got = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
        new = _rows(log)[before:]
        chunks += 1
        bad = sum("failed" in r for r in new)
        if got.returncode != 4:  # 4: the host lock stayed busy, nothing ran
            failed = failed + 1 if (not new or bad == len(new)) else 0
        note = {
            "chunk": chunk,
            "exit": got.returncode,
            "takes": ids,
            "failed": [r["failed"] for r in new if "failed" in r],
            "valid": chunk_valid(work, chunk),
        }
        print(json.dumps(note), file=sys.stderr, flush=True)
        if failed >= 3:
            return {"ok": False, "error": "three chunks without a replay", "log": got.stderr[-800:]}
    return {"ok": True, "complete": False, "chunks": chunks}


def onsets(events: Path) -> list[dict]:
    got = []
    for line in events.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e.get("kind") == "onset_detected":
            got.append({"t_s": e["pos_ms"] / 1000, "onset": True})
    return got


def _mean(values: list) -> float | None:
    v = [x for x in values if x is not None]
    return statistics.fmean(v) if v else None


def k4_group(per_take: dict[str, dict], song_of: dict[str, str]) -> dict:
    """Mean per song over its takes, macro over songs with CI (P-3)."""
    out = {}
    for key in ("rpa", "rpa_folded", "octave_error", "voicing_recall", "voicing_false_alarm"):
        songs: dict[str, list] = {}
        for tid, v in per_take.items():
            songs.setdefault(song_of[tid], []).append(v[key])
        out[key] = metrics.macro([_mean(v) for v in songs.values()])
    return out


def judge_k4(groups: dict) -> dict:
    out = {}
    for level, rpa in (("F", K4_F), ("Q", K4_Q)):
        ok = all(groups[g]["rpa"]["mean"] >= rpa[g] for g in rpa)
        if level == "Q":
            ok = ok and groups["synthetic"]["voicing_false_alarm"]["mean"] <= K4_VFA_Q
        out[level] = "pass" if ok else "fail"
    return out


def judge_k3(pooled: list[float]) -> dict:
    if not pooled:
        return {"n": 0, "F": "insufficient", "Q": "insufficient"}
    p95 = metrics._percentile([abs(x) for x in pooled], 0.95)
    med = statistics.median(pooled)
    return {
        "n": len(pooled),
        "median_e_ms": round(med, 2),
        "median_abs_e_ms": round(statistics.median(abs(x) for x in pooled), 2),
        "p95_abs_e_ms": round(p95, 2),
        "F": "pass" if p95 <= 100 else "fail",
        "Q": "pass" if p95 <= 50 and abs(med) <= 25 else "fail",
    }


def unplaced(rows: list[dict]) -> list[dict]:
    """The rows without their placement, so the placement rule excludes none (sensitivity)."""
    return [{k: v for k, v in r.items() if k != "placement"} for r in rows]


def judge_k6(rows: list[dict], index: dict) -> dict:
    """TL-K6.D as judged over all replays, and with the placement rule (diagnostic)."""
    return {
        "tl_k6": scorebase.tl_k6(unplaced(rows), index),
        "tl_k6_placed": scorebase.tl_k6(rows, index),
    }


def evaluate(work: Path, take_run: str, run_id: str, group: str) -> dict:
    """TL-K4.S and TL-K3.S of one data set from the replays of its valid chunks."""
    take_dir, index = _takes(work, take_run)
    song_of = {t["take_id"]: t["song_id"][:12] for t in index["takes"]}
    out_dir = work / "runs" / run_id
    rows = counted(work, _rows(out_dir / "replays.jsonl"), True)
    k4: dict[str, list] = {}
    k3: dict[str, dict] = {}
    gen: dict[str, list] = {}
    pooled: list[float] = []
    shifted: dict[int, list] = {ms: [] for ms in SHIFTS_MS}
    refs: dict[str, dict] = {}  # TL-K4.S reference per take
    unfiltered: dict[str, list] = {}  # sung: RPA over all tracker frames (diagnostic)
    dropped = total_frames = 0
    for r in rows:
        tid = r["take_id"]
        truth = json.loads((take_dir / f"{tid}.ref.json").read_text())
        if tid not in refs:
            refs[tid] = truth
            if group == "sung":
                samples, rate = audio.read_wav(take_dir / f"{tid}.wav")
                refs[tid] = metrics.sounding_reference(truth, samples[0], rate)
            total_frames += len(truth["frames"])
            dropped += len(truth["frames"]) - len(refs[tid]["frames"])
        frames = json.loads((out_dir / r["dir"] / "pitch.json").read_text())["frames"]
        k4.setdefault(tid, []).append(metrics.tl_k4s_perf(refs[tid], frames))
        for ms in SHIFTS_MS:
            shifted[ms].append(metrics.tl_k4s_perf(refs[tid], frames, ms / 1000)["rpa"])
        if group == "sung":
            unfiltered.setdefault(tid, []).append(metrics.tl_k4s_perf(truth, frames))
        res = metrics.tl_k3s_perf(truth, onsets(out_dir / r["dir"] / "events.jsonl"))
        pooled += res["errors_ms"]
        k3.setdefault(tid, {"matched": 0, "true": 0, "detected": 0})
        for a, b in (("matched", "n_matched"), ("true", "n_true"), ("detected", "n_detected")):
            k3[tid][a] += res[b]
        if group == "sung":  # diagnostic against the generator f0 (unvoiced frames exist there)
            f0 = json.loads((take_dir / f"{tid}.synth.json").read_text())["f0_100hz"]
            tr = {"frames": [{"t_s": i / 100, "f0_hz": v or None} for i, v in enumerate(f0)]}
            gen.setdefault(tid, []).append(metrics.tl_k4s_perf(tr, frames))
    every = _rows(out_dir / "replays.jsonl")
    all_errors: list[float] = []
    for r in every:
        if "total" in r and chunk_valid(work, r["chunk"]):
            truth = json.loads((take_dir / f"{r['take_id']}.ref.json").read_text())
            found = onsets(out_dir / r["dir"] / "events.jsonl")
            all_errors += metrics.tl_k3s_perf(truth, found)["errors_ms"]
    mean = lambda per: {  # noqa: E731
        t: {k: _mean([v[k] for v in vs]) for k in vs[0]} for t, vs in per.items()
    }
    takes = mean(k4)
    n = {t: len(v) for t, v in k4.items()}
    total = {k: sum(v[k] for v in k3.values()) for k in ("matched", "true", "detected")}
    return {
        "takes": len(takes),
        "takes_missing": sorted(set(song_of) - set(takes)),
        "songs": len({song_of[t] for t in takes}),
        "replays": len(rows),
        "replays_per_take": [min(n.values(), default=0), max(n.values(), default=0)],
        "tl_k4s": k4_group(takes, song_of),
        "tl_k4s_per_take": {
            t: {k: v[k] for k in ("rpa", "voicing_recall")} for t, v in takes.items()
        },
        "rpa_by_shift_ms": {ms: _mean(v) for ms, v in shifted.items()},
        "silent_reference": {"frames": total_frames, "dropped": dropped},
        "all_reference_frames": k4_group(mean(unfiltered), song_of) if unfiltered else None,
        "generator_truth": k4_group(mean(gen), song_of) if gen else None,
        "tl_k3s": judge_k3(pooled)
        | {
            "recall": total["matched"] / total["true"] if total["true"] else None,
            "precision": total["matched"] / total["detected"] if total["detected"] else None,
        },
        "errors_ms": pooled,
        "all_errors_ms": all_errors,
    }


def hygiene(work: Path, rows: list[dict]) -> list[dict]:
    out = []
    for c in sorted({r["chunk"] for r in rows}):
        path = work / "runs" / f"{c}-rcsim" / "rcsim.json"
        if not path.exists():
            out.append({"chunk": c, "valid": None})
            continue
        rec = json.loads(path.read_text())
        out.append(
            {
                "chunk": c,
                "rcsim_run": f"{c}-rcsim",
                "valid": rec["valid"],
                "violations": len(rec["violations"]),
                "host_nonscope_pct": rec["hygiene"].get("host_nonscope_pct"),
                "group_nonscope_pct": rec["hygiene"].get("group_nonscope_pct"),
                "profile": rec["profile"],
                "lc": rec["lc"],
            }
        )
    return out


def report(a: argparse.Namespace, work: Path) -> dict:
    sets = {
        "sung": evaluate(work, a.rec_takes, a.rec, "sung"),
        "synthetic": evaluate(work, a.syn_takes, a.syn, "synthetic"),
    }
    pooled = [x for s in sets.values() for x in s.pop("errors_ms")]
    all_pooled = [x for s in sets.values() for x in s.pop("all_errors_ms")]
    _, index = _takes(work, a.rec_takes)
    rows = _rows(work / "runs" / a.rec / "replays.jsonl")
    seen = {c: chunk_valid(work, c) for c in {r["chunk"] for r in rows}}
    done = [r for r in rows if seen[r["chunk"]] is not None]
    # TL-K6 needs repeats; a run for row 2 alone (one replay per take) leaves it out
    scored = Counter(r["take_id"] for r in done if "total" in r)
    repeated = all(scored[t["take_id"]] >= 2 for t in index["takes"])
    syn_rows = _rows(work / "runs" / a.syn / "replays.jsonl")
    all_rows = rows + syn_rows
    fb = json.loads((work / "runs" / a.kpi01 / "report.json").read_text())
    kpi01_rc = json.loads((work / "runs" / a.kpi01_rcsim / "rcsim.json").read_text())
    out = {
        "schema": "usn.liveinput-report/1",
        "stamps": {
            "commits": sorted({r["commit"] for r in all_rows}),
            "live_pitch": sorted({r["live_pitch"] for r in all_rows}),
            "latency_ms": sorted({r["latency_ms"] for r in all_rows}),
            "metric_stamps": [metrics.stamp("TL-K4", sub="S"), metrics.stamp("TL-K3", sub="S")],
            "gate_list": "gate-c/v1",
            "syn_seed": SYN_SEED,
            "bootstrap": metrics.BOOTSTRAP,
        },
        "tl_k4s": {"verdict": judge_k4({g: s["tl_k4s"] for g, s in sets.items()})},
        "tl_k3s": judge_k3(pooled),
        "sets": sets,
        "tl_k3s_all_replays": judge_k3(all_pooled),
        **(judge_k6(done, index) if repeated else {"tl_k6": None}),
        "kpi01": {
            "run_id": fb["run_id"],
            "commit": fb["commit"],
            "rcsim": {k: kpi01_rc[k] for k in ("run_id", "profile", "lc", "valid", "hygiene")},
            "rtl": {k: v for k, v in fb["kpi01"]["rtl"].items() if k != "session_detail"},
            "fb": fb["kpi01"]["fb"],
        },
        "kpi10": scorebase.kpi10([a.score_impl] if a.score_impl else None, rules="1"),
        "chunks": hygiene(work, all_rows),
    }
    a.out.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return {"ok": True, "out": str(a.out)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-liveinput", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("syn")
    s.add_argument("--run-id", required=True)
    for name in ("replay", "drive"):
        p = sub.add_parser(name)
        p.add_argument("--take-run", required=True, help="take run under USN_WORK_DIR/runs")
        p.add_argument("--run-id", required=True)
        p.add_argument("--latency-ms", type=float, required=True, help="product compensation")
    sub.choices["replay"].add_argument("--only", action="append", required=True)
    sub.choices["replay"].add_argument("--chunk", required=True)
    d = sub.choices["drive"]
    d.add_argument("--replays", type=int, default=repro.MIN_REPLAYS)
    d.add_argument("--need-valid", type=int, default=1, help="placed replays from quiet chunks")
    d.add_argument("--instances", type=int, default=INSTANCES)
    d.add_argument("--budget-s", type=float, default=6600.0, help="start no chunk after this")
    d.add_argument("--quiet-tries", type=int, default=4, help="15 s host samples before a chunk")
    r = sub.add_parser("report")
    r.add_argument("--rec", required=True)
    r.add_argument("--rec-takes", default=scorebase.TAKES.removeprefix("runs/"))
    r.add_argument("--syn", required=True)
    r.add_argument("--syn-takes", required=True)
    r.add_argument("--kpi01", required=True, help="productrun run id")
    r.add_argument("--kpi01-rcsim", required=True, help="its usn-rcsim run id")
    r.add_argument("--score-impl", help="product scoring binary for KPI-10")
    r.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        if a.cmd == "syn":
            res = syn(work / "runs" / a.run_id)
        else:
            res = {"replay": replay, "drive": drive, "report": report}[a.cmd](a, work)
    except PathError as e:
        return fail_json(e)
    except (scorebase.RunError, OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
