# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import io
import json
import shutil
import subprocess
import sys

import pytest

from usn import frameconf


def in_process(mutate=None):
    def execute(stdin):
        doc = json.loads(stdin)
        out = io.StringIO()
        frameconf.adapter_main(io.StringIO(stdin), out)
        res = json.loads(out.getvalue())
        return 0, json.dumps(mutate(doc, res) if mutate else res)

    return execute


def failing(report):
    return {f["id"]: f["finding"] for f in report["failures"]}


def test_reference_passes_every_case_via_cli(capsys):
    impl = f"{sys.executable} -m usn.frameconf reference"
    assert frameconf.main(["run", "--impl", impl]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] and report["failures"] == [] and report["uncovered_codes"] == []
    assert report["spec"]["total"] >= 20 and report["assumption"]["total"] >= 30
    assert report["spec"]["passed"] == report["spec"]["total"]
    assert report["assumption"]["passed"] == report["assumption"]["total"]


def test_every_decidable_code_is_covered_and_runner_codes_are_named():
    cases = frameconf.load_cases()
    codes = frameconf.all_codes()
    assert codes >= {"RC-FR-JITTER", "RC-FR-COUNT", "RC-FR-CRASH"}
    assert set(frameconf.RUNNER_CODES) <= codes
    assert codes - set(frameconf.RUNNER_CODES) <= frameconf.covered_codes(cases)
    assert not set(frameconf.RUNNER_CODES) & frameconf.covered_codes(cases)


def test_uncovered_code_fails_the_suite(tmp_path):
    for p in frameconf.CASES_DIR.glob("*.json"):
        if "dropped" not in p.name and "track" not in p.name:
            shutil.copy(p, tmp_path)
    report = frameconf.run_suite(in_process(), tmp_path)
    assert "RC-FR-DROPPED" in report["uncovered_codes"]
    cmd = f"{sys.executable} -m usn.frameconf reference"
    assert frameconf.main(["run", "--impl", cmd, "--cases", str(tmp_path)]) == 1


def test_cases_cover_groups_boundaries_and_conversion():
    cases = {c["id"]: c for c in frameconf.load_cases()}
    groups = {c["group"] for c in cases.values()}
    assert groups >= {"jitter", "dropped", "delay", "count", "conversion", "fields", "voicing"}
    for pair in (
        ("jitter-inside", "jitter-outside"),
        ("dropped-just-below", "dropped-just-above"),
        ("delay-first-frame-inside", "delay-first-frame-outside"),
        ("count-5-of-6", "count-4-of-6"),
        ("count-7-of-6", "count-8-of-6"),
    ):
        assert cases[pair[0]]["expect"] != cases[pair[1]]["expect"]
    tracks = {c["id"] for c in cases.values() if c["op"] == "to-track"}
    assert tracks >= {"track-voiced", "track-unvoiced", "track-onset-dropped", "track-empty"}


def test_cases_are_synthetic_text_only():
    for p in frameconf.CASES_DIR.glob("*"):
        assert p.suffix == ".json"
        json.loads(p.read_text(encoding="utf-8"))


def test_report_is_deterministic():
    assert frameconf.run_suite(in_process()) == frameconf.run_suite(in_process())


# ---- distinct findings from faulty implementations ----


def test_crash_is_reported():
    report = frameconf.run_suite(lambda stdin: (3, ""))
    assert set(failing(report).values()) == {"crash"} and not report["ok"]


def test_unstartable_command_is_a_crash():
    ex = frameconf.command_execute(["/nonexistent/usn-frameconf-impl"])
    assert frameconf.run_case(frameconf.load_cases()[0], ex)[0] == "crash"


def test_timeout_is_reported():
    ex = frameconf.command_execute([sys.executable, "-c", "import time; time.sleep(30)"], 0.2)
    case = frameconf.load_cases()[0]
    assert frameconf.run_case(case, ex)[0] == "timeout"


@pytest.mark.parametrize("out", ["not json", "[]", "{}", '{"reasons": 3}', '{"reasons": [1]}'])
def test_malformed_output_is_reported(out):
    case = next(c for c in frameconf.load_cases() if c["op"] == "validate")
    assert frameconf.run_case(case, lambda stdin: (0, out))[0] == "malformed-output"


def test_malformed_track_output_is_reported():
    case = next(c for c in frameconf.load_cases() if c["op"] == "to-track")
    assert frameconf.run_case(case, lambda stdin: (0, '{"reasons": []}'))[0] == "malformed-output"


def test_wrong_result_is_reported_per_rule():
    def no_jitter(doc, res):
        if doc["op"] == "validate":
            res["reasons"] = [r for r in res["reasons"] if r["code"] != "RC-FR-JITTER"]
        return res

    bad = failing(frameconf.run_suite(in_process(no_jitter)))
    assert set(bad.values()) == {"wrong-result"}
    assert {"jitter-outside", "dropped-just-above", "delay-not-compensated"} <= set(bad)
    assert "jitter-inside" not in bad


def test_wrong_tolerance_is_caught_on_both_sides():
    def strict(doc, res):  # reject anything off the grid by 0.5 ms or more
        if doc["op"] == "validate" and not res["reasons"]:
            fr = doc["input"]["stream"].get("frames", [])
            rate = doc["input"]["stream"].get("frame_rate_hz")
            delay = doc["input"]["stream"].get("algorithmic_delay_s")
            if rate and any(
                abs(f["t_s"] - ((i + 1) / rate - delay)) >= 0.0005 for i, f in enumerate(fr)
            ):
                res["reasons"] = [{"code": "RC-FR-JITTER"}]
        return res  # fmt: skip

    assert {"jitter-inside", "jitter-inside-early"} <= set(
        failing(frameconf.run_suite(in_process(strict)))
    )


def test_wrong_count_window_is_caught():
    def exact(doc, res):
        w = doc["input"].get("wav_duration_s")
        s = doc["input"]["stream"]
        if doc["op"] == "validate" and w and isinstance(s, dict) and s["frame_rate_hz"] == 50:
            res["reasons"] = [] if len(s["frames"]) == int(w * 50) else [{"code": "RC-FR-COUNT"}]
        return res

    assert {"count-5-of-6", "count-7-of-6"} <= set(failing(frameconf.run_suite(in_process(exact))))


def test_conversion_mutations_are_caught():
    def keep_onset(doc, res):
        if "track" in res:
            res["track"]["frames"] = [[*f, True] for f in res["track"]["frames"]]
        return res

    def zero_unvoiced(doc, res):
        if "track" in res:
            res["track"]["frames"] = [[f[0], f[1] or 0.0, f[2]] for f in res["track"]["frames"]]
        return res

    assert "track-onset-dropped" in failing(frameconf.run_suite(in_process(keep_onset)))
    assert "track-unvoiced" in failing(frameconf.run_suite(in_process(zero_unvoiced)))


def test_bad_case_files_are_rejected(tmp_path):
    good = json.loads((frameconf.CASES_DIR / "valid-empty-stream.json").read_text())
    for name, bad in (
        ("wrong-id", {**good, "id": "other"}),
        ("bad-kind", {**good, "id": "bad-kind", "kind": "x"}),
        ("bad-expect", {**good, "id": "bad-expect", "expect": {"codes": "no"}}),
    ):
        (tmp_path / f"{name}.json").write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            frameconf.load_cases(tmp_path)
        (tmp_path / f"{name}.json").unlink()
    with pytest.raises(ValueError):
        frameconf.load_cases(tmp_path)


def test_subprocess_reference_roundtrip():
    p = subprocess.run(
        [sys.executable, "-m", "usn.frameconf", "reference"],
        input=json.dumps({"op": "validate", "input": {"stream": []}}),
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert json.loads(p.stdout) == {
        "reasons": [{"code": "RC-FR-FIELDS", "detail": "top-level fields differ: not an object"}]
    }
