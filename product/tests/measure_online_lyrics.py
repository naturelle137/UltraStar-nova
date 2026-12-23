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


def distance(a: list[str], b: list[str]) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def errors(ref: list[str], hyp: list[str]) -> dict:
    """Edit operations of the cheapest path: words of the chart missing in the shown text,
    words wrong (replaced), words shown that the chart does not have."""
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]))
    i, j, out = n, m, {"missing": 0, "wrong": 0, "extra": 0}
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            out["wrong"] += ref[i - 1] != hyp[j - 1]
            i, j = i - 1, j - 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            out["missing"] += 1
            i -= 1
        else:
            out["extra"] += 1
            j -= 1
    return out


def wer(ref: list[str], hyp: list[str]) -> float:
    return distance(ref, hyp) / max(len(ref), 1)


def score(reference: Path, generated: Path, encoding: str) -> dict:
    ref, bpm, gap = chart(reference, encoding)
    gen, gbpm, ggap = chart(generated, "utf-8")
    spans = [(ggap + s * 60 / (gbpm * 4), ggap + e * 60 / (gbpm * 4)) for _t, s, e in gen]
    hyp = [w for t, _s, _e in gen for w in words(t)]
    lead = []
    for text, s, e in ref:
        a, b = gap + s * 60 / (bpm * 4), gap + e * 60 / (bpm * 4)
        if any(x < b and a < y for x, y in spans):
            lead.append(text)
    all_words = [w for t, _s, _e in ref for w in words(t)]
    lead_words = [w for t in lead for w in words(t)]
    return {
        "wer_all": round(wer(all_words, hyp), 3),
        "wer_lead": round(wer(lead_words, hyp), 3),
        "lead_errors": errors(lead_words, hyp),
        "empty_sung_lines": sum(1 for t, _s, _e in gen if not words(t)),
        "ref_words": len(all_words),
        "hyp_words": len(hyp),
        "lead_lines": f"{len(lead)}/{len(ref)}",
    }


def sample(english: int, german: int):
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
    a = ap.parse_args()
    root = resolve("USN_WORK_DIR") / "runs" / a.run
    model_dir = resolve("USN_MODEL_DIR")
    corpus_dir = resolve("USN_CORPUS_DIR")
    rows = []
    for rec in sample(a.english, a.german):
        if a.only and not rec["id"].startswith(a.only):
            continue
        folder = root / rec["id"][:12]
        row = {"id": rec["id"][:8], "language": rec["language"][:2].lower()}
        for online in (True, False):
            key = "online" if online else "offline"
            done = folder / key / "prep.json"
            if not done.exists():
                prepare(rec, folder, online, model_dir)
            prep = json.loads(done.read_text())
            lyrics = prep["stages"]["lyrics"]
            s = score(corpus_dir / rec["txt"], folder / key / "song.txt", rec["encoding"])
            note = lyrics.get("online", {}) if online else {}
            row[key] = {"source": lyrics["source"], **s, "online": (note.get("fallback") or "taken") if online else None}
        rows.append(row)
        print(json.dumps(row), flush=True)
    (root / "table.json").write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
