# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known-answer tests for usn.noninf (KPI-13 tooling)."""

import json

from usn import noninf as N
from usn import stats

N30 = 40


def _arm(vals, prefix="s"):
    return [{"id": f"{prefix}{i}", "value": v} for i, v in enumerate(vals)]


def _data(prog, prep):
    return {"progressive": _arm(prog), "prepared": _arm(prep)}


def _const(delta, base=1.0, n=N30):
    return _data([base + delta] * n, [base] * n)


def test_margin_known_answers_exact_binary_margin():
    # margin 0.5 is exactly representable: constant diffs make the bound the diff itself
    assert N.compare(_const(-0.25), 0.5, 1, "m")["verdict"] == "pass"
    assert N.compare(_const(-0.5), 0.5, 1, "m")["verdict"] == "pass"  # on the margin
    assert N.compare(_const(-0.75), 0.5, 1, "m")["verdict"] == "fail"


def test_identical_inputs_pass_with_zero_difference():
    r = N.compare(_const(0.0), 0.05, 1, "m")
    assert r["verdict"] == "pass" and r["mean_difference"] == 0 and r["n"] == N30


def test_sp_k6s_margin_005_inside_and_outside():
    ok = N.evaluate({"sp_k6s": _const(-0.04)})["metrics"][0]
    bad = N.evaluate({"sp_k6s": _const(-0.06)})["metrics"][0]
    assert ok["verdict"] == "pass" and bad["verdict"] == "fail"


def test_bound_comes_from_stats_paired():
    d = _data([0.9, 1.0] * 20, [1.0, 0.95] * 20)
    cand = {x["id"]: x["value"] for x in d["progressive"]}
    ref = {x["id"]: x["value"] for x in d["prepared"]}
    assert (
        N.compare(d, 0.05, 5, "m")["lower_bound"] == stats.paired(cand, ref, 0.05, 5)["lower_bound"]
    )


def test_ap_share_margin():
    ones = [1] * 40
    inside = N.compare(_data([1] * 40, ones), 0.05, 1, "ap", binary=True)
    outside = N.compare(_data([0] * 10 + [1] * 30, ones), 0.05, 1, "ap", binary=True)
    assert inside["verdict"] == "pass" and outside["verdict"] == "fail"


def test_ap_requires_binary_values():
    r = N.compare(_data([0.5] * 40, [1] * 40), 0.05, 1, "ap", binary=True)
    assert r["verdict"] == "undecided"


def test_one_arm_only_duplicates_nonfinite_and_few_pairs_give_no_verdict():
    d = _const(0.0)
    d["progressive"].pop()
    r = N.compare(d, 0.05, 1, "m")
    assert r["verdict"] == "undecided" and any("only one arm" in p for p in r["problems"])
    d = _const(0.0)
    d["prepared"].append({"id": "s0", "value": 1.0})
    assert any("duplicate" in p for p in N.compare(d, 0.05, 1, "m")["problems"])
    for bad in (float("nan"), float("inf")):
        d = _const(0.0)
        d["progressive"][0]["value"] = bad
        assert N.compare(d, 0.05, 1, "m")["verdict"] == "undecided"
    r = N.compare(_const(0.0, n=29), 0.05, 1, "m")
    assert r["verdict"] == "undecided" and "fewer than 30" in r["problems"][0]
    assert N.compare(_const(0.0, n=30), 0.05, 1, "m")["verdict"] == "pass"


def test_missing_r_leaves_only_q_undecided():
    out = N.evaluate({"sp_k6s": _const(0.0), "ap": _data([1] * 40, [1] * 40)})
    assert out["F"] == "pass" and out["Q"] == "undecided"
    assert "CEO confirms the Q values" in out["Q_note"]


def test_r_margin_is_half_sigma_take():
    base = {"sp_k6s": _const(0.0), "ap": _data([1] * 40, [1] * 40)}
    ok = N.evaluate({**base, "sigma_take": 2.0, "sp_k6r": _const(-0.9)})
    bad = N.evaluate({**base, "sigma_take": 2.0, "sp_k6r": _const(-1.1)})
    assert ok["metrics"][2]["margin"] == 1.0 and ok["Q"] == "pass"
    assert bad["metrics"][2]["verdict"] == "fail" and bad["Q"] == "fail" and bad["F"] == "pass"
    assert N.evaluate({**base, "sigma_take": 0, "sp_k6r": _const(0)})["Q"] == "undecided"


def test_invalid_s_makes_f_undecided():
    out = N.evaluate({"sp_k6s": _const(0.0, n=5), "ap": _data([1] * 40, [1] * 40)})
    assert out["F"] == "undecided" and out["Q"] == "undecided"


def test_cli(tmp_path, capsys):
    f = tmp_path / "in.json"
    f.write_text(json.dumps({"sp_k6s": _const(0.0), "ap": _data([1] * 40, [1] * 40)}))
    assert N.main([str(f)]) == 0
    assert json.loads(capsys.readouterr().out)["F"] == "pass"
    assert N.main([str(tmp_path / "missing.json")]) == 1
