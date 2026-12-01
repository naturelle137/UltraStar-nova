# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Differential test: Rust core codec vs. the Python reference codec on seeded mutations (DR-IF02).

Inputs are seeded mutations of synthetic usn.fixtures songs (no corpus, no real lyrics). Both
codecs must agree on status, reason codes and model; parse-write-parse must be stable for every
accepted input. A failure names the seed, the mutation and the (shrunk) input bytes.
"""

import json
import random
import re
import shutil
import subprocess

import pytest

from usn import codec, fixtures
from usn.conformance import approx_equal
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "codec"
SEEDS = range(4000)  # one input per seed; the seed alone reproduces the input
BASES = sorted(fixtures.txt_fixtures().items())
ENCODINGS = ["utf-8", "cp1252", "cp1250", "latin-1", "iso-8859-2", "iso-8859-15", "utf-16"]
TAGS = ["#ENCODING:", "#VERSION:", "#BPM:", "#GAP:", "#RELATIVE:", "#TITLE:", "#AUDIO:", "#START:"]
JUNK = [
    "",
    "abc",
    "-1",
    "0",
    "1e3",
    "1,5",
    "99999999999999999999",
    "nan",
    "inf",
    " 7 ",
    "ä",
    "\x00",
]
NOTE_MARKS = ":*FRG-EP"
TIMEOUT_S = 20


@pytest.fixture(scope="module")
def rust_codec(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-codec-diff-target")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", str(CRATE / "Cargo.toml"),
         "--target-dir", str(target)],
        capture_output=True, text=True,
    )  # fmt: skip
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-codec")


# --- seeded mutations -------------------------------------------------------------------


def _lines(data: bytes) -> list[bytes]:
    return data.split(b"\n")


def _m_header(r: random.Random, d: bytes) -> bytes:
    ls = _lines(d)
    heads = [i for i, ln in enumerate(ls) if ln.startswith(b"#")]
    i = r.choice(heads) if heads else 0
    tag = r.choice(TAGS).encode()
    how = r.randrange(5)
    if how == 0:
        del ls[i]
    elif how == 1:
        ls.insert(i, ls[i])
    elif how == 2:
        ls[i] = tag + r.choice(JUNK).encode()
    elif how == 3:
        ls.insert(r.randrange(len(ls)), tag + r.choice(JUNK).encode())
    else:
        ls[i] = ls[i].lower() if r.randrange(2) else ls[i].replace(b":", b": ", 1)
    return b"\n".join(ls)


def _m_encoding(r: random.Random, d: bytes) -> bytes:
    enc = r.choice(ENCODINGS)
    text = d.decode("utf-8", "replace")
    if r.randrange(3) == 0:
        text = text.replace("la", "äüł€", 1)
    if r.randrange(3) == 0:
        text = f"#ENCODING:{r.choice(['CP1252', 'UTF8', 'CP1250', 'LATIN1', 'KLINGON'])}\n" + text
    out = text.encode(enc, "replace")
    if enc == "utf-8" and r.randrange(2):
        out = b"\xef\xbb\xbf" + out
    return out


def _m_eol(r: random.Random, d: bytes) -> bytes:
    eol = r.choice([b"\r\n", b"\r", b"\n\r", b"\n\n"])
    if r.randrange(2):
        return d.replace(b"\n", eol)
    return b"\n".join(ln + (eol if r.randrange(3) == 0 else b"") for ln in _lines(d))


def _m_note(r: random.Random, d: bytes) -> bytes:
    ls = _lines(d)
    idx = [i for i, ln in enumerate(ls) if ln[:1] in (b":", b"*", b"F", b"R", b"G", b"-", b"P")]
    if not idx:
        return d
    i = r.choice(idx)
    parts = ls[i].split(b" ")
    how = r.randrange(6)
    if how == 0:
        parts[0] = r.choice(NOTE_MARKS).encode()
    elif how == 1 and len(parts) > 1:
        del parts[r.randrange(1, len(parts))]
    elif how == 2:
        parts.insert(r.randrange(len(parts) + 1), r.choice(JUNK).encode())
    elif how == 3:
        parts = [parts[0]] + [p for p in parts[1:] if p] + [b""]
    elif how == 4:
        ls.insert(i, ls[i])
        return b"\n".join(ls)
    else:
        del ls[i]
        return b"\n".join(ls)
    ls[i] = b" ".join(parts)
    return b"\n".join(ls)


def _m_numbers(r: random.Random, d: bytes) -> bytes:
    ls = _lines(d)
    idx = [i for i, ln in enumerate(ls) if ln[:1] in (b":", b"*", b"F", b"R", b"G", b"-")]
    if not idx:
        return d
    i = r.choice(idx)
    parts = ls[i].split(b" ")
    if len(parts) > 1:
        k = r.randrange(1, min(4, len(parts)))
        parts[k] = r.choice([*JUNK, str(r.randrange(-50, 400)), f"{r.random() * 20:.3f}"]).encode()
    ls[i] = b" ".join(parts)
    return b"\n".join(ls)


def _m_truncate(r: random.Random, d: bytes) -> bytes:
    return d[: r.randrange(len(d) + 1)]


def _m_bytes(r: random.Random, d: bytes) -> bytes:
    b = bytearray(d)
    for _ in range(r.randrange(1, 6)):
        how = r.randrange(3)
        pos = r.randrange(len(b) + 1)
        if how == 0 and b:
            b[min(pos, len(b) - 1)] = r.randrange(256)
        elif how == 1:
            b[pos:pos] = bytes(r.randrange(256) for _ in range(r.randrange(1, 4)))
        elif b:
            del b[min(pos, len(b) - 1)]
    return bytes(b)


MUTATORS = [_m_header, _m_encoding, _m_eol, _m_note, _m_numbers, _m_truncate, _m_bytes]


def make_input(seed: int) -> tuple[str, bytes]:
    r = random.Random(f"usn-codec-diff:{seed}")
    fid, (data, _oracle) = r.choice(BASES)
    names = []
    for m in r.sample(MUTATORS, 1 + (r.randrange(4) == 0)):
        data = m(r, data)
        names.append(m.__name__[3:])
    return f"{fid}+{'+'.join(names)}", data


# --- comparison -------------------------------------------------------------------------

# Named exclusion rules (reference defect / spec ambiguity); none is selected by seed.
# INT-RANGE: the reference parses beats/pitches as unbounded Python ints; the product model is
#   i64 (Rust). A 19+ digit run in the input is outside the shared range and not compared.
EXCLUDE: dict[str, re.Pattern] = {"INT-RANGE": re.compile(rb"\d{19,}")}


def excluded(data: bytes) -> str | None:
    return next((name for name, pat in EXCLUDE.items() if pat.search(data)), None)


def _rust(exe: str, args: list[str], tmp) -> subprocess.CompletedProcess:
    return subprocess.run([exe, *args], capture_output=True, timeout=TIMEOUT_S, cwd=tmp)


def _verdict_diff(ref: dict, got: dict) -> list[str]:
    out = []
    if ref["status"] != got["status"]:
        out.append(f"status ref={ref['status']} rust={got['status']}")
    rc, gc = (
        sorted({r["code"] for r in ref["reasons"]}),
        sorted({r["code"] for r in got["reasons"]}),
    )
    if rc != gc:
        out.append(f"reasons ref={rc} rust={gc}")
    if not out and not approx_equal(ref["model"], got["model"]):
        out.append("model differs")
    return out


def _shrink(fails, data: bytes) -> bytes:
    """Greedy delete of line then byte chunks while the disagreement persists."""
    for unit in (b"\n", None):
        chunks = data.split(b"\n") if unit else [bytes([c]) for c in data]
        sep = unit or b""
        i = 0
        while i < len(chunks):
            cand = sep.join(chunks[:i] + chunks[i + 1 :])
            if fails(cand):
                chunks = chunks[:i] + chunks[i + 1 :]
            else:
                i += 1
        data = sep.join(chunks)
    return data


def check_one(exe: str, tmp, data: bytes) -> list[str]:
    ref = codec.parse(data).as_dict()
    (tmp / "in.txt").write_bytes(data)
    p = _rust(exe, ["parse", "in.txt"], tmp)
    if p.returncode not in (0, 1):
        return [f"rust parse exit {p.returncode}: {p.stderr[-200:]!r}"]
    try:
        got = json.loads(p.stdout)
    except ValueError:
        return [f"rust parse stdout is not JSON: {p.stdout[:100]!r}"]
    if problems := _verdict_diff(ref, got):
        return problems
    if ref["status"] == "fatal":
        return [] if p.returncode == 1 else [f"fatal but exit {p.returncode}"]
    # write agrees, and parse-write-parse is stable (both codecs)
    (tmp / "m.json").write_text(json.dumps(ref["model"]), encoding="utf-8")
    w = _rust(exe, ["write", "m.json"], tmp)
    if w.returncode != 0:
        return [f"rust write exit {w.returncode}: {w.stderr[-200:]!r}"]
    ref_w = codec.write(ref["model"])
    if w.stdout != ref_w:
        return ["write output differs from reference"]
    again = codec.parse(ref_w).as_dict()
    # MISSING-HEADER: the writer cannot invent a missing title/artist/audio, so the re-parse
    # repeats those (and only those) warnings.
    keep = {r["code"] for r in ref["reasons"] if r["code"].endswith("-MISSING")}
    if again["status"] == "fatal" or {r["code"] for r in again["reasons"]} - keep:
        return [f"reference re-parse of written file: {again['status']} {again['reasons'][:2]}"]
    (tmp / "w.txt").write_bytes(w.stdout)
    p2 = json.loads(_rust(exe, ["parse", "w.txt"], tmp).stdout)
    if problems := _verdict_diff(again, p2):
        return ["re-parse: " + x for x in problems]
    if not approx_equal(
        {**ref["model"], "provenance": None}, {**again["model"], "provenance": None}
    ):
        return ["parse-write-parse model not stable"]
    return []


def test_rust_matches_reference_on_seeded_mutations(rust_codec, tmp_path):
    assert len(SEEDS) >= 2000
    bad = []
    seen = set()
    skipped: dict[str, int] = {}
    for seed in SEEDS:
        name, data = make_input(seed)
        if (rule := excluded(data)) is not None:
            skipped[rule] = skipped.get(rule, 0) + 1
            continue
        probs = check_one(rust_codec, tmp_path, data)
        seen.add(codec.parse(data).status)
        if probs:
            small = _shrink(lambda c: bool(check_one(rust_codec, tmp_path, c)), data)
            bad.append(f"seed={seed} {name}: {probs} minimal input={small!r}")
            if len(bad) >= 10:
                break
    assert not bad, "\n".join(bad)
    assert sum(skipped.values()) <= len(SEEDS) // 10, skipped  # exclusions stay marginal
    assert seen == {"ok", "warning", "fatal"}, seen  # the mutations reach every verdict


def test_inputs_are_deterministic_per_seed():
    assert [make_input(s) for s in range(50)] == [make_input(s) for s in range(50)]
