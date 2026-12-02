# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known-answer and property tests for usn.listening (VM-05 tooling)."""

import csv
import json
import math

import pytest

from usn import listening as L
from usn.stats import wilson

EXC = ["e1", "e2"]
CANDS = ["cA", "cB"]


def _make(tmp_path, seed=7, **kw):
    ids, key = L.generate(EXC, CANDS, seed, **kw)
    sheet, keyf = tmp_path / "sheet.csv", tmp_path / "key.json"
    L.write_sheet(ids, key, sheet, keyf)
    return ids, key, sheet, keyf


def _fill(sheet, key, fn):
    """fn(item, meta) -> (residual, artefact, suitable) strings."""
    lines = sheet.read_text().splitlines()
    out = [lines[0], lines[1]]
    for r in csv.DictReader(lines[1:]):
        out.append(",".join([r["item"], *fn(r["item"], key["items"][r["item"]])]))
    sheet.write_text("\n".join(out) + "\n")


def _good(item, meta):
    if meta["anchor"]:
        return ("1", "3", "no") if meta["source"] == L.LOW else ("1", "5", "yes")
    return {"cA": ("2", "4", "yes"), "cB": ("4", "2", "no")}[meta["source"]]


def test_same_seed_same_order_other_seed_differs():
    a = L.generate(EXC, CANDS, 7)
    assert a == L.generate(EXC, CANDS, 7)
    assert a[0] != L.generate(EXC, CANDS, 8)[0] or a[1] != L.generate(EXC, CANDS, 8)[1]
    assert len(a[0]) == len(EXC) * (len(CANDS) + 2)
    assert len(L.generate(EXC, CANDS, 7, high_anchor=False)[0]) == len(EXC) * (len(CANDS) + 1)


def test_sheet_reveals_no_identity(tmp_path):
    _, key, sheet, _ = _make(tmp_path)
    text = sheet.read_text()
    for secret in [*CANDS, *EXC, "anchor", "original", "instrumental"]:
        assert secret not in text
    assert key["sha256"] in text  # hash only


def test_roundtrip_known_answers(tmp_path):
    _, key, sheet, keyf = _make(tmp_path)
    _fill(sheet, key, _good)
    r = L.evaluate(sheet, keyf)
    assert r["problems"] == [] and r["session_valid"]
    assert r["threshold"].startswith("no threshold exists (OQ-10)")
    a, b = r["per_candidate"]["cA"], r["per_candidate"]["cB"]
    assert (a["mean_residual"], a["mean_artefact"], a["suitable_share"]) == (2, 4, 1)
    assert (b["mean_residual"], b["mean_artefact"], b["suitable_share"]) == (4, 2, 0)
    assert a["suitable_wilson95"] == list(wilson(2, 2))
    o = r["overall"]
    assert (o["mean_residual"], o["mean_artefact"], o["suitable_share"]) == (3, 3, 0.5)
    assert o["n_suitable"] == 4
    assert o["suitable_wilson95"] == list(wilson(2, 4))
    assert math.isclose(o["suitable_wilson95"][0], 0.15, abs_tol=0.01)
    assert r["anchors"][L.LOW]["failed_items"] == []


def test_altered_key_detected(tmp_path):
    _, _, sheet, keyf = _make(tmp_path)
    k = json.loads(keyf.read_text())
    first = next(iter(k["items"]))
    k["items"][first]["source"] = "cZ"
    keyf.write_text(json.dumps(k))
    with pytest.raises(ValueError, match="altered"):
        L.evaluate(sheet, keyf)


def test_swapped_key_detected(tmp_path):
    first, other = tmp_path / "x", tmp_path / "y"
    first.mkdir()
    other.mkdir()
    _, _, sheet, _ = _make(first)
    _, _, _, other_key = _make(other, seed=99)
    with pytest.raises(ValueError, match="swapped"):
        L.evaluate(sheet, other_key)


def test_problems_listed_not_imputed(tmp_path):
    ids, key, sheet, keyf = _make(tmp_path)
    _fill(sheet, key, _good)
    lines = sheet.read_text().splitlines()
    cand_items = [i for i in ids if not key["items"][i]["anchor"]]
    miss, dup, oor = cand_items[:3]
    out = []
    for ln in lines:
        if ln.startswith(miss + ","):
            ln = f"{miss},,,"
        elif ln.startswith(oor + ","):
            ln = f"{oor},6,x,maybe"
        out.append(ln)
    out.append(lines[2].split(",")[0] + ",1,1,yes")  # duplicate of first row
    dup_item = lines[2].split(",")[0]
    sheet.write_text("\n".join(out) + "\n")
    r = L.evaluate(sheet, keyf)
    p = "\n".join(r["problems"])
    assert f"{miss}: residual missing" in p and f"{miss}: suitable missing" in p
    assert f"{oor}: residual out of range" in p and f"{oor}: suitable invalid" in p
    assert f"{dup_item}: duplicate row" in p
    n_cand = len(cand_items)
    assert r["overall"]["n_residual"] < n_cand  # excluded, not imputed
    dropped = {miss, oor, dup_item} & set(cand_items)
    assert r["overall"]["n_residual"] == n_cand - len(dropped)


def test_missing_row_listed(tmp_path):
    ids, key, sheet, keyf = _make(tmp_path)
    _fill(sheet, key, _good)
    lines = sheet.read_text().splitlines()
    sheet.write_text("\n".join(lines[:-1]) + "\n")
    assert f"{ids[-1]}: row missing" in L.evaluate(sheet, keyf)["problems"]


def test_failed_low_anchor_reported_ratings_kept(tmp_path):
    _, key, sheet, keyf = _make(tmp_path)
    _fill(sheet, key, lambda i, m: ("4", "3", "yes") if m["source"] == L.LOW else _good(i, m))
    r = L.evaluate(sheet, keyf)
    assert not r["session_valid"]
    assert len(r["anchors"][L.LOW]["failed_items"]) == len(EXC)
    assert r["overall"]["n_residual"] == len(EXC) * len(CANDS)  # nothing dropped


def test_no_high_anchor(tmp_path):
    _, key, sheet, keyf = _make(tmp_path, high_anchor=False)
    _fill(sheet, key, _good)
    r = L.evaluate(sheet, keyf)
    assert r["anchors"][L.HIGH]["present"] is False and r["session_valid"]


def test_generate_validation():
    for args in ([[], CANDS], [EXC, []], [["a", "a"], CANDS], [EXC, ["c", "c"]]):
        with pytest.raises(ValueError):
            L.generate(*args, 1)


def test_cli_roundtrip(tmp_path, capsys):
    import sys

    argv = sys.argv
    try:
        sys.argv = [
            "x",
            "generate",
            "--excerpts",
            *EXC,
            "--candidates",
            *CANDS,
            "--seed",
            "3",
            "--out",
            str(tmp_path),
        ]
        assert L.main() == 0
        key = json.loads((tmp_path / "key.json").read_text())
        _fill(tmp_path / "sheet.csv", key, _good)
        sys.argv = [
            "x",
            "evaluate",
            "--sheet",
            str(tmp_path / "sheet.csv"),
            "--key",
            str(tmp_path / "key.json"),
        ]
        capsys.readouterr()
        assert L.main() == 0
        assert json.loads(capsys.readouterr().out)["session_valid"] is True
        (tmp_path / "key.json").write_text("{")
        assert L.main() == 1
    finally:
        sys.argv = argv
