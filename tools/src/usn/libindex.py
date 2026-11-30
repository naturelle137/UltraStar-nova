# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Reference library scanner with a persistent index (ML-C6, DR-N25 tooling part, KPI-03).

Run `python -m usn.libindex`: one UTF-8 JSON request on stdin, one JSON response on stdout, exit
0 (the `usn.libsuite` adapter protocol, tests/conformance/library/README.md). `USN_WORK_DIR` must
be set; the index lives in `$USN_WORK_DIR/libindex/<sha256 of root>.json` and is keyed by the
absolute `root`.

- `scan`: full scan, ignores any earlier index. `rescan`: incremental, reuses every folder whose
  file signature is unchanged. Both commit the index. Response: `entries` (song folders, classic
  songs through `usn.codec`), `audio_only` (MP3/WAV/FLAC in folders without `.txt`, with
  `readiness`, default `not-prepared`, RDY-06), `changes` (added/removed/modified/renamed/
  unchanged counts), `index` (`ok`|`rebuilt`, reason code) and `errors` (`{path, code}`).
- `search`: ranked `ids` (folder paths) over title/artist of the indexed songs; scans first if no
  usable index exists.
- Faults give reason codes, never a crash: LIB-FILE-UNREADABLE, LIB-SYMLINK-LOOP,
  LIB-DIR-UNREADABLE, LIB-INDEX-CORRUPT, LIB-INDEX-UNREADABLE, LIB-INDEX-WRITE-FAILED,
  LIB-ROOT-MISSING. The index commit writes a temporary file, fsyncs and `os.replace`s it: a
  killed write keeps the old state.
- The scanner derives every verdict from the files and `usn.codec`; it never reads the
  `usn.libfault` oracle.

Prototype assumptions (the specs leave these open):
- A song folder is any folder holding a `.txt` entry; the first `.txt` by name is the song file.
- Duplicate key = SHA-256 of the song file bytes, only for files the codec accepts (a rejected
  file is never a duplicate); the smallest NFC path (code-point order) is
  canonical, later ones get LIB-DUPLICATE (as the oracle README states).
- Folder signature = (name, mode, size, mtime_ns, ctime_ns, link target) of every entry; equal
  signature means the stored result is reused, also under another path (rename carry-over).
- A referenced file name with a path separator, `..` or absolute path counts as missing.
- Header references are read from the raw header, also when the codec rejects the file; other
  entries of the folder that no header names and that are no MP3/WAV/FLAC file count as
  LIB-EXTRA-FILE.
- A mode without any read bit counts as unreadable even for root (as the oracle README states).
- Preserved readiness of audio-only entries is reset to `not-prepared` when the file changes.
- Search tiers: exact, fold-equal, prefix, fold-prefix, all tokens, edit distance <= 1 on title.
"""

import errno
import hashlib
import json
import os
import stat
import sys
import unicodedata
from pathlib import Path

from usn import codec, readiness
from usn.paths import PathError, fail_json, resolve

FORMAT = "usn.libindex/0"
AUDIO_EXT = (".mp3", ".wav", ".flac")
FATAL = {"LIB-AUDIO-MISSING", "LIB-AUDIO-EMPTY", "LIB-FILE-UNREADABLE", "LIB-SYMLINK-LOOP"}
READ_BITS = stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def _fold(s):
    s = s.replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("Ł", "L")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return s.casefold().replace("ß", "ss")


def _sig(entry):
    st = entry.stat(follow_symlinks=False)
    target = os.readlink(entry.path) if stat.S_ISLNK(st.st_mode) else None
    return [entry.name, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns, target]


def _walk(root, errors):
    """Yield (relative dir, sorted list of (entry, signature)); symlinked dirs are not followed."""
    stack = [Path(".")]
    while stack:
        rel = stack.pop()
        try:
            entries = sorted(os.scandir(root / rel), key=lambda e: e.name)
            rows = [(e, _sig(e)) for e in entries]
        except OSError:
            errors.append({"path": rel.as_posix(), "code": "LIB-DIR-UNREADABLE"})
            continue
        stack.extend(rel / e.name for e, _ in rows if e.is_dir(follow_symlinks=False))
        yield rel, rows


def _header(data):
    """Raw header tags (upper-case key -> value), decoded leniently; empty if not text."""
    text = data.decode("utf-8-sig", errors="replace") if data else ""
    tags = {}
    for line in text.replace("\r", "\n").split("\n"):
        if not line.strip():
            continue
        if not line.startswith("#"):
            break
        key, sep, val = line[1:].partition(":")
        if sep:
            tags[key.strip().upper()] = val.strip()
    return tags


def _read(path):
    """(bytes, None) or (None, library reason code)."""
    try:
        if not os.stat(path).st_mode & READ_BITS:
            return None, "LIB-FILE-UNREADABLE"
        with open(path, "rb") as f:
            return f.read(), None
    except OSError as e:
        return None, "LIB-SYMLINK-LOOP" if e.errno == errno.ELOOP else "LIB-FILE-UNREADABLE"


def _ref_problem(folder, name, must_exist_nonempty):
    """Reason code for a referenced file, or None."""
    if not name or "/" in name or "\\" in name or ".." in name or os.path.isabs(name):
        return "LIB-AUDIO-MISSING" if must_exist_nonempty else "LIB-REF-MISSING"
    try:
        st = os.stat(folder / name)
    except OSError:
        return "LIB-AUDIO-MISSING" if must_exist_nonempty else "LIB-REF-MISSING"
    if not st.st_mode & READ_BITS:
        return "LIB-FILE-UNREADABLE"
    if must_exist_nonempty and st.st_size == 0:
        return "LIB-AUDIO-EMPTY"
    return None


def _loops(folder, names):
    """Symlinks in the folder that resolve to the folder itself or one of its ancestors."""
    here = folder.resolve()
    out = set()
    for n in names:
        try:
            target = (folder / n).resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        if target.is_dir() and here.is_relative_to(target):
            out.add(n)
    return out


def _analyse(root, rel, rows):
    """Result record of one song folder (without the duplicate flag)."""
    folder = root / rel
    entries = [e for e, _ in rows]
    names = [e.name for e in entries]
    txt = next(n for n in names if n.lower().endswith(".txt"))
    data, code = _read(folder / txt)
    if data is None:
        return {
            "verdict": "invalid",
            "reasons": [code],
            "hash": None,
            "title": None,
            "artist": None,
        }
    res = codec.parse(data)
    reasons = [r.code for r in res.reasons]
    tags = _header(data)
    audio = tags.get("AUDIO") or tags.get("MP3")
    lib = []
    if audio:
        lib.append(_ref_problem(folder, audio, True))
    refs = {txt, audio}
    for tag in ("VIDEO", "COVER", "INSTRUMENTAL"):
        if tags.get(tag):
            lib.append(_ref_problem(folder, tags[tag], False))
            refs.add(tags[tag])
    skipped = _loops(folder, [e.name for e, _ in rows if e.is_symlink() and e.name not in refs])
    if skipped:
        lib.append("LIB-SYMLINK-LOOP-SKIPPED")
    if any(
        n not in refs
        and n not in skipped
        and not n.lower().endswith(AUDIO_EXT)
        and not e.is_dir(follow_symlinks=False)
        for e, n in zip(entries, names, strict=True)
    ):
        lib.append("LIB-EXTRA-FILE")
    lib = list(dict.fromkeys(c for c in lib if c))
    meta = (res.model or {}).get("metadata", {})
    return {
        "verdict": "invalid" if res.status == "fatal" or FATAL & set(lib) else "valid",
        "reasons": reasons + lib,
        "hash": None if res.status == "fatal" else hashlib.sha256(data).hexdigest(),
        "title": meta.get("title"),
        "artist": meta.get("artist"),
    }


def _carry(rec, path):
    """A stored record under a new path (rename); records hold no path-dependent data."""
    return dict(rec)


def _dup_flags(songs):
    """Paths that duplicate a canonical (smallest NFC path) song with the same hash."""
    seen, out = set(), set()
    for path in sorted(songs, key=_nfc):
        h = songs[path]["hash"]
        if h is None:
            continue
        if h in seen:
            out.add(path)
        seen.add(h)
    return out


def _scan_tree(root, old):
    """New (songs, audio, errors, changes) reusing records of `old` ({"songs","audio"})."""
    errors, found_songs, found_audio = [], {}, {}
    for rel, rows in _walk(root, errors):
        txts = [
            n
            for e, _ in rows
            if (n := e.name).lower().endswith(".txt") and not e.is_dir(follow_symlinks=False)
        ]
        if txts:
            found_songs[rel.as_posix()] = (rel, [s for _, s in rows], rows)
            continue
        for e, s in rows:
            if e.name.lower().endswith(AUDIO_EXT) and not e.is_dir(follow_symlinks=False):
                found_audio[(rel / e.name).as_posix()] = s
    songs, changes = {}, dict.fromkeys(("added", "removed", "modified", "renamed", "unchanged"), 0)
    pool = {p: r for p, r in old["songs"].items() if p not in found_songs}
    todo = []
    for path, (rel, sig, rows) in found_songs.items():
        rec = old["songs"].get(path)
        if rec and rec["sig"] == sig:
            songs[path] = rec
            changes["unchanged"] += 1
        else:
            todo.append((path, rel, sig, rows, rec is not None))
    for path, rel, sig, rows, existed in todo:
        match = next((p for p, r in pool.items() if r["sig"] == sig), None)
        if match is not None:  # same content under another path: renamed
            songs[path] = {**_carry(pool.pop(match), path), "sig": sig}
            changes["renamed"] += 1
            continue
        try:
            rec = _analyse(root, rel, rows)
        except OSError:
            rec = {"verdict": "invalid", "reasons": ["LIB-FILE-UNREADABLE"], "hash": None,
                   "title": None, "artist": None}  # fmt: skip
        songs[path] = {**rec, "sig": sig}
        changes["modified" if existed else "added"] += 1
    changes["removed"] = len(pool)
    audio = {}
    for path, sig in found_audio.items():
        rec = old["audio"].get(path)
        keep = rec is not None and rec["sig"] == sig
        audio[path] = {
            "sig": sig,
            "readiness": rec["readiness"] if keep else readiness.NOT_PREPARED,
        }
    return songs, audio, errors, changes


def _valid(idx, root):
    if not isinstance(idx, dict) or idx.get("format") != FORMAT or idx.get("root") != str(root):
        raise ValueError("format")
    for key, fields in (("songs", ("verdict", "reasons", "hash")), ("audio", ("readiness",))):
        if not isinstance(idx[key], dict):
            raise ValueError(key)
        for rec in idx[key].values():
            if not isinstance(rec, dict) or not isinstance(rec["sig"], list):
                raise ValueError(key)
            if not all(f in rec for f in fields):
                raise ValueError(key)
            if key == "songs" and (
                rec["verdict"] not in ("valid", "invalid")
                or not isinstance(rec["reasons"], list)
                or not all(isinstance(x, str) for x in rec["reasons"])
            ):
                raise ValueError(key)
            if key == "audio" and rec["readiness"] not in readiness.AUTO:
                raise ValueError(key)
    return idx


def _index_path(root):
    work = resolve("USN_WORK_DIR")
    return work / "libindex" / f"{hashlib.sha256(str(root).encode()).hexdigest()}.json"


def _load(root):
    """(index, status) where status is None or a reason code for an ignored index."""
    empty = {"songs": {}, "audio": {}}
    try:
        text = _index_path(root).read_text(encoding="utf-8")
    except FileNotFoundError:
        return empty, None
    except (OSError, UnicodeError):
        return empty, "LIB-INDEX-UNREADABLE"
    try:
        return _valid(json.loads(text), root), None
    except (ValueError, KeyError, TypeError, RecursionError):
        return empty, "LIB-INDEX-CORRUPT"


def _commit(root, songs, audio):
    """Atomic index replace: temporary file, fsync, os.replace."""
    path = _index_path(root)
    tmp = path.with_name(path.name + ".tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"format": FORMAT, "root": str(root), "songs": songs, "audio": audio})
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _rows(songs):
    dup = _dup_flags(songs)
    out = [
        {
            "path": _nfc(p),
            "verdict": r["verdict"],
            "reasons": r["reasons"] + (["LIB-DUPLICATE"] if p in dup else []),
        }
        for p, r in songs.items()
    ]
    return sorted(out, key=lambda r: r["path"])


def scan(root, incremental):
    """Scan `root`, commit the index, return the adapter response."""
    root = Path(root)
    if not root.is_dir():
        return {"entries": [], "errors": [{"path": ".", "code": "LIB-ROOT-MISSING"}]}
    old, status = _load(root)
    if not incremental:
        old = {"songs": {}, "audio": {}}
    songs, audio, errors, changes = _scan_tree(root, old)
    try:
        _commit(root, songs, audio)
    except OSError:
        errors.append({"path": ".", "code": "LIB-INDEX-WRITE-FAILED"})
    return {
        "entries": _rows(songs),
        "audio_only": [
            {"path": _nfc(p), "readiness": r["readiness"]} for p, r in sorted(audio.items())
        ],
        "changes": changes,
        "index": {"status": "rebuilt" if status else "ok", "reason": status},
        "errors": errors,
    }


def _edit1(a, b):
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b, strict=True)) == 1
    s, t = sorted((a, b), key=len)
    return any(t[:i] + t[i + 1 :] == s for i in range(len(t)))


def _tier(rec, q):
    title, artist = rec.get("title") or "", rec.get("artist") or ""
    fq = _fold(q)
    if q in (title, artist):
        return 0
    if fq in (_fold(title), _fold(artist)):
        return 1
    if title.startswith(q) or artist.startswith(q):
        return 2
    if _fold(title).startswith(fq) or _fold(artist).startswith(fq):
        return 3
    tokens = set(_fold(f"{artist} {title}").split())
    if fq.split() and all(w in tokens for w in fq.split()):
        return 4
    return 5 if title and _edit1(title, q) else None


def search(root, query):
    root = Path(root)
    idx, _ = _load(root)
    if not idx["songs"]:
        scan(root, False)
        idx, _ = _load(root)
    hits = [(t, _nfc(p)) for p, r in idx["songs"].items() if (t := _tier(r, query)) is not None]
    return {"ids": [p for _, p in sorted(hits)]}


def main(argv=None):
    try:
        req = json.loads(sys.stdin.read())
        op, root = req["op"], req["root"]
        if not isinstance(root, str) or op not in ("scan", "rescan", "search"):
            raise ValueError
        query = req["query"] if op == "search" else None
        if op == "search" and not isinstance(query, str):
            raise ValueError
    except (ValueError, KeyError, TypeError, UnicodeError):
        print(json.dumps({"error": "LIB-REQUEST-INVALID"}))
        return 2
    try:
        out = search(root, query) if op == "search" else scan(root, op == "rescan")
    except PathError as e:
        return fail_json(e)
    print(json.dumps(out, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
