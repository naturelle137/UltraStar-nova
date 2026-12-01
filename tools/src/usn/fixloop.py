# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Correction and re-import round trip (SP-A4.3, SP-A4.4, KPI-G20 tooling part; prototype).

Run python -m usn.fixloop --help. Chain on a synthetic song (no corpus, no media): clean model
-> usn.degrade injects a known error (offset, pitch, jitter) or a tempo error -> the degraded
model is the "prepared song" -> usn.correct adjusts it (offset, gap, tempo) or the .txt export
is edited and re-imported -> usn.scoring scores the same perfect take (DS-SYN, rendered from
the clean song) before and after. One record per song: score_clean, score_before,
score_after, edited notes by category (usn.correct.changes between the exported baselines),
manual_intervention (true exactly when a correction was applied) and the correction
identity. undo() returns the original model bytes and the original record. The usn.autoplay
line of a corrected song always carries manual_intervention true, so it never counts as
automatically playable (listed under "manual"). Output only under USN_WORK_DIR.

Rejected edits (stale base model, codec warning, notes outside the song) raise
usn.correct.CorrectionError before anything is built: prepared song, score and record
stay unchanged.

Prototype assumptions, not decisions: (1) the correction value is derived from the known
injected error (the editor knows the right value); pitch and jitter errors are fixed by
re-importing a .txt edit that restores the clean notes. (2) A re-import without any change is
still a correction applied: manual_intervention true, all change counts 0, score unchanged.
(3) The song file whose bytes identify the source is the clean classic export. (4) Variant
V0, stratum "synthetic", verdict playable, artefacts_complete true, sp_k6s = score_after /
score_clean (null when score_clean is 0), sp_k4_line null (not measured here). (5) Tempo
error = usn.correct tempo factor 1.25 (injected) undone with its inverse. (6) First voice
only. Jitter above about one beat is not offered: its quantised .txt export overlaps
and the codec warning rejects the baseline. Injected pitches are cast to integers (degrade yields
floats the .txt export rejects). No threshold, no maturity credit, no VM-10 use.
"""

import argparse
import copy
import json
import sys
from pathlib import Path

from usn import autoplay, correct, degrade, fixtures, scoring, scoring_suite
from usn.paths import PathError, resolve

SCHEMA = "usn.fixloop-record/0"
TEMPO_ERROR = 1.25  # assumption 5
FIXES = ("offset", "gap", "tempo", "import")
INJECTORS = (*degrade.INJECTORS, "tempo")
EDIT_FIX = {"pitch": "import", "jitter": "import", "offset": "offset", "tempo": "tempo"}


def _dump(model):
    return (json.dumps(model, indent=2, ensure_ascii=False) + "\n").encode()


def _score(model, track):
    return scoring.score(model, track)["total"]


def inject(clean, name, level, seed=1):
    """Degraded copy of `clean` with a nonempty stamp (usn.correct binds the stamp)."""
    if name == "tempo":
        out = correct.adjust(clean, "tempo", level)
        out["provenance"]["stamp"] = degrade.STAMP
        return out
    if name not in degrade.INJECTORS:
        raise correct.CorrectionError("RC-FIX-INJECTOR")
    out = degrade.INJECTORS[name](clean, level, seed)
    for v in out["voices"]:  # degrade.pitch_errors yields floats; the .txt codec needs integers
        for line in v["lines"]:
            for n in line["notes"]:
                n["pitch"] = int(n["pitch"])
    return out


def prepare(clean, name, level, seed=1):
    """The prepared (wrongly) song: base bytes, source bytes, perfect take, record before."""
    degraded = inject(clean, name, level, seed)
    track = scoring.load_track(scoring_suite.render_track(fixtures.synth(clean, "perfect")[1]))
    base, song = _dump(degraded), correct.export(clean)
    record = {
        "schema": SCHEMA,
        "injector": name,
        "level": level,
        "score_clean": _score(clean, track),
        "score_before": _score(degraded, track),
        "score_after": None,
        "changes": None,
        "manual_intervention": False,
        "identity": correct.identity(base, song)[1],
    }
    return {"clean": clean, "base": base, "song": song, "track": track, "record": record}


def fix(prep, operation, value=None, edited=None, base=None):
    """Apply one correction; returns (corrected model, record after). `prep` is never mutated.

    `base` overrides the model bytes the correction is applied against (stale-base check)."""
    if operation not in FIXES:
        raise correct.CorrectionError("RC-FIX-OPERATION")
    correction = correct.create(prep["base"], prep["song"], operation, value, edited)
    model = correct.apply(base if base is not None else prep["base"], prep["song"], correction)
    before = correct.imported(correct.export(json.loads(prep["base"])))
    changes = correct.changes(before, correct.imported(correct.export(model)))
    record = copy.deepcopy(prep["record"])
    record.update(
        score_after=_score(model, prep["track"]),
        changes=changes,
        manual_intervention=correction["manual_intervention"],
    )
    return model, record


def undo(prep):
    """Original model bytes and original record."""
    return prep["base"], copy.deepcopy(prep["record"])


def fix_for(prep):
    """(operation, value, edited) that removes the injected error of `prep`."""
    r, name = prep["record"], prep["record"]["injector"]
    clean = prep["clean"]
    if EDIT_FIX[name] == "import":
        return "import", None, correct.export(clean)
    if name == "offset":
        return "offset", -r["level"] / 1000, None
    return "tempo", 1 / r["level"], None


def autoplay_line(record, song="synthetic-1"):
    ratio = record["score_after"] if record["score_after"] is not None else record["score_before"]
    k6s = ratio / record["score_clean"] if record["score_clean"] else None
    return (
        json.dumps(
            {
                "song": song,
                "variant": "V0",
                "stratum": "synthetic",
                "verdict": "playable",
                "artefacts_complete": True,
                "manual_intervention": record["manual_intervention"],
                "sp_k6s": k6s,
                "sp_k4_line": None,
            }
        )
        + "\n"
    )


def run(name, level, seed=fixtures.DEFAULT_SEED):
    clean = degrade.default_models(seed, 1)[0]
    clean["provenance"]["stamp"] = clean["provenance"]["stamp"] or "fixloop-clean"
    prep = prepare(clean, name, level, seed)
    _, record = fix(prep, *fix_for(prep))
    record["autoplay"] = autoplay.compute(autoplay_line(record))["variants"]["V0"]["lists"]
    return record


def main(argv=None):
    p = argparse.ArgumentParser(prog="usn.fixloop", description=__doc__.split("\n")[0])
    p.add_argument("injector", choices=INJECTORS)
    p.add_argument("level", type=float, help="ms (offset, jitter sigma), % (pitch), factor (tempo)")
    p.add_argument("output", type=Path, help="new record file under USN_WORK_DIR")
    p.add_argument("--seed", type=int, default=fixtures.DEFAULT_SEED)
    a = p.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        out = a.output.resolve()
        if not out.is_relative_to(work) or out == work:
            correct.fail("RC-COR-OUTPUT-PATH")
        text = json.dumps(run(a.injector, a.level, a.seed), indent=2) + "\n"
        with out.open("xb") as f:
            f.write(text.encode())
        print(text, end="")
    except (ValueError, OSError, KeyError, PathError, scoring.ScoreError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
