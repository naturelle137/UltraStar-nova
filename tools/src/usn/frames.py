# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Live pitch frame stream v0 (DR-IF07): validator, replay runner, conversion to pitch tracks.

Contract: tests/conformance/frames/ (schema-v0.json, README.md). Standard library only; no pitch
method is chosen (DR-AD02). Tooling, no maturity credit.

  python -m usn.frames validate STREAM.json     exit 1 on any violation, reasons as JSON
  python -m usn.frames run --wav IN.wav [--timeout S] -- COMMAND...
                                                run COMMAND IN.wav twice, validate, compare
  python -m usn.frames to-track STREAM.json     usn.pitch-track/0 as read by scoring.load_track

Prototype assumptions (choices the specs leave open, not decisions):
  P-1 frame i is stamped t_s = (i + 1) / frame_rate_hz - algorithmic_delay_s: the end of its
      analysis window minus the stated delay. A stream whose first frame deviates by more than
      TOL_S breaks RC-FR-DELAY; later frames are checked against the same grid.
  P-2 spacing: a frame deviating from the grid by more than TOL_S (1 ms) is jitter
      (RC-FR-JITTER); a gap of 1.5 periods or more between neighbours is a dropped frame
      (RC-FR-DROPPED). Time must be strictly increasing (RC-FR-TIME-ORDER).
  P-3 against the WAV, the frame count may differ from floor(duration x rate) by 1 (RC-FR-COUNT).
  P-4 `voiced` is explicit; `f0_hz` is a positive number iff voiced, else null
      (RC-FR-UNVOICED-F0, RC-FR-VOICED-NO-F0).
  P-5 replay equality is exact (parsed JSON equal); the command gets the WAV path as its last
      argument and a timeout of 60 s by default (RC-FR-TIMEOUT).
  P-6 conversion to a pitch track drops `voiced` and `onset`; unvoiced frames become null f0.
Reason codes: RC-FR-SCHEMA, RC-FR-FIELDS, RC-FR-TYPE, RC-FR-RATE, RC-FR-DELAY, RC-FR-TIME-ORDER,
RC-FR-CONFIDENCE, RC-FR-UNVOICED-F0, RC-FR-VOICED-NO-F0, RC-FR-JITTER, RC-FR-DROPPED,
RC-FR-COUNT, RC-FR-CRASH, RC-FR-TIMEOUT, RC-FR-OUTPUT, RC-FR-NONDETERMINISTIC.
"""

import argparse
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

SCHEMA = "usn.pitch-frames/0"
TOL_S = 0.001
TIMEOUT_S = 60.0
TOP_KEYS = {"schema", "frame_rate_hz", "algorithmic_delay_s", "frames"}
FRAME_KEYS = {"t_s", "voiced", "f0_hz", "confidence", "onset"}


def _num(x) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x)


def validate(stream, wav_duration_s: float | None = None) -> list[dict]:
    """Reasons ({code, detail}, first occurrence per code); empty list = valid."""
    reasons: list[dict] = []

    def bad(code: str, detail: str) -> None:
        if all(r["code"] != code for r in reasons):
            reasons.append({"code": code, "detail": detail})

    if not isinstance(stream, dict) or set(stream) != TOP_KEYS:
        keys = sorted(set(stream) ^ TOP_KEYS) if isinstance(stream, dict) else "not an object"
        bad("RC-FR-FIELDS", f"top-level fields differ: {keys}")
        return reasons
    if stream["schema"] != SCHEMA:
        bad("RC-FR-SCHEMA", f"schema must be {SCHEMA!r}")
    rate, delay, frames = stream["frame_rate_hz"], stream["algorithmic_delay_s"], stream["frames"]
    if not _num(rate) or rate <= 0:
        bad("RC-FR-RATE", "frame_rate_hz must be a positive number")
    if not _num(delay) or delay < 0:
        bad("RC-FR-DELAY", "algorithmic_delay_s must be a non-negative number")
    if not isinstance(frames, list):
        bad("RC-FR-TYPE", "frames must be an array")
        return reasons
    grid_ok = not reasons
    period = 1 / rate if grid_ok else 0.0
    prev = None
    for i, f in enumerate(frames):
        if not isinstance(f, dict) or set(f) != FRAME_KEYS:
            keys = sorted(set(f) ^ FRAME_KEYS) if isinstance(f, dict) else "not an object"
            bad("RC-FR-FIELDS", f"frame {i}: fields differ: {keys}")
            continue
        if not _num(f["t_s"]):
            bad("RC-FR-TYPE", f"frame {i}: t_s must be a finite number")
            continue
        if not isinstance(f["voiced"], bool) or not isinstance(f["onset"], bool):
            bad("RC-FR-TYPE", f"frame {i}: voiced and onset must be booleans")
        if not _num(f["confidence"]) or not 0 <= f["confidence"] <= 1:
            bad("RC-FR-CONFIDENCE", f"frame {i}: confidence outside [0, 1]")
        if f["voiced"] is False and f["f0_hz"] is not None:
            bad("RC-FR-UNVOICED-F0", f"frame {i}: f0_hz on an unvoiced frame")
        elif f["voiced"] is True and not (_num(f["f0_hz"]) and f["f0_hz"] > 0):
            bad("RC-FR-VOICED-NO-F0", f"frame {i}: voiced frame needs a positive f0_hz")
        t = f["t_s"]
        if prev is not None and t <= prev:
            bad("RC-FR-TIME-ORDER", f"frame {i}: t_s {t} not after {prev}")
        elif grid_ok and prev is not None and t - prev >= 1.5 * period:
            bad("RC-FR-DROPPED", f"frame {i}: gap {t - prev:.6f} s, period {period:.6f} s")
        if grid_ok:
            off = t - ((i + 1) * period - delay)
            if abs(off) > TOL_S:
                bad(
                    "RC-FR-DELAY" if i == 0 else "RC-FR-JITTER", f"frame {i}: {off:+.6f} s off grid"
                )
        prev = t
    if grid_ok and wav_duration_s is not None:
        want = math.floor(wav_duration_s * rate)
        if abs(len(frames) - want) > 1:
            bad("RC-FR-COUNT", f"{len(frames)} frames, expected {want} +-1")
    return reasons


def to_track(stream: dict) -> dict:
    """Valid stream -> usn.pitch-track/0 (P-6). Raises ValueError on an invalid stream."""
    reasons = validate(stream)
    if reasons:
        raise ValueError(f"invalid frame stream: {reasons[0]['code']}")
    frames = [
        [f["t_s"], f["f0_hz"] if f["voiced"] else None, f["confidence"]] for f in stream["frames"]
    ]
    return {"schema": "usn.pitch-track/0", "frames": frames}


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def _call(cmd: list[str], wav: Path, timeout_s: float):
    try:
        p = subprocess.run([*cmd, str(wav)], capture_output=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return None, {"code": "RC-FR-TIMEOUT", "detail": f"no result within {timeout_s} s"}
    except OSError as e:
        return None, {"code": "RC-FR-CRASH", "detail": f"cannot start command: {e}"}
    if p.returncode != 0:
        return None, {"code": "RC-FR-CRASH", "detail": f"exit status {p.returncode}"}
    try:
        return json.loads(p.stdout), None
    except ValueError:
        return None, {"code": "RC-FR-OUTPUT", "detail": "stdout is not JSON"}


def run(cmd: list[str], wav: Path, timeout_s: float = TIMEOUT_S) -> dict:
    """Call `cmd wav` twice; validate against the WAV and compare. {ok, reasons, frames}."""
    outs = []
    for _ in range(2):
        out, err = _call(cmd, wav, timeout_s)
        if err:
            return {"ok": False, "reasons": [err]}
        outs.append(out)
    reasons = validate(outs[0], _wav_duration(wav))
    if not reasons and outs[0] != outs[1]:
        reasons = [{"code": "RC-FR-NONDETERMINISTIC", "detail": "two runs differ"}]
    return {
        "ok": not reasons,
        "reasons": reasons,
        "frames": len(outs[0].get("frames", []))
        if isinstance(outs[0], dict) and isinstance(outs[0].get("frames"), list)
        else 0,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.frames", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate").add_argument("stream", type=Path)
    sub.add_parser("to-track").add_argument("stream", type=Path)
    r = sub.add_parser("run")
    r.add_argument("--wav", type=Path, required=True)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S)
    r.add_argument("command", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    if a.cmd == "run":
        command = a.command[1:] if a.command[:1] == ["--"] else a.command
        if not command:
            ap.error("run needs a command after --")
        res = run(command, a.wav, a.timeout)
        print(json.dumps(res))
        return 0 if res["ok"] else 1
    try:
        stream = json.loads(a.stream.read_text())
    except (OSError, ValueError) as e:
        print(json.dumps({"ok": False, "reasons": [{"code": "RC-FR-OUTPUT", "detail": str(e)}]}))
        return 1
    if a.cmd == "to-track":
        try:
            print(json.dumps(to_track(stream)))
        except ValueError as e:
            print(json.dumps({"ok": False, "error": str(e)}))
            return 1
        return 0
    reasons = validate(stream)
    print(json.dumps({"ok": not reasons, "reasons": reasons}))
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
