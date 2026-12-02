# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import shlex
import sys
import textwrap

import pytest

from usn import browseconf

ADAPTER = [sys.executable, "-m", "usn.browseconf", "adapter"]

MUTANT = """
import os, sys, json
from usn import browseconf, libbrowse as lb
m = os.environ["MUTANT"]
if m == "sort":  # descending as reversed ascending: breaks stability of equal keys
    orig = lb.sort_entries
    lb.sort_entries = lambda e, f="title", d=False: orig(e, f, False)[::-1] if d else orig(e, f, d)
if m == "wrap":
    lb.Browse.down = lambda s: s._go(min(s._pos() + 1, len(s.view) - 1)) if s.view else None
if m == "page":
    lb.Browse.page_down = lambda s: s._go((s._pos() + s.page) % len(s.view)) if s.view else None
if m == "jump":  # exact group only, no next present group
    orig = lb.Browse.jump
    def jump(s, letter):
        before = s.selected
        orig(s, letter)
        g = lb.group(next(e for e in s.view if e["path"] == s.selected), s.field)
        if g != (lb.libscale.fold(letter[:1]) if letter.isalpha() else "#"):
            s.selected = before
    lb.Browse.jump = jump
if m == "empty":
    lb.Browse.up = lambda s: setattr(s, "selected", "ghost")
if m == "selection":
    orig = lb.Browse.sort
    def sort(s, f, d=False):
        orig(s, f, d)
        s.selected = s.view[0]["path"] if s.view else None
    lb.Browse.sort = sort
print(json.dumps(browseconf.adapt(json.load(sys.stdin))))
"""


@pytest.fixture(scope="module")
def cases():
    return browseconf.load_cases(browseconf.DEFAULT_CASES)


def script(tmp_path, body):
    f = tmp_path / "impl.py"
    f.write_text(textwrap.dedent(body))
    return [sys.executable, str(f)]


def test_reference_adapter_passes_every_case(cases):
    r = browseconf.run(ADAPTER, cases)
    assert [c for c in r["cases"] if c["status"] != "pass"] == []
    assert r["summary"]["spec"]["passed"] > 0 and r["summary"]["assumption"]["passed"] > 0


def test_cases_cover_every_rule_and_name_a_source(cases):
    assert {c["rule"] for c in cases} == set(browseconf.RULES)
    assert all(c["source"].strip() for c in cases)
    spec = {c["id"] for c in cases if c["kind"] == "spec"}
    assert {f"sort-{f}-{d}" for f in browseconf.libbrowse.FIELDS for d in ("asc", "desc")} <= spec


def test_cli_exit_codes_and_deterministic_report(capsys):
    argv = ["run", "--impl", shlex.join(ADAPTER)]
    assert browseconf.main(argv) == 0
    first = capsys.readouterr().out
    assert browseconf.main(argv) == 0
    assert capsys.readouterr().out == first
    assert json.loads(first)["format"] == "usn-browse-conf/1"
    assert browseconf.main(["run", "--impl", "", "--cases", "nope"]) == 2


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ("import sys; sys.exit(3)", "crash"),
        ("import time; time.sleep(5)", "timeout"),
        ("print('not json')", "invalid-json"),
        ("print('[1]')", "invalid-json"),
        ("print('{}')", "wrong-output"),
        ("print('{\"states\": []}')", "wrong-output"),
    ],
)
def test_failure_kinds_are_distinct(tmp_path, cases, body, status):
    r = browseconf.run(script(tmp_path, body), cases[:1], timeout=1)
    assert r["cases"][0]["status"] == status


def test_missing_command_is_a_crash(cases):
    assert browseconf.run(["/nonexistent/usn-impl"], cases[:1])["cases"][0]["status"] == "crash"


@pytest.mark.parametrize("mutant", browseconf.RULES)
def test_mutation_per_rule_group_is_caught(tmp_path, cases, mutant):
    cmd = script(tmp_path, MUTANT)
    env_cmd = [
        sys.executable,
        "-c",
        f"import os; os.environ['MUTANT']={mutant!r}; exec(open({cmd[1]!r}).read())",
    ]
    r = browseconf.run(env_cmd, cases)
    failed = {c["rule"] for c in r["cases"] if c["status"] != "pass"}
    assert mutant in failed


def test_assumptions_advisory_exit(tmp_path, cases, capsys):
    d = tmp_path / "cases"
    d.mkdir()
    spec = next(c for c in cases if c["kind"] == "spec")
    asm = next(c for c in cases if c["kind"] == "assumption")
    wrong = {**asm, "expected": [{"selected": "nope"}] * len(asm["expected"])}
    for c in (spec, wrong):
        (d / f"{c['id']}.json").write_text(json.dumps(c))
    base = ["run", "--impl", shlex.join(ADAPTER), "--cases", str(d)]
    assert browseconf.main(base) == 1
    assert browseconf.main([*base, "--assumptions-advisory"]) == 0
    assert '"assumption"' in capsys.readouterr().out


def test_case_loading_stays_inside_directory(tmp_path, cases):
    d = tmp_path / "cases"
    d.mkdir()
    outside = tmp_path / "x.json"
    outside.write_text(json.dumps(cases[0]))
    (d / f"{cases[0]['id']}.json").symlink_to(outside)
    with pytest.raises(ValueError, match="outside"):
        browseconf.load_cases(d)


def test_malformed_case_is_rejected(tmp_path, cases):
    d = tmp_path / "cases"
    d.mkdir()
    bad = {**cases[0], "kind": "guess"}
    (d / f"{bad['id']}.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="malformed"):
        browseconf.load_cases(d)
