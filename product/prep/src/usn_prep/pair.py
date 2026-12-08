# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Stage `pair`: transcribed notes + lyric lines -> sung notes with one text each, on a beat grid.

Rules (ADR-0032; thin chain, no quality claim):
- P-1 Notes are snapped to the grid (BEAT_S); a note never starts before the previous one ends
  and lasts at least one beat.
- P-2 Syllables go to notes by `usn.align` (monotone DP), per LRC line window when the lyrics
  carry line times, else over the whole song.
- P-3 No syllable is lost: an unplaced syllable joins the syllable group of its neighbour in the
  same line (previous first), else of the nearest placed syllable.
- P-4 A note with k > 1 syllables is split into k parts of whole beats when it is k beats long,
  else their texts are joined on that note.
- P-5 A note without a syllable continues the previous one (`~`).
- P-6 Without lyrics every note sings `la ` (lyrics-free).
- P-7 Lines follow the lyric lines; without lyrics a line ends at a gap of LINE_GAP_S or after
  LINE_MAX_S.
"""

from usn import align

BEAT_S = 0.05  # 300 BPM in UltraStar quarter-beat units
LINE_GAP_S = 0.6
LINE_MAX_S = 8.0
PLACEHOLDER = "la "
CONTINUATION = "~"


def snap(notes: list[dict]) -> list[dict]:
    """P-1: notes {onset_s, offset_s, pitch} -> {beat, len, pitch, onset_s, offset_s}, ordered."""
    out, end = [], None
    for n in sorted(notes, key=lambda n: (n["onset_s"], n["offset_s"])):
        b = round(n["onset_s"] / BEAT_S)
        e = round(n["offset_s"] / BEAT_S)
        if end is not None and b < end:
            b = end
        e = max(e, b + 1)
        out.append({"beat": b, "len": e - b, "pitch": int(n["pitch"]),
                    "onset_s": b * BEAT_S, "offset_s": e * BEAT_S})  # fmt: skip
        end = e
    return out


def _assign(lines: list[list[str]], notes: list[dict], starts: list[float | None]):
    """P-2: per syllable (line, text, note index or None), in lyric order."""
    flat = []
    if starts and all(s is not None for s in starts):
        bounds = list(starts[1:]) + [float("inf")]
        for li, (line, t0, t1) in enumerate(zip(lines, starts, bounds, strict=True)):
            idx = [j for j, n in enumerate(notes) if t0 - BEAT_S <= n["onset_s"] < t1 - BEAT_S]
            res = align.align([line], [notes[j] for j in idx])
            for s in res["syllables"]:
                note = idx[s["note"]] if s["note"] is not None else None
                flat.append((li, s["text"], note))
        return flat
    res = align.align(lines, notes)
    return [(s["line"], s["text"], s["note"]) for s in res["syllables"]]


def _groups(flat):
    """P-3: note index -> [(line, text)], every syllable kept."""
    placed = [k for k, (_, _, j) in enumerate(flat) if j is not None]
    groups: dict[int, list[tuple[int, str]]] = {}
    if not placed:
        return groups, [t for _, t, _ in flat]
    for k, (li, text, j) in enumerate(flat):
        if j is None:
            same = [p for p in placed if flat[p][0] == li]
            prev = [p for p in same if p < k]
            nxt = [p for p in same if p > k]
            if prev:
                host = prev[-1]
            elif nxt:
                host = nxt[0]
            else:
                host = min(placed, key=lambda p: (abs(p - k), p))
            j = flat[host][2]
        groups.setdefault(j, []).append((li, text))
    return groups, []


def pair(notes: list[dict], lines: list[list[str]], starts: list[float | None] | None = None):
    """-> (sung lines [[{beat, len, pitch, text}]], facts); `text_kept` checks P-3."""
    grid = snap(notes)
    facts = {"notes_in": len(grid), "syllables_in": sum(len(x) for x in lines)}
    if not grid:
        return [], {**facts, "syllables_out": 0, "reason": "no_notes"}
    sung: list[dict] = []
    if not lines:
        for n in grid:
            sung.append({**n, "text": PLACEHOLDER, "line": None})
    else:
        flat = _assign(lines, grid, starts or [])
        groups, orphan = _groups(flat)
        if orphan:  # no syllable could be placed at all: put the text on the first notes
            groups = {i: [(0, t)] for i, t in enumerate(orphan[: len(grid)])}
            if len(orphan) > len(grid):
                groups[len(grid) - 1] += [(0, t) for t in orphan[len(grid) :]]
        line = 0
        for j, n in enumerate(grid):
            g = groups.get(j)
            if not g:
                sung.append({**n, "text": CONTINUATION, "line": line})
                continue
            line = g[0][0]
            if len(g) > 1 and n["len"] >= len(g):
                step = n["len"] // len(g)
                for i, (li, text) in enumerate(g):
                    b = n["beat"] + i * step
                    ln = step if i < len(g) - 1 else n["len"] - step * (len(g) - 1)
                    sung.append(
                        {"beat": b, "len": ln, "pitch": n["pitch"], "text": text, "line": li}
                    )
            else:
                sung.append({**n, "text": "".join(t for _, t in g), "line": line})
    out: list[list[dict]] = []
    prev = None
    for n in sung:
        if prev is None:
            new = True
        elif n["line"] is None:
            gap = (n["beat"] - prev["beat"] - prev["len"]) * BEAT_S
            new = gap >= LINE_GAP_S or (n["beat"] - out[-1][0]["beat"]) * BEAT_S >= LINE_MAX_S
        else:
            new = n["line"] != prev["line"] and n["text"] != CONTINUATION
        if new:
            out.append([])
        out[-1].append({k: n[k] for k in ("beat", "len", "pitch", "text")})
        prev = n
    sung_text = "".join(n["text"] for line in out for n in line if n["text"] != CONTINUATION)
    facts["text_kept"] = not lines or sung_text == "".join(t for line in lines for t in line)
    return out, facts
