# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-fixtures library-fault: seeded DS-LIB-FAULT fault-injection library (DR-N02, KPI-03, VM-12).

Writes a library tree, a staging area (sources for mutation steps), a mutation script and an
oracle (format: tests/conformance/library/README.md) under USN_WORK_DIR only: the tree holds
audio stubs and fault files (unreadable, symlink loops) that must never enter the repository
(M1-R1). Same seed -> identical tree and oracle. Song text comes from the DS-FIX generator;
.txt-level verdicts use the reason codes of the reference codec.
"""

import io
import json
import os
import shutil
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
    elif op == "remove":
        cleanup(lib / step["path"])
    else:
        raise ValueError(op)


def generate(out: Path, seed: int) -> dict:
    """CLI entry: `out` must lie inside USN_WORK_DIR (M1-R1) and be absent or empty."""
    work = resolve("USN_WORK_DIR")
    out = out.expanduser().resolve()
    if out == work or not out.is_relative_to(work):
        raise PathError("--out", "must be a directory inside USN_WORK_DIR")
    if (why := _forbidden(out)) is not None:
        raise PathError("--out", why)
    if out.exists() and any(out.iterdir()):
        raise PathError("--out", "not empty")
    return {"dir": str(out), **write(out, seed)}
