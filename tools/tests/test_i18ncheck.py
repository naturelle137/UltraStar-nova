# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import copy
import json
import subprocess
import sys

import pytest

from usn import i18ncheck

CLEAN = {
    "catalogues": {
        "de": [
            {"id": "menu.play", "text": "Spielen"},
            {"id": "menu.größe", "text": "Größe für {name}"},
            {"id": "songs.count", "plural": {"one": "{count} Lied", "other": "{count} Lieder"}},
        ],
        "en": [
            {"id": "menu.play", "text": "Play"},
            {"id": "menu.größe", "text": "Size for {name}"},
            {"id": "songs.count", "plural": {"one": "{count} song", "other": "{count} songs"}},
        ],
    },
    "strings": [
        {"kind": "user-facing", "id": "menu.play"},
        {"kind": "user-facing", "id": "menu.größe"},
        {"kind": "user-facing", "id": "songs.count"},
        {"kind": "log", "literal": "audio started"},
        {"kind": "song-content", "literal": "Über den Wolken"},
    ],
}
BOTH = ("de", "en")


def mutate(fn):
    data = copy.deepcopy(CLEAN)
    fn(data)
    return data


def codes(data, scope=BOTH):
    return {f["code"] for f in i18ncheck.check(data, scope)}


MUTATIONS = {
    "missing": lambda d: d["catalogues"]["en"].pop(0),
    "unused": lambda d: [
        d["catalogues"][loc].append({"id": "x.old", "text": "alt"}) for loc in BOTH
    ],
    "duplicate": lambda d: d["catalogues"]["en"].append({"id": "menu.play", "text": "Play"}),
    "empty": lambda d: d["catalogues"]["en"][0].update(text="  "),
    "placeholder-mismatch": lambda d: d["catalogues"]["en"][1].update(text="Size"),
    "missing-plural-form": lambda d: d["catalogues"]["en"][2]["plural"].pop("one"),
    "user-facing-literal": lambda d: d["strings"].append({"kind": "user-facing", "literal": "Hi"}),
    "lyrics-in-catalogue": lambda d: d["strings"].append(
        {"kind": "song-content", "id": "menu.play"}
    ),
}


def test_clean_fixture_has_no_findings():
    assert i18ncheck.check(CLEAN, BOTH) == []


@pytest.mark.parametrize("code", MUTATIONS)
def test_mutation_triggers_exactly_its_code(code):
    assert codes(mutate(MUTATIONS[code])) == {code}


def test_scope_limits_judgement():
    data = mutate(MUTATIONS["missing"])
    assert codes(data, ("de",)) == set()
    no_en = mutate(lambda d: d["catalogues"].pop("en"))
    assert codes(no_en, ("de",)) == set()
    assert codes(no_en, BOTH) == {"missing"}


def test_malformed_input():
    with pytest.raises(ValueError):
        i18ncheck.check({"catalogues": {}, "strings": []})
    with pytest.raises(ValueError):
        i18ncheck.check(mutate(lambda d: d["strings"].append({"kind": "x", "id": "a"})))


def test_cli(tmp_path):
    path = tmp_path / "in.json"
    path.write_text(json.dumps(CLEAN), encoding="utf-8")

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "usn.i18ncheck", str(path), *args],
            capture_output=True,
            text=True,
        )

    assert run("--scope", "de,en").returncode == 0
    path.write_text(json.dumps(mutate(MUTATIONS["empty"])), encoding="utf-8")
    result = run("--scope", "de,en")
    assert result.returncode == 1 and "empty" in result.stdout
    assert run("--scope", "").returncode == 2
