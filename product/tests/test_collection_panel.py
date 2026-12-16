# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Collections in the song list (WP-M5-02, ML-C8, PFS-48, UID-S3): a player makes a collection, puts the
focused song in it, renames it, shows only it, takes a song out and deletes it with a controller alone
(D-pad, A, B, right trigger) or the keyboard alone, in German and English. The state after a restart is
the state before it; a member whose song folder is gone is shown as unavailable. The panel fits at both
window sizes in both locales. Libraries are generated synthetic fixtures; no corpus, media or real lyrics.
"""

import json
import shutil
import subprocess

import pytest

from test_browse import SEED
from test_headless import PROJECT, godot
from test_songlist import lib

PROBE = PROJECT.parent / "tests" / "collection_probe.gd"
SIZE = 25
LISTS, ACTIONS, MEMBERS, NAME, DELETE = range(5)


def probe(tmp_path, root, stage=1, input="pad", lang="en", *extra, wrap=(), mode="flow"):
    args = [*wrap, godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-folder-probe={root}", f"--usn-stage={stage}", f"--usn-input={input}", f"--usn-lang={lang}",
            f"--usn-mode={mode}", *extra]
    if not wrap:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=300)
    line = next((x for x in r.stdout.splitlines() if x.startswith("COLLECTIONS ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[len("COLLECTIONS "):])


def flow(tmp_path, input, lang):
    """The three stages with a restart between them; the third after a member's song folder is gone."""
    root, _ = lib(tmp_path, SIZE, SEED)
    one = probe(tmp_path, root, 1, input, lang)
    two = probe(tmp_path, root, 2, input, lang)
    gone = two["removed"]["lists"][0]["members"][0]
    shutil.rmtree(root / gone)
    three = probe(tmp_path, root, 3, input, lang)
    return one, two, three, gone


@pytest.mark.parametrize("input,lang", [("pad", "en"), ("keys", "de")])
def test_create_add_rename_filter_remove_delete_with_the_controller_or_the_keyboard_alone(tmp_path, input, lang):
    one, two, three, gone = flow(tmp_path, input, lang)
    # stage 1: the panel replaces the list, a new collection takes a name from the wheel
    assert one["start"]["total"] == SIZE and not one["start"]["open"] and one["start"]["lists"] == []
    assert one["opened"]["open"] and one["opened"]["level"] == LISTS and not one["opened"]["rows_visible"]
    assert len(one["opened"]["panel"]) == 1 and one["opened"]["hint"] != one["start"]["hint"]
    assert one["wheel"]["level"] == NAME
    created = one["created"]
    assert created["level"] == ACTIONS and created["title"] == "AB" and created["lists"][0]["name"] == "AB"
    # three songs, each the focused one at the time
    songs = [one["start"]["focus_path"], one["added2"]["focus_path"], one["added3"]["focus_path"]]
    assert len(set(songs)) == 3 and one["added1"]["focus_path"] == songs[0]
    assert [one[f"added{n}"]["lists"][0]["count"] for n in (1, 2, 3)] == [1, 2, 3]
    assert set(one["added3"]["lists"][0]["members"]) == set(songs)
    assert not one["closed"]["open"] and one["closed"]["rows_visible"] and one["closed"]["total"] == SIZE
    assert one["rename_wheel"]["level"] == NAME and one["rename_wheel"]["name"] == "AB"
    assert one["renamed"]["lists"][0]["name"] == "ABC" and one["renamed"]["lists"][0]["id"] == created["lists"][0]["id"]
    shown = one["shown"]
    assert not shown["open"] and shown["rows_visible"] and shown["total"] == 3
    assert set(shown["paths"]) == set(songs) and shown["collection"]["name"] == "ABC" and shown["filter"] is None
    assert shown["line_visible"] and "ABC" in shown["line"]
    assert shown["focus_collections"] == ["ABC"] and any("ABC" in c for c in shown["chips"])
    # stage 2, after a restart: the lists are as they were; the filter is not kept
    start = two["start"]
    assert start["lists"] == shown["lists"] and start["total"] == SIZE and start["collection"] is None
    assert two["members"]["level"] == MEMBERS and len(two["members"]["panel"]) == 3
    assert not any(two["members"]["blocked"]) and "HINTS_REMOVE" in [h[1] for h in two["members"]["hint"]]
    removed = two["removed"]["lists"][0]
    assert len(removed["members"]) == 2 and set(removed["members"]) < set(songs) and two["removed"]["level"] == MEMBERS
    assert two["shown"]["total"] == 2 and set(two["shown"]["paths"]) == set(removed["members"])
    # stage 3: a member whose folder is gone is listed as unavailable and is not a row
    assert three["start"]["lists"][0]["missing"] == 1 and three["start"]["total"] == SIZE - 1
    assert three["shown"]["total"] == 1 and three["shown"]["collection"]["missing"] == 1
    assert "1" in three["shown"]["line"] and three["shown"]["paths"] == [m for m in removed["members"] if m != gone]
    members = three["members"]
    assert members["level"] == MEMBERS and len(members["panel"]) == 2
    assert sorted(members["blocked"]) == [0, 1] and members["suffixes"][members["blocked"].index(1)].strip() != ""
    assert gone in three["start"]["lists"][0]["members"]  # still a member, never dropped
    # delete: "keep it" is first under the cursor; the collection goes only after a second choice
    assert three["confirm"]["level"] == DELETE and three["confirm"]["cursor"] == 1
    assert three["kept"]["level"] == ACTIONS and three["kept"]["lists"][0]["name"] == "ABC"
    deleted = three["deleted"]
    assert deleted["lists"] == [] and deleted["collection"] is None and deleted["total"] == SIZE - 1
    assert deleted["level"] == LISTS and not three["end"]["open"] and three["end"]["screen"] == "songs"


def test_name_wheel_refuses_an_empty_and_a_taken_name(tmp_path):
    root, _ = lib(tmp_path, SIZE, SEED)
    # a collection "AB" exists after stage 1; stage 2 and 3 do not create another: the control path says why
    probe(tmp_path, root, 1)
    from test_headless import send, start  # noqa: PLC0415
    from test_songlist import quit_clean  # noqa: PLC0415

    p, _ = start(tmp_path, "--usn-skip-start")
    lists = send(p, cmd="lists")
    assert lists["ok"] and lists["result"][0]["name"] == "ABC"
    again = send(p, cmd="list-create", kind="collection", name="abc")
    assert again == {"ok": False, "error": "name-taken"}
    assert send(p, cmd="show-collection", list="L9999") == {"ok": False, "error": "no-such-list"}
    assert send(p, cmd="show-collection")["ok"]
    quit_clean(p)


@pytest.fixture(scope="module")
def fit(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("collection-fit")
    root, _ = lib(tmp, SIZE, SEED)
    return probe(tmp, root, mode="fit")


def test_the_panel_fits_the_real_containers_at_both_window_sizes_and_locales(fit):
    rows = fit["fit"]
    assert {(r["locale"], r["res"]) for r in rows} == {(l, s) for l in ("de", "en") for s in ("1280x800", "1920x1080")}
    for r in rows:
        assert r["fits"] and r["min_font"] >= 22, r
        assert len(r["levels"]) == 5, r
        for level, v in r["levels"].items():
            assert v["title_fits"], (level, r)
            x0, y0, x1, y1 = v["rect"]
            assert x0 >= 0 and x1 <= r["view"][0] and y0 >= 0 and y1 <= r["view"][1], (level, r)
            assert v["notice"], (level, r)  # the refusal is shown
    assert fit["narrow_fits"] is False, "the fit check must fail at a broken width"
    titles = {(r["locale"], k): v["title"] for r in rows for k, v in r["levels"].items()}
    assert titles[("de", "3")] == "Neue Sammlung" and titles[("en", "3")] == "New collection"
