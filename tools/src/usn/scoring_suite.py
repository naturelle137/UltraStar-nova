# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Scoring conformance (golden vectors, DR-TV02) and the KPI-10 suite (WP-M1-38).

Golden cases live in tests/conformance/scoring/cases/<id>/{song.json, pitch-track.json,
expected-score.json}; `seed_cases` regenerates them (a test fails on drift). Pitch tracks are
rendered from DS-SYN truth (usn.fixtures.synth), so no audio is needed. Any implementation of
the CLI contract in tests/conformance/scoring/SPEC.md is checked by `run_scoring`.
"""

import json
import subprocess
from pathlib import Path

from usn import fixtures, scoring
from usn.conformance import approx_equal, expected_model
from usn.paths import REPO_ROOT

SCORING_DIR = REPO_ROOT / "tests" / "conformance" / "scoring"
CASES_DIR = SCORING_DIR / "cases"
CASES_V1_DIR = SCORING_DIR / "cases-v1"
CASES_CONTOUR_DIR = SCORING_DIR / "cases-contour"
CASES_DIRS = {"0": CASES_DIR, "1": CASES_V1_DIR}
CONTOUR_RULES = scoring.PRODUCT_RULES  # the contour mode exists under rules v1 (ADR-0034)
FRAME_S = 0.02
TIMEOUT_S = 30
KPI10_DETUNE = (0, 30, 60, 100)  # % of pitched notes sung 300 cents high
KPI10_SHIFT = (0, 1, 2, 4)  # beats late
KPI10_SILENCE_MAX = 100  # <= 1 % of max_total (metrics.md KPI-10)


def make_model(rows: list[list[tuple]], bpm: float = 120.0, gap_ms: int = 1000) -> dict:
    """Song model v0 from lines of (start_beat, beats, classic_pitch, kind) rows."""
    lines = [[fixtures.Note(s, d, p, k, "la") for s, d, p, k in line] for line in rows]
    song = fixtures.Song(bpm, gap_ms, [lines])
    return expected_model("scoring", fixtures.song_model(song))


CLASSIC_ROWS = [
    [(0, 4, 0, "normal"), (4, 4, 2, "golden"), (8, 4, 4, "normal")],
    [(16, 4, 5, "normal"), (20, 2, 7, "freestyle"), (22, 4, 4, "normal"), (26, 4, 2, "normal")],
    [(34, 6, -2, "golden"), (40, 4, 0, "normal")],
]
RAP_ROWS = [[(0, 4, 0, "normal"), (4, 4, 3, "rap"), (8, 4, 0, "rap-golden")]]


def render_track(
    truth: dict,
    frame_s: float = FRAME_S,
    confidence: float = 1.0,
    mute=lambda n: False,
    voice_unpitched: bool = False,
    off_pitch_freestyle: bool = False,
) -> dict:
    """Pitch track (usn.pitch-track/0) of a DS-SYN truth: at each frame the latest-starting sung
    note sounds. `mute(note)` silences a note; `voice_unpitched` also voices freestyle/rap notes
    at 261.626 Hz (C4) - rap is scored on voicing only, freestyle is not scored at all."""
    notes = truth["notes"]
    end = max(n["end_s"] for n in notes) + 0.3
    frames = []
    for i in range(int(end / frame_s) + 1):
        t = round(i * frame_s, 6)
        f0 = None
        for n in notes:
            if mute(n) or not n["start_s"] <= t < n["end_s"]:
                continue
            if n["sung"]:
                f0 = n["f0_hz"]
            elif voice_unpitched or (off_pitch_freestyle and n["kind"] == "freestyle"):
                f0 = 261.626
        frames.append([t, None if f0 is None else round(f0, 3), confidence if f0 else 0.0])
    return {"schema": scoring.PITCH_TRACK_SCHEMA, "frames": frames}


def syn_track(model: dict, family: str, level=None, **kw) -> dict:
    _, truth = fixtures.synth(model, family, level)
    return render_track(truth, **kw)


def _flagged_model() -> dict:
    """Auto-origin data: line 2 is a reduced segment, one note of line 3 has low confidence."""
    m = make_model(CLASSIC_ROWS)
    for line in m["voices"][0]["lines"]:
        for n in line["notes"]:
            n["confidence"] = 0.9
    m["voices"][0]["lines"][2]["notes"][1]["confidence"] = 0.3
    n0, n1 = m["voices"][0]["lines"][1]["notes"][0], m["voices"][0]["lines"][1]["notes"][-1]
    m["segments"] = [
        {
            "start_s": n0["start_s"],
            "end_s": n1["start_s"] + n1["duration_s"],
            "reduction": "no-lyrics",
        }
    ]
    m["provenance"] = {"origin": "auto", "stamp": "scoring-golden/0", "source": None}
    return m


def build_cases() -> dict[str, tuple[dict, dict]]:
    """id -> (song model, pitch track) of every golden vector."""
    classic, rap = make_model(CLASSIC_ROWS), make_model(RAP_ROWS)
    flagged = _flagged_model()
    cases: dict[str, tuple[dict, dict]] = {"perfect": (classic, syn_track(classic, "perfect"))}
    _, up = fixtures.synth(classic, "perfect", transpose=12)
    _, down = fixtures.synth(classic, "perfect", transpose=-12)
    cases["octave-up"] = (classic, render_track(up))
    cases["octave-down"] = (classic, render_track(down))
    cases["silence"] = (classic, syn_track(classic, "silence"))
    for lv in (30, 60, 100):
        cases[f"detune-{lv}"] = (classic, syn_track(classic, "detune", lv))
    for lv in (1, 2, 4):
        cases[f"shift-{lv}"] = (classic, syn_track(classic, "shift", lv))
    _, truth = fixtures.synth(classic, "perfect")
    cases["golden-missed"] = (classic, render_track(truth, mute=lambda n: n["kind"] == "golden"))
    cases["normal-missed"] = (classic, render_track(truth, mute=lambda n: n["kind"] == "normal"))
    cases["freestyle-sung-off-pitch"] = (classic, render_track(truth, off_pitch_freestyle=True))
    cases["low-confidence"] = (classic, render_track(truth, confidence=0.3))
    cases["confidence-at-threshold"] = (classic, render_track(truth, confidence=0.5))
    cases["coarse-frames"] = (classic, render_track(truth, frame_s=0.2))
    _, rtruth = fixtures.synth(rap, "perfect")
    cases["rap-voiced"] = (rap, render_track(rtruth, voice_unpitched=True))
    cases["rap-silent"] = (rap, render_track(rtruth))
    _, ftruth = fixtures.synth(flagged, "detune", 100)
    _, fperfect = fixtures.synth(flagged, "perfect")
    # line 2 sung 3 semitones high, rest perfect: excluded line must not matter
    mixed = json.loads(json.dumps(fperfect))
    for a, b in zip(mixed["notes"], ftruth["notes"], strict=True):
        if 4 <= a["index"] <= 7:
            a["f0_hz"] = b["f0_hz"]
    cases["flagged-segment"] = (flagged, render_track(mixed))
    free = make_model([[(0, 4, 0, "freestyle"), (4, 4, 0, "freestyle")]])
    cases["all-freestyle"] = (free, syn_track(free, "perfect"))
    return cases


def _delayed(track: dict, delay_s: float) -> dict:
    return {**track, "frames": [[round(t + delay_s, 6), f, c] for t, f, c in track["frames"]]}


def build_timing_cases() -> dict[str, tuple[dict, dict]]:
    """Extra vectors of rules v1 (ADR-0034): shifts in ms, which separate the tolerance from
    both a per-tick window (`clipped-60`) and one offset for the whole song (`jitter-40`)."""
    classic = make_model(CLASSIC_ROWS, bpm=300.0)  # 50 ms beats: v0 forgives only 25 ms
    _, truth = fixtures.synth(classic, "perfect")
    base = render_track(truth, frame_s=0.01)
    cases = {
        name: (classic, _delayed(base, ms / 1000))
        for name, ms in (("late-40", 40), ("early-40", -40), ("late-80", 80), ("late-100", 100))
    }
    notes = [{**n} for n in truth["notes"]]
    jitter = [{**n, "start_s": n["start_s"] + d, "end_s": n["end_s"] + d}
              for i, n in enumerate(notes) for d in [(0.04, -0.04)[i % 2]]]  # fmt: skip
    cases["jitter-40"] = (classic, render_track({**truth, "notes": jitter}, frame_s=0.01))
    clipped = [{**n, "start_s": n["start_s"] + 0.06, "end_s": n["end_s"] - 0.06} for n in notes]
    cases["clipped-60"] = (classic, render_track({**truth, "notes": clipped}, frame_s=0.01))
    return cases


def as_contour(track: dict) -> dict:
    """A DS-SYN track read as the reference contour of a prepared song (`usn.contour-ref/0`)."""
    return {**track, "schema": scoring.CONTOUR_SCHEMA}


def build_contour_cases() -> dict[str, tuple[dict, dict, dict]]:
    """id -> (song model, pitch track, reference contour) of the contour mode (`:auto`, ADR-0034).
    The reference is the DS-SYN perfect track of the song transposed by `ref_shift` semitones, so
    a case can tell the note pitch from the contour pitch."""
    classic, rap, flagged = make_model(CLASSIC_ROWS), make_model(RAP_ROWS), _flagged_model()
    fast = make_model(CLASSIC_ROWS, bpm=300.0)  # 50 ms beats, as the timing cases of rules v1

    def ref(model, shift=0, frame_s=0.01, **kw):
        _, truth = fixtures.synth(model, "perfect", transpose=shift)
        return as_contour(render_track(truth, frame_s=frame_s, **kw))

    def sung(model, family="perfect", level=None, frame_s=0.01, transpose=0, **kw):
        _, truth = fixtures.synth(model, family, level, transpose=transpose)
        return render_track(truth, frame_s=frame_s, **kw)

    cases = {"perfect": (classic, sung(classic), ref(classic))}
    for name, shift in (("octave-up", 12), ("octave-down", -12)):
        _, t = fixtures.synth(classic, "perfect", transpose=shift)
        cases[name] = (classic, render_track(t, frame_s=0.01), ref(classic))
    cases["silence"] = (classic, sung(classic, "silence"), ref(classic))
    for lv in (30, 60, 100):
        cases[f"detune-{lv}"] = (classic, sung(classic, "detune", lv), ref(classic))
    for lv in (1, 2, 4):
        cases[f"shift-{lv}"] = (classic, sung(classic, "shift", lv), ref(classic))
    base = sung(fast)
    for name, ms in (("late-40", 40), ("late-80", 80)):
        cases[name] = (fast, _delayed(base, ms / 1000), ref(fast))
    # the contour, not the note pitch, is the target
    cases["contour-followed"] = (classic, sung(classic, transpose=5), ref(classic, 5))
    cases["notes-sung-against-contour"] = (classic, sung(classic), ref(classic, 5))
    # reference unvoiced where the generator found nothing: those ticks leave the maximum
    gap = ref(classic, mute=lambda n: n["index"] in (3, 4, 5))
    cases["reference-gap"] = (classic, sung(classic), gap)
    cases["reference-gap-sung-wrong"] = (classic, sung(classic, "detune", 100), gap)
    cases["reference-unvoiced"] = (classic, sung(classic), ref(classic, confidence=0.3))
    # the reference of one note is unvoiced and the singer is silent there: no penalty
    _, silent = fixtures.synth(classic, "perfect")
    cases["reference-gap-silent"] = (
        classic,
        render_track(silent, frame_s=0.01, mute=lambda n: n["index"] in (3, 4, 5)),
        gap,
    )
    _, fperfect = fixtures.synth(flagged, "perfect")
    _, fdetune = fixtures.synth(flagged, "detune", 100)
    mixed = json.loads(json.dumps(fperfect))
    for a, b in zip(mixed["notes"], fdetune["notes"], strict=True):
        if 4 <= a["index"] <= 7:
            a["f0_hz"] = b["f0_hz"]
    cases["flagged-segment"] = (flagged, render_track(mixed, frame_s=0.01), ref(flagged))
    _, rtruth = fixtures.synth(rap, "perfect")
    cases["rap-voiced"] = (rap, render_track(rtruth, frame_s=0.01, voice_unpitched=True), ref(rap))
    return cases


def seed_contour_cases(out: Path = CASES_CONTOUR_DIR) -> list[str]:
    ids = []
    for cid, (model, track, contour) in build_contour_cases().items():
        d = out / cid
        d.mkdir(parents=True, exist_ok=True)
        (d / "song.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
        for name, doc in (("pitch-track.json", track), ("contour.json", contour)):
            (d / name).write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")
        result = scoring.score(
            model,
            scoring.load_track(track),
            rules=CONTOUR_RULES,
            contour=scoring.load_track(contour, scoring.CONTOUR_SCHEMA),
        )
        (d / "expected-score.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        ids.append(cid)
    return ids


def seed_cases(out: Path = CASES_DIR, rules: str = scoring.RULE_VERSION) -> list[str]:
    ids = []
    cases = build_cases()
    if rules != scoring.RULE_VERSION:
        cases |= build_timing_cases()
    for cid, (model, track) in cases.items():
        d = out / cid
        d.mkdir(parents=True, exist_ok=True)
        tr = json.dumps(track, separators=(",", ":")) + "\n"
        (d / "song.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
        (d / "pitch-track.json").write_text(tr, encoding="utf-8")
        result = scoring.score(model, scoring.load_track(track), rules=rules)
        (d / "expected-score.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        ids.append(cid)
    return ids


def _check_case(impl: list[str], case: Path) -> list[str]:
    contour = case / "contour.json"
    mode = ["--mode", "contour", "--contour", str(contour)] if contour.exists() else []
    try:
        p = subprocess.run(
            [
                *impl,
                "batch",
                "--song",
                str(case / "song.json"),
                "--perf",
                str(case / "pitch-track.json"),
                *mode,
            ],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"implementation did not run: {e}"]
    if p.returncode != 0:
        return [f"exit code {p.returncode}: {p.stderr[:200]}"]
    try:
        got = json.loads(p.stdout)
    except ValueError as e:
        return [f"stdout is not JSON: {e!r}"]
    want = json.loads((case / "expected-score.json").read_text(encoding="utf-8"))
    if not approx_equal(got, want):
        diff = sorted(k for k in want if got.get(k) != want[k] and k not in ("lines", "notes"))
        return [f"output differs from expected-score.json (keys: {diff or 'lines/notes'})"]
    return []


def run_scoring(impl: list[str], cases_dir: Path = CASES_DIR) -> dict:
    cases = sorted(d for d in cases_dir.iterdir() if d.is_dir())
    failures = {c.name: probs for c in cases if (probs := _check_case(impl, c))}
    return {"ok": not failures and bool(cases), "cases": len(cases), "failures": failures}


# --- KPI-10 (graded-error monotonicity, metrics.md) ---------------------------------------


def kpi10_songs(n: int = 10, seed: int = fixtures.DEFAULT_SEED) -> dict[str, dict]:
    """>= 10 synthetic classic songs with golden and freestyle notes (DS-FIX generator)."""
    out = {}
    for i in range(n):
        rng = fixtures._rng(seed, f"kpi10-{i}")
        bpm = rng.choice([120.0, 150.0, 240.0])  # beat_s exact to 1 us
        song = fixtures.make_song(rng, kinds=("normal", "golden", "freestyle"), bpm=bpm)
        out[f"song-{i}"] = expected_model("kpi10", fixtures.song_model(song))
    return out


def run_kpi10(
    songs: dict[str, dict] | None = None,
    score_fn=None,
    rules: str = scoring.RULE_VERSION,
    mode: str = "notes",
) -> dict:
    """Per song and family: totals at graded levels. Detune and shift totals must strictly
    decrease with level; silence must score <= 1 % of max. `score_fn(model, track) -> result`
    defaults to the reference; the report carries the rule version. `mode="contour"`: the
    reference contour of a song is the perfect performance of its own notes (`:auto`)."""

    def reference(m, t):
        c = None
        if mode == "contour":
            perfect = as_contour(syn_track(m, "perfect"))
            c = scoring.load_track(perfect, scoring.CONTOUR_SCHEMA)
        return scoring.score(m, scoring.load_track(t), rules=rules, contour=c)

    score_fn = score_fn or reference
    results, ok = {}, True
    for sid, model in (songs or kpi10_songs()).items():
        fam = {}
        for family, levels in (("detune", KPI10_DETUNE), ("shift", KPI10_SHIFT)):
            totals = [score_fn(model, syn_track(model, family, lv))["total"] for lv in levels]
            mono = all(a > b for a, b in zip(totals, totals[1:], strict=False))
            fam[family] = {"levels": list(levels), "totals": totals, "monotone": mono}
        sil = score_fn(model, syn_track(model, "silence"))["total"]
        fam["silence"] = {"total": sil, "ok": sil <= KPI10_SILENCE_MAX}
        ok &= fam["detune"]["monotone"] and fam["shift"]["monotone"] and fam["silence"]["ok"]
        results[sid] = fam
    return {
        "kpi": "KPI-10",
        "rules": {"id": scoring.RULESETS[rules][0], "version": rules},
        **({"mode": mode} if mode != "notes" else {}),
        "ok": ok,
        "songs": len(results),
        "results": results,
    }
