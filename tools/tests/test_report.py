# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-eval / usn-report: run driver, ledger, report build/check/recompute (WP-M1-15)."""

import copy
import hashlib
import json

import pytest

from usn import corpus, evalrun, report, work

METRICS = report.parse_metrics()
KPIS = ("SP-K2", "TL-K1")  # SP-K2: mean form; TL-K1: share form


def rec(i):
    sid = hashlib.sha256(f"song-{i}".encode()).hexdigest()
    return {
        "id": sid, "txt": f"d{i}/song.txt", "status": "ok", "audio": f"d{i}/a.wav",
        "language": ["german", "English (US)", None][i % 3], "year": 1980 + 10 * (i % 3),
        "bpm": 100.0 + i, "voices": 1 + (i % 4 == 0), "reasons": [],
    }  # fmt: skip


@pytest.fixture
def env(tmp_path, monkeypatch):
    recs = [rec(i) for i in range(40)]
    wd = tmp_path / "work"
    (wd / "manifests").mkdir(parents=True)
    man = wd / "manifests" / "corpus.jsonl"
    man.write_text(corpus.manifest_lines(recs), encoding="utf-8")
    splits = tmp_path / "splits"
    splits.mkdir()
    ids = [r["id"] for r in recs]
    doc = {"manifest_sha256": corpus.load_manifest(man)[1], "dev_ids": ids[:25], "ho_ids": ids[25:]}
    (splits / "split-v1.json").write_text(json.dumps(doc), encoding="utf-8")
    (splits / "gate-c-v1.json").write_text("{}", encoding="utf-8")
    ledger = tmp_path / "ledger" / "held-out.jsonl"
    monkeypatch.setattr(corpus, "SPLIT_DIR", splits)
    monkeypatch.setattr(evalrun, "LEDGER", ledger)
    monkeypatch.setenv("USN_WORK_DIR", str(wd))
    return {"wd": wd, "man": man, "splits": splits, "ledger": ledger, "recs": recs, "tmp": tmp_path}


def do_run(env, kpi="SP-K2", split="dev", **kw):
    args = {
        "wd": env["wd"], "kpi": kpi, "split": split, "candidate": "fixture_candidate",
        "split_version": "v1", "form": "share" if kpi == "TL-K1" else "mean", "seed": 7,
        "rc": "RC-DEV", "lc": "n/a", "manifest": env["man"], "metrics": METRICS,
        "run_id": f"r-{kpi}-{split}",
    } | kw  # fmt: skip
    return evalrun.run(**args)


def make_report(env, **kw):
    runs = [do_run(env, k)["run_id"] for k in KPIS]
    notes = {k: "corpus skews to popular songs (R-07)" for k in KPIS}
    return runs, report.build(env["wd"], runs, "rep-1", notes, metrics=METRICS, **kw)


# --- metrics.md ---------------------------------------------------------------------------


def test_parse_metrics_reads_version_and_kpi_blocks():
    assert METRICS["version"].count(".") == 1
    assert METRICS["kpis"]["SP-K2"] >= 1 and METRICS["kpis"]["TL-K1"] >= 1
    assert len(METRICS["kpis"]) > 20


# --- eval run -----------------------------------------------------------------------------


def test_dev_run_writes_outputs_and_manifest_stamps(env):
    out = do_run(env)
    d = env["wd"] / "runs" / out["run_id"]
    man = json.loads((d / "manifest.json").read_text())
    assert man["songs"] == 25 and man["split_version"] == "split-v1" and man["split_kind"] == "dev"
    assert man["gate_list_version"] == "gate-c-v1" and man["seed"] == 7
    assert man["rc"] == {"id": "RC-DEV", "version": "rc-dev", "calibration": "n/a"}
    assert man["candidate"] == {
        "name": "fixture-candidate",
        "version": "1.0",
        "models": ["fixture-model@0.1"],
    }
    assert (
        man["metrics_md_version"] == METRICS["version"]
        and man["kpi_version"] == METRICS["kpis"]["SP-K2"]
    )
    assert man["product_commit"] and man["results_sha256"]
    rows = [json.loads(ln) for ln in (d / "results.jsonl").read_text().splitlines()]
    assert {r["id"] for r in rows} == {r["id"] for r in env["recs"][:25]}
    assert all(set(r) == {"id", "rep", "value", "strata"} for r in rows)


def test_rc_sim_stamp_has_calibration_status(env):
    assert evalrun.rc_stamp("RC-SIM") == {
        "id": "RC-SIM",
        "version": "rc-sim/0.1.1",
        "calibration": "uncalibrated",
    }
    with pytest.raises(evalrun.EvalError):
        evalrun.rc_stamp("RC-NUC")


def test_run_rejects_unknown_kpi_and_missing_split_and_gate_list(env):
    with pytest.raises(evalrun.EvalError, match="unknown KPI"):
        do_run(env, kpi="NOPE-1")
    with pytest.raises(evalrun.EvalError, match="not frozen"):
        do_run(env, split_version="v9")
    (env["splits"] / "gate-c-v1.json").unlink()
    with pytest.raises(evalrun.EvalError, match="gate list"):
        do_run(env)


def test_run_rejects_manifest_not_matching_split(env):
    env["man"].write_text(corpus.manifest_lines(env["recs"][:30]), encoding="utf-8")
    with pytest.raises(evalrun.EvalError, match="manifest differs"):
        do_run(env)


# --- held-out ledger ----------------------------------------------------------------------


def add_entry(env, **kw):
    a = {
        "kpi": "SP-K2", "strand": "F3", "milestone": "ML-T1", "method": "fixture-candidate@1.0",
        "purpose": "confirm chosen candidate", "split_version": "split-v1", "metrics": METRICS,
        "path": env["ledger"], "today": "2026-11-30",
    } | kw  # fmt: skip
    return evalrun.ledger_add(**a)


def test_ho_run_without_ledger_entry_exits_non_zero_and_touches_nothing(env, capsys):
    argv = ["run", "--kpi", "SP-K2", "--split", "ho", "--candidate", "fixture_candidate",
            "--split-version", "v1", "--run-id", "ho-1"]  # fmt: skip
    assert evalrun.main(argv) == 1
    assert "ledger entry" in capsys.readouterr().out
    assert not (env["wd"] / "runs").exists() and not env["ledger"].exists()
    assert evalrun.main([*argv, "--ledger-entry", "HO-0001"]) == 1  # unknown entry


def test_ho_run_with_entry_consumes_it_once(env, capsys):
    e = add_entry(env)
    assert e["id"] == "HO-0001" and e["date"] == "2026-11-30" and e["approval"] is None
    argv = ["run", "--kpi", "SP-K2", "--split", "ho", "--candidate", "fixture_candidate",
            "--split-version", "v1", "--run-id", "ho-1", "--ledger-entry", "HO-0001"]  # fmt: skip
    assert evalrun.main(argv) == 0
    man = json.loads((env["wd"] / "runs" / "ho-1" / "manifest.json").read_text())
    assert man["songs"] == 15 and man["ledger_entry"] == "HO-0001" and man["split_kind"] == "ho"
    log = evalrun.read_ledger(env["ledger"])
    assert log[1] == {"kind": "run", "entry": "HO-0001", "run_id": "ho-1"}
    assert evalrun.main([*argv[:-4], "--run-id", "ho-2", "--ledger-entry", "HO-0001"]) == 1
    assert "already used" in capsys.readouterr().out


@pytest.mark.parametrize(
    "change", [{"kpi": "TL-K1"}, {"method": "other@1"}, {"split_version": "split-v2"}]
)
def test_ho_run_entry_must_match_kpi_method_split(env, change):
    add_entry(env, **change)
    with pytest.raises(evalrun.EvalError, match="does not match"):
        do_run(env, split="ho", ledger_entry="HO-0001")


def test_ho_run_entry_must_match_metrics_version(env):
    add_entry(env, metrics={**METRICS, "version": "0.0"})
    with pytest.raises(evalrun.EvalError, match="metrics_md_version"):
        do_run(env, split="ho", ledger_entry="HO-0001")


def test_ledger_cap_third_entry_needs_approval(env):
    add_entry(env)
    add_entry(env)
    with pytest.raises(evalrun.EvalError, match="KPI-G41"):
        add_entry(env)
    add_entry(env, strand="F4")  # other strand: own cap
    add_entry(env, milestone="ML-T2")
    assert add_entry(env, approval="cto-note-12")["id"] == "HO-0005"
    assert add_entry(env, approval="x")["approval"] == "x"


def test_ledger_entry_fields_and_validation(env):
    assert set(add_entry(env)) >= {
        "date",
        "kpi",
        "method",
        "purpose",
        "metrics_md_version",
        "split_version",
    }
    with pytest.raises(evalrun.EvalError):
        add_entry(env, method="no-version")
    with pytest.raises(evalrun.EvalError):
        add_entry(env, purpose="  ")
    with pytest.raises(evalrun.EvalError, match="unknown KPI"):
        add_entry(env, kpi="X-9")


def test_superseded_split_is_refused(env):
    newer = env["splits"] / "split-v2.json"
    newer.write_text((env["splits"] / "split-v1.json").read_text())
    with pytest.raises(evalrun.EvalError, match="not the latest"):
        do_run(env)


# --- report build / check ----------------------------------------------------------------


def test_build_report_carries_all_stamps_and_kpi_g12_elements(env):
    runs, rep = make_report(env)
    st = rep["stamps"]
    assert st["metrics_md_version"] == METRICS["version"]
    assert st["kpi_block_versions"] == {k: METRICS["kpis"][k] for k in sorted(KPIS)}
    assert st["split_version"] == "split-v1" and st["gate_list_version"] == "gate-c-v1"
    assert st["rc"]["calibration"] == "n/a" and st["lc"] == "n/a" and st["product_commit"]
    assert st["methods"]["SP-K2"] == {"name": "fixture-candidate", "version": "1.0"}
    assert st["models"]["SP-K2"] == ["fixture-model@0.1"] and st["seeds"] == {
        "SP-K2": 7,
        "TL-K1": 7,
    }
    assert report.check(rep) == []
    by = {e["kpi"]: e for e in rep["kpis"]}
    assert by["TL-K1"]["ci"]["method"] == "wilson" and by["SP-K2"]["ci"]["method"] == "bootstrap"
    assert by["SP-K2"]["n"] == 25 and by["SP-K2"]["n_excluded"] == 0
    lo, hi = by["SP-K2"]["ci"]["lower"], by["SP-K2"]["ci"]["upper"]
    assert lo < by["SP-K2"]["estimate"] < hi and by["SP-K2"]["ci"]["resamples"] == 2000
    # strata per KPI-G16 dimension; labels sanitised; every dimension sums to n
    assert set(by["SP-K2"]["strata"]) == set(corpus.SPLIT_DIMS)
    assert set(by["SP-K2"]["strata"]["language"]) == {"english__us_", "german", "unknown"}
    for dim in by["SP-K2"]["strata"].values():
        assert sum(s["n"] for s in dim.values()) == 25
    assert by["SP-K2"]["residual_bias"].startswith("corpus skews")


def test_build_fails_on_any_missing_stamp(env):
    runs = [do_run(env)["run_id"]]
    man_path = env["wd"] / "runs" / runs[0] / "manifest.json"
    base = json.loads(man_path.read_text())
    notes = {"SP-K2": "bias note"}
    missing = ["gate_list_version", "split_version", "lc", "product_commit", "metrics_md_version",
               "rc", "candidate", "seed", "kpi_version"]  # fmt: skip
    for key in missing:
        man = copy.deepcopy(base)
        del man[key]
        man_path.write_text(json.dumps(man))
        with pytest.raises((report.ReportError, KeyError)):
            report.build(env["wd"], runs, "r", notes, metrics=METRICS)
    for patch in ({"rc": {"id": "RC-SIM", "version": "rc-sim/0.1", "calibration": ""}},
                  {"product_commit": None}, {"candidate": {"name": "x", "version": ""}},
                  {"gate_list_version": ""}, {"lc": ""}):  # fmt: skip
        man_path.write_text(json.dumps(base | patch))
        with pytest.raises(report.ReportError, match="missing stamps"):
            report.build(env["wd"], runs, "r", notes, metrics=METRICS)


def test_build_fails_without_residual_bias_note_and_on_stale_metrics(env):
    runs = [do_run(env)["run_id"]]
    for note in ("", "  ", "TODO"):
        with pytest.raises(report.ReportError, match="residual-bias"):
            report.build(env["wd"], runs, "r", {"SP-K2": note}, metrics=METRICS)
    stale = {**METRICS, "version": "9.9"}
    with pytest.raises(report.ReportError, match="stale"):
        report.build(env["wd"], runs, "r", {"SP-K2": "n"}, metrics=stale)
    stale = {**METRICS, "kpis": {"SP-K2": 99}}
    with pytest.raises(report.ReportError, match="KPI block"):
        report.build(env["wd"], runs, "r", {"SP-K2": "n"}, metrics=stale)


@pytest.mark.parametrize("element", ["n", "estimate", "ci", "strata", "residual_bias"])
def test_check_rejects_report_lacking_a_kpi_g12_element(env, element):
    _, rep = make_report(env)
    del rep["kpis"][0][element]
    problems = report.check(rep)
    assert any(element in p.lower().replace("-", "_") or element == "n" for p in problems)
    assert any("SP-K2" in p for p in problems)


def test_check_rejects_weak_values_and_missing_stamps(env):
    _, rep = make_report(env)
    for mut in (
        lambda r: r["kpis"][0].update(n=0),
        lambda r: r["kpis"][0].update(estimate=None),
        lambda r: r["kpis"][0]["ci"].pop("lower"),
        lambda r: r["kpis"][0].update(residual_bias="tbd"),
        lambda r: r["kpis"][0]["strata"].update(language={"A Title": {}}),
        lambda r: r["stamps"].pop("gate_list_version"),
        lambda r: r["stamps"]["rc"].update(calibration=""),
        lambda r: r.update(kpis=[]),
        lambda r: r.update(schema="x"),
    ):
        bad = copy.deepcopy(rep)
        mut(bad)
        assert report.check(bad), mut
    assert report.check(rep) == []


def test_check_cli_exit_codes(env, capsys):
    _, rep = make_report(env)
    good = env["tmp"] / "good.json"
    good.write_text(report.canonical(rep))
    assert report.main(["check", str(good)]) == 0
    del rep["kpis"][0]["residual_bias"]
    bad = env["tmp"] / "bad.json"
    bad.write_text(report.canonical(rep))
    assert report.main(["check", str(bad)]) == 1
    assert "RC-RPT-RESIDUAL-BIAS:SP-K2" in capsys.readouterr().out


# --- lyric-free guard ----------------------------------------------------------------------


def test_no_per_song_text_in_report(env):
    runs, rep = make_report(env)
    text = report.canonical(rep)
    for r in env["recs"]:  # no id, path or metadata value of any song
        assert r["id"] not in text and r["txt"] not in text and r["audio"] not in text
    assert "English (US)" not in text and "song.txt" not in text


def test_result_row_with_song_text_is_refused(env):
    runs = [do_run(env)["run_id"]]
    d = env["wd"] / "runs" / runs[0]
    rows = [json.loads(ln) for ln in (d / "results.jsonl").read_text().splitlines()]
    rows[0]["title"] = "some lyric line"
    (d / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    man = json.loads((d / "manifest.json").read_text())
    man["results_sha256"] = report.sha256_file(d / "results.jsonl")
    (d / "manifest.json").write_text(json.dumps(man))
    with pytest.raises(report.ReportError, match="forbidden keys"):
        report.build(env["wd"], runs, "r", {"SP-K2": "n"}, metrics=METRICS)


def test_stratum_label_must_be_plain(env):
    runs = [do_run(env)["run_id"]]
    d = env["wd"] / "runs" / runs[0]
    rows = [json.loads(ln) for ln in (d / "results.jsonl").read_text().splitlines()]
    rows[0]["strata"]["language"] = "la la la, this is a lyric line"
    (d / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    man = json.loads((d / "manifest.json").read_text())
    man["results_sha256"] = report.sha256_file(d / "results.jsonl")
    (d / "manifest.json").write_text(json.dumps(man))
    with pytest.raises(report.ReportError, match="plain label"):
        report.build(env["wd"], runs, "r", {"SP-K2": "n"}, metrics=METRICS)


def test_assert_lyric_free_catches_ids_and_hashes():
    sid = "ab" * 32
    report.assert_lyric_free({"a": ["x"]}, {sid})
    with pytest.raises(report.ReportError):
        report.assert_lyric_free({"a": {"b": [sid]}}, {sid})
    with pytest.raises(report.ReportError):
        report.assert_lyric_free({"note": f"see {'cd' * 32}"}, set())


# --- recompute ------------------------------------------------------------------------------


def test_recompute_reproduces_fixture_run_report_exactly(env, capsys):
    runs, rep = make_report(env)
    path = env["tmp"] / "rep-1.json"
    path.write_text(report.canonical(rep))
    assert report.recompute(env["wd"], path) == {"ok": True, "differences": []}
    assert report.main(["recompute", str(path)]) == 0
    # recompute is independent of later doc changes: stamps come from the run manifests
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_recompute_detects_edited_report_and_changed_results(env, capsys):
    runs, rep = make_report(env)
    path = env["tmp"] / "rep-1.json"
    path.write_text(report.canonical(rep))
    edited = copy.deepcopy(rep)
    edited["kpis"][0]["estimate"] += 0.01
    edited["stamps"]["seeds"]["SP-K2"] = 8
    path.write_text(report.canonical(edited))
    res = report.recompute(env["wd"], path)
    assert not res["ok"] and "/kpis[0]/estimate" in res["differences"]
    assert "/stamps/seeds/SP-K2" in res["differences"]
    assert report.main(["recompute", str(path)]) == 1
    path.write_text(report.canonical(rep))
    res_file = env["wd"] / "runs" / runs[0] / "results.jsonl"
    res_file.write_text(res_file.read_text().replace('"rep": 0', '"rep": 0 ', 1))
    with pytest.raises(report.ReportError, match="changed since the run"):
        report.recompute(env["wd"], path)
    assert report.main(["recompute", str(path)]) == 1


def test_build_cli_writes_report_and_refuses_overwrite(env, capsys):
    runs = [do_run(env, k)["run_id"] for k in KPIS]
    out = env["tmp"] / "out" / "r.json"
    argv = ["build", "--id", "r", "--residual-bias", "popular songs skew (R-07)", "--out", str(out)]
    for r in runs:
        argv += ["--run", r]
    assert report.main(argv) == 0
    assert report.check(json.loads(out.read_text())) == []
    assert report.recompute(env["wd"], out)["ok"]
    assert report.main(argv) == 1  # exclusive creation
    assert report.main(["build", "--id", "r", "--run", "missing", "--residual-bias", "x"]) == 1


def test_baseline_comparison_is_paired_and_recomputable(env):
    base = do_run(env, run_id="base")["run_id"]
    runs, rep = make_report(env, baselines={"SP-K2": (base, 0.05)})
    cmp = next(e for e in rep["kpis"] if e["kpi"] == "SP-K2")["comparison"]
    assert cmp["baseline_run"] == "base" and cmp["n"] == 25 and cmp["pass"] is True
    assert cmp["lower_bound"] == 0.0 and cmp["margin"] == 0.05
    path = env["tmp"] / "rep-1.json"
    path.write_text(report.canonical(rep))
    assert report.recompute(env["wd"], path)["ok"]


def test_count_and_percentile_forms(env):
    vals = {f"s{i}": [float(i % 3 == 0)] for i in range(30)}
    c = report.summarize(vals, "count", 1)
    assert c["ci"]["method"] == "poisson" and c["ci"]["events"] == 10 and c["n"] == 30
    zero = report.summarize({f"s{i}": [0.0] for i in range(30)}, "count", 1)
    assert zero["ci"]["rule_of_three_upper"] == 0.1 and zero["estimate"] == 0.0
    few = {f"s{i}": [float(i)] for i in range(10)}
    p = report.summarize(few, "p95", 1)
    assert p["estimate"] == 9.0 and p["ci"]["replaced_by_max"] is True
    assert report.summarize(few, "max", 1)["ci"] == {"method": "observed", "level": 0.95}
    with pytest.raises(report.ReportError):
        report.summarize({"a": [0.5]}, "share", 1)  # share needs 0/1 per song
    with pytest.raises(report.ReportError):
        report.summarize({}, "mean", 1)


def test_excluded_songs_are_counted(env, tmp_path, monkeypatch):
    import fixture_candidate

    monkeypatch.setattr(
        fixture_candidate, "evaluate", lambda s, c: None if s["id"][0] < "4" else 0.5
    )
    runs = [do_run(env)["run_id"]]
    rep = report.build(env["wd"], runs, "r", {"SP-K2": "n"}, metrics=METRICS)
    e = rep["kpis"][0]
    assert e["n"] + e["n_excluded"] == 25 and e["n_excluded"] > 0 and e["estimate"] == 0.5


def test_eval_run_dir_is_gc_protected_when_named_in_report(env):
    runs, rep = make_report(env)
    ev = env["tmp"] / "evidence"
    (ev / "reports").mkdir(parents=True)
    (ev / "reports" / "rep-1.json").write_text(report.canonical(rep))
    assert work.referenced_runs(runs + ["other"], ev) == set(runs)
