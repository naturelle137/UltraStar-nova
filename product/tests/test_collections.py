# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Collections and singing-evening lists in the product core (ML-C8, DR-M23, WP-M5-01): the
collections conformance suite through the control interface of a headless product, persistence
across a restart and a rescan, a vanished and a renamed song folder, a damaged store file, and a
DS-LIB-SCALE library of 5,000 songs with 50 lists. Generated libraries; no corpus, media or real
lyrics. The only judged time is that the scan with lists finishes (KPI-04/06 figures: measure_search.py).
"""

import json
import shutil
import sys
import time
from pathlib import Path

from usn import collconf, libscale

from collconf_adapter import write_song
from test_headless import send, start
from test_songlist import lib, open_songs, quit_clean

IMPL = [sys.executable, str(Path(__file__).with_name("collconf_adapter.py"))]
STORE = "collections.json"


def open_library(tmp_path, root, *extra, wait=60):
    p, log = start(tmp_path, *extra)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    scanned(p, wait)
    return p, log


def scanned(p, wait=60):
    deadline = time.time() + wait
    while (s := send(p, cmd="state")["state"]["songs"])["status"] in ("scanning", "idle") or s["rescanning"]:
        assert time.time() < deadline, "scan did not finish"
        time.sleep(0.02)
    return s


def rescan(p):
    assert send(p, cmd="rescan")["ok"]
    return scanned(p)


def result(p, **cmd):
    r = send(p, **cmd)
    assert r["ok"], r
    return r["result"]


def create(p, kind, name):
    return result(p, cmd="list-create", kind=kind, name=name)["id"]


def add(p, lst, song, **kw):
    return send(p, cmd="list-add", list=lst, song=song, **kw)


def restart(p, tmp_path, root):
    quit_clean(p)
    return open_library(tmp_path, root)


def test_the_collections_suite_passes_through_the_control_interface():
    report = collconf.run(IMPL, timeout=90)
    assert report["ok"], report["failures"]
    assert report["spec"]["passed"] == report["spec"]["cases"] and report["assumption"]["passed"] == report["assumption"]["cases"]


def test_lists_survive_a_restart_and_the_store_is_written_atomically(tmp_path):
    root, entries = lib(tmp_path, 6)
    ids = sorted(e["id"] for e in entries)
    p, log = open_library(tmp_path, root)
    fav = create(p, "collection", "Favourites")
    evening = create(p, "evening", "Friday")
    for s in ids[:3]:
        assert add(p, fav, s)["ok"]
    for s in (ids[4], ids[2], ids[0]):
        assert add(p, evening, s)["ok"]
    assert send(p, cmd="list-reorder", list=evening, src=0, dst=2)["ok"]
    assert send(p, cmd="list-rename", list=fav, name="Best of")["ok"]
    assert result(p, cmd="lists") == [
        {"id": fav, "name": "Best of", "kind": "collection", "count": 3},
        {"id": evening, "name": "Friday", "kind": "evening", "count": 3},
    ]
    assert send(p, cmd="state")["state"]["collections"] == {"status": "ok", "lists": 2}
    quit_clean(p)
    store = tmp_path / "cfg" / STORE
    assert json.loads(store.read_text())["schema"] == "usn.collections/0"
    assert not (tmp_path / "cfg" / f"{STORE}.tmp").exists()
    p, _ = open_library(tmp_path, root)
    assert [m["id"] for m in result(p, cmd="list-members", list=evening)] == [ids[2], ids[0], ids[4]]
    assert [m["id"] for m in result(p, cmd="list-members", list=fav)] == ids[:3]
    # the ids stay free after a restart: a new list does not reuse a deleted one
    assert send(p, cmd="list-delete", list=fav)["ok"]
    assert create(p, "collection", "Again") not in (fav, evening)
    quit_clean(p)


def test_a_failed_command_changes_nothing(tmp_path):
    root, entries = lib(tmp_path, 3)
    p, _ = open_library(tmp_path, root)
    lst = create(p, "evening", "Night")
    song = entries[0]["id"]
    assert add(p, lst, song)["ok"]
    store = tmp_path / "cfg" / STORE
    before = store.read_bytes()
    for cmd, error in (
        (dict(cmd="list-add", list=lst, song="no such song"), "no-such-song"),
        (dict(cmd="list-add", list=lst, song=song, pos=7), "bad-position"),
        (dict(cmd="list-add", list="L9999", song=song), "no-such-list"),
        (dict(cmd="list-rename", list=lst, name="   "), "name-empty"),
        (dict(cmd="list-create", kind="evening", name="night"), "name-taken"),
        (dict(cmd="list-create", kind="party", name="x"), "bad-kind"),
        (dict(cmd="list-remove", list=lst, song=entries[1]["id"]), "not-member"),
        (dict(cmd="list-reorder", list=lst, src=0, dst=5), "bad-position"),
        (dict(cmd="catalogue-group", by="title"), "bad-facet"),
    ):
        assert send(p, **cmd) == {"ok": False, "error": error}, cmd
    assert store.read_bytes() == before
    assert [m["id"] for m in result(p, cmd="list-members", list=lst)] == [song]
    quit_clean(p)


def test_lists_work_on_every_screen_and_leave_the_song_folder_alone(tmp_path):
    root, entries = lib(tmp_path, 2)
    shelf = sorted(str(f.relative_to(root)) for f in root.rglob("*"))
    p, log = start(tmp_path)
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    assert create(p, "collection", "Before any scan").startswith("L")
    assert send(p, cmd="list-add", list="L0001", song=entries[0]["id"]) == {"ok": False, "error": "no-such-song"}
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    scanned(p)
    assert send(p, cmd="list-add", list="L0001", song=entries[0]["id"])["ok"]
    quit_clean(p)
    assert sorted(str(f.relative_to(root)) for f in root.rglob("*")) == shelf
    # titles and paths stay in the user's own configuration directory, never in the event log
    text = log.read_text()
    assert entries[0]["id"] not in text and entries[0]["title"] not in text
    stored = (tmp_path / "cfg" / STORE).read_text()
    assert not any(e["title"] in stored for e in entries), "titles are not stored"
    assert str(root) not in stored, "the absolute song folder is not stored"
    assert sorted(f.name for f in tmp_path.iterdir() if f.is_file()) == ["events.jsonl"]


def test_a_vanished_song_stays_a_missing_member_and_a_renamed_folder_does_not_follow(tmp_path):
    root, entries = lib(tmp_path, 5)
    ids = sorted(e["id"] for e in entries)
    p, _ = open_library(tmp_path, root)
    fav = create(p, "collection", "Favourites")
    night = create(p, "evening", "Night")
    for s in ids[:3]:
        assert add(p, fav, s)["ok"] and add(p, night, s)["ok"]
    hidden = tmp_path / "away"
    shutil.move(root / ids[0], hidden / ids[0]) if hidden.mkdir() is None else None
    shutil.move(root / ids[1], root / "renamed folder")
    rescan(p)
    want = [{"id": ids[0], "missing": True}, {"id": ids[1], "missing": True}, {"id": ids[2], "missing": False}]
    assert result(p, cmd="list-members", list=fav) == want
    assert result(p, cmd="list-members", list=night) == want  # position kept
    assert result(p, cmd="lists")[0]["count"] == 3, "nothing is dropped"
    assert result(p, cmd="catalogue-filter", facets={}) == sorted([ids[2], ids[3], ids[4], "renamed folder"])
    # the missing marks survive a restart; the song that returns is live again; the renamed one is
    # a new song that is in no list
    p, _ = restart(p, tmp_path, root)
    assert result(p, cmd="list-members", list=fav) == want
    shutil.move(hidden / ids[0], root / ids[0])
    rescan(p)
    assert [m["missing"] for m in result(p, cmd="list-members", list=fav)] == [False, True, False]
    assert "renamed folder" not in [m["id"] for m in result(p, cmd="list-members", list=fav)]
    # a missing member can be removed
    assert send(p, cmd="list-remove", list=fav, song=ids[1])["ok"]
    assert [m["id"] for m in result(p, cmd="list-members", list=fav)] == [ids[0], ids[2]]
    quit_clean(p)


def test_a_song_whose_text_changes_keeps_its_place_and_gets_its_new_facets(tmp_path):
    root, entries = lib(tmp_path, 2)
    p, _ = open_library(tmp_path, root)
    song = entries[0]["id"]
    lst = create(p, "collection", "C")
    assert add(p, lst, song)["ok"]
    write_song(root, {"id": song, "title": "t", "artist": "Zed", "genre": "Polka", "language": "Dutch", "year": 1961})
    rescan(p)
    assert result(p, cmd="catalogue-filter", facets={"genre": "polka", "decade": 1960}) == [song]
    assert {"key": "zed", "ids": [song]} in result(p, cmd="catalogue-group", by="artist")
    assert [m["id"] for m in result(p, cmd="list-members", list=lst)] == [song]
    quit_clean(p)


def test_a_damaged_store_file_is_kept_reported_and_never_replaced(tmp_path):
    root, entries = lib(tmp_path, 3)
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    bad = b'{"schema": "usn.collections/0", "lists": [ broken'
    (cfg / STORE).write_bytes(bad)
    p, log = open_library(tmp_path, root)
    st = send(p, cmd="state")["state"]
    assert st["collections"] == {"status": "damaged", "lists": 0}
    assert st["songs"]["total"] == 3, "the song list does not depend on the lists"
    for cmd in (dict(cmd="lists"), dict(cmd="list-create", kind="collection", name="x"), dict(cmd="catalogue-filter", facets={})):
        assert send(p, **cmd) == {"ok": False, "error": "store-damaged"}, cmd
    rescan(p)
    quit_clean(p)
    assert (cfg / STORE).read_bytes() == bad
    assert sorted(f.name for f in cfg.iterdir() if f.name.startswith("collections")) == [STORE]
    assert '"state":"collections.damaged"' in log.read_text().replace(" ", "")
    # fixing the file (here: removing it) gives a working empty store again
    (cfg / STORE).unlink()
    p, _ = open_library(tmp_path, root)
    assert send(p, cmd="state")["state"]["collections"] == {"status": "ok", "lists": 0}
    assert create(p, "collection", "x")
    quit_clean(p)


def test_5000_songs_with_50_lists_scan_and_answer(tmp_path):
    root = tmp_path / "songs"
    root.mkdir()
    entries = libscale.write_library(root, 5000, 7)["songs"]
    ids = sorted(e["id"] for e in entries)
    p, _ = open_library(tmp_path, root, wait=300)
    started = time.monotonic()
    lists = []
    for n in range(50):
        lists.append(create(p, "evening" if n % 2 else "collection", f"List {n:02}"))
        for i in range(10):
            assert add(p, lists[-1], ids[(n * 97 + i * 13) % 5000])["ok"]
    quit_clean(p)
    built = time.monotonic() - started
    assert len(json.loads((tmp_path / "cfg" / STORE).read_text())["songs"]) == 5000
    # a start with the lists loaded: the scan finishes, every member is live, the commands answer
    start_at = time.monotonic()
    p, _ = open_library(tmp_path, root, wait=300)
    with_lists = time.monotonic() - start_at
    assert send(p, cmd="state")["state"]["collections"] == {"status": "ok", "lists": 50}
    t = time.monotonic()
    assert len(result(p, cmd="lists")) == 50
    members = result(p, cmd="list-members", list=lists[0])
    assert len(members) == 10 and not any(m["missing"] for m in members)
    assert result(p, cmd="catalogue-filter", facets={}) == ids
    answered = time.monotonic() - t
    # one vanished folder of a list: marked in the list, the other 49 lists unchanged
    shutil.rmtree(root / members[0]["id"])
    rescan(p)
    assert sum(m["missing"] for m in result(p, cmd="list-members", list=lists[0])) == 1
    print(f"5000 songs, 50 lists: built in {built:.1f} s, start to listed {with_lists:.1f} s, queries {answered * 1000:.0f} ms")
    quit_clean(p)
