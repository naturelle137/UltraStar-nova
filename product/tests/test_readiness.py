# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Readiness in the song list (DR-IF03, DR-N25, UID-S3): songs that cannot be played are marked,
choosing one shows the reason instead of loading it. Verdicts are compared with the oracle of the
readiness suite (reference adapter of `usn.readyconf`). Libraries are generated synthetic fixtures
with broken songs; no corpus, media or real lyrics. No timing is measured.
"""

import json
import re
import subprocess

from usn import eventlog, readyconf

from test_headless import PROJECT, built, godot, read_po, send, start  # noqa: F401  (built = fixture)
from test_songlist import lib, open_songs, quit_clean, songs, wait_ready, wait_screen

PROBE = PROJECT.parent / "tests" / "readiness_probe.gd"


def header(root, song, name, value):
    """Replace the header `name` of a generated song file; `value` None drops the line."""
    txt = root / song / "song.txt"
    line = "" if value is None else f"#{name}:{value}\n"
    new, n = re.subn(rf"(?m)^#{name}:.*\n", line, txt.read_text(encoding="utf-8"))
    assert n == 1, (song, name)
    txt.write_text(new, encoding="utf-8")


# fault -> (how the fixture breaks, catalogue id of the reason shown)
FAULTS = {
    "missing-audio": (lambda root, s: (root / s / "song.wav").unlink(), "LIB-AUDIO-MISSING"),
    "empty-audio": (lambda root, s: (root / s / "song.wav").write_bytes(b""), "LIB-AUDIO-EMPTY"),
    "invalid-header": (lambda root, s: header(root, s, "BPM", "fast"), "RC-TXT-HDR-BPM-INVALID"),
    "missing-header": (lambda root, s: header(root, s, "BPM", None), "RC-TXT-HDR-BPM-MISSING"),
}


def broken_library(tmp_path, n=10):
    """Generated songs, one broken per fault; returns root, all song ids and {id: reason}."""
    root, entries = lib(tmp_path, n)
    broken = {}
    for i, e in enumerate(entries):
        header(root, e["id"], "TITLE", f"Quiet {e['title']} {i}")  # one query hits every song
    for e, (damage, reason) in zip(entries[1:8:2], FAULTS.values(), strict=True):
        damage(root, e["id"])
        broken[e["id"]] = reason
    return root, [e["id"] for e in entries], broken


def oracle(valid):
    """Verdict of the readiness suite's reference for a discovered classic song (RDY-15)."""
    request = {"events": [{"op": "discover_classic", "valid": valid}]}
    obs = readyconf.RefAdapter().respond(request)["observations"][0]
    return {k: obs[k] for k in ("state", "reason", "offers")}


def walk(p, total):
    """The state with each song focused, top to bottom."""
    for i in range(total):
        s = songs(p)
        assert s["focus"] == i
        yield s, s["rows"][i - s["first"]]
        if i < total - 1:
            assert send(p, cmd="navigate", dir="down")["ok"]


def test_state_reports_the_oracle_readiness_of_the_focused_song(tmp_path):
    root, ids, broken = broken_library(tmp_path)
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    seen, picked = set(), []
    for s, row in walk(p, len(ids)):
        song = row["path"]
        ok = song not in broken
        seen.add(song)
        got = {k: s["readiness"][k] for k in ("state", "reason", "offers")}
        assert got == oracle(ok), (song, s["readiness"])
        assert (row["valid"], row["reason"], s["refused"]) == (ok, broken.get(song), None), row
        reply = send(p, cmd="select")
        st = send(p, cmd="state")["state"]
        if ok:  # ready songs are unaffected: chosen as before
            assert reply == {"ok": True} and st["songs"]["refused"] is None
            picked.append(st["selected_song"])
            wait_screen(p, "play")
            assert send(p, cmd="abort")["ok"]
        else:  # the reason is shown instead; nothing is chosen or loaded
            assert reply == {"ok": False, "error": "song-invalid"}
            assert (st["songs"]["refused"]["path"], st["songs"]["refused"]["reason"]) == (song, broken[song])
            assert st["selected_song"] == (picked[-1] if picked else None)
            assert (st["screen"], st["playing"], st["song"]) == ("songs", False, None)
    assert seen == set(ids) and len(picked) == len(ids) - len(broken)
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    assert [e["song"] for e in events if e["kind"] == "t_sel"] == picked


def test_cancel_and_moving_take_the_reason_away(tmp_path):
    root, ids, broken = broken_library(tmp_path)
    p, _ = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    next(s for s, row in walk(p, len(ids)) if row["path"] in broken)
    for undo in ({"cmd": "abort"}, {"cmd": "sort"}, {"cmd": "search", "op": "keyboard"}):
        assert send(p, cmd="select") == {"ok": False, "error": "song-invalid"}
        assert songs(p)["refused"] is not None  # asking for the state keeps it
        assert send(p, **undo)["ok"]
        st = send(p, cmd="state")["state"]
        assert (st["screen"], st["songs"]["refused"]) == ("songs", None), undo
    send(p, cmd="abort")  # closes the keyboard
    assert send(p, cmd="abort")["ok"]
    st = send(p, cmd="state")["state"]
    assert (st["screen"], st["songs"]["readiness"]) == ("menu", None)
    quit_clean(p)


def probe(tmp_path, root, *extra, window=False):
    args = [godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-folder-probe={root}", *extra]
    if not window:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=120)
    line = next((x for x in r.stdout.splitlines() if x.startswith("READY ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[6:])


def test_view_marks_songs_and_shows_the_catalogue_reason(tmp_path):
    root, ids, broken = broken_library(tmp_path)
    for locale in ("de", "en"):
        cat = {e["id"]: e["text"] for e in read_po(PROJECT / "i18n" / f"{locale}.po")}
        out = probe(tmp_path, root, f"--usn-locale-probe={locale}")
        listed = out["listed"]
        assert (listed["rows"], len(listed["marked"]), listed["notice"]) == (len(ids), len(broken), "")
        for reason in broken.values():
            assert any(cat[reason] in row for row in listed["marked"]), (locale, reason)
        prefix, middle = cat["SONGS_REFUSED"].split("%s")[:2]
        shown = [v["notice"] for v in out["refused"]]
        assert len(shown) == len(broken)
        assert all(n.startswith(prefix) and middle in n for n in shown), shown
        assert sorted(n.rsplit(middle, 1)[1] for n in shown) == sorted(cat[r] for r in broken.values())
        assert all(v["screen"] == "songs" and v["chosen"] == "" and v["fits"] for v in out["refused"]), out
        assert (out["dismissed"]["notice"], out["dismissed"]["screen"]) == ("", "songs")
        assert out["picked"]["chosen"] and out["picked"]["notice"] == ""
        assert listed["fits"] and out["picked"]["fits"], out
        full = out["searched"]
        assert full["rows"] == len(ids) == 10 and full["notice"].startswith(prefix) and full["fits"], full
