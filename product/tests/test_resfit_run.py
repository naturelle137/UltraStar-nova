# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers of the TL-K8 harness (`resfit_run.py`, WP-M3-05). Synthetic data only."""

import json
import wave

import resfit_run as r

FDINFO = """pos:\t0
drm-driver:\ti915
drm-pdev:\t0000:00:02.0
drm-client-id:\t{client}
drm-engine-render:\t{render} ns
drm-engine-capacity-video:\t2
drm-total-system0:\t12 KiB
"""


def test_fdinfo_of_a_drm_descriptor():
    client, engines = r.parse_fdinfo(FDINFO.format(client=7, render=5000))
    assert client == ("0000:00:02.0", "7")
    assert engines == {"render": 5000}
    assert r.parse_fdinfo("pos:\t0\nflags:\t02\n") is None


def test_engine_time_counts_each_client_once_and_keeps_closed_ones():
    def info(client, ns):
        return r.parse_fdinfo(FDINFO.format(client=client, render=ns))

    e = r.EngineTime()
    e.add([info(1, 100), info(1, 100)])  # first sight: nothing counted yet, duplicate descriptor
    e.add([info(1, 160), info(1, 160), info(2, 1000)])
    assert e.total == {"render": 60}
    e.add([info(2, 1030)])  # client 1 closed: its 60 ns stay
    assert e.total == {"render": 90}
    assert e.pdevs == {"0000:00:02.0"}


def test_plan_is_longest_first_and_resumes():
    songs = [{"id": i, "audio_duration_s": d} for i, d in (("a", 100), ("b", 300), ("c", 200))]
    assert [[s["id"] for s in c] for c in r.plan(songs, set(), 2)] == [["b", "c"], ["a"]]
    assert [[s["id"] for s in c] for c in r.plan(songs, {"b"}, 2)] == [["c", "a"]]


def chunk_record(tmp_path, n, valid, songs):
    path = tmp_path / f"{n}.json"
    path.write_text(json.dumps({
        "profile": "rc-sim/test", "lc": "LC-1", "quota_percent": 200, "valid": valid,
        "scope_samples": 5, "hygiene": {"ok": valid}, "violations": [], "scope_live": {},
        "scope": {"memory_peak": n * 2**30, "oom_kill": 0, "product_wall_s": 100,
                  "cpu_usage_s": 180, "ballast_cpu_s": 90},
    }))
    return {"chunk": n, "run_id": str(n), "record": str(path), "valid": valid, "commit": "abc",
            "songs": songs, "hygiene": {"host_nonscope_pct": 1, "group_nonscope_pct": 2}}


def test_summary_ignores_invalid_chunks_and_takes_playback_cpu(tmp_path):
    songs = [{"id": "long", "audio_duration_s": 300}, {"id": "short", "audio_duration_s": 100}]
    full = {"id": "long", "full": True, "scored": True, "mic_frames": 9, "cpu_percent": 42.0}
    silent = full | {"id": "short", "mic_frames": None}
    chunks = [
        chunk_record(tmp_path, 1, True, [full, silent]),
        chunk_record(tmp_path, 11, False, [full | {"id": "short", "cpu_percent": 99.0}]),
    ]
    assert r.done_songs(chunks) == {"long"}
    out = r.summarize(chunks, songs)
    assert (out["songs_played_full"], out["longest_played"], out["chunks_valid"]) == (1, True, 1)
    group = out["resfit"]["groups"][0]
    assert [c["group_nonscope_pct"] for c in out["per_chunk"]] == [2, 2]
    assert group["memory_peak_bytes"] == 2**30
    assert group["tl_k8"] == {"ram_f": True, "ram_q": True, "storage_q": None}
    ledger = out["resfit"]["budget_ledger"][0]
    assert ledger["runtime_cpu_percent"] == 42.0 and ledger["preparation_cpu_percent"] == 158.0


def test_tone_covers_the_requested_length(tmp_path):
    with wave.open(str(r.tone_wav(tmp_path / "t.wav", 2.2))) as w:
        assert w.getnframes() / w.getframerate() == 2.5


def test_footprint_counts_the_bundle_once(tmp_path):
    godot = tmp_path / "godot"
    (godot / "bin/usn-prep-env").mkdir(parents=True)
    for name, size in (("main.gd", 3), ("bin/libusn_gdext.so", 5), ("bin/usn-prep", 2),
                       ("bin/usn-prep-env/py", 7)):
        (godot / name).write_bytes(b"x" * size)
    engine = tmp_path / "engine"
    engine.write_bytes(b"x" * 11)
    got = r.footprint(godot, engine)
    assert got == {"engine_binary": 11, "game_core_library": 5, "game_project": 3,
                   "preparation_environment": 9, "total": 28}
