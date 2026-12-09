# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Reference classic UltraStar .txt parser/validator (DR-IF02, WP-M1-09).

parse(bytes) -> Result(status ok|warning|fatal, reasons[], model|None). The model is the song
model v0 (DR-IF01, tests/conformance/song-model/schema-v0.json). Every unsupported or defective
construct yields a catalogued reason code (tests/conformance/codec/reason-codes.yaml); nothing
is misparsed silently. CLI contract: tests/conformance/codec/README.md.
"""

import argparse
import json
import math
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from usn.songmodel import verify_model

SUPPORTED_MAJOR = 1  # #VERSION major; files without #VERSION are legacy (pre-1.0.0)
NOTE_KINDS = {":": "normal", "*": "golden", "F": "freestyle", "R": "rap", "G": "rap-golden"}
MIDI_C4 = 60  # classic pitch 0 = C4
TIME_DIGITS = 6  # seconds are rounded to 1 microsecond

# code -> severity; mirrored by tests/conformance/codec/reason-codes.yaml (test-enforced).
SEVERITY = {
    "RC-TXT-FILE-EMPTY": "fatal",
    "RC-TXT-ENC-INVALID-UTF8": "fatal",
    "RC-TXT-ENC-UNSUPPORTED": "fatal",
    "RC-TXT-VERSION-UNSUPPORTED": "fatal",
    "RC-TXT-HDR-BPM-MISSING": "fatal",
    "RC-TXT-HDR-BPM-INVALID": "fatal",
    "RC-TXT-HDR-AUDIO-MISSING": "fatal",
    "RC-TXT-HDR-TITLE-MISSING": "warning",
    "RC-TXT-HDR-GAP-INVALID": "warning",
    "RC-TXT-HDR-DUPLICATE": "warning",
    "RC-TXT-HDR-VALUE-INVALID": "warning",
    "RC-TXT-BODY-NO-NOTES": "fatal",
    "RC-TXT-BODY-END-MISSING": "warning",
    "RC-TXT-BPM-CHANGE-UNSUPPORTED": "fatal",
    "RC-TXT-NOTE-MALFORMED": "fatal",
    "RC-TXT-NOTE-KIND-UNKNOWN": "warning",
    "RC-TXT-NOTE-OVERLAP": "warning",
    "RC-TXT-NOTE-ZERO-DURATION": "warning",
    "RC-TXT-NOTE-ORDER": "fatal",
}

_ENCODINGS = {"UTF8": "utf-8", "UTF-8": "utf-8", "CP1252": "cp1252", "CP1250": "cp1250",
              "CP1251": "cp1251", "LATIN1": "latin-1", "ISO-8859-1": "latin-1",
              "ISO-8859-2": "iso-8859-2", "ISO-8859-15": "iso-8859-15"}  # fmt: skip
_VOICE = re.compile(r"P(\d+)$")


@dataclass
class Reason:
    code: str
    line: int | None
    message: str

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": SEVERITY[self.code],
            "line": self.line,
            "message": self.message,
        }


@dataclass
class Result:
    reasons: list[Reason] = field(default_factory=list)
    model: dict | None = None

    @property
    def status(self) -> str:
        sev = {SEVERITY[r.code] for r in self.reasons}
        return "fatal" if "fatal" in sev else "warning" if sev else "ok"

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "reasons": [r.as_dict() for r in self.reasons],
            "model": None if self.status == "fatal" else self.model,
        }


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _number(s: str) -> float | None:
    try:
        v = float(s.strip().replace(",", "."))
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def _int(s: str) -> int | None:
    try:
        return int(s)
    except ValueError:
        return None


def _decode(data: bytes, res: Result) -> tuple[str, str] | None:
    """-> (text, encoding label) or None after a fatal reason."""
    if data.startswith(b"\xef\xbb\xbf"):
        data, strict_utf8 = data[3:], True
    else:
        strict_utf8 = False
    head = data.decode("latin-1")  # lossless view for scanning header tags only
    tags = {}
    for ln in head.splitlines():
        if not ln.startswith("#"):
            break
        key, _, val = ln[1:].partition(":")
        tags.setdefault(key.strip().upper(), val.strip())
    m = re.match(r"(\d+)\.", tags.get("VERSION", ""))
    if strict_utf8 or (m and int(m.group(1)) >= 1):
        enc = "utf-8"
    elif "ENCODING" in tags:
        enc = _ENCODINGS.get(tags["ENCODING"].upper())
        if enc is None:
            res.reasons.append(
                Reason("RC-TXT-ENC-UNSUPPORTED", None, f"#ENCODING:{tags['ENCODING']}")
            )
            return None
    else:
        try:  # undeclared: strict UTF-8 first, strict CP1252 only on UTF-8 failure
            return data.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            enc = "cp1252"
    try:
        return data.decode(enc), enc
    except UnicodeDecodeError as e:
        code = "RC-TXT-ENC-INVALID-UTF8" if enc == "utf-8" else "RC-TXT-ENC-UNSUPPORTED"
        res.reasons.append(Reason(code, None, f"bytes not decodable as {enc} at offset {e.start}"))
        return None


@dataclass
class _Note:
    line_no: int
    start: int
    duration: int
    pitch: int
    kind: str
    text: str
    row: int  # index of the line within the voice


def _parse_body(rows: list[tuple[int, str]], relative: bool, res: Result):
    """-> (voices: [(id, [_Note])], end_seen)."""
    voices: list[tuple[str, list[_Note]]] = [("P1", [])]
    offset = row = 0
    end_seen = False

    def bad(no: int, msg: str) -> None:
        res.reasons.append(Reason("RC-TXT-NOTE-MALFORMED", no, msg))

    for no, raw in rows:
        line = raw.strip("\r")
        tok = line.split(" ")
        head = tok[0]
        if head == "E":
            end_seen = True
            break
        if (m := _VOICE.match(head)) and len(tok) == 1:
            vid = f"P{int(m.group(1))}"
            # a repeated header continues that voice (one entry per id)
            known = next((i for i, (v, _) in enumerate(voices) if v == vid), None)
            voices.append(voices.pop(known) if known is not None else (vid, []))
            offset = row = 0
            if len(voices) == 2 and not voices[0][1]:
                voices.pop(0)  # implicit P1 never used
        elif head == "-":
            nums = [_int(t) for t in tok[1:] if t != ""]
            if not nums or None in nums or len(nums) > 2 or (relative and len(nums) != 2):
                bad(no, "line break needs 1 beat (2 in relative mode)")
            else:
                offset += nums[1] if relative else 0
                row += 1
        elif head == "B":
            res.reasons.append(Reason("RC-TXT-BPM-CHANGE-UNSUPPORTED", no, "variable BPM"))
        else:
            parts = line.split(" ", 4)
            nums = [_int(p) for p in parts[1:4]]
            if len(parts) < 4 or None in nums or head == "":
                bad(no, f"expected '<kind> <start> <duration> <pitch> <text>': {line[:40]!r}")
                continue
            if head not in NOTE_KINDS:
                res.reasons.append(Reason("RC-TXT-NOTE-KIND-UNKNOWN", no, f"kind {head!r} skipped"))
                continue
            if nums[1] < 0:
                bad(no, "negative duration")
                continue
            text = parts[4] if len(parts) == 5 else ""
            voices[-1][1].append(
                _Note(
                    no,
                    nums[0] + (offset if relative else 0),
                    nums[1],
                    nums[2],
                    NOTE_KINDS[head],
                    text,
                    row,
                )  # fmt: skip
            )
    return voices, end_seen


def _repair_voice(notes: list[_Note], res: Result) -> list[_Note]:
    """Drop zero-duration notes, flag order breaks, truncate overlaps (-> non-overlap invariant)."""
    out: list[_Note] = []
    for n in notes:
        if n.duration == 0:
            res.reasons.append(Reason("RC-TXT-NOTE-ZERO-DURATION", n.line_no, "note dropped"))
            continue
        if out and n.start < out[-1].start:
            res.reasons.append(Reason("RC-TXT-NOTE-ORDER", n.line_no, "start before previous note"))
        elif out and n.start < out[-1].start + out[-1].duration:
            prev = out[-1]
            res.reasons.append(Reason("RC-TXT-NOTE-OVERLAP", n.line_no, "previous note truncated"))
            prev.duration = n.start - prev.start
            if prev.duration == 0:
                out.pop()
        out.append(n)
    return out


def _tag_num(tags: dict[str, tuple[int, str]], key: str, res: Result) -> float | None:
    if key not in tags:
        return None
    no, raw = tags[key]
    v = _number(raw)
    if v is None:
        res.reasons.append(Reason("RC-TXT-HDR-VALUE-INVALID", no, f"#{key}:{raw}"))
    return v


# 1.1.0 library tags kept in the model only when present: model key -> header tag
_OPTIONAL_META = {"edition": "EDITION", "creator": "CREATOR", "provided_by": "PROVIDEDBY"}


def parse(data: bytes) -> Result:
    res = Result()
    if not data.strip():
        res.reasons.append(Reason("RC-TXT-FILE-EMPTY", None, "no content"))
        return res
    decoded = _decode(data, res)
    if decoded is None:
        return res
    text, encoding = decoded
    text = text.removeprefix("﻿")
    raw_lines = text.split("\n") if "\n" in text or "\r" not in text else text.split("\r")
    rows = [(i + 1, ln) for i, ln in enumerate(raw_lines) if ln.strip("\r") != ""]
    split = next((i for i, (_, ln) in enumerate(rows) if not ln.startswith("#")), len(rows))
    tags: dict[str, tuple[int, str]] = {}
    for no, ln in rows[:split]:
        key, sep, val = ln.removeprefix("#").strip("\r").partition(":")
        key = key.strip().upper()
        if not sep:
            continue
        if key in tags:
            res.reasons.append(Reason("RC-TXT-HDR-DUPLICATE", no, f"#{key} repeated; last wins"))
        tags[key] = (no, val.strip())

    version = tags.get("VERSION", (0, None))[1]
    if version is not None:
        m = re.match(r"(\d+)\.\d+(\.\d+)?$", version)
        if not m or int(m.group(1)) != SUPPORTED_MAJOR:
            res.reasons.append(Reason("RC-TXT-VERSION-UNSUPPORTED", tags["VERSION"][0], version))
    bpm = None
    if "BPM" not in tags:
        res.reasons.append(Reason("RC-TXT-HDR-BPM-MISSING", None, "#BPM absent"))
    elif (bpm := _number(tags["BPM"][1])) is None or bpm <= 0:
        res.reasons.append(Reason("RC-TXT-HDR-BPM-INVALID", tags["BPM"][0], tags["BPM"][1]))
        bpm = None
    audio = (tags.get("AUDIO") or tags.get("MP3") or (0, ""))[1]
    if not audio:
        res.reasons.append(Reason("RC-TXT-HDR-AUDIO-MISSING", None, "#AUDIO/#MP3 absent"))
    title = tags.get("TITLE", (0, ""))[1]
    if not title:
        res.reasons.append(Reason("RC-TXT-HDR-TITLE-MISSING", None, "#TITLE absent or empty"))
    gap_ms = 0.0
    if "GAP" in tags:
        g = _number(tags["GAP"][1])
        if g is None:
            res.reasons.append(Reason("RC-TXT-HDR-GAP-INVALID", tags["GAP"][0], tags["GAP"][1]))
        else:
            gap_ms = g
    relative = tags.get("RELATIVE", (0, ""))[1].upper() in ("YES", "TRUE", "1")
    start, end_ms = _tag_num(tags, "START", res), _tag_num(tags, "END", res)
    video_gap = _tag_num(tags, "VIDEOGAP", res)
    preview = _tag_num(tags, "PREVIEWSTART", res)
    medley_beats = (_tag_num(tags, "MEDLEYSTARTBEAT", res), _tag_num(tags, "MEDLEYENDBEAT", res))
    year = None
    if "YEAR" in tags:
        year = _int(tags["YEAR"][1])
        if year is None:
            res.reasons.append(Reason("RC-TXT-HDR-VALUE-INVALID", tags["YEAR"][0], "#YEAR"))

    voices, end_seen = _parse_body(rows[split:], relative, res)
    voices = [(vid, _repair_voice(notes, res)) for vid, notes in voices]
    if not any(notes for _, notes in voices):
        res.reasons.append(Reason("RC-TXT-BODY-NO-NOTES", None, "no usable notes"))
    elif not end_seen:
        res.reasons.append(Reason("RC-TXT-BODY-END-MISSING", None, "no 'E' marker"))
    if res.status == "fatal" or bpm is None:
        return res

    beat_s, gap_s = 15.0 / bpm, gap_ms / 1000

    def at(beat: float) -> float:
        return round(gap_s + beat * beat_s, TIME_DIGITS)

    def opt(tag: str) -> str | None:
        return _nfc(tags[tag][1]) if tags.get(tag, (0, ""))[1] else None

    tag_list = [t for part in tags.get("TAGS", (0, ""))[1].split(",") if (t := _nfc(part.strip()))]
    out_voices = []
    for vid, notes in voices:
        lines: list[dict] = []
        for n in notes:
            if not lines or n.row != lines[-1]["row"]:
                lines.append({"row": n.row, "notes": []})
            lines[-1]["notes"].append(
                {
                    "start_s": at(n.start),
                    "duration_s": round(n.duration * beat_s, TIME_DIGITS),
                    "start_beat": n.start,
                    "duration_beat": n.duration,
                    "pitch": MIDI_C4 + n.pitch,
                    "kind": n.kind,
                    "text": _nfc(n.text),
                    "confidence": None,
                }
            )
        out_voices.append({"id": vid, "lines": [{"notes": ln["notes"]} for ln in lines]})
    both = None not in medley_beats
    res.model = {
        "schema": "usn.song-model/0",
        "metadata": {
            "title": _nfc(title) or None,
            "artist": opt("ARTIST"),
            "language": opt("LANGUAGE"),
            "year": year,
            "genre": opt("GENRE"),
            **{k: v for k, t in _OPTIONAL_META.items() if (v := opt(t)) is not None},
            **({"tags": tag_list} if tag_list else {}),
        },
        "media": {
            "audio": _nfc(audio),
            "accompaniment": opt("INSTRUMENTAL"),
            **({"vocals": vocals} if (vocals := opt("VOCALS")) else {}),
            "video": opt("VIDEO"),
            "cover": opt("COVER"),
        },
        "timing": {
            "bpm": bpm,
            "beat_s": beat_s,
            "gap_s": gap_s,
            "start_s": start,
            "end_s": None if end_ms is None else round(end_ms / 1000, TIME_DIGITS),
            "video_gap_s": video_gap,
            "preview_start_s": preview,
            "medley": {"start_s": at(medley_beats[0]), "end_s": at(medley_beats[1])}
            if both
            else None,
        },
        "voices": out_voices,
        "segments": [],
        "provenance": {
            "origin": "classic",
            "stamp": None,
            "source": {"format": "ultrastar-txt", "format_version": version, "encoding": encoding},
        },
    }
    return res


_KIND_CHARS = {v: k for k, v in NOTE_KINDS.items()}


def _num(v: float) -> str:
    """Shortest plain decimal: 120.0 -> '120', 1370.5 -> '1370.5'."""
    v = round(v, 9)
    return str(int(v)) if v == int(v) else repr(v)


def write(model: dict) -> bytes:
    """Song model v0 -> classic .txt (UTF-8, #VERSION:1.1.0, absolute beats, LF; KPI-16).

    Raises ValueError for a model that violates schema or invariants. Notes without beats
    (non-classic models) are placed on the beat grid derived from timing.
    """
    if errs := verify_model(model):
        raise ValueError(f"invalid song model: {errs[:3]}")
    t, md, media = model["timing"], model["metadata"], model["media"]
    beat_s, gap_s = t["beat_s"], t["gap_s"]

    def beat(seconds: float) -> int:
        return round((seconds - gap_s) / beat_s)

    tags: list[tuple[str, object]] = [
        ("VERSION", "1.1.0"),
        ("TITLE", md["title"]),
        ("ARTIST", md["artist"]),
        ("LANGUAGE", md["language"]),
        ("YEAR", md["year"]),
        ("GENRE", md["genre"]),
        ("EDITION", md.get("edition")),
        ("TAGS", ",".join(md["tags"]) if md.get("tags") else None),
        ("CREATOR", md.get("creator")),
        ("PROVIDEDBY", md.get("provided_by")),
        ("AUDIO", media["audio"]),
        ("INSTRUMENTAL", media["accompaniment"]),
        ("VOCALS", media.get("vocals")),
        ("VIDEO", media["video"]),
        ("COVER", media["cover"]),
        ("BPM", _num(t["bpm"])),
        ("GAP", _num(gap_s * 1000)),
        ("START", None if t["start_s"] is None else _num(t["start_s"])),
        ("END", None if t["end_s"] is None else _num(t["end_s"] * 1000)),
        ("VIDEOGAP", None if t["video_gap_s"] is None else _num(t["video_gap_s"])),
        ("PREVIEWSTART", None if t["preview_start_s"] is None else _num(t["preview_start_s"])),
    ]
    if t["medley"]:
        tags += [
            ("MEDLEYSTARTBEAT", beat(t["medley"]["start_s"])),
            ("MEDLEYENDBEAT", beat(t["medley"]["end_s"])),
        ]
    out = [f"#{k}:{v}" for k, v in tags if v is not None]

    def start(n: dict) -> int:
        return n["start_beat"] if n["start_beat"] is not None else beat(n["start_s"])

    def length(n: dict) -> int:
        d = n["duration_beat"]
        return d if d is not None else max(1, round(n["duration_s"] / beat_s))

    multi = len(model["voices"]) > 1
    for voice in model["voices"]:
        if multi:
            out.append(voice["id"])
        for i, line in enumerate(voice["lines"]):
            if i:
                last = voice["lines"][i - 1]["notes"][-1]
                out.append(f"- {start(last) + length(last)}")
            out += [
                f"{_KIND_CHARS[n['kind']]} {start(n)} {length(n)} "
                f"{n['pitch'] - MIDI_C4} {n['text']}"
                for n in line["notes"]
            ]
    out.append("E")
    return ("\n".join(out) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-codec", description="Reference classic .txt codec")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse", help="parse a .txt; JSON verdict on stdout")
    p.add_argument("file", type=Path)
    w = sub.add_parser("write", help="write a song model v0 JSON as classic .txt on stdout")
    w.add_argument("file", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "write":
        try:
            sys.stdout.buffer.write(write(json.loads(a.file.read_text(encoding="utf-8"))))
        except OSError as e:
            print(f"usn-codec: {e}", file=sys.stderr)
            return 2
        except ValueError as e:  # includes JSON decode errors and invalid models
            print(f"usn-codec: {e}", file=sys.stderr)
            return 1
        return 0
    try:
        data = a.file.read_bytes()
    except OSError as e:
        print(f"usn-codec: {e}", file=sys.stderr)
        return 2
    out = parse(data).as_dict()
    print(json.dumps(out, ensure_ascii=False))
    return 1 if out["status"] == "fatal" else 0


if __name__ == "__main__":
    sys.exit(main())
