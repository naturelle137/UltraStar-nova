# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.latency: measurement procedure KPI-01 (KPI-01.RTL stability, KPI-01.FB feedback latency).

Tooling only, no capture and no host run (that stays with the audio engine, DR-N19): inputs are
WAV files and timestamp lists produced elsewhere. Definition: docs/strategy/metrics.md (KPI-01
block; VM-04). Deterministic, stdlib plus `usn.audio` and `usn.stats`.

Run: `python -m usn.latency MANIFEST.json [--level F|Q] [--frame-hz 60]`; one JSON report on
stdout, exit 0 only for an overall `pass`. MANIFEST (paths relative to the manifest file):
  {"sessions": [{"ref": "ref.wav", "cap": "cap.wav",
                 "tone_onsets_s": [...], "presented_s": [...]}, ...]}
`ref`/`cap` are the AT-02 click stimulus and its capture (RTL); `tone_onsets_s` are the injected
tone onsets and `presented_s` the pitch-indicator presentation timestamps (FB), same clock.

Prototype assumptions (choices the block leaves open, not decisions):
  P-1 RTL per session = median click delay via `audio.latency` (ref vs cap, channel 0); a session
      whose click onsets do not pair up (count mismatch) is `failed_sessions` and the RTL verdict
      is `incomplete`.
  P-2 RTL stability = sample SD (n-1) of the per-session RTL in ms, rounded to 1 us before the
      comparison. F: SD <= 5 ms passes. Q: the block gives no own threshold, the verdict is
      `reported`. The measurement is the AT-02 software path only (`path`); the device round trip
      needs AT-03 (OQ-18) and no AT-02 value stands in for it.
  P-3 FB per stimulus = first unused presentation timestamp at or after the tone onset within
      `WINDOW_S` (1 s), one-to-one in onset order. A stimulus without one is listed in `missing`
      and the verdict is `incomplete`; it is never dropped from the count.
  P-4 FB statistics pool all stimuli of all sessions: median and p95 (nearest rank, `stats`).
      Verdict `pass` if p95 <= 250 ms (F) or <= 100 ms (Q); equality passes.
  P-5 Procedure minimum 10 sessions x 20 stimuli (planned onsets per session, RTL clicks and FB
      tones each). Less gives `insufficient` and never a pass; `insufficient` outranks
      `incomplete`, which outranks `fail`, which outranks `pass` in the overall verdict.
  P-6 Presentation timestamps have one-frame uncertainty (1000 / frame_hz ms, 16.7 ms at 60 Hz);
      it is stated in the output (`presentation_uncertainty_ms`) and not subtracted.
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import audio, stats

MIN_SESSIONS = 10
MIN_STIMULI = 20
WINDOW_S = 1.0
RTL_SD_MS = 5.0
FB_P95_MS = {"F": 250.0, "Q": 100.0}
PATH_NOTE = "AT-02 software path only; device round trip needs AT-03"
RANK = ["pass", "fail", "incomplete", "insufficient"]


def sample_sd(values: list[float]) -> float:
    m = stats.mean(values)
    return math.sqrt(math.fsum((v - m) ** 2 for v in values) / (len(values) - 1))


def rtl_session(ref: list[float], cap: list[float], rate: int = audio.RATE) -> dict:
    """One session: median click delay (P-1) and the number of planned stimuli."""
    res = audio.latency(ref, cap, rate)
    res["stimuli"] = len(audio.onsets(ref, rate))
    return res


def rtl_report(sessions: list[dict], level: str = "F") -> dict:
    """SD of the per-session RTL over sessions and its verdict (P-2, P-5)."""
    good = [s["latency_ms"] for s in sessions if s.get("ok")]
    failed = [i for i, s in enumerate(sessions) if not s.get("ok")]
    res = {
        "kpi": "KPI-01.RTL",
        "level": level,
        "path": PATH_NOTE,
        "sessions": len(sessions),
        "latency_ms": good,
        "failed_sessions": failed,
        "mean_ms": round(stats.mean(good), 6) if good else None,
        "sd_ms": round(sample_sd(good), 6) if len(good) > 1 else None,
        "limit_sd_ms": RTL_SD_MS if level == "F" else None,
    }
    short = len(sessions) < MIN_SESSIONS or any(s.get("stimuli", 0) < MIN_STIMULI for s in sessions)
    if short:
        res["verdict"] = "insufficient"
    elif failed:
        res["verdict"] = "incomplete"
    elif level == "Q":
        res["verdict"] = "reported"
    else:
        res["verdict"] = "pass" if res["sd_ms"] <= RTL_SD_MS else "fail"
    return res


def match(onsets: list[float], presented: list[float], window_s: float = WINDOW_S) -> list:
    """Per onset the first unused presentation time in [onset, onset + window_s] or None (P-3)."""
    pres, used = sorted(presented), set()
    out: list[float | None] = []
    for t in onsets:
        j = next((j for j, p in enumerate(pres) if j not in used and t <= p <= t + window_s), None)
        if j is not None:
            used.add(j)
        out.append(None if j is None else pres[j])
    return out


def fb_report(
    sessions: list[tuple[list[float], list[float]]], level: str = "F", frame_hz: float = 60.0
) -> dict:
    """Feedback latency over sessions of (tone onsets, presentation timestamps) in s (P-3..P-6)."""
    lat: list[float] = []
    missing: list[dict] = []
    for si, (onsets, presented) in enumerate(sessions):
        for k, (t, p) in enumerate(zip(onsets, match(onsets, presented), strict=True)):
            if p is None:
                missing.append({"session": si, "stimulus": k, "onset_s": t})
            else:
                lat.append((p - t) * 1000)
    res = {
        "kpi": "KPI-01.FB",
        "level": level,
        "sessions": len(sessions),
        "stimuli": sum(len(o) for o, _ in sessions),
        "matched": len(lat),
        "missing": missing,
        "median_ms": round(stats.median(lat), 6) if lat else None,
        "p95_ms": round(stats.nearest_rank(lat, 95), 6) if lat else None,
        "limit_p95_ms": FB_P95_MS[level],
        "presentation_uncertainty_ms": round(1000 / frame_hz, 1),
    }
    short = len(sessions) < MIN_SESSIONS or any(len(o) < MIN_STIMULI for o, _ in sessions)
    if short:
        res["verdict"] = "insufficient"
    elif missing or not lat:
        res["verdict"] = "incomplete"
    else:
        res["verdict"] = "pass" if res["p95_ms"] <= FB_P95_MS[level] else "fail"
    return res


def kpi01(rtl: dict, fb: dict) -> dict:
    """Both parts and the worst verdict of the judged ones (`reported` is not judged)."""
    judged = [r["verdict"] for r in (rtl, fb) if r["verdict"] in RANK]
    return {
        "kpi": "KPI-01",
        "rtl": rtl,
        "fb": fb,
        "verdict": max(judged, key=RANK.index),
    }


def run(manifest: Path, level: str = "F", frame_hz: float = 60.0) -> dict:
    spec = json.loads(manifest.read_text())["sessions"]
    rtl = []
    for s in spec:
        (ref,), (cap,) = (audio.read_wav(manifest.parent / s[k])[0][:1] for k in ("ref", "cap"))
        rtl.append(rtl_session(ref, cap))
    fb = [(s["tone_onsets_s"], s["presented_s"]) for s in spec]
    return kpi01(rtl_report(rtl, level), fb_report(fb, level, frame_hz))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.latency", description=__doc__.split("\n")[0])
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--level", choices=["F", "Q"], default="F")
    ap.add_argument("--frame-hz", type=float, default=60.0)
    a = ap.parse_args(argv)
    report = run(a.manifest, a.level, a.frame_hz)
    print(json.dumps(report, indent=2))
    return 0 if report["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
