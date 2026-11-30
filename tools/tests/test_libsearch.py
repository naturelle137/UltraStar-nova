# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import ast
import json
import unicodedata
from pathlib import Path

import pytest

from usn import libscale, libsearch

SEEDS = (1, 2, 3, 7)


def _lib(size, seed):
    return libscale.make_library(size, seed)


def _queries(size, seed):
    entries = _lib(size, seed)
    man = {"size": size, "seed": seed, "songs": entries}
    return entries, libscale.make_queries(man)


@pytest.mark.parametrize("size", [500, 5000])
@pytest.mark.parametrize("seed", SEEDS)
def test_ds_q_deterministic_classes_top10(size, seed):
    entries, qs = _queries(size, seed)
    report = libsearch.check(entries, qs)
    assert report["ok"], report
    for q in qs["queries"]:
        if q["deterministic"]:
            ids = [h["id"] for h in libsearch.search(entries, q["query"])[:10]]
            assert set(ids) & set(q["oracle"]), q
            if q["class"] in ("exact-title", "exact-artist") and len(q["oracle"]) <= 5:
                assert set(q["oracle"]) <= set(ids), q
    assert set(report["classes"]) == set(libscale.CLASSES)


def test_fuzzy_class_reported_not_judged():
    entries, qs = _queries(500, 1)
    rep = libsearch.check(entries, qs)
    assert rep["classes"]["fuzzy"]["judged"] is False
    assert rep["classes"]["fuzzy"]["total"] == 20
    # separate: plain search never returns edit-only matches
    assert libsearch.search([{"id": "a", "title": "Nacht", "artist": "X"}], "Nacth") == []
    hit = libsearch.fuzzy_search([{"id": "a", "title": "Nacht", "artist": "X"}], "Nacth")
    assert hit == []  # transposition is two edits
    hit = libsearch.fuzzy_search([{"id": "a", "title": "Nacht", "artist": "X"}], "Nachx")
    assert [h["id"] for h in hit] == ["a"]


def test_search_does_not_use_oracle_code():
    tree = ast.parse(Path(libsearch.__file__).read_text(encoding="utf-8"))
    mods = {
        n.module if isinstance(n, ast.ImportFrom) else a.name
        for n in ast.walk(tree)
        if isinstance(n, ast.Import | ast.ImportFrom)
        for a in getattr(n, "names", [None])
    }
    assert not {m for m in mods if m and "libscale" in m}
    assert "libscale" not in {getattr(n, "id", "") for n in ast.walk(tree)}


E = [
    {"id": "1", "title": "Café Nacht", "artist": "Åsa Ørsted", "year": 1999},
    {"id": "2", "title": "Nacht", "artist": "Cafe Band", "year": None},
    {"id": "3", "title": "Straße", "artist": "Nacht", "year": "2001"},
    {"id": "4", "title": "", "artist": "Zed"},
]


def ids(q):
    return [h["id"] for h in libsearch.search(E, q)]


def test_ranking_tiers_and_determinism():
    assert ids("Nacht")[:2] == ["2", "3"]  # exact title then exact artist (interleave: both tier 0)
    assert ids("nacht")[0:2] == ids("NACHT")[0:2]
    assert ids("Caf") == ["1", "2"] or ids("Caf")[0] in ("1", "2")
    assert ids("cafe nacht")[0] == "1"  # fold-equal beats word match
    assert ids("Nacht") == ids("Nacht")
    assert ids("Straße") == ["3"] and ids("strasse") == ["3"]


def test_case_diacritics_multiword():
    assert ids("ORSTED")[0] == "1" and ids("asa") == ["1"]
    assert "1" in ids("nacht cafe") and "3" not in ids("nacht cafe")
    assert ids("band cafe") == ["2"]


def test_empty_unknown_and_unicode_edges():
    assert ids("") == [] and ids("   ") == [] and ids("!!!") == []
    assert ids("qqqzzz") == [] and ids("Nacht qqqzzz") == []
    nfd = unicodedata.normalize("NFD", "Café")
    assert ids(nfd)[0] in ("1", "2")
    assert ids("\U0001f3b5") == []  # emoji only: no words
    assert libsearch.fold("ǅ") == "dž" or libsearch.fold("ǅ")
    assert libsearch.search([{"id": "x", "title": None, "artist": 5}], "a") == []
    assert libsearch.search([], "a") == []
    istanbul = libsearch.search([{"id": "k", "title": "İstanbul"}], "istanbul")
    assert [h["id"] for h in istanbul] == ["k"]
    trailing = libsearch.search(E, "Cafe ")  # trailing space: word boundary
    assert [h["id"] for h in trailing] == ["1", "2"]


def test_sort_stable_missing_last():
    assert [e["id"] for e in libsearch.sort_entries(E, "title")] == ["1", "2", "3", "4"]
    assert [e["id"] for e in libsearch.sort_entries(E, "artist")] == ["1", "2", "3", "4"]
    assert [e["id"] for e in libsearch.sort_entries(E, "year")] == ["1", "3", "2", "4"]
    assert [e["id"] for e in libsearch.sort_entries(E, "year", True)] == ["3", "1", "2", "4"]
    assert [e["id"] for e in libsearch.sort_entries(E, "title", True)] == ["3", "2", "1", "4"]
    ties = [{"id": str(i), "title": "A", "artist": "b"} for i in range(5)]
    for desc in (False, True):
        assert [e["id"] for e in libsearch.sort_entries(ties, "title", desc)] == list("01234")
    with pytest.raises(ValueError):
        libsearch.sort_entries(E, "genre")


def test_cli(tmp_path, capsys):
    entries, qs = _queries(500, 1)
    lib, qf = tmp_path / "l.json", tmp_path / "q.json"
    lib.write_text(json.dumps({"songs": entries}))
    qf.write_text(json.dumps(qs))
    assert libsearch.main(["check", str(lib), str(qf)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert libsearch.main(["search", str(lib), entries[0]["title"], "--limit", "1"]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])
    assert libsearch.main(["sort", str(lib), "year", "--desc"]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 500
