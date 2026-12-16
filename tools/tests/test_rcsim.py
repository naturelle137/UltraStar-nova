# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import types

import pytest

from usn import rcsim

CFG = rcsim.load_config()
UNIT = "usn-rcsim-r1"
IN = f"0::/user.slice/app.slice/{UNIT}.scope\n"
OUT = "0::/user.slice/libpod-abc.scope/container\n"


def fake_proc(tmp_path, procs):
    """procs: pid -> (ppid, cgroup_line, argv, env, starttime)."""
    for pid, (ppid, cg, argv, env, start) in procs.items():
        d = tmp_path / str(pid)
        d.mkdir()
        fields = ["S", str(ppid)] + ["0"] * 9 + ["5", "7"] + ["0"] * 6 + [str(start)]
        (d / "stat").write_text(f"{pid} (my (proc)) " + " ".join(fields))
        (d / "cgroup").write_text(cg)
        (d / "cmdline").write_text("\0".join(argv) + "\0")
        (d / "environ").write_text("".join(f"{e}\0" for e in env))
    return tmp_path


def scan(root, since=0):
    return rcsim.scan_scope(root, 100, UNIT, "r1", CFG["scope_check"]["launchers"], 1, since)


def test_scope_argv_mirrors_profile():
    a = rcsim.scope_argv(CFG, UNIT, ["x"], ballast=False)
    assert rcsim.quota_percent(CFG) == 200
    for p in ("CPUQuota=200%", "CPUQuotaPeriodSec=10ms", "MemoryMax=12G", "MemorySwapMax=0"):
        assert p in a
    assert a[:3] == ["systemd-run", "--user", "--scope"] and a[-2:] == ["--", "x"]
    b = rcsim.scope_argv(CFG, UNIT, ["x"])  # with ballast a quota would be shared with it
    assert "Delegate=yes" in b and not any(x.startswith("CPUQuota") for x in b)
    assert "MemoryMax=12G" in b


def test_scope_dir_of_child_cgroup():
    want = rcsim.Path("/sys/fs/cgroup/user.slice/app.slice") / f"{UNIT}.scope"
    for cg in (IN, IN.strip() + "/ctl"):
        assert rcsim.scope_dir(rcsim.cgroup_of(cg), UNIT) == want


def test_spinner_takes_its_share_of_one_cpu():
    """The spinner is busy for the given share of every period and idle for the rest."""
    p = subprocess.Popen(
        [sys.executable, "-c", rcsim.SPIN, "0.01", "0.5", "100"], stdout=subprocess.PIPE
    )
    try:
        p.stdout.readline()
        time.sleep(1.0)
        ticks = rcsim.parse_stat(rcsim.Path(f"/proc/{p.pid}/stat").read_text())[1]
    finally:
        p.kill()
        p.wait()
    assert 0.2 <= ticks / os.sysconf("SC_CLK_TCK") <= 0.65  # busy host: below 0.5


def test_all_in_scope_is_clean(tmp_path):
    root = fake_proc(
        tmp_path,
        {
            1: (0, OUT, ["usn"], [], 0),
            100: (1, IN, ["bash"], [], 50),
            101: (100, IN, ["sleep"], [], 51),
        },
    )
    assert scan(root) == []


def test_descendant_outside_scope_detected(tmp_path):
    root = fake_proc(tmp_path, {100: (1, IN, ["bash"], [], 50), 101: (100, OUT, ["sleep"], [], 51)})
    assert [(v["pid"], v["reason"]) for v in scan(root)] == [(101, "outside_scope")]


def test_orphan_found_by_marker_only_if_young(tmp_path):
    procs = {100: (1, IN, ["bash"], [], 50), 300: (1, OUT, ["sleep"], ["USN_RCSIM_RUN=r1"], 60)}
    root = fake_proc(tmp_path, procs)
    assert [v["pid"] for v in scan(root, since=50)] == [300]
    assert scan(root, since=61) == []  # environ of old processes is not read


def test_container_launcher_inside_scope_is_violation(tmp_path):
    root = fake_proc(
        tmp_path,
        {100: (1, IN, ["bash", "/usr/bin/distrobox-enter", "usn-dev"], [], 50)},
    )
    assert [v["reason"] for v in scan(root)] == ["container_launcher"]


def test_systemd_run_before_move_ignored(tmp_path):
    root = fake_proc(tmp_path, {100: (1, OUT, ["systemd-run", "--scope"], [], 50)})
    assert scan(root) == []


def test_parse_stat_handles_parens_in_comm():
    text = "5 (a) b (c)) S 7 " + " ".join(["0"] * 9) + " 5 7 " + " ".join(["0"] * 6) + " 42"
    assert rcsim.parse_stat(text) == (7, 12, 42)


def ticks(total, per_cpu):
    t = {"cpu": total}
    t.update({f"cpu{i}": per_cpu.get(i, 0) for i in range(20)})
    return t


def test_hygiene_valid_and_invalid():
    zero = ticks(0, {})
    hz = 100
    # 10 s wall, 20 CPUs. Scope used 8 cpu-s (all on group CPUs), nothing else.
    ok = rcsim.hygiene_verdict(
        zero, ticks(800, {2: 200, 3: 200, 4: 200, 5: 200}), 10, 8, 0, CFG, hz
    )
    assert ok["ok"] and ok["host_nonscope_pct"] == 0
    # +30 cpu-s foreign load on siblings 12-15: 15 % of the group, 15 % of host? (30/200)
    busy = ticks(3800, {2: 200, 3: 200, 4: 200, 5: 200, 12: 750, 13: 750, 14: 750, 15: 750})
    bad = rcsim.hygiene_verdict(zero, busy, 10, 8, 0, CFG, hz)
    assert not bad["ok"] and bad["group_nonscope_pct"] > 10 and bad["host_nonscope_pct"] == 15.0


def test_hygiene_host_threshold_alone():
    zero = ticks(0, {})
    r = rcsim.hygiene_verdict(zero, ticks(2500, {}), 10, 0, 0, CFG, 100)  # 25 cpu-s of 200
    assert not r["ok"] and r["group_nonscope_pct"] == 0


def test_harness_cpu_excludes_scope_tree(tmp_path, monkeypatch):
    """The scope tree is a direct child of the harness (systemd-run execs it): its reaped CPU is
    the scope's CPU and must not be subtracted a second time as harness CPU."""
    burn = (
        "import json,sys,time\n"
        "while time.process_time()<1: pass\n"
        "open(sys.argv[1],'w').write(json.dumps({'cpu_usage_s':time.process_time()}))"
    )
    monkeypatch.setattr(  # no systemd: the "scope" is the busy child itself
        rcsim,
        "scope_argv",
        lambda cfg, unit, inner, ballast: [
            sys.executable,
            "-c",
            burn,
            inner[inner.index("--report") + 1],
        ],
    )
    monkeypatch.setattr(os, "sched_setaffinity", lambda *a: None)
    monkeypatch.setattr(rcsim, "host_ticks", lambda: ticks(0, {}))  # CI has fewer than 16 CPUs
    monkeypatch.setenv(rcsim.LOCK_ENV, "1")  # no waiting for a real measurement on this host
    seen = {}
    verdict = rcsim.hygiene_verdict

    def spy(start, end, wall_s, scope_cpu_s, harness_cpu_s, *a):
        seen.update(scope=scope_cpu_s, harness=harness_cpu_s)
        return verdict(start, end, wall_s, scope_cpu_s, harness_cpu_s, *a)

    monkeypatch.setattr(rcsim, "hygiene_verdict", spy)
    (tmp_path / "proc").mkdir()  # empty: the harness only waits, its own CPU stays near zero
    rcsim.run(CFG, "LC-0", ["true"], tmp_path, run_id="harness-cpu", proc_root=tmp_path / "proc")
    assert seen["scope"] >= 1
    assert seen["harness"] < 0.5


@pytest.mark.parametrize("result,killed", [("oom-kill", True), ("success", False)])
def test_oom_kill_between_polls_is_taken_from_unit_result(tmp_path, monkeypatch, result, killed):
    """Issue #419: the scope dies (no inner report) and no poll sees `oom_kill`."""
    peak = int(11.9 * 2**30)
    live = {"oom_kill": 0, "memory_peak": peak, "cpu_usage_s": 0.0}
    shown = iter(["ActiveState=active\nResult=success\n",  # systemd has not seen the end yet
                  f"ActiveState=failed\nResult={result}\n"])  # fmt: skip

    def systemctl(argv, **kw):
        assert argv[:3] == ["systemctl", "--user", "show"] and argv[3].endswith(".scope")
        return types.SimpleNamespace(returncode=0, stdout=next(shown))

    proc = types.SimpleNamespace(returncode=-15, poll=lambda: -15)
    monkeypatch.setattr(rcsim, "subprocess", types.SimpleNamespace(
        Popen=lambda *a, **k: proc, run=systemctl))  # fmt: skip
    monkeypatch.setattr(rcsim, "_watch", lambda *a: ({}, live, 28))
    monkeypatch.setattr(os, "sched_setaffinity", lambda *a: None)
    monkeypatch.setattr(rcsim, "host_ticks", lambda: ticks(0, {}))
    monkeypatch.setenv(rcsim.LOCK_ENV, "1")
    rec = rcsim.run(CFG, "LC-0", ["alloc"], tmp_path, run_id="oom", ballast=False)
    assert (rec["valid"], rec["unit_result"]) == (killed, result)


@pytest.mark.parametrize("result,ok", [("oom-kill", True), ("success", False), ("", False)])
def test_check_a_oom_needs_evidence_of_the_kill(tmp_path, monkeypatch, result, ok):
    """SIGTERM near the cap alone is not an OOM kill."""
    rec = {
        "run_id": "r", "run_dir": str(tmp_path), "valid": True, "exit_code": -15,
        "violations": [], "hygiene": {}, "scope": {}, "unit_result": result,
        "scope_live": {"oom_kill": 0, "memory_peak": int(11.9 * 2**30)},
    }  # fmt: skip
    (tmp_path / "stdout.txt").write_text("")
    monkeypatch.setattr(rcsim, "run", lambda *a, **k: rec)
    oom = rcsim.check_a(CFG, tmp_path)["checks"]["oom"]
    assert (oom["ok"], oom["unit_result"]) == (ok, result)


def test_no_live_readout_ignores_unit_result(tmp_path, monkeypatch):
    """A scope never seen (e.g. systemd-run refused the unit name) is not judged by a unit."""
    proc = types.SimpleNamespace(returncode=1, poll=lambda: 1)
    monkeypatch.setattr(rcsim, "subprocess", types.SimpleNamespace(Popen=lambda *a, **k: proc))
    monkeypatch.setattr(rcsim, "_watch", lambda *a: ({}, {}, 1))
    monkeypatch.setattr(os, "sched_setaffinity", lambda *a: None)
    monkeypatch.setattr(rcsim, "host_ticks", lambda: ticks(0, {}))
    monkeypatch.setenv(rcsim.LOCK_ENV, "1")
    rec = rcsim.run(CFG, "LC-0", ["x"], tmp_path, run_id="unseen", ballast=False)
    assert (rec["valid"], rec["unit_result"]) == (False, "")


@pytest.mark.parametrize(
    "f_core,share,ok", [(0.5, 0.46, True), (0.5, 0.41, False), (0.6, 0.4, True), (0.4, 0.5, False)]
)
def test_starved_ballast_invalidates_the_run(tmp_path, monkeypatch, f_core, share, ok):
    """The limit follows the nominal ballast share 1 - f_core."""
    cfg = rcsim.load_config()
    cfg["scope"]["f_core"] = f_core
    proc = types.SimpleNamespace(returncode=0, poll=lambda: 0)

    def popen(*a, **k):
        report = tmp_path / "runs" / "starve" / "scope-report.json"
        report.write_text(json.dumps({"exit_code": 0, "ballast_share": share, "cpu_usage_s": 0}))
        return proc

    monkeypatch.setattr(rcsim, "subprocess", types.SimpleNamespace(Popen=popen))
    monkeypatch.setattr(rcsim, "_watch", lambda *a: ({}, {}, 1))
    monkeypatch.setattr(os, "sched_setaffinity", lambda *a: None)
    monkeypatch.setattr(rcsim, "host_ticks", lambda: ticks(0, {}))
    monkeypatch.setenv(rcsim.LOCK_ENV, "1")
    rec = rcsim.run(cfg, "LC-0", ["x"], tmp_path, run_id="starve")
    assert (rec["ballast_ok"], rec["valid"]) == (ok, ok)


def test_cpu_ticks_sums_busy_fields():
    assert rcsim.cpu_ticks("cpu  1 2 3 100 100 4 5 6 0 0\ncpu0 1 1 1 1 1 1 1 1\nintr 1") == {
        "cpu": 21,
        "cpu0": 6,
    }


def test_igpu_env_picks_intel_node():
    nodes = [
        {"node": "renderD128", "vendor": "0x8086", "device": "0x9bc5", "pci": "0000:00:02.0"},
        {"node": "renderD129", "vendor": "0x1002", "device": "0x73bf", "pci": "0000:03:00.0"},
    ]
    assert rcsim.igpu_env(nodes, "0x8086") == {
        "DRI_PRIME": "pci-0000_00_02_0",
        "MESA_VK_DEVICE_SELECT": "8086:9bc5!",
    }
    assert rcsim.igpu_env(nodes[1:], "0x8086") == {}


def _vk(*devs):
    return "Devices:\n" + "".join(
        f"GPU{i}:\n\tvendorID = {v}\n\tdeviceID = 0x1\n\tdeviceType = {t}\n"
        for i, (v, t) in enumerate(devs)
    )


def test_vulkan_dgpu_absent():
    igpu = ("0x8086", "PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU")
    dgpu = ("0x1002", "PHYSICAL_DEVICE_TYPE_DISCRETE_GPU")
    cpu = ("0x10005", "PHYSICAL_DEVICE_TYPE_CPU")
    ok = rcsim.vulkan_gpus(_vk(igpu, cpu))
    assert ok == [("0x8086", igpu[1])] and rcsim._enumerate_ok(ok, "0x8086")
    both = rcsim.vulkan_gpus(_vk(igpu, dgpu, cpu))
    assert not rcsim._enumerate_ok(both, "0x8086")
    assert not rcsim._enumerate_ok(rcsim.vulkan_gpus(_vk(dgpu)), "0x8086")
    same = ("0x8086", "PHYSICAL_DEVICE_TYPE_DISCRETE_GPU")  # dGPU from the iGPU's vendor
    assert not rcsim._enumerate_ok(rcsim.vulkan_gpus(_vk(igpu, same, cpu)), "0x8086")
    assert not rcsim._enumerate_ok(rcsim.vulkan_gpus(_vk(same)), "0x8086")
    assert not rcsim._enumerate_ok([], "0x8086")


def test_drm_enumerate_fake(tmp_path):
    d = tmp_path / "renderD128" / "device"
    d.mkdir(parents=True)
    (d / "vendor").write_text("0x8086\n")
    (d / "device").write_text("0x9bc5\n")
    (d / "uevent").write_text("DRIVER=i915\nPCI_SLOT_NAME=0000:00:02.0\n")
    assert rcsim.drm_enumerate(tmp_path)[0]["pci"] == "0000:00:02.0"


def test_reexec_forwards_usn_env_only():
    argv = rcsim.reexec_argv(["run", "--lc", "LC-0"], {"USN_WORK_DIR": "/w", "HOME": "/h"})
    assert argv[:3] == ["distrobox-host-exec", "env", "USN_WORK_DIR=/w"]
    assert "HOME=/h" not in argv and argv[-4:] == ["usn-rcsim", "run", "--lc", "LC-0"]


def test_in_container_detection(tmp_path):
    assert not rcsim.in_container({}, tmp_path / "none")
    assert rcsim.in_container({"container": "podman"}, tmp_path / "none")
    (tmp_path / "ce").write_text("")
    assert rcsim.in_container({}, tmp_path / "ce")


def test_invalid_lc_rejected(tmp_path):
    with pytest.raises(ValueError):
        rcsim.run(CFG, "bogus", ["true"], tmp_path)
    assert all(rcsim.LC_RE.match(x) for x in ("LC-0", "LC-U", "LC-1", "LC-2/MD2"))


def test_config_matches_metrics_doc():
    s = CFG["scope"]
    assert (s["product_cpus"], s["harness_cpus"]) == ([2, 3, 4, 5], [6, 7, 8, 9])
    assert CFG["hygiene"]["group_cpus"] == [2, 3, 4, 5, 12, 13, 14, 15]


# ---------- host integration (needs host user systemd; skipped elsewhere) ----------

needs_host = pytest.mark.skipif(
    shutil.which("systemd-run") is None
    or (os.cpu_count() or 0) < 10
    or subprocess.run(["systemd-run", "--user", "--scope", "--quiet", "true"]).returncode != 0,
    reason="needs host user systemd and >= 10 CPUs",
)


def cli(tmp_path, *args):
    env = {**os.environ, "USN_WORK_DIR": str(tmp_path / "work")}
    p = subprocess.run(
        [sys.executable, "-m", "usn.rcsim", *args], env=env, capture_output=True, text=True
    )
    return p.returncode, json.loads(p.stdout.splitlines()[-1])


@needs_host
def test_host_escape_outside_scope_invalidates_run(tmp_path):
    # systemd-run starts a new scope: a process outside ours, like distrobox/podman exec (DR-05)
    code = "(systemd-run --user --scope --quiet sleep 3 &); sleep 1"
    rc, rec = cli(tmp_path, "run", "--lc", "LC-0", "--", "sh", "-c", code)
    assert rc == rcsim.EXIT_INVALID and not rec["valid"]
    assert any(v["reason"] == "outside_scope" for v in rec["violations"])


@needs_host
@pytest.mark.skipif(shutil.which("distrobox") is None, reason="no distrobox")
def test_host_distrobox_enter_child_invalid(tmp_path):
    box = os.environ.get("USN_RCSIM_TEST_BOX", "usn-dev")
    names = subprocess.run(["distrobox", "list", "--no-color"], capture_output=True, text=True)
    if f"| {box} " not in names.stdout:
        pytest.skip(f"distrobox {box} not present")
    rc, rec = cli(
        tmp_path, "run", "--lc", "LC-0", "--", "distrobox", "enter", box, "--", "sleep", "2"
    )
    assert rc == rcsim.EXIT_INVALID
    assert any(v["reason"] == "outside_scope" for v in rec["violations"])


@needs_host
@pytest.mark.parametrize("procs", [1, 4])
def test_host_ballast_halves_the_product_per_cpu(tmp_path, procs):
    """With every product CPU busy, a spinner with a wall-clock window got only 0.41 (#429)."""
    rc, rec = cli(tmp_path, "run", "--lc", "LC-0", "--", *rcsim._py("_burn", "2", str(procs)))
    if not rec["hygiene"]["ok"]:
        pytest.skip(f"busy host, run invalid: {rec['hygiene']}")
    s = rec["scope"]
    assert rec["ballast_ok"], s
    assert 0.35 <= (s["cpu_usage_s"] - s["ballast_cpu_s"]) / s["product_wall_s"] / procs <= 0.6


@needs_host
def test_host_product_and_ballast_cpu_counted_once(tmp_path):
    """Real processes: scope CPU = ballast + product (+ wrapper); neither contains the other."""
    code = (
        "import time,json;e=time.monotonic()+2\n"
        "while time.monotonic()<e: pass\n"
        "print(json.dumps(time.process_time()))"
    )
    out = tmp_path / "own"
    cmd = ["sh", "-c", f'"$0" -c "$1" > {out}', sys.executable, code]
    _, rec = cli(tmp_path, "run", "--lc", "LC-0", "--", *cmd)
    s, own = rec["scope"], float(out.read_text())
    assert s["ballast_cpu_s"] > 1  # 4 CPUs, about half of at least 2 s each
    rest = s["cpu_usage_s"] - s["ballast_cpu_s"]
    assert own * 0.95 <= rest <= own + 0.5  # rest = product plus the inner wrapper


@needs_host
def test_host_ballast_causes_no_eintr(tmp_path):
    probe = str(rcsim.TOOLS_DIR / "tests" / "eintr_probe.py")
    _, rec = cli(tmp_path, "run", "--lc", "LC-0", "--", sys.executable, probe)
    assert rec["exit_code"] == 0


@needs_host
def test_host_workload_sees_the_ballast_cgroup(tmp_path):
    code = "from usn import rcsim;raise SystemExit(0 if rcsim.ballast_in_cgroup() else 7)"
    for flags, want in (([], 0), (["--no-ballast"], 7)):
        _, rec = cli(tmp_path, "run", "--lc", "LC-0", *flags, "--", sys.executable, "-c", code)
        assert rec["exit_code"] == want


@needs_host
def test_host_clean_run_record_and_ballast_stops(tmp_path):
    rc, rec = cli(
        tmp_path, "run", "--lc", "LC-0", "--", "sh", "-c", "cat /proc/self/cgroup; sleep 1"
    )
    if not rec["hygiene"]["ok"] or not rec["ballast_ok"]:
        pytest.skip(f"busy host, run invalid: {rec['hygiene']} {rec['scope']}")
    assert rc == 0 and rec["valid"] and rec["violations"] == []
    assert rec["scope"]["ballast"] == 4 and rec["scope"]["affinity"] == [2, 3, 4, 5]
    # product and ballast CPU are separate cgroups: an idle product leaves the scope's CPU to the
    # ballast, and ballast CPU is part of the scope CPU once (never added to it)
    s = rec["scope"]
    assert 0 < s["ballast_cpu_s"] <= s["cpu_usage_s"] and s["ballast_share"] <= 0.55
    assert (tmp_path / "work/runs" / rec["run_id"] / "rcsim.json").exists()
    left = subprocess.run(["pgrep", "-f", rec["scope_unit"]], capture_output=True)
    assert left.returncode == 1  # no process of the scope survives the product


@needs_host
@pytest.mark.skipif(
    os.environ.get("USN_RCSIM_OOM_TEST") != "1",
    reason="opt-in (USN_RCSIM_OOM_TEST=1): a real kernel OOM kill raises a desktop "
    "'memory shortage' notification on every suite run",
)
def test_host_oom_kill_unseen_by_polls(tmp_path, monkeypatch):
    """Real scope with a small cap; the live `oom_kill` readout is blanked."""
    cfg = rcsim.load_config()
    cfg["scope"]["memory_max"] = "1G"
    watch = rcsim._watch

    def blind(*a):
        viol, live, n = watch(*a)
        return viol, {**live, "oom_kill": 0}, n

    monkeypatch.setattr(rcsim, "_watch", blind)
    affinity = os.sched_getaffinity(0)
    run_id = f"test-oom-{os.getpid()}"
    try:
        rec = rcsim.run(cfg, "LC-0", rcsim._py("_alloc", "2"), tmp_path,
                        run_id=run_id, ballast=False)  # fmt: skip
    finally:
        os.sched_setaffinity(0, affinity)
        unit = f"usn-rcsim-{run_id}.scope"
        subprocess.run(["systemctl", "--user", "reset-failed", unit], capture_output=True)
    assert rec["unit_result"] == "oom-kill" and rec["scope"] == {}


# ---------- host-wide lock (issue #86) ----------

_HOLD = (
    "import sys,time;from pathlib import Path;from usn import rcsim\n"
    "with rcsim.host_lock(5, Path(sys.argv[1])):\n"
    "    print('held',flush=True);time.sleep(float(sys.argv[2]))\n"
)


def _spawn(lock, secs, env=None):
    return subprocess.Popen([sys.executable, "-c", _HOLD, str(lock), str(secs)],
                            stdout=subprocess.PIPE, text=True, env=env)  # fmt: skip


def test_lock_serializes_and_warns(tmp_path, capsys):
    lock = tmp_path / "l"
    p = _spawn(lock, 1.0)
    assert p.stdout.readline().strip() == "held"
    t0 = time.monotonic()
    with rcsim.host_lock(10, lock, poll_s=0.05):
        assert time.monotonic() - t0 >= 0.5
    assert capsys.readouterr().err.count("waiting for host lock") == 1
    p.wait()


def test_lock_timeout_is_distinct(tmp_path):
    lock = tmp_path / "l"
    p = _spawn(lock, 2.0)
    p.stdout.readline()
    with pytest.raises(rcsim.LockTimeout), rcsim.host_lock(0.2, lock, poll_s=0.05):
        pass
    p.kill()
    p.wait()


def test_lock_released_after_kill_and_reentrant(tmp_path):
    lock = tmp_path / "l"
    p = _spawn(lock, 60)
    p.stdout.readline()
    p.send_signal(signal.SIGTERM)  # handler raises SystemExit -> finally frees the lock
    p.wait()
    assert p.returncode == 128 + signal.SIGTERM
    p = _spawn(lock, 60)
    p.stdout.readline()
    p.kill()  # no cleanup at all: kernel drops the flock
    p.wait()
    with rcsim.host_lock(1, lock), rcsim.host_lock(0.1, lock):  # nested: no deadlock
        pass


def test_lock_inherited_env_is_nested(tmp_path):
    lock = tmp_path / "l"
    with rcsim.host_lock(1, lock):
        p = _spawn(lock, 0.1, env={**os.environ})  # child of holder inherits LOCK_ENV
        assert p.stdout.readline().strip() == "held"
        p.wait()


def test_run_serializes_and_stops_scope_on_exception(tmp_path, monkeypatch):
    cfg = rcsim.load_config()
    lock = tmp_path / "l"
    monkeypatch.setattr(rcsim, "lock_path", lambda: lock)
    stopped = []

    class P:
        pid = 1

        def poll(self):
            return None if not stopped else 0

        def terminate(self):
            stopped.append("term")

        def wait(self, t=None):
            return 0

    monkeypatch.setattr(rcsim, "subprocess", types.SimpleNamespace(
        Popen=lambda *a, **k: P(), run=lambda a, **k: stopped.append(a[:3]),
        TimeoutExpired=subprocess.TimeoutExpired))  # fmt: skip
    monkeypatch.setattr(rcsim, "_watch", lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    monkeypatch.setattr(os, "sched_setaffinity", lambda *a: None)
    with pytest.raises(KeyboardInterrupt):
        rcsim.run(cfg, "LC-0", ["true"], tmp_path, run_id="x")
    assert stopped[0] == ["systemctl", "--user", "stop"]
    with rcsim.host_lock(0.1, lock):  # released after the exception
        pass


def test_load_config_reads_the_effective_json_config(tmp_path):
    cfg = rcsim.load_config()
    cfg["scope"]["f_core"] = 0.4
    p = tmp_path / "config.json"
    p.write_text(json.dumps(cfg))
    assert rcsim.load_config(p)["scope"]["f_core"] == 0.4


def test_a_worker_cgroup_delegates_the_scope_and_keeps_the_quota():
    a = rcsim.scope_argv(CFG, UNIT, ["x"], ballast=False, delegate=True)
    assert "Delegate=yes" in a and any(x.startswith("CPUQuota=") for x in a)
    b = rcsim.scope_argv(CFG, UNIT, ["x"], ballast=False)
    assert "Delegate=yes" not in b


def test_split_scope_makes_ctl_product_and_worker_with_the_weight(tmp_path, monkeypatch):
    entered = []
    monkeypatch.setattr(rcsim, "_enter", lambda d: entered.append(d.name))
    rcsim.split_scope(tmp_path, worker_weight=10)
    assert sorted(p.name for p in tmp_path.iterdir() if p.is_dir()) == ["ctl", "product", "worker"]
    assert (tmp_path / "worker/cpu.weight").read_text() == "10"
    assert (tmp_path / "cgroup.subtree_control").read_text() == "+cpu"
    assert entered == ["ctl"]
    assert not (tmp_path / "product/cpu.weight").exists()
