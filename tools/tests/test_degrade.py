# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.degrade: VM-08 injectors on seeded DS-FIX songs (DR-EX06 tooling part)."""

import copy
import json

import pytest

from usn import degrade, fixtures, songmodel

SEED = fixtures.DEFAULT_SEED
MODELS = degrade.default_models(SEED)
MODEL = MODELS[0]
LEVEL = {"pitch": 30, "jitter": 100, "offset": 100, "shift": 2}


@pytest.fixture(scope="module")
def table():
    return degrade.sensitivity(MODELS, SEED)


@pytest.mark.parametrize("name", degrade.INJECTORS)
def test_level_zero_is_identity_and_ratio_one(name, table):
    assert degrade.INJECTORS[name](MODEL, 0, SEED) == MODEL
    row = table["injectors"][name]["levels"][0]
    assert row["level"] == 0 and row["k6s"]["median"] == 1 and row["k6s"]["p10"] == 1
    assert row["within_tolerance"]


@pytest.mark.parametrize("name", degrade.INJECTORS)
def test_seeded_valid_and_leaves_other_fields(name):
    fn = degrade.INJECTORS[name]
    a, b = fn(MODEL, LEVEL[name], SEED), fn(MODEL, LEVEL[name], SEED)
    assert a == b != MODEL
    assert songmodel.verify_model(a) == []
    assert degrade.untouched_ok(name, MODEL, a)
    assert a["provenance"]["stamp"] == degrade.STAMP
    assert MODEL["provenance"]["stamp"] != degrade.STAMP  # input is never mutated


def test_injectors_do_not_mutate_input():
    before = copy.deepcopy(MODEL)
    for name, fn in degrade.INJECTORS.items():
        fn(MODEL, LEVEL[name], SEED)
    assert before == MODEL


def test_different_seed_changes_pitch_and_jitter():
    for name in ("pitch", "jitter"):
        fn = degrade.INJECTORS[name]
        assert fn(MODEL, LEVEL[name], 1) != fn(MODEL, LEVEL[name], 2)


def test_pitch_error_count_and_nesting():
    pitched = [n for _, n in songmodel._notes(MODEL) if n["kind"] in fixtures.PITCHED_KINDS]

    def wrong(p):
        bad = degrade.pitch_errors(MODEL, p, SEED)
        pairs = zip(songmodel._notes(MODEL), songmodel._notes(bad), strict=True)
        return {i for i, (x, y) in enumerate(pairs) if x[1]["pitch"] != y[1]["pitch"]}

    for p in (10, 50, 100):
        assert len(wrong(p)) == fixtures._share_count(len(pitched), p)
    assert wrong(10) <= wrong(50) <= wrong(100)


def test_measured_matches_injected(table):
    for name, inj in table["injectors"].items():
        for row in inj["levels"]:
            assert row["within_tolerance"], (name, row["level"], row["injected_vs_measured"])
            assert row["untouched_ok"]


def test_jitter_and_offset_measured_values(table):
    off = {r["level"]: r for r in table["injectors"]["offset"]["levels"]}
    assert off[100]["measured"]["k3_gap_error_ms"] == pytest.approx(100, abs=0.01)
    assert off[100]["measured"]["k3_median_abs_onset_ms"] == pytest.approx(100, abs=0.01)
    jit = table["injectors"]["jitter"]["levels"]
    assert (
        jit[-1]["measured"]["k3_median_abs_onset_ms"]
        > jit[1]["measured"]["k3_median_abs_onset_ms"]
        > 0
    )


def test_each_injector_leaves_other_kpis_alone(table):
    inj = table["injectors"]
    for row in inj["pitch"]["levels"]:
        assert (
            row["measured"]["k3_median_abs_onset_ms"] == 0
            and row["measured"]["k4_syllable_share"] == 1
        )
    for row in inj["shift"]["levels"]:
        assert row["measured"]["k2_match"] == 1 and row["measured"]["k3_median_abs_onset_ms"] == 0


def test_syllable_shift_is_invisible_to_scoring(table):
    # found: scoring v0 ignores lyrics, so SP-K6.S stays 1 while SP-K4 falls
    sh = table["injectors"]["shift"]
    assert all(r["ratio_mean"] == 1 for r in sh["levels"])
    assert sh["levels"][-1]["measured"]["k4_syllable_share"] < 1


def test_k6s_decreases_for_pitch_and_offset(table):
    for name in ("pitch", "offset"):
        inj = table["injectors"][name]
        assert inj["monotone"] and inj["non_monotone_at"] == []
        ratios = [r["ratio_mean"] for r in inj["levels"]]
        assert ratios[0] == 1 and ratios[-1] < ratios[1] < 1


def test_non_monotone_is_reported(monkeypatch):
    real = degrade._level_row

    def odd(name, level, rows):
        row = real(name, level, rows)
        row["ratio_mean"] = 1.0 if level == 100 else 0.5 if level == 30 else row["ratio_mean"]
        return row

    monkeypatch.setattr(degrade, "_level_row", odd)
    t = degrade.sensitivity(MODELS[:1], SEED, {"pitch": [0, 30, 100], "jitter": [0],
                                                "offset": [0], "shift": [0]})  # fmt: skip
    assert not t["injectors"]["pitch"]["monotone"]
    assert t["injectors"]["pitch"]["non_monotone_at"] == [100]


def test_report_is_marked_synthetic(table):
    assert table["synthetic"] is True and table["usable_for_vm10"] is False
    assert table["threshold_proposed"] is None and table["stamp"] == degrade.STAMP
    assert json.loads(json.dumps(table)) == table
    assert degrade.sensitivity(MODELS, SEED) == table


def test_invalid_levels_rejected():
    with pytest.raises(ValueError):
        degrade.pitch_errors(MODEL, 101)
    with pytest.raises(ValueError):
        degrade.onset_jitter(MODEL, -1)


def test_cli(tmp_path, capsys):
    out = tmp_path / "r.json"
    assert degrade.main(["--seed", "1", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == degrade.SCHEMA
    assert degrade.main(["--song", str(tmp_path / "missing.txt")]) == 1
