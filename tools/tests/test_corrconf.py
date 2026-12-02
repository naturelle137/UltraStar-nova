# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import re
import subprocess
import sys

import pytest

from usn import corrconf as cc
from usn import correct

IMPL_OK = [sys.executable, "-m", "usn.corrconf", "adapter"]


def failed(report):
    return {f["id"] for f in report["failures"]}


def kinds(report):
    return {f["kind"] for f in report["failures"]}


def run_mutant(monkeypatch, **patch):
    for name, fn in patch.items():
        monkeypatch.setattr(correct, name, fn)
    return cc.run(None, runner=cc.in_process_runner())


def test_cases_are_wellformed_and_cover_codes_groups_and_both_bases():
    cases = cc.load_cases()
    src = (cc.REPO_ROOT / "tools/src/usn/correct.py").read_text(encoding="utf-8")
    codes = set(re.findall(r'"(RC-COR-[A-Z-]+)', src)) - {"RC-COR-OUTPUT-PATH"}
    assert codes <= cc.covered_codes(cases)
    assert {c["basis"] for c in cases} == set(cc.BASES)
    assert {c["group"] for c in cases} == set(cc.GROUPS)
    ops = {op["op"] for c in cases for op in c["ops"]}
    assert ops == {"create", "apply", "undo", "export", "base"}
    created = {op["operation"] for c in cases for op in c["ops"] if op["op"] == "create"}
    assert created >= {"offset", "gap", "tempo", "import"}
    assert all(c["source"] for c in cases)


def test_rejection_cases_check_base_is_unchanged():
    for c in cc.load_cases():
        if c["group"] == "reject":
            assert c["ops"][-1] == {"op": "base", "expect": {"model": "@model", "song": "@song"}}


def test_reference_adapter_passes_every_case_via_cli():
    p = subprocess.run(
        [sys.executable, "-m", "usn.corrconf", "run"], capture_output=True, text=True, timeout=120
    )
    assert p.returncode == 0, p.stdout
    r = json.loads(p.stdout)
    assert r["ok"] and r["spec"]["cases"] > 0 and r["assumption"]["cases"] > 0
    assert r["spec"]["passed"] == r["spec"]["cases"]
    assert r["assumption"]["passed"] == r["assumption"]["cases"]


def test_report_is_deterministic():
    run = lambda: cc.run(None, runner=cc.in_process_runner())  # noqa: E731
    assert run() == run()


def test_output_path_code_stays_with_the_file_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    (tmp_path / "work").mkdir()
    (tmp_path / "m").write_bytes((cc.MODELS_DIR / "base.json").read_bytes())
    (tmp_path / "s").write_bytes(b"x")
    rc = correct.main(["export", str(tmp_path / "m"), str(tmp_path / "s"), str(tmp_path / "o")])
    assert rc == 1 and "RC-COR-OUTPUT-PATH" in capsys.readouterr().err


# ---- faulty implementations: each failure kind has its own test ---------------------------


def impl(code):
    return [sys.executable, "-c", code]


def one_case(tmp_path, name="offset-forward"):
    d = tmp_path / "cases"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text((cc.CASES_DIR / f"{name}.json").read_text(encoding="utf-8"))
    return d


def run_faulty(tmp_path, code, timeout=30, name="offset-forward"):
    return cc.run(impl(code), one_case(tmp_path, name), timeout)


def test_crash_is_reported(tmp_path):
    r = run_faulty(tmp_path, "import sys; sys.exit(3)")
    assert kinds(r) == {"crash"} and not r["ok"]
    r = cc.run(["/nonexistent/impl"], one_case(tmp_path))
    assert kinds(r) == {"crash"}


def test_timeout_is_reported(tmp_path):
    r = run_faulty(tmp_path, "import time; time.sleep(30)", timeout=0.5)
    assert kinds(r) == {"timeout"}


@pytest.mark.parametrize(
    "code",
    [
        "print('not json')",
        "print('[]')",
        "print('{\"results\": []}')",
        "print('{\"results\": [1, 2]}')",
        'print(\'{"results": [{"ok": 1, "error": "x"}, {}]}\')',
    ],
)
def test_malformed_output_is_reported(tmp_path, code):
    assert kinds(run_faulty(tmp_path, code)) == {"invalid-json"}


def test_wrong_result_is_reported_and_distinct(tmp_path):
    code = (
        "import json,sys;from usn import corrconf as c;q=json.load(sys.stdin);"
        "r=c.run_ops(q['model'],q['song'],q['ops']);"
        "r[0]['ok']['corrected']['gap_s']+=0.01;print(json.dumps({'results':r}))"
    )
    r = run_faulty(tmp_path, code)
    assert kinds(r) == {"wrong-output"} and "gap_s" in r["failures"][0]["detail"]


def test_float_tolerance_accepts_rounding_noise(tmp_path):
    code = (
        "import json,sys;from usn import corrconf as c;q=json.load(sys.stdin);"
        "r=c.run_ops(q['model'],q['song'],q['ops']);"
        "r[0]['ok']['corrected']['gap_s']+=1e-9;print(json.dumps({'results':r}))"
    )
    assert run_faulty(tmp_path, code)["ok"]


def test_error_where_ok_expected_and_vice_versa_are_wrong_output(tmp_path):
    err = "import json;print(json.dumps({'results':[{'error':'RC-COR-VALUE'}]*2}))"
    assert kinds(run_faulty(tmp_path, err)) == {"wrong-output"}
    ok = "import json;print(json.dumps({'results':[{'ok':None}]*2}))"
    assert kinds(run_faulty(tmp_path / "r", ok, name="reject-operation")) == {"wrong-output"}


# ---- mutants of the reference: the suite must catch each defect ---------------------------


def test_mutant_without_identity_check_fails_identity_cases(monkeypatch):
    real = correct.apply
    r = run_mutant(
        monkeypatch,
        apply=lambda base, song, rec: real(
            base,
            song,
            rec | {"identity": correct.identity(base, song)[1], "manual_intervention": True},
        ),
    )  # noqa: E501
    assert {c for c in failed(r) if c.startswith("identity-")} == {
        "identity-other-song", "identity-other-stamp", "identity-other-bytes",
        "identity-undo-other-song", "identity-manual-intervention",
    }  # fmt: skip


def test_mutant_manual_intervention_false_fails(monkeypatch):
    real = correct.create
    r = run_mutant(
        monkeypatch, create=lambda *a, **k: real(*a, **k) | {"manual_intervention": False}
    )
    assert "identity-manual-intervention" in failed(r) and "offset-forward" in failed(r)


def test_mutant_tempo_without_scaling_fails_tempo_cases(monkeypatch):
    real = correct.adjust

    def adjust(model, op, value):
        return real(model, "offset", 0) if op == "tempo" and value != 1 else real(model, op, value)

    r = run_mutant(monkeypatch, adjust=adjust)
    assert {"tempo-double", "tempo-half"} <= failed(r) and "tempo-one" not in failed(r)


def test_mutant_gap_as_offset_fails_gap_cases(monkeypatch):
    real = correct.adjust
    r = run_mutant(monkeypatch, adjust=lambda m, op, v: real(m, "offset" if op == "gap" else op, v))
    assert {"gap-later", "gap-earlier"} <= failed(r) and "gap-same" in failed(r)


def test_mutant_change_counts_fail_import_cases(monkeypatch):
    r = run_mutant(monkeypatch, changes=lambda a, b: dict(notes=0, syllables=0, timing=0))
    assert {"import-lyric", "import-pitch", "import-added", "import-deleted"} <= failed(r)
    assert "import-unchanged" not in failed(r)


def test_mutant_undo_not_byte_exact_fails_undo_cases(monkeypatch):
    # undo mutated at the adapter: re-serialised bytes instead of the original text
    def run_ops(model, song, ops):
        res = cc.run_ops(model, song, ops)
        for op, r in zip(ops, res, strict=True):
            if op["op"] == "undo" and "ok" in r:
                r["ok"]["model"] = json.dumps(json.loads(r["ok"]["model"]))
        return res

    r = cc.run(None, runner=cc.in_process_runner(run_ops))
    assert {c for c in failed(r) if c.startswith("undo-")} == {
        "undo-offset",
        "undo-gap",
        "undo-tempo",
        "undo-import",
    }


def test_mutant_rejection_changes_base_fails_reject_cases():
    def run_ops(model, song, ops):
        res = cc.run_ops(model, song, ops)
        for op, r in zip(ops, res, strict=True):
            if op["op"] == "base":
                r["ok"]["model"] = r["ok"]["model"].replace("prep-v1", "prep-v2")
        return res

    r = cc.run(None, runner=cc.in_process_runner(run_ops))
    assert {c for c in failed(r) if c.startswith("reject-")} >= {"reject-model", "reject-grid"}


def test_mutant_wrong_rejection_code_fails(monkeypatch):
    real = correct.validate

    def validate(model):
        try:
            return real(model)
        except correct.CorrectionError as e:
            if "PAST-END" in str(e):
                correct.fail("RC-COR-NEGATIVE-TIME")
            raise

    r = run_mutant(monkeypatch, validate=validate)
    assert {"reject-past-end", "reject-import-past-end"} <= failed(r)


def test_mutant_accepting_past_end_fails_reject_cases(monkeypatch):
    real = correct.validate

    def validate(model):
        model["timing"]["end_s"], end = None, model["timing"]["end_s"]
        out = real(model)
        model["timing"]["end_s"] = end
        return out

    r = run_mutant(monkeypatch, validate=validate)
    assert {"reject-past-end", "reject-import-past-end"} <= failed(r)


# ---- case loading --------------------------------------------------------------------------


def test_load_cases_refuses_symlinks_and_bad_cases(tmp_path):
    d = tmp_path / "cases"
    d.mkdir(exist_ok=True)
    (tmp_path / "evil.json").write_text("{}")
    (d / "evil.json").symlink_to(tmp_path / "evil.json")
    with pytest.raises(cc.CaseError, match="outside"):
        cc.load_cases(d)
    (d / "evil.json").unlink()
    good = json.loads((cc.CASES_DIR / "offset-forward.json").read_text(encoding="utf-8"))
    for key, bad in (("model", "nope"), ("group", "x"), ("source", "")):
        (d / "offset-forward.json").write_text(json.dumps({**good, key: bad}))
        with pytest.raises(cc.CaseError):
            cc.load_cases(d)
