# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Manual song corrections (SP-A4.3, SP-A4.4; prototype, no maturity credit).

Run python -m usn.correct --help. All output files must be new and under USN_WORK_DIR;
models and correction files may contain lyrics. The input song file is hashed as bytes;
the prepared model bytes and its nonempty preparation stamp also bind a correction.
Undo returns the original model bytes exactly. A correction is a separate JSON file, and
its manual_intervention boolean can be copied into an usn.autoplay record.

Prototype assumptions: offset and gap move notes and reduced segments, not audio markers;
tempo multiplies BPM and scales note/segment times around the gap. Negative note times and
notes ending after timing.end_s are rejected when an end is present. Tempo requires a grid;
classic beat positions stay fixed. Export quantises through the reference codec; import
compares against that exported baseline, pairs notes by voice and ordinal position, counts
added/deleted notes in all three categories, and retains original metadata, media, segments
and provenance. Codec warnings are rejected rather than silently accepting repairs.
"""

import argparse
import copy
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

from usn import codec, songmodel
from usn.paths import PathError, resolve


class CorrectionError(ValueError):
    pass


def fail(code):
    raise CorrectionError(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(model):
    errors = songmodel.verify_model(model)
    if errors:
        fail("RC-COR-MODEL: " + str(errors[0]))
    t = model["timing"]
    for key in ("bpm", "beat_s", "gap_s", "start_s", "end_s", "video_gap_s", "preview_start_s"):
        if t[key] is not None and not math.isfinite(t[key]):
            fail("RC-COR-NONFINITE")
    for _, note in songmodel._notes(model):
        if not all(math.isfinite(note[k]) for k in ("start_s", "duration_s", "pitch")):
            fail("RC-COR-NONFINITE")
        if note["start_s"] < 0:
            fail("RC-COR-NEGATIVE-TIME")
        end = model["timing"]["end_s"]
        if end is not None and note["start_s"] + note["duration_s"] > end + 1e-6:
            fail("RC-COR-PAST-END")
    return model


def identity(base, song):
    model = json.loads(base)
    validate(model)
    stamp = model["provenance"]["stamp"]
    if not isinstance(stamp, str) or not stamp:
        fail("RC-COR-STAMP")
    return model, {"song_sha256": digest(song), "model_sha256": digest(base), "stamp": stamp}


def adjust(model, operation, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        fail("RC-COR-VALUE")
    out = copy.deepcopy(model)
    t = out["timing"]
    if operation in ("offset", "gap"):
        delta = value if operation == "offset" else value - t["gap_s"]
        t["gap_s"] += delta
        scale = 1
    elif operation == "tempo":
        if value <= 0 or t["bpm"] is None or t["beat_s"] is None:
            fail("RC-COR-TEMPO")
        delta, scale = 0, 1 / value
        t["bpm"] *= value
        t["beat_s"] *= scale
    else:
        fail("RC-COR-OPERATION")
    for _, n in songmodel._notes(out):
        n["start_s"] = t["gap_s"] + (n["start_s"] - t["gap_s"] + delta) * scale
        n["duration_s"] *= scale
    for segment in out["segments"]:
        for k in ("start_s", "end_s"):
            segment[k] = t["gap_s"] + (segment[k] - t["gap_s"] + delta) * scale
    return validate(out)


def export(model):
    validate(model)
    if not model["timing"]["bpm"] or not model["timing"]["beat_s"]:
        fail("RC-COR-GRID")
    try:
        return codec.write(model)
    except (ValueError, TypeError, ZeroDivisionError, OverflowError) as exc:
        raise CorrectionError("RC-COR-EXPORT") from exc


def imported(data):
    result = codec.parse(data)
    if result.status != "ok" or result.model is None:
        fail("RC-COR-CODEC: " + ",".join(r.code for r in result.reasons))
    return validate(result.model)


def changes(before, after):
    counts = dict(notes=0, syllables=0, timing=0)
    old = {v["id"]: [n for line in v["lines"] for n in line["notes"]] for v in before["voices"]}
    new = {v["id"]: [n for line in v["lines"] for n in line["notes"]] for v in after["voices"]}
    for voice in old.keys() | new.keys():
        for a, b in itertools.zip_longest(old.get(voice, []), new.get(voice, [])):
            if a is None or b is None:
                for key in counts:
                    counts[key] += 1
            else:
                counts["notes"] += (a["pitch"], a["kind"]) != (b["pitch"], b["kind"])
                counts["syllables"] += a["text"] != b["text"]
                counts["timing"] += (a["start_s"], a["duration_s"]) != (
                    b["start_s"],
                    b["duration_s"],
                )
    return counts


def create(base, song, operation, value=None, edited=None):
    model, key = identity(base, song)
    report = None
    if operation == "import":
        baseline = imported(export(model))
        changed = imported(edited)
        report = changes(baseline, changed)
        out = copy.deepcopy(model)
        out["voices"] = changed["voices"]
        out["timing"]["bpm"] = changed["timing"]["bpm"]
        out["timing"]["beat_s"] = changed["timing"]["beat_s"]
        out["timing"]["gap_s"] = changed["timing"]["gap_s"]
        validate(out)
    else:
        out = adjust(model, operation, value)
    return {"identity": key, "manual_intervention": True, "model": out, "changes": report}


def apply(base, song, correction):
    _, key = identity(base, song)
    if correction.get("identity") != key or correction.get("manual_intervention") is not True:
        fail("RC-COR-IDENTITY")
    return validate(correction["model"])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action", choices=["offset", "gap", "tempo", "export", "import", "apply", "undo"]
    )
    p.add_argument("model", type=Path)
    p.add_argument("song", type=Path, help="song content whose bytes identify the source")
    p.add_argument("output", type=Path)
    p.add_argument("--value", type=float)
    p.add_argument("--input", type=Path, help="edited text or correction JSON")
    a = p.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        output = a.output.resolve()
        if not output.is_relative_to(work) or output == work:
            fail("RC-COR-OUTPUT-PATH")
        base, song = a.model.read_bytes(), a.song.read_bytes()
        model, _ = identity(base, song)
        report = None
        if a.action == "export":
            data = export(model)
        elif a.action in ("apply", "undo"):
            correction = json.loads(a.input.read_bytes())
            corrected = apply(base, song, correction)
            data = (
                base
                if a.action == "undo"
                else (json.dumps(corrected, ensure_ascii=False) + "\n").encode()
            )
        else:
            edited = a.input.read_bytes() if a.action == "import" else None
            record = create(base, song, a.action, a.value, edited)
            data = (json.dumps(record, ensure_ascii=False) + "\n").encode()
            report = record["changes"]
        with output.open("xb") as f:
            f.write(data)
        if report is not None:
            print(json.dumps(report))
    except (ValueError, OSError, TypeError, KeyError, AttributeError, PathError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
