# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-gt: ground-truth annotation from a classic .txt (SP-C2, WP-M1-16).

derive(model)  song model v0 -> annotation `usn.ground-truth/0`: per note absolute onset/offset
               (s), MIDI pitch, f0 (Hz), syllable, line and voice, beat grid; reference f0 track.
to_model(ann)  annotation -> song model (lossless inverse of derive).
pair_audio     declared audio file + duration check (`RC-GT-*` flags).
Annotations carry lyrics: they are written only below $USN_WORK_DIR/annotations (ADR-0021).
"""

import argparse
import hashlib
import json
import math
import sys
import wave
from pathlib import Path

from usn import codec
from usn.conformance import _comparable, approx_equal
from usn.paths import PathError, fail_json, resolve
from usn.songmodel import verify_model

SCHEMA = "usn.ground-truth/0"
HOP_S = 0.01  # reference f0 track frame hop [PROPOSAL]
DURATION_TOL_S = 0.25  # notes may end at most this far after the audio ends [PROPOSAL]
PITCHED = ("normal", "golden")  # freestyle/rap carry no pitch truth (unvoiced in the f0 track)
_HEADER = ("metadata", "media", "timing", "segments", "provenance")
FLAGS = {
    "RC-GT-AUDIO-MISSING": "declared audio file not found next to the .txt",
    "RC-GT-DURATION-UNKNOWN": "audio duration unreadable (only WAV is measured)",
    "RC-GT-DURATION-MISMATCH": "notes end later than the audio plus DURATION_TOL_S",
}


class GtError(Exception):
    """Input that cannot yield an annotation (fatal parse, invalid model, bad path)."""


def midi_hz(pitch: float) -> float:
    return 440.0 * 2 ** ((pitch - 69) / 12)


def derive(model: dict) -> dict:
    """Annotation of a schema-valid song model (every voice, line and note kept in order)."""
    if errs := verify_model(model):
        raise GtError(f"invalid song model: {errs[:3]}")
    notes = []
    for vi, voice in enumerate(model["voices"]):
        for li, line in enumerate(voice["lines"]):
            for n in line["notes"]:
                notes.append(
                    {
                        "voice": vi,
                        "line": li,
                        "syllable": n["text"],
                        "onset_s": n["start_s"],
                        "offset_s": n["start_s"] + n["duration_s"],
                        "duration_s": n["duration_s"],
                        "start_beat": n["start_beat"],
                        "duration_beat": n["duration_beat"],
                        "pitch": n["pitch"],
                        "f0_hz": midi_hz(n["pitch"]) if n["kind"] in PITCHED else None,
                        "kind": n["kind"],
                        "confidence": n["confidence"],
                    }
                )
    end = max((n["offset_s"] for n in notes), default=0.0)
    frames = math.ceil(end / HOP_S) + 1
    tracks = []
    for vi, voice in enumerate(model["voices"]):
        f0 = [0.0] * frames  # 0.0 = unvoiced
        for n in (n for n in notes if n["voice"] == vi and n["f0_hz"] is not None):
            for k in range(math.ceil(n["onset_s"] / HOP_S), frames):
                if k * HOP_S >= n["offset_s"]:
                    break
                f0[k] = n["f0_hz"]
        tracks.append({"voice": vi, "id": voice["id"], "f0_hz": f0})
    ann = {"schema": SCHEMA, "header": {k: model[k] for k in _HEADER}}
    ann |= {"voices": [v["id"] for v in model["voices"]], "notes": notes, "notes_end_s": end}
    ann |= {"f0_track": {"hop_s": HOP_S, "frames": frames, "voices": tracks}}
    ann |= {"audio": {"declared": model["media"]["audio"], "duration_s": None}, "flags": []}
    return ann


def to_model(ann: dict) -> dict:
    """Song model v0 from an annotation; inverse of derive()."""
    if ann.get("schema") != SCHEMA:
        raise GtError(f"not a {SCHEMA} annotation")
    voices = [{"id": vid, "lines": []} for vid in ann["voices"]]
    for n in ann["notes"]:
        lines = voices[n["voice"]]["lines"]
        while len(lines) <= n["line"]:
            lines.append({"notes": []})
        lines[n["line"]]["notes"].append(
            {
                "start_s": n["onset_s"],
                "duration_s": n["duration_s"],
                "start_beat": n["start_beat"],
                "duration_beat": n["duration_beat"],
                "pitch": n["pitch"],
                "kind": n["kind"],
                "text": n["syllable"],
                "confidence": n["confidence"],
            }
        )
    return {"schema": "usn.song-model/0"} | ann["header"] | {"voices": voices}


def wav_duration(path: Path) -> float | None:
    try:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / w.getframerate()
    except (wave.Error, EOFError, ZeroDivisionError, OSError):
        return None


def pair_audio(ann: dict, folder: Path) -> dict:
    """Resolve the declared audio below `folder`, measure it, add RC-GT flags (in place)."""
    audio, name = ann["audio"], ann["audio"]["declared"]
    path = (folder / name).resolve()
    flags = ann["flags"]
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        flags.append("RC-GT-AUDIO-MISSING")
        return ann
    audio["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    dur = wav_duration(path)
    audio["duration_s"] = dur
    if dur is None:
        flags.append("RC-GT-DURATION-UNKNOWN")
    elif ann["notes_end_s"] > dur + DURATION_TOL_S:
        flags.append("RC-GT-DURATION-MISMATCH")
    return ann


def derive_file(txt: Path) -> dict:
    """.txt on disk -> annotation with audio pairing; fatal parse -> GtError."""
    try:
        res = codec.parse(txt.read_bytes())
    except OSError as e:
        raise GtError(str(e)) from e
    if res.model is None:
        raise GtError(
            "fatal: " + ", ".join(r.code for r in res.reasons if codec.SEVERITY[r.code] == "fatal")
        )
    ann = derive(res.model)
    ann["source_reasons"] = [
        {"code": r.code, "severity": codec.SEVERITY[r.code]} for r in res.reasons
    ]
    return pair_audio(ann, txt.parent)


def roundtrip(data: bytes) -> dict:
    """.txt -> model -> annotation (via JSON) -> model -> .txt; lossless iff all hold.

    reparse_equal ignores provenance.source: the writer always emits UTF-8, #VERSION:1.0.0."""
    res = codec.parse(data)
    if res.model is None:
        raise GtError("fatal parse")
    ann = json.loads(json.dumps(derive(res.model)))
    back = to_model(ann)
    again = codec.parse(codec.write(back))
    return {
        "model_equal": back == res.model,
        "txt_stable": codec.write(back) == codec.write(res.model),
        "reparse_equal": approx_equal(_comparable(again.model), _comparable(res.model)),
    }


def write_annotation(ann: dict, name: str, env: dict[str, str] | None = None) -> Path:
    """Write annotations/<name>.json under USN_WORK_DIR; refuse any other location."""
    if not name or name != Path(name).name or name.startswith("."):
        raise GtError(f"invalid annotation name: {name!r}")
    work = resolve("USN_WORK_DIR", env)
    out = (work / "annotations" / f"{name}.json").resolve()
    if not out.is_relative_to(work):
        raise GtError("annotation path escapes USN_WORK_DIR")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ann, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-gt", description="Ground truth from classic .txt")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("derive", help="write $USN_WORK_DIR/annotations/NAME.json")
    d.add_argument("txt", type=Path)
    d.add_argument("--name", help="annotation name (default: sha256 of the .txt)")
    r = sub.add_parser("roundtrip", help="check .txt -> annotation -> .txt is lossless")
    r.add_argument("txt", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "roundtrip":
            res = roundtrip(a.txt.read_bytes())
            print(json.dumps({"ok": all(res.values()), **res}))
            return 0 if all(res.values()) else 1
        name = a.name or hashlib.sha256(a.txt.read_bytes()).hexdigest()
        ann = derive_file(a.txt)
        out = write_annotation(ann, name)
    except PathError as e:
        return fail_json(e)
    except (GtError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps({"ok": not ann["flags"], "annotation": str(out), "flags": ann["flags"]}))
    return 1 if ann["flags"] else 0


if __name__ == "__main__":
    sys.exit(main())
