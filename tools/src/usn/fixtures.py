# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-fixtures: seeded synthetic DS-FIX fixtures (DR-N02, DR-DX06, ADR-0022).

ds-fix-txt   classic .txt for every DR-IF02 variant class and defect cases, each with an
             oracle JSON; synthetic text only; may be committed under tests/fixtures/txt/.
ds-fix-audio harmonic tone with light vibrato (48 kHz mono WAV, AT-01) from the generated
             note sequences plus the sync song (click markers + marker JSON); written only
             under USN_WORK_DIR (never committed, check.sh guard).

Same seed -> identical output. Only the standard library is used. The reason ids are the
codes of the codec conformance catalogue (tests/conformance/codec/reason-codes.yaml).
"""

import argparse
import array
import hashlib
import json
import math
import random
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path

from usn.paths import REPO_ROOT, PathError, fail_json, resolve

DEFAULT_SEED = 1
TXT_DIR = REPO_ROOT / "tests" / "fixtures" / "txt"
SAMPLE_RATE = 48_000
CLICK_BLOCK = 512  # processing block (samples) within which click times must be recoverable

# Classic note-line markers (DR-IF02 note kinds).
KIND_MARK = {"normal": ":", "golden": "*", "freestyle": "F", "rap": "R", "rap-golden": "G"}
SYLLABLES = ["ba", "ko", "lu", "mi", "ne", "ra", "so", "ti", "vu", "da", "fe", "gi", "ho", "pa"]
UMLAUT_SYLLABLES = ["mö", "kü", "bä", "fü", "ße"]  # legacy 8-bit encoding variants

# DR-IF02 variant classes; every one needs >= 1 fixture.
VARIANT_CLASSES = (
    "version-modern",
    "header-legacy-mp3",
    "encoding-utf8-bom",
    "encoding-legacy-8bit",
    "line-endings-crlf",
    "bpm-decimal-comma",
    "relative-mode",
    "duet",
    "note-kinds",
    "timing-tags",
    "medley-preview",
    "sync-song",
)

# Defect id -> (status, reason ids). Statuses: fatal | warning.
DEFECTS = {
    "empty-file": ("fatal", ["RC-TXT-FILE-EMPTY"]),
    "missing-bpm": ("fatal", ["RC-TXT-HDR-BPM-MISSING"]),
    "invalid-bpm": ("fatal", ["RC-TXT-HDR-BPM-INVALID"]),
    "missing-audio": ("fatal", ["RC-TXT-HDR-AUDIO-MISSING"]),
    "missing-title": ("warning", ["RC-TXT-HDR-TITLE-MISSING"]),
    "invalid-gap": ("warning", ["RC-TXT-HDR-GAP-INVALID"]),
    "duplicate-header": ("warning", ["RC-TXT-HDR-DUPLICATE"]),
    "unsupported-version": ("fatal", ["RC-TXT-VERSION-UNSUPPORTED"]),
    "invalid-utf8": ("fatal", ["RC-TXT-ENC-INVALID-UTF8"]),
    "missing-end-marker": ("warning", ["RC-TXT-BODY-END-MISSING"]),
    "no-notes": ("fatal", ["RC-TXT-BODY-NO-NOTES"]),
    "malformed-note": ("fatal", ["RC-TXT-NOTE-MALFORMED"]),
    "unknown-note-kind": ("warning", ["RC-TXT-NOTE-KIND-UNKNOWN"]),
    "overlapping-notes": ("warning", ["RC-TXT-NOTE-OVERLAP"]),
    "zero-duration": ("warning", ["RC-TXT-NOTE-ZERO-DURATION"]),
    "non-monotonic-start": ("fatal", ["RC-TXT-NOTE-ORDER"]),
    "bpm-change-unsupported": ("fatal", ["RC-TXT-BPM-CHANGE-UNSUPPORTED"]),
    "encoding-unsupported": ("fatal", ["RC-TXT-ENC-UNSUPPORTED"]),
    "invalid-header-value": ("warning", ["RC-TXT-HDR-VALUE-INVALID"]),
}


@dataclass
class Note:
    start: int  # absolute beat
    duration: int  # beats
    pitch: int  # classic pitch (0 = C4)
    kind: str
    text: str


@dataclass
class Song:
    bpm: float  # file BPM (beats of 1/4 quarter; seconds per beat = 15 / bpm)
    gap_ms: int
    voices: list[list[list[Note]]]  # voices -> lines -> notes
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def sec_per_beat(self) -> float:
        return 15.0 / self.bpm

    def beat_time(self, beat: int) -> float:
        return self.gap_ms / 1000 + beat * self.sec_per_beat


def _rng(seed: int, fid: str) -> random.Random:
    return random.Random(f"usn-fixtures:{seed}:{fid}")  # str seeding is version-stable (sha512)


def make_song(
    rng: random.Random,
    voices: int = 1,
    lines: int = 3,
    syllables: list[str] | None = None,
    kinds: tuple[str, ...] = ("normal",),
    bpm: float | None = None,
) -> Song:
    pool = syllables or SYLLABLES
    out: list[list[list[Note]]] = []
    for _ in range(voices):
        beat, pitch, vlines = rng.randrange(0, 8), rng.randrange(0, 8), []
        for _li in range(lines):
            line = []
            for _ in range(rng.randrange(3, 5)):
                dur = rng.randrange(2, 7)
                pitch = min(14, max(-4, pitch + rng.randrange(-3, 4)))
                kind = kinds[rng.randrange(len(kinds))] if len(kinds) > 1 else kinds[0]
                text = rng.choice(pool) + (" " if rng.randrange(3) == 0 else "")
                line.append(Note(beat, dur, pitch, kind, text))
                beat += dur + rng.randrange(0, 2)
            line[-1].text = line[-1].text.rstrip() + " "
            vlines.append(line)
            beat += 4
        out.append(vlines)
    if len(kinds) > 1:  # guarantee every requested kind occurs
        flat = [n for v in out for ln in v for n in ln]
        for i, k in enumerate(kinds):
            flat[i].kind = k
    return Song(bpm or rng.choice([120.0, 150.0, 180.0, 240.0]), rng.randrange(0, 2000, 10), out)


def song_model(song: Song) -> dict:
    """Language-neutral expected model (absolute beats) used as variant oracle."""
    return {
        "bpm": song.bpm,
        "gap_ms": song.gap_ms,
        "voices": [
            {
                "lines": [
                    [
                        {
                            "start": n.start,
                            "duration": n.duration,
                            "pitch": n.pitch,
                            "kind": n.kind,
                            "text": n.text,
                        }
                        for n in line
                    ]
                    for line in v
                ]
            }
            for v in song.voices
        ],
    }


def _num(x: float, comma: bool = False) -> str:
    s = f"{x:g}"
    return s.replace(".", ",") if comma else s


def render_txt(
    song: Song,
    fid: str,
    *,
    version: str | None = "1.0.0",
    audio_tag: str = "AUDIO",
    relative: bool = False,
    bpm_comma: bool = False,
    extra: dict[str, str] | None = None,
) -> list[str]:
    """Header + body lines (no line endings)."""
    h = []
    if version:
        h.append(f"#VERSION:{version}")
    h += [f"#TITLE:Synthetic Song {fid}", "#ARTIST:USN Fixture Generator"]
    h += [f"#{audio_tag}:{fid}.wav", f"#BPM:{_num(song.bpm, bpm_comma)}"]
    h.append(f"#GAP:{song.gap_ms}")
    if relative:
        h.append("#RELATIVE:YES")
    h += [f"#{k}:{v}" for k, v in (extra or {}).items()]
    body = []
    for vi, voice in enumerate(song.voices):
        if len(song.voices) > 1:
            body.append(f"P{vi + 1}")
        offset = 0
        for li, line in enumerate(voice):
            for n in line:
                s = n.start - offset if relative else n.start
                body.append(f"{KIND_MARK[n.kind]} {s} {n.duration} {n.pitch} {n.text}")
            if li + 1 < len(voice):
                nxt = voice[li + 1][0].start
                end = line[-1].start + line[-1].duration
                if relative:
                    body.append(f"- {end - offset} {nxt - offset}")
                    offset = nxt
                else:
                    body.append(f"- {end}")
    body.append("E")
    return h + body


def _encode(lines: list[str], enc: str, eol: str = "\n") -> bytes:
    return (eol.join(lines) + eol).encode(enc)


def _header_end(lines: list[str]) -> int:
    return max(i for i, ln in enumerate(lines) if ln.startswith("#")) + 1


def _variant(fid: str, seed: int) -> tuple[Song, bytes]:
    rng = _rng(seed, fid)
    mk = lambda **kw: make_song(rng, **kw)  # noqa: E731
    if fid == "version-modern":
        s = mk()
        return s, _encode(render_txt(s, fid), "utf-8")
    if fid == "header-legacy-mp3":
        s = mk()
        return s, _encode(render_txt(s, fid, version=None, audio_tag="MP3"), "utf-8")
    if fid == "encoding-utf8-bom":
        s = mk(syllables=UMLAUT_SYLLABLES)
        return s, _encode(render_txt(s, fid), "utf-8-sig")
    if fid == "encoding-legacy-8bit":
        s = mk(syllables=UMLAUT_SYLLABLES)
        return s, _encode(render_txt(s, fid, version=None, audio_tag="MP3"), "cp1252")
    if fid == "line-endings-crlf":
        s = mk()
        return s, _encode(render_txt(s, fid), "utf-8", "\r\n")
    if fid == "bpm-decimal-comma":
        s = mk(bpm=127.5)
        return s, _encode(render_txt(s, fid, bpm_comma=True), "utf-8")
    if fid == "relative-mode":
        s = mk()
        return s, _encode(render_txt(s, fid, relative=True), "utf-8")
    if fid == "duet":
        s = mk(voices=2)
        return s, _encode(render_txt(s, fid), "utf-8")
    if fid == "note-kinds":
        s = mk(lines=4, kinds=tuple(KIND_MARK))
        return s, _encode(render_txt(s, fid), "utf-8")
    if fid == "timing-tags":
        s = mk()
        x = {"START": "1.5", "END": "9000", "VIDEO": f"{fid}.mp4", "VIDEOGAP": "-0.5"}
        return s, _encode(render_txt(s, fid, extra=x), "utf-8")
    if fid == "medley-preview":
        s = mk()
        x = {"PREVIEWSTART": "2.5", "MEDLEYSTARTBEAT": "8", "MEDLEYENDBEAT": "40"}
        return s, _encode(render_txt(s, fid, extra=x), "utf-8")
    if fid == "sync-song":
        s = sync_song(seed)
        return s, _encode(render_txt(s, fid), "utf-8")
    raise KeyError(fid)


def _defect(fid: str, seed: int) -> bytes:
    rng = _rng(seed, fid)
    s = make_song(rng)
    lines = render_txt(s, fid)
    he = _header_end(lines)
    first_note = he  # no duet: the body starts right after the header

    def drop(prefix: str) -> None:
        lines.remove(next(ln for ln in lines if ln.startswith(prefix)))

    if fid == "empty-file":
        return b""
    if fid == "missing-bpm":
        drop("#BPM:")
    elif fid == "invalid-bpm":
        lines[lines.index(next(ln for ln in lines if ln.startswith("#BPM:")))] = "#BPM:fast"
    elif fid == "missing-audio":
        drop("#AUDIO:")
    elif fid == "missing-title":
        drop("#TITLE:")
    elif fid == "invalid-gap":
        lines[lines.index(next(ln for ln in lines if ln.startswith("#GAP:")))] = "#GAP:soon"
    elif fid == "duplicate-header":
        lines.insert(he, f"#BPM:{_num(s.bpm)}")
    elif fid == "unsupported-version":
        lines[0] = "#VERSION:9.9.0"
    elif fid == "invalid-utf8":
        return _encode(lines, "utf-8") + b"#COMMENT:\xff\xfe\n"
    elif fid == "missing-end-marker":
        lines.pop()
    elif fid == "no-notes":
        lines = lines[:he] + ["E"]
    elif fid == "malformed-note":
        lines[first_note] = ": abc 4 5 ba "
    elif fid == "unknown-note-kind":
        lines[first_note] = "X " + lines[first_note][2:]
    elif fid == "overlapping-notes":
        n0, n1 = s.voices[0][0][:2]
        lines[first_note + 1] = f": {n0.start + 1} {n1.duration} {n1.pitch} {n1.text}"
    elif fid == "zero-duration":
        p = lines[first_note].split(" ", 4)
        lines[first_note] = f"{p[0]} {p[1]} 0 {p[3]} {p[4]}"
    elif fid == "non-monotonic-start":
        n1 = s.voices[0][0][1]
        lines[first_note + 1] = f": {max(0, s.voices[0][0][0].start - 3)} 2 {n1.pitch} {n1.text}"
    elif fid == "bpm-change-unsupported":
        lines.insert(first_note + 1, "B 12 140")
    elif fid == "encoding-unsupported":
        lines[0] = "#ENCODING:KLINGON"  # replaces #VERSION: a legacy file with an unknown charset
    elif fid == "invalid-header-value":
        lines.insert(he, "#START:soon")
    else:
        raise KeyError(fid)
    return _encode(lines, "utf-8")


def txt_fixtures(seed: int = DEFAULT_SEED) -> dict[str, tuple[bytes, dict]]:
    """id -> (.txt bytes, oracle). Deterministic per seed."""
    out: dict[str, tuple[bytes, dict]] = {}
    for fid in VARIANT_CLASSES:
        song, data = _variant(fid, seed)
        oracle = {
            "id": fid,
            "class": "variant",
            "variant_class": fid,
            "seed": seed,
            "expect": {"status": "ok", "reasons": [], "model": song_model(song)},
        }
        out[fid] = (data, oracle)
    for fid, (status, reasons) in DEFECTS.items():
        oracle = {
            "id": fid,
            "class": "defect",
            "seed": seed,
            "expect": {"status": status, "reasons": reasons},
        }
        out[fid] = (_defect(fid, seed), oracle)
    return out


def write_txt_set(out: Path, seed: int = DEFAULT_SEED) -> list[str]:
    ids = []
    for fid, (data, oracle) in txt_fixtures(seed).items():
        d = out / fid
        d.mkdir(parents=True, exist_ok=True)
        (d / "input.txt").write_bytes(data)
        (d / "oracle.json").write_text(json.dumps(oracle, indent=2) + "\n")
        ids.append(fid)
    return ids


# --- audio -----------------------------------------------------------------------------


def sync_song(seed: int = DEFAULT_SEED, markers: int = 10) -> Song:
    """Single-voice song with 1-beat notes at known times; clicks are placed on note starts.

    240 BPM -> 62.5 ms per beat -> every beat is exactly 3000 samples at 48 kHz.
    """
    rng = _rng(seed, "sync-song")
    beat, notes = 8, []
    for _ in range(markers):
        notes.append(Note(beat, 1, 0, "normal", "ba "))
        beat += rng.randrange(8, 25)
    return Song(240.0, 0, [[notes]])


def _pcm_bytes(samples: list[float]) -> bytes:
    a = array.array("h", (int(round(max(-1.0, min(1.0, v)) * 32767)) for v in samples))
    if sys.byteorder == "big":
        a.byteswap()
    return a.tobytes()


def _write_wav(path: Path, pcm: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm)
    return hashlib.sha256(pcm).hexdigest()


def render_tone(song: Song, tail_s: float = 0.3) -> tuple[list[float], list[dict]]:
    """Harmonic tone (4 partials) with light vibrato (5.5 Hz, +-0.2 semitone) per note."""
    notes = [n for v in song.voices for line in v for n in line]
    total = song.beat_time(max(n.start + n.duration for n in notes)) + tail_s
    buf = [0.0] * int(total * SAMPLE_RATE)
    truth = []
    for n in notes:
        t0, t1 = song.beat_time(n.start), song.beat_time(n.start + n.duration)
        s0, s1 = int(round(t0 * SAMPLE_RATE)), int(round(t1 * SAMPLE_RATE))
        base, phase = 440.0 * 2 ** ((60 + n.pitch - 69) / 12), 0.0
        fade = int(0.01 * SAMPLE_RATE)
        for i in range(s1 - s0):
            t = i / SAMPLE_RATE
            f0 = base * 2 ** (0.2 * min(1.0, t / 0.15) * math.sin(2 * math.pi * 5.5 * t) / 12)
            phase += 2 * math.pi * f0 / SAMPLE_RATE
            env = min(1.0, i / fade, (s1 - s0 - i) / fade)
            buf[s0 + i] += 0.25 * env * sum(math.sin(k * phase) / k for k in (1, 2, 3, 4))
        truth.append({"start_s": t0, "end_s": t1, "pitch": n.pitch, "f0_hz": base})
    return buf, truth


def render_clicks(song: Song, tail_s: float = 0.5) -> tuple[list[float], list[dict]]:
    """Quiet 220 Hz bed with a 5 ms Hann-windowed 2 kHz click at every note start."""
    starts = [n.start for line in song.voices[0] for n in line]
    last = song.beat_time(starts[-1])
    buf = [
        0.01 * math.sin(2 * math.pi * 220 * i / SAMPLE_RATE)
        for i in range(int((last + tail_s) * SAMPLE_RATE))
    ]
    n_click, marks = int(0.005 * SAMPLE_RATE), []
    for idx, b in enumerate(starts):
        sample = int(round(song.beat_time(b) * SAMPLE_RATE))
        for i in range(n_click):
            w = 0.5 - 0.5 * math.cos(2 * math.pi * i / n_click)
            buf[sample + i] += 0.9 * w * math.sin(2 * math.pi * 2000 * i / SAMPLE_RATE)
        marks.append({"index": idx, "beat": b, "time_s": sample / SAMPLE_RATE, "sample": sample})
    return buf, marks


def write_audio_set(out: Path, seed: int = DEFAULT_SEED) -> dict:
    """Write WAVs + truth/marker JSON into `out`; return {id: pcm sha256}."""
    hashes = {}
    for fid in ("version-modern", "duet"):
        song, _ = _variant(fid, seed)
        buf, truth = render_tone(song)
        hashes[fid] = _write_wav(out / f"{fid}.wav", _pcm_bytes(buf))
        meta = {"seed": seed, "sample_rate": SAMPLE_RATE, "pcm_sha256": hashes[fid], "notes": truth}
        (out / f"{fid}.notes.json").write_text(json.dumps(meta, indent=2) + "\n")
    song = sync_song(seed)
    buf, marks = render_clicks(song)
    hashes["sync-song"] = _write_wav(out / "sync-song.wav", _pcm_bytes(buf))
    meta = {
        "seed": seed,
        "sample_rate": SAMPLE_RATE,
        "block_samples": CLICK_BLOCK,
        "pcm_sha256": hashes["sync-song"],
        "markers": marks,
    }
    (out / "sync-song.markers.json").write_text(json.dumps(meta, indent=2) + "\n")
    return hashes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-fixtures")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate a seeded fixture set")
    g.add_argument("--set", required=True, choices=["ds-fix-txt", "ds-fix-audio"], dest="which")
    g.add_argument("--seed", type=int, default=DEFAULT_SEED)
    g.add_argument("--out", type=Path, help="ds-fix-txt only (default tests/fixtures/txt)")
    a = ap.parse_args(argv)
    if a.which == "ds-fix-txt":
        ids = write_txt_set(a.out or TXT_DIR, a.seed)
        print(json.dumps({"ok": True, "set": a.which, "seed": a.seed, "count": len(ids)}))
        return 0
    if a.out is not None:
        print(json.dumps({"ok": False, "error": "ds-fix-audio writes only under USN_WORK_DIR"}))
        return 2
    try:
        out = resolve("USN_WORK_DIR") / "fixtures"
    except PathError as e:
        return fail_json(e)
    hashes = write_audio_set(out, a.seed)
    print(
        json.dumps(
            {"ok": True, "set": a.which, "seed": a.seed, "dir": str(out), "pcm_sha256": hashes}
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
