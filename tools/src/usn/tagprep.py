# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.tagprep: prepare a library song from its embedded lyrics tag (KPI-G15 V1, SP-A3.1, RDY-31).

Run ``python -m usn.tagprep --theta X --variant centre|mask --lang de|en --stratum NAME --out OUTDIR
[--lyrics-dir DIR] AUDIO...``. OUTDIR must lie under USN_WORK_DIR (ADR-0021). Song id = file stem;
a user lyrics file is ``DIR/<stem>.txt``. Writes OUTDIR ``records.jsonl`` (one ``usn.autoplay``
record per song) and ``tagprep.json`` (per song: lyrics source, tag reason, readiness summary;
no lyrics, audio or paths). Exit 0 when every song reached a state.
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured run,
no new dependency; generated files only under USN_WORK_DIR.

Chain, existing modules reused unchanged: ``usn.lyrictag`` (tag -> UTF-8 lyrics or a reason) ->
``usn.prepverdict.Prep`` (lyrics input, preparation queue, readiness verdict) -> ``usn.autoplay``
record with variant V1 (tag) or V2 (user file).

Results (every case has a state; none raises):
- usable tag: lyrics from the tag, V1, state from the verdict (playable, fallback, ...).
- tag absent, empty, malformed, in an unsupported container (e.g. plain WAV): never lyrics; the
  song is prepared lyrics-free (playable-reduced MISSING_LYRICS, RDY-38), ``tag_reason`` holds the
  ``usn.lyrictag`` reason, record variant V1.
- tag text that ``usn.lyricprep`` cannot prepare: ``tag_reason`` ``unpreparable_lyrics``, same.
- tag and user file both present: the user file wins, the tag is not read, variant V2.
- unreadable audio file: the queue reports failed DECODE (RDY-27).

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- T-1 Audio payload: ``usn.pipeline`` decodes WAV only. A file with an ID3v2 prefix followed by a
  16-bit PCM WAV is the tagged audio file; the tag is stripped into ``USN_WORK_DIR/tagprep/audio``
  and the copy is the queue input. A FLAC file is tag-readable but has no decoder here: the queue
  reports failed DECODE. The input is opened read-only.
- T-2 Variant: V1 = lyrics from the tag or its fallback; V2 = lyrics from the user file. The queue
  key is ``<stem>.<variant>``, so V1 and V2 of one song keep separate states; the record names the
  stem. A user file wins over a tag because it is explicit input.
- T-3 Change detection: a fingerprint of audio payload hash, lyrics source and prepared-lyrics
  hash is kept per queue key under ``USN_WORK_DIR/tagprep/fp``. A different fingerprint (also a
  tag edit with unchanged samples) invalidates the song before it is enqueued again: a new attempt
  that never publishes the old result for the new text. The stage cache key contains the lyrics.
- T-4 Records follow ``usn.prepverdict`` (V-6): ``sp_k6s`` and ``sp_k4_line`` null.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from usn import autoplay, lyricprep, lyrictag, prepverdict, vocalcut
from usn import readiness as rdy
from usn.paths import PathError, fail_json, resolve


def _payload(data: bytes) -> bytes:
    """Audio bytes without an ID3v2 prefix (T-1); unparsable prefixes keep the whole file."""
    if data[:3] != b"ID3" or len(data) < 10 or any(b & 128 for b in data[6:10]):
        return data
    size = sum(b << (7 * (3 - i)) for i, b in enumerate(data[6:10]))
    end = 10 + size + (10 if data[3] == 4 and data[5] & 0x10 else 0)
    return data[end:] if end <= len(data) else data


def _atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


class TagPrep:
    def __init__(self, store: Path, *, variant: str, theta: float, hook=None):
        self.prep = prepverdict.Prep(store, variant=variant, theta=theta, hook=hook)
        self.work = resolve("USN_WORK_DIR") / "tagprep"
        for sub in ("audio", "fp"):
            (self.work / sub).mkdir(parents=True, exist_ok=True)
        self.info = {}  # key -> lyric-free facts of the last submit

    def _lyrics(self, audio: Path, user: bytes | None) -> tuple[bytes | None, str, str | None]:
        """(lyrics, source, tag reason); lyrics None = prepare lyrics-free."""
        if user is not None:
            source, lyr, reason = "user_file", user, None
        else:
            lyr, report = lyrictag.inspect(audio)
            source, reason = ("tag", None) if lyr is not None else ("none", report["reason"])
        return lyr, source, reason

    def submit(self, stem: str, audio: Path, lang: str, user: bytes | None = None) -> str:
        """Prepare one song; returns the queue key. Never raises for a broken tag."""
        lyr, source, reason = self._lyrics(audio, user)
        if lyr is not None:
            try:
                marked, _ = lyricprep.prepare(lyr, lang)
            except lyricprep.LyricError:
                lyr, marked, source = None, "", "none"
                reason = "unpreparable_lyrics"
        else:
            marked = ""
        tl_variant = "V2" if source == "user_file" else "V1"
        key = f"{stem}.{tl_variant}"
        try:
            data = audio.read_bytes()
        except OSError:
            data = None
        if data is None:
            wav = audio  # the queue reports failed DECODE
            digest = "unreadable"
        else:
            body = _payload(data)
            digest = hashlib.sha256(body).hexdigest()
            wav = self.work / "audio" / f"{key}.wav"
            _atomic(wav, body)
        fp = hashlib.sha256(json.dumps([digest, source, marked]).encode()).hexdigest()
        fp_file = self.work / "fp" / f"{key}.txt"
        old = fp_file.read_text() if fp_file.is_file() else None
        if old is not None and old != fp and key in self.prep.queue.orch.songs:
            self.prep.queue.invalidate(key)  # T-3: new attempt, old result is not published
        self.prep.submit(key, wav, lyr, lang)
        _atomic(fp_file, fp.encode())
        self.info[key] = {"stem": stem, "tl_variant": tl_variant, "lyrics_source": source,
                          "tag_reason": reason}  # fmt: skip
        return key

    def drain(self):
        return self.prep.drain()

    def record(self, key: str, *, stratum: str) -> dict:
        i = self.info[key]
        rec = self.prep.record(key, tl_variant=i["tl_variant"], stratum=stratum)
        rec["song"] = i["stem"]
        return rec

    def summary(self, key: str) -> dict:
        return {**self.info[key], **self.prep.summary(key)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.tagprep", description=__doc__.split("\n")[0])
    ap.add_argument("--theta", type=float, required=True, help="confidence threshold, no default")
    ap.add_argument("--variant", required=True, choices=sorted(vocalcut.VARIANTS))
    ap.add_argument("--lang", required=True, help="de|en; any other code leaves words unsplit")
    ap.add_argument("--stratum", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--lyrics-dir", type=Path)
    ap.add_argument("audio", type=Path, nargs="+", help="tagged audio files (T-1)")
    a = ap.parse_args(argv)
    try:
        out = a.out.resolve()
        if not out.is_relative_to(resolve("USN_WORK_DIR")):
            print(json.dumps({"ok": False, "reason": "output_outside_work", "out": str(out)}))
            return 2
        out.mkdir(parents=True, exist_ok=True)
        tp = TagPrep(out / "store.json", variant=a.variant, theta=a.theta)
        keys = []
        for path in a.audio:
            lyr = a.lyrics_dir / f"{path.stem}.txt" if a.lyrics_dir else None
            user = lyr.read_bytes() if lyr and lyr.is_file() else None
            keys.append(tp.submit(path.stem, path, a.lang, user))
        tp.drain()
        recs = [tp.record(k, stratum=a.stratum) for k in keys]
        text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in recs)
        autoplay.parse(text)  # the record must be valid TL-K1 input
        (out / "records.jsonl").write_text(text, encoding="utf-8")
        summary = {k: tp.summary(k) for k in keys}
        (out / "tagprep.json").write_text(json.dumps(summary, indent=2) + "\n")
    except PathError as e:
        return fail_json(e)
    except (OSError, rdy.ReadinessError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
