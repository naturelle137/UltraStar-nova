# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Stage `pitch`, second half: make the transcribed notes singable (#585).

- C-1 A very short note that touches a longer one is a glide into or out of it: its time goes to
  that neighbour (the one nearer in pitch).
- C-2 The pitch tracker slips by octaves. Every note may move by whole octaves; the song-wide
  choice (dynamic programming) is the cheapest in: a step between near neighbours beyond a fifth,
  moving a note at all, and a note more than an octave from the song's middle.
- C-3 The song keeps to RANGE semitones: the window that holds the most singing; a note outside
  moves into it by octaves.
Scoring ignores the octave (ADR-0034); the player still reads the notes and tries to follow them.
Constants: chosen on 24 DS-DEV songs, wp-m2-34-pitch-clean report.
"""

import statistics

GLIDE_S = 0.12
TOUCH_S = 0.06
FREE_STEP = 7  # semitones between neighbours that cost nothing
STEP_COST = 2.0  # per semitone beyond FREE_STEP, fading out over STEP_FADE_S of pause
STEP_FADE_S = 2.0
MOVE_COST = 4.0  # per octave a note is moved, for a note of MOVE_FULL_S or longer
MOVE_FULL_S = 0.3
OUTSIDE_COST = 1.5  # per semitone further than an octave from the median pitch
SHIFTS = (-24, -12, 0, 12, 24)
RANGE = 24


def merge_glides(notes: list[dict]) -> list[dict]:
    """C-1 on notes {onset_s, offset_s, pitch} ordered by onset."""
    out = [dict(n) for n in sorted(notes, key=lambda n: n["onset_s"])]
    length = lambda n: n["offset_s"] - n["onset_s"]  # noqa: E731
    i = 0
    while i < len(out):
        n = out[i]
        hosts = []
        if length(n) < GLIDE_S:
            for j in (i - 1, i + 1):
                if 0 <= j < len(out) and length(out[j]) > length(n):
                    gap = max(out[j]["onset_s"], n["onset_s"]) - min(
                        out[j]["offset_s"], n["offset_s"]
                    )
                    if gap <= TOUCH_S:
                        hosts.append(out[j])
        if not hosts:
            i += 1
            continue
        host = min(hosts, key=lambda h: (abs(h["pitch"] - n["pitch"]), -length(h)))
        host["onset_s"] = min(host["onset_s"], n["onset_s"])
        host["offset_s"] = max(host["offset_s"], n["offset_s"])
        del out[i]
    return out


def _choose_octaves(notes: list[dict]) -> list[dict]:
    """C-2 on notes ordered by onset."""
    if not notes:
        return []
    middle = statistics.median(n["pitch"] for n in notes)

    def own(n: dict, k: int) -> float:
        held = min(1.0, (n["offset_s"] - n["onset_s"]) / MOVE_FULL_S)
        return MOVE_COST * held * abs(k) / 12 + OUTSIDE_COST * max(
            0, abs(n["pitch"] + k - middle) - 12
        )

    cost = {k: own(notes[0], k) for k in SHIFTS}
    back: list[dict[int, int]] = []
    for a, b in zip(notes, notes[1:], strict=False):
        weight = STEP_COST * max(0.0, 1 - max(0.0, b["onset_s"] - a["offset_s"]) / STEP_FADE_S)
        new, choice = {}, {}
        for k in SHIFTS:
            step = b["pitch"] + k - a["pitch"]
            total = {q: cost[q] + weight * max(0, abs(step - q) - FREE_STEP) for q in SHIFTS}
            choice[k] = min(SHIFTS, key=lambda q: (total[q], abs(q)))
            new[k] = total[choice[k]] + own(b, k)
        cost = new
        back.append(choice)
    k = min(SHIFTS, key=lambda q: (cost[q], abs(q)))
    shifts = [k]
    for choice in reversed(back):
        k = choice[k]
        shifts.append(k)
    return [{**n, "pitch": n["pitch"] + k} for n, k in zip(notes, reversed(shifts), strict=True)]


def fold_octaves(notes: list[dict]) -> list[dict]:
    """C-2 then C-3."""
    out = _choose_octaves(notes)
    if out:
        low = max(
            sorted({n["pitch"] for n in out}),
            key=lambda lo: sum(
                n["offset_s"] - n["onset_s"] for n in out if lo <= n["pitch"] <= lo + RANGE
            ),
        )
        for n in out:
            while n["pitch"] < low:
                n["pitch"] += 12
            while n["pitch"] > low + RANGE:
                n["pitch"] -= 12
    return out


def clean(notes: list[dict]) -> list[dict]:
    return fold_octaves(merge_glides(notes))
