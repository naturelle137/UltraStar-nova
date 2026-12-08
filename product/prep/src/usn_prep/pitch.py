# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""MS2 candidate: one-octave correction against a phrase's duration-weighted register."""


def correct_register(notes: list[dict]) -> list[dict]:
    out = [dict(n) for n in notes]
    first = 0
    while first < len(out):
        last = first + 1
        while last < len(out) and out[last]["onset_s"] - out[last - 1]["offset_s"] < 0.6:
            last += 1
        phrase = out[first:last]
        total = sum(n["offset_s"] - n["onset_s"] for n in phrase)
        elapsed = 0.0
        for n in sorted(phrase, key=lambda n: n["pitch"]):
            elapsed += n["offset_s"] - n["onset_s"]
            if elapsed >= total / 2:
                anchor = n["pitch"]
                break
        for n in phrase:
            delta = n["pitch"] - anchor
            if abs(delta) >= 9:
                shift = -12 if delta > 0 else 12
                if abs(delta + shift) < abs(delta):
                    n["pitch"] += shift
                    if "pitch_midi" in n:
                        n["pitch_midi"] += shift
        first = last
    return out
