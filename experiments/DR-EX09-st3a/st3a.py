# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX09 L1 harness (WP-M1-50): disposable (ADR-0022). DS-DEV only (M1-R5), corpus read-only.

Run with the tools environment through the corpus wrapper, from the repository root:
  st3a.py run RUN --venvs DIR     per song: missing WP-M1-47 stems, then SP-K4 per source and method
  st3a.py rcsim PREFIX --venvs DIR   indicative resource profile: RC-SIM LC-0
  st3a.py report RUN PREFIX       lyric-free aggregate JSON on stdout
  st3a.py recompute RUN           SP-K4 version 3 from the stored onsets of RUN: per language and
                                  method the text-syllable share (usn.metrics.sp_k4_song)
--venvs DIR holds {spleeter,ctc}/bin/python (requirements: DR-EX07 requirements-spleeter.txt,
requirements-ctc.txt). Lyrics are read from the .txt in memory and passed to workers by pipe; per-song
rows (numbers only) and stems stay
under USN_WORK_DIR.
"""

import argparse
import hashlib
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import time
import tomllib
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import yaml_lite  # local: minimal manifest reader
from usn import align, contour, corpus, gt, metrics, rcsim, selfcheck, stats, work
from usn.paths import REPO_ROOT, resolve

HERE = Path(__file__).resolve().parent
ST1 = HERE.parent / "DR-EX07-st1"  # its stems, separation worker and Spleeter manifest
ST1_RUN = "st1-l1-dev60"
SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
SEED = 20261204
STEMS = ("spleeter", "mask")
SOURCES = (*STEMS, "mix")  # mask and mix are controls: WP-M1-47 sample songs only
LANG = {"English": "en", "German": "de"}  # every other label: no admitted model -> "other"
FIT = 0.80  # reporting aid only (share of songs at or above); SP-K4 thresholds: metrics.md
CTC_THREADS = 5


def verify_models() -> None:
    root = resolve("USN_MODEL_DIR")
    for manifest in (HERE / "models.yaml", ST1 / "models.yaml"):
        for folder, name, digest in yaml_lite.files(manifest):
            if manifest.parent == ST1 and not folder.startswith("spleeter"):
                continue
            with open(root / folder / name, "rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise SystemExit(f"hash mismatch: {folder}/{name}")


def songs() -> list[dict]:
    """Single-voice DS-DEV songs: those of the WP-M1-47 sample plus every non-English one."""
    split = json.loads(SPLIT.read_text())
    wd = resolve("USN_WORK_DIR")
    recs, digest = corpus.load_manifest(wd / "manifests" / "corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise SystemExit("manifest does not match split v2")
    dev = set(split["dev_ids"])
    if dev & set(split["ho_ids"]):
        raise SystemExit("split overlap")
    rows = (wd / "runs" / ST1_RUN / "results.jsonl").read_text().splitlines()
    st1 = {json.loads(x)["id"] for x in rows}
    if not st1 <= dev:
        raise SystemExit("WP-M1-47 sample outside DS-DEV")
    out = [
        r | {"st1_sample": r["id"] in st1}
        for r in recs
        if r["id"] in dev and r["voices"] == 1 and (r["id"] in st1 or r["language"] != "English")
    ]
    return sorted(out, key=lambda r: r["id"])


def stem_dir(rdir: Path, rec: dict, method: str) -> Path:
    old = resolve("USN_WORK_DIR") / "runs" / ST1_RUN / "stems" / rec["id"] / method
    return old if (old / "vocals.flac").exists() else rdir / "stems" / rec["id"] / method


def separate(rdir: Path, rec: dict, venvs: Path, methods: tuple) -> None:
    for m in methods:
        d = stem_dir(rdir, rec, m)
        if (d / "vocals.flac").exists() and (d / "done").exists() or ST1_RUN in d.parts:
            continue
        py = str(venvs / "spleeter/bin/python") if m == "spleeter" else sys.executable
        audio = resolve("USN_CORPUS_DIR") / rec["audio"]
        subprocess.run(
            [py, str(ST1 / "separate.py"), m, str(audio), str(d)],
            env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "tools/src"), "ST1_THREADS": "8"},
            check=True, capture_output=True,
        )  # fmt: skip
        (d / "done").touch()


def reference(rec: dict) -> tuple[list[dict], list[list[str]]]:
    """Reference notes (all kinds, as DR-EX07 downstream) and the timing-stripped syllables."""
    notes = selfcheck.voices(gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"]))[0]
    lines: dict = {}
    for n in notes:
        lines.setdefault(n["line"], []).append(n["syllable"])
    ordered = [lines[k] for k in sorted(lines)]
    if [s for line in ordered for s in line] != [n["syllable"] for n in notes]:
        raise SystemExit(f"{rec['id']}: notes are not ordered by line")
    return notes, ordered


def baseline(job: tuple) -> list:
    """Training-free chain usn.contour -> usn.align on one source (SP-A3.1)."""
    audio, lines, scratch = job
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        wav = Path(tmp) / "v.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-i", str(audio), "-map", "0:a:0", "-ac", "1",
             "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
            check=True,
        )  # fmt: skip
        gen = contour.contour(wav, {"min_probability": 0.5})["notes"]  # gate of st3a-l1
    return [None if a is None else a["onset_s"] for a in align.align(lines, gen)["aligned"]]


def ctc_jobs(rec: dict, sources: dict) -> list[dict]:
    """Candidate aligner of the language on every source; MMS_FA (eval-only) on Spleeter."""
    lang = LANG.get(rec["language"])
    jobs = [{"id": f"ctc/{s}", "model": lang, "audio": str(p)}
            for s, p in sources.items() if lang]  # fmt: skip
    if lang == "de" and not rec["st1_sample"]:
        return jobs  # compute cut during the run (README, deviations)
    return jobs + [{"id": "mms/spleeter", "model": "mms", "audio": str(sources["spleeter"])}]


def worker_argv(venvs: Path) -> list[str]:
    return [str(venvs / "ctc/bin/python"), str(HERE / "ctc_align.py")]


def score(notes: list[dict], onsets: list, by_rule: list | None) -> dict:
    """SP-K4 (version 3: text syllables, usn.metrics.sp_k4_song) plus diagnostics; numbers only."""
    aligned = [None if t is None else {"onset_s": t} for t in onsets]
    k4 = metrics.sp_k4_song(notes, aligned)
    text = [i for i, n in enumerate(notes) if any(c.isalpha() for c in n["syllable"])]
    err = sorted(onsets[i] - notes[i]["onset_s"] for i in text if onsets[i] is not None)
    out = {k: k4[k] for k in ("syllable_share", "line_share", "n_syllables", "n_uncounted",
                              "n_lines")}  # fmt: skip
    out["onsets"] = onsets
    if by_rule is not None:
        out["by_rule"] = sum(by_rule)
    if err:
        med = stats.percentile(err, 50)[0]
        out["median_signed_error_s"] = med
        out["median_abs_error_s"] = stats.percentile([abs(e) for e in err], 50)[0]
        shifted = [None if t is None else {"onset_s": t - med} for t in onsets]
        # oracle diagnostic: one constant offset per song taken from the reference; not a result
        out["offset_oracle_share"] = metrics.sp_k4_song(notes, shifted)["syllable_share"]
    return out


def used_sources(rec: dict) -> tuple:
    return SOURCES if rec["st1_sample"] else SOURCES[:1]


def evaluate(job: tuple) -> dict:
    """Baseline and aligners of one song whose stems exist; returns its numbers-only row."""
    rec, rdir, venvs = job
    t0 = time.monotonic()
    row = {"id": rec["id"], "language": LANG.get(rec["language"], "other"),
           "st1_sample": rec["st1_sample"], "methods": {}}  # fmt: skip
    try:
        notes, lines = reference(rec)
        sources = {s: stem_dir(rdir, rec, s) / "vocals.flac" for s in used_sources(rec)
                   if s in STEMS}  # fmt: skip
        if "mix" in used_sources(rec):
            sources["mix"] = resolve("USN_CORPUS_DIR") / rec["audio"]
        p = subprocess.run(
            worker_argv(venvs),
            input=json.dumps({"lines": lines, "jobs": ctc_jobs(rec, sources)}),
            env={**os.environ, "ST3A_THREADS": str(CTC_THREADS),
                 # spinning OpenMP threads collapse throughput on a shared host
                 "OMP_WAIT_POLICY": "PASSIVE", "GOMP_SPINCOUNT": "0"},
            capture_output=True, text=True, check=False,
        )  # fmt: skip
        if p.returncode:
            raise RuntimeError((p.stderr.strip().splitlines() or ["?"])[-1][:200])
        for s, path in sources.items():
            row["methods"][f"base/{s}"] = score(notes, baseline((path, lines, rdir)), None)
        for key, res in json.loads(p.stdout.splitlines()[-1])["results"].items():
            row["methods"][key] = score(notes, res["onsets"], res["by_rule"]) | {
                "wall_s": res["wall_s"], "audio_s": res["audio_s"]}  # fmt: skip
    except (subprocess.CalledProcessError, RuntimeError, OSError, ValueError) as e:
        row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    row["wall_s"] = time.monotonic() - t0
    return row


def cmd_run(a) -> None:
    wd = resolve("USN_WORK_DIR")
    resolve("USN_CORPUS_DIR")
    verify_models()
    rdir = wd / "runs" / a.run
    if not rdir.exists():
        room = work.headroom(wd, need_gb=a.need_gb)
        if not room["ok"]:
            raise SystemExit(f"headroom: {room}")
        rdir = work.new_run(wd, a.run, sys.argv)
        (rdir / "headroom.json").write_text(json.dumps(room))
    rows = rdir / "results.jsonl"
    done = set()
    if rows.exists():
        done = {json.loads(x)["id"] for x in rows.read_text().splitlines()}
    # WP-M1-47 sample first, then the other German songs, then other languages (id order = hash)
    order = sorted(songs(), key=lambda r: (not r["st1_sample"], r["language"] != "German", r["id"]))
    todo = [r for r in order if r["id"] not in done][: a.limit]
    os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = "2"  # baseline workers
    ctx = multiprocessing.get_context("spawn")
    count = 0
    with ProcessPoolExecutor(a.workers, mp_context=ctx) as ex:
        for start in range(0, len(todo), a.batch):
            batch = todo[start : start + a.batch]
            # Holding the RC-SIM host lock keeps this load out of other jobs' measured runs.
            with rcsim.host_lock(6 * 3600, poll_s=0.05):
                t0, ready = time.monotonic(), []
                for rec in batch:  # one separation at a time (memory)
                    stems = tuple(s for s in used_sources(rec) if s in STEMS)
                    separate(rdir, rec, a.venvs, stems)
                    ready.append((rec, rdir, a.venvs))
                print("stems", round(time.monotonic() - t0), "s", flush=True)
                for fut in as_completed([ex.submit(evaluate, j) for j in ready]):
                    row = fut.result()
                    with rows.open("a") as f:
                        f.write(json.dumps(row) + "\n")
                    count += 1
                    shares = {k: round(v["syllable_share"], 3) for k, v in row["methods"].items()}
                    print(count, "/", len(todo), row["language"], round(row["wall_s"]),
                          shares if a.verbose else "", row.get("error", ""), flush=True)  # fmt: skip
            time.sleep(3)  # let a waiting job take the lock


# --- RC-SIM --------------------------------------------------------------------------------


def busy_pct(seconds: float) -> float:
    def read():
        f = [int(x) for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
        return sum(f), f[3] + f[4]

    t0, i0 = read()
    time.sleep(seconds)
    t1, i1 = read()
    return 100 * (1 - (i1 - i0) / (t1 - t0))


def rcsim_child(a) -> None:
    """Inside the scope: one aligner on one Spleeter stem (stem prepared before, not timed)."""
    rec = next(r for r in songs() if r["id"] == a.song)
    _, lines = reference(rec)
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    audio = str(stem_dir(rdir, rec, "spleeter") / "vocals.flac")
    job = {"id": "x", "model": a.model, "audio": audio}
    p = subprocess.run(
        worker_argv(a.venvs),
        input=json.dumps({"lines": lines, "jobs": [job]}),
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    out = json.loads(p.stdout.splitlines()[-1])
    res = out["results"]["x"]
    print(json.dumps({k: res[k] for k in ("wall_s", "audio_s")} | {"threads": out["threads"]}))


def cmd_rcsim(a) -> None:
    """en and mms on 3 English, de on 3 German songs (duration Q1, median, Q3 of the run)."""
    wd = resolve("USN_WORK_DIR")
    verify_models()
    cfg = tomllib.loads(rcsim.CONFIG.read_text())
    log = wd / "runs" / f"{a.prefix}-attempts.jsonl"
    done = set()
    if log.exists():
        done = {(r["song"], r["model"]) for r in map(json.loads, log.read_text().splitlines())
                if r["valid"] and r["exit_code"] == 0}  # fmt: skip
    ran = {json.loads(x)["id"] for x in
           (wd / "runs" / a.run / "results.jsonl").read_text().splitlines()}  # fmt: skip
    pending = []
    for model, language in (("en", "English"), ("de", "German"), ("mms", "English")):
        s = sorted((r for r in songs() if r["language"] == language and r["id"] in ran),
                   key=lambda r: (r["audio_duration_s"], r["id"]))  # fmt: skip
        picks = (s[len(s) // 4], s[len(s) // 2], s[3 * len(s) // 4])
        pending += [(k, rec, model) for k, rec in enumerate(picks, 1) if (k, model) not in done]
    deadline = time.monotonic() + a.budget_s
    while pending and time.monotonic() < deadline:
        k, rec, model = pending[0]
        with rcsim.host_lock(3600):
            busy = busy_pct(20)
            r = None
            if busy <= a.quiet_pct:
                rid = f"{a.prefix}-{model}-s{k}-{int(time.time())}"
                argv = [sys.executable, str(HERE / "st3a.py"), "rcsim-child", a.run,
                        "--venvs", str(a.venvs), "--song", rec["id"], "--model", model]  # fmt: skip
                r = rcsim.run(cfg, "LC-0", argv, wd, run_id=rid, capture=True)
        if r is None:
            print("host busy", round(busy, 1), "% - waiting", flush=True)
            time.sleep(60)
            continue
        text = (Path(r["run_dir"]) / "stdout.txt").read_text().strip().splitlines()
        ok = r["exit_code"] == 0 and bool(text)
        row = {"song": k, "model": model, "run_id": rid, "valid": r["valid"],
               "exit_code": r["exit_code"], "wall_s": r["wall_s"], "pre_busy_pct": busy,
               "hygiene": r["hygiene"], "violations": len(r["violations"]),
               "scope": r["scope"], "worker": json.loads(text[-1]) if ok else None}  # fmt: skip
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(model, k, "valid" if r["valid"] else "INVALID", r["exit_code"], r["wall_s"],
              flush=True)  # fmt: skip
        pending.pop(0)
        if not r["valid"] or not ok:
            pending.append((k, rec, model))
        time.sleep(3)
    print("pending", [(m, k) for k, _, m in pending])


# --- report --------------------------------------------------------------------------------


def summary(values: list) -> dict:
    v = [x for x in values if x is not None]
    if not v:
        return {"n": 0}
    ci = stats.bootstrap([[x] for x in v], stats.mean, SEED)
    return {"n": len(v), "mean": stats.mean(v), "median": stats.percentile(v, 50)[0],
            "ci95": [ci["lower"], ci["upper"]]}  # fmt: skip


def paired(rows: list[dict], cand: str, ref: str) -> dict:
    pick = [r for r in rows if cand in r["methods"] and ref in r["methods"]]
    if not pick:
        return {"n": 0}
    c = {r["id"]: r["methods"][cand]["syllable_share"] for r in pick}
    b = {r["id"]: r["methods"][ref]["syllable_share"] for r in pick}
    res = stats.paired(c, b, 0.0, SEED)
    ci = stats.bootstrap([[c[i] - b[i]] for i in sorted(c)], stats.mean, SEED)
    return {"n": res["n"], "mean_difference": res["mean_difference"],
            "ci95": [ci["lower"], ci["upper"]], "one_sided_lower": res["lower_bound"],
            "candidate_better_songs": sum(c[i] > b[i] for i in c)}  # fmt: skip


def group(rows: list[dict]) -> dict:
    out: dict = {"songs": len(rows), "methods": {}, "paired": {}}
    for key in sorted({k for r in rows for k in r["methods"]}):
        m = [r["methods"][key] for r in rows if key in r["methods"]]
        out["methods"][key] = {
            f: summary([x.get(f) for x in m])
            for f in ("syllable_share", "line_share", "offset_oracle_share", "median_signed_error_s", "median_abs_error_s")
        } | {
            "songs_syllable_share_ge_fit": sum(x["syllable_share"] >= FIT for x in m),
            "songs_syllable_share_lt_0.2": sum(x["syllable_share"] < 0.2 for x in m),
            "pooled_syllable_share": sum(x["syllable_share"] * x["n_syllables"] for x in m)
            / sum(x["n_syllables"] for x in m),
            "share_of_syllables_placed_by_rule":
                sum(x.get("by_rule", 0) for x in m) / sum(x["n_syllables"] for x in m),
        }  # fmt: skip
    for cand, ref in (("ctc/spleeter", "base/spleeter"), ("ctc/spleeter", "ctc/mask"),
                      ("ctc/spleeter", "ctc/mix"), ("ctc/mask", "ctc/mix"),
                      ("mms/spleeter", "ctc/spleeter"), ("mms/spleeter", "base/spleeter"),
                      ("base/spleeter", "base/mask")):  # fmt: skip
        out["paired"][f"{cand} - {ref}"] = paired(rows, cand, ref)
    return out


def breakdown(rows: list[dict]) -> dict:
    """Candidate on Spleeter: percentiles, KPI-G16 strata, hit rate of text vs rule-placed
    syllables, and the selected songs without a row."""
    wd = resolve("USN_WORK_DIR")
    recs, _ = corpus.load_manifest(wd / "manifests" / "corpus-v2.jsonl")
    dev = set(json.loads(SPLIT.read_text())["dev_ids"])
    pool = sorted((r for r in recs if r["id"] in dev), key=lambda r: r["id"])
    labels = corpus.stratum_labels(pool)
    index = {r["id"]: i for i, r in enumerate(pool)}
    shares = {r["id"]: r["methods"]["ctc/spleeter"]["syllable_share"] for r in rows}
    strata: dict = {}
    for dim, values in labels.items():
        for label in sorted({values[index[i]] for i in shares}):
            v = [s for i, s in shares.items() if values[index[i]] == label]
            strata[f"{dim}={label}"] = {"n": len(v), "mean": stats.mean(v)}
    by_id = {r["id"]: r for r in songs()}
    hits = {"text": [0, 0], "without_characters": [0, 0]}
    for row in rows:
        notes, _ = reference(by_id[row["id"]])
        for note, t in zip(notes, row["methods"]["ctc/spleeter"]["onsets"], strict=True):
            h = hits["text" if any(c.isalpha() for c in note["syllable"]) else "without_characters"]
            h[0] += t is not None and abs(t - note["onset_s"]) <= metrics.K4_SYLLABLE_TOL_S + 1e-9
            h[1] += 1
    v = sorted(shares.values())
    sung = stats.bootstrap([[x] for x in v], stats.mean, SEED)
    return {"percentiles": {str(p): stats.percentile(v, p)[0] for p in (10, 25, 50, 75, 90)},
            "one_sided_lower_95": sung["one_sided_lower"], "strata": strata,
            "pooled_hit_share": {k: {"n": n, "share": h / n} for k, (h, n) in hits.items()}}  # fmt: skip


def cmd_recompute(a) -> None:
    """SP-K4 version 3 from the stored onsets of RUN (no alignment): per language and method the
    mean and median share and the one-sided 95 % lower bound, through usn.metrics.sp_k4_song."""
    resolve("USN_CORPUS_DIR")
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    rows = [json.loads(x) for x in (rdir / "results.jsonl").read_text().splitlines()]
    by_id = {r["id"]: r for r in songs()}
    shares: dict = {}
    for row in (r for r in rows if "error" not in r):
        notes, _ = reference(by_id[row["id"]])
        for key, res in row["methods"].items():
            aligned = [None if t is None else {"onset_s": t} for t in res["onsets"]]
            k4 = metrics.sp_k4_song(notes, aligned)
            shares.setdefault((row["language"], key), []).append(k4["syllable_share"])
    out: dict = {"stamp": metrics.stamp("SP-K4", syllable_tol_s=metrics.K4_SYLLABLE_TOL_S,
                                        line_tol_s=metrics.K4_LINE_TOL_S,
                                        min_songs=metrics.K4_MIN_SONGS), "languages": {}}  # fmt: skip
    for (lang, key), v in sorted(shares.items()):
        v = [x for x in v if x is not None]
        ci = stats.bootstrap([[x] for x in v], stats.mean, SEED)
        out["languages"].setdefault(lang, {})[key] = {
            "n": len(v), "mean": stats.mean(v), "median": stats.percentile(v, 50)[0],
            "ci95": [ci["lower"], ci["upper"]], "one_sided_lower_95": ci["one_sided_lower"],
            "songs_ge_fit": sum(x >= FIT for x in v)}  # fmt: skip
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def cmd_report(a) -> None:
    wd = resolve("USN_WORK_DIR")
    rows = [json.loads(x) for x in (wd / "runs" / a.run / "results.jsonl").read_text().splitlines()]
    ok = [r for r in rows if "error" not in r]
    out: dict = {
        "stamp": metrics.stamp("SP-K4", syllable_tol_s=metrics.K4_SYLLABLE_TOL_S,
                               line_tol_s=metrics.K4_LINE_TOL_S, min_songs=metrics.K4_MIN_SONGS),
        "seed": SEED, "songs_selected": len(songs()), "songs_run": len(rows),
        "songs_ok": len(ok), "errors": sorted(r["error"] for r in rows if "error" in r),
        "languages": {x: group([r for r in ok if r["language"] == x]) for x in ("en", "de", "other")},
        "de_st1_sample_only": group([r for r in ok if r["language"] == "de" and r["st1_sample"]]),
    }  # fmt: skip
    for lang in ("en", "de"):
        out["languages"][lang]["candidate"] = breakdown([r for r in ok if r["language"] == lang])
    ran = {r["id"] for r in rows}
    missing = [LANG.get(r["language"], "other") for r in songs() if r["id"] not in ran]
    out["songs_missing_by_language"] = {x: missing.count(x) for x in sorted(set(missing))}
    log = wd / "runs" / f"{a.prefix}-attempts.jsonl"
    if log.exists():
        out["rcsim_attempts"] = [json.loads(x) for x in log.read_text().splitlines()]
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("run")
    p.add_argument("run")
    p.add_argument("--limit", type=int)
    p.add_argument("--batch", type=int, default=12)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--need-gb", type=float, default=10)
    p.set_defaults(f=cmd_run)
    p = sub.add_parser("rcsim")
    p.add_argument("prefix")
    p.add_argument("--run", default="st3a-l1")
    p.add_argument("--quiet-pct", type=float, default=7.0)
    p.add_argument("--budget-s", type=float, default=3600)
    p.set_defaults(f=cmd_rcsim)
    p = sub.add_parser("rcsim-child")
    p.add_argument("run")
    p.add_argument("--song", required=True)
    p.add_argument("--model", required=True)
    p.set_defaults(f=rcsim_child)
    p = sub.add_parser("report")
    p.add_argument("run")
    p.add_argument("prefix")
    p.set_defaults(f=cmd_report)
    p = sub.add_parser("recompute")
    p.add_argument("run")
    p.set_defaults(f=cmd_recompute)
    for name in ("run", "rcsim", "rcsim-child"):
        sub.choices[name].add_argument("--venvs", type=Path, required=True)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
