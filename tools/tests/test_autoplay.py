# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers for TL-K1 shares, oracle thresholds and denominator rules."""

import json

import pytest

from usn import autoplay, stats


def rec(song, variant="V0", stratum="de", verdict="playable", **kw):
    r = {
        "song": song,
        "variant": variant,
        "stratum": stratum,
        "verdict": verdict,
        "artefacts_complete": True,
        "manual_intervention": False,
        "sp_k6s": 0.95,
        "sp_k4_line": 0.9,
    }
    r.update(kw)
    return r


def text(*records):
    return "".join(json.dumps(r) + "\n" for r in records)


def total(report, variant="V0"):
    return report["variants"][variant]["all"]["total"]


def test_known_shares_and_wilson():
    rs = [rec(f"s{i}", verdict="playable" if i < 6 else "playable-reduced") for i in range(8)]
    rs += [rec("f1", verdict="failed"), rec("f2", verdict="fallback")]
    r = autoplay.compute(text(*rs))
    t = total(r)
    assert (t["k"], t["n"], t["share"]) == (8, 10, 0.8)
    assert t["wilson95"] == list(stats.wilson(8, 10))
    a = r["variants"]["V0"]["all"]
    assert (a["full"]["k"], a["reduced"]["k"]) == (6, 2)
    assert r["variants"]["V0"]["lists"]["failed"] == ["f1", "f2"]
    assert "uncalibrated" in r["notice"] and "no milestone verdict" in r["notice"]
    assert r["thresholds"] == "provisional"


def test_zero_and_all_successes():
    zero = autoplay.compute(text(*[rec(f"s{i}", verdict="failed") for i in range(5)]))
    assert total(zero)["share"] == 0 and total(zero)["wilson95"][0] == 0
    allk = autoplay.compute(text(*[rec(f"s{i}") for i in range(5)]))
    assert total(allk)["share"] == 1 and total(allk)["wilson95"][1] == 1


def test_thresholds_exact_and_variants():
    ok = autoplay.compute(text(rec("a", "V1", sp_k6s=0.90, sp_k4_line=0.80)))
    assert total(ok, "V1")["k"] == 1
    a = autoplay.compute(text(rec("a", "V1", sp_k6s=0.8999)))
    assert total(a, "V1")["k"] == 0
    b = autoplay.compute(text(rec("a", "V2", sp_k4_line=0.7999)))
    assert total(b, "V2")["k"] == 0
    # (b) not applied to V0; supplied thresholds respected
    v0 = autoplay.compute(text(rec("a", "V0", sp_k4_line=0.1, sp_k6s=0.5)), theta_a=0.5)
    assert total(v0)["k"] == 1 and v0["thresholds"] == "supplied"


def test_manual_incomplete_never_count():
    r = autoplay.compute(
        text(
            rec("m", manual_intervention=True),
            rec("i", artefacts_complete=False),
            rec("ok"),
        )
    )
    assert total(r)["k"] == 1
    lists = r["variants"]["V0"]["lists"]
    assert lists["manual"] == ["m"] and lists["incomplete"] == ["i"]


def test_missing_duplicate_unevaluable_stay_in_denominator():
    expected = {"V0": {"a": "de", "b": "de", "c": "en", "d": "en"}}
    r = autoplay.compute(text(rec("a"), rec("a"), rec("b", sp_k6s=None)), expected=expected)
    t = total(r)
    assert (t["k"], t["n"]) == (0, 4)
    lists = r["variants"]["V0"]["lists"]
    assert lists["duplicates"] == ["a"] and lists["unevaluable"] == ["b"]
    assert lists["missing"] == ["c", "d"]


def test_variants_not_pooled_and_small_strata_merged():
    rs = [rec(f"a{i}", "V0", "big") for i in range(10)] + [rec("b", "V0", "tiny"), rec("c", "V1")]
    r = autoplay.compute(text(*rs))
    assert set(r["variants"]) == {"V0", "V1"}
    assert set(r["variants"]["V0"]["strata"]) == {"big", "other"}
    assert total(r, "V1")["n"] == 1


@pytest.mark.parametrize(
    "bad",
    [
        {"variant": "V3"},
        {"verdict": "ok"},
        {"manual_intervention": "no"},
        {"sp_k4_line": 1.5},
        {"sp_k6s": -1},
        {"song": ""},
        {"sp_k6s": True},
    ],
)
def test_malformed_rejected(bad):
    with pytest.raises(ValueError, match="line 1"):
        autoplay.compute(text({**rec("a"), **bad}))


def test_truncated_and_cli(tmp_path, capsys):
    with pytest.raises(ValueError):
        autoplay.compute(text(rec("a")).rstrip("\n"))
    p = tmp_path / "r.jsonl"
    p.write_text(text(rec("a")), encoding="utf-8")
    assert autoplay.main([str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["variants"]["V0"]["all"]["total"]["k"] == 1
    p.write_text("x\n", encoding="utf-8")
    assert autoplay.main([str(p)]) == 1
