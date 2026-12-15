# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX12 (WP-M4-05 PR 2): summed resource profile of the preparation chain in RC-SIM LC-0 (SP-K9).

Through with-corpus from the repo root, on a quiet host (ADR-0018, ADR-0021):
  uv run --project product/prep python experiments/DR-EX12-composition/profile.py run RUN
  uv run --project product/prep python experiments/DR-EX12-composition/profile.py report RUN
`run` measures the chain of the winner (README PR 2 rule 5) on three DS-DEV songs (duration Q1,
median, Q3 of the 275 songs) in one RC-SIM LC-0 scope per song, with the stage costs of the chain
(decode, separation, contour, lead gate, clean-up, pairing, assembly) and, as a separate row that
is never summed into the product profile, the eval-only aligner (ADR-0023). A scope that fails
the hygiene rules is invalid and is repeated, never counted. Per-song rows hold numbers only.
"""

import argparse
import json
import os
import resource
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

from usn import corpus, gt, rcsim, selfcheck
from usn.paths import resolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
STAGES = ("decode", "separation", "contour", "lead_gate", "clean", "pairing", "assembly")


def peak_kib() -> int:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1])
    return 0


def child(a) -> None:
    """Inside the scope: the chain of `compose.seq-stem`, stage by stage."""
    from usn import contour as usn_contour
    from usn_prep import clean, evaluate, lead, models, pair, song, worker

    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    rec = next(r for r in corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")[0] if r["id"] == a.song)
    threads = max(1, (os.process_cpu_count() or 2) // 2)  # the worker default (usn_prep.worker)
    out, state = [], {}

    def stage(name, fn):
        try:
            Path("/proc/self/clear_refs").write_text("5")  # reset VmHWM: peak of this stage
        except OSError:
            pass
        w0, c0 = time.monotonic(), time.process_time()
        k0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        state[name] = fn()
        k1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        out.append({"stage": name, "wall_s": round(time.monotonic() - w0, 3),
                    "cpu_s": round(time.process_time() - c0 + (k1.ru_utime + k1.ru_stime - k0.ru_utime - k0.ru_stime), 3),
                    "peak_rss_kib": peak_kib()})  # fmt: skip

    with tempfile.TemporaryDirectory(dir=wd / "tmp") as t:
        tmp = Path(t)
        wav = tmp / "input.wav"

        def decode():
            subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-i", str(root / rec["audio"]), "-map", "0:a:0",
                 "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav)], check=True)  # fmt: skip
            return worker.read_wav(wav)

        stage("decode", decode)
        x, rate = state["decode"]
        ref = selfcheck.voices(gt.derive_file(root / rec["txt"]))[0]
        lines = evaluate.lyric_lines(ref)
        stage("separation", lambda: worker.separate(x, rate, models.model_dir(None), threads))
        vocals, instrumental, _ = state["separation"]
        stem = tmp / "vocals.wav"

        def cont():
            worker.write_mono(stem, vocals.mean(axis=1), rate)
            return usn_contour.contour(stem)

        stage("contour", cont)
        result = state["contour"]

        def gate():
            ft = lead.stem_features(result, vocals, instrumental, rate)
            return lead.select(result["notes"], ft)[0]

        stage("lead_gate", gate)
        stage("clean", lambda: clean.clean(state["lead_gate"]))
        stage("pairing", lambda: pair.pair(state["clean"], lines))
        stage("assembly", lambda: song.build(state["pairing"][0], "input.wav", "Evaluation", None, None))
        if a.stem_out:
            Path(a.stem_out).write_bytes(stem.read_bytes())
    print(json.dumps({"stages": out, "audio_s": round(x.shape[0] / rate, 1), "threads": threads}))


def child_ctc(a) -> None:
    """Inside the scope: the eval-only aligner on the stem of the song (stem made before)."""
    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    from usn_prep import evaluate

    rec = next(r for r in corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")[0] if r["id"] == a.song)
    lines = evaluate.lyric_lines(selfcheck.voices(gt.derive_file(root / rec["txt"]))[0])
    audio = str(wd / "runs" / a.run / "stems" / f"{a.song}.wav")
    env = {**os.environ, "ST3A_THREADS": "4"}
    p = subprocess.run(
        [str(Path(os.environ["CTC_VENV"]) / "bin/python"), str(HERE.parent / "DR-EX09-st3a/ctc_align.py")],
        input=json.dumps({"lines": lines, "jobs": [{"id": "x", "model": "mms", "audio": audio}]}),
        capture_output=True, text=True, check=True, env=env)  # fmt: skip
    o = json.loads(p.stdout.splitlines()[-1])
    print(json.dumps({k: o["results"]["x"][k] for k in ("wall_s", "audio_s")} | {"threads": o["threads"]}))


def busy_pct(seconds: float) -> float:
    def read():
        f = [int(x) for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
        return sum(f), f[3] + f[4]

    t0, i0 = read()
    time.sleep(seconds)
    t1, i1 = read()
    return 100 * (1 - (i1 - i0) / (t1 - t0))


def picks(wd: Path, cache_run: str) -> list[dict]:
    records, _ = corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")
    have = {p.stem for p in (wd / "runs" / cache_run / "cache").glob("*.json")}
    s = sorted((r for r in records if r["id"] in have), key=lambda r: (r["audio_duration_s"], r["id"]))
    return [s[len(s) // 4], s[len(s) // 2], s[3 * len(s) // 4]]


def cmd_run(a) -> None:
    wd = resolve("USN_WORK_DIR")
    cfg = tomllib.loads(rcsim.CONFIG.read_text())
    log = wd / "runs" / f"{a.run}-attempts.jsonl"
    done = set()
    if log.exists():
        done = {(r["song"], r["what"]) for r in map(json.loads, log.read_text().splitlines())
                if r["valid"] and r["exit_code"] == 0}  # fmt: skip
    ps = picks(wd, a.cache_run)
    pending = [(k, rec, w) for k, rec in enumerate(ps, 1) for w in ("chain", "ctc") if (k, w) not in done]
    deadline = time.monotonic() + a.budget_s
    while pending and time.monotonic() < deadline:
        k, rec, what = pending[0]
        with rcsim.host_lock(3600):
            busy = busy_pct(20)
            r = None
            if busy <= a.quiet_pct:
                rid = f"{a.run}-{what}-s{k}-{int(time.time())}"
                argv = [sys.executable, str(Path(__file__).resolve()),
                        "child" if what == "chain" else "child-ctc", "--song", rec["id"],
                        "--run", a.cache_run]  # fmt: skip
                r = rcsim.run(cfg, "LC-0", argv, wd, run_id=rid, capture=True)
        if r is None:
            print("host busy", round(busy, 1), "% - waiting", flush=True)
            time.sleep(60)
            continue
        text = (Path(r["run_dir"]) / "stdout.txt").read_text().strip().splitlines()
        ok = r["exit_code"] == 0 and bool(text)
        row = {"song": k, "what": what, "run_id": rid, "valid": r["valid"], "exit_code": r["exit_code"],
               "wall_s": r["wall_s"], "pre_busy_pct": busy, "hygiene": r["hygiene"],
               "violations": len(r["violations"]), "scope": r["scope"], "profile": r["profile"],
               "worker": json.loads(text[-1]) if ok else None}  # fmt: skip
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(what, k, "valid" if r["valid"] else "INVALID", r["exit_code"], r["wall_s"], flush=True)
        pending.pop(0)
        if not r["valid"] or not ok:
            pending.append((k, rec, what))
        time.sleep(3)
    print("pending", [(w, k) for k, _, w in pending])


def cmd_report(a) -> None:
    wd = resolve("USN_WORK_DIR")
    rows = [json.loads(x) for x in (wd / "runs" / f"{a.run}-attempts.jsonl").read_text().splitlines()]
    out = {"profile": rows[0]["profile"] if rows else None, "songs": {}}
    valid = [r for r in rows if r["valid"] and r["exit_code"] == 0]
    for k in sorted({r["song"] for r in rows}):
        ent = {"attempts": sum(r["song"] == k for r in rows),
               "invalid_attempts": sum(r["song"] == k and not r["valid"] for r in rows)}  # fmt: skip
        for what in ("chain", "ctc"):
            v = [r for r in valid if r["song"] == k and r["what"] == what]
            if not v:
                continue
            r = v[-1]
            w = r["worker"]
            if what == "chain":
                st = w["stages"]
                ent["chain"] = {
                    "audio_s": w["audio_s"], "threads": w["threads"],
                    "stages": {s["stage"]: s for s in st},
                    "sum_wall_s": round(sum(s["wall_s"] for s in st), 1),
                    "sum_cpu_s": round(sum(s["cpu_s"] for s in st), 1),
                    "max_stage_peak_rss_gib": round(max(s["peak_rss_kib"] for s in st) / 2**20, 2),
                    "scope_wall_s": round(r["wall_s"], 1),
                    "scope_memory_peak_gib": round(r["scope"]["memory_peak"] / 2**30, 2),
                    "scope_cpu_s": round(r["scope"]["cpu_usage_s"] - r["scope"].get("ballast_cpu_s", 0), 1),
                    "hygiene_nonscope_pct": r["hygiene"]["host_nonscope_pct"],
                }  # fmt: skip
                ent["chain"]["x_realtime"] = round(ent["chain"]["scope_wall_s"] / w["audio_s"], 2)
            else:
                ent["eval_only_aligner"] = {
                    "wall_s": round(w["wall_s"], 1), "audio_s": round(w["audio_s"], 1),
                    "scope_memory_peak_gib": round(r["scope"]["memory_peak"] / 2**30, 2),
                    "scope_cpu_s": round(r["scope"]["cpu_usage_s"] - r["scope"].get("ballast_cpu_s", 0), 1),
                }  # fmt: skip
        out["songs"][str(k)] = ent
    print(json.dumps(out, indent=1, sort_keys=True))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("run")
    r.add_argument("--cache-run", default="695-pr2-dev275")
    r.add_argument("--budget-s", type=int, default=6 * 3600)
    r.add_argument("--quiet-pct", type=float, default=8.0)
    for name in ("child", "child-ctc"):
        c = sub.add_parser(name)
        c.add_argument("--song", required=True)
        c.add_argument("--run", default="695-pr2-dev275")
        c.add_argument("--stem-out", default=None)
    rp = sub.add_parser("report")
    rp.add_argument("run")
    a = ap.parse_args()
    {"run": cmd_run, "child": child, "child-ctc": child_ctc, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
