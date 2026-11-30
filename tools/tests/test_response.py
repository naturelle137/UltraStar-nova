# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers and malformed KPI-04 event streams."""

import json

import pytest

from usn import response


def log(*events):
    return "".join(json.dumps(e) + "\n" for e in events)


def event(kind, t, ident, size=5000, **fields):
    return {"kind": kind, "t_ms": t, "id": ident, "size": size, **fields}


def test_known_answers_and_overlap():
    events = [
        event("file_appeared", 0, "f"),
        event("import_start", 1, "i"),
        event("import_start", 2, "j"),
        event("input", 3, "a", action="SRCH"),
        event("presentation", 103, "a"),
        event("import_end", 104, "i", songs=10, success=True),
        event("input", 104, "b", action="NAV"),
        event("import_end", 105, "j", songs=20, success=True),
        event("presentation", 1105, "b"),
        event("input", 1106, "c", action="NAV"),
        event("presentation", 1107, "c"),
        event("entry_listed", 10000, "f"),
    ]
    r = response.compute(log(*events))["sizes"]["5000"]
    assert r["LIST"]["p90"] == 10 and r["LIST"]["Q"] == "pass" and r["LIST"]["F"] == "n/a"
    assert r["SRCH"]["p95"] == 100 and r["SRCH"]["Q"] == "pass"
    assert r["NAV"]["p95"] == 1001 and r["NAV"]["F"] == "fail"
    assert r["BG.SRCH"]["n"] == 1 and r["BG.NAV"]["n"] == 1
    assert r["IMP"]["runs"][0]["songs_per_min"] == pytest.approx(10 * 60000 / 103)
    assert r["IMP"]["F"] == "n/a" and r["IMP"]["Q"] == "unresolved"


@pytest.mark.parametrize(
    "duration,f,q",
    [(99, "pass", "pass"), (101, "pass", "fail"), (1000, "pass", "fail"), (1001, "fail", "fail")],
)
def test_thresholds(duration, f, q):
    r = response.compute(
        log(event("input", 0, "x", action="SRCH"), event("presentation", duration, "x"))
    )["sizes"]["5000"]["SRCH"]
    assert (r["F"], r["Q"]) == (f, q)


def test_trigger_and_list_limit():
    events = log(
        event("file_appeared", 0, "f", 10000),
        event("input", 1, "x", 10000, action="NAV"),
        event("presentation", 1002, "x", 10000),
        event("entry_listed", 10001, "f", 10000),
    )
    assert response.compute(events)["sizes"]["10000"]["NAV"]["Q"] == "n/a"
    r = response.compute(events, True)["sizes"]["10000"]
    assert r["NAV"]["Q"] == "fail" and r["LIST"]["Q"] == "fail"


@pytest.mark.parametrize(
    "events",
    [
        [event("input", 1, "x", action="NAV")],
        [event("input", 2, "x", action="NAV"), event("presentation", 1, "x")],
        [event("input", 1, "x", action="NAV"), event("input", 2, "x", action="NAV")],
        [event("presentation", 1, "x")],
        [event("import_start", 1, "i"), event("import_end", 1, "i", songs=1, success=True)],
    ],
)
def test_invalid(events):
    with pytest.raises(ValueError):
        response.compute(log(*events))


def test_cli(tmp_path, capsys):
    path = tmp_path / "events.jsonl"
    path.write_text(log(event("input", 0, "a", action="NAV"), event("presentation", 1, "a")))
    assert response.main([str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["sizes"]["5000"]["NAV"]["p95"] == 1
