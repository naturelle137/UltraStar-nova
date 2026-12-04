# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song covers in the song list (UID-S3, DR-N25): `#COVER` is resolved inside the song folder;
the list shows the image of each visible song and a large one for the focused song, and a
placeholder when there is no readable image. Libraries are generated synthetic fixtures; the
cover images are drawn by the probe at run time. No corpus content, no committed media.
"""

import json
import re
import subprocess

from usn import libscale

from test_headless import PROJECT, built, godot, send, start  # noqa: F401  (built = fixture)
from test_songlist import lib, open_songs, wait_ready

PROBE = PROJECT.parent / "tests" / "covers_probe.gd"
GOOD = ("art.png", "art.jpg", "art-wrong.jpg")  # PNG, JPEG, PNG content under a JPEG name
# case -> (#COVER value, bytes of that file or None for no file); every one shows the placeholder
BAD = {
    "no-header": (None, None),
    "missing": ("gone.png", None),
    "empty": ("empty.png", b""),
    "corrupt": ("bad.png", b"\x89PNG\r\n\x1a\n" + b"not an image" * 8),
    "truncated": ("cut.jpg", b"\xff\xd8\xff\xe0" + bytes(40)),
    "unsupported": ("anim.gif", b"GIF89a" + bytes(32)),
    "outside": ("../outside.png", None),
}


def set_cover(root, song, value):
    txt = root / song / "song.txt"
    text = re.sub(r"(?m)^#COVER:.*\n", "", txt.read_text(encoding="utf-8"))
    txt.write_text(f"#COVER:{value}\n{text}", encoding="utf-8")


def cover_library(tmp_path):
    """Ten songs in list order; returns root and {song id: case}."""
    root, entries = lib(tmp_path, len(GOOD) + len(BAD))
    order = sorted(entries, key=lambda e: (libscale.fold(e["artist"]), libscale.fold(e["title"])))
    cases = dict(zip((e["id"] for e in order), (*GOOD, *BAD), strict=True))
    for song, case in cases.items():
        value, data = BAD.get(case, (case, None))
        if value is not None:
            set_cover(root, song, value)
        if data is not None:
            (root / song / value).write_bytes(data)
    (root / "outside.png").write_bytes(BAD["corrupt"][1])
    return root, cases


def probe(tmp_path, root, *extra, window=False):
    args = [godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-folder-probe={root}", *extra]
    if not window:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=180)
    line = next((x for x in r.stdout.splitlines() if x.startswith("COVERS ")), None)
    assert r.returncode == 0 and line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[7:])


def test_state_exposes_the_cover_file_inside_the_song_folder(tmp_path):
    root, cases = cover_library(tmp_path)
    for song, case in cases.items():
        if case in GOOD:
            (root / song / case).write_bytes(b"content is not checked by the scan")
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    rows = wait_ready(p)["rows"]
    assert [r["path"] for r in rows] == list(cases)
    for r in rows:
        case = cases[r["path"]]
        value = BAD.get(case, (case, None))[0]
        offered = case in GOOD or case in ("corrupt", "truncated", "unsupported")
        assert r["cover"] == (str(root / r["path"] / value) if offered else None), (case, r)
        assert r["valid"] and r["reason"] is None, "a cover never changes readiness"
    # the engine logs the corrupt files it was asked to decode; nothing else may go wrong
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    err = p.stderr.read()
    print(err)
    assert "SCRIPT ERROR" not in err, err


def test_list_shows_covers_and_a_placeholder_for_unreadable_ones(tmp_path):
    root, cases = cover_library(tmp_path)
    out = probe(tmp_path, root)
    assert len(out["views"]) == len(cases) == 10
    for view, (song, case) in zip(out["views"], cases.items(), strict=True):
        assert view["rows"] == {s: c in GOOD for s, c in cases.items()}, view
        assert (view["focused"], view["preview"], view["large"]) == (song, True, case in GOOD), (case, view)
        assert view["large_side"] > 3 * view["row_side"] and view["fits"], view
    keyboard = out["keyboard"]
    assert keyboard["open"] and len(keyboard["rows"]) == 5 and keyboard["preview"] and keyboard["fits"], keyboard
    assert out["screen"] == "play"  # the focused song has no readable cover and is still sung


def test_scrolling_a_library_of_1000_covers_stays_responsive(tmp_path):
    root, entries = lib(tmp_path, 1000)
    for e in entries:
        set_cover(root, e["id"], "art.jpg")
    out = probe(tmp_path, root, "--usn-scroll-probe")
    print("scroll", out["frame_ms"], "textures kept", out["kept"])
    assert out["total"] == 1000 and out["focus"] == 999
    assert all(out["end"]["rows"].values()) and out["end"]["large"], out["end"]
    assert out["kept"] <= 64
    assert out["frame_ms"]["median"] < 50, out["frame_ms"]  # loose bound for shared CI runners
