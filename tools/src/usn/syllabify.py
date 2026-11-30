# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.syllabify: rule-based syllabification of plain lyrics, German and English (SP-A3.4,
SP-F6, ML-C13, DR-SUB07c tooling part).

Run ``python -m usn.syllabify --lang de|en [FILE]`` (stdin when FILE is missing or ``-``): plain
text in, one song line per line; stdout gets the token format ``usn.pipeline`` and
``usn.lyricline`` expect (whitespace-separated tokens are syllables, a token ending in ``-``
joins its word to the next syllable). ``--lang other`` (any code except de/en) leaves every word
unsplit and prints ``unsupported_language`` on stderr: nothing is guessed. Tooling only: no
maturity credit, no product-stack choice (DR-AD01), no corpus, no media, no measured run.

API: ``syllabify_word(word, lang) -> list[str]`` (``"".join`` gives the word back, always),
``syllabify_text(text, lang) -> Result`` (``lines`` = token lines, ``split`` False plus flag
``unsupported_language`` for a language other than de|en). Own rules only; no word list, no
hyphenation pattern file, no third-party dependency. Accuracy against a small self-written
word list per language is reported by ``tests/test_syllabify.py`` (errors listed, no
threshold); the rules are heuristics and wrong on exceptions and loan words.

Rules: a syllable has one vowel nucleus (vowels aeiouy, umlauts, accented vowels; adjacent
vowels merge when they form a diphthong or digraph, otherwise they are a hiatus and split).
Between two nuclei the last consonant unit starts the next syllable (V-CV); units are the
digraphs of the language and obstruent+l/r clusters stay together; leading and trailing
consonants, punctuation and apostrophes stay with the first and last syllable. English: a
final silent ``e`` (also ``-ed``, ``-es`` after a non-sibilant) does not open a syllable,
except consonant+``le``.

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- S-1 Words are whitespace-separated; a blank input line stays an empty line (lyricline flags
  it ``empty_line``). Whitespace is normalised to single spaces between tokens.
- S-2 A word containing a digit, or no letter at all, stays one syllable. Other words are
  split at every hyphen first; each part is syllabified alone; the literal hyphen stays at the
  end of its part, so ``well-known`` -> ``well--`` ``known`` (token = syllable + join marker;
  the pipeline strips only the marker and keeps the hyphen). A word that itself ends in a
  hyphen cannot be represented: its last token ends in ``-`` and joins the next word.
- S-3 Apostrophes (' and the typographic one) are consonant-class characters; no split rule
  is made for them, ``don't`` is one syllable.
- S-4 Only German and English; the language is always an explicit argument, never detected.
- S-5 ``y`` is a vowel except at the start of a word before a vowel.
"""

import argparse
import sys
import unicodedata
from dataclasses import dataclass, field

LANGS = ("de", "en")

_VOWELS = set("aeiouy")
_OBSTRUENT = set("bpdtgkf")
_DIGRAPHS = {
    "de": ("sch", "ch", "ph", "th", "ck", "qu", "sh"),
    "en": ("sch", "ch", "sh", "th", "ph", "wh", "qu"),
}
_DIPHTHONGS = {"ei", "ai", "au", "eu", "äu", "ie", "ey", "ay", "aa", "ee", "oo", "ui"}
_EN_HIATUS = {"ia", "io", "iu", "eo", "ua", "uo"}
_SIBILANT_END = set("sxzch")


@dataclass
class Result:
    lines: list[str] = field(default_factory=list)
    split: bool = True
    flags: list[str] = field(default_factory=list)


def _key(c: str) -> str:
    k = c.lower()
    if len(k) != 1:
        return c
    return k if k in "äöü" else unicodedata.normalize("NFD", k)[0]


def _nuclei(k: str, lang: str) -> list[list[int]]:
    """Vowel groups as [start, end) index pairs over the key string."""
    vow = []
    for i, c in enumerate(k):
        v = c in _VOWELS or c in "äöü"
        if c == "y" and i == 0 and len(k) > 1 and (k[1] in _VOWELS or k[1] in "äöü"):
            v = False
        if c == "u" and i > 0 and k[i - 1] == "q":
            v = False
        vow.append(v)
    groups: list[list[int]] = []
    i = 0
    while i < len(k):
        if not vow[i]:
            i += 1
            continue
        if i + 1 < len(k) and vow[i + 1] and _merge(k, i, lang):
            groups.append([i, i + 2])
            i += 2
        else:
            groups.append([i, i + 1])
            i += 1
    return groups


def _merge(k: str, i: int, lang: str) -> bool:
    pair = k[i : i + 2]
    if lang == "de":
        return pair in _DIPHTHONGS
    if pair not in _EN_HIATUS:
        return True
    before = k[i - 1] if i else ""
    after = k[i + 2] if i + 2 < len(k) else ""
    return before in "tscgx" and after in "nls" and bool(before) and bool(after)


def _drop_silent(k: str, groups: list[list[int]]) -> list[list[int]]:
    if len(groups) < 2:
        return groups
    s, e = groups[-1]
    if k[s:e] != "e" or s == 0 or k[s - 1] in _VOWELS:
        return groups
    tail = k[s - 1 :]  # consonant + e + rest
    le = s >= 2 and k[s - 1] == "l" and k[s - 2] not in _VOWELS
    if e == len(k):  # final e
        silent = not le
    elif k[e:] == "d":
        silent = k[s - 1] not in "td"
    elif k[e:] == "s":
        silent = k[s - 1] not in _SIBILANT_END and not le
    else:
        silent = False
    return groups[:-1] if silent and tail else groups


def _onset_start(k: str, a: int, b: int, lang: str) -> int:
    """Start index of the consonant unit that opens the next syllable (a < b)."""
    start = b - 1
    for d in _DIGRAPHS[lang]:
        if b - len(d) >= a and k[b - len(d) : b] == d:
            return b - len(d)
    if k[start] in "lr" and start - 1 >= a and k[start - 1] in _OBSTRUENT:
        start -= 1
    return start


def _split_part(s: str, lang: str) -> list[str]:
    if not any(c.isalpha() for c in s) or any(c.isdigit() for c in s):
        return [s]
    k = "".join(_key(c) for c in s)
    groups = _nuclei(k, lang)
    if lang == "en":
        groups = _drop_silent(k, groups)
    cuts = []
    for (_, e), (s2, _) in zip(groups, groups[1:], strict=False):
        cuts.append(e if e == s2 else _onset_start(k, e, s2, lang))
    out, prev = [], 0
    for c in cuts + [len(s)]:
        out.append(s[prev:c])
        prev = c
    return out


def syllabify_word(word: str, lang: str) -> list[str]:
    """Syllables of one word; ``"".join`` returns ``word``. Unknown language: unsplit."""
    if not word:
        return []
    if lang not in LANGS or not any(c.isalpha() for c in word):
        return [word]
    parts, cur = [], ""
    for c in word:
        cur += c
        if c == "-":
            parts.append(cur)
            cur = ""
    if cur:
        parts.append(cur)
    return [syl for p in parts for syl in _split_part(p, lang)]


def _tokens(word: str, lang: str) -> list[str]:
    syls = syllabify_word(word, lang)
    return [s + "-" for s in syls[:-1]] + syls[-1:]


def syllabify_text(text: str, lang: str) -> Result:
    res = Result(split=lang in LANGS)
    if not res.split:
        res.flags.append("unsupported_language")
    for line in text.splitlines():
        res.lines.append(" ".join(t for w in line.split() for t in _tokens(w, lang)))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m usn.syllabify", description=__doc__.split("\n")[0])
    ap.add_argument("--lang", required=True, help="de|en; any other code leaves words unsplit")
    ap.add_argument("file", nargs="?", default="-")
    a = ap.parse_args(argv)
    if a.file == "-":
        text = sys.stdin.read()
    else:
        with open(a.file, encoding="utf-8") as f:
            text = f.read()
    res = syllabify_text(text, a.lang)
    for flag in res.flags:
        print(flag, file=sys.stderr)
    print("\n".join(res.lines))


if __name__ == "__main__":
    main()
