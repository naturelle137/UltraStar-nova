# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import hashlib
import io
import json
import subprocess
import sys

import pytest

from usn import bcal, fetch, fixtures, rcsim

URL = "https://example.invalid/x.bin"


def opener_for(data: bytes):
    def op(req, timeout=0):
        assert req.get_header("User-agent") == "usn-fixtures"
        return io.BytesIO(data)

    return op


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ---------- manifests ----------


def test_parse_yaml_subset():
    d = fetch.parse_yaml("# c\nversion: 1\nitems:\n  - id: a\n    url: https://x/y\n  - id: b\n")
    assert d == {"version": "1", "items": [{"id": "a", "url": "https://x/y"}, {"id": "b"}]}
    for bad in ("  - id: a\n", "k: v\n    x: y\n", "novalue\n", " k: v\n"):
        with pytest.raises(fetch.FetchError):
            fetch.parse_yaml(bad)


def test_committed_manifests_are_complete():
    songs = fetch.load_manifest("free-songs.yaml")["songs"]
    assert len(songs) >= 3
    for s in songs:
        assert {
            "id",
            "title",
            "author",
            "licence",
            "page",
            "url",
            "file",
            "sha256",
            "size",
        } <= s.keys()
        assert len(s["sha256"]) == 64 and s["url"].startswith("https://")
        assert (
            s["licence"] == "CC-BY-SA-4.0"
        )  # only 4.0 items are admitted (GOV-DR4 pending for 3.0)
    m = fetch.load_manifest("bcal-v0-model.yaml")
    assert m["licence"] == "MIT" and len(m["revision"]) == 40
    assert all(len(f["sha256"]) == 64 and m["revision"] in f["url"] for f in m["files"])


def test_bcal_definition_is_pinned_and_consistent():
    df, digest = bcal.load_definition("v0.1")
    assert len(digest) == 64 and df["workload"] == "bcal/0.1" and df["ballast"] is False
    assert len(df["songs"]) == 3 and set(df["songs"]) <= set(
        fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))
    )
    assert (
        df["decode"]["device"] == "cpu" and df["threads"] == rcsim.load_config()["scope"]["cores"]
    )
    assert df["kernel_iters"] == rcsim.load_config()["fidelity"]["kernel_iters"]
    with pytest.raises(bcal.BcalError):
        bcal.load_definition("v9")


# ---------- fetch (fail closed) ----------


def test_fetch_verifies_and_caches(tmp_path):
    data = b"free song bytes"
    dest = tmp_path / "c" / sha(data) / "s.ogg"
    r = fetch.fetch_file(URL, sha(data), dest, opener_for(data))
    assert r["cached"] is False and dest.read_bytes() == data
    # second call must not touch the network
    r = fetch.fetch_file(URL, sha(data), dest, opener=None)
    assert r["cached"] is True


def test_fetch_hash_mismatch_fails_closed(tmp_path):
    dest = tmp_path / "s.ogg"
    with pytest.raises(fetch.FetchError, match="sha256 mismatch"):
        fetch.fetch_file(URL, sha(b"expected"), dest, opener_for(b"tampered"))
    assert list(tmp_path.iterdir()) == []  # neither file nor partial download remains


def test_fetch_replaces_corrupt_cache_and_rejects_non_https(tmp_path):
    dest = tmp_path / "s.ogg"
    dest.write_bytes(b"corrupt")
    fetch.fetch_file(URL, sha(b"good"), dest, opener_for(b"good"))
    assert dest.read_bytes() == b"good"
    dest.unlink()
    with pytest.raises(fetch.FetchError, match="non-https"):
        fetch.fetch_file("http://x/y", sha(b"good"), dest, opener_for(b"good"))


def test_fetch_transport_error_fails_closed(tmp_path):
    def boom(req, timeout=0):
        raise OSError("offline")

    with pytest.raises(fetch.NetworkError, match="download failed"):
        fetch.fetch_file(URL, sha(b"x"), tmp_path / "s.ogg", boom)
    assert list(tmp_path.iterdir()) == []
    # a wrong file is a hash failure, never a network one (the flow test must not skip on it)
    with pytest.raises(fetch.FetchError, match="sha256 mismatch") as e:
        fetch.fetch_file(URL, sha(b"x"), tmp_path / "s.ogg", opener_for(b"other"))
    assert not isinstance(e.value, fetch.NetworkError)


def test_fetch_cli_unknown_id_and_unset_dir(monkeypatch, capsys):
    monkeypatch.delenv("USN_WORK_DIR", raising=False)
    assert fixtures.main(["fetch", "--set", "free-songs"]) == 2
    monkeypatch.setenv("USN_WORK_DIR", "/var/tmp/usn-test-work")
    assert fixtures.main(["fetch", "--set", "free-songs", "--id", "NOPE"]) == 1
    assert "unknown song id" in capsys.readouterr().out


def test_fetch_song_uses_manifest_hash_and_cache(tmp_path, monkeypatch):
    song = fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))["FSS-02"]
    data = b"synthetic song"

    def opener(req, timeout=0):
        assert req.full_url == song["url"]
        assert req.get_header("User-agent") == fetch.USER_AGENT
        return io.BytesIO(data)

    # The committed hash must reject different content and leave no cached file.
    with pytest.raises(fetch.FetchError, match="sha256 mismatch"):
        fetch.fetch_songs(tmp_path, [song["id"]], opener)
    assert not fetch.song_path(tmp_path, song).exists()

    song["sha256"] = sha(data)
    monkeypatch.setattr(fetch, "load_manifest", lambda _: {"songs": [song]})
    result = fetch.fetch_songs(tmp_path, [song["id"]], opener)
    assert result[0]["cached"] is False
    assert fetch.song_path(tmp_path, song).read_bytes() == data
    assert fetch.fetch_songs(tmp_path, [song["id"]], None)[0]["cached"] is True


# ---------- workload with a stub model ----------


class StubBackend:
    def transcribe(self, path):
        return "stub:" + path.name


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Fake cache + model dir whose hashes match a patched manifest set."""
    work, models = tmp_path / "work", tmp_path / "models"
    songs = []
    for i in range(3):
        data = f"audio{i}".encode()
        s = {"id": f"S{i}", "file": f"s{i}.ogg", "sha256": sha(data)}
        p = fetch.song_path(work, s)
        p.parent.mkdir(parents=True)
        p.write_bytes(data)
        songs.append(s)
    mm = {"model": "m", "revision": "r" * 40, "files": [{"file": "model.bin", "sha256": sha(b"w")}]}
    d = fetch.model_dir(models, mm)
    d.mkdir(parents=True)
    (d / "model.bin").write_bytes(b"w")
    real = fetch.load_manifest

    def fake(name, root=fetch.MANIFEST_DIR):
        return (
            {"songs": songs}
            if name == "free-songs.yaml"
            else mm
            if name == "m.yaml"
            else real(name, root)
        )

    monkeypatch.setattr(fetch, "load_manifest", fake)
    df = {
        "workload": "bcal/test", "songs": ["S0", "S1", "S2"], "model_manifest": "m.yaml", "seed": 0,
        "threads": 2, "backend": "x", "backend_packages": ["x==0"], "kernel_iters": 5,
        "kernel_threads": [1, 2], "decode": {}, "ballast": False,
    }  # fmt: skip
    return df, work, models, d


def test_workload_deterministic_records_hashes_no_text(env):
    df, work, models, _ = env
    a = bcal.workload(df, "d" * 64, work, models, StubBackend())
    b = bcal.workload(df, "d" * 64, work, models, StubBackend())
    strip = lambda r: {  # noqa: E731
        **r, "kernels": None, "model_load_s": 0, "inference_wall_s": 0,
        "songs": [{k: v for k, v in s.items() if k != "wall_s"} for s in r["songs"]],
    }  # fmt: skip
    assert strip(a) == strip(b)
    assert [s["id"] for s in a["songs"]] == ["S0", "S1", "S2"]
    assert a["model"]["files"] == {"model.bin": sha(b"w")} and a["songs"][0]["sha256"] == sha(
        b"audio0"
    )
    assert a["songs"][0]["transcript_sha256"] == sha(b"stub:s0.ogg")
    assert [k["threads"] for k in a["kernels"]] == [1, 2]
    assert "stub:" not in json.dumps(a)


def test_workload_fails_closed_on_tampered_or_missing_input(env):
    df, work, models, mdir = env
    (mdir / "model.bin").write_bytes(b"tampered")
    with pytest.raises(bcal.BcalError, match="sha256 mismatch"):
        bcal.workload(df, "d" * 64, work, models, StubBackend())
    (mdir / "model.bin").unlink()
    with pytest.raises(bcal.BcalError, match="missing"):
        bcal.workload(df, "d" * 64, work, models, StubBackend())


def test_bcal_cmd_runs_in_rcsim_and_writes_record(env, monkeypatch, capsys):
    df, work, models, _ = env
    monkeypatch.setenv("USN_MODEL_DIR", str(models))
    monkeypatch.setattr(bcal, "load_definition", lambda v: (df, "d" * 64))
    seen = {}

    def fake_run(cfg, lc, cmd, w, *, run_id=None, capture=False, **kw):
        seen.update(cmd=cmd, lc=lc, capture=capture, ballast=kw["ballast"], cfg=cfg)
        rd = w / "runs" / "r1"
        rd.mkdir(parents=True)
        (rd / "stdout.txt").write_text(json.dumps({"songs": [1], "workload": "bcal/test"}) + "\n")
        return {"run_id": "r1", "valid": True, "exit_code": 0, "profile": "p", "wall_s": 1.0,
                "violations": [], "run_dir": str(rd), "hygiene": {"ok": True}}  # fmt: skip

    monkeypatch.setattr(rcsim, "run", fake_run)
    cfg = rcsim.load_config()
    code = bcal.bcal_cmd(cfg, work, "v0.1", "LC-0", None)
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["ok"] and out["run_id"] == "r1" and seen["capture"] is True
    assert seen["ballast"] is False  # the definition, not the profile default, decides
    # 7.84 % host load (a slowed run of #420): valid for ordinary runs, not for B-CAL
    zero = {f"cpu{i}": 0 for i in range(20)} | {"cpu": 0}
    load = zero | {"cpu": 1568}  # 15.68 cpu-s in 10 s on 20 CPUs
    assert rcsim.hygiene_verdict(zero, load, 10, 0, 0, cfg, 100)["ok"]
    assert not rcsim.hygiene_verdict(zero, load, 10, 0, 0, seen["cfg"], 100)["ok"]
    assert seen["cfg"]["hygiene"]["max_pct"] == 3.0 and cfg["hygiene"]["max_pct"] == 10.0
    assert seen["cmd"][:3] == [sys.executable, "-m", "usn.bcal"]
    assert json.loads((work / "runs" / "r1" / "bcal.json").read_text())["ok"] is True


def test_bcal_cmd_invalid_scope_run_exit_3_and_missing_input_exit_1(env, monkeypatch, capsys):
    df, work, models, mdir = env
    monkeypatch.setenv("USN_MODEL_DIR", str(models))
    monkeypatch.setattr(bcal, "load_definition", lambda v: (df, "d" * 64))
    (work / "runs").mkdir(parents=True, exist_ok=True)
    rec = {"run_id": "r2", "valid": False, "exit_code": 0, "profile": "p", "wall_s": 1.0,
           "violations": [], "run_dir": str(work / "runs"), "hygiene": {"ok": False}}  # fmt: skip
    monkeypatch.setattr(rcsim, "run", lambda *a, **k: rec)
    cfg = rcsim.load_config()
    assert bcal.bcal_cmd(cfg, work, "v0.1", "LC-0", None) == rcsim.EXIT_INVALID
    (mdir / "model.bin").unlink()
    assert bcal.bcal_cmd(cfg, work, "v0.1", "LC-0", None) == 1
    assert "missing" in capsys.readouterr().out


def test_ballast_in_cgroup_sees_a_real_ballast_process(tmp_path):
    sleep = "import time\ntime.sleep(30)"
    spin = subprocess.Popen([sys.executable, "-c", f"# {rcsim.BALLAST_TAG}\n{sleep}"])
    other = subprocess.Popen([sys.executable, "-c", sleep])
    try:
        (tmp_path / "cgroup.procs").write_text(f"{other.pid}\n")
        assert rcsim.ballast_in_cgroup(tmp_path) is False
        (tmp_path / "cgroup.procs").write_text(f"{other.pid}\n{spin.pid}\n")
        assert rcsim.ballast_in_cgroup(tmp_path) is True
        # delegated scope: the workload is in `product`, the ballast in the sibling cgroup
        for name, pid in (("product", other.pid), ("ballast", spin.pid)):
            (tmp_path / name).mkdir()
            (tmp_path / name / "cgroup.procs").write_text(f"{pid}\n")
        assert rcsim.ballast_in_cgroup(tmp_path / "product") is True
    finally:
        for p in (spin, other):
            p.kill()
            p.wait()


def test_no_ballast_definition_refuses_a_scope_with_ballast(env, monkeypatch):
    df, work, models, _ = env
    monkeypatch.setattr(rcsim, "ballast_in_cgroup", lambda: True)
    with pytest.raises(bcal.BcalError, match="--no-ballast"):
        bcal.workload(df, "d" * 64, work, models, StubBackend())
    assert bcal.workload({**df, "ballast": True}, "d" * 64, work, models, StubBackend())["ballast"]
