# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The frozen cur-v2 / split-v2 (#371): hash pins and re-derivation without the corpus."""

import hashlib
import json

import pytest

from usn import corpus, report

FROZEN = {
    "splits/cur-v2.json": "a659d52dd0cb5de836fdaa3738322c657af9036d60e900a8ac1d6a3a50424b38",
    "splits/split-v2.json": "983cf2d8ce2e544c52bf8ac450a30ce886ae7c407d529b2ff3673e04decb7f7e",
    "manifests/corpus-v2.jsonl": "956f4916dc301720c04213a25413d0fbd074a10e787791d69aab4a3e2acf9ba1",
}
EVIDENCE = corpus.SPLIT_DIR.parent


def _load(name):
    return json.loads((corpus.SPLIT_DIR / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", FROZEN)
def test_frozen_files_are_unchanged(name):
    assert hashlib.sha256((EVIDENCE / name).read_bytes()).hexdigest() == FROZEN[name]


def test_split_v2_is_reproducible_from_the_committed_manifest():
    text = (EVIDENCE / "manifests" / "corpus-v2.jsonl").read_text(encoding="utf-8")
    rows = [json.loads(ln) for ln in text.splitlines()]
    cur, split = _load("cur-v2.json"), _load("split-v2.json")
    assert split["manifest_sha256"] == cur["manifest_sha256"] == rows[0]["full_manifest_sha256"]
    # the redacted copy drops the audio path; every DS-CUR song has audio (screening)
    recs = [r | {"audio": "redacted"} for r in rows[1:]]
    again = corpus.select_balanced_split(recs, split["seed"], set(cur["ids"]))
    assert {k: split[k] for k in again} == again
    assert set(split["ho_ids"]) | set(split["dev_ids"]) == set(cur["ids"])
    assert not set(split["ho_ids"]) & set(split["dev_ids"])


def test_self_consistency_report_on_split_v2_is_valid():
    path = report.REPORT_DIR / "harness-self-consistency-v2.json"
    rep = json.loads(path.read_text(encoding="utf-8"))
    assert report.check(rep) == []
    assert rep["stamps"]["split_version"] == "split-v2"
    n = len(_load("split-v2.json")["dev_ids"])
    assert {e["kpi"] for e in rep["kpis"]} == {"SP-K1", "SP-K2", "SP-K3", "SP-K4"}
    assert all((e["split"], e["n"], e["estimate"]) == ("dev", n, 1.0) for e in rep["kpis"])
