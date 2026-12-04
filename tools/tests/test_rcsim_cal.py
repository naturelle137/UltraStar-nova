# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import bcal, rcsim_cal

LSCPU = "Architecture: x86_64\nModel name: Intel N250\nCPU(s): 4\nHostname: secret-host\n"
FREE = "      total used free\nMem:  15000 3000 9000\nSwap: 0 0 0\n"
LSBLK = (
    'TYPE="disk" SIZE="512110190592" ROTA="0" TRAN="nvme"\n'
    'TYPE="part" SIZE="1000" ROTA="0" TRAN=""\n'
    'TYPE="disk" SIZE="1000" ROTA="1" TRAN=""\n'
)
DRM = [{"node": "renderD128", "vendor": "0x8086", "device": "0x46d4", "pci": "0000:00:02.0"}]


def runner_for(**outs):
    return lambda argv: outs.get(argv[0])


def fake_workload(t):
    def w(df, sha, work, models, backend=None):
        return {"inference_wall_s": t, "kernels": [{"threads": 1, "wall_s": t / 10}]}

    return w


def make(tmp_path, name, t, monkeypatch, **kw):
    monkeypatch.setattr(bcal, "workload", fake_workload(t))
    rec = rcsim_cal.record("v0.1", tmp_path, tmp_path, runner_for(**kw), lambda: DRM)
    p = tmp_path / name
    p.write_text(json.dumps(rec))
    return p, rec


def test_record_facts_and_privacy(tmp_path, monkeypatch):
    _, rec = make(tmp_path, "a.json", 10.0, monkeypatch, lscpu=LSCPU, free=FREE, lsblk=LSBLK)
    f = rec["facts"]
    assert f["lscpu"]["Model name"] == "Intel N250" and f["lscpu"]["CPU max MHz"] == "unavailable"
    assert f["free_m"]["mem"]["total"] == 15000
    assert f["igpu"] == [{"vendor": "0x8086", "device": "0x46d4"}]
    assert f["storage"] == [
        {"type": "nvme", "transport": "nvme", "size_bytes": 512110190592},
        {"type": "hdd", "transport": "unavailable", "size_bytes": 1000},
    ]
    assert rec["schema"] == "usn.rcsim-cal/1" and rec["bcal_version"] == "v0.1"
    assert rec["profile"].startswith("rc-sim/") and rec["tool_version"]
    blob = json.dumps(rec).lower()
    assert "secret-host" not in blob and "serial" not in blob and "hostname" not in blob


def test_record_missing_values_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(bcal, "workload", fake_workload(1.0))
    rec = rcsim_cal.record("v0.1", tmp_path, tmp_path, lambda argv: None, lambda: [])
    assert rec["facts"] == {
        "lscpu": "unavailable", "free_m": "unavailable", "igpu": "unavailable",
        "storage": "unavailable",
    }  # fmt: skip


def test_compare_within_tolerance_stamp_only(tmp_path, monkeypatch):
    n, _ = make(tmp_path, "n.json", 10.5, monkeypatch)
    s, _ = make(tmp_path, "s.json", 10.0, monkeypatch)
    r = rcsim_cal.compare(n, s)
    assert r["c"] == 1.05 and r["f_core_new"] is None
    assert r["proposed_stamp"] == "rc-sim/0.1.1-calibrated" and r["calibration_evidence"] is True


def test_compare_above_tolerance_new_f_core(tmp_path, monkeypatch):
    n, _ = make(tmp_path, "n.json", 15.0, monkeypatch)
    s, rec = make(tmp_path, "s.json", 10.0, monkeypatch)
    r = rcsim_cal.compare(n, s)
    assert r["c"] == 1.5 and r["f_core_new"] == round(rec["f_core"] / 1.5, 4)
    assert r["proposed_stamp"] == "rc-sim/1.0-calibrated"


def test_compare_version_mismatch_errors(tmp_path, monkeypatch):
    n, rec = make(tmp_path, "n.json", 10.0, monkeypatch)
    s, _ = make(tmp_path, "s.json", 10.0, monkeypatch)
    rec["bcal_version"] = "v1"
    n.write_text(json.dumps(rec))
    with pytest.raises(rcsim_cal.CalError, match="bcal_version mismatch"):
        rcsim_cal.compare(n, s)


def test_compare_same_file_c_one_not_evidence(tmp_path, monkeypatch):
    n, _ = make(tmp_path, "n.json", 10.0, monkeypatch)
    r = rcsim_cal.compare(n, n)
    assert r["c"] == 1.0 and r["calibration_evidence"] is False and "no calibration" in r["note"]


def test_compare_rejects_foreign_json(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("{}")
    with pytest.raises(rcsim_cal.CalError):
        rcsim_cal.compare(p, p)


def test_out_guard(tmp_path):
    with pytest.raises(rcsim_cal.CalError, match="USN_WORK_DIR"):
        rcsim_cal._out_path("/nonexistent-elsewhere/x.json", tmp_path)
    assert rcsim_cal._out_path(str(tmp_path / "sub/x.json"), tmp_path) == tmp_path / "sub/x.json"


def test_main_record_and_compare(tmp_path, monkeypatch, capsys):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setenv("USN_MODEL_DIR", str(tmp_path / "models"))
    monkeypatch.setattr(bcal, "workload", fake_workload(2.0))
    assert rcsim_cal.main(["record", "--out", str(work / "a.json")]) == 0
    assert rcsim_cal.main(["compare", str(work / "a.json"), str(work / "a.json")]) == 0
    assert '"c": 1.0' in capsys.readouterr().out
    assert rcsim_cal.main(["record", "--out", str(work / "a.json")]) == 1  # exists
