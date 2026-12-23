# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song wishes from phones (issue #833, PFS-57) on the real path: the game with its LAN helper
`usn-wishd`, a guest's HTTP requests, the evening list. The helper is bound to 127.0.0.1 here
(`USN_WISH_BIND`), everything else is the product as installed: setting, helper process, token,
catalogue, wish, evening list.

Needs a built product (product/build.sh): the helper is `product/godot/bin/usn-wishd`."""

import json
import os
import re
import struct
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

import pytest

from test_headless import PROJECT, built, inet_sockets, send, start  # noqa: F401  (built = fixture)
from test_songlist import open_songs, quit_clean, wait_ready



def png(width=4, height=4):
    """A small valid PNG (a blue square)."""
    raw = b"".join(b"\x00" + bytes((40, 90, 200)) * width for _ in range(height))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))  # noqa: E731
    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


PNG = png()
SONGS = [("a", "ABBA", "Dancing Queen"), ("b", "Queen", "Bohemian Rhapsody"), ("c", "Nena", "99 Luftballons")]


@pytest.fixture
def library(tmp_path, monkeypatch):
    root = tmp_path / "songs"
    for d, artist, title in SONGS:
        (root / d).mkdir(parents=True)
        (root / d / "s.txt").write_text(f"#TITLE:{title}\n#ARTIST:{artist}\n#MP3:s.wav\n#COVER:c.png\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n")
        (root / d / "s.wav").write_bytes(bytes(8))
        (root / d / "c.png").write_bytes(PNG)
    monkeypatch.setenv("USN_WISH_BIND", "127.0.0.1")
    monkeypatch.setenv("USN_WISH_PORT", "0")
    return root


def children(pid):
    out = []
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            rest = stat.read_text().rsplit(")", 1)[1].split()
        except OSError:
            continue
        if int(rest[1]) == pid:
            out.append(int(stat.parent.name))
    return out


def listening(pid):
    """Local addresses the process listens on, `ip:port`."""
    inodes = set()
    for fd in Path(f"/proc/{pid}/fd").iterdir():
        m = re.fullmatch(r"socket:\[(\d+)\]", os.readlink(fd)) if fd.is_symlink() else None
        if m:
            inodes.add(m.group(1))
    found = []
    for row in Path("/proc/net/tcp").read_text().splitlines()[1:]:
        f = row.split()
        if f[9] in inodes and f[3] == "0A":
            host, port = f[1].split(":")
            found.append(".".join(str(int(host[i : i + 2], 16)) for i in (6, 4, 2, 0)) + ":" + str(int(port, 16)))
    return found


def wishes(p, until=lambda w: w["status"] == "ready"):
    deadline = time.time() + 15
    while not until(w := send(p, cmd="state")["state"]["wishes"]):
        assert time.time() < deadline, w
        time.sleep(0.05)
    return w


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def evening(p):
    lists = send(p, cmd="lists")["result"]
    ev = next((entry for entry in lists if entry["kind"] == "evening"), None)
    if ev is None:
        return []
    return [m["id"] for m in send(p, cmd="list-members", list=ev["id"])["result"]]


def test_a_guest_wishes_a_song_from_the_phone_and_the_tv_has_it_within_two_seconds(tmp_path, library):
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(library))["ok"]
    open_songs(p)
    wait_ready(p)
    # off by default: no helper, and the game process has no network socket at all
    st = send(p, cmd="state")["state"]
    assert (st["song_wishes"], st["wishes"]["status"]) == (False, "off")
    assert children(p.pid) == [] and inet_sockets(p.pid) == []
    # turned on: a helper process of its own listens on the one address it was bound to, the game does not
    assert send(p, cmd="setting", key="song-wishes", value="on")["ok"]
    w = wishes(p)
    base, token = re.fullmatch(r"(http://127\.0\.0\.1:\d+)/\?k=([a-z2-9]{12})", w["url"]).groups()
    assert inet_sockets(p.pid) == [], "the game process keeps no network API"
    (helper,) = children(p.pid)
    assert listening(helper) == [base.removeprefix("http://")], "bound to one address, not the wildcard"
    # the token is the key to everything
    for target in ("/", "/api/search?q=abba", "/?k=wrong", "/api/cover?i=0&g=1"):
        assert http(base + target)[0] == 403, target
    status, page, headers = http(f"{base}/?k={token}")
    assert status == 200 and b"Songw\xc3\xbcnsche" in page
    assert "default-src 'none'" in headers["Content-Security-Policy"] and headers["Cache-Control"] == "no-store"
    # search as you type over title and artist, with covers
    deadline = time.time() + 10
    while not (found := json.loads(http(f"{base}/api/search?k={token}&q=queen")[1]))["ready"] or found["total"] < 2:
        assert time.time() < deadline, found
        time.sleep(0.05)
    assert sorted(s["t"] for s in found["songs"]) == ["Bohemian Rhapsody", "Dancing Queen"]
    assert all(s["c"] for s in found["songs"])
    queen = next(s for s in found["songs"] if s["t"] == "Dancing Queen")
    status, cover, headers = http(f"{base}/api/cover?k={token}&g={found['g']}&i={queen['i']}")
    assert (status, cover, headers["Content-Type"]) == (200, PNG, "image/png")
    # a wish: on the evening list within two seconds, with the toast data
    body = json.dumps({"i": queen["i"], "g": found["g"], "name": "Eva"}).encode()
    t0 = time.monotonic()
    status, reply, _ = http(f"{base}/api/add?k={token}", body, {"Content-Type": "application/json"})
    assert (status, json.loads(reply)) == (200, {"ok": True, "dup": False})
    while evening(p) != ["a"]:
        assert time.monotonic() - t0 < 2.0, "the TV shows the wish within 2 s"
        time.sleep(0.02)
    last = send(p, cmd="state")["state"]["wishes"]["last"]
    assert last == {"seq": 1, "name": "Eva", "artist": "ABBA", "title": "Dancing Queen"}
    # #834: the QR code is the address, the phone page lists the evening (here: the wished song, nothing sung yet)
    st = send(p, cmd="state")["state"]
    rows = st["wish_qr"]
    assert len(rows) >= 21 and all(len(r) == len(rows) and set(r) <= {"0", "1"} for r in rows)
    assert all(r[:7] == "1111111" for r in rows[:1]), "the finder pattern is in the top left corner"
    assert st["wish_queue"]["now"] is None and [(e["artist"], e["title"]) for e in st["wish_queue"]["next"]] == [("ABBA", "Dancing Queen")]
    assert http(f"{base}/api/queue")[0] == 403
    deadline = time.time() + 5
    while not (queue := json.loads(http(f"{base}/api/queue?k={token}")[1]))["next"]:
        assert time.time() < deadline, queue
        time.sleep(0.05)
    assert queue["now"] is None and queue["total"] == 1
    assert (queue["next"][0]["a"], queue["next"][0]["t"], isinstance(queue["next"][0]["ready"], bool)) == ("ABBA", "Dancing Queen", True)
    assert set(queue["next"][0]) == {"a", "t", "ready"}, "no path, no song id"
    # only a wish writes: the song folder and the library are untouched, other methods and routes do not exist
    assert http(f"{base}/api/add?k={token}", b"{}", {"Content-Type": "text/plain"})[0] == 400
    assert http(f"{base}/nothing?k={token}")[0] == 404
    assert sorted(x.name for x in library.iterdir()) == ["a", "b", "c"]
    # off: the helper ends and the port is closed
    assert send(p, cmd="setting", key="song-wishes", value="off")["ok"]
    assert children(p.pid) == []
    with pytest.raises(urllib.error.URLError):
        http(f"{base}/?k={token}")
    assert json.loads((tmp_path / "cfg" / "settings.json").read_text())["general.song_wishes"] is False
    quit_clean(p)


def test_the_setting_is_kept_and_a_new_evening_has_a_new_token(tmp_path, library):
    urls = []
    for _ in range(2):
        p, _ = start(tmp_path)
        if not urls:
            assert send(p, cmd="setting", key="song-wishes", value="on")["ok"]
        urls.append(wishes(p)["url"])
        assert send(p, cmd="state")["state"]["song_wishes"] is True, "kept after a restart"
        quit_clean(p)
    tokens = [u.rsplit("=", 1)[1] for u in urls]
    assert tokens[0] != tokens[1], "the token is new per evening"
    assert json.loads((tmp_path / "cfg" / "settings.json").read_text())["general.song_wishes"] is True


def test_the_helper_ends_with_the_game_even_when_the_game_is_killed(tmp_path, library):
    p, _ = start(tmp_path)
    assert send(p, cmd="setting", key="song-wishes", value="on")["ok"]
    base = re.match(r"http://[^/]+", wishes(p)["url"]).group(0)
    (helper,) = children(p.pid)
    p.kill()
    p.wait(timeout=10)
    deadline = time.time() + 5
    while Path(f"/proc/{helper}").exists() and time.time() < deadline:
        time.sleep(0.05)
    assert not Path(f"/proc/{helper}").exists(), "no helper left behind"
    with pytest.raises(urllib.error.URLError):
        http(base + "/")


def test_a_helper_that_cannot_run_is_said_in_the_state_and_the_game_goes_on(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WISH_CMD", "/nonexistent/usn-wishd")
    p, _ = start(tmp_path)
    assert send(p, cmd="setting", key="song-wishes", value="on")["ok"]
    w = send(p, cmd="state")["state"]["wishes"]
    assert (w["status"], w["reason"]) == ("failed", "helper-missing")
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    quit_clean(p)
