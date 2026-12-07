# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX08 iteration 3 harness (WP-M2-33): disposable (ADR-0022). DS-DEV only (M1-R5).

Run with the tools environment through the corpus wrapper, from the repository root:
  iter3.py selftest                   synthetic data only; no corpus needed
  iter3.py run RUN --venv V           per song: segmentation variants on pYIN (Spleeter stem) and
                                      the frame hits of the ceiling sources
  iter3.py pairs RUN                  VM-09 duplicate pairs inside DS-DEV: SP-K2/SP-K3 between .txt
  iter3.py report RUN                 aggregate JSON on stdout (lyric-free, no song ids)
--venv: environment of requirements-f0.txt. Reuses iter2.py (estimators, cue splitting). Generated
notes and per-song rows stay under USN_WORK_DIR. Rules: README.md, section "Iteration 3".
"""

import argparse
import itertools
import json
import os
import re
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import iter2
import numpy as np
import st2
from usn import contour, gt, metrics, rcsim, selfcheck, stats, syllabify
from usn.paths import resolve

SR, HOP = iter2.SR, iter2.HOP
SYL_RUN = iter2.SYL_RUN
# Variant suffixes on pYIN (Spleeter stem). † = uses the lyrics and the eval-only alignment run.
VARIANTS = ("", "+med", "+onset", "+med+onset", "+rsyl", "=rsyl", "+med+onset+rsyl")
VOICED, BEST_K2, BEST_ONSET = (
    "",
    "+med",
    "+onset",
)  # st2-iter2 reference and its two bests
PAIRED_AGAINST = {
    "voiced": VOICED,
    "iter2_best_k2": BEST_K2,
    "iter2_best_onset": BEST_ONSET,
}
# metric -> the st2-iter2 best it is judged against (README rule 6)
JUDGED_AGAINST = {"match": BEST_K2, "onset_f": BEST_ONSET, "median_abs_onset_ms": BEST_ONSET,
                  "abs_gap_error_ms": BEST_ONSET}  # fmt: skip
STEMS = ("htdemucs", "umxhq")  # ceiling sources besides the Spleeter stem (eval-only)
CEIL_UNIONS = {  # name -> (sources, voicing counted)
    "spleeter_estimators_reliable": (("spleeter/pyin", "spleeter/praat", "spleeter/harvest",
                                      "spleeter/swiftf0"), "rel"),
    "spleeter_estimators_any": (("spleeter/pyin", "spleeter/praat", "spleeter/harvest",
                                 "spleeter/swiftf0"), "raw"),
    "all_sources_reliable": (("spleeter/pyin", "spleeter/praat", "spleeter/harvest",
                              "spleeter/swiftf0", "htdemucs/pyin", "umxhq/pyin"), "rel"),
    "all_sources_any": (("spleeter/pyin", "spleeter/praat", "spleeter/harvest",
                         "spleeter/swiftf0", "htdemucs/pyin", "umxhq/pyin"), "raw"),
}  # fmt: skip
MIN_PAIRS = 5  # VM-09: skipped with a note below this
DUP_DURATION_S = 2.0
SEED_PAIRS = 20261207


def words_of(notes: list[dict]) -> list[dict]:
    """Words of the reference .txt (timing stripped): a word ends at a syllable ending in
    whitespace or at the end of a line; `~` notes extend the previous word. Returns
    {"text", "first": index of its first note}, text = letters only, in song order."""
    out: list[dict] = []
    open_word = False
    prev_line = None
    for i, n in enumerate(notes):
        s = n["syllable"]
        if n["line"] != prev_line:
            open_word = False
        prev_line = n["line"]
        text = re.sub(r"[^\w']", "", s.replace("~", ""))
        if text:
            if not open_word:
                out.append({"text": text, "first": i})
            else:
                out[-1]["text"] += text
            open_word = not s.endswith((" ", "\t"))
        elif s.endswith((" ", "\t")):
            open_word = False
    return out


def realistic_cues(
    words: list[dict], note_onsets: list, lang: str, t: np.ndarray, midi: np.ndarray
) -> list[float]:
    """Syllable onsets from realistic syllabification of plain lyrics: the number of syllables
    per word comes from `usn.syllabify` on the word text (never from the .txt split); the word
    onset is the aligned onset of its first note (ST3-A run, null = no cue for the word); the
    onsets inside a word split the voiced time between its onset and the next aligned word
    onset into equal parts. A word whose next word has no onset gets its onset only."""
    cues: list[float] = []
    for w, nxt in zip(words, [*words[1:], None], strict=True):
        a = note_onsets[w["first"]] if w["first"] < len(note_onsets) else None
        if a is None:
            continue
        cues.append(float(a))
        k = (
            len(syllabify.syllabify_word(w["text"], lang))
            if lang in ("de", "en")
            else 1
        )
        if k < 2:
            continue
        b = None
        if nxt is not None and nxt["first"] < len(note_onsets):
            b = note_onsets[nxt["first"]]
        if b is None and nxt is not None:
            continue
        end = (
            np.inf if b is None else float(b)
        )  # last word: until the last voiced frame
        voiced_t = t[(t >= a) & (t < end) & np.isfinite(midi)]
        if len(voiced_t) < k:
            continue
        cues += [float(voiced_t[int(len(voiced_t) * j / k)]) for j in range(1, k)]
    return sorted(set(cues))


def frame_hits(ref: list[dict], t: np.ndarray, f0: np.ndarray, ok: np.ndarray) -> dict:
    """Per frame inside pitched reference notes: `rel` = reliable and within +-1 semitone
    (octave-folded), `raw` = an estimate exists and matches, whatever the voicing decision."""
    f0 = np.asarray(f0, float)[: len(t)]
    midi = 69 + 12 * np.log2(np.where(f0 > 0, f0, np.nan) / 440.0)
    rel, raw = [], []
    for n in ref:
        if n["kind"] not in gt.PITCHED:
            continue
        sel = (t >= n["onset_s"]) & (t < n["offset_s"])
        d = np.abs((midi[sel] - n["pitch"] + 6) % 12 - 6)
        hit = d <= 1.0 + 1e-9
        rel.append(hit & ok[sel])
        raw.append(hit)
    cat = lambda x: np.concatenate(x) if x else np.zeros(0, bool)
    return {"rel": cat(rel), "raw": cat(raw)}


def ceiling_counts(hits: dict) -> dict:
    """Frame counts of single sources and unions (numbers only)."""
    total = len(next(iter(hits.values()))["rel"])
    out: dict = {"total": total, "single": {}, "union": {}}
    for src, h in hits.items():
        out["single"][src] = {k: int(h[k].sum()) for k in ("rel", "raw")}
    for name, (srcs, mode) in CEIL_UNIONS.items():
        acc = np.zeros(total, bool)
        for s in srcs:
            acc |= hits[s][mode]
        out["union"][name] = int(acc.sum())
    return out


def pyin_only(wav: Path) -> tuple:
    lr = contour.librosa
    y, _ = lr.load(wav, sr=SR, mono=True)
    f0, voiced, prob = lr.pyin(
        y, fmin=contour.PARAMS["fmin_hz"], fmax=contour.PARAMS["fmax_hz"], sr=SR,
        frame_length=contour.PARAMS["frame_length"], hop_length=HOP, fill_na=None,
    )  # fmt: skip
    res = iter2.run_contour(wav, (f0, voiced, prob))
    t = np.array([x["t_s"] for x in res["frames"]])
    ok = np.array([x["voiced"] for x in res["frames"]])
    return t, np.asarray(f0, float)[: len(t)], ok


def variants_on(
    res: dict, wav: Path, words: list, note_onsets: list, lang: str
) -> dict:
    """The README variants on the pYIN result of `iter2.transcribe` (cues "", "+med", "+onset")."""
    t, f0, ok = res["t"], res["f0"], res["ok"]
    notes = res["notes"]
    midi = iter2.midi_of(f0, ok)
    midi_med = iter2.midi_of(iter2.smooth(f0, ok), ok)
    y, _ = contour.librosa.load(wav, sr=SR, mono=True)
    onsets = [float(x) for x in contour.librosa.onset.onset_detect(
        y=y, sr=SR, hop_length=HOP, units="time")]  # fmt: skip
    cues = realistic_cues(words, note_onsets, lang, t, midi) if words else []
    out = {"": notes[""], "+med": notes["+med"], "+onset": notes["+onset"]}
    out["+med+onset"] = iter2.split_at(notes["+med"], t, midi_med, onsets)
    out["+rsyl"] = iter2.split_at(notes[""], t, midi, cues) if cues else notes[""]
    out["=rsyl"] = iter2.syllable_notes(t, midi, cues) if cues else notes[""]
    out["+med+onset+rsyl"] = (
        iter2.split_at(out["+med+onset"], t, midi_med, cues)
        if cues
        else out["+med+onset"]
    )
    return out


def process(job: tuple) -> dict:
    rec, scratch, venv, note_onsets = job
    ref, _ = st2.reference(rec)
    words = words_of(ref)
    lang = {"German": "de", "English": "en"}.get(rec.get("language"), "other")
    usable = bool(note_onsets) and len(note_onsets) == len(ref)
    out: dict = {"id": rec["id"], "syllable_cue": usable, "n_words": len(words)}
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        tmp = Path(tmp)
        wav = tmp / "spleeter.wav"
        st2.to_wav(st2.audio_path(rec, "spleeter"), wav)
        res = iter2.transcribe(wav, venv, tmp, ("", "+med", "+onset"), None)
        out["notes"] = variants_on(
            res["pyin"], wav, words, note_onsets if usable else [], lang
        )
        hits = {
            f"spleeter/{e}": frame_hits(ref, r["t"], r["f0"], r["ok"])
            for e, r in res.items()
        }
        for stem in STEMS:
            sw = tmp / f"{stem}.wav"
            st2.to_wav(st2.audio_path(rec, stem), sw)
            t, f0, ok = pyin_only(sw)
            hits[f"{stem}/pyin"] = frame_hits(ref, t, f0, ok)
        n = min(len(h["rel"]) for h in hits.values())  # same audio, same grid
        out["ceiling"] = ceiling_counts({k: {m: v[:n] for m, v in h.items()}
                                         for k, h in hits.items()})  # fmt: skip
    return out


def note_onsets_by_song() -> dict:
    """Song id -> aligned onset per .txt note (ST3-A run, ctc/spleeter); None = unplaced."""
    rows = (resolve("USN_WORK_DIR") / "runs" / SYL_RUN / "results.jsonl").read_text()
    out = {}
    for line in rows.splitlines():
        r = json.loads(line)
        m = r.get("methods", {}).get("ctc/spleeter")
        if m:
            out[r["id"]] = m["onsets"]
    return out


def cmd_run(a) -> None:
    resolve("USN_CORPUS_DIR")
    rdir = st2.run_dir(a.run, sys.argv)
    chosen, _ = st2.songs()
    chosen = chosen[: a.limit] if a.limit else chosen
    cues = note_onsets_by_song()
    todo = [r for r in chosen if not (rdir / "songs" / f"{r['id']}.json").exists()]
    os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = "2"
    for i in range(0, len(todo), a.workers):
        # The pool must end inside the host lock: forked workers inherit the lock descriptor.
        with (
            rcsim.host_lock(6 * 3600, poll_s=0.05),
            ProcessPoolExecutor(a.workers) as ex,
        ):
            jobs = [
                (r, rdir, a.venv, cues.get(r["id"])) for r in todo[i : i + a.workers]
            ]
            for out in ex.map(process, jobs):
                path = rdir / "songs" / f"{out['id']}.json"
                path.with_suffix(".tmp").write_text(json.dumps(out))
                path.with_suffix(".tmp").rename(path)
        print(min(i + a.workers, len(todo)), "/", len(todo), flush=True)
        time.sleep(3)  # let a waiting job take the lock


def norm_title(rec: dict) -> str:
    folder = (rec.get("audio") or rec["txt"]).split("/")[0].lower()
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)|\[.*?\]", "", folder))


def duplicate_pairs(recs: list[dict]) -> list[tuple[dict, dict]]:
    """Two .txt versions of one recording: same audio hash, or same normalised folder name and
    durations within DUP_DURATION_S. Pairs are unordered; both songs are given."""
    out = []
    for a, b in itertools.combinations(recs, 2):
        same_hash = a.get("audio_sha256") and a["audio_sha256"] == b.get("audio_sha256")
        same_name = (
            norm_title(a) == norm_title(b)
            and abs(
                (a.get("audio_duration_s") or 0) - (b.get("audio_duration_s") or 1e9)
            )
            < DUP_DURATION_S
        )
        if same_hash or same_name:
            out.append((a, b))
    return out


def txt_notes(rec: dict) -> list[dict]:
    return [n for n in selfcheck.voices(gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"]))[0]
            if n["kind"] in gt.PITCHED]  # fmt: skip


def cmd_pairs(a) -> None:
    """VM-09 ground-truth ceiling: SP-K2/SP-K3 of one .txt version against the other (both
    directions), over duplicate pairs inside DS-DEV (no held-out song is read)."""
    resolve("USN_CORPUS_DIR")
    rdir = st2.run_dir(a.run, sys.argv)
    split = json.loads(st2.SPLIT.read_text())
    recs, digest = corpus_manifest()
    if digest != split["manifest_sha256"]:
        raise SystemExit("manifest does not match split v2")
    dev = [r for r in recs if r["id"] in set(split["dev_ids"]) and r.get("voices") == 1]
    pairs = duplicate_pairs(dev)
    rows = []
    for a_rec, b_rec in pairs:
        na, nb = txt_notes(a_rec), txt_notes(b_rec)
        songs = [{"id": "ab", "ref": nb, "gen": na}, {"id": "ba", "ref": na, "gen": nb}]
        k2, k3 = metrics.sp_k2(songs), metrics.sp_k3(songs)
        rows.append(
            {
                k: {"k2": k2["per_song"][k], "k3": k3["per_song"][k]}
                for k in ("ab", "ba")
            }
        )
    (rdir / "pairs.json").write_text(
        json.dumps({"n_all_dev_single": len(dev), "rows": rows})
    )
    print(len(pairs), "pairs in DS-DEV")


def corpus_manifest():
    from usn import corpus

    return corpus.load_manifest(
        resolve("USN_WORK_DIR") / "manifests" / "corpus-v2.jsonl"
    )


def ceiling_report(rows: dict) -> dict:
    """Mean per-song frame share with bootstrap CI: singles, unions, and the gap to pYIN."""
    ids = sorted(rows)
    share = lambda f: [
        f(rows[i]["ceiling"]) / rows[i]["ceiling"]["total"]
        for i in ids
        if rows[i]["ceiling"]["total"]
    ]
    out: dict = {"single": {}, "union": {}}
    for src in rows[ids[0]]["ceiling"]["single"]:
        out["single"][src] = {m: st2.agg(share(lambda c, s=src, m=m: c["single"][s][m]))
                              for m in ("rel", "raw")}  # fmt: skip
    base = {i: rows[i]["ceiling"]["single"]["spleeter/pyin"]["rel"] / rows[i]["ceiling"]["total"]
            for i in ids if rows[i]["ceiling"]["total"]}  # fmt: skip
    for name in CEIL_UNIONS:
        vals = {
            i: rows[i]["ceiling"]["union"][name] / rows[i]["ceiling"]["total"]
            for i in base
        }
        out["union"][name] = st2.agg(list(vals.values())) | {
            "minus_spleeter_pyin_reliable": iter2.paired(vals, base, stats.mean, 1)
        }
        out["union"][name]["unreached"] = 1 - out["union"][name]["mean"]
    return out


def pairs_report(rdir: Path) -> dict:
    path = rdir / "pairs.json"
    if not path.exists():
        return {"status": "not run"}
    d = json.loads(path.read_text())
    n = len(d["rows"])
    out: dict = {"n_pairs": n, "n_ds_dev_single_voice_songs": d["n_all_dev_single"],
                 "min_pairs": MIN_PAIRS}  # fmt: skip
    if n < MIN_PAIRS:
        out["status"] = (
            "skipped under VM-09 (fewer than 5 duplicate pairs); values descriptive"
        )
    else:
        out["status"] = "measured"
    vals = [
        d_[x][k] for d_ in d["rows"] for x in ("ab", "ba") for k in ("k2",) if d_[x][k]
    ]
    keys = ("match", "exact", "octave_error", "match_after_offset")
    out["sp_k2_directional"] = {
        m: {"n": len(vals), "values": [round(v[m], 3) for v in vals if v.get(m) is not None]}
        for m in keys}  # fmt: skip
    if n >= MIN_PAIRS:
        for m in keys:
            ci = stats.bootstrap(
                [[v[m]] for v in vals if v.get(m) is not None], stats.mean, SEED_PAIRS
            )
            out["sp_k2_directional"][m]["mean"] = stats.mean(
                [v[m] for v in vals if v.get(m) is not None]
            )
            out["sp_k2_directional"][m]["ci95"] = [ci["lower"], ci["upper"]]
    out["sp_k3_directional"] = [d_[x]["k3"] for d_ in d["rows"] for x in ("ab", "ba")]
    return out


def cmd_report(a) -> None:
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    chosen, info = st2.songs()
    chosen = chosen[: a.limit] if a.limit else chosen
    refs = {r["id"]: st2.reference(r)[0] for r in chosen}
    rows = {
        r["id"]: json.loads((rdir / "songs" / f"{r['id']}.json").read_text())
        for r in chosen
    }
    out: dict = {
        "sample": info | {"songs": len(chosen),
                          "songs_with_syllable_cue": sum(r["syllable_cue"] for r in rows.values())},
        "run": json.loads((rdir / "manifest.json").read_text()), "seed_paired": st2.SEED,
        "reference_variants": PAIRED_AGAINST, "judged_against": JUDGED_AGAINST,
        "chains": {}, "paired": {},
    }  # fmt: skip
    per: dict = {}
    for c in VARIANTS:
        key = f"pyin{c}"
        songs = [{"id": i, "ref": refs[i], "gen": rows[i]["notes"][c]} for i in rows]
        k2, k3 = metrics.sp_k2(songs), metrics.sp_k3(songs)
        per[c] = {i: k2["per_song"][i] | k3["per_song"][i] for i in rows}
        col = lambda m, c=c: [p[m] for p in per[c].values()]
        chain = {
            "eval_only": "syl" in c,
            "stamp_k2": k2["stamp"],
            "stamp_k3": k3["stamp"],
        }
        for m in ("match", "exact", "octave_error", "match_after_offset"):
            chain[f"k2.{m}"] = k2["macro"][m]
        for m, v in k3["median_over_songs"].items():
            chain[f"k3.median_over_songs.{m}"] = v
        for m in ("onset_f", "onset_precision", "onset_recall"):
            chain[f"k3.{m}"] = st2.agg(col(m))
        chain["notes_gen_over_ref"] = st2.agg(
            [p["n_gen"] / p["n_ref"] if p["n_ref"] else None for p in per[c].values()]
        )
        out["chains"][key] = chain
    for c in VARIANTS:
        out["paired"][f"pyin{c}"] = {
            ref_name: {
                m: iter2.paired({i: per[c][i][m] for i in rows},
                                {i: per[rc][i][m] for i in rows}, stat, sign)
                for m, stat, sign in iter2.PAIRED}
            for ref_name, rc in PAIRED_AGAINST.items() if rc != c}  # fmt: skip
    cand = {}
    for c in VARIANTS:
        if c in (VOICED, BEST_K2, BEST_ONSET):
            continue
        p = out["paired"][f"pyin{c}"]
        better = [
            m
            for m, rc in JUDGED_AGAINST.items()
            if m in ("match", "onset_f") and p[_ref_name(rc)][m]["improves"]
        ]
        better_k3 = [
            m
            for m, rc in JUDGED_AGAINST.items()
            if m not in ("match", "onset_f") and p[_ref_name(rc)][m]["improves"]
        ]
        worse = [
            m for m, rc in JUDGED_AGAINST.items() if p[_ref_name(rc)][m]["worsens"]
        ]
        cand[f"pyin{c}"] = {
            "admissible": "syl" not in c,
            "improves": better,
            "improves_k3": better_k3,
            "worsens": worse,
            "dr_m02_candidate": "syl" not in c and bool(better),
        }
    out["decision_rule"] = cand
    out["ceiling_frames"] = ceiling_report(rows)
    out["ceiling_pairs"] = pairs_report(rdir)
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def _ref_name(c: str) -> str:
    return next(k for k, v in PAIRED_AGAINST.items() if v == c)


def cmd_selftest(a) -> None:
    """Known answers on synthetic data: words, realistic cues, hits and unions, pairs."""
    notes = [{"syllable": s, "line": ln} for s, ln in
             [("Hel", 0), ("lo ", 0), ("wor", 0), ("ld", 0), ("~ ", 0), ("Cal", 1), ("ling ", 1),
              ("me", 1)]]  # fmt: skip
    w = words_of(notes)
    assert [x["text"] for x in w] == ["Hello", "world", "Calling", "me"], w
    assert [x["first"] for x in w] == [0, 2, 5, 7], w
    t = np.arange(400) * 0.01
    midi = np.full(400, 60.0)
    onsets = [0.0, 0.0, 1.0, 1.0, 1.0, 2.0, 2.0, 3.0]
    cues = realistic_cues(w, onsets, "en", t, midi)
    assert 0.0 in cues and 1.0 in cues and 2.0 in cues and 3.0 in cues, cues
    assert any(0.4 < c < 0.6 for c in cues), cues  # "Hello": 2 syllables over 0..1 s
    assert not any(1.2 < c < 1.8 for c in cues), cues  # "world": one syllable
    assert realistic_cues(w, [None] * 8, "en", t, midi) == []
    assert realistic_cues(w, onsets, "other", t, midi) == [0.0, 1.0, 2.0, 3.0]
    ref = [{"onset_s": 0.0, "offset_s": 1.0, "pitch": 60, "kind": "normal"}]
    t2 = np.arange(100) * 0.01
    f_ok = np.full(100, 440 * 2 ** (-9 / 12))  # midi 60
    f_oct = f_ok * 2  # an octave up still matches (folded)
    f_bad = np.full(100, 440.0)  # midi 69
    allv = np.ones(100, bool)
    h = {"spleeter/pyin": frame_hits(ref, t2, f_bad, allv),
         "spleeter/praat": frame_hits(ref, t2, f_oct, allv * False),
         "spleeter/harvest": frame_hits(ref, t2, f_bad, allv),
         "spleeter/swiftf0": frame_hits(ref, t2, f_ok, np.arange(100) < 40),
         "htdemucs/pyin": frame_hits(ref, t2, f_bad, allv),
         "umxhq/pyin": frame_hits(ref, t2, f_bad, allv)}  # fmt: skip
    c = ceiling_counts(h)
    assert c["total"] == 100
    assert c["single"]["spleeter/praat"] == {"rel": 0, "raw": 100}, c
    assert c["single"]["spleeter/swiftf0"] == {"rel": 40, "raw": 100}, c
    assert c["union"]["spleeter_estimators_reliable"] == 40, c
    assert c["union"]["all_sources_any"] == 100, c
    a_rec = {"audio_sha256": "x", "audio": "A - T/a.mp3", "txt": "A - T/a.txt",
             "audio_duration_s": 100.0}  # fmt: skip
    b_rec = a_rec | {
        "audio_sha256": None,
        "audio": "A - T (v2)/b.mp3",
        "audio_duration_s": 101.0,
    }
    c_rec = a_rec | {
        "audio_sha256": "y",
        "audio": "Other/o.mp3",
        "audio_duration_s": 100.0,
    }
    assert len(duplicate_pairs([a_rec, b_rec, c_rec])) == 1  # same name and duration
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "pairs.json").write_text(
            json.dumps({"n_all_dev_single": 3, "rows": []})
        )
        assert pairs_report(Path(tmp))["status"].startswith("skipped"), (
            "VM-09 skip rule"
        )
    if a.venv:  # full variant chain on synthetic audio (needs the f0 environment)
        sr = iter2.fixtures.SAMPLE_RATE
        buf = [0.0] * int(2.1 * sr)
        for t0, t1, m in ((0.3, 0.9, 57), (1.1, 1.7, 64)):
            iter2.fixtures._add_note(
                buf,
                int(t0 * sr),
                int(t1 * sr),
                440 * 2 ** ((m - 69) / 12),
                (1, 2, 3),
                0.0,
            )
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "v.wav"
            iter2.fixtures._write_wav(wav, iter2.fixtures._pcm_bytes(buf))
            res = iter2.transcribe(wav, a.venv, Path(tmp), ("", "+med", "+onset"), None)
            sw = [{"syllable": "Hel", "line": 0}, {"syllable": "lo ", "line": 0}]
            v = variants_on(res["pyin"], wav, words_of(sw), [0.3, 0.6], "en")
            assert set(v) == set(VARIANTS)
            assert {n["pitch"] for n in v["+med+onset"]} == {57, 64}
            assert len(v["=rsyl"]) >= 2 and v["=rsyl"][0]["onset_s"] == 0.3, v["=rsyl"]
            assert v["+rsyl"] and v["+med+onset+rsyl"]
    print("selftest ok")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    for name, f in (
        ("selftest", cmd_selftest),
        ("run", cmd_run),
        ("pairs", cmd_pairs),
        ("report", cmd_report),
    ):
        p = sub.add_parser(name)
        p.set_defaults(f=f)
        if name != "selftest":
            p.add_argument("run")
        else:
            p.add_argument("--venv", type=Path, default=None)
        if name in ("run", "report"):
            p.add_argument("--limit", type=int, default=0, help="smoke test only")
    sub.choices["run"].add_argument("--venv", type=Path, required=True)
    sub.choices["run"].add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
