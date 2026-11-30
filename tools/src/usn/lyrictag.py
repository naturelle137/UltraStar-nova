# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Read embedded lyrics for KPI-G15 V1 / ML-C13; OQ-13 remains open.

Run ``python -m usn.lyrictag --out OUTDIR AUDIO``. OUTDIR is under USN_WORK_DIR;
lyrics.txt contains UTF-8 bytes for usn.lyricprep, report.json contains no lyrics.
Input is opened read-only. No corpus, product choice, maturity credit or measurement.

Prototype assumptions: select the first usable unsynchronised tag in file order,
without language preference; report all encountered tag kinds and languages. FLAC
comments have no language (null). LRC timestamps make a tag synchronised and it
is not selected. Metadata blocks and frames are limited to 16 MiB. Compressed,
encrypted or grouped ID3 lyric frames are unsupported, never interpreted as text.
Invalid metadata fails closed even if an earlier tag was usable. SYLT is presence
only, never alignment truth. Unsupported ID3 versions are unsupported containers.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from usn.paths import PathError, fail_json, resolve

LIMIT = 16 * 1024 * 1024
LRC = re.compile(r"\[\d{1,3}:\d{2}(?:[.:]\d{1,3})?\]")


class TagError(Exception):
    pass


def syncint(data):
    if len(data) != 4 or any(x & 128 for x in data):
        raise TagError("truncated_frame")
    return sum(x << (7 * (3 - i)) for i, x in enumerate(data))


def read_exact(f, size):
    if size > LIMIT:
        raise TagError("oversized_frame")
    data = f.read(size)
    if len(data) != size:
        raise TagError("truncated_frame")
    return data


def unsync(data):
    return data.replace(b"\xff\x00", b"\xff")


def decode_uslt(data):
    if len(data) < 4:
        raise TagError("truncated_frame")
    enc = data[0]
    if enc > 3:
        raise TagError("undecodable_text")
    try:
        lang = data[1:4].decode("ascii")
        body = data[4:]
        if enc in (1, 2):
            end = next((i for i in range(0, len(body) - 1, 2) if body[i : i + 2] == b"\0\0"), -1)
            if end < 0:
                raise TagError("truncated_frame")
            codec = "utf-16" if enc == 1 else "utf-16-be"
            description = body[:end].decode(codec) if end else ""
            raw = body[end + 2 :]
            # ID3 permits the BOM to occur only at the start of the description.
            if enc == 1 and raw and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
                raw = body[:2] + raw
            text = raw.decode(codec)
        else:
            end = body.find(b"\0")
            if end < 0:
                raise TagError("truncated_frame")
            codec = "latin-1" if enc == 0 else "utf-8"
            description = body[:end].decode(codec)
            text = body[end + 1 :].decode(codec)
        del description
        return lang, text.rstrip("\0")
    except UnicodeError as e:
        raise TagError("undecodable_text") from e


def inspect(path):
    """Return (UTF-8 lyrics or None, lyric-free report); never writes to the input."""
    tags, selected = [], None

    def add(kind, lang, text=None):
        nonlocal selected
        timed = text is None or bool(LRC.search(text))
        tags.append({"kind": kind, "language": lang, "synchronised": timed})
        if selected is None and text is not None and text.strip() and not timed:
            selected = (text.encode("utf-8"), kind, lang)

    try:
        with Path(path).open("rb") as f:
            magic = f.read(4)
            if magic[:3] == b"ID3":
                header = magic + read_exact(f, 6)
                version, flags = header[3], header[5]
                if version not in (3, 4):
                    raise TagError("unsupported_container")
                size = syncint(header[6:10])
                data = read_exact(f, size)
                if version == 3 and flags & 0x80:
                    data = unsync(data)
                pos = 0
                if flags & 0x40:
                    if len(data) < 4:
                        raise TagError("truncated_frame")
                    ext = int.from_bytes(data[:4], "big") + 4 if version == 3 else syncint(data[:4])
                    if ext < 4 or ext > len(data):
                        raise TagError("truncated_frame")
                    pos = ext
                while pos < len(data):
                    if data[pos : pos + 1] == b"\0":
                        break
                    if len(data) - pos < 10:
                        raise TagError("truncated_frame")
                    frame = data[pos : pos + 10]
                    length = (
                        int.from_bytes(frame[4:8], "big") if version == 3 else syncint(frame[4:8])
                    )
                    if length > LIMIT:
                        raise TagError("oversized_frame")
                    pos += 10
                    if length > len(data) - pos:
                        raise TagError("truncated_frame")
                    payload = data[pos : pos + length]
                    pos += length
                    if frame[:4] == b"SYLT":
                        add("SYLT", None)
                    elif frame[:4] == b"USLT":
                        if frame[9] & (0xE0 if version == 3 else 0x4D):
                            raise TagError("unsupported_frame")
                        if version == 4 and (flags & 0x80 or frame[9] & 0x02):
                            payload = unsync(payload)
                        lang, text = decode_uslt(payload)
                        add("USLT", lang, text)
            elif magic == b"fLaC":
                while True:
                    block = read_exact(f, 4)
                    size = int.from_bytes(block[1:], "big")
                    data = read_exact(f, size)
                    if block[0] & 0x7F == 4:
                        pos = 0

                        def field(data=data):
                            nonlocal pos
                            if pos + 4 > len(data):
                                raise TagError("truncated_frame")
                            n = int.from_bytes(data[pos : pos + 4], "little")
                            pos += 4
                            if n > LIMIT:
                                raise TagError("oversized_frame")
                            if n > len(data) - pos:
                                raise TagError("truncated_frame")
                            value = data[pos : pos + n]
                            pos += n
                            return value

                        field()  # vendor
                        if pos + 4 > len(data):
                            raise TagError("truncated_frame")
                        count = int.from_bytes(data[pos : pos + 4], "little")
                        pos += 4
                        for _ in range(count):
                            item = field()
                            key, sep, value = item.partition(b"=")
                            if sep and key.upper() in (b"LYRICS", b"UNSYNCEDLYRICS"):
                                try:
                                    add(key.decode("ascii").upper(), None, value.decode("utf-8"))
                                except UnicodeError as e:
                                    raise TagError("undecodable_text") from e
                    if block[0] & 0x80:
                        break
            else:
                raise TagError("unsupported_container")
        reason = (
            None
            if selected
            else ("empty_tag" if tags and any(not t["synchronised"] for t in tags) else "no_tag")
        )
    except TagError as e:
        selected, reason = None, str(e)
    except OSError:
        selected, reason = None, "unreadable_file"
    report = {
        "status": "ok" if selected else "failed",
        "reason": reason,
        "tags": tags,
        "selected": {"kind": selected[1], "language": selected[2]} if selected else None,
    }
    return (selected[0] if selected else None), report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("audio", type=Path)
    args = ap.parse_args(argv)
    try:
        out = args.out.resolve()
        if not out.is_relative_to(resolve("USN_WORK_DIR")):
            raise PathError("USN_WORK_DIR", "output outside work directory")
        if any(
            (out / name).exists() or (out / name).is_symlink()
            for name in ("lyrics.txt", "report.json")
        ):
            raise PathError("USN_WORK_DIR", "output files already exist")
        lyrics, report = inspect(args.audio)
        out.mkdir(parents=True, exist_ok=True)
        if lyrics is not None:
            (out / "lyrics.txt").write_bytes(lyrics)
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    except PathError as e:
        return fail_json(e)
    print(json.dumps(report, indent=2))
    return 0 if lyrics is not None else 1


if __name__ == "__main__":
    sys.exit(main())
