# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import locale
import sys

import pytest

from usn import i18nconf

REF = [sys.executable, "-m", "usn.i18nconf", "reference"]


def test_reference_and_case_coverage():
    report = i18nconf.run(REF)
    assert report["ok"], report
    cases = json.loads(i18nconf.CASES.read_text())
    for loc in ("de", "en"):
        requests = [c["input"] for c in cases if c["input"]["locale"] == loc]
        assert {r["op"] for r in requests} == {"decimal", "percent", "duration", "date", "lookup"}
        assert {r["args"]["count"] for r in requests if r.get("id") == "count"} == {0, 1, 2}
    assert {c["expected"]["code"] for c in cases} == {
        "ok",
        "fallback",
        "missing-id",
        "missing-placeholder",
        "surplus-placeholder",
    }


def test_process_locale_does_not_change_results():
    cases = json.loads(i18nconf.CASES.read_text())
    original = locale.setlocale(locale.LC_ALL)
    try:
        locale.setlocale(locale.LC_ALL, "C")
        baseline = [i18nconf.reference(c["input"]) for c in cases]
        try:
            locale.setlocale(locale.LC_ALL, "de_DE.UTF-8")
        except locale.Error:
            pytest.skip("de_DE.UTF-8 locale unavailable")
        assert locale.localeconv()["decimal_point"] == ","
        assert [i18nconf.reference(c["input"]) for c in cases] == baseline
    finally:
        locale.setlocale(locale.LC_ALL, original)


@pytest.mark.parametrize(
    ("script", "finding"),
    [
        ("raise SystemExit(4)", "crash"),
        ("import time; time.sleep(2)", "timeout"),
        ("print('not json')", "invalid-json"),
        ("print('{}')", "wrong-output"),
    ],
)
def test_faulty_implementations(script, finding):
    case = json.loads(i18nconf.CASES.read_text())[0]
    assert i18nconf.check_case([sys.executable, "-c", script], case, 0.1) == finding


def test_cli_and_invalid_cases(tmp_path, capsys):
    assert i18nconf.main(["run", "--impl", " "]) == 2
    assert json.loads(capsys.readouterr().out)["ok"] is False
    bad = tmp_path / "bad.json"
    bad.write_text("[]")
    assert i18nconf.main(["run", "--impl", "false", "--cases", str(bad)]) == 2
    assert i18nconf.main(["run", "--impl", "false"]) == 1


def test_plural_with_extra_placeholder():
    cats = {
        "de": [
            {
                "id": "x",
                "plural": {"one": "{count} Lied von {name}", "other": "{count} Lieder von {name}"},
            }
        ]
    }
    for count, text in ((1, "1 Lied von A"), (2, "2 Lieder von A")):
        request = {
            "op": "lookup",
            "locale": "de",
            "catalogues": cats,
            "id": "x",
            "args": {"count": count, "name": "A"},
        }
        assert i18nconf.reference(request) == {"code": "ok", "value": text}
