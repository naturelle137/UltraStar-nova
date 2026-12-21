# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-lc0run: chunk plan, retry order and the final-row catalogue on recorded-shape fixtures
(WP-M5-11). The measured run (host lock, scope, product, corpus) is not run here."""

import json

from usn import lc0run, lc2run

IDS = [f"{i:02d}" + "a" * 62 for i in range(7)]


def chunk(k, eligible, complete=None, hygiene_ok=None):
    return {"chunk_index": k, "eligible": eligible,
            "complete": eligible if complete is None else complete,
            "hygiene_ok": eligible if hygiene_ok is None else hygiene_ok}  # fmt: skip


def test_chunks_take_the_gate_songs_in_order_and_cover_all_of_them_once():
    assert lc0run.chunk_songs(IDS, 0) == IDS[0:3]
    assert lc0run.chunk_songs(IDS, 2) == IDS[6:7]  # the last chunk is shorter
    assert lc0run.chunk_songs(IDS, 3) == []
    assert lc0run.n_chunks(IDS) == 3
    assert sum((lc0run.chunk_songs(IDS, k) for k in range(3)), []) == IDS


def test_order_repeats_chunks_that_did_not_count_until_the_attempts_are_used():
    assert lc0run.next_chunk(IDS, []) == 0
    assert lc0run.next_chunk(IDS, [chunk(0, True)]) == 1
    assert lc0run.next_chunk(IDS, [chunk(0, False)]) == 0
    assert lc0run.next_chunk(IDS, [chunk(0, False)] * lc0run.ATTEMPTS) == 1
    assert lc0run.next_chunk(IDS, [chunk(k, True) for k in range(3)]) is None


def test_a_song_that_stays_unprepared_on_a_valid_host_is_a_finding_not_a_retry_loop():
    bad = chunk(0, False, complete=False, hygiene_ok=True)
    assert lc0run.next_chunk(IDS, [bad]) == 0
    assert lc0run.next_chunk(IDS, [bad] * lc0run.INCOMPLETE_MAX) == 1
    busy = chunk(0, False, complete=False, hygiene_ok=False)  # a busy host is retried
    assert lc0run.next_chunk(IDS, [busy] * lc0run.INCOMPLETE_MAX) == 0


def test_final_rows_name_the_state_of_each_background_song_only():
    st = {"rows": [
        {"path": "/x/bg-1.mp3", "state": "playable", "prepared": True, "reason": None, "flags": []},
        {"path": "/x/bg-2.flac", "state": "failed", "prepared": False, "reason": "WORKER_OOM",
         "flags": ["x"]},
        {"path": "/x/other", "state": "a", "prepared": False},
    ]}  # fmt: skip
    got = lc0run.final_rows(st)
    assert set(got) == {"bg-1", "bg-2"}
    assert got["bg-2"] == {"state": "failed", "prepared": False, "reason": "WORKER_OOM",
                           "flags": ["x"]}  # fmt: skip


def test_the_inner_result_is_read_by_its_own_schema(tmp_path):
    out = tmp_path / "stdout.txt"
    out.write_text("noise\n" + json.dumps({"schema": lc0run.SCHEMA_INNER, "result": {"a": 1}}))
    assert lc2run.parse_inner(out, lc0run.SCHEMA_INNER) == {"a": 1}
    assert lc2run.parse_inner(out) is None  # not an LC-2 result
