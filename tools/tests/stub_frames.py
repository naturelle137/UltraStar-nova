# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Deterministic stub of the usn.frames command contract; no pitch method.

usage: stub_frames.py [--mode ok|jitter|drop|reorder|crash|hang|random|garbage] input.wav
Voicing = frame RMS above a fixed threshold; f0 = fixed placeholder 220 Hz.
"""

import json
import random
import struct
import sys
import time
import wave

RATE_HZ = 50
DELAY_S = 0.02


def main() -> int:
    args = sys.argv[1:]
    mode = "ok"
    if args[0] == "--mode":
        mode, args = args[1], args[2:]
    if mode == "crash":
        return 3
    if mode == "hang":
        time.sleep(600)
    if mode == "garbage":
        print("nope")
        return 0
    with wave.open(args[0], "rb") as w:
        n, sr = w.getnframes(), w.getframerate()
        pcm = struct.unpack(f"<{n * w.getnchannels()}h", w.readframes(n))[:: w.getnchannels()]
    hop = sr // RATE_HZ
    frames = []
    for i in range(n // hop):
        seg = pcm[i * hop : (i + 1) * hop]
        voiced = (sum(s * s for s in seg) / hop) ** 0.5 > 300
        frames.append(
            {
                "t_s": round((i + 1) / RATE_HZ - DELAY_S, 6),
                "voiced": voiced,
                "f0_hz": 220.0 if voiced else None,
                "confidence": 0.9 if voiced else 0.0,
                "onset": voiced and (i == 0 or frames[-1]["voiced"] is False),
            }
        )
    if mode == "jitter":
        for f in frames[1::2]:
            f["t_s"] = round(f["t_s"] + 0.004, 6)
    elif mode == "drop":
        del frames[len(frames) // 2]
    elif mode == "reorder":
        frames[3], frames[4] = frames[4], frames[3]
    elif mode == "random":
        frames[0]["confidence"] = random.random()
    print(
        json.dumps(
            {
                "schema": "usn.pitch-frames/0",
                "frame_rate_hz": RATE_HZ,
                "algorithmic_delay_s": DELAY_S,
                "frames": frames,
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
