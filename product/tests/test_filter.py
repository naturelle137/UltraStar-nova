# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Filter of the song list by artist, genre, edition, tag, language and decade (PFS-48, UID-S3): the facet
values come from the index, the result equals the core filter on a generated library, search and
sort work inside a filter, and the choice is operable with controller and keyboard. Libraries
are generated synthetic fixtures; no corpus, media or real lyrics.
"""

import json
import subprocess

from usn import libscale

from test_browse import SEED, open_library
from test_headless import PROJECT, godot, send
from test_songlist import lib, quit_clean, songs

PROBE = PROJECT.parent / "tests" / "filter_probe.gd"
SIZE = 25


def decade(year):
    return year // 10 * 10


def paths(s, p):
    """All rows of the list shown (page by page)."""
    out = []
    while True:
        s = songs(p)
        out += [r["path"] for r in s["rows"]]
        if len(out) >= s["total"]:
            return out
        send(p, cmd="page", dir="down")


def test_facet_values_come_from_the_index_and_the_filter_equals_the_oracle(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    p, _ = open_library(tmp_path, root)
    s = songs(p)
    facets = s["facets"]
    assert sorted(facets["genre"], key=libscale.fold) == facets["genre"]
    assert {libscale.fold(g) for g in facets["genre"]} == {libscale.fold(e["genre"]) for e in entries}
    assert {libscale.fold(g) for g in facets["language"]} == {libscale.fold(e["language"]) for e in entries}
    assert facets["decade"] == sorted({decade(e["year"]) for e in entries})
    assert (facets["edition"], facets["tag"], s["filter"]) == ([], [], None)  # none in this library
    genre, dec = facets["genre"][0], facets["decade"][0]
    want = {e["id"] for e in entries if libscale.fold(e["genre"]) == libscale.fold(genre)}
    both = {e["id"] for e in entries if libscale.fold(e["genre"]) == libscale.fold(genre) and decade(e["year"]) == dec}
    assert send(p, cmd="filter", genre=[genre])["ok"]
    assert set(paths(s, p)) == want and songs(p)["total"] == len(want)
    assert send(p, cmd="filter", genre=[genre.upper()], decade=[dec])["ok"]  # folded, facets combine
    assert set(paths(s, p)) == both and songs(p)["filter"]["decade"] == [dec]
    assert send(p, cmd="filter")["ok"]  # clear restores the full list
    assert songs(p)["filter"] is None and len(paths(s, p)) == SIZE
    quit_clean(p)


def test_a_song_without_genre_is_found_by_the_genre_of_its_artist_and_the_file_stays_as_it_is(tmp_path):
    """#861 on the real path: derived genres are marked, the filter covers them, the song file is not written."""
    root, entries = lib(tmp_path, 40, SEED)
    by_artist = {}
    for e in entries:
        by_artist.setdefault(libscale.fold(e["artist"]), []).append(e)
    stripped = {}
    for group in by_artist.values():
        if len(group) >= 2:  # keep one song with its own genre; the others lose it
            for e in group[1:]:
                txt = next((root / e["id"]).glob("*.txt"))
                lines = txt.read_text(encoding="utf-8").splitlines(keepends=True)
                txt.write_text("".join(x for x in lines if not x.startswith("#GENRE:")), encoding="utf-8")
                stripped[e["id"]] = txt.read_bytes()
    assert stripped, "the fixture needs artists with several songs"
    p, _ = open_library(tmp_path, root)
    s = songs(p)
    rows = {r["path"]: r for r in paths_rows(p)}
    own = {e["id"]: e for e in entries if e["id"] not in stripped}
    for sid in stripped:
        r = rows[sid]
        mates = [own[e["id"]]["genre"] for e in by_artist[libscale.fold(next(x for x in entries if x["id"] == sid)["artist"])] if e["id"] in own]
        assert r["genre_derived"] == "artist" and libscale.fold(r["genre"]) in {libscale.fold(g) for g in mates}, r
    assert all(rows[sid]["genre_derived"] is None for sid in own)
    assert set(s["facets"]["genre_derived"]) <= set(s["facets"]["genre"]) and s["facets"]["genre_derived"]
    genre = rows[next(iter(stripped))]["genre"]
    assert send(p, cmd="filter", genre=[genre])["ok"]
    assert set(stripped) & {r["path"] for r in paths_rows(p)} >= {sid for sid in stripped if libscale.fold(rows[sid]["genre"]) == libscale.fold(genre)}
    assert all((root / sid).glob("*.txt") and next((root / sid).glob("*.txt")).read_bytes() == b for sid, b in stripped.items())
    quit_clean(p)


def paths_rows(p):
    """All rows of the list shown (page by page)."""
    out = []
    while True:
        s = songs(p)
        out += s["rows"]
        if len(out) >= s["total"]:
            return out
        send(p, cmd="page", dir="down")


def test_search_and_sort_work_inside_a_filter(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    p, _ = open_library(tmp_path, root)
    genre = songs(p)["facets"]["genre"][0]
    inside = [e for e in entries if libscale.fold(e["genre"]) == libscale.fold(genre)]
    assert send(p, cmd="filter", genre=[genre])["ok"]
    target = inside[0]
    assert send(p, cmd="search", query=target["title"])["ok"]
    hits = set(paths(None, p))
    assert target["id"] in hits and hits <= {e["id"] for e in inside}
    assert send(p, cmd="sort")["ok"]
    assert set(paths(None, p)) == hits
    assert send(p, cmd="search", query="")["ok"]
    assert songs(p)["total"] == len(inside)
    quit_clean(p)


def test_a_collection_is_one_more_filter_beside_the_facets_search_and_sort(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    p, _ = open_library(tmp_path, root)
    mine = [e for e in entries][:12]
    lid = send(p, cmd="list-create", kind="collection", name="Mine")["result"]["id"]
    for e in mine:
        assert send(p, cmd="list-add", list=lid, song=e["id"])["ok"]
    assert send(p, cmd="show-collection", list=lid)["ok"]
    s = songs(p)
    assert (s["total"], s["collection"], s["filter"]) == (12, {"id": lid, "name": "Mine", "missing": 0}, None)
    assert set(paths(s, p)) == {e["id"] for e in mine}
    # the facet filter works inside the collection: the songs in both
    genre = mine[0]["genre"]
    both = {e["id"] for e in mine if libscale.fold(e["genre"]) == libscale.fold(genre)}
    assert send(p, cmd="filter", genre=[genre])["ok"]
    assert set(paths(s, p)) == both and songs(p)["collection"]["id"] == lid
    # search and sort work inside both
    target = mine[0]
    assert send(p, cmd="search", query=target["title"])["ok"]
    assert target["id"] in set(paths(s, p)) <= both
    assert send(p, cmd="sort")["ok"]
    assert target["id"] in set(paths(s, p)) <= both
    assert send(p, cmd="search", query="")["ok"]
    # showing no collection keeps the facet filter; clearing it shows the whole library
    assert send(p, cmd="show-collection")["ok"]
    assert songs(p)["collection"] is None and songs(p)["total"] == len({e["id"] for e in entries if libscale.fold(e["genre"]) == libscale.fold(genre)})
    assert send(p, cmd="filter")["ok"] and songs(p)["total"] == SIZE
    # an unknown collection is refused and changes nothing
    assert send(p, cmd="show-collection", list="L9999") == {"ok": False, "error": "no-such-list"}
    assert songs(p)["total"] == SIZE
    quit_clean(p)


def probe(tmp_path, root, *extra, window=False):
    args = [godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-folder-probe={root}", *extra]
    if not window:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=120)
    line = next((x for x in r.stdout.splitlines() if x.startswith("FILTER ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[7:])


def test_controller_and_keyboard_operate_the_filter(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    out = probe(tmp_path, root)
    start = out["start"]
    assert (start["total"], start["filter"], start["line_visible"], start["open"]) == (SIZE, None, False, False)
    facets = start["facets"]
    # R3 opens the facets; the panel replaces the list
    assert out["opened"]["open"] and not out["opened"]["rows_visible"] and len(out["opened"]["panel"]) == 8
    assert out["opened"]["panel"][3].endswith(("none in the library", "keine in der Bibliothek"))  # no edition in it
    genre = facets["genre"][0]
    assert out["genre_values"]["panel"] == facets["genre"][:8] and "(1 " in out["genre_values"]["title"]
    # confirm toggles the first genre; the list is the core filter result
    assert out["genre"]["filter"] == {"artist": [], "genre": [genre], "edition": [], "tag": [], "language": [], "decade": [], "mood": []}
    want = {e["id"] for e in entries if libscale.fold(e["genre"]) == libscale.fold(genre)}
    assert out["genre"]["total"] == len(want)
    dec = facets["decade"][0]
    both = {e["id"] for e in entries if libscale.fold(e["genre"]) == libscale.fold(genre) and e["year"] // 10 * 10 == dec}
    assert out["both"]["filter"]["decade"] == [dec] and out["both"]["total"] == len(both)
    assert set(out["both"]["paths"]) <= both
    # closed: the active filter stays visible, the list is back
    closed = out["closed"]
    assert not closed["open"] and closed["rows_visible"] and closed["line_visible"], closed
    assert genre in closed["line"] and str(int(dec)) in closed["line"]
    # search inside the filter
    assert out["searched"]["query"] == "s" and out["searched"]["filter"] == closed["filter"]
    assert out["searched"]["total"] <= closed["total"]
    # F6 opens, typing and sort are ignored while it is open
    ignored = out["ignored"]
    assert out["key_opened"]["open"] and ignored["open"] and ignored["query"] == "" and ignored["total"] == closed["total"]
    # nothing left: the message names the filter, the panel opens on "clear all", confirm clears
    empty = out["empty"]
    assert (empty["total"], empty["message_visible"]) == (0, True) and empty["message"] != start["message"]
    assert out["empty_open"]["open"] and out["empty_open"]["cursor"] == 7  # on "clear all", the last shown row
    assert (out["cleared"]["total"], out["cleared"]["filter"], out["cleared"]["line_visible"]) == (SIZE, None, False)
    assert out["end"]["open"] is False and out["end"]["screen"] == "songs" and out["fits"]
