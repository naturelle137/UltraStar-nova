# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn import libbrowse, libscale
from usn.libbrowse import Browse, sort_entries


def E(path, title=None, artist=None, year=None, language=None):
    return {"path": path, "title": title, "artist": artist, "year": year, "language": language}


def paths(es):
    return [e["path"] for e in es]


def test_sort_fold_articles_missing_stable():
    es = [
        E("a", "The Wall"), E("b", "Zebra"), E("c", "ärger"), E("d", None), E("e", "Apfel"),
        E("f", "arger"), E("g", " "), E("h", "Straße"), E("i", "Strasse"),
    ]  # fmt: skip
    asc = paths(sort_entries(es, "title"))
    assert asc == ["e", "c", "f", "h", "i", "a", "b", "d", "g"]  # ties keep input order
    desc = paths(sort_entries(es, "title", True))
    assert desc == ["b", "a", "h", "i", "c", "f", "e", "d", "g"]  # missing last, ties in order


def test_sort_year_numeric_and_bad_field():
    es = [E("a", year=2000), E("b", year=999), E("c"), E("d", year=True)]
    assert paths(sort_entries(es, "year")) == ["b", "a", "c", "d"]
    with pytest.raises(ValueError):
        sort_entries(es, "genre")


def lst(n=25):
    return [E(f"p{i:02d}", f"{chr(97 + i % 5)}{i:02d}") for i in range(n)]


def test_moves_wrap_and_clamp():
    b = Browse(lst(5), page=3)
    b.up()
    assert b.selected == "p04"
    b.down()
    assert b.selected == "p00"
    b.page_up()
    assert b.selected == "p00"
    b.page_down()
    b.page_down()
    assert b.selected == "p04"
    e = Browse([])
    e.down()
    e.page_up()
    e.jump("a")  # noqa: E702
    assert e.selected is None


def test_jump():
    es = [E("1", "Anna"), E("2", "Bert"), E("3", "Dora"), E("4", "1999"), E("5"), E("6", "Éva")]
    b = Browse(es)
    b.jump("d")
    assert b.selected == "3"
    b.jump("c")  # absent -> next present group
    assert b.selected == "3"
    b.jump("é")
    assert b.selected == "6"
    b.jump("#")
    assert b.selected == "4"
    b.jump("z")  # nothing beyond -> no move
    assert b.selected == "4"
    b.sort("title", True)
    b.jump("c")  # descending: next smaller group
    assert b.selected == "2"


def test_selection_survives_sort_and_update():
    es = lst(10)
    b = Browse(es)
    b.down()
    b.down()  # noqa: E702
    sel = b.selected
    b.sort("title", True)
    assert b.selected == sel
    b.update(list(reversed(es)))
    assert b.selected == sel
    old = paths(b.view)
    i = old.index(sel)
    b.update([e for e in es if e["path"] != sel])
    assert b.selected == old[i + 1]
    last = Browse(es)
    last.up()
    last.update([e for e in es if e["path"] != last.selected])
    assert last.selected == paths(last.view)[-1]
    only = Browse([E("x", "a")])
    only.update([])
    assert only.selected is None


def test_duplicate_path_rejected():
    with pytest.raises(ValueError):
        Browse([E("a"), E("a")])


@pytest.mark.parametrize("size", [500, 5000])
def test_oracle_at_scale(size):
    r = libbrowse._check(size, 1)
    assert r["ok"], r


def test_mutant_detected(monkeypatch):
    monkeypatch.setattr(libbrowse, "sort_entries", lambda e, f="title", d=False: list(e))
    assert not libbrowse._check(500, 1)["ok"]


def test_cli_check_and_list(tmp_path, monkeypatch):
    out = subprocess.run(
        [sys.executable, "-m", "usn.libbrowse", "check", "--sizes", "500"],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert out.returncode == 0 and json.loads(out.stdout)["runs"][0]["ok"]
    lib, work = tmp_path / "lib", tmp_path / "work"
    work.mkdir()
    libscale.write_library(lib, 12, 3)
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    rows = libbrowse.load(lib)
    assert len(rows) == 12 and all(r["year"] and r["language"] for r in rows)
    got = subprocess.run(
        [sys.executable, "-m", "usn.libbrowse", "list", str(lib), "--by", "year"],
        capture_output=True, text=True, check=False, env={**__import__("os").environ},
    )  # fmt: skip
    assert got.returncode == 0
    years = [r["year"] for r in json.loads(got.stdout)]
    assert years == sorted(years)
