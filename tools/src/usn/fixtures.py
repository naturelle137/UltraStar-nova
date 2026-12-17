# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-fixtures: seeded synthetic DS-FIX fixtures (DR-N02, DR-DX06, ADR-0022).

ds-fix-txt   classic .txt for every DR-IF02 variant class and defect cases, each with an
             oracle JSON; synthetic text only; may be committed under tests/fixtures/txt/.
ds-fix-audio harmonic tone with light vibrato (48 kHz mono WAV, AT-01) from the generated
             note sequences plus the sync song (click markers + marker JSON); written only
             under USN_WORK_DIR (never committed, check.sh guard).

ds-syn       `synth`: DS-SYN synthetic performance rendered from a song model (classic .txt or
             song-model JSON) with a graded error family (perfect, detune, shift, silence) and a
             truth JSON; written only under USN_WORK_DIR.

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
import tomllib
import wave
from dataclasses import dataclass, field
from pathlib import Path

from usn import fetch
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
    "library-tags",
)

# UltraStar 1.1.0 library tags of the `library-tags` variant (PFS-32); #TAGS is a comma list.
LIBRARY_TAG_HEADERS = {
    "LANGUAGE": "German",
    "YEAR": "1987",
    "GENRE": "Pop",
    "EDITION": "Synthetic Hits",
    "TAGS": "Party, Ballade ,, Café",
    "CREATOR": "USN Fixture Generator",
    "PROVIDEDBY": "usn-tests",
    "VOCALS": "library-tags.vocals.wav",
}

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
    if fid == "library-tags":
        s = mk()
        return s, _encode(render_txt(s, fid, version="1.1.0", extra=LIBRARY_TAG_HEADERS), "utf-8")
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


def _add_note(
    buf: list[float],
    s0: int,
    s1: int,
    base: float,
    partials: tuple[int, ...] = (1, 2, 3, 4),
    vib_semitones: float = 0.2,
) -> None:
    """Add one note (harmonic partials, 5.5 Hz vibrato fading in over 150 ms) to `buf`."""
    phase, fade = 0.0, int(0.01 * SAMPLE_RATE)
    for i in range(s1 - s0):
        t = i / SAMPLE_RATE
        vib = vib_semitones * min(1.0, t / 0.15) * math.sin(2 * math.pi * 5.5 * t)
        phase += 2 * math.pi * base * 2 ** (vib / 12) / SAMPLE_RATE
        env = min(1.0, i / fade, (s1 - s0 - i) / fade)
        buf[s0 + i] += 0.25 * env * sum(math.sin(k * phase) / k for k in partials)


def render_tone(song: Song, tail_s: float = 0.3) -> tuple[list[float], list[dict]]:
    """Harmonic tone (4 partials) with light vibrato (5.5 Hz, +-0.2 semitone) per note."""
    notes = [n for v in song.voices for line in v for n in line]
    total = song.beat_time(max(n.start + n.duration for n in notes)) + tail_s
    buf = [0.0] * int(total * SAMPLE_RATE)
    truth = []
    for n in notes:
        t0, t1 = song.beat_time(n.start), song.beat_time(n.start + n.duration)
        s0, s1 = int(round(t0 * SAMPLE_RATE)), int(round(t1 * SAMPLE_RATE))
        base = 440.0 * 2 ** ((60 + n.pitch - 69) / 12)
        _add_note(buf, s0, s1, base)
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


# --- DS-SYN: synthetic performances with graded error families (metrics.md DS-SYN) ---------

SYN_FAMILIES = ("perfect", "detune", "shift", "silence")
DETUNE_CENTS = 300  # DS-SYN: detuned notes are sung 300 cents (3 semitones) too high
PITCHED_KINDS = ("normal", "golden")  # freestyle/rap carry no pitch truth and render silent
SYN_TAIL_S = 0.3


def _share_count(n: int, share: float) -> int:
    return min(n, int(math.floor(n * share / 100 + 0.5)))  # round half up


def synth(
    model: dict,
    family: str,
    level: float | None = None,
    seed: int = DEFAULT_SEED,
    transpose: int = 0,
    timbre: str = "harmonic",
    vibrato_cents: float = 20.0,
    audio: bool = True,
) -> tuple[list[float], dict]:
    """Render a DS-SYN performance of a song model; return (samples, truth).

    perfect  reference pitch (+ `transpose` semitones into the chosen voice register), exact timing.
    detune   `level` percent of the pitched notes (rounded half up; a seeded permutation, so the
             sets of 30/60/100 % are nested) sung 300 cents high.
    shift    every note starts `level` UltraStar beats late (duration unchanged).
    silence  nothing is sung (all-zero samples of the full length).
    Pitched notes are `normal` and `golden`; freestyle/rap notes are never sung. The truth JSON
    holds exact onset and f0 per note and carries no lyric text. `audio=False` returns the
    same truth with empty samples (no rendering).
    """
    if family not in SYN_FAMILIES:
        raise ValueError(f"unknown family {family!r}")
    if family in ("detune", "shift"):
        if level is None or level < 0 or (family == "detune" and level > 100):
            raise ValueError(f"family {family} needs --level (detune 0..100 %, shift >= 0 beats)")
    elif level is not None:
        raise ValueError(f"family {family} takes no --level")
    if timbre not in ("harmonic", "pure"):
        raise ValueError(f"unknown timbre {timbre!r}")
    beat_s = model["timing"]["beat_s"]
    notes = [
        (vi, n)
        for vi, v in enumerate(model["voices"])
        for line in v["lines"]
        for n in line["notes"]
    ]
    if not notes:
        raise ValueError("song model has no notes")
    pitched = [i for i, (_, n) in enumerate(notes) if n["kind"] in PITCHED_KINDS]
    pset, detuned = set(pitched), set()
    if family == "detune":
        order = pitched[:]
        _rng(seed, "synth-detune").shuffle(order)
        detuned = set(order[: _share_count(len(pitched), level)])
    shift_s = level * beat_s if family == "shift" else 0.0
    partials = (1, 2, 3, 4) if timbre == "harmonic" else (1,)
    last = max(n["start_s"] + n["duration_s"] for _, n in notes)
    buf = [0.0] * int((last + shift_s + SYN_TAIL_S) * SAMPLE_RATE) if audio else []
    out = []
    for i, (vi, n) in enumerate(notes):
        sung = family != "silence" and i in pset
        cents = DETUNE_CENTS if i in detuned else 0
        ref_f0 = 440.0 * 2 ** ((n["pitch"] + transpose - 69) / 12)
        f0 = ref_f0 * 2 ** (cents / 1200)
        t0, t1 = n["start_s"] + shift_s, n["start_s"] + n["duration_s"] + shift_s
        if sung and audio:
            s0, s1 = int(round(t0 * SAMPLE_RATE)), int(round(t1 * SAMPLE_RATE))
            _add_note(buf, s0, s1, f0, partials, vibrato_cents / 100)
        out.append(
            {
                "index": i,
                "voice": vi,
                "kind": n["kind"],
                "pitched": i in pset,
                "sung": sung,
                "ref_start_s": n["start_s"],
                "ref_end_s": n["start_s"] + n["duration_s"],
                "ref_pitch": n["pitch"],
                "ref_f0_hz": ref_f0,
                "start_s": t0,
                "end_s": t1,
                "f0_hz": f0,
                "detune_cents": cents,
                "shift_beats": level if family == "shift" else 0,
            }
        )
    pn = len(pitched)
    truth = {
        "schema": "usn.ds-syn-truth/0",
        "family": family,
        "level": level,
        "seed": seed,
        "transpose_semitones": transpose,
        "timbre": timbre,
        "vibrato_cents": vibrato_cents,
        "vibrato_hz": 5.5,
        "sample_rate": SAMPLE_RATE,
        "beat_s": beat_s,
        "pitched_notes": pn,
        "detuned_notes": len(detuned),
        "detuned_share": 100 * len(detuned) / pn if pn else 0.0,
        "notes": out,
    }
    return buf, truth


def load_model(path: Path) -> dict:
    """Song model from a classic .txt (reference codec) or a song-model v0 JSON."""
    from usn import codec, songmodel

    if path.suffix.lower() == ".json":
        model = json.loads(path.read_text(encoding="utf-8"))
        problems = songmodel.verify_model(model)
        if problems:
            raise ValueError("invalid song model: " + "; ".join(problems[:3]))
        return model
    res = codec.parse(path.read_bytes())
    if res.model is None:
        raise ValueError("cannot parse song: " + ", ".join(r.code for r in res.reasons))
    return res.model


def write_synth(out: Path, name: str, model: dict, family: str, level, **kw) -> dict:
    buf, truth = synth(model, family, level, **kw)
    tag = family if level is None else f"{family}-{level:g}"
    wav = out / f"{name}.{tag}.wav"
    truth["pcm_sha256"] = _write_wav(wav, _pcm_bytes(buf))
    (out / f"{name}.{tag}.truth.json").write_text(json.dumps(truth, indent=2) + "\n")
    return {"wav": str(wav), "pcm_sha256": truth["pcm_sha256"]}


def _fetch_cmd(a) -> int:
    try:
        res = {}
        df = tomllib.loads((Path(__file__).parent / "bcal-v0.1.toml").read_text())
        if a.which in ("free-songs", "bcal-v0"):
            ids = df["songs"] if a.which == "bcal-v0" else a.id
            res["songs"] = fetch.fetch_songs(resolve("USN_WORK_DIR"), ids)
        if a.which in ("bcal-v0-model", "bcal-v0"):
            res["model"] = fetch.fetch_model(resolve("USN_MODEL_DIR"), df["model_manifest"])
    except PathError as e:
        return fail_json(e)
    except (fetch.FetchError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps({"ok": True, **res}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-fixtures")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate a seeded fixture set")
    g.add_argument("--set", required=True, choices=["ds-fix-txt", "ds-fix-audio"], dest="which")
    g.add_argument("--seed", type=int, default=DEFAULT_SEED)
    g.add_argument("--out", type=Path, help="ds-fix-txt only (default tests/fixtures/txt)")
    lf = sub.add_parser("library-fault", help="DS-LIB-FAULT library + oracle under USN_WORK_DIR")
    lf.add_argument("--seed", type=int, default=DEFAULT_SEED)
    lf.add_argument("--out", required=True, type=Path, help="empty dir inside USN_WORK_DIR")
    lf.add_argument("--audio-only", action="store_true", help="the plain-audio tree (WP-M4-11)")
    y = sub.add_parser("synth", help="render a DS-SYN performance (WAV + truth JSON)")
    y.add_argument("--song", required=True, type=Path, help="classic .txt or song-model .json")
    y.add_argument("--family", required=True, choices=SYN_FAMILIES)
    y.add_argument("--level", type=float, help="detune: percent of notes; shift: UltraStar beats")
    y.add_argument("--seed", type=int, default=DEFAULT_SEED)
    y.add_argument("--transpose", type=int, default=0, help="semitones (voice register)")
    y.add_argument("--timbre", choices=["harmonic", "pure"], default="harmonic")
    y.add_argument("--vibrato-cents", type=float, default=20.0)
    f = sub.add_parser("fetch", help="fetch hash-pinned free songs / B-CAL model (fail closed)")
    f.add_argument(
        "--set", required=True, choices=["free-songs", "bcal-v0-model", "bcal-v0"], dest="which"
    )
    f.add_argument("--id", action="append", help="free-songs only: song id (repeatable)")
    ls = sub.add_parser("library-scale", help="DS-LIB-SCALE synthetic library (WP-M2-02)")
    ls.add_argument("--size", required=True, type=int, choices=[500, 5000, 10000])
    ls.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ls.add_argument("--out", required=True, type=Path, help="directory under USN_WORK_DIR")
    q = sub.add_parser("queries", help="DS-Q query set with oracle results (WP-M2-02)")
    q.add_argument("--library", required=True, type=Path, help="library-scale output directory")
    q.add_argument("--out", required=True, type=Path, help="JSON file under USN_WORK_DIR")
    q.add_argument("--per-class", type=int, default=20)
    a = ap.parse_args(argv)
    if a.cmd == "library-fault":
        from usn import libfault

        try:
            res = libfault.generate(a.out, a.seed, a.audio_only)
        except PathError as e:
            return fail_json(e)
        except OSError as e:
            print(json.dumps({"ok": False, "error": str(e)}))
            return 2
        print(json.dumps({"ok": True, "set": "ds-lib-fault", "seed": a.seed, **res}))
        return 0
    if a.cmd == "fetch":
        return _fetch_cmd(a)
    if a.cmd in ("library-scale", "queries"):
        from usn import libscale

        try:
            work = resolve("USN_WORK_DIR")
            target = a.out.resolve()
            if not target.is_relative_to(work):
                raise PathError("USN_WORK_DIR", "--out must be under USN_WORK_DIR")
            if a.cmd == "library-scale":
                m = libscale.write_library(target, a.size, a.seed)
                res = {"set": "DS-LIB-SCALE", "size": m["size"], "seed": a.seed, "dir": str(target)}
            else:
                man = json.loads((a.library / "library.json").read_text())
                qset = libscale.make_queries(man, a.per_class)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(qset, ensure_ascii=False, indent=1) + "\n")
                res = {"set": "DS-Q", "queries": len(qset["queries"]), "file": str(target)}
        except PathError as e:
            return fail_json(e)
        except (OSError, ValueError, KeyError) as e:
            print(json.dumps({"ok": False, "error": str(e)}))
            return 2
        print(json.dumps({"ok": True, **res}))
        return 0
    if a.cmd == "synth":
        try:
            out = resolve("USN_WORK_DIR") / "synth"
            model = load_model(a.song)
            res = write_synth(
                out,
                a.song.stem,
                model,
                a.family,
                a.level,
                seed=a.seed,
                transpose=a.transpose,
                timbre=a.timbre,
                vibrato_cents=a.vibrato_cents,
            )
        except PathError as e:
            return fail_json(e)
        except (OSError, ValueError) as e:
            print(json.dumps({"ok": False, "error": str(e)}))
            return 2
        print(json.dumps({"ok": True, "family": a.family, "level": a.level, "seed": a.seed, **res}))
        return 0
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
