# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import ast
import json
from pathlib import Path

import pytest

from usn import codec, corpus, i18ncheck, readiness, reasontext


def scanner_codes():
    path = Path(__file__).resolve().parents[1] / "src/usn/libindex.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.startswith("LIB-")
        and " " not in node.value
    }


def test_catalogue_covers_source_codes_and_passes_checker():
    data = json.loads(reasontext.CATALOGUE.read_text(encoding="utf-8"))
    offers = set(readiness.BASE_OFFERS) | set().union(*readiness.EXTRA_OFFERS.values())
    expected = readiness.STATES | readiness.REASONS | offers | codec.SEVERITY.keys()
    expected |= corpus.SEVERITY.keys() | scanner_codes()
    for entries in data["catalogues"].values():
        assert expected <= {entry["id"] for entry in entries}
    assert not i18ncheck.check(data, ("de", "en"))
    data["catalogues"]["en"] = data["catalogues"]["en"][1:]
    assert any(f["code"] == "missing" for f in i18ncheck.check(data, ("de", "en")))


def test_fallback_unknown_and_plurals(caplog):
    data = json.loads(reasontext.CATALOGUE.read_text(encoding="utf-8"))
    data["catalogues"]["en"] = []
    assert reasontext.lookup("DECODE", "en", catalogue=data) == reasontext.lookup("DECODE")
    assert reasontext.lookup("unrecognised", "en", catalogue=data) == reasontext.lookup("unknown")
    assert "unrecognised" in caplog.text
    for locale, one, many in (
        ("de", "1 Problem gefunden.", "2 Probleme gefunden."),
        ("en", "1 problem found.", "2 problems found."),
    ):
        assert reasontext.lookup("problem-count", locale, 1) == one
        assert reasontext.lookup("problem-count", locale, 2) == many
        assert reasontext.lookup("problem-count", locale, 0).startswith("0 ")
    with pytest.raises(ValueError):
        reasontext.lookup("problem-count", count=-1)
