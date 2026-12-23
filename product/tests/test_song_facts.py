# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song facts on the focused card and the surprise pick (#860, UID-S3): duet, length, decade, language,
record and last sung under title and artist, and "Überrasch mich" with the right stick or F9. The line fits
at both window sizes in both locales without covering the cover. Libraries are generated synthetic
fixtures; no corpus, media or real lyrics.
"""

import json
import subprocess

import pytest
from usn import libscale

from test_browse import SEED
from test_headless import PROJECT, godot, send, start
from test_songlist import lib, open_songs, quit_clean, songs, wait_ready

PROBE = PROJECT.parent / "tests" / "facts_probe.gd"
SIZE = 25


def probe(tmp_path, root, lang="en", mode="flow", wrap=(), shots=None, size=None):
    args = [*wrap, godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-folder-probe={root}", f"--usn-lang={lang}", f"--usn-mode={mode}"]
    if shots:
        args.append(f"--usn-shots={shots}")
    if size:
        args += ["--resolution", size]
    if not wrap and not shots:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=300)
    line = next((x for x in r.stdout.splitlines() if x.startswith("FACTS ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[len("FACTS "):])


def test_a_row_of_the_list_carries_the_facts_of_its_chart(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    s = wait_ready(p)
    by_path = {e["id"]: e for e in entries}
    for r in s["rows"]:
        e = by_path[r["path"]]
        assert r["decade"] == e["year"] // 10 * 10 and r["language"] == e["language"], r
        assert r["duet"] is False and isinstance(r["length_s"], int) and r["length_s"] > 0, r
        if r["focus"]:
            assert r["facts"]["record"] is None and r["facts"]["last_sung_ms"] is None  # nobody sang it yet
        else:
            assert "facts" not in r  # only the focused row reads its file
    quit_clean(p)


def test_surprise_me_with_the_command_stays_in_the_filter_and_never_repeats_the_focus(tmp_path):
    root, entries = lib(tmp_path, SIZE, SEED)
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    genre = songs(p)["facets"]["genre"][0]
    inside = {e["id"] for e in entries if libscale.fold(e["genre"]) == libscale.fold(genre)}
    assert send(p, cmd="filter", genre=[genre])["ok"] and len(inside) > 2
    seen = set()
    last = next(r["path"] for r in songs(p)["rows"] if r["focus"])
    for _ in range(25):
        assert send(p, cmd="surprise")["ok"]
        now = next(r["path"] for r in songs(p)["rows"] if r["focus"])
        assert now in inside and now != last
        seen.add(now)
        last = now
    assert len(seen) > 2, "the pick varies"
    assert send(p, cmd="filter", genre=["no such genre"])["ok"]
    assert send(p, cmd="surprise") == {"ok": False, "error": "no-surprise"}
    assert songs(p)["no_surprise"] is True
    assert send(p, cmd="filter")["ok"]
    assert songs(p)["no_surprise"] is False  # the next command takes the message away
    quit_clean(p)


@pytest.mark.parametrize("lang", ["en", "de"])
def test_the_stick_and_f9_pick_a_song_and_a_filter_without_one_says_so(tmp_path, lang):
    root, _ = lib(tmp_path, SIZE, SEED)
    out = probe(tmp_path, root, lang)
    start_focus = out["start"]["focus"]
    focuses = [start_focus] + [s["focus"] for s in out["pad"]]
    assert all(a != b for a, b in zip(focuses, focuses[1:])), focuses
    assert len(set(focuses)) > 2
    keys = [out["pad"][-1]["focus"]] + [s["focus"] for s in out["keys"]]
    assert all(a != b for a, b in zip(keys, keys[1:])), keys
    # the facts line of the focused song: length, decade and language, no record yet, nothing as "?"
    line = out["start"]["line"]
    assert not line["duet"] and line["text"], line
    assert "?" not in line["text"] and "Rekord" not in line["text"] and "Record" not in line["text"]
    row = out["start"]["row"]
    secs = int(row["length_s"])
    assert f"{secs // 60}:{secs % 60:02d}" in line["text"] and row["language"] in line["text"]
    assert out["empty"]["no_surprise"] and out["empty"]["notice_visible"] and out["empty"]["notice"]
    assert not out["cleared"]["no_surprise"] and not out["cleared"]["notice_visible"]
    assert out["searched"]["total"] <= 1 or out["searched"]["no_surprise"] is False


def test_the_facts_are_formatted_for_the_two_languages_and_leave_out_what_is_missing(tmp_path):
    root, _ = lib(tmp_path, 8, SEED)
    en = probe(tmp_path, root, "en")["formats"]
    de = probe(tmp_path, root, "de")["formats"]
    assert en["duration"] == ["0:05", "3:42", "61:01"]
    assert en["full"] == {"duet": True, "text": "3:42 · 1990s · English · Record: ANNA 9,850 · last sung: 3 days ago"}
    assert de["full"] == {"duet": True, "text": "3:42 · 1990er · English · Rekord: ANNA 9.850 · zuletzt gesungen: vor 3 Tagen"}
    assert (en["today"]["text"], de["today"]["text"]) == ("last sung: today", "zuletzt gesungen: heute")
    assert (en["yesterday"]["text"], de["yesterday"]["text"]) == ("last sung: yesterday", "zuletzt gesungen: gestern")
    # a missing value is left out, never "?"; a song with nothing shows no line at all
    assert en["empty"] == de["empty"] == {"duet": False, "text": ""}
    assert en["zero_length"]["text"] == ""
    # the calendar day counts, not 24 hours: one second after midnight is today, one before it yesterday
    assert en["after_midnight"]["text"] == "last sung: today"
    assert en["before_midnight"]["text"] == "last sung: yesterday"


@pytest.fixture(scope="module")
def fit(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("facts-fit")
    root, _ = lib(tmp, SIZE, SEED)
    return probe(tmp, root, mode="fit")


def test_the_longest_facts_line_fits_the_caption_and_stays_under_the_cover_at_both_sizes_and_locales(fit):
    rows = fit["fit"]
    assert {(r["locale"], r["res"]) for r in rows} == {(l, s) for l in ("de", "en") for s in ("1280x800", "1920x1080")}
    for r in rows:
        lay = r["layout"]
        assert lay["fits"] and lay["total"] <= lay["room"] and lay["fs"] >= 18, r
        assert r["line_top"] >= r["cover_bottom"], r  # the cover stays whole
        assert r["line_bottom"] <= r["hints_top"] and r["scale"] <= 1.0, r  # above the button hints
        hint = r["hint"]
        assert hint["visible"] and hint["rect"][0] >= 330 and hint["rect"][3] <= 140, r  # beside the title, above the covers
        assert hint["rect"][2] <= r["view_w"] - 70, r
        assert "Mazedonisch" in r["text"] and ("Rekord" in r["text"] if r["locale"] == "de" else "Record" in r["text"])
    assert fit["narrow"]["fits"] is False, "the fit check must fail at a broken width"
