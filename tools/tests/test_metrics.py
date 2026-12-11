# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.metrics: known-answer tests (hand-computed) for SP-K1 (a), SP-K2, SP-K3, SP-K4."""

import json
import math
import random
import re
import statistics

import pytest

from usn import codec, fixtures, gt, metrics
from usn.songmodel import REPO_ROOT


def note(on, off, pitch=60, kind="normal", voice=0, line=0):
    return {
        "onset_s": on,
        "offset_s": off,
        "pitch": pitch,
        "kind": kind,
        "voice": voice,
        "line": line,
    }


# ---------------------------------------------------------------- stamps, hooks, determinism
def test_kpi_versions_match_metrics_md():
    text = (REPO_ROOT / "docs" / "strategy" / "metrics.md").read_text(encoding="utf-8")
    assert re.search(r"^version: (\S+)$", text, re.M).group(1) == metrics.METRICS_MD_VERSION
    blocks = dict(re.findall(r"^id: ((?:SP|TL)-K\d+)\nversion: (\d+)$", text, re.M))
    for kpi, version in metrics.KPI_VERSIONS.items():
        assert int(blocks[kpi]) == version


def test_stamps_on_every_result():
    ref = [note(0, 1)]
    versions = {"SP-K1": 3, "SP-K2": 3, "SP-K3": 3, "SP-K4": 3}
    for res, kpi in (
        (metrics.sp_k2([{"id": "a", "ref": ref, "gen": ref}]), "SP-K2"),
        (metrics.sp_k3([{"id": "a", "ref": ref, "gen": ref}]), "SP-K3"),
        (metrics.sp_k4([{"id": "a", "language": "de", "ref": ref, "aligned": ref}]), "SP-K4"),
        (metrics.sp_k5([]), "SP-K5"),
        (metrics.sp_k7([]), "SP-K7"),
        (metrics.sp_k1_vli(ref, [0.0] * 800, [0.0] * 800, 8000), "SP-K1"),
    ):
        s = res["stamp"]
        assert (s["kpi"], s["kpi_version"], s["metrics_md"]) == (kpi, versions.get(kpi, 1), "0.15")


def test_k567_stamps():
    assert metrics.sp_k5([])["stamp"]["kpi"] == "SP-K5"
    assert metrics.sp_k6_s([1.0])["stamp"]["kpi"] == "SP-K6"
    assert metrics.sp_k6_r([1.0], [1.0])["stamp"]["kpi"] == "SP-K6"
    assert metrics.sp_k7([])["stamp"]["kpi_version"] == 1


# ---------------------------------------------------------------- SP-K5 / K6 / K7
def test_k5_normalisation_and_known_answer():
    assert metrics.normalise_text("  Hel-lo,  WORLD!  ~ 42 ") == "hello world 42"
    r = metrics.sp_k5_song("a b c d", "a x c")  # 1 sub + 1 del of 4 words
    assert r["wer"] == 0.5
    r = metrics.sp_k5_song("abc", "abd")  # 1 of 3 chars
    assert r["cer"] == pytest.approx(1 / 3)
    assert metrics.sp_k5_song("Hel-lo", "hello")["wer"] == 0.0


def test_k5_empty_reference_undefined_and_per_language():
    r = metrics.sp_k5_song("...", "words")
    assert r["wer"] is None and r["cer"] is None
    res = metrics.sp_k5(
        [
            {"id": "a", "language": "de", "ref": "a b", "hyp": "a b"},
            {"id": "b", "language": "de", "ref": "a b", "hyp": "x y"},
            {"id": "c", "language": "en", "ref": "", "hyp": "x"},
        ]
    )
    assert res["per_language"]["de"]["wer"]["mean"] == 0.5
    assert res["per_language"]["en"]["wer"]["n"] == 0
    assert res["per_language"]["en"]["wer"]["mean"] is None
    assert res["judged"] is False


def test_k6s_median_p10():
    r = metrics.sp_k6_s([0.5, 0.9, 1.0, 0.8, 0.95, 0.7, 0.85, 0.99, 0.6, 1.0])
    assert r["median"] == pytest.approx(0.875)
    assert r["p10"] == 0.5  # nearest rank ceil(0.1 * 10) = 1st value
    assert metrics.sp_k6_s([])["median"] is None


def test_spearman_ties_and_undefined():
    assert metrics.spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)
    assert metrics.spearman([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    # x ranks 1, 2.5, 2.5, 4; y ranks 1, 2, 3, 4: hand value 0.9486832981
    assert metrics.spearman([1, 2, 2, 3], [1, 2, 3, 4]) == pytest.approx(0.9486832981)
    assert metrics.spearman([1, 1, 1], [1, 2, 3]) is None
    assert metrics.spearman([1], [1]) is None


def test_k6r_known_answer_and_no_judgement_without_anchor():
    auto = [80.0, 70.0, 90.0, 60.0]
    classic = [82.0, 68.0, 91.0, 63.0]  # delta -2, 2, -1, -3
    r = metrics.sp_k6_r(auto, classic)
    assert r["bias"] == pytest.approx(-1.0)
    assert r["sd"] == pytest.approx(math.sqrt(14 / 3))
    assert r["rho"] == pytest.approx(1.0)
    assert r["f_holds"] is None and r["q_holds"] is None
    r = metrics.sp_k6_r(auto, classic, sigma_take=2.5)  # SD 2.16 <= 5, |bias| 1 <= 2.5
    assert r["f_holds"] is True and r["q_holds"] is None  # rho_take missing: no Q
    assert metrics.sp_k6_r(auto, classic, sigma_take=0.5)["f_holds"] is False
    q = metrics.sp_k6_r(auto, classic, sigma_take=100.0, rho_take=-1.0)
    assert q["q_holds"] is True


def test_k6r_degenerate_never_judged():
    r = metrics.sp_k6_r([], [], sigma_take=1.0, rho_take=0.5)
    assert r["bias"] is None and r["sd"] is None and r["rho"] is None
    assert r["f_holds"] is None and r["q_holds"] is None
    one = metrics.sp_k6_r([5.0], [4.0], sigma_take=1.0, rho_take=0.5)
    assert one["bias"] == 1.0 and one["sd"] is None and one["f_holds"] is None
    with pytest.raises(ValueError):
        metrics.sp_k6_r([1.0], [])


def _k7(verdicts):
    return [{"id": str(i), "verdict": v, "ap": ap} for i, (v, ap) in enumerate(verdicts)]


def test_k7_known_answer():
    songs = _k7(
        [("playable", True)] * 6
        + [("playable-reduced", False)] * 2
        + [("fallback", True)] * 1
        + [("failed", False)] * 1
    )
    r = metrics.sp_k7(songs)
    assert r["n"] == 10
    assert r["verdict_shares"]["playable"]["value"] == 0.6
    assert r["fr"]["k"] == 2 and r["fr"]["n"] == 8 and r["fr"]["value"] == 0.25
    assert r["mr"]["k"] == 1 and r["mr"]["n"] == 7 and r["mr"]["value"] == pytest.approx(1 / 7)
    assert r["b"]["value"] == 0.3
    assert r["fr"]["ci95"] == metrics.wilson(2, 8)
    assert r["f_holds"] is False  # upper FR bound > B
    assert r["q_judged"] is False


def test_k7_f_holds_and_zero_denominators():
    r = metrics.sp_k7(_k7([("playable", True)] * 40 + [("failed", False)] * 40))
    assert r["fr"]["value"] == 0.0 and r["b"]["value"] == 0.5
    assert r["f_holds"] is True  # Wilson upper bound of 0/40 is ~0.088 < 0.5
    none_ready = metrics.sp_k7(_k7([("failed", True), ("fallback", False)]))
    assert none_ready["fr"]["value"] is None and none_ready["f_holds"] is None
    no_ap = metrics.sp_k7(_k7([("playable", False)]))
    assert no_ap["mr"]["value"] is None and no_ap["fr"]["value"] == 1.0
    empty = metrics.sp_k7([])
    assert empty["b"]["value"] is None and empty["f_holds"] is None
    with pytest.raises(ValueError):
        metrics.sp_k7(_k7([("maybe", True)]))


def test_rerun_deterministic():
    ref = [note(i, i + 0.5, 60 + i) for i in range(6)]
    gen = [note(i + 0.01 * i, i + 0.5, 61 + i) for i in range(6)]
    songs = [{"id": f"s{k}", "ref": ref[k:], "gen": gen[k:]} for k in range(4)]
    a = json.dumps(metrics.sp_k2(songs) | {"k3": metrics.sp_k3(songs)}, sort_keys=True)
    b = json.dumps(metrics.sp_k2(songs) | {"k3": metrics.sp_k3(songs)}, sort_keys=True)
    assert a == b


def test_wilson_known_answers():
    z2 = 1.959963984540054**2
    assert metrics.wilson(0, 10) == pytest.approx((0.0, z2 / (10 + z2)))
    assert metrics.wilson(10, 10) == pytest.approx((10 / (10 + z2), 1.0))
    assert metrics.wilson(0, 0) is None


def test_macro_and_bootstrap():
    m = metrics.macro([0.5, 1.0, None])
    assert (m["n"], m["n_undefined"], m["mean"]) == (2, 1, 0.75)
    assert 0.5 <= m["ci95"][0] <= m["ci95"][1] <= 1.0
    assert metrics.macro([None])["mean"] is None and metrics.macro([])["ci95"] is None
    assert metrics.macro([0.3])["ci95"] == (0.3, 0.3)


# ---------------------------------------------------------------- SP-K2
def test_k2_known_answers_with_edge_and_octave():
    ref = [
        note(0, 1, 60),  # gen 61: +1 semitone = tolerance edge, match, not exact
        note(1, 2, 62),  # gen 74: octave error (folded 0): match + octave error
        note(2, 3, 50, kind="freestyle"),  # no pitch truth, ignored
        note(3, 4, 65),  # gen 65 for half, 68 for half: 0.5 matched, 0.5 exact
    ]
    gen = [note(0, 1, 61), note(1, 2, 74), note(3, 3.5, 65), note(3.5, 4, 68)]
    r = metrics.sp_k2_song(ref, gen)
    assert r["voiced_s"] == 3
    assert r["match"] == pytest.approx(2.5 / 3)
    assert r["exact"] == pytest.approx(0.5 / 3)
    assert r["octave_error"] == pytest.approx(1 / 3)
    assert r["transposition_semitones"] == 0  # median of +1, 0, 0


def test_k2_just_outside_tolerance():
    r = metrics.sp_k2_song([note(0, 1, 60)], [note(0, 1, 61.01)])
    assert r["match"] == 0 and r["exact"] == 0 and r["octave_error"] == 0
    assert metrics.sp_k2_song([note(0, 1, 60)], [note(0, 1, 59)])["match"] == 1  # -1 edge
    assert metrics.sp_k2_song([note(0, 1, 60)], [note(0, 1, 72.5)])["match"] == 1  # octave+0.5
    assert metrics.sp_k2_song([note(0, 1, 60)], [note(0, 1, 49)])["octave_error"] == 1  # -11 → +1


def test_k2_octave_error_not_counted_as_exact():
    r = metrics.sp_k2_song([note(0, 1, 60)], [note(0, 1, 48)])
    assert (r["match"], r["exact"], r["octave_error"]) == (1, 0, 1)
    assert r["transposition_semitones"] == 0


def test_k2_unvoiced_and_empty():
    only_free = [note(0, 1, 0, kind="freestyle"), note(1, 2, 0, kind="rap")]
    r = metrics.sp_k2_song(only_free, [note(0, 2, 60)])
    assert r["voiced_s"] == 0 and r["match"] is None and r["exact"] is None
    r = metrics.sp_k2_song([note(0, 1, 60)], [])
    assert r["match"] == 0 and r["transposition_semitones"] is None
    assert metrics.sp_k2_song([], [])["match"] is None
    agg = metrics.sp_k2(
        [
            {"id": "u", "ref": only_free, "gen": []},
            {"id": "a", "ref": [note(0, 1, 60)], "gen": [note(0, 1, 60)]},
        ]
    )
    assert agg["macro"]["match"]["n"] == 1 and agg["macro"]["match"]["n_undefined"] == 1


def test_k2_best_global_offset_diagnostic():
    ref = [note(0, 1, 60), note(1, 2, 62)]
    gen = [note(0.2, 1.2, 60), note(1.2, 2.2, 62)]
    r = metrics.sp_k2_song(ref, gen)
    assert r["match"] == pytest.approx(0.8)  # 0.8 s of each... 1.6 of 2.0
    assert r["offset_s"] == pytest.approx(0.2)
    assert r["match_after_offset"] == pytest.approx(1.0)


def test_k2_macro_over_songs_not_notes():
    long = [note(0, 10, 60)]
    short = [note(0, 1, 60)]
    songs = [
        {"id": "long", "ref": long, "gen": long},
        {"id": "short", "ref": short, "gen": [note(0, 1, 70)]},
    ]
    assert metrics.sp_k2(songs)["macro"]["match"]["mean"] == 0.5  # not 10/11


# ---------------------------------------------------------------- SP-K3
def test_k3_known_answers():
    ref = [note(0, 0.5), note(1, 1.5), note(2, 2.5), note(3, 3.5)]
    gen = [note(0.03, 0.53), note(1.05, 1.55), note(2.2, 2.7), note(4, 4.5)]
    r = metrics.sp_k3_song(ref, gen)
    assert r["n_matched"] == 3
    assert r["median_abs_onset_ms"] == pytest.approx(50)  # 30, 50, 200
    assert r["gap_error_ms"] == pytest.approx(50)
    assert r["onset_f"] == pytest.approx(0.5)  # 30 and 50 ms (edge) hit, 200 ms not
    assert (r["onset_precision"], r["onset_recall"]) == (0.5, 0.5)
    assert r["tempo_ratio_error"] is None


def test_k3_onset_tolerance_edge_and_just_outside():
    ref = [note(1, 2)]
    assert metrics.sp_k3_song(ref, [note(1.05, 2)])["onset_f"] == 1
    assert metrics.sp_k3_song(ref, [note(1.0501, 2)])["onset_f"] == 0
    assert metrics.sp_k3_song(ref, [note(0.95, 2)])["onset_f"] == 1  # early edge


def test_k3_gap_error_signed_and_tempo():
    ref = [note(0, 1), note(2, 3)]
    r = metrics.sp_k3_song(ref, [note(-0.1, 0.9), note(1.9, 2.9)], bpm_ref=120, bpm_gen=126)
    assert r["gap_error_ms"] == pytest.approx(-100) and r["abs_gap_error_ms"] == pytest.approx(100)
    assert r["tempo_ratio_error"] == pytest.approx(0.05)


def test_k3_empty():
    ref = [note(0, 1)]
    r = metrics.sp_k3_song(ref, [])
    assert r["n_matched"] == 0 and r["median_abs_onset_ms"] is None and r["onset_f"] == 0
    assert r["onset_precision"] is None and r["onset_recall"] == 0
    assert metrics.sp_k3_song([], [])["onset_f"] is None


def test_k3_median_over_songs():
    exact = [note(0, 1), note(2, 3)]
    songs = [
        {"id": "ok", "ref": exact, "gen": [note(0.02, 1.02), note(2.02, 3.02)]},  # 20/20
        {"id": "late", "ref": exact, "gen": [note(0.2, 1.2), note(2.2, 3.2)]},  # 200/200
        {"id": "none", "ref": exact, "gen": []},
    ]
    res = metrics.sp_k3(songs)
    for key in ("median_abs_onset_ms", "abs_gap_error_ms"):
        m = res["median_over_songs"][key]
        assert m["songs"] == 3 and m["value"] == pytest.approx(200)  # "none" ranks last
    assert res["macro"]["median_abs_onset_ms"]["n"] == 2
    two_of_three_fail = [songs[0], songs[2], songs[2] | {"id": "none2"}]
    failed = metrics.sp_k3(two_of_three_fail)["median_over_songs"]["abs_gap_error_ms"]
    assert failed["value"] is None
    json.dumps(res, allow_nan=False)


def _irregular(count: int = 60) -> list[dict]:
    """Legato and detached notes at seeded irregular spacing of 120..400 ms."""
    rng, t, notes = random.Random(425), 5.0, []
    for i in range(count):
        step = rng.uniform(0.12, 0.4)
        notes.append(note(t, t + step * rng.choice((0.6, 1.0)), pitch=60 + i % 5))
        t += step
    return notes


@pytest.mark.parametrize("sign", [1, -1], ids=["late", "early"])
def test_k3_global_offset_curve_is_not_folded_back(sign):
    """#425: overlap matching on raw times paired a shifted note with its neighbour."""
    ref = _irregular()
    for ms in (0, 5, 50, 100, 150, 200, 300, 500, 1000, 5000, 60000):
        dt = sign * ms / 1000
        gen = [note(n["onset_s"] + dt, n["offset_s"] + dt, n["pitch"]) for n in ref]
        r = metrics.sp_k3_song(ref, gen)
        assert r["n_matched"] == len(ref)
        assert r["gap_error_ms"] == pytest.approx(sign * ms, abs=1e-6)
        assert r["median_abs_onset_ms"] == pytest.approx(ms, abs=1e-6)
        k2 = metrics.sp_k2_song(ref, gen)
        assert k2["offset_s"] == pytest.approx(sign * ms / 1000)
        assert k2["match_after_offset"] == pytest.approx(1.0)
        assert k2["transposition_semitones"] == 0


def test_k3_offset_beyond_spacing_of_a_periodic_melody():
    ref = [note(i * 0.2, i * 0.2 + 0.2) for i in range(20)]
    r = metrics.sp_k3_song(ref, [note(n["onset_s"] + 0.4, n["offset_s"] + 0.4) for n in ref])
    assert r["gap_error_ms"] == pytest.approx(400)


def test_global_offset_estimate_under_jitter_missing_notes_and_ties():
    ref, rng = _irregular(), random.Random(7)
    gen = []
    for n in ref[::2]:  # half the notes missing, +-30 ms jitter around +700 ms
        dt = 0.7 + rng.uniform(-0.03, 0.03)
        gen.append(note(n["onset_s"] + dt, n["offset_s"] + dt))
    assert metrics.global_offset_s(ref, gen) == pytest.approx(0.7, abs=0.03)
    assert metrics.match_aligned(ref, gen) == [(2 * j, j) for j in range(len(gen))]
    assert metrics.global_offset_s(ref, []) == 0 and metrics.global_offset_s([], gen) == 0
    # two equally supported offsets: the smaller magnitude wins, then the earlier one
    assert metrics.global_offset_s([note(10, 11)], [note(9, 10), note(12, 13)]) == -1
    assert metrics.global_offset_s([note(10, 11)], [note(11, 12), note(9, 10)]) == -1


# ---------------------------------------------------------------- SP-K4
REF4 = [note(0, 1, line=0), note(1, 2, line=0), note(2, 3, line=0)] + [
    note(3 + i, 4 + i, line=1) for i in range(3)
]


def test_k4_known_answers_with_edges():
    aligned = [
        note(0.3, 1),  # syllable edge 0.3: hit
        note(1.31, 2),  # 0.31: miss
        note(2.0, 3),  # exact: hit
        note(3.5, 4),  # line edge 0.5: line hit, syllable miss
        note(4.0, 5),  # hit
        None,  # not placed: miss
    ]
    r = metrics.sp_k4_song(REF4, aligned)
    assert (r["n_syllables"], r["n_lines"]) == (6, 2)
    assert r["syllable_share"] == pytest.approx(3 / 6)
    assert r["line_share"] == 1.0
    late = [n | {"onset_s": n["onset_s"] + 0.51} for n in REF4]
    r = metrics.sp_k4_song(REF4, late)
    assert r["syllable_share"] == 0 and r["line_share"] == 0  # 0.51 > both tolerances
    assert (
        metrics.sp_k4_song(REF4, [n | {"onset_s": n["onset_s"] + 0.4} for n in REF4])["line_share"]
        == 1
    )  # 0.4 <= 0.5 but > 0.3 for syllables


def test_k4_voice_lines_counted_separately():
    ref = [note(0, 1, voice=0, line=0), note(0, 1, voice=1, line=0), note(2, 3, voice=0, line=1)]
    assert metrics.sp_k4_song(ref, ref)["n_lines"] == 3


def test_k4_empty_and_length_mismatch():
    r = metrics.sp_k4_song([], [])
    assert r["syllable_share"] is None and r["line_share"] is None
    with pytest.raises(ValueError):
        metrics.sp_k4_song(REF4, REF4[:-1])


def test_k4_per_language_aggregation():
    perfect = [n | {"onset_s": n["onset_s"]} for n in REF4]
    miss = [n | {"onset_s": n["onset_s"] + 5} for n in REF4]
    songs = [{"id": f"de{i}", "language": "de", "ref": REF4, "aligned": perfect} for i in range(10)]
    songs += [{"id": f"en{i}", "language": "en", "ref": REF4, "aligned": perfect} for i in range(9)]
    songs += [{"id": "en9", "language": "en", "ref": REF4, "aligned": miss}]
    songs += [{"id": "fr0", "language": "fr", "ref": REF4, "aligned": miss}]
    pl = metrics.sp_k4(songs)["per_language"]
    assert list(pl) == ["de", "en", "fr"]
    assert pl["de"]["judged"] and pl["de"]["syllable_share"]["mean"] == 1
    assert pl["en"]["judged"] and pl["en"]["syllable_share"]["mean"] == pytest.approx(0.9)
    assert not pl["fr"]["judged"] and pl["fr"]["songs"] == 1 and pl["fr"]["line_share"]["mean"] == 0
    songs9 = [s for s in songs if s["language"] != "en"] + [
        s for s in songs if s["language"] == "en"
    ][:9]
    assert not metrics.sp_k4(songs9)["per_language"]["en"]["judged"]  # 9 < 10


# ---------------------------------------------------------------- SP-K1 (a) VLI
RATE = 8000


def _tone(f, amp, n=RATE):
    return [amp * math.sin(2 * math.pi * f * i / RATE) for i in range(n)]


def _mix(vocal_gain):
    """Mix = vocal (440 Hz + 2nd harmonic) + accompaniment (300 Hz); candidate accompaniment =
    the 300 Hz part plus vocal_gain of the vocal (residual)."""
    v = [a + b for a, b in zip(_tone(440, 0.4), _tone(880, 0.2), strict=True)]
    acc = _tone(300, 0.3)
    mix = [x + y for x, y in zip(v, acc, strict=True)]
    cand = [x + vocal_gain * y for x, y in zip(acc, v, strict=True)]
    return mix, cand


def test_vli_known_answers():
    ref = [note(0.1, 0.9, 69)]
    mix, cand = _mix(1.0)
    assert metrics.sp_k1_vli(ref, mix, cand, RATE)["vli_db"] == pytest.approx(0.0, abs=1e-9)
    mix, cand = _mix(0.1)  # residual -20 dB amplitude-squared
    r = metrics.sp_k1_vli(ref, mix, cand, RATE)
    assert r["vli_db"] == pytest.approx(-20.0, abs=0.2)
    assert r["frames"] == 16  # centres 0.10, 0.15, ..., 0.85 (0.90 is the exclusive offset)


def test_vli_monotone_in_residual_level():
    ref = [note(0.1, 0.9, 69)]
    vli = []
    for g in (0.0, 0.003, 0.03, 0.1, 0.3, 1.0):
        mix, cand = _mix(g)
        vli.append(metrics.sp_k1_vli(ref, mix, cand, RATE)["vli_db"])
    assert all(a < b for a, b in zip(vli, vli[1:], strict=False)), vli
    assert vli[0] < -50  # clean accompaniment: only window leakage remains


def test_vli_exposes_per_frame_differences():
    """Mix = vocal throughout; the candidate keeps it in the first half and halves it after."""
    mix = _tone(440, 0.4)
    cand = mix[: RATE // 2] + [0.5 * x for x in mix[RATE // 2 :]]
    r = metrics.sp_k1_vli([note(0.1, 0.9, 69)], mix, cand, RATE)
    assert len(r["diffs_db"]) == r["frames"] == 16
    assert r["vli_db"] == statistics.median(r["diffs_db"])
    assert r["diffs_db"][:7] == pytest.approx([0.0] * 7, abs=1e-9)  # frame order is time order
    assert r["diffs_db"][-7:] == pytest.approx([20 * math.log10(0.5)] * 7, abs=0.01)
    assert metrics.sp_k1_vli([], mix, cand, RATE)["diffs_db"] == []


def test_vli_undefined_without_frames():
    mix, cand = _mix(0.5)
    assert metrics.sp_k1_vli([], mix, cand, RATE)["vli_db"] is None
    assert metrics.sp_k1_vli([note(0, 1, 0, kind="freestyle")], mix, cand, RATE)["frames"] == 0
    assert metrics.sp_k1_vli([note(5, 6, 69)], mix, cand, RATE)["vli_db"] is None  # past the audio


def test_vli_silent_signals_finite():
    r = metrics.sp_k1_vli([note(0.1, 0.5, 69)], [0.0] * RATE, [0.0] * RATE, RATE)
    assert r["vli_db"] == 0.0


def test_vli_files_roundtrip(tmp_path):
    from usn import audio

    mix, cand = _mix(0.1)
    audio.write_wav(tmp_path / "mix.wav", [mix], RATE)
    audio.write_wav(tmp_path / "acc.wav", [cand], RATE)
    ref = [note(0.1, 0.9, 69)]
    r = metrics.sp_k1_vli_files(ref, tmp_path / "mix.wav", tmp_path / "acc.wav")
    assert r["vli_db"] == pytest.approx(-20.0, abs=0.3)  # 16-bit quantisation
    audio.write_wav(tmp_path / "x.wav", [cand], 16000)
    with pytest.raises(ValueError):
        metrics.sp_k1_vli_files(ref, tmp_path / "mix.wav", tmp_path / "x.wav")


# ---------------------------------------------------------------- DS-SYN families via gt.derive
def test_ds_syn_perfect_and_detune_pitch_known_answers():
    song = fixtures.make_song(fixtures._rng(1, "m-k2"))
    res = codec.parse(fixtures._encode(fixtures.render_txt(song, "m-k2"), "utf-8"))
    assert res.model is not None
    ann = gt.derive(res.model)
    ref = ann["notes"]
    assert metrics.sp_k2_song(ref, ref)["match"] == 1
    assert metrics.sp_k3_song(ref, ref)["median_abs_onset_ms"] == 0
    assert metrics.sp_k4_song(ref, ref)["syllable_share"] == 1
    detuned = [n | {"pitch": n["pitch"] + 3} for n in ref]  # DS-SYN detune: +3 semitones
    r = metrics.sp_k2_song(ref, detuned)
    assert r["match"] == 0 and r["transposition_semitones"] == 3
    up_octave = [n | {"pitch": n["pitch"] + 12} for n in ref]
    r = metrics.sp_k2_song(ref, up_octave)
    assert r["match"] == 1 and r["exact"] == 0 and r["octave_error"] == 1


# ---------------------------------------------------------------- TL-K4.S / TL-K3.S (WP-M1-42)
HOP = 0.01


def truth_tone(f0=440.0, n=100, unvoiced_from=None):
    fr = [
        {"t_s": k * HOP, "f0_hz": None if unvoiced_from is not None and k >= unvoiced_from else f0}
        for k in range(n)
    ]
    return {"frames": fr, "onsets_s": [0.0]}


def det(truth, f0=None, scale=1.0, voiced=lambda k: True, onsets=(0.0,), dt=0.0):
    out = []
    for k, t in enumerate(truth["frames"]):
        ref = t["f0_hz"]
        v = voiced(k)
        out.append(
            {
                "t_s": t["t_s"] + dt,
                "f0_hz": (f0 if f0 else (ref or 440.0)) * scale if v else None,
                "onset": any(abs(t["t_s"] - o) < HOP / 2 for o in onsets),
            }
        )
    return out


def test_sounding_reference_drops_silent_frames():
    rate = 8000
    tone = [0.1 * math.sin(2 * math.pi * 200 * i / rate) for i in range(rate // 2)]
    quiet = [0.0005] * (rate // 2)  # -66 dBFS: the noise floor of a take
    ref = {"frames": [{"t_s": t / 10, "f0_hz": 200.0} for t in range(1, 15)], "onsets_s": [0.0]}
    got = metrics.sounding_reference(ref, tone + quiet, rate)
    # 0.5 s is the edge (half the window sounds); later and past the end of the take is silent
    assert [f["t_s"] for f in got["frames"]] == [0.1, 0.2, 0.3, 0.4, 0.5]
    assert got["onsets_s"] == [0.0] and len(ref["frames"]) == 14


def test_tlk4s_perfect_and_stamp():
    tr = truth_tone()
    res = metrics.tl_k4s([{"id": "a", "group": "synthetic", "truth": tr, "frames": det(tr)}])
    s = res["stamp"]
    assert (s["kpi"], s["kpi_version"], s["metrics_md"]) == ("TL-K4", 2, "0.15")
    g = res["per_group"]["synthetic"]
    assert g["rpa"]["mean"] == 1.0 and g["voicing_recall"]["mean"] == 1.0
    assert g["voicing_false_alarm"]["n"] == 0  # no unvoiced truth: undefined, not 0


def test_tlk4s_octave_errors_are_errors_but_folded_ok():
    tr = truth_tone()
    p = metrics.tl_k4s_perf(tr, det(tr, scale=2.0, voiced=lambda k: True))
    assert (p["rpa"], p["rpa_folded"], p["octave_error"]) == (0.0, 1.0, 1.0)
    half = metrics.tl_k4s_perf(tr, det(tr, scale=0.5))
    assert (half["rpa"], half["rpa_folded"]) == (0.0, 1.0)


def test_tlk4s_cent_tolerance_edge():
    tr = truth_tone()
    inside = metrics.tl_k4s_perf(tr, det(tr, scale=2 ** (50 / 1200)))
    outside = metrics.tl_k4s_perf(tr, det(tr, scale=2 ** (51 / 1200)))
    assert inside["rpa"] == 1.0 and outside["rpa"] == 0.0
    assert outside["octave_error"] == 0.0  # 51 cents is not an octave error
    assert metrics.tl_k4s_perf(tr, det(tr, scale=2 ** (-51 / 1200)))["rpa"] == 0.0


def test_tlk4s_unvoiced_frames():
    tr = truth_tone(n=100, unvoiced_from=80)
    # detector: voiced in first 60 frames, voiced again in 80..89 (false alarms), else unvoiced
    p = metrics.tl_k4s_perf(tr, det(tr, voiced=lambda k: k < 60 or 80 <= k < 90))
    assert p["n_voiced"] == 80 and p["n_unvoiced"] == 20
    assert p["rpa"] == 60 / 80 and p["voicing_recall"] == 60 / 80
    assert p["voicing_false_alarm"] == 10 / 20


def test_tlk4s_missing_frames_are_misses_not_false_alarms():
    tr = truth_tone(n=100, unvoiced_from=50)
    p = metrics.tl_k4s_perf(tr, det(tr)[:25])
    assert p["coverage"] == 0.27  # frames 25, 26 still sit within 25 ms of the last output
    assert p["rpa"] == 27 / 50 and p["voicing_false_alarm"] == 0.0


def test_tlk4s_latency_offset_compensation():
    tr = truth_tone(f0=440.0)
    tr["frames"] = [
        {"t_s": f["t_s"], "f0_hz": 440.0 if k < 50 else 880.0} for k, f in enumerate(tr["frames"])
    ]
    late = det(tr, dt=0.1)  # detector content delayed by 100 ms
    late = [f | {"f0_hz": 440.0 if k < 50 else 880.0} for k, f in enumerate(late)]
    assert metrics.tl_k4s_perf(tr, late)["rpa"] < 1.0
    assert metrics.tl_k4s_perf(tr, late, latency_s=0.1)["rpa"] == 1.0
    assert (
        metrics.tl_k4s([{"id": "a", "group": "g", "truth": tr, "frames": late}], 0.1)["stamp"][
            "params"
        ]["latency_s"]
        == 0.1
    )


def test_tlk4s_macro_per_group_not_pooled():
    tr, short = truth_tone(n=100), truth_tone(n=10)
    perfs = [
        {"id": "a", "group": "sung", "truth": tr, "frames": det(tr)},
        {"id": "b", "group": "sung", "truth": short, "frames": det(short, scale=2.0)},
    ]
    g = metrics.tl_k4s(perfs)["per_group"]["sung"]["rpa"]
    assert g["n"] == 2 and g["mean"] == 0.5  # not 100/110


def test_tlk3s_known_answers_and_latency():
    tr = {"frames": [], "onsets_s": [1.0, 2.0, 3.0, 4.0]}
    fr = [{"t_s": t + 0.04, "onset": True} for t in (1.0, 2.0, 3.0, 4.0)]
    p = metrics.tl_k3s_perf(tr, fr)
    assert p["median_e_ms"] == pytest.approx(40) and p["p95_abs_e_ms"] == pytest.approx(40)
    assert (p["recall"], p["precision"]) == (1.0, 1.0)
    fixed = metrics.tl_k3s_perf(tr, fr, latency_s=0.04)
    assert fixed["median_e_ms"] == pytest.approx(0, abs=1e-6)
    early = metrics.tl_k3s_perf(tr, [f | {"t_s": f["t_s"] - 0.1} for f in fr])
    assert early["median_e_ms"] == pytest.approx(-60)  # signed bias keeps its sign


def test_tlk3s_missed_spurious_and_window():
    tr = {"frames": [], "onsets_s": [1.0, 2.0, 3.0]}
    fr = [
        {"t_s": 1.01, "onset": True},
        {"t_s": 2.6, "onset": True},  # outside the 250 ms window: unmatched
        {"t_s": 5.0, "onset": True},  # spurious
        {"t_s": 3.0, "onset": False},  # not an onset
    ]
    p = metrics.tl_k3s_perf(tr, fr)
    assert (p["n_matched"], p["n_detected"]) == (1, 3)
    assert p["recall"] == 1 / 3 and p["precision"] == 1 / 3
    empty = metrics.tl_k3s_perf({"frames": [], "onsets_s": []}, [])
    assert empty["median_e_ms"] is None and empty["recall"] is None


def test_tlk3s_aggregate_pooled_p95_and_songs():
    perfs = []
    for k in range(5):
        on = [1.0 + i for i in range(20)]
        fr = [
            {"t_s": t + (0.2 if i == 19 and k == 0 else 0.01), "onset": True}
            for i, t in enumerate(on)
        ]
        perfs.append(
            {"id": f"p{k}", "song": f"s{k}", "truth": {"frames": [], "onsets_s": on}, "frames": fr}
        )
    res = metrics.tl_k3s(perfs)
    assert res["songs"] == 5 and res["pooled"]["n"] == 100
    assert res["pooled"]["p95_abs_e_ms"] == pytest.approx(10)  # 1 outlier in 100: rank 95
    assert res["stamp"]["kpi"] == "TL-K3" and res["stamp"]["kpi_version"] == 1
    assert res["macro"]["median_e_ms"]["n"] == 5


# ---------------------------------------------------------------- SP-K1 version 3, SP-K4 version 3
def _sine(f, n, rate=8000, amp=1.0):
    return [amp * math.sin(2 * math.pi * f * i / rate) for i in range(n)]


def test_k1_level_adjusted_vli_ignores_gain_and_sees_leakage():
    rate, n = 8000, 8000  # 1 s: note 0.4..0.6 s at 440 Hz (pitch 69), rest off-note noise-free hum
    ref = [note(0.4, 0.6, pitch=69)]
    hum = _sine(100.0, n, rate, 0.5)
    voice = [0.0] * n
    for i in range(round(0.4 * rate), round(0.6 * rate)):
        voice[i] = math.sin(2 * math.pi * 440.0 * i / rate)
    mix = [a + b for a, b in zip(hum, voice, strict=True)]
    residual = [h + 0.05 * v for h, v in zip(hum, voice, strict=True)]  # vocal at -26 dB
    kept = metrics.sp_k1_vli(ref, mix, residual, rate)  # accompaniment level kept
    assert abs(kept["delta_l_db"]) < 0.1  # only the 0.2 s of residual voice differ
    assert kept["vli_l_db"] == pytest.approx(kept["vli_db"] - kept["delta_l_db"])
    assert kept["vli_db"] == pytest.approx(-26.0, abs=0.5)  # leakage removed
    quiet = metrics.sp_k1_vli(
        ref, mix, [0.01 * x for x in residual], rate
    )  # whole accompaniment x 0.01
    assert quiet["delta_l_db"] == pytest.approx(kept["delta_l_db"] - 40.0, abs=1e-6)
    assert quiet["vli_db"] == pytest.approx(kept["vli_db"] - 40.0, abs=1e-6)
    assert quiet["vli_l_db"] == pytest.approx(kept["vli_l_db"], abs=1e-6)  # muting does not score
    leak = metrics.sp_k1_vli(ref, mix, mix, rate)  # nothing removed
    assert leak["vli_l_db"] == pytest.approx(0.0, abs=1e-9)
    assert leak["stamp"]["kpi_version"] == 3


def test_k1_level_change_undefined_cases():
    assert metrics.sp_k1_level_change_db([note(0, 1)], [1.0] * 8000, [1.0] * 8000, 8000) is None
    assert metrics.sp_k1_level_change_db([], [0.0] * 100, [1.0] * 100, 8000) is None
    # guard: samples within 0.1 s of the note (0.1..0.4 s) do not count, however loud
    mix = [1.0] * 800 + [10.0] * 2400 + [1.0] * 4800
    acc = [0.5] * 800 + [10.0] * 2400 + [0.5] * 4800
    got = metrics.sp_k1_level_change_db([note(0.2, 0.3)], mix, acc, 8000)
    assert got == pytest.approx(10 * math.log10(0.25))


def test_k4_counts_text_syllables_only():
    ref = [
        note(0, 1) | {"syllable": "ha"},
        note(1, 2) | {"syllable": "~"},
        note(2, 3) | {"syllable": "..."},
        note(3, 4) | {"syllable": "42"},
    ]
    aligned = [{"onset_s": 0.1}, {"onset_s": 9.0}, None, {"onset_s": 3.5}]
    row = metrics.sp_k4_song(ref, aligned)
    assert (row["n_syllables"], row["n_uncounted"]) == (2, 2)
    assert row["syllable_share"] == pytest.approx(0.5)  # "ha" hit, "42" 0.5 s off
    assert row["line_share"] == pytest.approx(1.0)  # line start unchanged, over all notes
    only = metrics.sp_k4_song([note(0, 1) | {"syllable": "~"}], [{"onset_s": 0.0}])
    assert only["syllable_share"] is None and only["n_uncounted"] == 1
