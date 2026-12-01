# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import shutil
import sys

import pytest

from usn import presentconf

REF = [sys.executable, "-m", "usn.presentconf", "reference"]
STUB = r"""
import json, os, sys, time
from usn import presentconf
mode = os.environ.get("MUTANT", "")
req = json.load(sys.stdin)
if mode == "crash": sys.exit(3)
if mode == "timeout": time.sleep(5)
if mode == "json": print("not json"); sys.exit(0)
if mode == "non-utf8-stdout": sys.stdout.buffer.write(b"\xff"); sys.exit(0)
if mode == "shape": print(json.dumps({"valid": "yes"})); sys.exit(0)
if mode == "tol":  # wrong frame tolerance
    req["tolerance_ms"] = float(os.environ["TOL"])
out = presentconf.reference(req)
if mode == "always-valid" and req["op"] == "validate":
    out = {"valid": True, "violations": []}
if mode.startswith("drop-code-"):
    out["violations"] = [v for v in out.get("violations", []) if v["code"] != mode[10:]]
    out["valid"] = not out["violations"]
if mode == "sign" and req["op"] == "tl_k7" and out["verdict"] != "invalid":
    out["offsets_ms"] = [-v for v in out["offsets_ms"]]
if mode == "no-drift" and req["op"] == "tl_k7" and out["verdict"] != "invalid":
    out["slope_ms_per_min"] = 0
if mode == "complete" and out.get("verdict") == "incomplete":
    out["verdict"] = "pass"
print(json.dumps(out))
"""


@pytest.fixture
def stub(tmp_path):
    path = tmp_path / "stub.py"
    path.write_text(STUB)
    return [sys.executable, str(path)]


def _failing(stub, ids):
    """Ids among `ids` the stub implementation fails (one process per case)."""
    cases = presentconf.load_cases(presentconf.CASES_DIR)
    return {i for i in ids if presentconf.check_case(stub, cases[i], 30) is not None}


def _ids(pred):
    cases = presentconf.load_cases(presentconf.CASES_DIR)
    return {cid for cid, c in cases.items() if pred(c)}


def test_reference_passes_every_case():
    report = presentconf.run(REF)
    assert report["ok"], report["failures"]
    assert report["cases"] == report["spec"]["cases"] + report["assumption"]["cases"]
    assert report["spec"]["failed"] == report["assumption"]["failed"] == 0


def test_every_pc_code_has_accepting_and_rejecting_cases():
    cases = presentconf.load_cases(presentconf.CASES_DIR)
    seen = {
        v["code"]
        for c in cases.values()
        if c["request"]["op"] == "validate"
        for v in c["expect"]["violations"]
    }
    assert seen == set(presentconf.CODES)
    valid = [c for c in cases.values() if c["request"]["op"] == "validate" and c["expect"]["valid"]]
    assert len(valid) >= 5


def test_frame_rates_origins_and_tl_k7_scenarios_are_covered():
    cases = presentconf.load_cases(presentconf.CASES_DIR)
    periods = set()
    for c in cases.values():
        first = c["request"]["trace"].split("\n")[0]
        head = json.loads(first) if first.startswith("{") else {}
        if head.get("kind") == "header" and head.get("version") == 0:
            periods.add((head["frame_period_ms"], head["frame_origin_ms"] != 0))
            assert head.get("song_origin_ms") != 0
    assert {(16.667, True), (20.0, True)} <= periods
    k7 = {cid for cid, c in cases.items() if c["request"]["op"] == "tl_k7"}
    for needed in ("zero", "late", "early", "drift-late", "drift-early", "missing"):
        assert any(needed in cid for cid in k7), needed


def test_hand_values_for_one_drift_case_are_in_the_file():
    c = presentconf.load_cases(presentconf.CASES_DIR)["k7-drift-late-50hz"]["expect"]
    assert c["offsets_ms"] == [0, 20, 40, 60]
    assert c["slope_ms_per_min"] == 120
    assert c["accumulated_drift_ms"] == 60


@pytest.mark.parametrize("code", presentconf.CODES)
def test_mutation_dropping_a_code_fails_exactly_its_cases(code, stub, monkeypatch):
    monkeypatch.setenv("MUTANT", f"drop-code-{code}")
    uses = _ids(
        lambda c: (
            c["request"]["op"] == "validate"
            and any(v["code"] == code for v in c["expect"]["violations"])
        )
    )
    assert uses
    assert _failing(stub, uses) == uses


def test_frame_tolerance_mutants_fail_the_boundary_on_both_sides(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "tol")
    monkeypatch.setenv("TOL", "0.6")  # accepts the 0.501 cases
    assert _failing(stub, ["frame-60hz-late-0501", "frame-60hz-early-0501"]) == {
        "frame-60hz-late-0501",
        "frame-60hz-early-0501",
    }
    monkeypatch.setenv("TOL", "0.4")  # rejects the 0.499 cases
    assert _failing(stub, ["frame-60hz-late-0499", "frame-60hz-early-0499"]) == {
        "frame-60hz-late-0499",
        "frame-60hz-early-0499",
    }


def test_mutant_accepting_everything_fails_every_rejecting_case(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "always-valid")
    rejecting = _ids(lambda c: c["request"]["op"] == "validate" and not c["expect"]["valid"])
    assert _failing(stub, rejecting) == rejecting


def test_mutant_wrong_offset_sign_fails_offset_cases(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "sign")
    ids = ["k7-late-50ms", "k7-early-50ms", "k7-drift-late-50hz", "k7-zero-60hz"]
    assert _failing(stub, ids) == set(ids[:3])


def test_mutant_without_drift_fails_drift_cases_only(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "no-drift")
    drift = {"k7-drift-60hz-small", "k7-drift-late-50hz", "k7-drift-early-50hz"}
    assert _failing(stub, [*drift, "k7-zero-50hz", "k7-late-50ms"]) == drift


def test_mutant_hiding_missing_marker_fails(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "complete")
    ids = {"k7-missing-marker", "k7-no-audio"}
    assert _failing(stub, [*ids, "k7-zero-50hz"]) == ids


@pytest.mark.parametrize(
    ("mode", "kind"),
    [
        ("crash", "crash"),
        ("timeout", "timeout"),
        ("json", "invalid-json"),
        ("non-utf8-stdout", "invalid-json"),
        ("shape", "wrong-output"),
    ],
)
def test_distinct_failure_kinds(mode, kind, stub, monkeypatch):
    monkeypatch.setenv("MUTANT", mode)
    cases = presentconf.load_cases(presentconf.CASES_DIR)
    one = {k: cases[k] for k in ("valid-60hz", "k7-zero-60hz")}
    for case in one.values():
        failure = presentconf.check_case(stub, case, 0.5 if mode == "timeout" else 30)
        assert failure is not None
        assert failure["kind"] == kind


def test_wrong_result_is_wrong_output(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "always-valid")
    case = presentconf.load_cases(presentconf.CASES_DIR)["json-malformed-line"]
    assert presentconf.check_case(stub, case, 30)["kind"] == "wrong-output"


def test_missing_command_is_a_crash():
    case = presentconf.load_cases(presentconf.CASES_DIR)["valid-60hz"]
    assert presentconf.check_case(["/nonexistent/usn-presentconf"], case, 5)["kind"] == "crash"


def test_cli_exit_codes_and_determinism(capsys):
    argv = ["run", "--impl", " ".join(REF)]
    assert presentconf.main(argv) == 0
    first = capsys.readouterr().out
    assert presentconf.main(argv) == 0
    assert capsys.readouterr().out == first
    assert json.loads(first)["ok"] is True
    assert presentconf.main(["run", "--impl", "false"]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False
    assert presentconf.main(["run", "--impl", " "]) == 2
    assert presentconf.main(["run", "--impl", "x", "--timeout", "0"]) == 2
    assert presentconf.main(["run", "--impl", "x", "--cases", "/nonexistent"]) == 2


def test_reference_adapter_cli_roundtrip():
    case = presentconf.load_cases(presentconf.CASES_DIR)["valid-60hz"]
    assert presentconf.check_case(REF, case, 30) is None


def test_case_files_stay_inside_case_directory(tmp_path):
    cases = tmp_path / "cases"
    shutil.copytree(presentconf.CASES_DIR, cases)
    outside = tmp_path / "outside.json"
    outside.write_text("x")
    victim = cases / "valid-60hz.json"
    victim.unlink()
    victim.symlink_to(outside)
    with pytest.raises(ValueError, match="outside the case directory"):
        presentconf.load_cases(cases)


@pytest.mark.parametrize(
    "change",
    [
        {"kind": "guess"},
        {"op": "other"},
        {"expect": {"valid": True, "violations": [{"line": 1, "code": "PC-JSON"}]}},
        {"expect": {"valid": False, "violations": [{"line": 1, "code": "PC-NOPE"}]}},
        {"audio_onsets_s": [1.0]},
    ],
)
def test_invalid_case_is_rejected(change, tmp_path):
    cases = tmp_path / "cases"
    shutil.copytree(presentconf.CASES_DIR, cases)
    f = cases / "valid-60hz.json"
    f.write_text(json.dumps({**json.loads(f.read_text()), **change}))
    with pytest.raises(ValueError, match="invalid case"):
        presentconf.load_cases(cases)


def test_empty_case_directory_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="no cases"):
        presentconf.load_cases(tmp_path)


def test_trace_without_final_newline_is_kept():
    trace = presentconf.load_cases(presentconf.CASES_DIR)["json-empty-trace"]["request"]["trace"]
    assert trace == ""
    assert presentconf._trace_text([{"a": 1}], False) == '{"a":1}'
