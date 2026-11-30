# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song model v0 schema/invariants and the codec conformance suite (WP-M1-09)."""

import copy
import filecmp
import json
import sys
from pathlib import Path

import pytest

from usn import codec, fixtures, songmodel
from usn import conformance as cf

CASES = sorted(d for d in cf.CASES_DIR.iterdir() if d.is_dir())
EXPECTED_MODELS = sorted(cf.CASES_DIR.glob("*/expected.json"))
STUB = [sys.executable, str(Path(__file__).with_name("stub_codec.py"))]
REFERENCE = [sys.executable, "-m", "usn.codec"]


def _model(name: str = "duet") -> dict:
    return json.loads((cf.CASES_DIR / name / "expected.json").read_text())


# --- schema + invariants -----------------------------------------------------------------


@pytest.mark.parametrize("path", EXPECTED_MODELS, ids=lambda p: p.parent.name)
def test_schema_validates_every_expected_json(path):
    assert songmodel.verify_model(json.loads(path.read_text())) == []


def test_schema_rejects_bad_models():
    good = _model()
    bad_missing = {k: v for k, v in good.items() if k != "timing"}
    bad_extra = {**good, "surprise": 1}
    bad_kind = copy.deepcopy(good)
    bad_kind["voices"][0]["lines"][0]["notes"][0]["kind"] = "yodel"
    bad_type = copy.deepcopy(good)
    bad_type["voices"][0]["lines"][0]["notes"][0]["pitch"] = "C4"
    bad_dur = copy.deepcopy(good)
    bad_dur["voices"][0]["lines"][0]["notes"][0]["duration_s"] = 0
    for m in (bad_missing, bad_extra, bad_kind, bad_type, bad_dur):
        assert songmodel.validate_schema(m)


def test_invariant_list_in_schema_matches_code():
    listed = [i["id"] for i in songmodel.load_schema()["x-usn-invariants"]]
    assert listed == list(songmodel.INVARIANTS)


def _mutate(name: str, fn) -> dict:
    m = copy.deepcopy(_model())
    fn(m)
    return m


def test_each_invariant_is_detected():
    first = lambda m: m["voices"][0]["lines"][0]["notes"]  # noqa: E731
    cases = {
        "INV-ORDER": lambda m: first(m)[1].update(start_s=first(m)[0]["start_s"] - 1),
        "INV-NO-OVERLAP": lambda m: first(m)[0].update(duration_s=100.0),
        "INV-NFC": lambda m: first(m)[0].update(text="ü"),
        "INV-CLASSIC-GRID": lambda m: first(m)[0].update(start_beat=None),
        "INV-VOICE-IDS": lambda m: m["voices"][1].update(id="P1"),
    }
    for inv, fn in cases.items():
        assert inv in songmodel.check_invariants(_mutate(inv, fn)), inv
    zero = _mutate("INV-DURATION", lambda m: first(m)[0].update(duration_s=0.0))
    assert "INV-DURATION" in songmodel.check_invariants(zero)
    assert songmodel.check_invariants(_model()) == []


# --- catalogues and cases ----------------------------------------------------------------


def test_every_variant_class_has_catalogue_entry_and_cases():
    entries = {e["id"]: e for e in cf.load_yaml_list(cf.CODEC_DIR / "variants.yaml")}
    for vc in fixtures.VARIANT_CLASSES:
        assert vc in entries and entries[vc]["support"] == "supported"
    for e in entries.values():
        assert e["cases"] and all((cf.CASES_DIR / c).is_dir() for c in e["cases"])
        assert e["support"] in {"supported", "flagged"}
        assert (e["support"] == "flagged") == ("reason" in e)
        if "reason" in e:
            assert e["reason"] in codec.SEVERITY


def test_reason_catalogue_matches_codec_and_cases():
    cat = {e["id"]: e for e in cf.load_yaml_list(cf.CODEC_DIR / "reason-codes.yaml")}
    assert {k: v["severity"] for k, v in cat.items()} == codec.SEVERITY
    for code, e in cat.items():
        want = json.loads((cf.CASES_DIR / e["case"] / "expected-reasons.json").read_text())
        assert code in want["reasons"] and want["status"] == e["severity"]
    for _status, reasons in fixtures.DEFECTS.values():
        assert set(reasons) <= set(cat)


def test_cases_are_in_sync_with_ds_fix_generator(tmp_path):
    cf.seed_cases(tmp_path)
    fresh = sorted(p.name for p in tmp_path.iterdir())
    assert fresh == [c.name for c in CASES]
    for name in fresh:
        for f in (tmp_path / name).iterdir():
            assert filecmp.cmp(f, cf.CASES_DIR / name / f.name, shallow=False), f"{name}/{f.name}"
        assert {f.name for f in (tmp_path / name).iterdir()} == {
            f.name for f in (cf.CASES_DIR / name).iterdir()
        }


def test_every_defect_and_variant_is_a_case():
    assert {c.name for c in CASES} == set(fixtures.VARIANT_CLASSES) | set(fixtures.DEFECTS)


# --- runner ------------------------------------------------------------------------------


def test_reference_codec_passes_conformance_suite():
    report = cf.run_codec(REFERENCE)
    assert report == {"ok": True, "cases": len(CASES), "failures": {}}


def test_runner_accepts_any_contract_implementation_stub():
    assert cf.run_codec(STUB)["ok"]


@pytest.mark.parametrize("mode", ["fatal", "garbage", "crash"])
def test_runner_rejects_broken_implementations(mode):
    report = cf.run_codec([*STUB, "--mode", mode])
    assert not report["ok"] and len(report["failures"]) == len(CASES)


def test_runner_detects_wrong_reason_and_wrong_model(tmp_path):
    cf.seed_cases(tmp_path)
    reasons = tmp_path / "invalid-bpm" / "expected-reasons.json"
    reasons.write_text(json.dumps({"status": "fatal", "reasons": ["RC-TXT-HDR-BPM-MISSING"]}))
    model = tmp_path / "duet" / "expected.json"
    m = json.loads(model.read_text())
    m["voices"][0]["lines"][0]["notes"][0]["pitch"] += 1
    model.write_text(json.dumps(m))
    failures = cf.run_codec(REFERENCE, tmp_path)["failures"]
    assert set(failures) == {"invalid-bpm", "duet"}


def test_runner_needs_exactly_one_expectation(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "input.txt").write_text("")
    assert not cf.run_codec(REFERENCE, tmp_path)["ok"]


def test_yaml_subset_loader(tmp_path):
    f = tmp_path / "a.yaml"
    f.write_text('# c\n- id: a\n  n: 3\n  l: [x, y]\n  s: "q: r"\n- id: b\n  l: []\n')
    assert cf.load_yaml_list(f) == [
        {"id": "a", "n": 3, "l": ["x", "y"], "s": "q: r"},
        {"id": "b", "l": []},
    ]
    f.write_text("key: value\n")
    with pytest.raises(ValueError):
        cf.load_yaml_list(f)


# --- KPI-16 round trip (WP-M1-11) ----------------------------------------------------------


def test_kpi16_round_trip_all_supported_variants():
    report = cf.run_roundtrip(REFERENCE)
    supported = {p.parent.name for p in EXPECTED_MODELS}
    assert report["ok"] and report["failures"] == {} and report["cases"] == len(supported)
    assert set(report["excluded"]) == {c.name for c in CASES} - supported
    assert all(report["excluded"].values())  # every exclusion carries a reason code
    for e in cf.load_yaml_list(cf.CODEC_DIR / "variants.yaml"):
        if e["support"] == "supported":
            assert set(e["cases"]) & supported, e["id"]


def test_roundtrip_runner_rejects_broken_writer(tmp_path):
    broken = tmp_path / "bad_codec.py"
    broken.write_text(
        "import sys\nfrom usn import codec\n"
        "if sys.argv[1] == 'write':\n"
        "    sys.stdout.buffer.write(codec.write(__import__('json').load(open(sys.argv[2])))"
        ".replace(b'E\\n', b''))\n"
        "else:\n    sys.exit(codec.main())\n"
    )
    report = cf.run_roundtrip([sys.executable, str(broken)])
    assert not report["ok"] and report["failures"]


def test_write_cli_rejects_invalid_model(tmp_path):
    m = tmp_path / "m.json"
    m.write_text("{}")
    assert codec.main(["write", str(m)]) == 1
    assert codec.main(["write", str(tmp_path / "missing.json")]) == 2


def test_write_derives_beats_for_non_classic_model():
    m = _model("version-modern")
    m["provenance"] |= {"origin": "auto", "stamp": "test", "source": None}
    for _, n in songmodel._notes(m):
        n["start_beat"] = n["duration_beat"] = None
    out = codec.parse(codec.write(m))
    assert out.status == "ok"
    want = [n["start_s"] for _, n in songmodel._notes(m)]
    assert [n["start_s"] for _, n in songmodel._notes(out.model)] == pytest.approx(want, abs=1e-6)
