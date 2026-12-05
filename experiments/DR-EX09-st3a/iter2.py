# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX09 iteration 2 harness (WP-M2-25): disposable (ADR-0022). DS-DEV only (M1-R5), corpus
read-only. Variants: variants.py; decision rules: README.md.

Run with the tools environment through the corpus wrapper, from the repository root:
  iter2.py run RUN --venvs DIR   per en/de song of the WP-M1-50 sample: ST2 notes, L1 candidate and
                                 plain-lyrics alignment, SP-K4 per variant (resumable)
  iter2.py report RUN            lyric-free aggregate JSON on stdout
--venvs DIR holds ctc/bin/python (requirements-ctc.txt). Needs the stems of the runs st3a-l1 and
st1-l1-dev60 and the notes of the run st2-l1-dev. Per-song rows (numbers only) and newly computed
notes stay under USN_WORK_DIR/runs/RUN.
"""

import argparse
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import st3a  # local: sample, stems, reference, model hashes of WP-M1-50
import variants  # local
from usn import contour, metrics, rcsim, stats, work
from usn.paths import resolve

SEED = 20261206
L1_RUN, ST2_RUN = "st3a-l1", "st2-l1-dev"
NOTES = {"min_probability": 0.0}  # ST2 variant `voiced` of WP-M1-49 (st2-l1.md §7.1)
VARIANTS = ("l1", "note-snap", "note-fill", "note-snapfill", "offset", "plain")
LANGS = ("en", "de")  # prioritised languages; other labels have no admitted model


def sample() -> list[dict]:
    return st3a.songs()


def prioritised() -> list[dict]:
    return [r for r in sample() if r["language"] in ("English", "German")]


def st2_notes(rec: dict, stem: Path, rdir: Path) -> tuple[list[float], str]:
    """Note onsets on the Spleeter stem: stored by WP-M1-49, else the same chain run here."""
    old = resolve("USN_WORK_DIR") / "runs" / ST2_RUN / "songs" / f"{rec['id']}.json"
    if old.exists():
        notes = json.loads(old.read_text())["sources"]["spleeter"]["notes"]["voiced"]
        return [n["onset_s"] for n in notes], ST2_RUN
    new = rdir / "notes" / f"{rec['id']}.json"
    if not new.exists():
        with tempfile.TemporaryDirectory(dir=rdir) as tmp:
            wav = Path(tmp) / "v.wav"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-i", str(stem), "-map", "0:a:0", "-ac", "1",
                 "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
                check=True,
            )  # fmt: skip
            new.write_text(json.dumps(contour.contour(wav, NOTES)["notes"]))
    return [n["onset_s"] for n in json.loads(new.read_text())], "computed"


def evaluate(job: tuple) -> dict:
    rec, rdir, venvs = job
    t0 = time.monotonic()
    lang = st3a.LANG[rec["language"]]
    row = {"id": rec["id"], "language": lang, "variants": {}}
    try:
        notes, lines = st3a.reference(rec)
        # stems of WP-M1-47 or WP-M1-50; nothing is separated here
        stem = st3a.stem_dir(resolve("USN_WORK_DIR") / "runs" / L1_RUN, rec, "spleeter")
        stem = stem / "vocals.flac"
        if not stem.exists():
            raise RuntimeError("no stem")
        note_on, row["notes_from"] = st2_notes(rec, stem, rdir)
        plain, same = variants.plain_lyrics(lines, lang)
        jobs = [{"id": "l1", "model": lang, "audio": str(stem)},
                {"id": "plain", "model": lang, "audio": str(stem), "lines": plain}]  # fmt: skip
        p = subprocess.run(
            st3a.worker_argv(venvs),
            input=json.dumps({"lines": lines, "jobs": jobs}),
            env={**os.environ, "ST3A_THREADS": str(st3a.CTC_THREADS),
                 "OMP_WAIT_POLICY": "PASSIVE", "GOMP_SPINCOUNT": "0"},
            capture_output=True, text=True, check=False,
        )  # fmt: skip
        if p.returncode:
            raise RuntimeError((p.stderr.strip().splitlines() or ["?"])[-1][:200])
        res = json.loads(p.stdout.splitlines()[-1])["results"]
        on, ruled = res["l1"]["onsets"], res["l1"]["by_rule"]
        d = variants.offset(on, ruled, note_on)
        snapped = variants.snap(on, ruled, note_on)
        out = {
            "l1": on,
            "note-snap": snapped,
            "note-fill": variants.fill(on, ruled, note_on),
            "note-snapfill": variants.fill(snapped, ruled, note_on),
            "offset": variants.shift(on, d),
            "plain": [None if i is None else res["plain"]["onsets"][i] for i in same],
        }
        for key, onsets in out.items():
            row["variants"][key] = st3a.score(notes, onsets, None)
        text = [i for i, n in enumerate(notes) if any(c.isalpha() for c in n["syllable"])]
        matched = [i for i in range(len(notes)) if same[i] is not None]
        row["variants"]["plain"] |= {
            "correspondence_share": len(matched) / len(notes),
            "text_correspondence_share": sum(same[i] is not None for i in text) / len(text),
            "matched_syllable_share": metrics.sp_k4_song(
                [notes[i] for i in matched],
                [None if out["plain"][i] is None else {"onset_s": out["plain"][i]}
                 for i in matched],
            )["syllable_share"],
        }  # fmt: skip
        row |= {"offset_s": d, "n_notes": len(note_on), "by_rule": sum(ruled),
                "ruled_moved_by_fill": sum(a != b for a, b, r in
                                           zip(on, out["note-fill"], ruled, strict=True) if r),
                "snapped": sum(a != b for a, b in zip(on, snapped, strict=True))}  # fmt: skip
        stored = l1_stored().get(rec["id"])
        if stored is not None:
            row["l1_max_abs_diff_to_stored_s"] = max(
                (abs(a - b) for a, b in zip(on, stored, strict=True) if a is not None), default=0.0
            )
    except (subprocess.CalledProcessError, RuntimeError, OSError, ValueError) as e:
        row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    row["wall_s"] = time.monotonic() - t0
    return row


def l1_stored() -> dict:
    path = resolve("USN_WORK_DIR") / "runs" / L1_RUN / "results.jsonl"
    rows = map(json.loads, path.read_text().splitlines())
    return {r["id"]: r["methods"]["ctc/spleeter"]["onsets"] for r in rows if "ctc/spleeter" in r["methods"]}


def read_rows(rdir: Path) -> dict:
    """Latest row per song id (a failed song is tried again by the next `run`)."""
    path = rdir / "results.jsonl"
    if not path.exists():
        return {}
    return {r["id"]: r for r in map(json.loads, path.read_text().splitlines())}


def cmd_run(a) -> None:
    wd = resolve("USN_WORK_DIR")
    resolve("USN_CORPUS_DIR")
    st3a.verify_models()
    rdir = wd / "runs" / a.run
    if not rdir.exists():
        room = work.headroom(wd, need_gb=2)
        if not room["ok"]:
            raise SystemExit(f"headroom: {room}")
        rdir = work.new_run(wd, a.run, sys.argv)
        (rdir / "headroom.json").write_text(json.dumps(room))
    (rdir / "notes").mkdir(exist_ok=True)
    done = {i for i, r in read_rows(rdir).items() if "error" not in r}
    todo = [r for r in prioritised() if r["id"] not in done][: a.limit]
    os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = "2"  # pYIN workers
    ctx = multiprocessing.get_context("spawn")
    count = 0
    for start in range(0, len(todo), a.batch):
        batch = todo[start : start + a.batch]
        # Holding the RC-SIM host lock keeps this load out of other jobs' measured runs. The pool
        # ends inside the lock.
        with rcsim.host_lock(6 * 3600), ProcessPoolExecutor(a.workers, mp_context=ctx) as ex:
            for fut in as_completed([ex.submit(evaluate, (r, rdir, a.venvs)) for r in batch]):
                row = fut.result()
                with (rdir / "results.jsonl").open("a") as f:
                    f.write(json.dumps(row) + "\n")
                count += 1
                print(count, "/", len(todo), row["language"], round(row["wall_s"]),
                      row.get("error", ""), flush=True)  # fmt: skip
        time.sleep(3)  # let a waiting job take the lock


def paired(rows: list[dict], key: str, field: str) -> dict:
    c = {r["id"]: r["variants"][key][field] for r in rows}
    b = {r["id"]: r["variants"]["l1"][field] for r in rows}
    res = stats.paired(c, b, 0.0, SEED)
    ci = stats.bootstrap([[c[i] - b[i]] for i in sorted(c)], stats.mean, SEED)
    return {"n": res["n"], "mean_difference": res["mean_difference"],
            "ci95": [ci["lower"], ci["upper"]], "one_sided_lower_95": res["lower_bound"],
            "songs_better": sum(c[i] > b[i] for i in c),
            "songs_worse": sum(c[i] < b[i] for i in c)}  # fmt: skip


def group(rows: list[dict]) -> dict:
    out: dict = {"songs": len(rows), "judged_n_ge_min": len(rows) >= metrics.K4_MIN_SONGS,
                 "variants": {}, "paired_to_l1": {}, "kept_for_l2": {}}  # fmt: skip
    for key in VARIANTS:
        m = [r["variants"][key] for r in rows]
        fields = ["syllable_share", "line_share", "text_syllable_share"]
        if key == "plain":
            fields += ["correspondence_share", "text_correspondence_share",
                       "matched_syllable_share"]  # fmt: skip
        out["variants"][key] = {f: st3a.summary([x[f] for x in m]) for f in fields} | {
            "pooled_syllable_share": sum(x["syllable_share"] * x["n_syllables"] for x in m)
            / sum(x["n_syllables"] for x in m)
        }
        if key == "l1":
            continue
        out["paired_to_l1"][key] = {
            f: paired(rows, key, f) for f in ("syllable_share", "line_share", "text_syllable_share")
        }
        # decision rule (README): one-sided 95 % lower bound of the syllable share above zero
        out["kept_for_l2"][key] = (
            out["paired_to_l1"][key]["syllable_share"]["one_sided_lower_95"] > 0
        )
    shifts = [r["offset_s"] for r in rows if r["offset_s"]]
    changed = [r for r in rows if r["offset_s"]]
    out["offset_check"] = {
        "songs_shifted": len(shifts), "shifts_s_sorted": sorted(round(x, 2) for x in shifts),
        "shifted_songs_better": sum(r["variants"]["offset"]["syllable_share"]
                                    > r["variants"]["l1"]["syllable_share"] for r in changed),
        "shifted_songs_worse": sum(r["variants"]["offset"]["syllable_share"]
                                   < r["variants"]["l1"]["syllable_share"] for r in changed),
    }  # fmt: skip
    total = sum(r["variants"]["l1"]["n_syllables"] for r in rows)
    out["placement"] = {
        "syllables": total,
        "share_without_characters": sum(r["by_rule"] for r in rows) / total,
        "without_characters_moved_by_fill": sum(r["ruled_moved_by_fill"] for r in rows),
        "syllables_moved_by_snap": sum(r["snapped"] for r in rows),
    }
    return out


def hit_split(rows: list[dict]) -> dict:
    """Pooled hit share per variant, syllables with text against syllables without characters."""
    by_id = {r["id"]: r for r in sample()}
    out: dict = {}
    for row in rows:
        notes, _ = st3a.reference(by_id[row["id"]])
        for key in VARIANTS:
            for note, t in zip(notes, row["variants"][key]["onsets"], strict=True):
                kind = "text" if any(c.isalpha() for c in note["syllable"]) else "no_characters"
                h = out.setdefault(key, {}).setdefault(kind, [0, 0])
                h[0] += (
                    t is not None and abs(t - note["onset_s"]) <= metrics.K4_SYLLABLE_TOL_S + 1e-9
                )
                h[1] += 1
    return {k: {x: {"n": n, "share": h / n} for x, (h, n) in v.items()} for k, v in out.items()}


def cmd_report(a) -> None:
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    rows = read_rows(rdir)
    ok = [rows[i] for i in sorted(rows) if "error" not in rows[i]]
    selected = sample()
    reasons: dict = {}
    for r in selected:
        lang = st3a.LANG.get(r["language"], "other")
        if lang == "other":
            why = "no L1 candidate (no admitted model, SP-F7)"
        elif r["id"] not in rows:
            why = "not run"
        elif "error" in rows[r["id"]]:
            why = "error"
        else:
            continue
        reasons[f"{lang}: {why}"] = reasons.get(f"{lang}: {why}", 0) + 1
    diffs = [r["l1_max_abs_diff_to_stored_s"] for r in ok if "l1_max_abs_diff_to_stored_s" in r]
    stored = l1_stored()
    out = {
        "stamp": metrics.stamp("SP-K4", syllable_tol_s=metrics.K4_SYLLABLE_TOL_S,
                               line_tol_s=metrics.K4_LINE_TOL_S, min_songs=metrics.K4_MIN_SONGS),
        "seed": SEED,
        "constants": {k: getattr(variants, k) for k in
                      ("SNAP_S", "GAP_S", "HOLD_S", "STEP_S", "OFFSET_RANGE_S", "OFFSET_STEP_S",
                       "OFFSET_MATCH_S", "OFFSET_MIN_S", "OFFSET_GAIN")},
        "songs_selected": len(selected), "songs_scored": len(ok),
        "songs_not_scored": reasons,
        "errors": sorted(r["error"] for r in rows.values() if "error" in r),
        "songs_without_l1_row": sum(r["id"] not in stored for r in ok),
        "l1_reproduction": {"songs_compared": len(diffs),
                            "songs_identical": sum(d <= 1e-9 for d in diffs),
                            "max_abs_onset_diff_s": max(diffs, default=None)},
        "notes_from": {s: sum(r["notes_from"] == s for r in ok) for s in (ST2_RUN, "computed")},
        "languages": {},
    }  # fmt: skip
    for lang in LANGS:
        sel = [r for r in ok if r["language"] == lang]
        out["languages"][lang] = group(sel) | {"pooled_hit_share": hit_split(sel)}
        out["languages"][lang]["songs_in_l1_report"] = group([r for r in sel if r["id"] in stored])
    out["run"] = json.loads((rdir / "manifest.json").read_text())
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("run")
    p.add_argument("run")
    p.add_argument("--venvs", type=Path, required=True)
    p.add_argument("--limit", type=int, help="smoke test only")
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--workers", type=int, default=4)
    p.set_defaults(f=cmd_run)
    p = sub.add_parser("report")
    p.add_argument("run")
    p.set_defaults(f=cmd_report)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
