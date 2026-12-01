# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import shutil
import sys

import pytest

from usn import audioconf

REF = [sys.executable, "-m", "usn.audioconf", "reference"]
STUB = r"""
import json, os, sys, time
from usn import audioconf
mode = os.environ.get("MUTANT", "")
text = sys.stdin.read()
if mode == "crash": sys.exit(3)
if mode == "timeout": time.sleep(5)
if mode == "json": print("not json"); sys.exit(0)
if mode == "non-utf8-stdout": sys.stdout.buffer.write(b"\xff"); sys.exit(0)
if mode == "non-utf8-stderr": sys.stderr.buffer.write(b"\xff")
if mode == "missing-format-errors":
    original = audioconf.audiocontract.validate
    audioconf.audiocontract.validate = lambda text: [
        e for e in original(text)
        if "end before end of trace" not in e and "unknown record kind" not in e
    ]
if mode == "shape": print(json.dumps({"valid": "yes"})); sys.exit(0)
out = audioconf.reference(text)
if mode.startswith("drop-"):
    out["violations"] = [v for v in out["violations"] if v["rule"] != mode[5:]]
    out["valid"] = not out["violations"]
print(json.dumps(out))
"""


@pytest.fixture
def stub(tmp_path):
    path = tmp_path / "stub.py"
    path.write_text(STUB)
    return [sys.executable, str(path)]


def test_reference_passes_every_case():
    report = audioconf.run(REF)
    assert report["ok"], report["failures"]
    assert report["spec"] == {"cases": 0, "failed": 0}
    assert report["assumption"] == {"cases": 35, "failed": 0}
    assert report["cases"] == report["spec"]["cases"] + report["assumption"]["cases"]


def test_every_rule_group_has_a_faulty_case_and_valid_cases_cover_features():
    cases = audioconf.load_cases(audioconf.CASES_DIR)
    assert {c["expect"]["rule"] for c in cases.values()} - {None} == set(audioconf.RULES)
    for cid in ("playing", "pause-resume", "offset-change", "xrun-logged", "discontinuity-logged"):
        assert cases[f"valid-{cid}"]["expect"]["valid"]
    for cid, c in cases.items():
        faulty = not c["expect"]["valid"]
        assert faulty == (not cid.startswith("valid-"))
        assert {v["rule"] for v in c["expect"]["violations"]} >= (
            {c["expect"]["rule"]} if faulty else set()
        )


@pytest.mark.parametrize("rule", audioconf.RULES)
def test_mutation_per_rule_group_fails(rule, stub, monkeypatch):
    monkeypatch.setenv("MUTANT", f"drop-{rule}")
    report = audioconf.run(stub)
    assert not report["ok"]
    hit = {cid for cid in report["failures"] if cid.startswith(rule)}
    assert hit, f"no {rule} case failed"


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
    report = audioconf.run(stub, timeout=0.5 if mode == "timeout" else 30)
    assert not report["ok"]
    assert {f["kind"] for f in report["failures"].values()} == {kind}
    assert len(report["failures"]) == report["cases"]


def test_non_utf8_stderr_does_not_change_success(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "non-utf8-stderr")
    assert audioconf.run(stub)["ok"]


def test_mutant_missing_record_errors_fails_both_cases(stub, monkeypatch):
    monkeypatch.setenv("MUTANT", "missing-format-errors")
    report = audioconf.run(stub)
    assert set(report["failures"]) == {"format-early-end", "format-unknown-record"}
    assert report["assumption"]["failed"] == 2
    assert report["spec"]["failed"] == 0


def test_missing_command_is_a_crash():
    report = audioconf.run(["/nonexistent/usn-audioconf"])
    assert {f["kind"] for f in report["failures"].values()} == {"crash"}


def test_cli_exit_codes_and_determinism(capsys):
    argv = ["run", "--impl", " ".join(REF)]
    assert audioconf.main(argv) == 0
    first = capsys.readouterr().out
    assert audioconf.main(argv) == 0
    assert capsys.readouterr().out == first
    assert json.loads(first)["ok"] is True
    assert audioconf.main(["run", "--impl", "false"]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False
    assert audioconf.main(["run", "--impl", " "]) == 2
    assert audioconf.main(["run", "--impl", "x", "--timeout", "0"]) == 2


def test_case_files_stay_inside_case_directory(tmp_path):
    cases = tmp_path / "cases"
    shutil.copytree(audioconf.CASES_DIR, cases)
    outside = tmp_path / "outside.jsonl"
    outside.write_text("x")
    victim = cases / "valid-playing" / "trace.jsonl"
    victim.unlink()
    victim.symlink_to(outside)
    with pytest.raises(ValueError, match="outside the case directory"):
        audioconf.load_cases(cases)


def test_invalid_expectation_is_rejected(tmp_path):
    cases = tmp_path / "cases"
    shutil.copytree(audioconf.CASES_DIR, cases)
    f = cases / "valid-playing" / "expect.json"
    data = json.loads(f.read_text())
    data["kind"] = "guess"
    f.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="expect.json: invalid"):
        audioconf.load_cases(cases)


def test_truncation_case_is_read_byte_exact():
    trace = audioconf.load_cases(audioconf.CASES_DIR)["format-truncated-no-newline"]["trace"]
    assert not trace.endswith("\n")
