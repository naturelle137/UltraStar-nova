# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-prep worker process (ADR-0032): one song per run, events as JSON lines on stdout.

    python -m usn_prep --wav INPUT.wav --source SONG.mp3 --out DIR [--source-rate HZ]
        [--model-dir DIR] [--threads N] [--online-lyrics] [--separate-only]
    python -m usn_prep usdb-account set USER|status|forget            (usn_prep.secrets)
    python -m usn_prep install-models --from DIR|FILE [--model-dir DIR]        (usn_prep.models)

INPUT.wav: 44.1 kHz 16-bit PCM from the product decoder (same start alignment as playback).
SONG.mp3: the original file (name, embedded lyrics tag, sidecar `.lrc`); never written.
DIR: empty output directory; on success it holds `song.txt`, `prep.json` and the stems
`<source name> [INSTR].flac` / `[VOC].flac` (stereo, rate of INPUT.wav) and `contour.json`
(reference contour of the scoring, `usn.contour-ref/0`), on failure nothing
the product reads. Stages: separate -> pitch -> lyrics -> pair -> assemble (ADR-0032).
`--separate-only` (a song that has its own `.txt` and no stems): only the separate stage runs; DIR
then holds the two stems (Ogg Vorbis `[INSTR].ogg` / `[VOC].ogg`, #863) and `prep.json`
(schema `usn.prep-stems/0`: pipeline, duration_s, stems,
stages.separate), and the progress of the separate stage is the overall progress.
A hand-made chart beside SONG.mp3 (a `.txt` that names no existing file or SONG.mp3, for example
a USDB file the player saved) that fits our vocal stem (`usn_prep.chartfit`) is the song: its
notes and text, `#GAP`/`#BPM` refitted, no lyrics stage, no `contour.json` (scored by its notes);
`prep.json` `chart` names it, `stages.chart.candidates` lists every candidate with its verdict.
Otherwise the song is generated. Lyrics: tag, `.lrc`, with `--online-lyrics` LRCLIB, then USDB when
the user stored an account (both aligned to our audio, else rejected), recognised words, else none.

Events (`usn.prep-event/0`, one JSON object per line, flushed):
  {"event": "progress", "stage": S, "progress": 0..1}       overall progress, S = current stage
  {"event": "done", "flags": [...], "reason": R|null, ...}  exit 0; flags ["lyrics-free"] and
                                                            reason "MISSING_LYRICS" without lyrics
  {"event": "failed", "reason": R, "detail": text}          exit 1; R = STAGE_CRASH |
                                                            DECODE | WORKER_OOM | LOW_CONFIDENCE
The product cancels by ending the process; the worker holds no state outside DIR.
"""

import argparse
import hashlib
import json
import os
import sys
import time
import traceback
import wave
from pathlib import Path

import numpy as np
import soundfile

from usn_prep import (
    PIPELINE,
    asr,
    chartfit,
    clean,
    genre,
    lead,
    lyrics,
    models,
    online,
    pair,
    refcontour,
    secrets,
    song,
    spleeter_np,
    usdb,
)

SCHEMA = "usn.prep-event/0"
STEMS_SCHEMA = "usn.prep-stems/0"
SPLEETER = models.MANIFEST["spleeter-2stems"]
# Overall progress share of each stage start.
STAGES = {"separate": 0.0, "pitch": 0.3, "lyrics": 0.65, "assemble": 0.97}
# The stages of this run (`--separate-only`: the separate stage alone).
_stages = STAGES


class DecodeError(Exception):
    """The worker input could not be decoded."""


def emit(event: str, **fields) -> None:
    sys.stdout.write(json.dumps({"schema": SCHEMA, "event": event, **fields}) + "\n")
    sys.stdout.flush()


def progress(stage: str, within: float = 0.0) -> None:
    names = list(_stages)
    i = names.index(stage)
    start = _stages[stage]
    end = _stages[names[i + 1]] if i + 1 < len(names) else 1.0
    emit("progress", stage=stage, progress=round(start + (end - start) * within, 4))


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """16-bit PCM WAV -> (float32 [samples, 2], rate); mono is duplicated."""
    with wave.open(str(path), "rb") as w:
        nch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2 or nch not in (1, 2) or n == 0:
        raise ValueError(f"unsupported WAV: {nch} ch, {8 * width} bit, {n} frames")
    x = np.frombuffer(raw, dtype="<i2").reshape(n, nch).astype(np.float32) / 32768.0
    return (np.repeat(x, 2, axis=1) if nch == 1 else x), rate


def write_mono(path: Path, x: np.ndarray, rate: int) -> None:
    pcm = np.clip(np.rint(x * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


# Ogg Vorbis quality of the background stems (#863): libsndfile's compression_level is 1 - quality.
LOSSY_COMPRESSION = 0.4
LOSSY_BLOCK = 32768


def write_stem(path: Path, x: np.ndarray, rate: int, target: int, lossy: bool = False) -> None:
    """Stereo stem at `target`; x is float [samples, 2] at `rate`. FLAC (16 bit), or with `lossy`
    Ogg Vorbis (the product decodes both)."""
    if target != rate:
        import librosa

        x = librosa.resample(x.T, orig_sr=rate, target_sr=target).T
        rate = target
    x = np.clip(x, -1.0, 1.0)
    if lossy:
        with soundfile.SoundFile(
            str(path),
            "w",
            rate,
            2,
            format="OGG",
            subtype="VORBIS",
            compression_level=LOSSY_COMPRESSION,
        ) as f:
            # libsndfile's Vorbis writer crashes on one write of a whole song: short blocks
            for i in range(0, len(x), LOSSY_BLOCK):
                f.write(x[i : i + LOSSY_BLOCK])
    else:
        soundfile.write(str(path), x, rate, format="FLAC", subtype="PCM_16")


def separate(
    x: np.ndarray, rate: int, model_dir: Path, threads: int
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Stereo (vocals, instrumental) [samples, 2] and the stamp of the method used."""
    digest = SPLEETER["sha256"]
    path = model_dir / SPLEETER["path"]
    if rate == spleeter_np.RATE and path.is_file():
        actual = models.digest(path)
        if actual == digest:
            run = spleeter_np.onnx_unet(str(path), threads)
            voc, acc = spleeter_np.separate(x, run, lambda f: progress("separate", f))
            return voc, acc, {"method": "spleeter-2stems-onnx", "model_sha256": digest}
        fallback = "model_hash_mismatch"
    else:
        fallback = "model_missing" if rate == spleeter_np.RATE else "rate_not_44100"
    from usn import vocalcut

    acc, voc = vocalcut.spectral_mask(x.T.astype(np.float64))
    # identical channels (mono source): no side information, the whole mix counts as vocals
    method = "mix" if np.array_equal(x[:, 0], x[:, 1]) else "mask"
    return (
        voc.T.astype(np.float32),
        acc.T.astype(np.float32),
        {"method": method, "fallback": fallback},
    )


def recognise(
    stem: Path, model_dir: Path, threads: int, notes: list[dict]
) -> tuple[str | None, list, dict]:
    """Words of the vocal stem, the text of a song without lyrics, else lead-voice evidence only;
    (language, words, stamp)."""
    if fallback := asr.installed(model_dir):
        return None, [], {"fallback": fallback}
    import librosa

    try:
        vocals, _ = librosa.load(stem, sr=asr.RATE, mono=True)
        sung = [(n["onset_s"], n["offset_s"]) for n in notes]
        language, words = asr.transcribe(
            vocals, model_dir, threads, sung, lambda f: progress("lyrics", f)
        )
    except MemoryError:
        raise
    except Exception:  # noqa: BLE001 - a song with `la` is better than no song
        traceback.print_exc(file=sys.stderr)
        return None, [], {"fallback": "asr_failed"}
    return language, words, {"model_sha256": asr.MODEL["sha256"]}


def separate_stems(a: argparse.Namespace, model_dir: Path):
    """Separate INPUT.wav and write both stems into DIR; (vocals, instrumental, rate, duration,
    stems, stem rate, separation stamp)."""
    progress("separate")
    try:
        x, rate = read_wav(a.wav)
    except (OSError, ValueError, EOFError, wave.Error) as e:
        raise DecodeError(str(e)) from e
    duration = x.shape[0] / rate
    mono_source = bool(np.array_equal(x[:, 0], x[:, 1]))
    vocals, instrumental, sep = separate(x, rate, model_dir, a.threads)
    # no side signal: the stereo-width evidence of the lead gate is absent (#589)
    sep = {**sep, "mono_source": True} if mono_source else sep
    del x
    # the stems are kept with the song (PFS-43): `<source name> [INSTR].flac` / `[VOC].flac`; the
    # background stems of a song that has its own `.txt` are lossy `.ogg` (#863)
    lossy = bool(getattr(a, "separate_only", False))
    ext = "ogg" if lossy else "flac"
    stems = {
        "instrumental": f"{a.source.stem} [INSTR].{ext}",
        "vocals": f"{a.source.stem} [VOC].{ext}",
    }
    # at the rate of the source, not of the job WAV
    stem_rate = a.source_rate or rate
    a.out.mkdir(parents=True, exist_ok=True)
    write_stem(a.out / stems["instrumental"], instrumental, rate, stem_rate, lossy)
    write_stem(a.out / stems["vocals"], vocals, rate, stem_rate, lossy)
    return vocals, instrumental, rate, duration, stems, stem_rate, sep


def run_separate_only(a: argparse.Namespace) -> dict:
    """`--separate-only`: the stems of a song that has its own `.txt`, nothing else."""
    global _stages
    _stages = {"separate": 0.0}
    t0 = time.monotonic()
    model_dir = models.model_dir(a.model_dir)
    _v, _i, _rate, duration, stems, stem_rate, sep = separate_stems(a, model_dir)
    record = {
        "schema": STEMS_SCHEMA,
        "pipeline": PIPELINE,
        "duration_s": round(duration, 3),
        "stems": {**stems, "rate": stem_rate, "channels": 2},
        "stages": {"separate": sep},
        "flags": [],
        "reason": None,
        "seconds": round(time.monotonic() - t0, 1),
    }
    (a.out / "prep.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    return record


def finish_chart(a, txt, model, chart_stamp, sep, duration, stems, stem_rate, t0) -> dict:
    """The result of a song whose chart fits: its text, no generated notes, no contour (the song is
    scored by its notes)."""
    (a.out / "song.txt").write_bytes(txt)
    syllables = sum(len(line["notes"]) for line in model["voices"][0]["lines"])
    record = {
        "schema": "usn.prep/0",
        "pipeline": PIPELINE,
        "source": {"name": a.source.name,
                   "sha256": hashlib.sha256(a.source.read_bytes()).hexdigest()},
        "duration_s": round(duration, 3),
        "note_coverage": chartfit.coverage(model),
        "stems": {**stems, "rate": stem_rate, "channels": 2},
        "chart": chart_stamp["chart"],
        "stages": {"separate": sep,
                   "lyrics": {"source": "chart", "language": model["metadata"]["language"],
                              "syllables": syllables},
                   "chart": chart_stamp},
        "flags": [],
        "reason": None,
        "seconds": round(time.monotonic() - t0, 1),
    }  # fmt: skip
    (a.out / "prep.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    return record


def run(a: argparse.Namespace) -> dict:
    if getattr(a, "separate_only", False):  # absent: the whole pipeline
        return run_separate_only(a)
    from usn import contour

    t0 = time.monotonic()
    work = a.out / "work"
    work.mkdir(parents=True, exist_ok=True)
    model_dir = models.model_dir(a.model_dir)
    vocals, instrumental, rate, duration, stems, stem_rate, sep = separate_stems(a, model_dir)
    stem = work / "vocals.wav"
    write_mono(stem, vocals.mean(axis=1), rate)
    progress("pitch")
    result = contour.contour(stem)
    # a hand-made chart beside the file that fits our vocal stem is the song (issue #826, PFS-53)
    chart_stamp: dict = {}
    if chartfit.candidates(a.source):
        env, env_hop = chartfit.onset_envelope(vocals.mean(axis=1), rate)
        track = chartfit.Track.from_frames(
            [f["t_s"] for f in result["frames"]], [f["f0_hz"] for f in result["frames"]],
            duration, env, env_hop)  # fmt: skip
        txt, model, chart_stamp = chartfit.use(a.source, track, stems)
        if txt is not None:
            stem.unlink(missing_ok=True)
            work.rmdir()
            return finish_chart(a, txt, model, chart_stamp, sep, duration, stems, stem_rate, t0)
    # Fetch once per preparation; the same texts serve the lyrics fallback below.
    artist, title = song.split_name(a.source.stem)
    artist = os.environ.get("USN_LOOKUP_ARTIST", artist) or None
    title = os.environ.get("USN_LOOKUP_TITLE", title)
    downloaded, usdb_stamp = [], {}
    if a.online_lyrics:
        creds, _where = secrets.load()
        cache = getattr(a, "usdb_cache", None)
        downloaded, usdb_stamp = usdb.cached_charts(cache, artist, title, creds)
        if downloaded:
            (a.out / "usdb-cache.json").write_text(
                json.dumps(downloaded, ensure_ascii=False), encoding="utf-8"
            )
        if downloaded:
            env, env_hop = chartfit.onset_envelope(vocals.mean(axis=1), rate)
            track = chartfit.Track.from_frames(
                [f["t_s"] for f in result["frames"]], [f["f0_hz"] for f in result["frames"]],
                duration, env, env_hop)  # fmt: skip
            for song_id, data in downloaded:
                # Record source and stable ID in the chart itself, including on re-export.
                data = "\n".join(
                    line
                    for line in data.splitlines()
                    if not line.upper().startswith("#PROVIDEDBY:")
                )
                data = (
                    f"#PROVIDEDBY:https://usdb.animux.de/index.php?link=detail&id={song_id}\n{data}"
                )
                txt, model, chart_stamp = chartfit.use_data(
                    a.source, track, stems, [(str(song_id), data.encode("utf-8"))]
                )
                if txt is not None:
                    chart_stamp["chart"].update(source="usdb", id=song_id)
                    stem.unlink(missing_ok=True)
                    work.rmdir()
                    return finish_chart(
                        a, txt, model, chart_stamp, sep, duration, stems, stem_rate, t0
                    )
    ft = lead.stem_features(result, vocals, instrumental, rate)
    del vocals, instrumental
    notes, gated = lead.select(result["notes"], ft)
    notes = clean.clean(notes)
    progress("lyrics")
    lyr = lyrics.load(a.source)
    artist, title = song.split_name(a.source.stem)
    artist = os.environ.get("USN_LOOKUP_ARTIST", artist) or None
    title = os.environ.get("USN_LOOKUP_TITLE", title)
    asr_stamp = {}
    words: list = []
    # W-1: the words say where the lead voice sings, also for a song with lyrics (they are then
    # evidence only; the lyrics stay the text)
    language, words, asr_stamp = recognise(stem, model_dir, a.threads, notes)
    if words:
        notes, gated = lead.select(result["notes"], ft, words)
        notes = clean.clean(notes)
    lead_stamp: dict = {}
    if lyr.source != "none":  # the stamp of the evidence stays out of the `lyrics` stage
        words, lead_stamp, asr_stamp = [], {"asr": asr_stamp}, {}
    elif a.online_lyrics:  # opt-in; the recognised words check the text and time it
        found, stamp = online.find(artist, title, duration, words, notes=notes)
        asr_stamp["online"] = stamp
        if found:
            lyr = lyrics.from_lines(found.lines, found.starts, "online:lrclib")
            words = []
        else:  # PFS-53: USDB with the user's own account is the last online source
            found, stamp = usdb.from_charts(downloaded, duration, words, usdb_stamp)
            asr_stamp["usdb"] = stamp
            if found:
                lyr = lyrics.from_lines(found.lines, found.starts, "online:usdb")
                words = []
    progress("assemble")
    syllables = lyr.syllables
    if words:
        lines, facts = pair.pair_words(notes, words, language)
        sung = [n["text"] for line in lines for n in line]
        syllables = sum(t != pair.PLACEHOLDER and not t.startswith(pair.CONTINUATION) for t in sung)
        if syllables:
            lyr = lyrics.Lyrics("asr", language)
    if not words or not syllables:
        lines, facts = pair.pair(notes, lyr.lines, lyr.starts)
    if not lines:
        raise song.SongError("NO_NOTES", "no sung note found")
    _model, txt = song.build(lines, a.source.name, title, artist, lyr.language, stems)
    (a.out / "song.txt").write_bytes(txt)
    # the pitch the lead voice sings, for the contour mode of the scoring (ADR-0034, SPEC.md)
    ref_text, ref_stamp = refcontour.dump(refcontour.build(result["frames"], notes))
    (a.out / refcontour.FILE).write_text(ref_text, encoding="utf-8")
    stem.unlink(missing_ok=True)
    work.rmdir()
    free = lyr.source == "none"
    digest = hashlib.sha256(a.source.read_bytes()).hexdigest()
    record = {
        "schema": "usn.prep/0",
        "pipeline": PIPELINE,
        "source": {"name": a.source.name, "sha256": digest},
        "duration_s": round(duration, 3),
        "note_coverage": [[n["beat"], n["beat"] + n["len"]] for n in pair.snap(notes)],
        "stems": {**stems, "rate": stem_rate, "channels": 2},
        "contour": ref_stamp,
        "stages": {"separate": sep,
                   "pitch": {"method": "usn.contour/1+lead+clean", **gated, **lead_stamp},
                   "lyrics": {"source": lyr.source, "language": lyr.language,
                              "syllables": syllables, **asr_stamp},
                   "pair": facts, **({"chart": chart_stamp} if chart_stamp else {})},
        "flags": ["lyrics-free"] if free else [],
        "reason": "MISSING_LYRICS" if free else None,
        "seconds": round(time.monotonic() - t0, 1),
    }  # fmt: skip
    (a.out / "prep.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    return record


def lookup_main(argv: list[str]) -> int:
    """`lyrics-lookup`: LRCLIB synced lines for an unprepared song, JSON on stdout (#829).

    Light: no audio, no models, no separation. Always exits 0 with `lines` (possibly empty)."""
    ap = argparse.ArgumentParser(prog="usn-prep lyrics-lookup")
    ap.add_argument("--artist", default="")
    ap.add_argument("--title", required=True)
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--timeout", type=float, default=online.SYNCED_TIMEOUT_S)
    a = ap.parse_args(argv)
    lines, stamp = online.lookup_synced(a.artist, a.title, a.duration, a.timeout)
    print(json.dumps({"lines": lines, "stamp": stamp}, ensure_ascii=False), flush=True)
    return 0


def genre_main(argv: list[str]) -> int:
    """`genre-lookup`: MusicBrainz genre of an artist, JSON on stdout (#861). Always exits 0."""
    ap = argparse.ArgumentParser(prog="usn-prep genre-lookup")
    ap.add_argument("--artist", required=True)
    ap.add_argument("--timeout", type=float, default=genre.TIMEOUT_S)
    a = ap.parse_args(argv)
    print(json.dumps(genre.lookup(a.artist, a.timeout), ensure_ascii=False), flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["install-models"]:
        return models.main(argv[1:])
    if argv[:1] == ["usdb-account"]:
        return secrets.main(argv[1:])
    if argv[:1] == ["lyrics-lookup"]:
        return lookup_main(argv[1:])
    if argv[:1] == ["genre-lookup"]:
        return genre_main(argv[1:])
    ap = argparse.ArgumentParser(prog="usn-prep", description=__doc__.splitlines()[0])
    ap.add_argument("--wav", type=Path, required=True)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--source-rate", type=int, help="rate of --source, default that of --wav")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model-dir", type=Path)
    ap.add_argument("--usdb-cache", type=Path, help=argparse.SUPPRESS)
    ap.add_argument("--online-lyrics", action="store_true", help="opt-in: look up lyrics at LRCLIB")
    ap.add_argument("--separate-only", action="store_true", help="stems only (own .txt)")
    ap.add_argument("--threads", type=int, default=max(1, (os.process_cpu_count() or 2) // 2))
    a = ap.parse_args(argv)
    try:
        record = run(a)
    except song.SongError as e:
        reason = "LOW_CONFIDENCE" if e.reason == "NO_NOTES" else "STAGE_CRASH"
        emit("failed", reason=reason, detail=f"{e.reason}: {e.detail}")
        return 1
    except MemoryError:
        emit("failed", reason="WORKER_OOM", detail="MemoryError")
        return 1
    except DecodeError as e:
        emit("failed", reason="DECODE", detail=str(e))
        return 1
    except Exception as e:  # noqa: BLE001 - every failure ends in a defined event (DR-IF03)
        traceback.print_exc(file=sys.stderr)
        emit("failed", reason="STAGE_CRASH", detail=f"{type(e).__name__}: {e}")
        return 1
    emit("done", flags=record["flags"], reason=record["reason"], duration_s=record["duration_s"],
         method=record["stages"]["separate"]["method"])  # fmt: skip
    return 0
