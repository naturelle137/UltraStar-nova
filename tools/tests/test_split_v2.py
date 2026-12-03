# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The frozen cur-v2 / split-v2 (#371): hash pins and re-derivation without the corpus."""

import hashlib
import json

import pytest

from usn import corpus

FROZEN = {
    "splits/cur-v2.json": "3c9d9484b10073d4f54e07652c02938956abc62fe263eec6558ef88bb8e05e83",
    "splits/split-v2.json": "114f9858e039274e5995606c1a5cf01c86ecfff44d4bf1ca0826eb65727f5a70",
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
