# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Word error rate of the lyrics of prepared plain files against the hand-made charts (#823,
PFS-53): the plain DS-DEV songs (single voice, audio copied without tags under the name
`Artist - Title.ext`, no `.lrc`) go through the product worker twice, with the online lookup
(LRCLIB) and without it (recognised words). Host only, never part of check.sh.

  ultrastar-nova-data/with-corpus uv run --project product/prep --locked python -I \
      product/tests/measure_online_lyrics.py RUN [--english 4 --german 3]

Everything lives under $USN_WORK_DIR/runs/RUN (never committed). The printed table holds lyric-free
aggregates only: a short song id, the language, the source of the words, the WER over all lines and
over the lead lines (the lines of the chart where the generated song has a sung note), and why the
online text was not taken.

Raw WER compares lower-case words. Normalised WER (#879) applies the same rules to chart and shown
text, so that notation a singer does not notice is no error:
- N-1 case (casefold) and punctuation;
- N-2 contractions written out (`should've` = `should have`, `can't` = `can not`, `gonna` =
  `going to`; German `gibt's` = `gibt es`, `'ne` = `eine`). A word that ends in an apostrophe marks an
  elision and equals the word without it or with the letter put back: `lovin'` = `lovin` = `loving`,
  German `heut'` = `heut` = `heute`;
  `'s` is `is` only after a pronoun or question word, elsewhere the apostrophe is just dropped;
- N-3 number words: digits 0..100 are written out (`21` = `twenty one` / `einundzwanzig`);
- N-4 hyphens and split syllables: up to MAX_JOIN words in a row equal the words of the other side
  that spell the same letters (`um brel la` = `umbrella`, `e-mail` = `email`), at no cost.
Also counted (#879 acceptance 5): lines and words shown where nobody sings, i.e. that overlap no
line of the chart (any voice) within SILENT_PAD_S.
`--extra ID...` adds songs (id prefixes) that are only counted for that, online only.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

from usn import corpus
from usn.paths import REPO_ROOT, resolve

SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)*", re.UNICODE)
TOKEN = re.compile(r"'?[^\W_]+(?:'[^\W_]+)*'?", re.UNICODE)
MAX_JOIN = 6
SILENT_PAD_S = 0.5

EN_WORDS = {
    "won't": "will not", "can't": "can not", "cannot": "can not", "shan't": "shall not",
    "gonna": "going to", "wanna": "want to", "gotta": "got to", "gimme": "give me",
    "lemme": "let me", "kinda": "kind of", "sorta": "sort of", "outta": "out of",
    "y'all": "you all", "let's": "let us", "'cause": "because", "cuz": "because",
    "'til": "until", "till": "until", "'em": "them",
}  # fmt: skip
EN_SUFFIXES = {"n't": "not", "'ve": "have", "'re": "are", "'ll": "will", "'m": "am", "'d": "would"}
EN_IS = {"it", "that", "he", "she", "what", "there", "here", "where", "who", "how"}
DE_WORDS = {"'ne": "eine", "'nen": "einen", "'nem": "einem", "'n": "ein", "'s": "es"}


def _numbers(language: str) -> list[str]:
    """Number words 0..100."""
    if language == "de":
        ones = "null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf".split()
        ones += "dreizehn vierzehn fünfzehn sechzehn siebzehn achtzehn neunzehn".split()
        tens = "zwanzig dreißig vierzig fünfzig sechzig siebzig achtzig neunzig".split()
        unit = ["", "ein", *ones[2:10]]
        rest = [t if not u else f"{unit[u]}und{t}" for t in tens for u in range(10)]
        return [w.casefold() for w in [*ones, *rest, "hundert"]]
    ones = "zero one two three four five six seven eight nine ten eleven twelve".split()
    ones += "thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    rest = [f"{t} {ones[u]}" if u else t for t in tens for u in range(10)]
    return [*ones, *rest, "one hundred"]


def _expand(token: str, language: str) -> str:
    """N-2/N-3 for one casefolded token that may carry a leading or trailing apostrophe."""
    german = language == "de"
    table = DE_WORDS if german else EN_WORDS
    if token in table:
        return table[token]
    if token.strip("'") in table and token.strip("'") != "s":
        return table[token.strip("'")]
    lead, core = token.startswith("'"), token.strip("'")
    # the apostrophe at the end marks an elision; `same` accepts both ways of writing it
    if token.endswith("'") and not lead and (german or core.endswith("in")):
        return core.replace("'", "") + "'"
    if core.isdecimal() and int(core) <= 100:
        return _numbers(language)[int(core)]
    if german:
        if core.endswith("'s"):
            return f"{core[:-2]} es"
    else:
        for suffix, full in EN_SUFFIXES.items():
            if core.endswith(suffix) and len(core) > len(suffix):
                return f"{_expand(core[: -len(suffix)], language)} {full}"
        if core.endswith("'s") and core[:-2] in EN_IS:
            return f"{core[:-2]} is"
    return core.replace("'", "")


def normal(text: str, language: str) -> list[str]:
    """N-1..N-3: the words of `text` in their normal form (`language`: "de" or "en")."""
    text = unicodedata.normalize("NFC", text)
    for mark in "’‘´`":
        text = text.replace(mark, "'")
    return [w for t in TOKEN.findall(text.casefold()) for w in _expand(t, language).split()]


def chart(path: Path, encoding: str):
    """(lines, bpm, gap_s): per chart line the text and the first and last beat."""
    bpm, gap, lines, cur = 120.0, 0.0, [], []
    for raw in path.read_text(encoding=encoding, errors="replace").splitlines():
        if raw.startswith("#BPM:"):
            bpm = float(raw[5:].replace(",", "."))
        elif raw.startswith("#GAP:"):
            gap = float(raw[5:].replace(",", ".")) / 1000
        elif raw[:1] in ":*FRG":
            p = raw.split(" ", 4)
            if len(p) >= 5:
                cur.append((int(p[1]), int(p[1]) + int(p[2]), p[4]))
        elif raw[:1] == "-" and cur:
            lines.append(cur)
            cur = []
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        text = "".join(t for _s, _e, t in ln if t.strip() != "~")
        out.append((text, ln[0][0], ln[-1][1]))
    return out, bpm, gap


def words(text: str) -> list[str]:
    return WORD.findall(unicodedata.normalize("NFC", text).lower().replace("’", "'"))


def same(a: str, b: str) -> bool:
    """Equal words; an elided word (N-2, ends in an apostrophe) also equals its long form."""
    if a.endswith("'"):
        a, b = b, a
    if b.endswith("'"):
        short = b[:-1]
        return a in (short, b, short + ("g" if short.endswith("in") else "e"))
    return a == b


def errors(ref: list[str], hyp: list[str], join: int = 1) -> dict:
    """Edit operations of the cheapest path: words of the chart missing in the shown text,
    words wrong (replaced), words shown that the chart does not have. With `join` > 1 up to that
    many words of one side equal words of the other side that spell the same letters (N-4)."""
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    back = [[(1, 1)] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if not i or not j:
                d[i][j], back[i][j] = i + j, (int(i > 0), int(j > 0))
                continue
            best = (d[i - 1][j - 1] + (not same(ref[i - 1], hyp[j - 1])), (1, 1))
            for cost, step in ((d[i - 1][j] + 1, (1, 0)), (d[i][j - 1] + 1, (0, 1))):
                if cost < best[0]:
                    best = (cost, step)
            if join > 1:
                longest = max(len(ref[i - 1]), len(hyp[j - 1]))
                a = ""
                for k in range(1, min(join, i) + 1):
                    a = ref[i - k].rstrip("'") + a
                    b = ""
                    for h in range(1, min(join, j) + 1):
                        b = hyp[j - h].rstrip("'") + b
                        if (k, h) != (1, 1) and len(a) >= longest and a == b and d[i - k][j - h] < best[0]:
                            best = (d[i - k][j - h], (k, h))
            d[i][j], back[i][j] = best
    i, j, out = n, m, {"missing": 0, "wrong": 0, "extra": 0}
    while i or j:
        k, h = back[i][j]
        if not h:
            out["missing"] += 1
        elif not k:
            out["extra"] += 1
        elif k == h == 1:
            out["wrong"] += not same(ref[i - 1], hyp[j - 1])
        i, j = i - k, j - h
    return out


def wer(ref: list[str], hyp: list[str], join: int = 1) -> float:
    return sum(errors(ref, hyp, join).values()) / max(len(ref), 1)


def silent(sung: list[tuple[float, float]], shown: list[tuple[float, float]]) -> int:
    """How many of the `shown` spans overlap nothing that is sung."""
    return sum(
        not any(a - SILENT_PAD_S < y and x < b + SILENT_PAD_S for a, b in sung) for x, y in shown
    )


def score(reference: Path, generated: Path, encoding: str, language: str = "en") -> dict:
    ref, bpm, gap = chart(reference, encoding)
    gen, gbpm, ggap = chart(generated, "utf-8")
    spans = [(ggap + s * 60 / (gbpm * 4), ggap + e * 60 / (gbpm * 4)) for _t, s, e in gen]
    hyp = [w for t, _s, _e in gen for w in words(t)]
    sung = [(gap + s * 60 / (bpm * 4), gap + e * 60 / (bpm * 4)) for _t, s, e in ref]
    lead = []
    for (text, _s, _e), (a, b) in zip(ref, sung, strict=True):
        if any(x < b and a < y for x, y in spans):
            lead.append(text)
    all_words = [w for t, _s, _e in ref for w in words(t)]
    lead_words = [w for t in lead for w in words(t)]
    shown = [w for t, _s, _e in gen for w in normal(t, language)]
    lead_normal = [w for t in lead for w in normal(t, language)]
    all_normal = [w for t, _s, _e in ref for w in normal(t, language)]
    quiet = [(span, len(words(t))) for span, (t, _s, _e) in zip(spans, gen, strict=True) if silent(sung, [span])]
    return {
        "wer_all": round(wer(all_words, hyp), 3),
        "wer_lead": round(wer(lead_words, hyp), 3),
        "lead_errors": errors(lead_words, hyp),
        "norm_wer_all": round(wer(all_normal, shown, MAX_JOIN), 3),
        "norm_wer_lead": round(wer(lead_normal, shown, MAX_JOIN), 3),
        "norm_lead_errors": errors(lead_normal, shown, MAX_JOIN),
        "silent_lines": f"{len(quiet)}/{len(gen)}",
        "silent_words": sum(n for _span, n in quiet),
        "empty_sung_lines": sum(1 for t, _s, _e in gen if not words(t)),
        "ref_words": len(all_words),
        "hyp_words": len(hyp),
        "lead_lines": f"{len(lead)}/{len(ref)}",
    }


def sample(english: int, german: int, extra: tuple[str, ...] = ()):
    split = json.loads(SPLIT.read_text())
    records, digest = corpus.load_manifest(resolve("USN_WORK_DIR") / "manifests/corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise ValueError("manifest differs from split-v2")
    dev = set(split["dev_ids"])
    out = []
    for language, n in (("English", english), ("German", german)):
        eligible = sorted(
            (r for r in records if r["id"] in dev and r["voices"] == 1 and r.get("language") == language and r.get("audio")),
            key=lambda r: r["id"],
        )
        out.extend(eligible[:n])
    for prefix in extra:
        hit = [r for r in records if r["id"].startswith(prefix) and r["id"] in dev and r["voices"] == 1]
        if len(hit) != 1:
            raise ValueError(f"--extra {prefix}: not exactly one single-voice DS-DEV song")
        out.append({**hit[0], "extra": True})
    return out


def header(path: Path, encoding: str, tag: str) -> str:
    for raw in path.read_text(encoding=encoding, errors="replace").splitlines():
        if raw.startswith(f"#{tag}:"):
            return raw[len(tag) + 2 :].strip()
    return ""


def prepare(rec, folder: Path, online: bool, model_dir: Path) -> Path:
    corpus_dir = resolve("USN_CORPUS_DIR")
    txt = corpus_dir / rec["txt"]
    audio = corpus_dir / rec["audio"]
    artist, title = header(txt, rec["encoding"], "ARTIST"), header(txt, rec["encoding"], "TITLE")
    folder.mkdir(parents=True, exist_ok=True)
    plain = folder / f"{artist} - {title}{audio.suffix}"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(audio), "-map", "0:a:0", "-map_metadata", "-1", "-c", "copy", str(plain)], check=True)
    wav = folder / "input.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(plain), "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav)], check=True)
    out = folder / ("online" if online else "offline")
    shutil.rmtree(out, ignore_errors=True)
    cmd = [sys.executable, "-m", "usn_prep", "--wav", str(wav), "--source", str(plain), "--out", str(out), "--model-dir", str(model_dir)]
    if online:
        cmd.append("--online-lyrics")
    r = subprocess.run(cmd, capture_output=True, text=True)
    (folder / f"{out.name}.log").write_text(r.stdout[-4000:] + r.stderr[-4000:])
    if r.returncode != 0:
        raise RuntimeError(f"worker failed ({r.returncode}) for {rec['id'][:8]}")
    wav.unlink(missing_ok=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run")
    ap.add_argument("--english", type=int, default=4)
    ap.add_argument("--german", type=int, default=3)
    ap.add_argument("--only", help="song id prefix")
    ap.add_argument("--extra", nargs="*", default=[], help="id prefixes, counted for silent lines only")
    a = ap.parse_args()
    root = resolve("USN_WORK_DIR") / "runs" / a.run
    model_dir = resolve("USN_MODEL_DIR")
    corpus_dir = resolve("USN_CORPUS_DIR")
    rows = []
    for rec in sample(a.english, a.german, tuple(a.extra)):
        if a.only and not rec["id"].startswith(a.only):
            continue
        folder = root / rec["id"][:12]
        row = {"id": rec["id"][:8], "language": rec["language"][:2].lower()}
        if rec.get("extra"):
            row["extra"] = True
        for online in (True,) if rec.get("extra") else (True, False):
            key = "online" if online else "offline"
            done = folder / key / "prep.json"
            if not done.exists():
                prepare(rec, folder, online, model_dir)
            prep = json.loads(done.read_text())
            lyrics = prep["stages"]["lyrics"]
            language = "de" if rec["language"] == "German" else "en"
            s = score(corpus_dir / rec["txt"], folder / key / "song.txt", rec["encoding"], language)
            note = lyrics.get("online", {}) if online else {}
            row[key] = {"source": lyrics["source"], **s, "online": (note.get("fallback") or "taken") if online else None}
        rows.append(row)
        print(json.dumps(row), flush=True)
    (root / "table.json").write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
