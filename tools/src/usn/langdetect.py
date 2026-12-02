# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Training-free German/English language facet for KPI-05 and KPI-G16.

Run ``python -m usn.langdetect [--header VALUE] [FILE]``; FILE defaults to stdin.
Input is plain UTF-8 lyric text, output is JSON with language, source (tag or
 derived), and counts of words and German/English evidence. No input text is
 emitted, except an unrecognised header value which is preserved verbatim.

Prototype assumptions: a nonblank header always wins; de/Deutsch/German and
 en/Englisch/English are normalized case-insensitively. Words are Unicode letter
 sequences. Evidence counts token occurrences of distinctive function words and
 German umlaut/eszett character patterns, at most once per token per language.
 At least five words and two evidence tokens are required, and any evidence for
 both languages yields unknown. Other languages and short or mixed text may still
 be misclassified by these heuristics; no accuracy or maturity credit is claimed.
 Tooling only; no corpus, measured run or product-stack decision is implied.
"""

import argparse
import json
import re
import sys
from pathlib import Path

WORDS = {
    "de": frozenset(
        [
            "ich",
            "du",
            "er",
            "sie",
            "wir",
            "ihr",
            "mein",
            "meine",
            "dein",
            "deine",
            "der",
            "die",
            "das",
            "ein",
            "eine",
            "und",
            "nicht",
            "mit",
            "für",
            "ist",
            "sind",
            "habe",
            "haben",
            "auf",
            "auch",
            "noch",
            "nur",
            "wenn",
            "dann",
        ]
    ),
    "en": frozenset(
        [
            "i",
            "you",
            "he",
            "she",
            "we",
            "they",
            "my",
            "your",
            "the",
            "a",
            "an",
            "and",
            "not",
            "with",
            "for",
            "is",
            "are",
            "am",
            "have",
            "has",
            "of",
            "to",
            "from",
            "this",
            "that",
            "but",
            "when",
            "then",
        ]
    ),
}
HEADERS = {
    "de": "de",
    "deutsch": "de",
    "german": "de",
    "en": "en",
    "englisch": "en",
    "english": "en",
}


def detect(text: str, header: str | None = None) -> dict:
    """Return the selected language and evidence counts without lyric text."""
    tokens = re.findall(r"[^\W\d_]+", text.lower())
    counts = {
        lang: sum(
            word in words or (lang == "de" and any(c in word for c in "äöüß")) for word in tokens
        )
        for lang, words in WORDS.items()
    }
    language = "unknown"
    source = "derived"
    if header is not None and header.strip():
        language = HEADERS.get(header.strip().casefold(), header)
        source = "tag"
    elif len(tokens) >= 5:
        for lang, count in counts.items():
            if count >= 2 and all(other == lang or n == 0 for other, n in counts.items()):
                language = lang
    return {"language": language, "source": source, "evidence": {"words": len(tokens), **counts}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--header")
    parser.add_argument("file", nargs="?", default="-")
    args = parser.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    print(json.dumps(detect(text, args.header), ensure_ascii=False))


if __name__ == "__main__":
    main()
