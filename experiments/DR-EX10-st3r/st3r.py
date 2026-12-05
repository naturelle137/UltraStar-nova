# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX10 L1 harness (WP-M2-22): disposable (ADR-0022). DS-DEV only (M1-R5), corpus read-only.

Run with the tools environment through the corpus wrapper, from the repository root:
  st3r.py run RUN --venv DIR      per method and song: recognised words of the Spleeter vocal stem
  st3r.py rcsim PREFIX --venv DIR    indicative resource profile: RC-SIM LC-0
  st3r.py report RUN PREFIX       lyric-free aggregate JSON on stdout
  st3r.py selftest                checks of the passage logic (no data)
--venv DIR holds bin/python with requirements-asr.txt. Stems are read from the WP-M1-47 and
WP-M1-50 runs. Recognised words (lyrics) and per-song rows stay under USN_WORK_DIR; reference
lyrics are read from the .txt in memory only.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import yaml_lite  # local: minimal manifest reader
from usn import corpus, gt, metrics, rcsim, selfcheck, stats, work
from usn.paths import REPO_ROOT, resolve

HERE = Path(__file__).resolve().parent
ST1 = HERE.parent / "DR-EX07-st1"  # Spleeter manifest of the stems
ST1_RUN, ST3A_RUN = "st1-l1-dev60", "st3a-l1"  # WP-M1-47 stems; same method, WP-M1-50
SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
SEED = 20261205
LANG = {"English": "en", "German": "de"}
METHODS = (
    "fw-tiny", "fw-base", "fw-small", "fw-base-vad", "fw-small-vad",
    "vosk-small", "wcpp-tiny", "wcpp-base", "wcpp-small",
)  # fmt: skip
ADMISSIBLE = tuple(m for m in METHODS if not m.startswith("vosk"))  # F3S-06 rank 1 and 2
GAP_S, MARGIN_S = 7.0, 1.0  # non-vocal passage: note-free stretch, shrunk next to notes
QUIET_DB = -30.0  # below the 95th percentile of the stem's frame RMS
FRAME_S = 0.05
THREADS = 4


def verify_models() -> None:
    root = resolve("USN_MODEL_DIR")
    for folder, name, digest in yaml_lite.files(HERE / "models.yaml"):
        with open(root / folder / name, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise SystemExit(f"hash mismatch: {folder}/{name}")


def stem(song: str) -> Path | None:
    for run in (ST1_RUN, ST3A_RUN):
        p = resolve("USN_WORK_DIR") / "runs" / run / "stems" / song / "spleeter" / "vocals.flac"
        if p.exists():
            return p
    return None


def songs() -> list[dict]:
    """Single-voice English and German DS-DEV songs: those of the WP-M1-47 sample ("draw"), plus
    the other German ones with a Spleeter stem of WP-M1-50 ("de-ext"). Draw first, id order."""
    split = json.loads(SPLIT.read_text())
    wd = resolve("USN_WORK_DIR")
    recs, digest = corpus.load_manifest(wd / "manifests" / "corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise SystemExit("manifest does not match split v2")
    dev = set(split["dev_ids"])
    if dev & set(split["ho_ids"]):
        raise SystemExit("split overlap")
    rows = (wd / "runs" / ST1_RUN / "results.jsonl").read_text().splitlines()
    draw = {json.loads(x)["id"] for x in rows}
    if not draw <= dev:
        raise SystemExit("WP-M1-47 sample outside DS-DEV")
    out = []
    for r in recs:
        lang = LANG.get(r["language"])
        if r["id"] not in dev or r["voices"] != 1 or lang is None or stem(r["id"]) is None:
            continue
        group = "draw" if r["id"] in draw else "de-ext"
        if group == "draw" or lang == "de":
            out.append(r | {"lang": lang, "group": group})
    return sorted(out, key=lambda r: (r["group"] != "draw", r["id"]))


def method_songs(method: str, all_songs: list[dict]) -> list[dict]:
    """whisper.cpp (same weights as faster-whisper) runs on the WP-M1-47 draw only."""
    return [r for r in all_songs if r["group"] == "draw" or not method.startswith("wcpp")]


def reference(rec: dict) -> tuple[list[dict], str]:
    """Reference notes (all kinds) and the lyric text: syllables joined per line."""
    notes = selfcheck.voices(gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"]))[0]
    lines: dict = {}
    for n in notes:
        lines.setdefault(n["line"], []).append(n["syllable"])
    return notes, " ".join("".join(lines[k]) for k in sorted(lines))


# --- non-vocal passages --------------------------------------------------------------------


def passages(notes: list[dict], audio_s: float) -> list[tuple[float, float]]:
    """Stretches of at least GAP_S without a reference note, MARGIN_S away from every note."""
    out, end = [], None
    for n in sorted(notes, key=lambda n: n["onset_s"]):
        start = 0.0 if end is None else end
        if n["onset_s"] - start >= GAP_S:
            out.append((0.0 if end is None else end + MARGIN_S, n["onset_s"] - MARGIN_S))
        end = max(end or 0.0, n["offset_s"])
    if end is not None and audio_s - end >= GAP_S:
        out.append((end + MARGIN_S, audio_s))
    return out


def frame_db(wave: np.ndarray, rate: int) -> np.ndarray:
    """Frame RMS in dB relative to the 95th percentile of the song."""
    n = int(rate * FRAME_S)
    frames = wave[: len(wave) // n * n].reshape(-1, n).astype(np.float64)
    db = 10 * np.log10((frames**2).mean(axis=1) + 1e-12)
    return db - np.percentile(db, 95)


def hallucination(words: list, spans: list, db: np.ndarray) -> dict:
    """Words whose midpoint lies in a non-vocal passage; "quiet": the stem is below QUIET_DB over
    the whole word."""
    inside = [w for w in words if any(a <= (w[0] + w[1]) / 2 < b for a, b in spans)]
    quiet = 0
    for start, end, _ in inside:
        i = min(int(start / FRAME_S), len(db) - 1)
        j = max(i + 1, int(np.ceil(end / FRAME_S)))
        quiet += bool(db[i:j].max() < QUIET_DB)
    mask = np.zeros(len(db), bool)
    for a, b in spans:
        mask[int(a / FRAME_S) : int(b / FRAME_S)] = True
    return {
        "passages": len(spans),
        "passage_s": sum(b - a for a, b in spans),
        "passage_quiet_s": float((db[mask] < QUIET_DB).sum()) * FRAME_S,
        "words": len(words),
        "words_in_passages": len(inside),
        "words_in_passages_quiet": quiet,
    }


def selftest(a) -> None:
    notes = [{"onset_s": 10.0, "offset_s": 12.0}, {"onset_s": 15.0, "offset_s": 16.0},
             {"onset_s": 30.0, "offset_s": 31.0}]  # fmt: skip
    spans = passages(notes, 40.0)
    assert spans == [(0.0, 9.0), (17.0, 29.0), (32.0, 40.0)], spans
    assert passages(notes[:1], 18.0) == [(0.0, 9.0)]
    rate = 1000
    wave = np.zeros(40 * rate, np.float32)
    wave[10 * rate : 31 * rate] = 0.5
    db = frame_db(wave, rate)
    words = [[1.0, 1.5, "a"], [10.2, 10.5, "b"], [20.0, 20.4, "c"], [39.9, 40.5, "d"]]
    h = hallucination(words, spans, db)
    assert (h["words_in_passages"], h["words_in_passages_quiet"]) == (2, 1), h
    assert h["passage_s"] == 29.0
    print("selftest ok")


# --- run -----------------------------------------------------------------------------------


def recognise(venv: Path, method: str, jobs: list[dict], rdir: Path) -> None:
    """One worker process for `jobs`; every finished song is written as soon as it arrives."""
    out = rdir / "words" / method
    out.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(
        [str(venv / "bin/python"), str(HERE / "asr.py")], stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE if len(jobs) == 1 else subprocess.DEVNULL,
        env={**os.environ, "ST3R_THREADS": str(THREADS), "OMP_NUM_THREADS": str(THREADS),
             "OMP_WAIT_POLICY": "PASSIVE"},
        text=True,
    ) as p:  # fmt: skip
        p.stdin.write(json.dumps({"method": method, "jobs": jobs}))
        p.stdin.close()
        for line in p.stdout:
            row = json.loads(line)
            tmp = out / f"{row['id']}.tmp"
            tmp.write_text(json.dumps(row))
            tmp.rename(out / f"{row['id']}.json")
        if len(jobs) == 1 and (err := p.stderr.read()) and p.wait():
            (out / f"{jobs[0]['id']}.err").write_text(err[-2000:])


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
    chosen = songs()
    deadline = time.monotonic() + a.budget_s
    for method in a.methods.split(","):
        done = {p.stem for p in (rdir / "words" / method).glob("*.json")}
        todo = [
            {"id": r["id"], "language": r["lang"], "audio": str(stem(r["id"]))}
            for r in method_songs(method, chosen)
            if r["id"] not in done
        ]
        workers = a.workers * (2 if method.startswith("vosk") else 1)  # vosk: single thread
        for start in range(0, len(todo), a.batch):
            if time.monotonic() > deadline:
                print("budget reached", flush=True)
                return
            batch = todo[start : start + a.batch]
            chunks = [batch[k::workers] for k in range(workers) if batch[k::workers]]
            # Holding the RC-SIM host lock keeps this load out of other jobs' measured runs.
            with rcsim.host_lock(6 * 3600, poll_s=0.05):
                t0 = time.monotonic()
                with ThreadPoolExecutor(len(chunks)) as ex:
                    list(ex.map(recognise, *zip(*((a.venv, method, c, rdir) for c in chunks),
                                                 strict=True)))  # fmt: skip
                have = {p.stem for p in (rdir / "words" / method).glob("*.json")}
                missing = [j for j in batch if j["id"] not in have]
                for job in missing:  # once more alone, keeping the error text
                    recognise(a.venv, method, [job], rdir)
            print(method, min(start + a.batch, len(todo)), "/", len(todo),
                  round(time.monotonic() - t0), "s retried", len(missing),
                  flush=True)  # fmt: skip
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
    """Inside the scope: one method on one existing stem (separation not included)."""
    rec = next(r for r in songs() if r["id"] == a.song)
    job = {"id": rec["id"], "language": rec["lang"], "audio": str(stem(rec["id"]))}
    p = subprocess.run(
        [str(a.venv / "bin/python"), str(HERE / "asr.py")],
        input=json.dumps({"method": a.method, "jobs": [job]}),
        env={**os.environ, "ST3R_THREADS": str(THREADS), "OMP_NUM_THREADS": str(THREADS)},
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    out = json.loads(p.stdout.splitlines()[-1])
    # numbers only: the recognised words must not reach the run record
    numbers = {k: out[k] for k in ("wall_s", "audio_s")} | {"words": len(out["words"])}
    print(json.dumps(numbers))


def rcsim_picks() -> dict:
    """Per language the draw songs at duration Q1, median and Q3."""
    out = {}
    for lang in ("en", "de"):
        s = sorted((r for r in songs() if r["lang"] == lang and r["group"] == "draw"),
                   key=lambda r: (r["audio_duration_s"], r["id"]))  # fmt: skip
        out[lang] = [s[len(s) // 4], s[len(s) // 2], s[3 * len(s) // 4]]
    return out


def cmd_rcsim(a) -> None:
    """Every method on 3 English songs; Vosk (one model per language) also on 3 German ones."""
    wd = resolve("USN_WORK_DIR")
    verify_models()
    cfg = tomllib.loads(rcsim.CONFIG.read_text())
    log = wd / "runs" / f"{a.prefix}-attempts.jsonl"
    done = set()
    if log.exists():
        done = {(r["method"], r["language"], r["song"]) for r in
                map(json.loads, log.read_text().splitlines())
                if r["valid"] and r["exit_code"] == 0}  # fmt: skip
    picks = rcsim_picks()
    pending = [
        (m, lang, k, picks[lang][k - 1])
        for m in a.methods.split(",")
        for lang in (("en", "de") if m.startswith("vosk") else ("en",))
        for k in (1, 2, 3)
        if (m, lang, k) not in done
    ]
    deadline = time.monotonic() + a.budget_s
    while pending and time.monotonic() < deadline:
        method, lang, k, rec = pending[0]
        with rcsim.host_lock(3600):
            busy = busy_pct(10)
            r = None
            if busy <= a.quiet_pct:
                rid = f"{a.prefix}-{method}-{lang}{k}-{int(time.time())}"
                argv = [sys.executable, str(HERE / "st3r.py"), "rcsim-child", method,
                        "--venv", str(a.venv), "--song", rec["id"]]  # fmt: skip
                r = rcsim.run(cfg, "LC-0", argv, wd, run_id=rid, capture=True)
        if r is None:
            print("host busy", round(busy, 1), "% - waiting", flush=True)
            time.sleep(60)
            continue
        text = (Path(r["run_dir"]) / "stdout.txt").read_text().strip().splitlines()
        ok = r["exit_code"] == 0 and bool(text)
        row = {"method": method, "language": lang, "song": k, "run_id": rid, "valid": r["valid"],
               "exit_code": r["exit_code"], "wall_s": r["wall_s"], "pre_busy_pct": busy,
               "profile": r.get("profile"), "hygiene": r["hygiene"],
               "violations": len(r["violations"]), "scope": r["scope"],
               "worker": json.loads(text[-1]) if ok else None}  # fmt: skip
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(method, lang, k, "valid" if r["valid"] else "INVALID", r["exit_code"],
              round(r["wall_s"], 1), flush=True)  # fmt: skip
        pending.pop(0)
        attempts = sum(1 for x in map(json.loads, log.read_text().splitlines())
                       if (x["method"], x["language"], x["song"]) == (method, lang, k))  # fmt: skip
        if (not r["valid"] or not ok) and attempts < 3:
            pending.append((method, lang, k, rec))
        time.sleep(3)
    print("pending", [(m, x, k) for m, x, k, _ in pending])


# --- report --------------------------------------------------------------------------------


def load_stem(path: Path) -> tuple[np.ndarray, int]:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-ac", "1", "-ar", "16000",
         "-f", "f32le", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, dtype="<f4"), 16000


def score_song(rec: dict, rdir: Path) -> list[dict]:
    """Rows of one song, all methods that recognised it (numbers only)."""
    notes, ref = reference(rec)
    wave, rate = load_stem(stem(rec["id"]))
    spans, db = passages(notes, len(wave) / rate), frame_db(wave, rate)
    rows = []
    for method in METHODS:
        path = rdir / "words" / method / f"{rec['id']}.json"
        if not path.exists():
            continue
        words = json.loads(path.read_text())["words"]
        hyp = " ".join(w[2] for w in words)
        k5 = metrics.sp_k5([{"id": rec["id"], "language": rec["lang"], "ref": ref, "hyp": hyp}])
        one = k5["per_song"][rec["id"]]
        h = metrics.normalise_text(hyp)
        rows.append(one | {
            "id": rec["id"], "method": method, "group": rec["group"],
            "hyp_words": len(h.split()), "hyp_chars": len(h), "empty": not h,
        } | {"halluc": hallucination(words, spans, db)})  # fmt: skip
    return rows


def interval(values: list) -> dict:
    ci = stats.bootstrap([[x] for x in values], stats.mean, SEED)
    return {"n": len(values), "mean": metrics.macro(values),
            "median": stats.percentile(values, 50)[0],
            "ci95": [ci["lower"], ci["upper"]]}  # fmt: skip


def group(rows: list[dict]) -> dict:
    h = [r["halluc"] for r in rows]
    total = {k: sum(x[k] for x in h) for k in h[0]}
    with_passage = [x for x in h if x["passages"]]
    minutes = total["passage_s"] / 60
    return {
        "songs": len(rows),
        "wer": interval([r["wer"] for r in rows]),
        "cer": interval([r["cer"] for r in rows]),
        "pooled_wer_weighted": sum(r["wer"] * r["ref_words"] for r in rows)
        / sum(r["ref_words"] for r in rows),
        "pooled_cer_weighted": sum(r["cer"] * r["ref_chars"] for r in rows)
        / sum(r["ref_chars"] for r in rows),
        "songs_wer_ge_1": sum(r["wer"] >= 1 for r in rows),
        "songs_empty": sum(r["empty"] for r in rows),
        "hyp_to_ref_words": sum(r["hyp_words"] for r in rows) / sum(r["ref_words"] for r in rows),
        "non_vocal": total | {
            "songs_with_passage": len(with_passage),
            "songs_with_word_in_passage": sum(x["words_in_passages"] > 0 for x in with_passage),
            "songs_with_quiet_word": sum(x["words_in_passages_quiet"] > 0 for x in with_passage),
            "words_per_passage_minute": total["words_in_passages"] / minutes if minutes else None,
            "share_of_words_in_passages": total["words_in_passages"] / total["words"]
            if total["words"] else None,
            "quiet_words_per_quiet_minute":
                total["words_in_passages_quiet"] / (total["passage_quiet_s"] / 60)
                if total["passage_quiet_s"] else None,
        },
    }  # fmt: skip


def paired(rows: list[dict], cand: str, ref: str) -> dict:
    """WER difference candidate - reference on the songs both recognised (negative = better)."""
    c = {r["id"]: r["wer"] for r in rows if r["method"] == cand}
    b = {r["id"]: r["wer"] for r in rows if r["method"] == ref}
    ids = sorted(c.keys() & b.keys())
    if not ids:
        return {"n": 0}
    d = [c[i] - b[i] for i in ids]
    ci = stats.bootstrap([[x] for x in d], stats.mean, SEED)
    return {"n": len(ids), "mean_difference": stats.mean(d), "ci95": [ci["lower"], ci["upper"]],
            "candidate_better_songs": sum(x < 0 for x in d)}  # fmt: skip


def lowest(methods: dict) -> dict:
    """Rule 3: per sample the admissible method with the lowest mean WER, among those that
    recognised every song of it (whisper.cpp has no "de-ext" songs, so none under "de")."""
    out = {}
    for key in ("en", "de_draw", "de"):
        have = {m: methods[m][key] for m in ADMISSIBLE if key in methods[m]}
        most = max((g["songs"] for g in have.values()), default=0)
        means = {m: g["wer"]["mean"] for m, g in have.items() if g["songs"] == most}
        out[key] = min(means, key=means.get, default=None)
    return out


def cmd_report(a) -> None:
    wd = resolve("USN_WORK_DIR")
    rdir = wd / "runs" / a.run
    chosen = songs()
    rows = [r for s in chosen for r in score_song(s, rdir)]
    (rdir / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    out: dict = {
        "stamp": metrics.stamp("SP-K5", normalisation="lower,-punct,-hyphen/~,collapse-ws"),
        "seed": SEED, "judged": False,
        "passage_rule": {"gap_s": GAP_S, "margin_s": MARGIN_S, "quiet_db": QUIET_DB,
                         "frame_s": FRAME_S},
        "songs_selected": {f"{x}/{g}": sum(s["lang"] == x and s["group"] == g for s in chosen)
                           for x in ("en", "de") for g in ("draw", "de-ext")},
        "methods": {}, "paired": {},
    }  # fmt: skip
    for method in METHODS:
        own = [r for r in rows if r["method"] == method]
        expected = method_songs(method, chosen)
        entry: dict = {"songs_expected": len(expected), "songs_recognised": len(own),
                       "errors": len(list((rdir / "words" / method).glob("*.err")))}  # fmt: skip
        for key, pick in (
            ("en", lambda r: r["language"] == "en"),
            ("de", lambda r: r["language"] == "de"),
            ("de_draw", lambda r: r["language"] == "de" and r["group"] == "draw"),
        ):
            if part := [r for r in own if pick(r)]:
                entry[key] = group(part)
        out["methods"][method] = entry
    pairs = (("fw-base", "fw-tiny"), ("fw-small", "fw-base"), ("fw-base-vad", "fw-base"),
             ("fw-small-vad", "fw-small"), ("vosk-small", "fw-small"), ("wcpp-tiny", "fw-tiny"),
             ("wcpp-base", "fw-base"), ("wcpp-small", "fw-small"))  # fmt: skip
    for lang in ("en", "de"):
        part = [r for r in rows if r["language"] == lang]
        out["paired"][lang] = {f"{c} - {b}": paired(part, c, b) for c, b in pairs}
    out["lowest_mean_wer_admissible"] = lowest(out["methods"])  # rule 3
    log = wd / "runs" / f"{a.prefix}-attempts.jsonl"
    if log.exists():
        out["rcsim_attempts"] = [json.loads(x) for x in log.read_text().splitlines()]
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("run")
    p.add_argument("run")
    p.add_argument("--methods", default=",".join(METHODS))
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--budget-s", type=float, default=6600)
    p.add_argument("--need-gb", type=float, default=5)
    p.set_defaults(f=cmd_run)
    p = sub.add_parser("rcsim")
    p.add_argument("prefix")
    p.add_argument("--methods", default=",".join(METHODS))
    p.add_argument("--quiet-pct", type=float, default=7.0)
    p.add_argument("--budget-s", type=float, default=3600)
    p.set_defaults(f=cmd_rcsim)
    p = sub.add_parser("rcsim-child")
    p.add_argument("method")
    p.add_argument("--song", required=True)
    p.set_defaults(f=rcsim_child)
    p = sub.add_parser("report")
    p.add_argument("run")
    p.add_argument("prefix")
    p.set_defaults(f=cmd_report)
    p = sub.add_parser("selftest")
    p.set_defaults(f=selftest)
    for name in ("run", "rcsim", "rcsim-child"):
        sub.choices[name].add_argument("--venv", type=Path, required=True)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
