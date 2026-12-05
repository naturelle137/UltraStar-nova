# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Sort and search of the song list (ML-C7, DR-M15, UID-S3) through the control interface and
through controller and keyboard input. Orders are compared with the oracle of the browse suite
(`usn.libbrowse.oracle_sort`), search results with the DS-Q oracle (`usn.libscale`). Libraries
are generated synthetic fixtures; no corpus, media or real lyrics. No timing is measured.
"""

import json
import shutil
import subprocess
import time

import pytest
from usn import libbrowse, libscale

from test_headless import PROJECT, godot, send, start
from test_songlist import lib, open_songs, quit_clean, songs, wait_ready

PROBE = PROJECT.parent / "tests" / "browse_probe.gd"
SEED = 7


def base(entries):
    """Input order of the product list: by title, then path."""
    return sorted(({**e, "path": e["id"]} for e in entries), key=lambda e: (libscale.fold(e["title"]), e["id"]))


def oracle(entries, field):
    return [e["path"] for e in libbrowse.oracle_sort(base(entries), field, False)]


def view(p):
    """All rows of the shown list, page by page; leaves the focus on the last page."""
    for _ in range(200):
        if songs(p)["first"] == 0:
            break
        send(p, cmd="page", dir="up")
    out = []
    while True:
        s = songs(p)
        out += [r["path"] for r in s["rows"]]
        if len(out) >= s["total"]:
            return out
        send(p, cmd="page", dir="down")
        while songs(p)["first"] < len(out):
            send(p, cmd="page", dir="down")


def focused(p):
    return next((r["path"] for r in songs(p)["rows"] if r["focus"]), None)


def search(p, query):
    assert send(p, cmd="search", query=query) == {"ok": True}
    return songs(p)


def open_library(tmp_path, root, *extra):
    p, log = start(tmp_path, *extra)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    return p, log


def test_orders_equal_the_browse_oracle_and_the_focus_stays_on_the_song(tmp_path):
    root, entries = lib(tmp_path, 25, SEED)
    # "recently added" is the time a song folder appeared: copy them in one by one
    shelf = tmp_path / "shelf"
    shelf.mkdir()
    added = [e["id"] for e in entries[1::2] + entries[0::2]]
    for song in added:
        shutil.copytree(root / song, shelf / song)
        time.sleep(0.02)
    p, _ = open_library(tmp_path, shelf)
    for _ in range(3):
        send(p, cmd="navigate", dir="down")
    song = focused(p)
    for order, want in (("artist", oracle(entries, "artist")), ("title", oracle(entries, "title")), ("recent", added[::-1])):
        s = songs(p)
        assert s["sort"] == order and s["rows"][s["focus"] - s["first"]]["path"] == song, s
        assert view(p) == want, order
        while focused(p) != song:  # back to the song before the order changes
            send(p, cmd="page" if want.index(song) < songs(p)["focus"] - 9 else "navigate", dir="up")
        assert send(p, cmd="sort")["ok"]
    assert songs(p)["sort"] == "artist"
    quit_clean(p)


def test_search_equals_the_oracle_and_sorting_the_hits_equals_the_browse_oracle(tmp_path):
    root, entries = lib(tmp_path, 60, SEED)
    queries = libscale.make_queries({"songs": entries, "size": 60, "seed": SEED}, per_class=3)["queries"]
    p, log = open_library(tmp_path, root)
    checked = set()
    for q in (q for q in queries if q["deterministic"]):
        s = search(p, q["query"])
        assert s["query"] == q["query"] and s["sort"] == "relevance", s
        hits = view(p)
        assert set(q["oracle"]) <= set(hits), (q, hits)
        assert set(q["oracle"]) & set(hits[:10]), (q, hits[:10])  # KPI-06 rule: oracle result in the top 10
        checked.add(q["class"])
    assert checked == set(libscale.DETERMINISTIC)
    # a query with several hits: the focused song stays through every order
    word = max(libscale.WORDS, key=lambda w: sum(e["title"].startswith(w) for e in entries))
    search(p, word)
    ranked = view(p)
    assert len(ranked) > 1
    song = focused(p)
    for order in ("artist", "title", "recent", "relevance"):
        assert send(p, cmd="sort")["ok"]
        assert songs(p)["sort"] == order and focused(p) == song, (order, songs(p))
        if order in ("artist", "title"):
            assert view(p) == oracle([e for e in entries if e["id"] in ranked], order)
        else:
            assert sorted(view(p)) == sorted(ranked)
        while focused(p) != song:
            send(p, cmd="navigate", dir="up")
    assert view(p) == ranked
    s = search(p, "qqqqqq")
    assert (s["status"], s["total"], s["rows"]) == ("ready", 0, [])
    assert send(p, cmd="select") == {"ok": False, "error": "nothing-to-select"}
    assert send(p, cmd="abort")["ok"]  # clears the search, stays on the list
    s = songs(p)
    assert (s["query"], s["total"], send(p, cmd="state")["state"]["screen"]) == ("", 60, "songs")
    quit_clean(p)
    text = log.read_text()
    assert not any(e["title"] in text or e["artist"] in text for e in entries), "no titles in the log"


def test_search_narrows_a_library_of_1000_at_once_without_reading_the_disk(tmp_path):
    root, entries = lib(tmp_path, 1000, SEED)
    p, _ = open_library(tmp_path, root)
    shutil.rmtree(root)  # whatever the search shows now comes from memory
    target = entries[123]
    totals = []
    for n, c in enumerate(target["title"][:12], 1):
        assert send(p, cmd="search", op="type", char=c)["ok"]
        s = songs(p)  # the very next state is already narrowed
        assert s["query"] == target["title"][:n] and s["status"] == "ready"
        totals.append(s["total"])
        shown = {r["path"] for r in s["rows"]}
        assert shown <= {e["id"] for e in entries}
    assert 1 <= totals[-1] < totals[0] < 1000, totals
    assert target["id"] in view(p)
    # a word in the middle of a title is found while it is still being typed
    middle = libscale.fold(target["title"].split()[1])[:3]
    s = search(p, middle)
    assert 0 < s["total"] < 1000
    for _ in range(12):
        assert send(p, cmd="search", op="erase")["ok"]
    assert (songs(p)["query"], songs(p)["total"]) == ("", 1000)
    quit_clean(p)


def test_search_outside_the_song_list_is_refused(tmp_path):
    p, _ = start(tmp_path)
    assert send(p, cmd="search", query="a") == {"ok": False, "error": "not-on-songs-screen"}
    open_songs(p)  # no folder chosen: there is nothing to search
    assert send(p, cmd="search", op="keyboard") == {"ok": False, "error": "nothing-to-search"}
    assert send(p, cmd="search") == {"ok": False, "error": "missing-query"}
    quit_clean(p)


def probe(tmp_path, root, *extra, window=False):
    args = [godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-folder-probe={root}", *extra]
    if not window:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=120)
    line = next((x for x in r.stdout.splitlines() if x.startswith("BROWSE ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[7:])


def test_controller_and_keyboard_sort_and_search(tmp_path):
    root, entries = lib(tmp_path, 25, SEED)
    out = probe(tmp_path, root)
    start_ = out["start"]
    assert (start_["screen"], start_["sort"], start_["total"]) == ("songs", "artist", 25)
    assert start_["focus"] == oracle(entries, "artist")[12]  # RB pages, D-pad moves
    assert [out[k]["sort"] for k in ("by_title", "by_recent")] == ["title", "recent"]
    assert out["by_title"]["focus"] == out["by_recent"]["focus"] == start_["focus"]
    assert out["paged"]["focus"] != start_["focus"]
    assert (out["keyboard"]["query"], out["keyboard"]["cursor"]) == ("s", 18)
    assert (out["typed"]["query"], out["typed"]["cursor"]) == ("si", 8)
    assert out["typed"]["total"] >= 1 and out["typed"]["sort"] == "relevance"
    assert (out["closed"]["cursor"], out["closed"]["query"], out["closed"]["screen"]) == (None, "si", "songs")
    assert out["sorted_hits"]["sort"] == "artist"  # the first order after best match
    assert out["sorted_hits"]["focus"] == out["closed"]["focus"]
    assert (out["cleared"]["query"], out["cleared"]["total"], out["cleared"]["screen"]) == ("", 25, "songs")
    assert (out["no_match"]["query"], out["no_match"]["total"], out["no_match"]["screen"]) == ("zz ", 0, "songs")
    assert (out["erased"]["query"], out["erased"]["total"]) == ("", 25)
    assert out["many"]["total"] >= 10 and out["fits"], out["many"]  # a full page and the search field fit
    assert out["tabbed"]["sort"] != out["erased"]["sort"]
    assert out["rescans"] == [{"new": True, "parsed": 0, "total": 25}] * 2  # Select button, then F5
    assert out["left"] == "menu"


def fjord_library(root):
    """12 songs by the artist `Fjord`, and one each titled `Fjordland` and `Fjord Song`."""
    names = [("Fjord", f"Lantern {i:02d}") for i in range(12)] + [("Willow", "Fjordland"), ("Willow", "Fjord Song")]
    for i, (artist, title) in enumerate(names):
        e = {"id": f"S{i:02d}", "artist": artist, "title": title, "genre": "Pop", "language": "English", "year": 2000}
        (root / e["id"]).mkdir(parents=True)
        (root / e["id"] / "song.txt").write_bytes(libscale._txt(e, SEED))
        (root / e["id"] / "song.wav").write_bytes(b"RIFF")
    return root


def test_title_prefix_matches_stay_beside_a_prolific_artist_and_a_trailing_space_counts(tmp_path):
    p, _ = open_library(tmp_path, fjord_library(tmp_path / "songs"))
    shown = [r["path"] for r in search(p, "Fjord")["rows"]]
    assert {"S12", "S13"} <= set(shown), shown
    assert len([x for x in shown if x < "S12"]) == 8, shown  # the artist keeps the other rows
    s = search(p, "Fjord ")  # a title starting with the word, not the artist of that name
    assert s["query"] == "Fjord " and s["rows"][0]["path"] == "S13", s
    assert "S12" in view(p)  # the longer word is still listed, behind
    assert s["total"] == 14
    quit_clean(p)
