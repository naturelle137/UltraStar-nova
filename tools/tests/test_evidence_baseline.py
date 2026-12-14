# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-12 on the committed baseline (WP-M1-22): split frozen and hashed, ledger present,
residual-bias note filled. Needs no corpus: the split is re-derived from the redacted manifest."""

import hashlib
import json

import pytest

from usn import corpus, evalrun, report

FROZEN = {
    "cur-v1.json": "ed5c7d0f0262c600767eaa46ea36e8815e3f40e4f3f81ea9b860a366eb8f18fc",
    "split-v1.json": "98affc5f32c94d52e8a27fb198e75d40e3d64a139bd064ee4ae9bc9914822bb4",
}
REPORTS = sorted(report.REPORT_DIR.glob("harness-self-consistency-v1*.json"))


def _load(name):
    return json.loads((corpus.SPLIT_DIR / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", FROZEN)
def test_frozen_lists_are_unchanged(name):
    assert hashlib.sha256((corpus.SPLIT_DIR / name).read_bytes()).hexdigest() == FROZEN[name]


def test_split_is_reproducible_from_the_committed_manifest():
    manifest = corpus.SPLIT_DIR.parent / "manifests" / "corpus-v1.jsonl"
    rows = [json.loads(ln) for ln in manifest.read_text(encoding="utf-8").splitlines()]
    cur, split = _load("cur-v1.json"), _load("split-v1.json")
    assert split["manifest_sha256"] == cur["manifest_sha256"] == rows[0]["full_manifest_sha256"]
    # the redacted copy drops the audio path; every DS-CUR song has audio (screening)
    recs = [r | {"audio": "redacted"} for r in rows[1:]]
    again = corpus.select_split(recs, split["seed"], set(cur["ids"]))
    assert {k: split[k] for k in again} == again


def test_split_partitions_ds_cur():
    cur, split = _load("cur-v1.json"), _load("split-v1.json")
    ho, dev = set(split["ho_ids"]), set(split["dev_ids"])
    assert not ho & dev
    assert ho | dev == set(cur["ids"])
    assert len(ho) == corpus.ho_size(len(cur["ids"]))


def test_held_out_ledger_present_and_well_formed():
    assert evalrun.LEDGER.is_file()
    rows = evalrun.read_ledger()
    assert all(r["kind"] in ("entry", "run", "declaration") for r in rows)
    assert all(
        {"date", "kpi", "purpose", "ref", "split_version"} <= r.keys()
        for r in rows
        if r["kind"] == "declaration"
    )


def test_self_consistency_reports_are_valid_and_filled():
    assert REPORTS
    for path in REPORTS:
        rep = json.loads(path.read_text(encoding="utf-8"))
        assert report.check(rep) == []
        assert all(e["split"] == "dev" and e["estimate"] == 1.0 for e in rep["kpis"])
