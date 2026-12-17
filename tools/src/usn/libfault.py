# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-fixtures library-fault: seeded DS-LIB-FAULT fault-injection library (DR-N02, KPI-03, VM-12).

Writes a library tree, a staging area (sources for mutation steps), a mutation script and an
oracle (format: tests/conformance/library/README.md) under USN_WORK_DIR only: the tree holds
audio stubs and fault files (unreadable, symlink loops) that must never enter the repository
(M1-R1). Same seed -> identical tree and oracle. Song text comes from the DS-FIX generator;
.txt-level verdicts use the reason codes of the reference codec.

Audio-only side (WP-M4-11, KPI-03 at ML-C6 L2:auto): `build_audio`, `audio_mutations`,
`audio_oracle`, `write_audio` produce a second tree of plain audio files (no `.txt` beside them)
with its oracle (format: tests/conformance/library/README.md §Audio-only). Same seed -> identical
tree and oracle; the bytes are stubs, never decodable audio, and live under USN_WORK_DIR only.
"""

import io
import json
import os
import shutil
import unicodedata
import wave
from dataclasses import dataclass, field
from pathlib import Path

from usn import fixtures as fx
from usn.paths import PathError, _forbidden, resolve

FORMAT = "usn-lib-fault/1"

# Catalogue items of metrics.md DS-LIB-FAULT (test-checked against that row).
CATALOGUE = (
    "missing-audio",
    "missing-referenced-files",
    "extra-files",
    "duplicate-songs",
    "invalid-encoding",
    "malformed-headers",
    "malformed-notes",
    "unreadable-files",
    "symlink-loops",
    "non-ascii-path",
    "long-path",
    "zero-length-audio",
    "scan-add",
    "scan-remove",
    "scan-modify",
    "scan-rename",
)

# Library-level reason codes (file system level; .txt-level entries use the codec RC-TXT-* codes).
LIB_REASONS = {
    "LIB-AUDIO-MISSING": "fatal",
    "LIB-AUDIO-EMPTY": "fatal",
    "LIB-FILE-UNREADABLE": "fatal",
    "LIB-SYMLINK-LOOP": "fatal",  # the .txt itself resolves to itself
    "LIB-SYMLINK-LOOP-SKIPPED": "warning",  # loop link beside the song, not followed
    "LIB-REF-MISSING": "warning",
    "LIB-EXTRA-FILE": "warning",
    "LIB-DUPLICATE": "warning",
}

_DEFECT_ITEMS = {
    "missing-audio": "missing-audio",
    "invalid-utf8": "invalid-encoding",
    "encoding-unsupported": "invalid-encoding",
    "malformed-note": "malformed-notes",
    "missing-end-marker": "malformed-notes",
    "no-notes": "malformed-notes",
    "unknown-note-kind": "malformed-notes",
    "overlapping-notes": "malformed-notes",
    "zero-duration": "malformed-notes",
    "non-monotonic-start": "malformed-notes",
    "bpm-change-unsupported": "malformed-notes",
}  # every other DS-FIX defect is a malformed header

LONG = 200  # one path component; nested twice the path exceeds 400 bytes


@dataclass
class Entry:
    id: str
    path: str  # library-relative folder, posix
    items: list[str]
    verdict: str
    reasons: list[str]
    txt: str | None  # file name inside the folder (None: no .txt file)
    txt_expect: dict | None  # reference-codec expectation, None where the file cannot be read
    files: dict[str, bytes | tuple[str]] = field(default_factory=dict)  # bytes | ("link", target)
    modes: dict[str, int] = field(default_factory=dict)
    content: str | None = None  # duplicate detection key


def _wav(size: int = 800) -> bytes:
    """Tiny valid WAV stub (8 kHz mono silence): bytes only, written outside the repo."""
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(bytes(size))
    return b.getvalue()


STUB = _wav()


def _song_txt(eid: str, seed: int, extra: dict[str, str] | None = None) -> bytes:
    song = fx.make_song(fx._rng(seed, f"lib:{eid}"))
    lines = fx.render_txt(song, eid, extra=extra)  # #AUDIO:<eid>.wav
    return fx._encode(lines, "utf-8")


def _verdict(expect: dict | None, lib: list[str] = ()) -> tuple[str, list[str]]:
    codes = list(expect["reasons"]) if expect else []
    codes += lib
    fatal = (expect or {}).get("status") == "fatal" or any(
        LIB_REASONS.get(c) == "fatal" for c in lib
    )
    return ("invalid" if fatal else "valid"), codes


def _ok_entry(eid, seed, items, *, path=None, lib=(), extra=None, txt_bytes=None, **kw) -> Entry:
    expect = {"status": "ok", "reasons": []}
    verdict, reasons = _verdict(expect, list(lib))
    files = {f"{eid}.txt": txt_bytes or _song_txt(eid, seed, extra), f"{eid}.wav": STUB}
    return Entry(eid, path or eid, items, verdict, reasons, f"{eid}.txt", expect, files, **kw)


def build(seed: int) -> list[Entry]:
    """Library entries (pure data); deterministic per seed."""
    out = [_ok_entry("ok-basic", seed, [])]
    for fid, (status, codes) in fx.DEFECTS.items():
        item = _DEFECT_ITEMS.get(fid, "malformed-headers")
        expect = {"status": status, "reasons": codes}
        verdict, reasons = _verdict(expect)
        files = {f"{fid}.txt": fx._defect(fid, seed), f"{fid}.wav": STUB}
        items = [item] + (
            ["missing-audio"] if fid == "missing-audio" and item != "missing-audio" else []
        )
        out.append(Entry(f"txt-{fid}", fid, items, verdict, reasons, f"{fid}.txt", expect, files))
    # file-level faults
    e = _ok_entry("missing-audio-file", seed, ["missing-audio"], lib=["LIB-AUDIO-MISSING"])
    del e.files["missing-audio-file.wav"]
    out.append(e)
    out.append(
        _ok_entry(
            "missing-referenced-file",
            seed,
            ["missing-referenced-files"],
            lib=["LIB-REF-MISSING"],
            extra={"VIDEO": "missing-referenced-file.mp4", "COVER": "missing-cover.jpg"},
        )
    )
    e = _ok_entry(
        "extra-files",
        seed,
        ["extra-files", "missing-referenced-files"],
        lib=["LIB-EXTRA-FILE"],
        extra={"VIDEO": "extra-files.mp4"},
    )
    e.files.update({"extra-files.mp4": b"", "unused.dat": b"x", "Thumbs.db": b"y"})
    out.append(e)
    dup = _song_txt("duplicate", seed)
    for name in ("duplicate-a", "Duplicate-B"):
        e = _ok_entry(name, seed, ["duplicate-songs"], content="duplicate")
        e.files = {"duplicate.txt": dup, "duplicate.wav": STUB}
        e.txt = "duplicate.txt"
        out.append(e)
    e = _ok_entry("unreadable-txt", seed, ["unreadable-files"], lib=["LIB-FILE-UNREADABLE"])
    e.modes[e.txt] = 0
    e.txt_expect = None
    out.append(e)
    e = _ok_entry("unreadable-audio", seed, ["unreadable-files"], lib=["LIB-FILE-UNREADABLE"])
    e.modes["unreadable-audio.wav"] = 0
    out.append(e)
    e = _ok_entry("symlink-loop-dir", seed, ["symlink-loops"], lib=["LIB-SYMLINK-LOOP-SKIPPED"])
    e.files.update({"loop": ("link", "."), "up": ("link", "..")})
    out.append(e)
    e = _ok_entry("symlink-loop-txt", seed, ["symlink-loops"], lib=["LIB-SYMLINK-LOOP"])
    e.files = {"self.txt": ("link", "self.txt"), "symlink-loop-txt.wav": STUB}
    e.txt, e.txt_expect = "self.txt", None
    out.append(e)
    out.append(
        _ok_entry("non-ascii-path", seed, ["non-ascii-path"], path="Ünïcödé – 歌 ☃ Ångström")
    )
    out.append(
        _ok_entry("long-path", seed, ["long-path"], path=f"{'a' * LONG}/{'b' * LONG}/long-path")
    )
    e = _ok_entry("zero-length-audio", seed, ["zero-length-audio"], lib=["LIB-AUDIO-EMPTY"])
    e.files["zero-length-audio.wav"] = b""
    out.append(e)
    return out


def staging(seed: int) -> dict[str, bytes]:
    """Sources for add/modify steps, relative to the staging dir."""
    return {
        "added-song/added-song.txt": _song_txt("added-song", seed),
        "added-song/added-song.wav": STUB,
        "fixed-malformed-note.txt": _song_txt("txt-malformed-note", seed),
        "broken.txt": fx._defect("missing-bpm", seed),
        "valid-audio.wav": STUB,
    }


def mutations() -> list[dict]:
    """Mutation script (language-neutral). Paths relative to the library root; `from` relative to
    the generated root (the dir holding library/ and staging/)."""
    return [
        {"step": 1, "op": "add", "from": "staging/added-song", "to": "added-song"},
        {"step": 2, "op": "add", "from": "staging/added-song", "to": "added-song-copy"},
        {
            "step": 3,
            "op": "modify",
            "path": "malformed-note/malformed-note.txt",
            "from": "staging/fixed-malformed-note.txt",
        },
        {
            "step": 4,
            "op": "modify",
            "path": "ok-basic/ok-basic.txt",
            "from": "staging/broken.txt",
        },
        {
            "step": 5,
            "op": "modify",
            "path": "zero-length-audio/zero-length-audio.wav",
            "from": "staging/valid-audio.wav",
        },
        {"step": 6, "op": "rename", "from": "Ünïcödé – 歌 ☃ Ångström", "to": "Renamed Song"},
        {"step": 7, "op": "remove", "path": "Duplicate-B"},
        {"step": 8, "op": "remove", "path": "unreadable-txt"},
    ]


# Effect of each step on the oracle rows: add -> (verdict, reasons, content key); modify -> folder,
# new (verdict, reasons).
_ADD = {"added-song": ("valid", [], "added-song"), "added-song-copy": ("valid", [], "added-song")}
_MODIFY = {
    3: ("malformed-note", "invalid", ["LIB-AUDIO-MISSING"]),
    4: ("ok-basic", "invalid", ["RC-TXT-HDR-BPM-MISSING", "LIB-AUDIO-MISSING"]),
    5: ("zero-length-audio", "valid", []),
}


def _state(rows: dict[str, dict]) -> list[dict]:
    """Library state: every song folder sorted by path; later duplicates carry LIB-DUPLICATE."""
    seen: set[str] = set()
    out = []
    for path in sorted(rows):
        r = rows[path]
        reasons = list(r["reasons"])
        if r["content"] is not None:
            if r["content"] in seen:
                reasons.append("LIB-DUPLICATE")
            seen.add(r["content"])
        out.append({"path": path, "verdict": r["verdict"], "reasons": reasons})
    return out


def oracle(seed: int) -> dict:
    entries = build(seed)
    rows = {
        e.path: {"verdict": e.verdict, "reasons": list(e.reasons), "content": e.content}
        for e in entries
    }
    initial = _state(rows)
    steps = []
    for s in mutations():
        if s["op"] == "add":
            v, r, content = _ADD[s["to"]]
            rows[s["to"]] = {"verdict": v, "reasons": r, "content": content}
        elif s["op"] == "modify":
            folder, v, r = _MODIFY[s["step"]]
            rows[folder] = {**rows[folder], "verdict": v, "reasons": r}
        elif s["op"] == "rename":
            rows[s["to"]] = rows.pop(s["from"])
        else:
            rows.pop(s["path"])
        steps.append({"step": s["step"], "op": s["op"], "state": _state(rows)})
    catalogue = {item: [] for item in CATALOGUE}
    for e in entries:
        for item in e.items:
            catalogue[item].append(e.id)
    for s in mutations():
        catalogue[f"scan-{s['op']}"].append(f"step-{s['step']}")
    return {
        "format": FORMAT,
        "seed": seed,
        "reason_severity": LIB_REASONS,
        "catalogue": catalogue,
        "entries": [
            {
                "id": e.id,
                "path": e.path,
                "catalogue": e.items,
                "txt": f"{e.path}/{e.txt}" if e.txt else None,
                "txt_expect": e.txt_expect,
                "verdict": e.verdict,
                "reasons": e.reasons,
                "duplicate_key": e.content,
            }
            for e in entries
        ],
        "initial_state": initial,
        "steps": steps,
    }


def _write_entry(lib: Path, e: Entry) -> None:
    d = lib / e.path
    d.mkdir(parents=True)
    for name, body in e.files.items():
        if isinstance(body, tuple):
            (d / name).symlink_to(body[1])
        else:
            (d / name).write_bytes(body)
    for name, mode in e.modes.items():
        (d / name).chmod(mode)


def cleanup(out: Path) -> None:
    """Remove a generated tree: restore modes first, never follow symlinks."""
    for dirpath, dirs, files in os.walk(out, followlinks=False):
        for n in dirs + files:
            p = Path(dirpath, n)
            if not p.is_symlink():
                p.chmod(0o700 if p.is_dir() else 0o600)
    shutil.rmtree(out)


def write(out: Path, seed: int) -> dict:
    """Write library/, staging/, mutations.json, oracle.json into the empty dir `out`."""
    out.mkdir(parents=True, exist_ok=True)
    try:
        for e in build(seed):
            _write_entry(out / "library", e)
        for name, body in staging(seed).items():
            f = out / "staging" / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(body)
        script = {"format": FORMAT, "steps": mutations()}
        (out / "mutations.json").write_text(json.dumps(script, indent=2, ensure_ascii=False) + "\n")
        orc = oracle(seed)
        (out / "oracle.json").write_text(json.dumps(orc, indent=2, ensure_ascii=False) + "\n")
    except BaseException:
        cleanup(out)
        raise
    return {"entries": len(orc["entries"]), "steps": len(orc["steps"])}


AUDIO_FORMAT = "usn-lib-fault-audio/1"

# Catalogue of the audio-only side (a plain audio file is a library entry by itself, PFS-16).
AUDIO_CATALOGUE = (
    "plain-formats",
    "root-level",
    "nested",
    "zero-byte-audio",
    "undecodable-audio",
    "unreadable-audio",
    "unsupported-extension",
    "audio-beside-txt",
    "same-audio-twice",
    "odd-names",
    "odd-tags",
    "broken-links",
    "scan-add",
    "scan-remove",
    "scan-modify",
    "scan-rename",
)
AUDIO_EXT = (".mp3", ".wav", ".flac", ".m4a")
# What preparing a listed file ends in (RDY-14): the stub bytes are no audio.
DECODE = {"state": "failed", "reason": "DECODE"}


@dataclass
class AudioCase:
    id: str
    items: list[str]
    files: dict[str, bytes | tuple[str]]  # library-relative path -> bytes | ("link", target)
    listed: list[str]  # files that are library entries (audio-only rows)
    songs: dict[str, tuple[str, list[str]]] = field(default_factory=dict)  # folder -> verdict
    modes: dict[str, int] = field(default_factory=dict)
    prepare: dict[str, dict] = field(default_factory=dict)  # listed file -> state after choosing it


def _id3_junk(head: bytes) -> bytes:
    return head + b"synthetic-not-audio"


def build_audio(seed: int) -> list[AudioCase]:
    """Audio-only fault cases (pure data); the bytes do not depend on the seed except the song text
    of `audio-beside-txt`."""
    nfd = unicodedata.normalize("NFD", "Café Ångström")
    stub = b"synthetic audio stub"
    out = [
        AudioCase(
            "plain-formats",
            ["plain-formats"],
            {
                "plain/First.mp3": stub + b"1",
                "plain/Second.WAV": STUB,
                "plain/Third.flac": stub + b"3",
                "plain/Fourth.m4a": stub + b"4",
            },
            ["plain/First.mp3", "plain/Second.WAV", "plain/Third.flac", "plain/Fourth.m4a"],
            prepare={"plain/First.mp3": DECODE, "plain/Third.flac": DECODE},
        ),
        AudioCase("root-level", ["root-level"], {"Root Song.mp3": stub + b"r"}, ["Root Song.mp3"]),
        AudioCase(
            "nested",
            ["nested"],
            {"deep/a/b/c/Deep Song.flac": stub + b"d"},
            ["deep/a/b/c/Deep Song.flac"],
        ),
        AudioCase(
            "zero-byte-audio",
            ["zero-byte-audio"],
            {"zero/empty.wav": b"", "zero/empty.mp3": b""},
            ["zero/empty.wav", "zero/empty.mp3"],
            prepare={"zero/empty.wav": DECODE, "zero/empty.mp3": DECODE},
        ),
        AudioCase(
            "undecodable-audio",
            ["undecodable-audio"],
            {"garbage/not-audio.mp3": b"\xff" * 64, "garbage/text.flac": b"just text\n"},
            ["garbage/not-audio.mp3", "garbage/text.flac"],
            prepare={"garbage/not-audio.mp3": DECODE, "garbage/text.flac": DECODE},
        ),
        AudioCase(
            "unreadable-audio",
            ["unreadable-audio"],
            {"locked/locked.flac": stub + b"l"},
            ["locked/locked.flac"],
            modes={"locked/locked.flac": 0},
        ),
        AudioCase(
            "unsupported-extension",
            ["unsupported-extension"],
            {
                f"unsupported/{n}": stub
                for n in ("a.ogg", "b.opus", "c.aac", "d.wma", "e.mp3.bak", "f.txt.bak", "g.pdf")
            },
            [],
        ),
        AudioCase(
            "audio-beside-txt",
            ["audio-beside-txt"],
            {
                "beside/Other Name.txt": _beside_txt(seed),
                "beside/Other Name.wav": STUB,
                "beside/stray.mp3": stub + b"s",
            },
            [],
            songs={"beside": ("valid", [])},
        ),
        AudioCase(
            "same-audio-twice",
            ["same-audio-twice"],
            {
                "twice/a/Track.wav": STUB,
                "twice/b/Track.wav": STUB,
                "twice/same/one.wav": STUB,
                "twice/same/two.wav": STUB,
            },
            ["twice/a/Track.wav", "twice/b/Track.wav", "twice/same/one.wav", "twice/same/two.wav"],
        ),
        AudioCase(
            "odd-names",
            ["odd-names"],
            {
                f"names/{nfd}.mp3": stub + b"n1",
                "names/Ünïcödé – 歌 ☃.flac": stub + b"n2",
                f"names/{'x' * 200}.mp3": stub + b"n3",
                "names/a\"b'c #1 ,;&.wav": STUB,
                "names/UPPER.MP3": stub + b"n4",
            },
            [
                f"names/{nfd}.mp3",
                "names/Ünïcödé – 歌 ☃.flac",
                f"names/{'x' * 200}.mp3",
                "names/a\"b'c #1 ,;&.wav",
                "names/UPPER.MP3",
            ],
        ),
        AudioCase(
            "odd-tags",
            ["odd-tags"],
            {
                "tags/bad-size.mp3": _id3_junk(b"ID3\x04\x00\x00\xff\xff\xff\xff"),
                "tags/truncated.mp3": b"ID3\x03\x00",
                "tags/latin1-frame.mp3": _id3_junk(
                    b"ID3\x03\x00\x00\x00\x00\x00\x0b" + b"TIT2\x00\x00\x00\x01\x00\x00\x00\xe9"
                ),
                "tags/vorbis-bad.flac": b"fLaC" + b"\x00" * 4 + b"\xff\xfe\xc3\x28",
            },
            [
                "tags/bad-size.mp3",
                "tags/truncated.mp3",
                "tags/latin1-frame.mp3",
                "tags/vorbis-bad.flac",
            ],
        ),
        AudioCase(
            "broken-links",
            ["broken-links"],
            {
                "links/target.mp3": stub + b"t",
                "links/ok.mp3": ("link", "target.mp3"),
                "links/dangling.mp3": ("link", "missing-target.mp3"),
                "links/loop.wav": ("link", "loop.wav"),
                "links/dir.flac": ("link", "."),
                "links/other-dir.m4a": ("link", ".."),
            },
            ["links/target.mp3", "links/ok.mp3"],
        ),
    ]
    return out


def _beside_txt(seed: int) -> bytes:
    return _song_txt("Other Name", seed)


def _nfc(path: str) -> str:
    return unicodedata.normalize("NFC", path)


def audio_staging(seed: int) -> dict[str, bytes]:
    """Sources of the audio-only mutation steps, relative to the staging dir."""
    plain = _song_txt("First", seed).replace(b"#AUDIO:First.wav", b"#AUDIO:First.mp3")
    return {
        "added/Added Song.mp3": b"synthetic audio stub added",
        "changed.mp3": b"synthetic audio stub changed",
        "valid.wav": STUB,
        "First.txt": plain,
    }


def audio_mutations() -> list[dict]:
    """Mutation script of the audio-only tree (language-neutral; ops as `mutations()` plus
    `add-file`: copy file `from` to `to`, and `remove` of a file or folder)."""
    return [
        {"step": 1, "op": "add", "from": "staging/added", "to": "added"},
        {"step": 2, "op": "add", "from": "staging/added", "to": "added-copy"},
        {"step": 3, "op": "modify", "path": "plain/First.mp3", "from": "staging/changed.mp3"},
        {"step": 4, "op": "modify", "path": "zero/empty.wav", "from": "staging/valid.wav"},
        {"step": 5, "op": "rename", "from": "plain/Third.flac", "to": "plain/Third Renamed.flac"},
        {"step": 6, "op": "rename", "from": "deep", "to": "deeper"},
        {"step": 7, "op": "remove", "path": "twice/a/Track.wav"},
        {"step": 8, "op": "remove", "path": "twice/b"},
        {"step": 9, "op": "remove", "path": "locked"},
        {"step": 10, "op": "add-file", "from": "staging/First.txt", "to": "plain/First.txt"},
        {"step": 11, "op": "remove", "path": "plain/First.txt"},
    ]


def _audio_state(audio: set[str], songs: dict[str, tuple[str, list[str]]]) -> dict:
    return {
        "songs": [
            {"path": p, "verdict": v, "reasons": list(r)} for p, (v, r) in sorted(songs.items())
        ],
        "audio_only": sorted(_nfc(p) for p in audio),
    }


def audio_oracle(seed: int) -> dict:
    cases = build_audio(seed)
    audio = {p for c in cases for p in c.listed}
    songs = {p: v for c in cases for p, v in c.songs.items()}
    initial = _audio_state(audio, songs)
    # content changes of an unchanged path (a prepared result must be reset), per step
    steps = []
    plain_direct = {p for p in audio if p.rsplit("/", 1)[0] == "plain"}
    for s in audio_mutations():
        n, changed, renamed = s["step"], [], []
        if n == 1:
            audio.add("added/Added Song.mp3")
        elif n == 2:
            audio.add("added-copy/Added Song.mp3")
        elif n in (3, 4):
            changed = [s["path"]]
        elif n == 5:
            audio.remove(s["from"])
            audio.add(s["to"])
            plain_direct = {p for p in audio if p.rsplit("/", 1)[0] == "plain"}
            renamed = [s["to"]]
        elif n == 6:
            audio = {p.replace("deep/", "deeper/", 1) for p in audio}
            renamed = ["deeper/a/b/c/Deep Song.flac"]
        elif n == 7:
            audio.remove(s["path"])
        elif n == 8:
            audio = {p for p in audio if not p.startswith("twice/b/")}
        elif n == 9:
            audio.discard("locked/locked.flac")
        elif n == 10:
            audio -= plain_direct
            songs["plain"] = ("valid", [])
        elif n == 11:
            audio |= plain_direct
            del songs["plain"]
        steps.append(
            {
                "step": n,
                "op": s["op"],
                "changed": changed,
                "renamed": renamed,
                "state": _audio_state(audio, songs),
            }
        )
    catalogue = {item: [] for item in AUDIO_CATALOGUE}
    for c in cases:
        for item in c.items:
            catalogue[item].append(c.id)
    for s in audio_mutations():
        catalogue[f"scan-{s['op'] if s['op'] != 'add-file' else 'add'}"].append(f"step-{s['step']}")
    return {
        "format": AUDIO_FORMAT,
        "seed": seed,
        "catalogue": catalogue,
        "entries": [
            {
                "id": c.id,
                "catalogue": c.items,
                "files": sorted(c.files),  # as written (a name may be NFD)
                "listed": sorted(_nfc(p) for p in c.listed),
                "unlisted": sorted(set(c.files) - set(c.listed)),
                "prepare": {_nfc(p): v for p, v in sorted(c.prepare.items())},
            }
            for c in cases
        ],
        "initial_state": initial,
        "steps": steps,
    }


def write_audio(out: Path, seed: int) -> dict:
    """Write library/, staging/, mutations.json, oracle.json of the audio-only tree into `out`."""
    out.mkdir(parents=True, exist_ok=True)
    try:
        lib = out / "library"
        lib.mkdir()
        for c in build_audio(seed):
            for name, body in c.files.items():
                f = lib / name
                f.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(body, tuple):
                    f.symlink_to(body[1])
                else:
                    f.write_bytes(body)
            for name, mode in c.modes.items():
                (lib / name).chmod(mode)
        for name, body in audio_staging(seed).items():
            f = out / "staging" / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(body)
        script = {"format": AUDIO_FORMAT, "steps": audio_mutations()}
        (out / "mutations.json").write_text(json.dumps(script, indent=2, ensure_ascii=False) + "\n")
        orc = audio_oracle(seed)
        (out / "oracle.json").write_text(json.dumps(orc, indent=2, ensure_ascii=False) + "\n")
    except BaseException:
        cleanup(out)
        raise
    return {"entries": len(orc["entries"]), "steps": len(orc["steps"])}


def apply_step(out: Path, step: dict) -> None:
    """Apply one mutation step to out/library (reference implementation of the script)."""
    lib = out / "library"
    op = step["op"]
    if op == "add":
        shutil.copytree(out / step["from"], lib / step["to"])
    elif op == "modify":
        target = lib / step["path"]
        target.chmod(0o600)
        shutil.copyfile(out / step["from"], target)
    elif op == "rename":
        (lib / step["from"]).rename(lib / step["to"])
    elif op == "add-file":
        shutil.copyfile(out / step["from"], lib / step["to"])
    elif op == "remove":
        target = lib / step["path"]
        if target.is_dir() and not target.is_symlink():
            cleanup(target)
        else:
            target.unlink()
    else:
        raise ValueError(op)


def generate(out: Path, seed: int, audio_only: bool = False) -> dict:
    """CLI entry: `out` must lie inside USN_WORK_DIR (M1-R1) and be absent or empty."""
    work = resolve("USN_WORK_DIR")
    out = out.expanduser().resolve()
    if out == work or not out.is_relative_to(work):
        raise PathError("--out", "must be a directory inside USN_WORK_DIR")
    if (why := _forbidden(out)) is not None:
        raise PathError("--out", why)
    if out.exists() and any(out.iterdir()):
        raise PathError("--out", "not empty")
    return {"dir": str(out), **(write_audio if audio_only else write)(out, seed)}
