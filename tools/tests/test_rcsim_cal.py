# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import re
import subprocess
import tarfile

import pytest

from usn import bcal, fetch, rcsim_cal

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
    monkeypatch.delenv("XDG_CURRENT_DESKTOP", raising=False)
    rec = rcsim_cal.record("v0.1", tmp_path, tmp_path, lambda argv: None, lambda: [])
    assert rec["facts"] == {
        "lscpu": "unavailable", "free_m": "unavailable", "igpu": "unavailable",
        "storage": "unavailable", "session": "unavailable",
    }  # fmt: skip


def test_compare_within_tolerance_stamp_only(tmp_path, monkeypatch):
    n, _ = make(tmp_path, "n.json", 10.5, monkeypatch)
    s, _ = make(tmp_path, "s.json", 10.0, monkeypatch)
    r = rcsim_cal.compare(n, s)
    assert r["c"] == 1.05 and r["f_core_new"] is None
    assert r["proposed_stamp"] == "rc-sim/0.2-calibrated" and r["calibration_evidence"] is True


def test_compare_above_tolerance_new_f_core(tmp_path, monkeypatch):
    n, _ = make(tmp_path, "n.json", 15.0, monkeypatch)
    s, rec = make(tmp_path, "s.json", 10.0, monkeypatch)
    r = rcsim_cal.compare(n, s)
    assert r["c"] == 1.5 and r["f_core_new"] == round(rec["f_core"] / 1.5, 4)
    assert r["proposed_stamp"] == "rc-sim/1.0-calibrated"


def test_compare_flags_different_transcripts(tmp_path, monkeypatch):
    n, rec = make(tmp_path, "n.json", 10.0, monkeypatch)
    assert rcsim_cal.compare(n, n)["same_transcripts"] is None  # no per-song hashes
    rec["bcal"]["songs"] = [{"transcript_sha256": "a"}]
    n.write_text(json.dumps(rec))
    rec["bcal"]["songs"] = [{"transcript_sha256": "b"}]
    s = tmp_path / "s.json"
    s.write_text(json.dumps(rec))
    assert rcsim_cal.compare(n, n)["same_transcripts"] is True
    assert rcsim_cal.compare(n, s)["same_transcripts"] is False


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


def test_run_folder_writes_record_without_variables(tmp_path, monkeypatch, capsys):
    for v in ("USN_WORK_DIR", "USN_MODEL_DIR"):
        monkeypatch.delenv(v, raising=False)
    seen = []
    monkeypatch.setattr(
        bcal,
        "workload",
        lambda df, sha, work, models, backend=None: (
            seen.append((work, models)) or {"inference_wall_s": 1.0}
        ),
    )
    assert rcsim_cal.run_folder(tmp_path, runner=lambda argv: None, drm=lambda: []) == 0
    assert seen == [(tmp_path / "work", tmp_path / "models")]
    (out,) = (tmp_path / "results").iterdir()
    assert out.name.startswith("rcsim-cal-") and json.loads(out.read_text())["schema"]
    assert str(out) in capsys.readouterr().out


def test_run_folder_failure_is_a_file_without_the_folder_path(tmp_path):
    folder = tmp_path / "home-of-someone" / "rcsim-cal"
    folder.mkdir(parents=True)  # no songs, no model
    assert rcsim_cal.run_folder(folder, runner=lambda argv: None, drm=lambda: []) == 1
    (out,) = (folder / "results").iterdir()
    text = out.read_text()
    assert out.name.startswith("fehler-") and "missing" in text and "someone" not in text


def test_launcher_runs_the_folders_interpreter_isolated(tmp_path):
    fake = tmp_path / "python/bin/python3"
    fake.parent.mkdir(parents=True)
    fake.write_text(
        '#!/bin/sh\necho "$@" "preload=${LD_PRELOAD-unset} blas=$OPENBLAS_NUM_THREADS"\n'
    )
    fake.chmod(0o755)
    (tmp_path / "calibrate").write_text(rcsim_cal.LAUNCHER)
    out = subprocess.run(
        ["/bin/sh", str(tmp_path / "calibrate")],
        capture_output=True, text=True, check=True, cwd="/",
        env={"PATH": "/usr/bin:/bin", "LD_PRELOAD": ""},
    ).stdout  # fmt: skip
    assert (
        out.strip()
        == f"-I -B -m usn.rcsim_cal run --folder {tmp_path.resolve()} preload=unset blas=4"
    )


def packable(tmp_path, monkeypatch):
    songs = []
    manifest = fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))
    df, _ = bcal.load_definition("v0.1")
    for sid in df["songs"]:
        p = tmp_path / "src" / manifest[sid]["file"]
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(b"song")
        songs.append((manifest[sid], p))
    (tmp_path / "src/model.bin").write_bytes(b"weights")
    mm = {"model": "m", "revision": "r", "files": [{"file": "model.bin"}],
          "source": "https://example.org", "licence": "MIT"}  # fmt: skip
    monkeypatch.setattr(bcal, "verify_inputs", lambda *a: (songs, mm, tmp_path / "src"))
    load = fetch.load_manifest
    monkeypatch.setattr(
        fetch, "load_manifest", lambda n, *a: mm if n == df["model_manifest"] else load(n, *a)
    )
    return songs


def test_pack_folder_and_archive(tmp_path, monkeypatch):
    songs = packable(tmp_path, monkeypatch)
    res = rcsim_cal.pack(tmp_path / "out", tmp_path, tmp_path, runtime=lambda f: None)
    folder = tmp_path / "out/rcsim-cal"
    for s, _ in songs:
        assert fetch.song_path(folder / "work", s).read_bytes() == b"song"
    assert (folder / "models/m/r/model.bin").read_bytes() == b"weights"
    credits = (folder / "notices/MODEL-AND-SONGS.md").read_text()
    assert all(s["author"] in credits and s["page"] in credits for s, _ in songs)
    assert (folder / "notices/licenses/GPL-2.0-or-later.txt").stat().st_size > 0
    with tarfile.open(res["archive"]) as t:
        assert t.getmember("rcsim-cal/calibrate").mode & 0o111
    with pytest.raises(rcsim_cal.CalError, match="exists"):
        rcsim_cal.pack(tmp_path / "out", tmp_path, tmp_path, runtime=lambda f: None)


def test_pack_failure_leaves_no_half_folder(tmp_path, monkeypatch):
    packable(tmp_path, monkeypatch)

    def boom(folder):
        raise rcsim_cal.CalError("licence check of the packed packages failed")

    with pytest.raises(rcsim_cal.CalError):
        rcsim_cal.pack(tmp_path / "out", tmp_path, tmp_path, runtime=boom)
    assert not (tmp_path / "out/rcsim-cal").exists()


def test_owner_sheet_is_one_page():
    lines = rcsim_cal.OWNER_SHEET.read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 50 and max(map(len, lines)) <= 80


def test_runtime_lock_matches_the_frozen_workload():
    """Every pin is hash-locked and the workload's pins are the packed versions."""
    text = rcsim_cal.REQUIREMENTS.read_text()
    blocks = re.split(r"^(?=\S+==)", text, flags=re.M)[1:]
    assert blocks and all("--hash=sha256:" in b for b in blocks)
    df, _ = bcal.load_definition("v0.1")
    assert all(re.search(rf"^{re.escape(p)} ", text, re.M) for p in df["backend_packages"])
