# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Lyrics input of the worker (ADR-0032 stage `lyrics`): source, language, syllable lines.

Sources in order: an unsynchronised lyrics tag embedded in the audio file (`usn.lyrictag`), then a
sidecar `<audio stem>.lrc` next to the audio (plain lines, or LRC lines with `[mm:ss.xx]` stamps,
which then give the line start times). No source -> none here; the worker then tries the opt-in
online source (`usn_prep.online`), then recognised words (`usn_prep.asr`), else the song is
prepared lyrics-free.
Language: `de` when German markers outnumber English ones, else `en`; syllables by `usn.syllabify`
and token -> UltraStar text by `usn.pipeline.parse_lyrics` (a word-final syllable ends in a space).
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from usn import lyricprep, lyrictag, pipeline, syllabify

_STAMP = re.compile(r"\[(\d{1,3}):(\d{1,2}(?:[.:]\d{1,3})?)\]")
_META = re.compile(r"^\[[a-zA-Z]+:.*\]$")  # [ar:...], [ti:...], [offset:...]
_DE = {
    "und",
    "ich",
    "nicht",
    "der",
    "die",
    "das",
    "ist",
    "du",
    "ein",
    "eine",
    "mit",
    "auf",
    "wir",
    "mich",
    "dich",
    "sich",
    "auch",
    "noch",
    "wie",
    "für",
    "nur",
    "kein",
    "mein",
    "dein",
}
_EN = {
    "the",
    "and",
    "you",
    "i",
    "not",
    "is",
    "a",
    "it",
    "my",
    "your",
    "me",
    "we",
    "on",
    "in",
    "to",
    "of",
    "with",
    "that",
    "this",
    "all",
    "be",
    "love",
    "don't",
    "can't",
}


@dataclass
class Lyrics:
    source: str  # "tag" | "lrc" | "online:<name>" (usn_prep.online) | "asr" (recognised) | "none"
    language: str | None = None
    lines: list[list[str]] = field(default_factory=list)  # UltraStar syllable texts per line
    starts: list[float | None] = field(default_factory=list)  # line start (s) from LRC stamps

    @property
    def syllables(self) -> int:
        return sum(len(line) for line in self.lines)


def guess_language(text: str) -> str:
    words = re.findall(r"[\w']+", text.lower())
    de = sum(w in _DE for w in words) + 3 * sum(c in "äöüß" for c in text.lower())
    en = sum(w in _EN for w in words)
    return "de" if de > en else "en"


def parse_lrc(text: str) -> tuple[list[str], list[float | None]]:
    """LRC or plain text -> (text lines, start time per line or None). Meta tags are dropped."""
    lines, starts = [], []
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw or _META.match(raw):
            continue
        stamps = list(_STAMP.finditer(raw))
        body = _STAMP.sub("", raw).strip()
        if not body:
            continue
        t = None
        if stamps:
            m = stamps[0]
            t = int(m.group(1)) * 60 + float(m.group(2).replace(":", "."))
        lines.append(body)
        starts.append(t)
    return lines, starts


def _syllables(text_lines: list[str]) -> tuple[str, list[list[str]]]:
    lang = guess_language("\n".join(text_lines))
    res = syllabify.syllabify_text("\n".join(text_lines), lang)
    return lang, pipeline.parse_lyrics("\n".join(res.lines))


def from_lines(text_lines: list[str], starts: list[float | None], source: str) -> Lyrics:
    """Text lines (e.g. from an online source) with line start times -> Lyrics."""
    lang, lines = _syllables(text_lines)
    if len(lines) != len(text_lines):
        starts = [None] * len(lines)
    return Lyrics(source, lang, lines, starts)


def load(source_audio: Path) -> Lyrics:
    data, _report = lyrictag.inspect(source_audio)
    if data:
        try:
            text_lines = lyricprep.normalise(data)
        except lyricprep.LyricError:
            text_lines = []
        if text_lines:
            lang, lines = _syllables(text_lines)
            return Lyrics("tag", lang, lines, [None] * len(lines))
    lrc = source_audio.with_suffix(".lrc")
    if lrc.is_file():
        try:
            text = lrc.read_bytes().decode("utf-8-sig")
        except (OSError, UnicodeDecodeError):
            text = ""
        text_lines, starts = parse_lrc(text)
        kept = [(t, s) for t, s in zip(text_lines, starts, strict=True) if t.split()]
        if kept:
            lang, lines = _syllables([t for t, _ in kept])
            if len(lines) == len(kept):
                return Lyrics("lrc", lang, lines, [s for _, s in kept])
            return Lyrics("lrc", lang, lines, [None] * len(lines))
    return Lyrics("none")
