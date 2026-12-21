# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Correction path of a prepared song (WP-M4-08, ML-A7, SP-F8, ADR-0020): export the prepared song as
a classic .txt beside its audio file, edit it, and the normal scan lists it as a classic song in
place of the auto entry; it is scored by its notes (no contour) and is a manual intervention
(KPI-G20). A re-import that does not match its export identity is a plain classic import. Synthetic
tones and a stub worker; no corpus, no lyrics.
"""

import json
import re
import subprocess

import pytest
from test_auto_library import row, runs, stub_worker, tone
from test_headless import send, start
from test_prepare import wait_verdict
from test_songlist import open_songs, prepare_focused, quit_clean, songs, wait_ready, wait_screen
from usn import codec

HEX = re.compile(rb"^#USNOVA-EXPORT:[0-9a-f]{64}$", re.M)


@pytest.fixture(autouse=True)
def hermetic(monkeypatch):
    monkeypatch.delenv("USN_MODEL_DIR", raising=False)


def sine(path, hz):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
         f"sine=frequency={hz}:duration=1", str(path)],
        check=True,
    )


def library(tmp_path, monkeypatch, *folders):
    """A song folder per name, each with one tagged FLAC; the game writes no song files itself."""
    stub_worker(tmp_path, monkeypatch)
    root = tmp_path / "songs"
    for name in folders:
        (root / name).mkdir(parents=True)
        tone(root / name / "song.flac", name.title(), "The Fixtures")
    (tmp_path / "cfg").mkdir()
    (tmp_path / "cfg" / "settings.json").write_text(json.dumps({"library.write_song_files": False}))
    return root


def open_library(tmp_path, root, *args):
    p, _ = start(tmp_path, *args)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    return p


def prepare(p, path):
    assert send(p, cmd="search", query="")["ok"]
    while not row(p, path)["focus"]:
        assert send(p, cmd="navigate", dir="down")["ok"]
    prepare_focused(p)
    assert wait_verdict(p)[0]["state"] == "playable-reduced"


def rescan(p):
    assert send(p, cmd="rescan")["ok"]
    return wait_ready(p)


def listed(p):
    return {r["path"]: r for r in songs(p)["rows"]}


def test_export_edit_reimport_scores_as_a_classic_song(tmp_path, monkeypatch):
    root = library(tmp_path, monkeypatch, "alpha")
    mic = tmp_path / "mic.wav"
    sine(mic, 349.228)  # pitch 5, the pitch the edit gives the note
    p = open_library(tmp_path, root, f"--usn-mic={mic}")
    prepare(p, "alpha/song.flac")
    prepared = row(p, "alpha/song.flac")
    assert prepared["exportable"] and prepared["contour"] and not prepared["manual_intervention"]
    assert sorted(f.name for f in (root / "alpha").iterdir()) == ["song.flac"], "preparation writes nothing"

    # the explicit action writes <audio stem>.txt beside the audio file, nothing else
    assert send(p, cmd="export")["ok"]
    state = songs(p)["export"]
    assert state == {"ok": True, "file": "song.txt", "reason": None}
    assert sorted(f.name for f in (root / "alpha").iterdir()) == ["song.flac", "song.txt"]
    text = (root / "alpha" / "song.txt").read_bytes()
    assert HEX.search(text) and b"#AUDIO:song.flac" in text and b"USNOVA-GENERATED" not in text
    # the classic codec reads it without a chain error (KPI-16) and finds the prepared notes
    parsed = codec.parse(text)
    assert parsed.status == "ok", [r.as_dict() for r in parsed.reasons]
    assert parsed.model["media"]["audio"] == "song.flac"
    notes = parsed.model["voices"][0]["lines"][0]["notes"]
    assert [n["pitch"] for n in notes] == [60]

    # the normal scan lists it as the classic song of the folder; the auto entry is gone
    rescan(p)
    rows = listed(p)
    assert "alpha/song.flac" not in rows
    song = rows["alpha"]
    assert (song["valid"], song["audio_only"], song["contour"], song["state"]) == (True, False, False, "classic-valid")
    assert song["manual_intervention"] is True
    assert song["correction"] == {"identity": "match", "changes": {"notes": 0, "syllables": 0, "timing": 0}}
    assert songs(p)["export"] is None, "the result is shown until the next command"

    # edit one note in an external editor: pitch 0 -> 5
    edited = text.replace(b": 0 4 0 la", b": 0 4 5 la")
    assert edited != text
    (root / "alpha" / "song.txt").write_bytes(edited)
    rescan(p)
    song = listed(p)["alpha"]
    assert song["correction"]["identity"] == "match" and song["correction"]["changes"]["notes"] == 1
    quit_clean(p)

    # after a restart it is still the corrected classic song; it plays and is scored by its notes
    p = open_library(tmp_path, root, f"--usn-mic={mic}")
    song = listed(p)["alpha"]
    assert song["manual_intervention"] and not song["contour"]
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    result = wait_screen(p, "result")
    assert result["score"]["mode"] == "notes" and result["score"]["points"] > 0
    assert send(p, cmd="abort")["ok"]
    wait_screen(p, "songs")
    quit_clean(p)
    assert runs(tmp_path) == 1, "no second preparation"
    assert (root / "alpha" / "song.txt").read_bytes() == edited, "the game never rewrites the exported file"


def test_export_refusals_leave_the_folder_alone(tmp_path, monkeypatch):
    root = library(tmp_path, monkeypatch, "alpha", "beta")
    tone(root / "beta" / "second.flac", "Second", "The Fixtures")  # beta holds two media files
    p = open_library(tmp_path, root)
    # not prepared: nothing to export
    assert send(p, cmd="export") == {"ok": False, "error": "not-exportable"}
    assert songs(p)["export"] == {"ok": False, "file": None, "reason": "SONG_EXPORT_NOT_PREPARED"}
    prepare(p, "alpha/song.flac")
    prepare(p, "beta/second.flac")
    # a folder shared with other media: the audio files would vanish behind one .txt
    assert send(p, cmd="export") == {"ok": False, "error": "export-refused"}
    assert songs(p)["export"]["reason"] == "SONG_EXPORT_SHARED"
    assert sorted(f.name for f in (root / "beta").iterdir()) == ["second.flac", "song.flac"]
    # a read-only folder: a catalogue reason, nothing written
    while not row(p, "alpha/song.flac")["focus"]:
        assert send(p, cmd="navigate", dir="down")["ok"]
    (root / "alpha").chmod(0o555)
    try:
        reply = send(p, cmd="export")
        if reply["ok"]:  # running as a user who ignores permissions
            pytest.skip("directory permissions are not enforced here")
        assert reply == {"ok": False, "error": "export-refused"}
        assert songs(p)["export"] == {"ok": False, "file": None, "reason": "SONG_EXPORT_READ_ONLY"}
    finally:
        (root / "alpha").chmod(0o755)
    assert sorted(f.name for f in (root / "alpha").iterdir()) == ["song.flac"]
    quit_clean(p)


def test_a_reimport_that_does_not_match_its_export_is_a_classic_import(tmp_path, monkeypatch):
    root = library(tmp_path, monkeypatch, "alpha")
    p = open_library(tmp_path, root)
    prepare(p, "alpha/song.flac")
    assert send(p, cmd="export")["ok"]
    txt = root / "alpha" / "song.txt"
    exported = txt.read_bytes()
    # an identity of another song or model: a classic file, not a correction of the prepared model
    txt.write_bytes(HEX.sub(b"#USNOVA-EXPORT:" + b"0" * 64, exported))
    rescan(p)
    song = listed(p)["alpha"]
    assert song["valid"] and not song["contour"] and not song["manual_intervention"]
    assert song["correction"] == {"identity": "mismatch", "changes": None}
    # the song file changed after the export: its stored preparation is not this song any more
    txt.write_bytes(exported)
    rescan(p)
    assert listed(p)["alpha"]["manual_intervention"]
    (root / "alpha" / "song.flac").write_bytes(b"")
    tone(root / "alpha" / "song.flac", "Alpha", "The Fixtures")
    rescan(p)
    song = listed(p)["alpha"]
    assert not song["manual_intervention"] and song["correction"]["identity"] == "mismatch"
    # a classic file without the header is none of this
    txt.write_bytes(HEX.sub(b"", exported))
    rescan(p)
    song = listed(p)["alpha"]
    assert song["valid"] and song["correction"] is None and not song["manual_intervention"]
    quit_clean(p)
