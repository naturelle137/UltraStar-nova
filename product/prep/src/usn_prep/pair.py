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
- P-7 Lines follow the lyric lines; without line breaks in the text (no lyrics, recognised words)
  a line ends at a gap of LINE_GAP_S (or where a recognised segment ends) and a line longer than
  LINE_MAX_S or LINE_MAX_NOTES is split at its widest pause near the middle.

Recognised words (`pair_words`) carry times, so they are placed by time instead of P-2:
- W-1 A note belongs to the word it overlaps most, else to the nearest within WORD_REACH_S; a
  note far from every word continues (`~`) or, after a pause, sings `la `.
- W-2 The syllables of a word take its notes in order, further notes continue it; with fewer
  notes than syllables the longest are halved, else texts are joined.
- W-3 A word without a note joins the nearest note within WORD_REACH_S, else it is dropped: no
  one sang there.
"""

from usn import align, syllabify

BEAT_S = 0.05  # 300 BPM in UltraStar quarter-beat units
LINE_GAP_S = 0.6
LINE_MAX_S = 5.0
LINE_MAX_NOTES = 12
WORD_REACH_S = 0.5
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
    if lines:
        out: list[list[dict]] = []
        for prev, n in zip([None, *sung], sung, strict=False):
            if prev is None or (n["line"] != prev["line"] and n["text"] != CONTINUATION):
                out.append([])
            out[-1].append(n)
    else:
        out = _phrases(sung)
    sung_text = "".join(n["text"] for line in out for n in line if n["text"] != CONTINUATION)
    facts["text_kept"] = not lines or sung_text == "".join(t for line in lines for t in line)
    return _strip(out), facts


def _strip(lines: list[list[dict]]) -> list[list[dict]]:
    return [[{k: n[k] for k in ("beat", "len", "pitch", "text")} for n in line] for line in lines]


def _gap(a: dict, b: dict) -> float:
    return (b["beat"] - a["beat"] - a["len"]) * BEAT_S


def _split_long(line: list[dict]) -> list[list[dict]]:
    long = (line[-1]["beat"] + line[-1]["len"] - line[0]["beat"]) * BEAT_S > LINE_MAX_S
    if len(line) < 4 or not (long or len(line) > LINE_MAX_NOTES):
        return [line]
    n = len(line)
    # rather not before a continuation: it belongs to the syllable on its left
    cuts = [i for i in range(2, n - 1) if line[i]["text"] != CONTINUATION] or range(2, n - 1)
    if not cuts:
        return [line]
    # widest pause, preferring the middle of the line
    i = max(cuts, key=lambda i: (_gap(line[i - 1], line[i]) + 0.5) * min(i, n - i))
    if line[i]["text"] == CONTINUATION:  # a long run without a syllable: a new line needs one
        line[i] = {**line[i], "text": PLACEHOLDER}
    return _split_long(line[:i]) + _split_long(line[i:])


def _phrases(sung: list[dict]) -> list[list[dict]]:
    """P-7 for text without line breaks. `segment` (optional) marks a recognised phrase."""
    out: list[list[dict]] = []
    for prev, n in zip([None, *sung], sung, strict=False):
        if (
            prev is None
            or _gap(prev, n) >= LINE_GAP_S
            or (n.get("segment") != prev.get("segment") and n["text"] != CONTINUATION)
        ):
            out.append([])
        out[-1].append(n)
    return [part for line in out for part in _split_long(line)]


def _near(note: dict, word: tuple) -> tuple[float, float]:
    """(overlap, distance) in seconds."""
    a, b = note["onset_s"], note["offset_s"]
    return max(0.0, min(b, word[1]) - max(a, word[0])), max(0.0, word[0] - b, a - word[1])


def _word_syllables(text: str, language: str) -> list[str]:
    text = text.strip(' .,;:!?"\u2026\u266a-')
    if not any(c.isalnum() for c in text):
        return []
    syl = syllabify.syllabify_word(text, language)
    return syl[:-1] + [syl[-1] + " "]


def pair_words(notes: list[dict], words: list[tuple], language: str):
    """Recognised words [(start_s, end_s, word, segment)] -> (sung lines, facts)."""
    grid = snap(notes)
    words = [(a, b, s, seg) for a, b, w, seg in words if (s := _word_syllables(w, language))]
    facts = {"notes_in": len(grid), "words_in": len(words), "words_dropped": 0}
    if not grid:
        return [], {**facts, "reason": "no_notes"}
    owned: dict[int, list[int]] = {}  # word -> its notes
    for j, n in enumerate(grid):
        best = None
        for i, w in enumerate(words):
            overlap, dist = _near(n, w)
            if dist <= WORD_REACH_S and (best is None or (overlap, -dist) > best[0]):
                best = ((overlap, -dist), i)
        if best:
            owned.setdefault(best[1], []).append(j)
    texts: dict[int, list[tuple[str, int]]] = {}  # note -> [(syllable, segment)]
    last = 0  # last note with text: words keep their order
    for i, (_, _, syl, seg) in enumerate(words):
        mine = owned.get(i)
        if not mine:
            until = min((js[0] for k, js in owned.items() if k > i), default=len(grid) - 1)
            span = range(last, max(last, until) + 1)
            dist, j = min((_near(grid[j], words[i])[1], j) for j in span)
            if dist <= WORD_REACH_S:
                texts.setdefault(j, []).extend((t, seg) for t in syl)
                last = j
            else:
                facts["words_dropped"] += 1
            continue
        for k, t in enumerate(syl):
            last = max(last, mine[min(k, len(mine) - 1)])
            texts.setdefault(last, []).append((t, seg))
    sung: list[dict] = []
    for j, n in enumerate(grid):
        g = texts.get(j)
        if not g:
            new_phrase = not sung or _gap(sung[-1], n) >= LINE_GAP_S
            text = PLACEHOLDER if new_phrase else CONTINUATION
            segment = None if new_phrase else sung[-1]["segment"]
            sung.append({**n, "text": text, "segment": segment})
            continue
        k = min(len(g), n["len"])
        step = n["len"] // k
        for i in range(k):
            text, seg = g[i]
            if i == k - 1:
                text = "".join(t for t, _ in g[i:])
            sung.append(
                {
                    "beat": n["beat"] + i * step,
                    "len": step if i < k - 1 else n["len"] - step * (k - 1),
                    "pitch": n["pitch"],
                    "text": text,
                    "segment": seg,
                }
            )
    out = _strip(_phrases(sung))
    for line in out:  # the word ends where its last note ends: `lit` `tle` `~ `, not `tle ` `~`
        for prev, n in zip(line, line[1:], strict=False):
            if n["text"] == CONTINUATION and prev["text"].endswith(" "):
                prev["text"], n["text"] = prev["text"][:-1], CONTINUATION + " "
    return out, facts
