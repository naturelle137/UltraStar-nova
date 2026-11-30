# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import os
import time

import pytest

from usn import paths, work


def test_unset_is_error():
    with pytest.raises(paths.PathError):
        paths.resolve("USN_WORK_DIR", {})


def test_relative_rejected():
    with pytest.raises(paths.PathError):
        paths.resolve("USN_WORK_DIR", {"USN_WORK_DIR": "rel/x"})


def test_inside_repo_rejected():
    with pytest.raises(paths.PathError, match="repository"):
        paths.resolve("USN_WORK_DIR", {"USN_WORK_DIR": str(paths.REPO_ROOT / "work")})


def test_hq_worktree_rejected(tmp_path):
    p = tmp_path / ".hq-worktrees" / "x"
    with pytest.raises(paths.PathError, match="worktree"):
        paths.resolve("USN_MODEL_DIR", {"USN_MODEL_DIR": str(p)})


def test_ok(tmp_path):
    assert paths.resolve("USN_CORPUS_DIR", {"USN_CORPUS_DIR": str(tmp_path)}) == tmp_path.resolve()


def test_cli_unset_json(monkeypatch, capsys):
    for v in paths.VARS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr("sys.argv", ["usn-paths", "USN_WORK_DIR"])
    assert paths.main() != 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["var"] == "USN_WORK_DIR"


def test_headroom_fails_closed(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    assert work.main(["headroom", "--need", "1000000000", "--reserve", "0"]) == 1
    assert work.main(["headroom", "--need", "0", "--reserve", "0"]) == 0


def _mk_run(wd, name, age_days):
    d = work.runs_dir(wd) / name
    d.mkdir(parents=True)
    t = time.time() - age_days * 86400
    os.utime(d, (t, t))


def test_gc(tmp_path):
    wd, ev = tmp_path / "w", tmp_path / "ev"
    ev.mkdir()
    _mk_run(wd, "old-ref", 90)
    _mk_run(wd, "old-free", 90)
    _mk_run(wd, "new", 1)
    (ev / "report.md").write_text("uses run old-ref here")
    dry = work.gc(wd, apply=False, evidence=ev)
    assert dry["delete"] == ["old-free"] and (wd / "runs" / "old-free").exists()
    work.gc(wd, apply=True, evidence=ev)
    assert not (wd / "runs" / "old-free").exists()
    assert (wd / "runs" / "old-ref").exists() and (wd / "runs" / "new").exists()


def test_new_run_manifest(tmp_path):
    d = work.new_run(tmp_path, "r1", ["echo", "hi"])
    m = json.loads((d / "manifest.json").read_text())
    assert m["run_id"] == "r1" and m["command"] == ["echo", "hi"] and "created" in m
    with pytest.raises(ValueError):
        work.new_run(tmp_path, "../x", [])


def test_setup_script_idempotent_and_dry_run(tmp_path):
    import subprocess

    script = paths.REPO_ROOT / "scripts" / "dev" / "setup-distrobox.sh"
    state, log = tmp_path / "created", tmp_path / "calls"
    stub = tmp_path / "bin" / "distrobox"
    stub.parent.mkdir()
    stub.write_text(
        f"""#!/usr/bin/env bash
echo "$@" >> {log}
case "$1" in
  list) echo "ID | NAME | STATUS | IMAGE"
        [ -f {state} ] && echo "1 | usn-dev | Up | img" || true ;;
  create) touch {state} ;;
  enter) [ "$3" = rpm ] && [ -f {tmp_path / "pk"} ] || touch {tmp_path / "pk"}; true ;;
esac
"""
    )
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{stub.parent}:{os.environ['PATH']}"}

    def run(*a):
        return subprocess.run(["bash", str(script), *a], env=env, capture_output=True, text=True)

    assert run("--dry-run").returncode == 0
    assert not state.exists()
    assert run().returncode == 0 and state.exists()
    first = log.read_text().count("create")
    assert run().returncode == 0
    assert log.read_text().count("create") == first == 1
