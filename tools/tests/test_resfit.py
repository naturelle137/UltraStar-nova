# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn.resfit import evaluate, gpu_busy


def record(tmp_path, name, peak=85, kills=0, lc="LC-0", wall=10, **changes):
    rec = {
        "profile": "test",
        "lc": lc,
        "quota_percent": 200,
        "valid": True,
        "scope_samples": 2,
        "hygiene": {"ok": True},
        "violations": [],
        "scope": {
            "memory_peak": peak,
            "oom_kill": kills,
            "product_wall_s": wall,
            "cpu_usage_s": 8,
            "nr_throttled": 2,
        },
        "scope_live": {},
    }
    rec.update(changes)
    (tmp_path / name).write_text(json.dumps(rec))
    return {"record": name, "memory_max_bytes": 100, "song_id": name, "audio_s": 1}


def test_ram_rtf_and_exclusions(tmp_path):
    runs = [record(tmp_path, str(i), wall=14) for i in range(20)]
    runs += [
        record(tmp_path, "dirty", peak=999, hygiene={"ok": False}),
        record(tmp_path, "escaped", peak=999, violations=[{"pid": 42, "reason": "outside_scope"}]),
    ]
    result = evaluate({"runs": runs}, tmp_path)
    group = result["groups"][0]
    assert group["memory_peak_bytes"] == 85
    assert group["tl_k8"]["ram_f"] and group["tl_k8"]["ram_q"]
    assert group["sp_k8"]["p90"] == 14 and group["sp_k8"]["f"] is True
    assert len(result["excluded"]) == 2 and "PID 42" in result["excluded"][1]["reasons"][0]
    runs[0] = record(tmp_path, "0", peak=100, kills=1, wall=16)
    runs[1] = record(tmp_path, "1", wall=16)
    runs[2] = record(tmp_path, "2", wall=16)
    group = evaluate({"runs": runs}, tmp_path)["groups"][0]
    assert not group["tl_k8"]["ram_f"] and not group["tl_k8"]["ram_q"]
    assert group["sp_k8"]["p90"] == 16 and group["sp_k8"]["f"] is False


def test_storage_ledger_missing_and_gpu(tmp_path):
    item = record(tmp_path, "run", lc="LC-1")
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "artifacts" / "a").write_bytes(b"12345")
    item.update(
        artifact_dir="artifacts",
        source_bytes=10,
        ballast_cpu_s=3,
        fdinfo=[
            {"time_s": 0, "engines_ns": {"render": 0}},
            {"time_s": 2, "engines_ns": {"render": 1000000000}},
        ],
    )
    result = evaluate({"runs": [item]}, tmp_path)
    group = result["groups"][0]
    assert group["sp_k8"]["f"] is None and group["sp_k8"]["f_reason"] == "insufficient songs"
    assert group["storage"][0]["bytes_per_audio_minute"] == 300
    assert group["storage"][0]["source_ratio"] == 0.5
    assert group["igpu_engine_busy_share"] == [{"render": 0.5}]
    assert result["budget_ledger"][0]["preparation_bytes"] == 0
    assert result["budget_ledger"][0]["preparation_cpu_percent"] == 150
    assert group["sp_k8"]["q"] is None and group["tl_k8"]["storage_q"] is None
    with pytest.raises(ValueError):
        gpu_busy([{"time_s": 1, "engines_ns": {"x": 2}}, {"time_s": 2, "engines_ns": {"x": 1}}])


def test_lc2_coupling_and_scope_live(tmp_path):
    item = record(
        tmp_path, "run", lc="LC-2/MD2", scope={}, scope_live={"memory_peak": 100, "oom_kill": 1}
    )
    item.pop("audio_s")
    group = evaluate({"runs": [item]}, tmp_path)["groups"][0]
    assert group["sp_k9"]["f"] is False
    item = record(tmp_path, "run", lc="LC-2/MD2")
    group = evaluate({"runs": [item]}, tmp_path)["groups"][0]
    assert group["sp_k9"]["f"] is None


def test_oom_kill_known_only_from_unit_result(tmp_path):
    live = {"memory_peak": 50, "oom_kill": 0}  # last poll predates the kill
    item = record(tmp_path, "run", scope={}, scope_live=live, unit_result="oom-kill")
    item.pop("audio_s")
    group = evaluate({"runs": [item]}, tmp_path)["groups"][0]
    assert group["oom_kills"] >= 1
    assert group["tl_k8"]["ram_f"] is False and group["tl_k8"]["ram_q"] is False
    assert group["sp_k9"]["f"] is False and group["sp_k9"]["ram_q"] is False


def test_ballast_cpu_from_the_record(tmp_path):
    item = record(tmp_path, "run", lc="LC-1")
    path = tmp_path / "run"
    rec = json.loads(path.read_text())
    rec["scope"]["ballast_cpu_s"] = 5
    path.write_text(json.dumps(rec))
    cpu = evaluate({"runs": [item]}, tmp_path)["groups"][0]["cpu"][0]
    assert (cpu["scope_percent"], cpu["product_percent"]) == (80, 30)
