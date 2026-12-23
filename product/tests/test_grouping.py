# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Grouping of the song list by artist, genre, language and decade, jumping between groups and the
artist filter (WP-M5-04, ML-C8, PFS-48): the grouped view equals a naive oracle (every song once,
ordered by the folded key, the missing value last), the selection survives a regroup, the artist
filter is the intersection with search and the other facets, and the controller and the keyboard
operate it. Libraries are generated synthetic fixtures; no corpus, media or real lyrics.
"""

import json
import re
import subprocess
from collections import Counter

import pytest
from usn import libscale

from test_browse import SEED, open_library
from test_headless import PROJECT, godot, send
from test_songlist import lib, quit_clean, songs

PROBE = PROJECT.parent / "tests" / "grouping_probe.gd"
BY = ("artist", "genre", "language", "decade")
SIZE = 40
NO_VALUE = 6  # songs whose header lacks genre, language and year


def with_gaps(root, entries, n=NO_VALUE):
    """The last `n` songs lose genre, language and year in their `.txt`; the entries say so. Each gets an
    artist of its own: a song without genre takes the genre of its artist's other songs (#861)."""
    out = []
    for i, e in enumerate(entries):
        if i < len(entries) - n:
            out.append(e)
            continue
        txt = root / e["id"] / "song.txt"
        alone = f"Nobody Else {i}"
        keep = [ln for ln in txt.read_text().splitlines() if not re.match(r"#(GENRE|LANGUAGE|YEAR):", ln)]
        keep = [f"#ARTIST:{alone}" if ln.startswith("#ARTIST:") else ln for ln in keep]
        txt.write_text("\n".join(keep) + "\n")
        out.append({**e, "artist": alone, "genre": None, "language": None, "year": None})
    return out


def key(e, by):
    """Group key of an entry: folded text, decade number, or None (the missing value)."""
    if by == "decade":
        return None if e["year"] is None else e["year"] // 10 * 10
    v = e[by]
    return libscale.fold(v) if v else None


def oracle(entries, by):
    """Every song once: ascending key, the missing value last, the artist and title order inside."""
    return [e["id"] for e in sorted(entries, key=lambda e: (key(e, by) is None, key(e, by) or "", libscale.fold(e["artist"]),
                                                            libscale.fold(e["title"]), e["id"]))]


def walk(p):
    """All rows of the shown list in order. Leaves the focus where it started: walks the whole circle."""
    total = songs(p)["total"]
    out = []
    # to the first song: down wraps at the end
    s = songs(p)
    for _ in range(total - s["focus"]):
        assert send(p, cmd="navigate", dir="down")["ok"]
    while len(out) < total:
        s = songs(p)
        assert s["first"] == len(out), (s["first"], len(out))
        out += [r["path"] for r in s["rows"]]
        for _ in range(len(s["rows"])):
            assert send(p, cmd="navigate", dir="down")["ok"]
    return out


def focused(p):
    return next((r["path"] for r in songs(p)["rows"] if r["focus"]), None)


@pytest.mark.parametrize("size", [SIZE, 500])
def test_every_grouping_lists_every_song_once_in_folded_key_order_with_the_missing_value_last(tmp_path, size):
    root, entries = lib(tmp_path, size, SEED)
    entries = with_gaps(root, entries)
    p, _ = open_library(tmp_path, root)
    assert songs(p)["group"] is None
    for by in BY:
        assert send(p, cmd="group", by=by)["ok"]
        s = songs(p)
        want = oracle(entries, by)
        assert s["total"] == size and s["group"]["by"] == by
        got = walk(p)
        assert got == want, by
        assert sorted(got) == sorted(e["id"] for e in entries), "every song exactly once"
        counts = Counter(key(e, by) for e in entries)
        assert s["group"]["groups"] == len(counts)
        # the sections the core reports are the oracle groups: first song of each group, label and size
        order = []
        for pid in want:
            k = key(next(e for e in entries if e["id"] == pid), by)
            if not order or order[-1] != k:
                order.append(k)
        if by != "artist":  # every song of the library has an artist
            assert order[-1] is None, "the missing value is the last group"
        assert [c for c in order if c is None] == ([None] if by != "artist" else []), "one group without a value"
        assert order[: len(order) - (by != "artist")] == sorted(order[: len(order) - (by != "artist")])
    assert send(p, cmd="group", by="none")["ok"] and songs(p)["group"] is None
    assert walk(p) == [e["path"] for e in sorted(({**e, "path": e["id"]} for e in entries), key=lambda e: (libscale.fold(e["artist"]), libscale.fold(e["title"]), e["id"]))]
    assert send(p, cmd="group", by="mood")["ok"] is False
    assert songs(p)["group"] is None, "a refused command changes nothing"
    quit_clean(p)


def test_a_group_has_a_header_with_its_count_and_page_keys_jump_between_groups(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    entries = with_gaps(root, entries)
    p, _ = open_library(tmp_path, root)
    assert send(p, cmd="group", by="decade")["ok"]
    want = oracle(entries, "decade")
    decades = Counter(key(e, "decade") for e in entries)
    # jump to every group start in turn, forward: ascending decades, then the missing value, then round
    seen = []
    assert send(p, cmd="navigate", dir="down")["ok"] and walk(p)  # any position
    for _ in range(len(decades)):
        assert send(p, cmd="page", dir="down")["ok"]
        s = songs(p)
        g = s["group"]
        first = next(r for r in s["rows"] if r["focus"])
        assert g["at"] == 0 and first["group_start"] == {"label": g["label"], "count": g["count"]}
        k = None if g["label"] is None else int(g["label"])
        assert g["count"] == decades[k] and g["groups"] == len(decades)
        assert focused(p) == next(i for i in want if key(next(e for e in entries if e["id"] == i), "decade") == k)
        seen.append(k)
    assert seen[-1] is None or None in seen
    assert sorted(k for k in seen if k is not None) == [k for k in seen if k is not None] or seen[0] != min(
        k for k in seen if k is not None)  # ascending from the group after the start, wrapping once
    assert set(seen) == set(decades)
    # page up goes back to the group before
    here = songs(p)["group"]["index"]
    assert send(p, cmd="page", dir="up")["ok"]
    assert songs(p)["group"]["index"] == (here - 1) % len(decades)
    # without a grouping the page keys page again
    assert send(p, cmd="group", by="none")["ok"]
    assert send(p, cmd="page", dir="down")["ok"]
    quit_clean(p)


def test_the_selection_survives_a_regroup_a_resort_and_a_search(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    p, _ = open_library(tmp_path, root)
    for _ in range(13):
        assert send(p, cmd="navigate", dir="down")["ok"]
    song = focused(p)
    for by in (*BY, "none", "genre"):
        assert send(p, cmd="group", by=by)["ok"]
        assert focused(p) == song, by
    assert send(p, cmd="sort")["ok"] and focused(p) == song
    title = next(e for e in entries if e["id"] == song)["title"]
    assert send(p, cmd="search", query=title)["ok"]
    assert focused(p) == song
    assert send(p, cmd="search", query="")["ok"] and focused(p) == song
    # the cycle command: none, artist, genre, language, decade, none
    assert send(p, cmd="group", by="none")["ok"]
    cycle = []
    for _ in range(5):
        assert send(p, cmd="group")["ok"]
        g = songs(p)["group"]
        cycle.append(g and g["by"])
    assert cycle == ["artist", "genre", "language", "decade", None]
    quit_clean(p)


def test_the_artist_filter_is_the_intersection_with_search_the_other_facets_and_the_grouping(tmp_path):
    root, entries = lib(tmp_path, 500, SEED)
    p, _ = open_library(tmp_path, root)
    facets = songs(p)["facets"]
    assert facets["artist"] == sorted(facets["artist"], key=libscale.fold)
    assert {libscale.fold(a) for a in facets["artist"]} == {libscale.fold(e["artist"]) for e in entries}
    assert len(facets["artist"]) == len(set(libscale.fold(a) for a in facets["artist"]))
    prolific = Counter(libscale.fold(e["artist"]) for e in entries).most_common(1)[0][0]
    mine = [e for e in entries if libscale.fold(e["artist"]) == prolific]
    name = mine[0]["artist"]
    assert send(p, cmd="filter", artist=[name.upper()])["ok"]  # folded
    assert set(walk(p)) == {e["id"] for e in mine} and songs(p)["filter"]["artist"] == [name.upper()]
    # with another facet: the intersection
    genre = mine[0]["genre"]
    both = {e["id"] for e in mine if libscale.fold(e["genre"]) == libscale.fold(genre)}
    assert send(p, cmd="filter", artist=[name], genre=[genre])["ok"]
    assert set(walk(p)) == both
    # with a search and a grouping
    assert send(p, cmd="filter", artist=[name])["ok"] and send(p, cmd="group", by="genre")["ok"]
    word = mine[0]["title"].split()[0]
    assert send(p, cmd="search", query=word)["ok"]
    hits = {r["path"] for r in songs(p)["rows"]}
    assert mine[0]["id"] in hits and hits <= {e["id"] for e in mine}
    assert songs(p)["group"]["by"] == "genre"
    assert send(p, cmd="search", query="")["ok"]
    # two artists: either; an unknown artist: none
    other = next(e for e in entries if libscale.fold(e["artist"]) != prolific)
    assert send(p, cmd="filter", artist=[name, other["artist"]])["ok"]
    assert songs(p)["total"] == len(mine) + sum(libscale.fold(e["artist"]) == libscale.fold(other["artist"]) for e in entries)
    assert send(p, cmd="filter", artist=["No Such Artist"])["ok"] and songs(p)["total"] == 0
    assert send(p, cmd="filter")["ok"] and songs(p)["total"] == 500
    quit_clean(p)


def test_grouping_is_refused_outside_the_song_list(tmp_path):
    from test_headless import start

    p, _ = start(tmp_path)
    assert send(p, cmd="group", by="artist") == {"ok": False, "error": "not-on-songs-screen"}
    assert send(p, cmd="group", by="mood")["ok"] is False
    quit_clean(p)


def probe(tmp_path, root, mode, locale="en", *extra, wrap=(), kind="flow"):
    args = [*wrap, godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-folder-probe={root}", f"--usn-input={mode}", f"--usn-lang={locale}", f"--usn-mode={kind}", *extra]
    if not wrap:
        args.insert(len(wrap) + 1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=300)
    line = next((x for x in r.stdout.splitlines() if x.startswith("GROUPING ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[9:])


@pytest.mark.parametrize("mode", ["pad", "keys"])
@pytest.mark.parametrize("locale", ["de", "en"])
def test_controller_and_keyboard_group_and_jump_in_both_locales(tmp_path, mode, locale):
    root, entries = lib(tmp_path, SIZE, SEED)
    entries = with_gaps(root, entries)
    out = probe(tmp_path, root, mode, locale)
    start = out["start"]
    assert (start["total"], start["group"], start["label_visible"]) == (SIZE, None, False)
    if mode == "pad":  # R3 opens the filter: the grouping row is first, then 6 facets and "clear all"
        assert out["opened"]["open"] and len(out["opened"]["panel"]) == 8 and out["opened"]["cursor"] == 0
        assert out["opened"]["panel"][0].endswith(("not grouped", "nicht gruppiert"))
    focus = start["focus_path"]
    for by, step in zip(BY, out["steps"], strict=True):
        g = step["group"]
        assert g["by"] == by and step["total"] == SIZE and step["label_visible"] and step["focus_path"] == focus
        assert step["label"].strip() and step["label_width"] <= step["label_room"] and step["label_font"] >= 18
        counts = Counter(key(e, by) for e in entries)
        assert g["groups"] == len(counts)
        # the page key jumps to the first song of the next group; the one back returns to the group before
        j = step["jumped"]
        assert j["group"]["at"] == 0 and j["group"]["index"] == (g["index"] + 1) % g["groups"]
        assert step["back"]["group"]["index"] == g["index"] and step["back"]["group"]["at"] == 0
        focus = step["back"]["focus_path"]
    assert out["artist_values"]["open"] and out["artist_values"]["cursor"] == 0
    assert out["artist_values"]["panel"] == out["artist_values"]["panel"][:8]
    chosen = out["artist_chosen"]["filter"]["artist"]
    assert len(chosen) == 1 and chosen[0] == out["artist_values"]["panel"][0]
    filtered = out["artist_filtered"]
    mine = [e for e in entries if libscale.fold(e["artist"]) == libscale.fold(chosen[0])]
    assert filtered["total"] == len(mine) and filtered["group"]["by"] == "decade" and filtered["filter_line_visible"]
    assert chosen[0] in filtered["filter_line"] and filtered["label_visible"]
    assert out["cycled"]["group"] is None and not out["cycled"]["label_visible"] and out["cycled"]["total"] == len(mine)  # the artist filter stays


def test_the_header_lines_fit_and_do_not_overlap_at_both_window_sizes_in_both_locales(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    long = "Aaa " + "Wolfeschlegelsteinhausenbergerdorff " * 2  # sorts first, far longer than the line
    first = min(entries, key=lambda e: libscale.fold(e["artist"]))
    txt = root / first["id"] / "song.txt"
    txt.write_text(re.sub(r"#ARTIST:.*", f"#ARTIST:{long.strip()}", txt.read_text()))
    out = probe(tmp_path, root, "pad", "en", kind="fit")
    assert out["artist"] == long.strip()
    assert [(r["locale"], r["res"]) for r in out["fit"]] == [(loc, res) for loc in ("de", "en") for res in ("1280x800", "1920x1080")]
    for r in out["fit"]:
        assert r["group"]["by"] == "artist" and r["group"]["count"] >= 1 and r["filter_visible"], r
        assert r["font"] >= 18 and r["width"] <= r["room"], r  # the text fits its line at the smallest font size
        g, f = r["group_rect"], r["filter_rect"]
        assert g[3] <= f[1] or g[1] >= f[3], ("group line overlaps the filter line", r)
        assert g[3] <= r["rows_top"] and f[3] <= r["rows_top"], ("a header line reaches into the list", r)
        assert g[0] >= 0 and g[2] <= r["view"][0], r
    # the check fails at a broken width
    assert out["narrow_fits"] is False
