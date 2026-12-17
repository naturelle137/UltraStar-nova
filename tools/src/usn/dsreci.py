# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-dsreci: owner recording package for DS-REC-I (WP-M4-01, VM-07, OQ-16, DR-N31).

songs     pick >= 20 solo songs with classic data and an original mix from the corpus manifest,
          mixed registers and languages, DS-HO membership stated per song (KPI-G40); list and
          printable sheet go to USN_WORK_DIR/ds-rec-i, never into the repository.
consent   record the consent of one singer (scope: local evaluation only).
session   record the takes of one singer: count-in click, original on the headphones, dry 48 kHz
          mono WAV from the microphone; resumable, every take checked on the spot.
          With --gui the game window plays the song instead (lyrics and note lanes of the classic
          .txt shown, the original on the headphones) and the game writes the dry take
          (`--usn-record-wav`, issue #758); same checks, same take manifest.
validate  check the take manifest against the VM-07 protocol (format, clipping, consent, take
          counts, bleed of the song into the take); lyric-free JSON report.

Everything stays in USN_WORK_DIR/ds-rec-i: titles, audio and takes are never committed, never
used for training (ADR-0006). The take manifest holds pseudonymous singer ids, hashes and
consent records, no names, no lyrics.
"""

import argparse
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
import wave
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve, resample_poly

from usn import codec, corpus, refscreen
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

SONGS_SCHEMA = "usn.dsreci-songs/1"
TAKES_SCHEMA = "usn.dsreci-takes/1"
RUN = "ds-rec-i"
RATE = 48000
SCOPE = "local evaluation only"
MIN_SONGS = 20  # DS-REC-I target size
MIN_TAKES = 2  # per singer-song
MIN_POOR = 4  # deliberately poor takes in total
MAX_SONG_S = 300.0
MAX_RAP_SHARE = 0.05
HO_SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
MANIFEST = "manifests/corpus-v2.jsonl"  # the manifest split-v2 was frozen from
COUNT_IN_BEATS = 4
BEAT_S = 0.5
COUNT_IN_S = COUNT_IN_BEATS * BEAT_S  # the song starts exactly here in the playback stream
RECORD_LEAD_S = 0.3  # the recorder runs this long before playback starts
RECORD_TAIL_S = 1.0
CLIP_LEVEL = 32700  # of 32767; more than CLIP_SAMPLES samples at or above = clipped
CLIP_SAMPLES = 3
MIN_PEAK = 0.02  # a take whose peak stays below is silent (microphone muted or not connected)
BLEED_BLOCK_S = 2.0
BLEED_LAG_S = 0.75
BLEED_RATE = 8000
BLEED_BLOCKS = 40  # blocks examined per take, spread over the take
BLEED_PEAK = 0.1  # the lag-wise mean of the block correlations must peak at least this high ...
BLEED_RATIO = 25.0  # ... and this many times above its median (a peak, not a plateau)
# Waveform correlation of single blocks is not specific: in-tune singing of tonal songs passes
# any per-block threshold (owner take 2026-12-16). A singer's phase is random per block, so the
# signed correlations of many blocks cancel at every lag; leakage keeps one delay, so they add
# up at that lag. The thresholds are [PROPOSAL], tuned on synthetic takes only.
# RC-REC-BLEED stays a suspicion: kept and flagged (bleed_suspect), warning, never deleted.
SOFT_CODES = {"RC-REC-BLEED"}
REJECTED_DIR = "verworfen"  # takes/<singer>/verworfen/: rejected takes stay for listening

CONSENT_TEXT = (
    "Ich willige ein, dass meine Gesangsaufnahmen für das Projekt UltraStar nova ausschließlich "
    "zur lokalen Auswertung (Messung der Notenvergabe) auf dem Entwicklungsrechner verwendet "
    "werden. Die Aufnahmen werden nicht veröffentlicht, nicht weitergegeben, nicht in das "
    "Repository übernommen und nicht zum Training von Modellen genutzt. Ich kann die Einwilligung "
    "jederzeit widerrufen; die Aufnahmen werden dann gelöscht."
)
CONSENT_SHA256 = hashlib.sha256(CONSENT_TEXT.encode()).hexdigest()


class DsreciError(Exception):
    pass


def _work(work: Path | None = None) -> Path:
    return (work or resolve("USN_WORK_DIR")) / RUN


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_json(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


# --- song list --------------------------------------------------------------------------------


def pick_songs(
    recs: list[dict], ho_ids: set[str], n: int = MIN_SONGS, languages: set[str] | None = None
) -> list[dict]:
    """>= n solo songs, DS-HO first, round robin over register x language cells (lyric-free).

    languages: only songs in these (lower-case manifest) languages, the ones the singer can sing.
    """
    if any("rap_share" not in r for r in recs):
        raise DsreciError("manifest lacks the note statistics; use manifests/corpus-v2.jsonl")
    pool = [
        r
        for r in corpus.eligible(recs)
        if corpus.vocal(r) == "solo"
        and (languages is None or corpus.language(r) in languages)
        and r["status"] != "fatal"
        and (r["rap_share"] or 0) < MAX_RAP_SHARE
        and r["median_pitch"] is not None
        and (r["audio_duration_s"] or r["notes_end_s"] or MAX_SONG_S + 1) <= MAX_SONG_S
    ]
    out: list[dict] = []
    for in_ho in (True, False):
        cells: dict[tuple[str, str], list[dict]] = {}
        for r in pool:
            if (r["id"] in ho_ids) == in_ho:
                cells.setdefault((corpus.register_class(r), corpus.language(r)), []).append(r)
        queues = [cells[k] for k in sorted(cells)]  # ids are hashes: sorted order is arbitrary
        while queues and len(out) < n:
            for q in list(queues):
                if len(out) < n:
                    out.append(q.pop(0) | {"ho": in_ho})
                if not q:
                    queues.remove(q)
    if len(out) < n:
        raise DsreciError(f"only {len(out)} suitable songs in the manifest, need {n}")
    return out


def _display(root: Path, rec: dict) -> dict:
    res = codec.parse((root / rec["txt"]).read_bytes())
    md = (res.model or {}).get("metadata", {})
    return {"artist": md.get("artist") or "?", "title": md.get("title") or "?"}


def cmd_songs(
    manifest: Path,
    corpus_root: Path,
    split: Path,
    n: int,
    work: Path,
    languages: set[str] | None = None,
) -> dict:
    recs, msha = corpus.load_manifest(manifest)
    sp = json.loads(split.read_text(encoding="utf-8"))
    songs = pick_songs(recs, set(sp["ho_ids"]), n, languages)
    rows = []
    for i, r in enumerate(songs, 1):
        rows.append(
            {
                "no": i,
                "id": r["id"],
                "txt": r["txt"],
                "audio": r["audio"],
                "ho": r["ho"],
                "register": corpus.register_class(r),
                "language": corpus.language(r),
                "duration_s": r["audio_duration_s"],
                **_display(corpus_root, r),
            }
        )
    doc = {"schema": SONGS_SCHEMA, "manifest_sha256": msha, "split": sp["version"], "songs": rows}
    out = work / "songs.json"
    _write_json(out, doc)
    sheet = ["Nr  DS-HO  Register  Sprache  Interpret - Titel"]
    sheet += [
        f"{s['no']:>2}  {'ja ' if s['ho'] else 'nein'}   {s['register']:<8} {s['language']:<8} "
        f"{s['artist']} - {s['title']}"
        for s in rows
    ]
    (work / "songs.txt").write_text("\n".join(sheet) + "\n", encoding="utf-8")
    return {
        "songs": len(rows),
        "ho": sum(s["ho"] for s in rows),
        "registers": dict(Counter(s["register"] for s in rows)),
        "languages": dict(Counter(s["language"] for s in rows)),
        "list": str(out),
        "sheet": str(work / "songs.txt"),
    }


def load_songs(work: Path) -> dict:
    p = work / "songs.json"
    if not p.is_file():
        raise DsreciError(f"{p} missing; run `usn-dsreci songs` first")
    return json.loads(p.read_text(encoding="utf-8"))


# --- lyrics sheet ----------------------------------------------------------------------------

PARAGRAPH_LINES = 6  # aim: about this many lyric lines per paragraph
PARAGRAPH_GAP_S = 5.0  # a pause at least this long always starts a new paragraph


def song_txt(corpus_root: Path, song: dict) -> Path | None:
    """The classic .txt next to the song audio (same stem, else the only .txt in the folder)."""
    audio = corpus_root / song["audio"]
    same = audio.with_suffix(".txt")
    if same.is_file():
        return same
    txts = sorted(audio.parent.glob("*.txt"))
    return txts[0] if len(txts) == 1 else None


def lyrics_text(model: dict) -> str:
    """Lyrics of the first voice as plain text: one row per line, paragraphs at the longest pauses.

    Breaks go to the round(lines / PARAGRAPH_LINES) - 1 longest pauses between lines, plus every
    pause >= PARAGRAPH_GAP_S. Each paragraph starts with its song time [m:ss] (without count-in).
    """
    voices = model.get("voices") or []
    lines = [ln["notes"] for ln in (voices[0]["lines"] if voices else []) if ln.get("notes")]
    if not lines:
        return ""
    gaps = [
        b[0]["start_s"] - (a[-1]["start_s"] + a[-1]["duration_s"])
        for a, b in zip(lines, lines[1:], strict=False)
    ]
    k = max(round(len(lines) / PARAGRAPH_LINES) - 1, 0)
    breaks = set(sorted(range(len(gaps)), key=lambda i: -gaps[i])[:k])
    breaks |= {i for i, g in enumerate(gaps) if g >= PARAGRAPH_GAP_S}
    out: list[str] = []
    for i, notes in enumerate(lines):
        if i == 0 or i - 1 in breaks:
            if out:
                out.append("")
            s = notes[0]["start_s"]
            out.append(f"[{int(s // 60)}:{int(s % 60):02d}]")
        text = " ".join("".join(n["text"] for n in notes).replace("~", "").split())
        if text:
            out.append(text)
    return "\n".join(out)


def song_lyrics(corpus_root: Path, song: dict) -> str:
    txt = song_txt(corpus_root, song)
    if txt is None:
        return "(kein Text gefunden)"
    res = codec.parse(txt.read_bytes())
    return lyrics_text(res.model or {}) or "(kein Text gefunden)"


def cmd_lyrics(work: Path, corpus_root: Path) -> dict:
    """All lyrics of the song list in one readable file, $USN_WORK_DIR/ds-rec-i/texte.txt."""
    songs = load_songs(work)["songs"]
    parts = []
    for s in songs:
        head = f"{s['no']:>2}. {s['artist']} - {s['title']}"
        parts.append(f"{head}\n{'=' * len(head)}\n\n{song_lyrics(corpus_root, s)}\n")
    out = work / "texte.txt"
    out.write_text("\n\n".join(parts), encoding="utf-8")
    return {"songs": len(songs), "file": str(out)}


# --- take manifest ----------------------------------------------------------------------------


def load_takes(work: Path) -> dict:
    p = work / "takes.json"
    if not p.is_file():
        return {"schema": TAKES_SCHEMA, "consent": {}, "takes": []}
    return json.loads(p.read_text(encoding="utf-8"))


def record_consent(work: Path, singer: str, text: str = CONSENT_TEXT) -> dict:
    doc = load_takes(work)
    doc["consent"][singer] = {
        "given": True,
        "scope": SCOPE,
        "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "date_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    _write_json(work / "takes.json", doc)
    return doc["consent"][singer]


# --- stream and recorder ----------------------------------------------------------------------


def count_in(rate: int = RATE) -> np.ndarray:
    """Four 1 kHz clicks (10 ms, decaying) one beat apart, then silence up to COUNT_IN_S."""
    x = np.zeros(round(COUNT_IN_S * rate), dtype=np.float32)
    t = np.arange(round(0.01 * rate)) / rate
    click = (np.sin(2 * np.pi * 1000 * t) * np.exp(-t * 300)).astype(np.float32) * 0.6
    for k in range(COUNT_IN_BEATS):
        a = round(k * BEAT_S * rate)
        x[a : a + click.size] += click
    return x


def write_wav(path: Path, x: np.ndarray, rate: int = RATE) -> None:
    pcm = np.clip(np.round(x * 32767), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def build_stream(audio: Path, out: Path) -> Path:
    """Count-in click, then the original at song time zero (mono 48 kHz WAV for the headphones)."""
    dec = refscreen._decode_ffmpeg(audio, RATE)
    if dec is None:
        raise DsreciError("cannot decode the song audio (ffmpeg missing or file unreadable)")
    write_wav(out, np.concatenate([count_in(), dec[0]]))
    return out


def capture(stream: Path, out: Path) -> float:
    """Record from the default microphone while the stream plays on the default output.

    -> seconds the playback started after the recorder (the take file starts at recorder time 0).
    """
    if shutil.which("pw-cat") is None:
        raise DsreciError("pw-cat not found (PipeWire required)")
    rec = subprocess.Popen(
        ["pw-cat", "--record", "--rate", str(RATE), "--channels", "1", "--format", "s16", str(out)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(RECORD_LEAD_S)
        t0 = time.monotonic()
        play = subprocess.Popen(
            ["pw-cat", "--playback", str(stream)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        delay = time.monotonic() - t0 + RECORD_LEAD_S
        play.wait()
        time.sleep(RECORD_TAIL_S)
    finally:
        rec.send_signal(signal.SIGINT)
        try:
            rec.wait(timeout=10)
        except subprocess.TimeoutExpired:
            rec.kill()
    return delay


# --- take checks ------------------------------------------------------------------------------


def read_take(path: Path) -> tuple[np.ndarray | None, list[str]]:
    """-> (float samples, reason codes); samples None when the file is not 48 kHz mono 16 bit."""
    try:
        with wave.open(str(path), "rb") as w:
            fmt = (w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getcomptype())
            raw = w.readframes(w.getnframes())
    except (wave.Error, EOFError, OSError):
        return None, ["RC-REC-FORMAT"]
    if fmt != (1, RATE, 2, "NONE"):
        return None, ["RC-REC-FORMAT"]
    pcm = np.frombuffer(raw, dtype="<i2")
    reasons = []
    if int(np.count_nonzero(np.abs(pcm.astype(np.int32)) >= CLIP_LEVEL)) > CLIP_SAMPLES:
        reasons.append("RC-REC-CLIPPING")
    if pcm.size == 0 or np.abs(pcm).max() / 32768 < MIN_PEAK:
        reasons.append("RC-REC-SILENT")
    return pcm.astype(np.float32) / 32768, reasons


def _to_bleed_rate(x: np.ndarray, rate: int) -> np.ndarray:
    g = math.gcd(rate, BLEED_RATE)
    return resample_poly(x, BLEED_RATE // g, rate // g).astype(np.float32)


def bleed_peak(take: np.ndarray, song: np.ndarray, song_start_s: float) -> tuple[float, float]:
    """(peak, peak / median) of the block-averaged signed correlation of take and song over lag.

    Per 2 s block: normalised cross-correlation with the song at every lag within +-0.75 s,
    signed; the mean over up to BLEED_BLOCKS blocks. Leakage has one fixed delay and adds up
    there; singing, even in tune with the song, has a random phase per block and cancels.
    Both at 48 kHz mono; `song_start_s` = where song time 0 lies in the take.
    """
    t, s = _to_bleed_rate(take, RATE), _to_bleed_rate(song, RATE)
    blk, lag = round(BLEED_BLOCK_S * BLEED_RATE), round(BLEED_LAG_S * BLEED_RATE)
    off = round(song_start_s * BLEED_RATE)
    starts = [
        a
        for a in range(0, t.size - blk, blk)
        if a - off - lag >= 0 and a - off + blk + lag <= s.size
    ]
    if len(starts) > BLEED_BLOCKS:
        starts = [
            starts[round(i * (len(starts) - 1) / (BLEED_BLOCKS - 1))] for i in range(BLEED_BLOCKS)
        ]
    acc = np.zeros(2 * lag + 1)
    judged = 0
    for a in starts:
        seg = t[a : a + blk] - t[a : a + blk].mean()
        ref = s[a - off - lag : a - off + blk + lag]
        e_seg = float(seg @ seg)
        if e_seg < 1e-6:
            continue
        csum = np.concatenate([[0.0], np.cumsum(ref.astype(np.float64) ** 2)])
        e_ref = csum[blk:] - csum[:-blk]  # energy of each ref window, 2*lag+1 of them
        corr = fftconvolve(ref, seg[::-1], mode="valid")
        acc += np.where(e_ref > 1e-6, corr / np.sqrt(e_seg * np.maximum(e_ref, 1e-12)), 0.0)
        judged += 1
    if not judged:
        return 0.0, 0.0
    m = np.abs(acc / judged)
    return float(m.max()), float(m.max() / max(float(np.median(m)), 1e-9))


def is_bleed(take: np.ndarray, song: np.ndarray, song_start_s: float) -> bool:
    peak, ratio = bleed_peak(take, song, song_start_s)
    return peak >= BLEED_PEAK and ratio >= BLEED_RATIO


def song_audio(songs: dict, corpus_root: Path | None, song_id: str) -> np.ndarray | None:
    if corpus_root is None:
        return None
    row = next((s for s in songs["songs"] if s["id"] == song_id), None)
    path = corpus_root / row["audio"] if row else None
    if not path or not path.is_file():
        return None
    dec = refscreen._read_wav(path) or refscreen._decode_ffmpeg(path, RATE)
    if not dec:
        return None
    x, rate = dec
    if rate != RATE:
        g = math.gcd(rate, RATE)
        x = resample_poly(x, RATE // g, rate // g).astype(np.float32)
    return x


def check_take(path: Path, song: np.ndarray | None, song_start_s: float) -> list[str]:
    """Reason codes of one take file; empty = acceptable."""
    x, reasons = read_take(path)
    if x is None:
        return reasons
    if song is None:
        reasons.append("RC-REC-BLEED-UNCHECKED")
    elif is_bleed(x, song, song_start_s):
        reasons.append("RC-REC-BLEED")
    return reasons


# --- validator --------------------------------------------------------------------------------


def validate(work: Path, corpus_root: Path | None) -> dict:
    songs = load_songs(work)
    doc = load_takes(work)
    problems: list[dict] = []
    warnings: list[dict] = []

    def bad(code: str, **kw) -> None:
        problems.append({"code": code, **kw})

    for singer in sorted({t["singer"] for t in doc["takes"]}):
        c = doc["consent"].get(singer)
        if not (c and c.get("given") is True and c.get("scope") == SCOPE):
            bad("RC-REC-CONSENT", singer=singer)
        elif c.get("text_sha256") != CONSENT_SHA256:
            bad("RC-REC-CONSENT-TEXT", singer=singer)
    cache: dict[str, np.ndarray | None] = {}
    for t in doc["takes"]:
        path = work / t["file"]
        where = {"file": t["file"], "singer": t["singer"], "song": t["song_id"]}
        if not path.is_file():
            bad("RC-REC-FILE-MISSING", **where)
            continue
        if _sha256(path) != t["sha256"]:
            bad("RC-REC-HASH", **where)
            continue
        if t["song_id"] not in cache:
            cache[t["song_id"]] = song_audio(songs, corpus_root, t["song_id"])
        for code in check_take(path, cache[t["song_id"]], t["song_start_s"]):
            if code in SOFT_CODES:
                warnings.append({"code": code, **where})
            else:
                bad(code, **where)
    normal = Counter((t["singer"], t["song_id"]) for t in doc["takes"] if t["kind"] == "normal")
    pairs = {(t["singer"], t["song_id"]) for t in doc["takes"]}
    for singer, song in sorted(pairs):
        if normal[(singer, song)] < MIN_TAKES:
            bad("RC-REC-TAKES", singer=singer, song=song, normal_takes=normal[(singer, song)])
    poor = sum(t["kind"] == "poor" for t in doc["takes"])
    if poor < MIN_POOR:
        bad("RC-REC-POOR", poor_takes=poor, needed=MIN_POOR)
    covered = len({s for _, s in pairs})
    ho = {s["id"] for s in songs["songs"] if s["ho"]}
    return {
        "ok": not problems,
        "problems": problems,
        "warnings": warnings,
        "takes": len(doc["takes"]),
        "singers": len({t["singer"] for t in doc["takes"]}),
        "songs": covered,
        "songs_ho": len({s for _, s in pairs} & ho),
        "poor_takes": poor,
        "target_songs_met": covered >= MIN_SONGS,
    }


def rejudge(work: Path, corpus_root: Path | None) -> dict:
    """Re-check every take flagged `bleed_suspect` with the current bleed check; update the flag."""
    songs, doc = load_songs(work), load_takes(work)
    cache: dict[str, np.ndarray | None] = {}
    cleared, kept, unchecked = [], [], []
    for t in doc["takes"]:
        if not t.get("bleed_suspect"):
            continue
        path = work / t["file"]
        if t["song_id"] not in cache:
            cache[t["song_id"]] = song_audio(songs, corpus_root, t["song_id"])
        if not path.is_file() or cache[t["song_id"]] is None:
            unchecked.append(t["file"])
            continue
        if "RC-REC-BLEED" in check_take(path, cache[t["song_id"]], t["song_start_s"]):
            kept.append(t["file"])
        else:
            del t["bleed_suspect"]
            cleared.append(t["file"])
    if cleared:
        _write_json(work / "takes.json", doc)
    return {"ok": True, "cleared": cleared, "still_suspect": kept, "unchecked": unchecked}


# --- game window (lyrics and note lanes shown, issue #758) --------------------------------------

PROJECT = REPO_ROOT / "product" / "godot"
GUI_START_WAIT_S = 60.0  # the game window reaches the menu
GUI_TAIL_WAIT_S = 20.0  # the take file appears after the result screen
GUI_SLACK_S = 180.0  # on top of the song duration (pauses are rejected anyway)
GUI_ISSUES = {  # the game's reasons for an interrupted take -> this tool's code
    "paused": "RC-REC-INTERRUPTED",
    "overrun": "RC-REC-INTERRUPTED",
    "stalled": "RC-REC-INTERRUPTED",
    "mic-replaced": "RC-REC-INTERRUPTED",
}


def godot_bin() -> str:
    env = os.environ.get("USN_GODOT")
    if env:
        return env
    found = sorted((Path.home() / ".local/share/usn-godot").glob("Godot_v*_linux.x86_64"))
    if not found:
        raise DsreciError("Godot 4.7 not found: set USN_GODOT (see product/README.md)")
    return str(found[-1])


def song_files(
    corpus_root: Path, song: dict, txt_of: dict[str, str] | None = None
) -> tuple[Path, Path]:
    """-> (classic .txt, original audio) of a listed song; the .txt is for display only."""
    rel = song.get("txt") or (txt_of or {}).get(song["id"])
    if not rel:
        raise DsreciError("songs.json has no .txt path; run `usn-dsreci songs` again")
    return corpus_root / rel, corpus_root / song["audio"]


class _Game:
    """The game process, driven over its control interface; window and audio are the real ones."""

    def __init__(self, args: list[str], log: Path):
        self.log = log.open("wb")
        self.proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, text=True
        )

    def send(self, **cmd) -> dict:
        assert self.proc.stdin and self.proc.stdout
        try:
            self.proc.stdin.write(json.dumps(cmd) + "\n")
            self.proc.stdin.flush()
            while line := self.proc.stdout.readline():
                if line.startswith("{"):
                    return json.loads(line)
        except (BrokenPipeError, OSError):
            pass
        raise DsreciError("the game ended unexpectedly")

    def screen(self) -> dict:
        return self.send(cmd="state")["state"]

    def close(self) -> None:
        try:
            if self.proc.poll() is None:
                self.send(cmd="quit")
                self.proc.wait(timeout=15)
        except (DsreciError, subprocess.TimeoutExpired, OSError):
            self.proc.kill()
            self.proc.wait()
        finally:
            self.log.close()


def play_in_game(
    txt: Path,
    audio: Path,
    out: Path,
    cfg: Path,
    duration_s: float,
    mic: str | None = None,
    lead_s: float = 3.0,
    godot: str | None = None,
    engine: list[str] | None = None,
    extra: list[str] | None = None,
) -> dict | None:
    """Sing one song in the game window; the game writes `out` and `out.json` (usn.record/1).

    -> the sidecar, or None when the singer left the song before its end (abort, window closed).
    The game starts from a private configuration (`cfg`): no highscore or setting of the player's
    own is touched. The microphone is the default input unless `mic` (a `--usn-mic` value:
    `device:NAME`, or a WAV) names another.
    """
    cfg.mkdir(parents=True, exist_ok=True)
    args = [
        godot or godot_bin(),
        *(engine or []),
        "--path",
        str(PROJECT),
        "--",
        "--usn-control",
        "--usn-skip-start",
        f"--usn-config-dir={cfg}",
        f"--usn-song={txt}",
        f"--usn-song-audio={audio}",
        f"--usn-mic={mic or 'device'}",
        f"--usn-record-wav={out}",
        *(extra or []),
    ]
    game = _Game(args, cfg / "game.log")
    try:
        deadline = time.monotonic() + GUI_START_WAIT_S
        while True:
            st = game.screen()
            if st["screen"] == "menu" and st.get("song") and not st.get("song_error"):
                break
            if st.get("song_error") or time.monotonic() > deadline:
                raise DsreciError(
                    f"the game cannot show the song: {st.get('song_error') or st['screen']}"
                )
            time.sleep(0.2)
        time.sleep(lead_s)
        if not (game.send(cmd="select")["ok"] and game.send(cmd="start")["ok"]):
            raise DsreciError("the game did not start the song")
        deadline = time.monotonic() + duration_s + GUI_SLACK_S
        seen_play = False
        while True:
            st = game.screen()
            if st["screen"] == "result":
                break
            if st["screen"] == "play":
                seen_play = True
            elif seen_play or st.get("load_error"):
                return None  # left the song (abort), or the microphone is unavailable
            if time.monotonic() > deadline:
                raise DsreciError("the song did not end in time")
            time.sleep(0.25)
        side = Path(f"{out}.json")
        deadline = time.monotonic() + GUI_TAIL_WAIT_S
        while not side.is_file():
            if time.monotonic() > deadline:
                raise DsreciError("the game wrote no take")
            time.sleep(0.1)
        return json.loads(side.read_text(encoding="utf-8"))
    finally:
        game.close()


# --- session ----------------------------------------------------------------------------------


def next_take(doc: dict, singer: str, song_id: str, kind: str) -> int:
    return 1 + sum(
        t["singer"] == singer and t["song_id"] == song_id and t["kind"] == kind
        for t in doc["takes"]
    )


def plan(doc: dict, singer: str, songs: list[dict], poor: int) -> list[tuple[dict, str]]:
    """Takes still to record: two normal per song, then `poor` deliberately poor ones."""
    todo = []
    for s in songs:
        have = next_take(doc, singer, s["id"], "normal") - 1
        todo += [(s, "normal")] * max(0, MIN_TAKES - have)
    have_poor = sum(t["singer"] == singer and t["kind"] == "poor" for t in doc["takes"])
    for s in songs[: max(0, poor - have_poor)]:
        todo.append((s, "poor"))
    return todo


def _register(
    work: Path,
    corpus_root: Path,
    doc: dict,
    singer: str,
    song: dict,
    kind: str,
    n: int,
    rel: str,
    song_start_s: float,
    extra: dict,
) -> tuple[bool, list[str]]:
    """Check the take file `work/rel` and register it; a rejected take is deleted."""
    out = work / rel
    ref = song_audio({"songs": [song]}, corpus_root, song["id"])
    reasons = check_take(out, ref, song_start_s)
    hard = [r for r in reasons if r not in SOFT_CODES]
    if hard:
        keep = out.parent / REJECTED_DIR
        keep.mkdir(exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        out.rename(keep / f"{out.stem}-{stamp}.wav")
        return False, hard
    doc["takes"].append(
        {
            "file": rel,
            "sha256": _sha256(out),
            "singer": singer,
            "song_id": song["id"],
            "kind": kind,
            "take": n,
            "rate": RATE,
            "song_start_s": round(song_start_s, 3),
            "recorded_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            **({"bleed_suspect": True} if reasons else {}),
        }
        | extra
    )
    _write_json(work / "takes.json", doc)
    return True, reasons


def _take_slot(work: Path, singer: str, song: dict, kind: str) -> tuple[dict, int, str, Path]:
    doc = load_takes(work)
    if not (doc["consent"].get(singer) or {}).get("given"):
        raise DsreciError(f"no consent recorded for singer {singer}")
    n = next_take(doc, singer, song["id"], kind)
    rel = f"takes/{singer}/{song['no']:02d}-{kind}{n}.wav"
    out = work / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise DsreciError(f"{out} exists; takes are never overwritten")
    return doc, n, rel, out


def record_one(
    work: Path,
    corpus_root: Path,
    singer: str,
    song: dict,
    kind: str,
    cap: Callable[[Path, Path], float] = capture,
) -> tuple[bool, list[str]]:
    doc, n, rel, out = _take_slot(work, singer, song, kind)
    stream = work / "stream.wav"
    build_stream(corpus_root / song["audio"], stream)
    try:
        delay = cap(stream, out)
    finally:
        stream.unlink(missing_ok=True)
    return _register(
        work, corpus_root, doc, singer, song, kind, n, rel, COUNT_IN_S + delay,
        {"count_in_s": COUNT_IN_S},
    )  # fmt: skip


def record_one_gui(
    work: Path,
    corpus_root: Path,
    singer: str,
    song: dict,
    kind: str,
    play: Callable[[Path, Path, Path, float], dict | None],
    txt_of: dict[str, str] | None = None,
) -> tuple[bool, list[str]]:
    """One take sung in the game window: the game shows the classic .txt (lyrics, note lanes) and
    plays the original; the take is the dry microphone signal the game wrote, with the song time
    of its first sample. The take does not depend on the scoring display."""
    doc, n, rel, out = _take_slot(work, singer, song, kind)
    txt, audio = song_files(corpus_root, song, txt_of)
    tmp = work / "gui-tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        side = play(txt, audio, tmp / "take.wav", float(song.get("duration_s") or MAX_SONG_S))
        if side is None:
            return False, ["RC-REC-ABORTED"]
        if side.get("schema") != "usn.record/1" or side.get("rate") != RATE:
            return False, ["RC-REC-FORMAT"]
        if not side.get("clean"):
            issues = side.get("issues") or ["unknown"]
            return False, sorted({GUI_ISSUES.get(i, "RC-REC-INTERRUPTED") for i in issues})
        shutil.move(tmp / "take.wav", out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return _register(
        work, corpus_root, doc, singer, song, kind, n, rel, float(side["song_start_s"]),
        {"count_in_s": 0.0, "source": "game"},
    )  # fmt: skip


def session(
    work: Path,
    corpus_root: Path,
    singer: str,
    poor: int,
    count: int | None,
    ask: Callable[[str], str] = input,
    cap: Callable[[Path, Path], float] = capture,
    show_lyrics: bool = True,
    play: Callable[[Path, Path, Path, float], dict | None] | None = None,
    txt_of: dict[str, str] | None = None,
) -> dict:
    songs = load_songs(work)["songs"]
    if not (load_takes(work)["consent"].get(singer) or {}).get("given"):
        print(CONSENT_TEXT)
        if ask("Einverstanden? Tippe 'ja': ").strip().lower() != "ja":
            raise DsreciError("no consent given; nothing recorded")
        record_consent(work, singer)
    todo = plan(load_takes(work), singer, songs[: count or len(songs)], poor)
    done = 0
    shown = None
    for i, (song, kind) in enumerate(todo, 1):
        what = (
            "ABSICHTLICH SCHLECHT (falsche Töne, schief)"
            if kind == "poor"
            else "normal, so gut du kannst"
        )
        if show_lyrics and not play and song["id"] != shown:
            head = f"{song['no']}. {song['artist']} - {song['title']}"
            print(f"\n{'=' * 72}\n{head}\n{'-' * len(head)}\n{song_lyrics(corpus_root, song)}\n")
            shown = song["id"]
        go = (
            "Enter = Spiel öffnen, Song startet nach wenigen Sekunden"
            if play
            else "Enter = starten (4 Klicks, dann singen)"
        )
        reply = ask(
            f"[{i}/{len(todo)}] Song {song['no']}: {song['artist']} - {song['title']} ({what}). "
            f"{go}, 'q' = Pause: "
        )
        if reply.strip().lower() == "q":
            break
        if play:
            ok, reasons = record_one_gui(work, corpus_root, singer, song, kind, play, txt_of)
        else:
            ok, reasons = record_one(work, corpus_root, singer, song, kind, cap)
        if ok:
            note = " (Hinweis: Verdacht auf Mitschwingen des Songs, wird später geprüft)"
            print("Take gespeichert." + (note if reasons else ""))
        else:
            print(
                f"Take verworfen ({', '.join(reasons)}); nochmal. Zum Anhören: "
                f"{work / 'takes' / singer / REJECTED_DIR}"
            )
        done += ok
    return {
        "singer": singer,
        "recorded": done,
        "remaining": len(plan(load_takes(work), singer, songs[: count or len(songs)], poor)),
    }


# --- CLI --------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-dsreci", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("songs", help="write the song list for the recording")
    s.add_argument(
        "--manifest", type=Path, help=f"default $USN_WORK_DIR/{MANIFEST} (source of the split)"
    )
    s.add_argument("--split", type=Path, default=HO_SPLIT, help="frozen split with ho_ids")
    s.add_argument("--count", type=int, default=MIN_SONGS)
    s.add_argument(
        "--languages",
        type=lambda v: {x.strip().lower() for x in v.split(",") if x.strip()},
        help="comma list of manifest languages the singer sings, e.g. german,english",
    )
    c = sub.add_parser("consent", help="record the consent of one singer")
    c.add_argument("--singer", required=True)
    r = sub.add_parser("session", help="record the takes of one singer (resumable)")
    r.add_argument("--singer", required=True, help="pseudonym such as S1, never a name")
    r.add_argument("--poor", type=int, default=MIN_POOR, help="deliberately poor takes")
    r.add_argument("--songs", type=int, help="only the first N songs of the list")
    r.add_argument(
        "--gui",
        action="store_true",
        help="sing in the game window (lyrics and note lanes shown) instead of the terminal",
    )
    r.add_argument(
        "--mic", help="with --gui: name of the input device (default: the default input)"
    )
    r.add_argument(
        "--lead", type=float, default=3.0, help="with --gui: seconds between window and song start"
    )
    sub.add_parser("rejudge", help="re-check the takes flagged bleed_suspect, clear false flags")
    sub.add_parser("validate", help="check all takes against VM-07")
    sub.add_parser("lyrics", help="write the lyrics of all listed songs to texte.txt")
    a = ap.parse_args(argv)
    try:
        work = _work()
        if a.cmd == "songs":
            root = resolve("USN_CORPUS_DIR")
            man = a.manifest or resolve("USN_WORK_DIR") / MANIFEST
            out = cmd_songs(man, root, a.split, a.count, work, a.languages)
        elif a.cmd == "consent":
            print(CONSENT_TEXT)
            if input("Einverstanden? Tippe 'ja': ").strip().lower() != "ja":
                raise DsreciError("no consent given")
            out = record_consent(work, a.singer)
        elif a.cmd == "session":
            root = resolve("USN_CORPUS_DIR")
            play = txt_of = None
            if a.gui:
                godot = godot_bin()
                cfg = work / "game-cfg"

                def play(txt, audio, out, dur):
                    return play_in_game(
                        txt,
                        audio,
                        out,
                        cfg,
                        dur,
                        f"device:{a.mic}" if a.mic else None,
                        a.lead,
                        godot,
                    )

                if any("txt" not in s for s in load_songs(work)["songs"]):
                    man = resolve("USN_WORK_DIR") / MANIFEST
                    txt_of = {r["id"]: r["txt"] for r in corpus.load_manifest(man)[0]}
            out = session(work, root, a.singer, a.poor, a.songs, play=play, txt_of=txt_of)
        elif a.cmd == "lyrics":
            out = cmd_lyrics(work, resolve("USN_CORPUS_DIR"))
        elif a.cmd == "rejudge":
            out = rejudge(work, resolve("USN_CORPUS_DIR"))
        else:
            out = validate(work, resolve("USN_CORPUS_DIR"))
    except PathError as e:
        return fail_json(e)
    except (DsreciError, corpus.CorpusError, OSError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps({"ok": out.get("ok", True)} | {k: v for k, v in out.items() if k != "ok"}))
    return 0 if out.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
