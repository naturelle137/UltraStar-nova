# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Online lyrics source of the worker (issue #612): LRCLIB, aligned to our audio, else rejected.

Runs only when the worker is started with `--online-lyrics` (opt-in, off by default; offline
keeps working through speech recognition). The only request is a GET to `lrclib.net` (open API,
no account or key) with artist and title; nothing else leaves the machine. The text is used only
locally for the user's own song.

Text and stamps may belong to another release (radio edit, live, remaster, video with an intro),
so external times are never taken as they are:
- O-1 Candidates: `/get` (artist, title, duration), then `/search`; closest duration first.
- O-2 With recognised words of our vocal stem the text must agree with what is sung: at least
  MIN_SUNG_SHARE of the recognised words and MIN_TEXT_SHARE of the text words match in order
  (`difflib`), else the candidate is rejected and the next source (recognised words) is used.
  When the candidate's duration is within DURATION_TOL_S of ours the same release is likely and
  the recogniser's ad-libs and misses may lower the sung share down to MIN_SUNG_SHARE_SAME_LENGTH
  (live check, DS-DEV "Pompeii": same length, 0.49 sung share, 0.41 text share).
- O-3 Line starts come from our audio: the first matched word of a line gives its start. Synced
  stamps give an offset and tempo (robust line fit, tempo within TEMPO_RANGE); a fit that leaves
  a median residual above FIT_RESIDUAL_S is dropped for interpolation between the anchors.
- O-4 Without recognised words (model missing) nothing can be checked: a candidate is taken only
  when its duration is within DURATION_TOL_S of ours; stamps are used only within STAMP_TOL_S.
"""

import difflib
import json
import re
import statistics
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

import numpy as np

API = "https://lrclib.net/api"
USER_AGENT = "UltraStar-nova lyrics lookup (https://github.com/naturelle137/UltraStar-nova)"
TIMEOUT_S = 8
MIN_SUNG_SHARE = 0.5
MIN_SUNG_SHARE_SAME_LENGTH = 0.4
MIN_TEXT_SHARE = 0.35
DURATION_TOL_S = 3.0
STAMP_TOL_S = 1.5
TEMPO_RANGE = (0.9, 1.1)
FIT_RESIDUAL_S = 1.5
WORD_S = 0.35  # a word before the first matched word of a line
MAX_CANDIDATES = 5

_STAMP = re.compile(r"\[\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?\]")


@dataclass
class Match:
    lines: list[str]
    starts: list[float | None]
    stamp: dict


def _get(url: str, opener, timeout: float = TIMEOUT_S) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with opener(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch(
    artist: str,
    title: str,
    duration: float,
    opener=urllib.request.urlopen,
    timeout: float = TIMEOUT_S,
) -> list[dict]:
    """O-1: LRCLIB records {plainLyrics, syncedLyrics, duration}; raises OSError/ValueError."""
    q = urllib.parse.urlencode({"artist_name": artist, "track_name": title})
    found: list[dict] = []
    try:
        rec = _get(f"{API}/get?{q}&duration={round(duration)}", opener, timeout)
        found.append(rec)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    if not any(r.get("syncedLyrics") for r in found if isinstance(r, dict)):
        found += list(_get(f"{API}/search?{q}", opener, timeout))
    found = [r for r in found if isinstance(r, dict) and not r.get("instrumental")]
    found = [r for r in found if r.get("syncedLyrics") or r.get("plainLyrics")]
    found.sort(
        key=lambda r: (abs((r.get("duration") or 1e9) - duration), not r.get("syncedLyrics"))
    )
    return found[:MAX_CANDIDATES]


def _words(line: str) -> list[str]:
    return [w for w in (re.sub(r"[^\w]", "", x.lower()) for x in line.split()) if w]


def _text(rec: dict) -> tuple[list[str], list[float | None]]:
    from usn_prep import lyrics

    raw = rec.get("syncedLyrics") or rec.get("plainLyrics") or ""
    lines, starts = lyrics.parse_lrc(raw)
    kept = [(t, s) for t, s in zip(lines, starts, strict=True) if _words(t)]
    return [t for t, _ in kept], [s for _, s in kept]


def _anchors(lines: list[str], asr: list[tuple]) -> tuple[dict[int, float], dict]:
    """O-2/O-3: {line: start in our audio} from words matched in order, and the agreement."""
    flat = [(i, w) for i, t in enumerate(lines) for w in _words(t)]
    sung = [(w[0], re.sub(r"[^\w]", "", w[2].lower())) for w in asr]
    sung = [(t, w) for t, w in sung if w]
    sm = difflib.SequenceMatcher(None, [w for _, w in sung], [w for _, w in flat], autojunk=False)
    line_start: dict[int, int] = {}
    for k, (li, _) in enumerate(flat):
        line_start.setdefault(li, k)
    first: dict[int, tuple[float, int]] = {}
    matched = 0
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            matched += 1
            line = flat[blk.b + k][0]
            nth = blk.b + k - line_start[line]
            if line not in first:
                first[line] = (sung[blk.a + k][0], nth)
    facts = {
        "sung_share": round(matched / max(1, len(sung)), 3),
        "text_share": round(matched / max(1, len(flat)), 3),
        "anchors": len(first),
    }
    return {li: t - nth * WORD_S for li, (t, nth) in first.items()}, facts


def _fit(
    stamps: list[float | None], anchors: dict[int, float]
) -> tuple[float, float, float] | None:
    """Robust (tempo, offset, residual) of our time against the stamp time, else None."""
    pts = [(stamps[i], t) for i, t in anchors.items() if stamps[i] is not None]
    if len(pts) < 2:
        return None
    far = [(t2 - t1) / (s2 - s1) for i, (s1, t1) in enumerate(pts) for s2, t2 in pts[i + 1 :]
           if s2 - s1 >= 20]  # fmt: skip
    a = statistics.median(far or [1.0])
    a = min(max(a, TEMPO_RANGE[0]), TEMPO_RANGE[1])
    b = statistics.median(t - a * s for s, t in pts)
    return a, b, statistics.median(abs(t - a * s - b) for s, t in pts)


def _starts(lines, stamps, anchors) -> tuple[list[float], str]:
    n = len(lines)
    fit = _fit(stamps, anchors)
    if fit and fit[2] <= FIT_RESIDUAL_S and all(s is not None for s in stamps):
        a, b, _ = fit
        out, how = [a * s + b for s in stamps], f"stamps tempo {a:.4f} offset {b:.2f} s"
    else:
        xs = sorted(anchors)
        out = [float(v) for v in np.interp(range(n), xs, [anchors[x] for x in xs])]
        how = "anchors"
    # lines before the first anchor are spread backwards one word per second word of the line
    for i in range(min(anchors)):
        out[i] = min(out[i], out[min(anchors)] - (min(anchors) - i) * WORD_S)
    for i in range(1, n):
        out[i] = max(out[i], out[i - 1] + 1e-3)
    return out, how


def align(
    rec: dict, duration: float, asr: list[tuple], source: str = "lrclib"
) -> tuple[Match | None, dict]:
    """O-2..O-4 for one record of `source` -> (match or None, facts)."""
    lines, stamps = _text(rec)
    facts = {"source": source, "lines": len(lines), "duration_s": rec.get("duration")}
    if not lines:
        return None, {**facts, "rejected": "empty"}
    if asr:
        anchors, agree = _anchors(lines, asr)
        facts |= agree
        same = abs((rec.get("duration") or 1e9) - duration) <= DURATION_TOL_S
        floor = MIN_SUNG_SHARE_SAME_LENGTH if same else MIN_SUNG_SHARE
        if agree["sung_share"] < floor or agree["text_share"] < MIN_TEXT_SHARE:
            return None, {**facts, "rejected": "text_differs"}
        starts, how = _starts(lines, stamps, anchors)
        return Match(lines, list(starts), {**facts, "aligned": how, "verified": True}), facts
    off = abs((rec.get("duration") or 1e9) - duration)
    if off > DURATION_TOL_S:
        return None, {**facts, "rejected": "duration"}
    synced = all(s is not None for s in stamps) and off <= STAMP_TOL_S
    stamp = {**facts, "aligned": "stamps" if synced else "none", "verified": False}
    return Match(lines, stamps if synced else [None] * len(lines), stamp), facts


def find(artist: str | None, title: str, duration: float, asr: list[tuple], fetcher=None):
    """The first candidate that fits our audio -> (Match | None, stamp for prep.json)."""
    if not artist:
        return None, {"fallback": "no_artist"}
    try:
        records = (fetcher or fetch)(artist, title, duration)
    except (OSError, ValueError) as e:  # URLError, timeout, HTTP error, bad JSON
        return None, {"fallback": "unreachable", "detail": type(e).__name__}
    if not records:
        return None, {"fallback": "not_found"}
    rejected, shares = [], []
    for rec in records:
        match, facts = align(rec, duration, asr)
        if match:
            return match, match.stamp
        rejected.append(facts.get("rejected"))
        shares.append(
            {k: facts[k] for k in ("duration_s", "sung_share", "text_share") if k in facts}
        )
    return None, {"fallback": "rejected", "reasons": rejected, "candidates": shares}


_BRACKETS = re.compile(r"\s*[(\[][^()\[\]]*[)\]]\s*$")
_FEAT = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s.*$", re.IGNORECASE)


def clean_identity(artist: str, title: str) -> tuple[str, str]:
    """Names as LRCLIB lists them: typographic quotes plain, no trailing "(Album Version)" /
    "[Remastered]" groups on the title, no "feat. X" on title or artist."""

    def plain(x: str) -> str:
        for fancy, ascii_ in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"')):
            x = x.replace(fancy, ascii_)
        return " ".join(x.split())

    title = plain(title)
    while (t := _BRACKETS.sub("", title)) and t != title:
        title = t
    return _FEAT.sub("", plain(artist)), _FEAT.sub("", title)


SYNCED_TIMEOUT_S = 4.0  # whole budget of the light lookup while the player confirms (#829)


def lookup_synced(
    artist: str | None, title: str, duration: float, timeout: float = SYNCED_TIMEOUT_S, fetcher=None
):
    """Light lookup for an unprepared song (#829): LRCLIB `syncedLyrics` as line starts.

    Nothing of our audio is available to check the text against (no separation, no recognition), so
    O-4 applies: a candidate is taken only when its duration is within DURATION_TOL_S of ours.
    Returns (lines [{start_ms, text}], stamp); lines is empty when nothing fits or the host is
    unreachable; the song then starts without text."""
    if not artist or not title:
        return [], {"fallback": "no_artist"}
    artist, title = clean_identity(artist, title)
    try:
        # two requests at most (`/get`, `/search`): each gets half the budget
        get = fetcher or (lambda a, t, d: fetch(a, t, d, timeout=timeout / 2))
        records = get(artist, title, duration)
    except (OSError, ValueError) as e:
        return [], {"fallback": "unreachable", "detail": type(e).__name__}
    for rec in records:
        if not rec.get("syncedLyrics"):
            continue
        if abs((rec.get("duration") or 1e9) - duration) > DURATION_TOL_S:
            continue
        lines, starts = _text({"syncedLyrics": rec["syncedLyrics"]})
        stamped = zip(lines, starts, strict=True)
        kept = [(t, s) for t, s in stamped if s is not None and s <= duration]
        if len(kept) >= 2:
            return (
                [{"start_ms": round(s * 1000), "text": t} for t, s in kept],
                {"source": "online:lrclib", "duration_s": rec.get("duration")},
            )
    return [], {"fallback": "not_found" if not records else "rejected"}
