# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Differential test: Rust core corrections vs. ``usn.correct`` on seeded edit sequences (ML-C15).

Each seed makes one op sequence (create offset/gap/tempo/import incl. invalid values and edited
exports, apply to other stamp/song/format, tamper, undo, export) over a synthetic suite base
model. Reference (``corrconf.run_ops``) and the Rust ``usn-corrections`` CLI must agree on every
result: corrected model, refusal and reason code. A failure names the seed and the request.

Not generated (reference questions, listed in the PR): integers beyond i64 in an edited export
(the reference uses unbounded ints, the Rust model i64; same range rule as the codec diff test)
and malformed model text or unknown aliases in an op (``corrconf.run_ops`` raises instead of a
refusal code; the suite never sends them).
"""

import json
import math
import random
import shutil
import subprocess

import pytest

from usn import corrconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "corrections"
SEEDS = range(1500)  # one sequence per seed; the seed alone reproduces it
MODELS = ["base", "base", "duet", "no-grid", "tiny-beat", "bad-schema", "no-stamp"]
VALUES = [
    0, 1, -1, 0.5, -0.5, 0.25, 2, 0.001, 1e-9, 2.5, -2.5, 3, 100, 1e9, 1e300, -1e300, 1e-320,
    True, False, None, "1", "x", "", [1], {"a": 1},
]  # fmt: skip
TIMEOUT_S = 20


@pytest.fixture(scope="module")
def rust_corrections(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-corrections-diff-target")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", str(CRATE / "Cargo.toml"),
         "--target-dir", str(target)],
        capture_output=True, text=True,
    )  # fmt: skip
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-corrections")


def _model_text(name: str) -> str:
    return (corrconf.MODELS_DIR / f"{name}.json").read_text(encoding="utf-8")


def _mutate_export(r: random.Random, text: str) -> str:
    ls = text.split("\n")
    for _ in range(r.randrange(1, 4)):
        idx = [i for i, ln in enumerate(ls) if ln[:1] in ":*FRG-"]
        how = r.randrange(8)
        if how == 0 and idx:  # lyric
            p = ls[(i := r.choice(idx))].split(" ")
            p[-1] = r.choice(["ta", "", "x y", "ä"])
            ls[i] = " ".join(p)
        elif how in (1, 2, 3) and idx:  # start / length / pitch
            p = ls[(i := r.choice(idx))].split(" ")
            k = r.randrange(1, len(p)) if len(p) > 1 else 0
            p[k] = r.choice([str(r.randrange(-5, 40)), "x", "1.5", "2147483648"])
            ls[i] = " ".join(p)
        elif how == 4 and idx:  # delete / duplicate
            i = r.choice(idx)
            if r.randrange(2):
                del ls[i]
            else:
                ls.insert(i, ls[i])
        elif how == 5:  # header
            hs = [i for i, ln in enumerate(ls) if ln.startswith("#")]
            if hs:
                i = r.choice(hs)
                tag = ls[i].split(":")[0]
                ls[i] = tag + ":" + r.choice(["130", "0", "-1", "x", "", "500", "1e9", "60"])
        elif how == 6 and idx:  # note kind
            i = r.choice(idx)
            ls[i] = r.choice(":*FRG-") + ls[i][1:]
        else:  # voice marker
            ls.insert(r.randrange(len(ls) + 1), r.choice(["P1", "P2", "P3", "E"]))
    return "\n".join(ls)


def _export_text(model: str) -> str:
    res = corrconf.run_ops(model, corrconf.SONG, [{"op": "export"}])[0]
    return res["ok"]["text"] if "ok" in res else "#TITLE:T\nE\n"


def make_request(seed: int) -> dict:
    r = random.Random(f"usn-corrections-diff:{seed}")
    name = r.choice(MODELS)
    model, song = _model_text(name), corrconf.SONG
    export = _export_text(model)
    ops, names = [], []
    for _ in range(r.randrange(2, 7)):
        kind = r.choice(["create"] * 4 + ["apply", "apply", "undo", "export", "base"])
        if kind in ("apply", "undo") and not names:
            kind = "create"  # the reference has no defined result for an unknown alias
        alias = r.choice(names) if names else ""
        if kind == "create":
            operation = r.choice(["offset", "gap", "tempo", "import", "import", "scale", ""])
            op = {"op": "create", "operation": operation, "as": f"c{len(names)}"}
            if operation == "import":
                op["edited"] = (
                    _mutate_export(r, export) if r.randrange(8) else r.choice(["", "x\n", "E\n"])
                )
            elif r.randrange(10):
                op["value"] = r.choice(VALUES)
            names.append(op["as"])
        elif kind in ("apply", "undo"):
            op = {"op": kind, "correction": alias}
            how = r.randrange(7)
            if how == 0:
                op["tamper"] = "manual_intervention"
            elif how == 1:
                op["song"] = "other song\n"
            elif how == 2:
                m = json.loads(model)
                if isinstance(m.get("provenance"), dict):
                    m["provenance"]["stamp"] = "prep-v2"
                op["model"] = json.dumps(m, indent=1, ensure_ascii=False) + "\n"
            elif how == 3:
                op["model"] = json.dumps(json.loads(model), separators=(",", ":")) + "\n"
            elif how == 4:
                op["model"] = _model_text("duet")
        else:
            op = {"op": kind}
        ops.append(op)
    # an apply/undo of an alias whose create was refused has no defined reference result
    creates = [op for op in ops if op["op"] == "create"]
    made = {
        op["as"]
        for op, res in zip(creates, corrconf.run_ops(model, song, creates), strict=True)
        if "ok" in res
    }
    ops = [op for op in ops if "correction" not in op or op["correction"] in made]
    return {"model": model, "song": song, "ops": ops}


# --- comparison -------------------------------------------------------------------------


def agree(ref, got) -> bool:
    """Equal; floats within the suite tolerance (non-finite only equal to itself)."""
    if isinstance(ref, bool) or isinstance(got, bool) or ref is None or got is None:
        return ref is got
    if isinstance(ref, (int, float)):
        if not isinstance(got, (int, float)):
            return False
        if not (math.isfinite(ref) and math.isfinite(got)):
            return ref == got
        return abs(ref - got) <= corrconf.TOLERANCE
    if isinstance(ref, list):
        return (
            isinstance(got, list)
            and len(ref) == len(got)
            and all(agree(a, b) for a, b in zip(ref, got, strict=True))
        )
    if isinstance(ref, dict):
        return (
            isinstance(got, dict)
            and ref.keys() == got.keys()
            and all(agree(v, got[k]) for k, v in ref.items())
        )
    return ref == got


def first_difference(ref: list, got) -> str | None:
    if not isinstance(got, list) or len(got) != len(ref):
        return f"result count: ref={len(ref)} rust={got!r}"[:300]
    for i, (a, b) in enumerate(zip(ref, got, strict=True)):
        if not agree(a, b):
            return f"op {i}: ref={a!r} rust={b!r}"[:600]
    return None


def reference(req: dict) -> list:
    return json.loads(json.dumps(corrconf.run_ops(req["model"], req["song"], req["ops"])))


def check_one(exe: str, req: dict) -> str | None:
    p = subprocess.run(
        [exe], input=json.dumps(req, ensure_ascii=False), capture_output=True, text=True,
        timeout=TIMEOUT_S,
    )  # fmt: skip
    if p.returncode != 0:
        return f"rust exit {p.returncode}: {p.stderr[-200:]!r}"
    try:
        got = json.loads(p.stdout)["results"]
    except (ValueError, KeyError, TypeError):
        return f"rust stdout is not a results object: {p.stdout[:100]!r}"
    return first_difference(reference(req), got)


def test_rust_matches_reference_on_seeded_edit_sequences(rust_corrections):
    assert len(SEEDS) >= 1000
    bad, refused, accepted = [], set(), 0
    for seed in SEEDS:
        req = make_request(seed)
        for res in reference(req):
            if "error" in res:
                refused.add(res["error"])
            else:
                accepted += 1
        if problem := check_one(rust_corrections, req):
            ops = json.dumps(req["ops"], ensure_ascii=False)[:800]
            bad.append(f"seed={seed}: {problem}\n  ops={ops}")
            if len(bad) >= 5:
                break
    assert not bad, "\n".join(bad)
    assert accepted > 1000 and len(refused) >= 8, (accepted, sorted(refused))  # reaches both


def test_comparison_detects_a_mutated_result():
    ref = reference(make_request(0))
    assert first_difference(ref, ref) is None
    mutated = json.loads(json.dumps(ref))
    mutated[0] = {"error": "RC-COR-MUTATED"} if "ok" in mutated[0] else {"ok": None}
    assert first_difference(ref, mutated) is not None
    assert first_difference(ref, ref[:-1]) is not None


def test_requests_are_deterministic_per_seed():
    assert [make_request(s) for s in range(50)] == [make_request(s) for s in range(50)]
