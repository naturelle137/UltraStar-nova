# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Highscores of corrected and uncorrected song versions kept apart (DR-IF08, ML-C4, SP-A4.3,
SP-A4.4 tooling part; prototype, no maturity credit).

Run ``python -m usn.corrscore`` for a seeded self-check (writes only below USN_WORK_DIR). Tooling
only: no product-stack choice (DR-AD01), no corpus, no media, no measured run, no new dependency.

Gap closed: ``usn.autoloop`` A-4 identifies a song by its WAV hash only, so a ``usn.correct``
adjustment (offset, gap, tempo, note re-import) would rank against the uncorrected version.
``identity(audio, model)`` is a 64-hex scoring identity: SHA-256 over the audio bytes' hash and
the canonical scoring-relevant model content. ``VersionedScores`` passes it as ``song_hash`` to the
existing ``usn.highscores.HighscoreStore`` (reused unchanged), whose ``(song_hash, rule_version)``
groups then never mix versions or rule versions. Undo returns the earlier model, hence the same
identity and its scores. Older versions stay stored; ``other_versions`` lists them, never deleting
or converting a score.

Prototype assumptions (choices the specs leave open):
- C-1 Scoring-relevant content = what ``usn.scoring`` reads: timing bpm, beat_s, gap_s; segments
  (start_s, end_s); per voice id, line structure and per note start_s, duration_s, pitch, kind.
  Not relevant: metadata, media, provenance, syllable text, confidence, other timing fields.
- C-2 Times are rounded to 1e-4 s (0.1 ms), so float noise from adjust round trips and the
  quantised ``usn.correct.export``/``imported`` round trip keep the identity. A real edit below
  0.1 ms is not seen. Pitch is compared as given.
- C-3 Audio is identified by its bytes (SHA-256), as in autoloop A-4.
- C-4 The audio hash to identity mapping lives in a sidecar ``<store>.versions`` (JSON, written
  atomically, written before the score is submitted so a score never lacks its audio link).
  An unreadable sidecar raises ``StoreError("VERSIONS_DAMAGED")``; it is never modified.
- C-5 "Wherever KPI-16 keeps the scoring-relevant data" is taken as the classic .txt export, which
  keeps notes, pitch, kind, bpm and gap; segments are retained by ``usn.correct`` import.
- C-6 The brute-force reference keeps plain lists of entries per (audio, content, rule) and
  re-derives rankings by sorting; it shares only ``scoring_content`` with the implementation.
"""

import copy
import hashlib
import json
import os
import random
import sys
import tempfile
from pathlib import Path

from usn import correct, degrade, fixtures, highscores
from usn.highscores import StoreError
from usn.paths import resolve

ROUND = 4  # C-2


def _t(x):
    return None if x is None else round(x, ROUND) + 0.0  # + 0.0 folds -0.0


def scoring_content(model):
    """Canonical scoring-relevant content of a song model (C-1)."""
    t = model["timing"]
    return {
        "timing": [_t(t["bpm"]), _t(t["beat_s"]), _t(t["gap_s"])],
        "segments": [[_t(s["start_s"]), _t(s["end_s"])] for s in model["segments"]],
        "voices": [
            [
                v["id"],
                [
                    [
                        [_t(n["start_s"]), _t(n["duration_s"]), n["pitch"], n["kind"]]
                        for n in ln["notes"]
                    ]
                    for ln in v["lines"]
                ],
            ]
            for v in model["voices"]
        ],
    }


def identity(audio, model):
    """64-hex scoring identity of an audio file (bytes) and a song model."""
    blob = json.dumps(
        [hashlib.sha256(audio).hexdigest(), scoring_content(model)], sort_keys=True
    ).encode()
    return hashlib.sha256(blob).hexdigest()


class VersionedScores:
    def __init__(self, path, known_rules=("0",)):
        self.store = highscores.HighscoreStore(path, known_rules)
        self.index_path = Path(path).with_name(Path(path).name + ".versions")
        self.index = {}
        if self.index_path.exists():
            try:
                self.index = json.loads(self.index_path.read_text(encoding="utf-8"))
                assert isinstance(self.index, dict)
            except (OSError, ValueError, AssertionError):
                raise StoreError("VERSIONS_DAMAGED", str(self.index_path)) from None

    def _register(self, ident, audio):
        if ident in self.index:
            return
        index = {**self.index, ident: hashlib.sha256(audio).hexdigest()}
        tmp = self.index_path.with_name(self.index_path.name + ".tmp")
        tmp.write_text(json.dumps(index, sort_keys=True), encoding="utf-8")
        with open(tmp, "rb") as f:
            os.fsync(f.fileno())
        os.replace(tmp, self.index_path)
        self.index = index

    def submit(self, audio, model, **fields):
        ident = identity(audio, model)
        self._register(ident, audio)
        return self.store.submit(song_hash=ident, **fields)

    def ranking(self, audio, model, rule_version):
        return self.store.ranking(identity(audio, model), rule_version)

    def personal_best(self, audio, model, player, rule_version):
        return self.store.personal_best(identity(audio, model), player, rule_version)

    def other_versions(self, audio, model):
        """Entries of this audio under another identity, as ``{identity: [Entry, ...]}``."""
        own, sha = identity(audio, model), hashlib.sha256(audio).hexdigest()
        out = {}
        for e in sorted(self.store.entries.values(), key=lambda e: e.order_key):
            if e.song_hash != own and self.index.get(e.song_hash) == sha:
                out.setdefault(e.song_hash, []).append(e)
        return out


# ---- brute-force reference check on seeded operation sequences ----


def _ref_ranking(ref, audio, model, rule):
    want = (audio, scoring_content(model), rule)
    rows = [f for key, f in ref if key == want]
    return [
        f["performance_id"]
        for f in sorted(rows, key=lambda f: (-f["score"], f["timestamp"], f["performance_id"]))
    ]


def check_sequences(seed, steps, workdir):
    """Seeded operations (adjust, metadata edit, export/import, undo, submit) against a plain-list
    reference; raises AssertionError on the first divergence. Returns the number of versions."""
    rng = random.Random(seed)
    audio = b"RIFF-synthetic-" + seed.to_bytes(4, "big")
    model = degrade.default_models(fixtures.DEFAULT_SEED, 1)[0]
    stack, ref, n = [], [], 0
    vs = VersionedScores(Path(workdir) / f"seq-{seed}.json", ("0", "1"))
    for _ in range(steps):
        op = rng.choice(["offset", "gap", "tempo", "undo", "meta", "trip", "submit", "submit"])
        if op in ("offset", "gap", "tempo", "trip"):
            try:
                if op == "trip":
                    new = correct.imported(correct.export(model))
                else:
                    value = {
                        "offset": rng.choice([-0.1, 0.1, 0.25]),
                        "tempo": rng.choice([0.8, 1.25]),
                        "gap": model["timing"]["gap_s"] + rng.choice([-0.05, 0.1]),
                    }[op]
                    new = correct.adjust(model, op, value)
            except correct.CorrectionError:
                continue
            stack.append(model)
            model = new
        elif op == "undo" and stack:
            model = stack.pop()
        elif op == "meta":
            model = copy.deepcopy(model)
            model["metadata"]["title"] = f"t{rng.random()}"
            before = identity(audio, model)
            assert before == identity(audio, {**model, "metadata": {}}), "metadata changed identity"
        elif op == "submit":
            n += 1
            rule = rng.choice(["0", "1"])
            f = dict(
                performance_id=f"p{n}",
                player=rng.choice(["Ann", "Ben"]),
                score=rng.randrange(0, 10001, 500),
                rule_version="0" if rule == "0" else "1",
                excluded_share=0,
                timestamp=1000 + rng.randrange(5),
            )
            assert vs.submit(audio, model, **f).code == "STORED"
            ref.append(((audio, scoring_content(model), rule), f))
        want = _ref_ranking(ref, audio, model, "0"), _ref_ranking(ref, audio, model, "1")
        got = tuple([e.performance_id for e in vs.ranking(audio, model, r)] for r in ("0", "1"))
        assert got == want, f"ranking diverged after {op}: {got} != {want}"
        for r in ("0", "1"):
            for player in ("Ann", "Ben"):
                rows = [e for e in vs.ranking(audio, model, r) if e.player == player]
                pb = vs.personal_best(audio, model, player, r)
                assert (pb is None and not rows) or pb == rows[0], "personal best mixed versions"
        # nothing ever deleted: every submitted entry is stored, under its own version
        assert len(vs.store.entries) == len(ref)
        listed = sum(len(v) for v in vs.other_versions(audio, model).values())
        mine = sum(len(r) for r in want)
        assert listed + mine == len(ref), "other versions not listed"
    return len(set(vs.index))


def main():
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        versions = sum(check_sequences(seed, 60, d) for seed in range(20))
    print(f"corrscore self-check: ok (20 seeded sequences, {versions} versions kept apart)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
