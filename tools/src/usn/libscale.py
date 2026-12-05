# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DS-LIB-SCALE synthetic libraries and DS-Q query sets with oracle results (WP-M2-02).

`library-scale` writes N song directories (tiny WAV stub + valid synthetic classic .txt, no real
audio or lyrics) plus `library.json` (metadata incl. diacritics and duplicates).
`queries` derives the DS-Q set from `library.json`; every query carries an oracle result set
computed here by naive matchers on the metadata, independent of any product search code.
Same seed -> identical output. Standard library only. Output only under USN_WORK_DIR (CLI).
"""

import json
import random
import unicodedata
import wave
from pathlib import Path

from usn import codec
from usn.fixtures import _rng, make_song, render_txt

SIZES = (500, 5000, 10000)
# Stated bounds on the dev PC (WP-M2-02 acceptance); sizes 500 / 5000, wall time and disk use.
BOUNDS = {500: (30.0, 20_000_000), 5000: (60.0, 100_000_000)}
CLASSES = ("exact-title", "exact-artist", "prefix", "fold", "multi-word", "fuzzy")
DETERMINISTIC = CLASSES[:-1]  # KPI-06 deterministic classes; fuzzy is reported separately
MIN_PREFIX = 3

WORDS = [
    "Aurora", "Blåbär", "Café", "Dämmerung", "Étoile", "Fjord", "Gøteborg", "Hügel", "Île",
    "Jäger", "Küste", "Lumière", "Mañana", "Nacht", "Ørsted", "Pâtisserie", "Quelle", "Rêve",
    "Sønderborg", "Tänzer", "Übergang", "Vågen", "Wälder", "Xylophon", "Ýmir", "Zażółć",
    "River", "Stone", "Echo", "Velvet", "Harbour", "Lantern", "Meadow", "Orbit", "Paper",
    "Summit", "Thunder", "Violet", "Willow", "Crystal", "Garden", "Silver", "Midnight",
]  # fmt: skip
GENRES = ["Pop", "Rock", "Schlager", "Hip-Hop", "Folk", "Jazz", "Metal", "Electronic", "Chanson"]
LANGUAGES = ["English", "German", "French", "Spanish", "Swedish", "Polish", "Norwegian"]
DUPLICATE_SHARE = 0.03  # entries re-using another entry's artist+title (other year/language)


def fold(s: str) -> str:
    """Case- and diacritics-insensitive form (NFD, drop combining marks, casefold; ø/ł/ß mapped)."""
    s = s.replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("Ł", "L")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return s.casefold().replace("ß", "ss")


def _name(rng: random.Random, lo: int, hi: int) -> str:
    return " ".join(rng.choice(WORDS) for _ in range(rng.randrange(lo, hi + 1)))


def make_library(size: int, seed: int) -> list[dict]:
    rng = _rng(seed, f"library-scale:{size}")
    entries: list[dict] = []
    for i in range(size):
        if entries and rng.random() < DUPLICATE_SHARE:
            src = rng.choice(entries)
            artist, title = src["artist"], src["title"]
        else:
            artist, title = _name(rng, 1, 2), _name(rng, 2, 4)
        entries.append(
            {
                "id": f"S{i:05d}",
                "artist": artist,
                "title": title,
                "genre": rng.choice(GENRES),
                "language": rng.choice(LANGUAGES),
                "year": rng.randrange(1960, 2026),
            }
        )
    return entries


def _txt(e: dict, seed: int) -> bytes:
    song = make_song(_rng(seed, e["id"]), lines=2)
    extra = {"GENRE": e["genre"], "LANGUAGE": e["language"], "YEAR": str(e["year"])}
    lines = render_txt(song, "song", extra=extra)
    lines = [
        f"#TITLE:{e['title']}"
        if ln.startswith("#TITLE:")
        else f"#ARTIST:{e['artist']}"
        if ln.startswith("#ARTIST:")
        else ln
        for ln in lines
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


def write_library(out: Path, size: int, seed: int) -> dict:
    entries = make_library(size, seed)
    for e in entries:
        d = out / e["id"]
        d.mkdir(parents=True, exist_ok=True)
        data = _txt(e, seed)
        res = codec.parse(data)
        if res.status == "fatal":  # generator self-check against the reference validator
            raise ValueError(f"{e['id']}: generated .txt rejected: {res.as_dict()}")
        (d / "song.txt").write_bytes(data)
        with wave.open(str(d / "song.wav"), "wb") as w:  # 20 ms silence stub, not real audio
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 160)
        e["dir"] = e["id"]
    manifest = {"schema": 1, "set": "DS-LIB-SCALE", "size": size, "seed": seed, "songs": entries}
    (out / "library.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    return manifest


def _within_one_edit(a: str, b: str) -> bool:
    """Naive Levenshtein distance <= 1."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b, strict=True)) == 1
    s, t = (a, b) if len(a) < len(b) else (b, a)
    return any(t[:i] + t[i + 1 :] == s for i in range(len(t)))


def _typo(rng: random.Random, s: str) -> str:
    i = rng.randrange(1, len(s) - 1)
    kind = rng.choice(["sub", "del", "ins"])
    if kind == "del":
        return s[:i] + s[i + 1 :]
    ch = "x" if kind == "sub" and s[i] != "x" else "q"
    return s[:i] + ch + (s[i + 1 :] if kind == "sub" else s[i:])


def make_queries(manifest: dict, per_class: int = 20) -> dict:
    songs = manifest["songs"]
    rng = _rng(manifest["seed"], "queries")

    def ids(pred) -> list[str]:
        return sorted(s["id"] for s in songs if pred(s))

    def pick(n: int, cond=lambda s: True) -> list[dict]:
        pool = [s for s in songs if cond(s)]
        return rng.sample(pool, min(n, len(pool)))

    qs: list[dict] = []

    def add(cls: str, query: str, field: str, match: str, oracle: list[str]) -> None:
        qs.append(
            {
                "id": f"Q{len(qs):04d}",
                "class": cls,
                "query": query,
                "field": field,
                "match": match,
                "deterministic": cls in DETERMINISTIC,
                "oracle": oracle,
            }
        )

    # The pool conditions only drop real-library entries a class cannot be built from (empty or
    # short text, one-word titles); every generated entry meets them.
    for s in pick(per_class, lambda s: s["title"]):
        add(
            "exact-title",
            s["title"],
            "title",
            "equals",
            ids(lambda x, s=s: x["title"] == s["title"]),
        )
    for s in pick(per_class, lambda s: s["artist"]):
        add(
            "exact-artist",
            s["artist"],
            "artist",
            "equals",
            ids(lambda x, s=s: x["artist"] == s["artist"]),
        )
    for s in pick(per_class, lambda s: min(len(s["title"]), len(s["artist"])) >= MIN_PREFIX):
        fld = rng.choice(["title", "artist"])
        p = s[fld][: rng.randrange(MIN_PREFIX, 7)]
        add("prefix", p, fld, "startswith", ids(lambda x, p=p, f=fld: x[f].startswith(p)))
    for s in pick(per_class, lambda s: fold(s["title"]) != s["title"].casefold()):
        q = fold(s["title"]).upper()
        add("fold", q, "title", "fold-equals", ids(lambda x, q=q: fold(x["title"]) == fold(q)))
    for s in pick(per_class, lambda s: len(s["title"].split()) >= 2):
        words = rng.sample(s["title"].split(), 2)
        q = " ".join(w.upper() for w in words)

        ws = [fold(w) for w in words]

        def hit(x, ws=tuple(ws)):
            tokens = set(fold(x["artist"] + " " + x["title"]).split())
            return all(w in tokens for w in ws)

        add("multi-word", q, "artist+title", "all-tokens-fold", ids(hit))
    for s in pick(per_class, lambda s: len(s["title"]) >= MIN_PREFIX):
        q = _typo(rng, s["title"])
        add(
            "fuzzy",
            q,
            "title",
            "edit-distance<=1",
            ids(lambda x, q=q: _within_one_edit(x["title"], q)),
        )
    return {
        "schema": 1,
        "set": "DS-Q",
        "library_size": manifest["size"],
        "seed": manifest["seed"],
        "per_class": per_class,
        "queries": qs,
    }
