# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from usn import eventconf, eventlog


def reference(stdin):
    out = io.StringIO()
    eventconf.reference_main(io.StringIO(stdin), out)
    return 0, out.getvalue()


def wrap(fn):
    """Faulty implementation: edit the reference answer."""

    def execute(stdin):
        req = json.loads(stdin)
        return 0, json.dumps(fn(req, eventconf.respond(req)))

    return execute


def failed(execute):
    report = eventconf.run_suite(execute)
    return report, {f["id"]: f["failure"] for f in report["failures"]}


def test_reference_passes_every_case_via_cli(capsys):
    impl = f"{sys.executable} -m usn.eventconf reference"
    assert eventconf.main(["run", "--impl", impl]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] and report["failures"] == []
    assert report["spec"]["total"] >= 50 and report["assumption"]["total"] >= 10
    assert report["spec"]["passed"] == report["spec"]["total"]


def test_report_is_deterministic():
    assert eventconf.run_suite(reference) == eventconf.run_suite(reference)


def test_every_event_kind_and_rule_is_covered():
    cases = eventconf.load_cases()
    assert eventconf.uncovered(cases) == []
    kinds, rules = eventconf.schema_targets()
    assert len(kinds) == 10 and rules >= {
        "EL-MONOTONIC",
        "EL-LOG-START",
        "EL-NEWLINE",
        "EL-NO-TEXT",
    }


def test_uncovered_kind_rule_and_op_are_found():
    cases = eventconf.load_cases()
    for kind in ("xrun", "ui_presented"):
        rest = [c for c in cases if kind not in c["covers"]]
        assert {f"kind {kind}: no accepting case", f"kind {kind}: no rejecting case"} <= set(
            eventconf.uncovered(rest)
        )
    only_accept = [c for c in cases if not (c["op"] == "validate" and not c["expect"]["valid"])]
    assert "kind t_sel: no rejecting case" in eventconf.uncovered(only_accept)
    rest = [c for c in cases if "EL-MONOTONIC" not in c["covers"]]
    assert "rule EL-MONOTONIC: no rejecting case" in eventconf.uncovered(rest)
    rest = [c for c in cases if "TL-K2.raw" not in c["covers"] and "aggregate" not in c["covers"]]
    assert {"TL-K2.raw: no case", "aggregate: no case"} <= set(eventconf.uncovered(rest))


def test_case_ids_and_synthetic_data():
    cases = eventconf.load_cases()
    assert len({c["id"] for c in cases}) == len(cases)
    songs = {
        e["song"]
        for c in cases
        if c["op"] == "tl_k2"
        for e in c["lines"]
        if isinstance(e, dict) and "song" in e
    }
    assert songs == {"DS-A", "DS-B"}  # synthetic ids only
    assert any(c["group"] == "tl-k2" for c in cases)
    for c in cases:  # a log made of the case lines is parsed by the reference as the case says
        if c["op"] == "validate":
            _, errors = eventlog.read(eventconf.case_log(c))
            assert bool(errors) is not c["expect"]["valid"], c["id"]


def test_case_log_builds_lines_and_final_newline():
    c = {"lines": [{"t_ms": 0, "kind": "t_play"}, "raw"], "final_newline": False}
    assert eventconf.case_log(c) == '{"t_ms":0,"kind":"t_play"}\nraw'
    assert eventconf.case_log({"lines": ["a"]}) == "a\n"
    assert eventconf.case_log({"lines": []}) == ""


# ---- hand-computed spot checks (independent of the case files) ----


def test_example_log_known_answer_against_the_suite_values():
    case = next(c for c in eventconf.load_cases() if c["id"] == "tl-k2-plain")
    # t_play 1400 + d_intro 5000 = 6400 = t_line1; 6400 - 1000 = 5400 raw; 5400 - 5000 = 400
    assert eventconf.respond(eventconf.request(case))["sessions"][0]["tl_k2_ms"] == 400
    assert case["expect"]["sessions"][0]["tl_k2_raw_ms"] == 5400


# ---- runner failure kinds: one faulty implementation per kind ----


def test_crash_is_distinct():
    report, bad = failed(lambda stdin: (3, ""))
    assert set(bad.values()) == {"crash"} and len(bad) == len(eventconf.load_cases())
    assert not report["ok"]


def test_command_not_startable_is_a_crash():
    execute = eventconf.command_execute(["/nonexistent/usn-eventconf-impl"])
    assert eventconf.run_case(eventconf.load_cases()[0], execute)[0] == "crash"


def test_timeout_is_distinct():
    def execute(stdin):
        raise subprocess.TimeoutExpired("impl", 1)

    assert set(failed(execute)[1].values()) == {"timeout"}


def test_timeout_via_real_process(tmp_path):
    script = tmp_path / "slow.py"
    script.write_text("import time\ntime.sleep(30)\n")
    execute = eventconf.command_execute([sys.executable, str(script)], timeout=0.3)
    assert eventconf.run_case(eventconf.load_cases()[0], execute)[0] == "timeout"


@pytest.mark.parametrize(
    "out",
    ["", "not json", "[]", '"valid"', "{}", '{"valid": "yes", "lines": []}', '{"valid": true}'],
)
def test_malformed_output_is_distinct(out):
    for c in [c for c in eventconf.load_cases() if c["op"] == "validate"][:5]:
        assert eventconf.run_case(c, lambda stdin: (0, out))[0] == "malformed-output"


@pytest.mark.parametrize(
    ("output", "exit_code", "failure"),
    [
        ("sys.stdout.buffer.write(b'\\xff')", 0, "malformed-output"),
        ("sys.stderr.buffer.write(b'\\xff'); print('{}')", 0, "malformed-output"),
        ("sys.stderr.buffer.write(b'\\xff')", 3, "crash"),
    ],
)
def test_invalid_utf8_from_real_process_has_complete_report(tmp_path, output, exit_code, failure):
    script = tmp_path / "impl.py"
    script.write_text(f"import sys\n{output}\nsys.exit({exit_code})\n")
    shutil.copy(eventconf.CASES_DIR / "accept-t_play.json", tmp_path / "accept-t_play.json")
    report = eventconf.run_suite(eventconf.command_execute([sys.executable, str(script)]), tmp_path)
    assert report["spec"] == {"total": 1, "passed": 0}
    assert report["failures"][0]["failure"] == failure


def test_invalid_utf8_stderr_does_not_affect_valid_output(tmp_path):
    script = tmp_path / "impl.py"
    script.write_text(
        "import sys\nsys.stderr.buffer.write(b'\\xff')\nprint('{\"valid\": true, \"lines\": []}')\n"
    )
    case = next(c for c in eventconf.load_cases() if c["id"] == "accept-t_play")
    assert (
        eventconf.run_case(case, eventconf.command_execute([sys.executable, str(script)])) is None
    )


def test_malformed_output_per_op():
    by_op = {c["op"]: c for c in eventconf.load_cases()}
    assert (
        eventconf.run_case(by_op["aggregate"], lambda s: (0, '{"n_sessions": 1}'))[0]
        == "malformed-output"
    )
    assert (
        eventconf.run_case(
            by_op["aggregate"], lambda s: (0, '{"n_sessions": true, "n_defined": 1}')
        )[0]
        == "malformed-output"
    )
    valid_tl = next(
        c for c in eventconf.load_cases() if c["op"] == "tl_k2" and c["expect"]["valid"]
    )
    assert eventconf.run_case(valid_tl, lambda s: (0, '{"valid": true}'))[0] == "malformed-output"
    bad_tl = next(
        c for c in eventconf.load_cases() if c["op"] == "tl_k2" and not c["expect"]["valid"]
    )
    assert eventconf.run_case(bad_tl, lambda s: (0, '{"valid": false}')) is None


def test_wrong_result_is_distinct():
    def flip(req, out):
        return {**out, "valid": not out["valid"]} if req["op"] == "validate" else out

    report, bad = failed(wrap(flip))
    assert set(bad.values()) == {"wrong-result"}
    assert len(bad) == sum(c["op"] == "validate" for c in eventconf.load_cases())


# ---- mutation tests: one broken implementation per rule ----


def mutate(op, fn):
    def apply(req, out):
        return fn(req, out) if req["op"] == op else out

    return wrap(apply)


def test_validator_that_accepts_everything_is_caught():
    report, bad = failed(mutate("validate", lambda r, o: {"valid": True, "lines": []}))
    assert {"reject-clock-backwards", "reject-no-log-start", "reject-missing-final-newline"} <= set(
        bad
    )
    assert all(c.startswith("reject-") for c in bad)


def test_validator_that_ignores_unknown_kinds_or_ranges_is_caught():
    def lenient(req, out):
        if any(k in req["log"] for k in ('"line_hidden"', '"rep":0', '"chunk":-1')):
            return {"valid": True, "lines": []}
        return out

    bad = set(failed(mutate("validate", lenient))[1])
    assert {"reject-unknown-kind", "reject-t-sel-rep-zero", "reject-prep-chunk-negative"} <= bad


def test_validator_with_wrong_line_numbers_is_caught():
    bad = failed(mutate("validate", lambda r, o: {**o, "lines": [n + 1 for n in o["lines"]]}))[1]
    assert "reject-clock-backwards" in bad and "accept-t-play" not in bad


def test_tl_k2_that_forgets_the_intro_is_caught():
    def raw_as_k2(req, out):
        if out.get("valid"):
            out["sessions"] = [{**s, "tl_k2_ms": s["tl_k2_raw_ms"]} for s in out["sessions"]]
        return out

    bad = set(failed(mutate("tl_k2", raw_as_k2))[1])
    assert {"tl-k2-plain", "tl-k2-long-intro", "tl-k2-several-sessions"} <= bad


def test_tl_k2_that_ignores_the_stall_is_caught():
    def no_stall(req, out):  # t_line1 = t_play + d_intro even if line 1 appears later
        if out.get("valid"):
            events, _ = eventlog.read(req["log"])
            for res, sess in zip(out["sessions"], eventlog.sessions(events), strict=True):
                play = next((e for e in sess if e["kind"] == "t_play"), None)
                shown = next(
                    (e for e in sess if e["kind"] == "line_shown" and e["line"] == 1), None
                )
                if play and shown:
                    d = shown["first_note_ms"]
                    res["tl_k2_ms"] = play["t_ms"] - sess[0]["t_ms"]
                    res["tl_k2_raw_ms"] = res["tl_k2_ms"] + d
        return out

    bad = set(failed(mutate("tl_k2", no_stall))[1])
    assert {"tl-k2-stall", "tl-k2-intro-zero-line-late"} <= bad and "tl-k2-plain" not in bad


def test_tl_k2_that_leaks_events_across_sessions_is_caught():
    def leak(req, out):
        if out.get("valid") and len(out["sessions"]) > 1 and out["sessions"][0]["tl_k2_ms"] is None:
            out["sessions"][0] = {**out["sessions"][1]}
        return out

    bad = set(failed(mutate("tl_k2", leak))[1])
    assert "tl-k2-play-of-next-session-not-counted" in bad


def test_aggregation_with_wrong_median_or_p90_is_caught():
    def lower_median(req, out):  # even count: lower middle instead of the mean
        vals = sorted(s["tl_k2_ms"] for s in req["sessions"] if s["tl_k2_ms"] is not None)
        if vals and len(vals) % 2 == 0:
            out["tl_k2"] = {**out["tl_k2"], "median_s": vals[len(vals) // 2 - 1] / 1000}
        return out

    assert {"aggregate-even-count", "aggregate-songs-and-repetitions"} <= set(
        failed(mutate("aggregate", lower_median))[1]
    )

    def always_max(req, out):  # ignores the n >= 20 rule
        vals = [s["tl_k2_ms"] / 1000 for s in req["sessions"] if s["tl_k2_ms"] is not None]
        if vals:
            out["tl_k2"] = {**out["tl_k2"], "p90_s": max(vals)}
        return out

    bad = set(failed(mutate("aggregate", always_max))[1])
    assert {"aggregate-20-values-nearest-rank", "aggregate-21-values-nearest-rank"} <= bad
    assert "aggregate-19-values-p90-is-max" not in bad

    def never_max(req, out):  # applies nearest rank also below 20 values
        vals = sorted(s["tl_k2_ms"] / 1000 for s in req["sessions"] if s["tl_k2_ms"] is not None)
        if len(vals) == 19:
            out["tl_k2"] = {**out["tl_k2"], "p90_s": vals[17]}
        return out

    assert "aggregate-19-values-p90-is-max" in failed(mutate("aggregate", never_max))[1]


def test_aggregation_that_counts_undefined_as_zero_is_caught():
    def zeros(req, out):
        vals = sorted((s["tl_k2_ms"] or 0) / 1000 for s in req["sessions"])
        if vals:
            out["tl_k2"] = (
                {**out["tl_k2"], "median_s": vals[len(vals) // 2]} if out["tl_k2"] else out["tl_k2"]
            )
        return out

    assert "aggregate-undefined-excluded" in failed(mutate("aggregate", zeros))[1]


def test_cases_dir_option_and_bad_cases(tmp_path):
    src = eventconf.CASES_DIR / "accept-t_play.json"
    shutil.copy(src, tmp_path / "accept-t_play.json")
    assert eventconf.run_suite(reference, tmp_path)["spec"]["total"] == 1
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"id": "other"}))
    with pytest.raises(ValueError, match="id must equal"):
        eventconf.load_cases(tmp_path)
    bad.write_text(
        json.dumps(
            {
                "id": "bad",
                "kind": "spec",
                "op": "validate",
                "group": "g",
                "source": "s",
                "title": "t",
            }
        )
    )
    with pytest.raises(ValueError, match="covers"):
        eventconf.load_cases(tmp_path)
    with pytest.raises(ValueError, match="no cases"):
        eventconf.load_cases(Path(tmp_path / "empty"))
