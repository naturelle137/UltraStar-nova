# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Exercise RDY-27..39 on the real preparation queue: ``python -m usn.faultreal``.

Print one JSON verdict per row. Generated synthetic audio and cache are temporary and stay
under USN_WORK_DIR. No corpus, performance measurement, maturity credit or stack choice.
Prototype assumptions: theta 0.1 and centre separation for the synthetic song; all crash
fallbacks are applicable; no stored instrumental is available for the corrupt-cache case.
The real runner has no timeout and always enables its validated lyrics-free mode. These
scenarios are reported not_reachable rather than simulated by changing the orchestrator.
"""

import contextlib
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from usn import audio, fixtures, prepverdict
from usn import readiness as rdy
from usn.paths import PathError, fail_json, resolve

BASE = ["CLASSIC", "RETRY"]
EXPECTED = {
    27: ("failed", "DECODE", BASE),
    28: (
        "fallback-offered",
        "STAGE_CRASH",
        BASE + ["SUPPLY_INSTRUMENTAL", "REDUCED_MIX", "STORED_INSTRUMENTAL"],
    ),
    29: ("failed", "TIMEOUT", BASE + ["PRECOMPUTE"]),
    30: ("failed", "WORKER_OOM", BASE + ["PRECOMPUTE"]),
    31: ("fallback-offered", "MISSING_LYRICS", BASE + ["SUPPLY_LYRICS", "LYRICS_FREE"]),
    32: ("fallback-offered", "LOW_CONFIDENCE", BASE + ["CONTOUR", "EDIT_REIMPORT"]),
    33: ("not-prepared", "CANCELLED", BASE),
    34: ("playable", None, []),
    35: ("fallback-offered", "CACHE_CORRUPT", BASE),
    36: ("failed", "INCOMPLETE", BASE),
    37: ("not-prepared", "INVALIDATED", BASE),
    38: ("playable-reduced", "MISSING_LYRICS", BASE + ["SUPPLY_LYRICS"]),
    39: ("classic-invalid", "INVALID_CLASSIC", ["CLASSIC"]),
}


def fixture(path):
    """Produce a short synthetic stereo song with separated centre tones and beat pulses."""
    n = fixtures.Note
    song = fixtures.Song(
        120.0,
        400,
        [
            [
                [
                    n(0, 6, 0, "normal", "ba"),
                    n(7, 6, 4, "normal", "ko "),
                    n(14, 6, 7, "normal", "lu "),
                    n(21, 8, 2, "normal", "mi "),
                ],
                [
                    n(40, 6, 5, "normal", "ne"),
                    n(47, 6, 9, "normal", "ra "),
                    n(54, 8, 4, "normal", "so "),
                ],
            ]
        ],
    )
    voice, _ = fixtures.render_tone(song, tail_s=0.5)
    rate = fixtures.SAMPLE_RATE
    pulse = [0.0] * len(voice)
    for k in range(int((len(voice) / rate - 0.4) / 0.5)):
        start = round((0.4 + k * 0.5) * rate)
        for i in range(240):
            if start + i < len(pulse):
                pulse[start + i] = 0.5 * (1 - i / 240) * (1 if i % 8 < 4 else -1)
    audio.write_wav(
        path,
        [
            [v + p for v, p in zip(voice, pulse, strict=True)],
            [v - p for v, p in zip(voice, pulse, strict=True)],
        ],
        rate,
    )
    return b"bako lu mi\nnera so\n"


def judge(row, actual, *, checks=True, cause=None):
    expected = EXPECTED[row]
    status = (
        "not_reachable" if cause else ("pass" if actual == expected and checks else "deviation")
    )
    return {
        "id": f"RDY-{row}",
        "status": status,
        "expected": dict(zip(("state", "reason", "offers"), expected, strict=True)),
        "actual": dict(zip(("state", "reason", "offers"), actual, strict=True)) if actual else None,
        "checks": checks,
        "cause": cause,
    }


class Kill(BaseException):
    pass


def run(work):
    """Run each scenario in an isolated store, sharing one synthetic fixture and stage cache."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    previous = os.environ.get("USN_WORK_DIR")
    results = []
    try:
        with tempfile.TemporaryDirectory(dir=work, prefix="faultreal-") as temp:
            root = Path(temp)
            os.environ["USN_WORK_DIR"] = str(root)
            wav = root / "song.wav"
            lyrics = fixture(wav)
            bad = root / "bad.wav"
            bad.write_bytes(b"invalid")
            for row in EXPECTED:
                if row in (29, 31):
                    results.append(
                        judge(
                            row,
                            None,
                            cause={
                                29: "real runner has no stage timeout",
                                31: "real runner always enables lyrics-free mode",
                            }[row],
                        )
                    )
                    continue
                count = Counter()
                try:
                    p = prepverdict.Prep(
                        root / f"{row}.json", variant="centre", theta=1.0 if row == 32 else 0.1
                    )
                    if row == 39:
                        p.queue.orch.discover_classic("song", False)
                    else:
                        p.submit(
                            "song", bad if row == 27 else wav, None if row == 38 else lyrics, "de"
                        )
                        original = p.runner._stage

                        def stage(st, inputs, row=row, original=original, count=count):
                            if row in (28, 30) and st.id == "vocalcut":

                                def fail(_inputs):
                                    raise (
                                        RuntimeError("injected crash")
                                        if row == 28
                                        else MemoryError("injected OOM")
                                    )

                                st.run = fail
                                for cache in (root / "stage-cache").glob("*.json"):
                                    cache.unlink()
                            if row == 35 and st.id == "vocalcut":
                                for cache in (root / "stage-cache").glob("*.json"):
                                    cache.write_bytes(b"corrupt")
                            if row == 36 and st.id == "vocalcut":
                                result = original(st, inputs)
                                result.artefacts["accompaniment.wav"] = b"corrupt"
                                return result
                            before = st.ran
                            st.ran = False
                            result = original(st, inputs)
                            count[st.id] += bool(st.ran)
                            st.ran = st.ran or before
                            return result

                        p.runner._stage = stage
                        if row in (33, 37):
                            o = p.queue.orch
                            ticket = o.claim("song")
                            if row == 33:
                                p.submit("queued", wav, lyrics, "de")
                                o.cancel("queued")
                                queued_ok = o.view("queued").state == rdy.NOT_PREPARED
                                o.cancel("song")
                            else:
                                o.set_pipeline("changed")
                            accepted = o.run(ticket)
                            checks = not accepted and (row != 33 or queued_ok)
                        elif row == 34:
                            checks = True
                            for _ in range(2):
                                commits = [0]

                                def kill(when, p=p, commits=commits):
                                    if when == "after" and p.queue.state("song") == rdy.PREPARING:
                                        commits[0] += 1
                                        if commits[0] == 3:
                                            raise Kill()

                                original_restart = p.runner._stage

                                def restart_stage(
                                    st, inputs, original_restart=original_restart, count=count
                                ):
                                    st.ran = False
                                    result = original_restart(st, inputs)
                                    count[st.id] += bool(st.ran)
                                    return result

                                if _:
                                    p.runner._stage = restart_stage
                                p.queue.orch.hook = kill
                                with contextlib.suppress(Kill):
                                    p.drain()
                                checks = checks and commits[0] == 3
                                p = prepverdict.Prep(
                                    root / f"{row}.json", variant="centre", theta=0.1
                                )
                                checks = checks and p.queue.view("song").offers == tuple(BASE)
                            checks = (
                                checks
                                and sum(
                                    h["reason"] == "INTERRUPTED"
                                    for h in p.queue.orch.history("song")
                                )
                                == 2
                            )
                            final_stage = p.runner._stage

                            def track_final(st, inputs, final_stage=final_stage, count=count):
                                st.ran = False
                                result = final_stage(st, inputs)
                                count[st.id] += bool(st.ran)
                                return result

                            p.runner._stage = track_final
                            p.drain()
                        else:
                            checks = True
                            p.drain()
                            if row == 36:
                                short = prepverdict.Prep(
                                    root / "short.json", variant="centre", theta=0.1
                                )
                                short.submit("short", wav, lyrics, "de")
                                read = audio.read_wav

                                def truncate(path, read=read):
                                    channels, rate = read(path)
                                    if path.name == "accompaniment.wav":
                                        channels = [
                                            channel[: len(channel) // 2] for channel in channels
                                        ]
                                    return channels, rate

                                with patch.object(audio, "read_wav", truncate):
                                    short.drain()
                                view = short.queue.view("short")
                                checks = (view.state, view.reason, list(view.offers)) == EXPECTED[
                                    36
                                ]
                    v = p.queue.view("song")
                    checks = (checks if row != 39 else True) and all(n <= 1 for n in count.values())
                    checks = checks and (row in (34, 38) or not v.playable)
                    results.append(judge(row, (v.state, v.reason, list(v.offers)), checks=checks))
                except Exception as e:  # an unexpected crash is a red result, never a skipped row
                    results.append(
                        {**judge(row, None, checks=False), "error": f"{type(e).__name__}: {e}"}
                    )
    finally:
        if previous is None:
            os.environ.pop("USN_WORK_DIR", None)
        else:
            os.environ["USN_WORK_DIR"] = previous
    return results


def main():
    try:
        rows = run(resolve("USN_WORK_DIR"))
    except PathError as e:
        return fail_json(e)
    for row in rows:
        print(json.dumps(row, sort_keys=True))
    return int(any(row["status"] != "pass" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
