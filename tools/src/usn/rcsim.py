# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-rcsim: run a host command inside RC-SIM v0.1 (metrics.md §2.2, ADR-0018, ADR-0021).

Mechanism: harness (pinned outside the scope) -> `systemd-run --user --scope` ->
inner wrapper (ballast + `taskset` product). Runs with a measured process outside the
scope, a container launcher inside it, or invalid host hygiene are invalid (R-25, M1-R2).
"""

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from usn.paths import PathError, fail_json, resolve
from usn.work import new_run

CONFIG = Path(__file__).with_name("rcsim-v0.1.toml")
TOOLS_DIR = Path(__file__).resolve().parents[2]
MARKER = "USN_RCSIM_RUN"
LC_RE = re.compile(r"^LC-[0-9A-Z]+(/MD[0-9])?$")
EXIT_INVALID = 3
BALLAST_TAG = "usn_ballast"
# SCHED_IDLE ballast process i: spins `duty` of every 2 ms slice, duty = field i of the duty file
# (rewritten by the harness every sample, see ballast_duty()); dies with the inner wrapper.
SPIN = f"""import ctypes,sys,time  # {BALLAST_TAG}
ctypes.CDLL(None).prctl(1,15)  # PDEATHSIG=SIGTERM
f,i,d,t=sys.argv[1],int(sys.argv[2]),1.0,0.0
while True:
    n=time.monotonic()
    if n>t:
        t=n+0.05
        try: d=float(open(f).read().split()[i])
        except (OSError,ValueError,IndexError): pass
    if d>=1: continue
    e=n+d*0.002
    while time.monotonic()<e: pass
    time.sleep((1-d)*0.002)
"""


def load_config(path: Path = CONFIG) -> dict:
    return tomllib.loads(path.read_text())


def cpulist(cpus: list[int]) -> str:
    return ",".join(map(str, cpus))


def quota_percent(cfg: dict) -> int:
    return round(cfg["scope"]["cores"] * cfg["scope"]["f_core"] * 100)


def scope_argv(cfg: dict, unit: str, inner: list[str]) -> list[str]:
    s = cfg["scope"]
    return [
        "systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}",
        "-p", f"CPUQuota={quota_percent(cfg)}%",
        "-p", f"CPUQuotaPeriodSec={s['quota_period']}",
        "-p", f"MemoryMax={s['memory_max']}",
        "-p", f"MemorySwapMax={s['memory_swap_max']}",
        "--", *inner,
    ]  # fmt: skip


def ballast_duty(running: float, cfg: dict) -> list[float]:
    """Per-CPU ballast duty for `running` runnable product threads. The group must stay
    over-subscribed at `demand_target` CPUs: product threads (full priority) plus ballast
    fill it, so quota throttling hits every product thread equally. A saturating product
    needs no ballast (ballast only steals quota in its gaps)."""
    b = min(max(cfg["ballast"]["demand_target"] - running, 0.0), float(cfg["scope"]["cores"]))
    return [round(min(max(b - i, 0.0), 1.0), 3) for i in range(cfg["scope"]["cores"])]


def in_container(env=os.environ, containerenv: Path = Path("/run/.containerenv")) -> bool:
    return containerenv.exists() or bool(env.get("container"))


def reexec_argv(argv: list[str], env=os.environ) -> list[str]:
    """Host re-execution from inside usn-dev (ADR-0021); USN_* data paths are forwarded."""
    fwd = [f"{k}={v}" for k, v in sorted(env.items()) if k.startswith("USN_")]
    return ["distrobox-host-exec", "env", *fwd, "uv", "run", "--project", str(TOOLS_DIR),
            "usn-rcsim", *argv]  # fmt: skip


# ---------- /proc readers (proc_root is injectable for fakes) ----------


def _read(p: Path) -> str | None:
    try:
        return p.read_text(errors="ignore")
    except OSError:
        return None


def parse_stat(text: str) -> tuple[int, int, int]:
    """(ppid, utime+stime ticks, starttime) from /proc/<pid>/stat."""
    f = text.rsplit(")", 1)[1].split()
    return int(f[1]), int(f[11]) + int(f[12]), int(f[19])


def cgroup_of(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("0::"):
            return line[3:]
    return ""


def in_scope(cgroup: str, unit: str) -> bool:
    return f"{unit}.scope" in cgroup.removesuffix(" (deleted)").split("/")


def scan_scope(
    proc_root: Path,
    root_pid: int,
    unit: str,
    run_id: str,
    launchers,
    harness: int,
    since_ticks: int = 0,
    stats: dict | None = None,
):
    """Return violations for processes of the measured tree (descendants of root_pid or
    carrying the run marker in their environment). Pure function of the /proc contents.
    Environments are read only for processes started at/after since_ticks (orphans of the
    tree are younger than the run; /proc/<pid>/environ of huge old processes can block)."""
    procs = {}
    for d in proc_root.iterdir():
        if not d.name.isdigit():
            continue
        st, cg = _read(d / "stat"), _read(d / "cgroup")
        if st is None or cg is None:
            continue
        try:
            ppid, _, started = parse_stat(st)
        except (IndexError, ValueError):
            continue
        env = (_read(d / "environ") or "") if started >= since_ticks else ""
        procs[int(d.name)] = {
            "ppid": ppid,
            "cgroup": cgroup_of(cg),
            "marked": f"{MARKER}={run_id}\0" in env,
            "comm": st[st.find("(") + 1 : st.rfind(")")],
        }
    members = {root_pid} if root_pid in procs else set()
    grew = True
    while grew:
        grew = False
        for pid, p in procs.items():
            if pid not in members and p["ppid"] in members:
                members.add(pid)
                grew = True
    members |= {pid for pid, p in procs.items() if p["marked"]}
    members.discard(harness)
    out = []
    running = 0
    for pid in sorted(members):
        p = procs[pid]
        # cmdline only for members: reading it can block for seconds on some foreign processes
        raw = _read(proc_root / str(pid) / "cmdline") or ""
        argv = [a for a in raw.split("\0") if a]
        if stats is not None and BALLAST_TAG not in raw:
            running += _running_threads(proc_root / str(pid))
        names = {Path(a).name for a in argv[:2]}
        if "systemd-run" in names:  # before it moved itself into the scope
            continue
        base = {"pid": pid, "comm": p["comm"], "cgroup": p["cgroup"]}
        if not in_scope(p["cgroup"], unit):
            out.append({**base, "reason": "outside_scope"})
        elif names & set(launchers):
            out.append({**base, "reason": "container_launcher"})
    if stats is not None:
        stats["running"] = running
    return out


def _running_threads(pdir: Path) -> int:
    """Threads of one process in state R (runnable, incl. cgroup-throttled)."""
    tasks = list(pdir.glob("task/*/stat")) or [pdir / "stat"]
    return sum((_read(t) or "").rpartition(")")[2].split()[:1] == ["R"] for t in tasks)


def cpu_ticks(stat_text: str) -> dict[str, int]:
    """Busy ticks per 'cpu'/'cpuN' line of /proc/stat (user nice system irq softirq steal)."""
    res = {}
    for line in stat_text.splitlines():
        if line.startswith("cpu"):
            f = line.split()
            v = list(map(int, f[1:9]))
            res[f[0]] = v[0] + v[1] + v[2] + v[5] + v[6] + v[7]
    return res


def hygiene_verdict(start, end, wall_s, scope_cpu_s, harness_cpu_s, cfg, hz=None) -> dict:
    """metrics.md §2.2 rule: non-scope use > max_pct of all host CPUs, or of the group
    (CPUs 2-5 and siblings), invalidates the run. Scope and harness usage are subtracted;
    harness_cpu_s must not contain any scope CPU."""
    hz = hz or os.sysconf("SC_CLK_TCK")
    h = cfg["hygiene"]
    n = len([k for k in end if k != "cpu"])
    total = (end["cpu"] - start["cpu"]) / hz
    grp = sum(end[f"cpu{c}"] - start[f"cpu{c}"] for c in h["group_cpus"]) / hz
    host_pct = max(0.0, total - scope_cpu_s - harness_cpu_s) / (n * wall_s) * 100
    grp_pct = max(0.0, grp - scope_cpu_s) / (len(h["group_cpus"]) * wall_s) * 100
    return {
        "ok": host_pct <= h["max_pct"] and grp_pct <= h["max_pct"],
        "host_nonscope_pct": round(host_pct, 2),
        "group_nonscope_pct": round(grp_pct, 2),
        "max_pct": h["max_pct"],
        "host_cpus": n,
    }


# ---------- GPU ----------


def drm_enumerate(drm_root: Path = Path("/sys/class/drm")) -> list[dict]:
    out = []
    for d in sorted(drm_root.glob("renderD*")):
        vendor = (_read(d / "device/vendor") or "").strip()
        dev = (_read(d / "device/device") or "").strip()
        slot = ""
        uevent = _read(d / "device/uevent") or ""
        if m := re.search(r"^PCI_SLOT_NAME=(.+)$", uevent, re.M):
            slot = m.group(1)
        out.append({"node": d.name, "vendor": vendor, "device": dev, "pci": slot})
    return out


def igpu_env(nodes: list[dict], vendor: str) -> dict[str, str]:
    """Device-selection variables for the Intel render node (recorded; fixed by DR-AD01)."""
    for n in nodes:
        if n["vendor"] == vendor and n["pci"]:
            return {
                "DRI_PRIME": "pci-" + re.sub(r"[:.]", "_", n["pci"]),
                # "!": Mesa enumerates only this device, so the dGPU is absent from Vulkan
                "MESA_VK_DEVICE_SELECT": f"{vendor[2:]}:{n['device'][2:]}!",
            }
    return {}


def vulkan_gpus(text: str) -> list[tuple[str, str]]:
    """(vendorID, deviceType) per physical GPU in `vulkaninfo --summary`; CPU devices excluded."""
    out = []
    for blk in re.split(r"(?=vendorID\s*=)", text)[1:]:
        vendor = re.match(r"vendorID\s*=\s*(0x[0-9a-fA-F]+)", blk)
        dtype = re.search(r"deviceType\s*=\s*(\S+)", blk)
        kind = dtype.group(1) if dtype else ""
        if vendor and kind != "PHYSICAL_DEVICE_TYPE_CPU":
            out.append((vendor.group(1).lower(), kind))
    return out


def _enumerate_ok(gpus: list[tuple[str, str]], igpu_vendor: str) -> bool:
    """Exactly one GPU is visible: the integrated one (vendor alone cannot tell iGPU from dGPU)."""
    return gpus == [(igpu_vendor, "PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU")]


# ---------- inner wrapper (runs inside the scope) ----------


def own_cgroup_dir() -> Path:
    return Path("/sys/fs/cgroup") / cgroup_of(_read(Path("/proc/self/cgroup")) or "").lstrip("/")


def ballast_in_cgroup(cgdir: Path | None = None, proc_root: Path = Path("/proc")) -> bool:
    """True if a ballast process shares the caller's cgroup (False where there is no cgroup v2)."""
    pids = (_read((cgdir or own_cgroup_dir()) / "cgroup.procs") or "").split()
    return any(BALLAST_TAG in (_read(proc_root / p / "cmdline") or "") for p in pids)


def _kv(text: str | None) -> dict[str, int]:
    return {k: int(v) for k, v in (line.split() for line in (text or "").splitlines())}


def inner_main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="usn-rcsim _inner")
    ap.add_argument("--report", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--no-ballast", action="store_true")
    ap.add_argument("--duty-file", required=True)
    i = argv.index("--")
    a, cmd = ap.parse_args(argv[:i]), argv[i + 1 :]
    cfg = load_config(Path(a.config))
    cpus = cfg["scope"]["product_cpus"]
    os.sched_setaffinity(0, cpus)
    nodes = drm_enumerate()
    gpu = igpu_env(nodes, cfg["gpu"]["vendor"])
    env = {**os.environ, **(gpu if cfg["gpu"]["apply_env"] else {})}
    ballast = []
    if cfg["ballast"]["enabled"] and not a.no_ballast:
        for n, c in enumerate(cpus):
            ballast.append(
                subprocess.Popen(
                    [
                        "chrt",
                        "--idle",
                        "0",
                        "taskset",
                        "-c",
                        str(c),
                        sys.executable,
                        "-c",
                        SPIN,
                        a.duty_file,
                        str(n),
                    ]  # fmt: skip
                )
            )
    t0 = time.monotonic()
    try:
        rc = subprocess.run(["taskset", "-c", cpulist(cpus), *cmd], env=env).returncode
    except OSError as e:
        print(f"usn-rcsim: cannot start command: {e}", file=sys.stderr)
        rc = 127
    wall = time.monotonic() - t0
    for b in ballast:
        b.terminate()
    for b in ballast:
        b.wait()
    cg = own_cgroup_dir()
    stat, ev = _kv(_read(cg / "cpu.stat")), _kv(_read(cg / "memory.events"))
    Path(a.report).write_text(
        json.dumps(
            {
                "exit_code": 128 - rc if rc < 0 else rc,
                "product_wall_s": round(wall, 3),
                "cpu_usage_s": stat.get("usage_usec", 0) / 1e6,
                "nr_throttled": stat.get("nr_throttled", 0),
                "oom_kill": ev.get("oom_kill", 0),
                "memory_peak": int(_read(cg / "memory.peak") or 0),
                "affinity": sorted(cpus),
                "ballast": len(ballast),
                "drm": nodes,
                "gpu_env": gpu,
                "gpu_env_applied": bool(cfg["gpu"]["apply_env"]),
            }
        )
    )
    return 128 - rc if rc < 0 else rc


# ---------- harness ----------


def uptime_ticks() -> int:
    return int(float(Path("/proc/uptime").read_text().split()[0]) * os.sysconf("SC_CLK_TCK"))


def host_ticks() -> dict[str, int]:
    return cpu_ticks(Path("/proc/stat").read_text())


EXIT_LOCK_TIMEOUT = 4
LOCK_ENV = "USN_RCSIM_LOCK_HELD"  # inherited by children of the holder: nested run() must not wait
WAIT_LOCK_S = 3600.0
_lock_depth = 0


class LockTimeout(Exception):
    """Host-wide RC-SIM lock not obtained within --wait-lock seconds (not an invalid run)."""


def lock_path() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / "usn-rcsim.lock"


def _on_term(signum, _frame):
    raise SystemExit(128 + signum)  # unwinds through finally blocks: scope stopped, lock freed


@contextlib.contextmanager
def host_lock(wait_s: float = WAIT_LOCK_S, path: Path | None = None, poll_s: float = 0.25):
    """Host-wide advisory flock serializing measured runs (ADR-0018). Re-entrant within the
    process and for child processes of the holder. Released on exit, crash and SIGTERM."""
    global _lock_depth
    if _lock_depth or os.environ.get(LOCK_ENV):
        _lock_depth += 1
        try:
            yield
        finally:
            _lock_depth -= 1
        return
    path = path or lock_path()
    old = None
    if threading.current_thread() is threading.main_thread():
        old = signal.signal(signal.SIGTERM, _on_term)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        deadline = time.monotonic() + wait_s
        warned = False
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise LockTimeout(f"RC-SIM host lock {path} busy after {wait_s:g} s") from None
                if not warned:
                    print(f"usn-rcsim: waiting for host lock {path}", file=sys.stderr, flush=True)
                    warned = True
                time.sleep(poll_s)
        _lock_depth = 1
        os.environ[LOCK_ENV] = str(os.getpid())
        try:
            yield
        finally:
            _lock_depth = 0
            os.environ.pop(LOCK_ENV, None)
    finally:
        os.close(fd)  # drops the flock
        if old is not None:
            signal.signal(signal.SIGTERM, old)


def run(
    cfg: dict,
    lc: str,
    command: list[str],
    work: Path,
    *,
    run_id: str | None = None,
    ballast: bool = True,
    capture: bool = False,
    proc_root: Path = Path("/proc"),
    wait_lock: float = WAIT_LOCK_S,
) -> dict:
    """Run `command` in the scope; write and return the run record (valid or not).
    Holds the host lock from before the hygiene start sample until the scope has ended."""
    if not LC_RE.match(lc):
        raise ValueError(f"invalid load condition: {lc!r}")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_id = run_id or f"rcsim-{stamp}-{os.getpid()}"
    unit = f"usn-rcsim-{run_id}"
    rdir = new_run(work, run_id, command)
    report = rdir / "scope-report.json"
    duty_file = rdir / "ballast-duty"
    duty_file.write_text(" ".join(map(str, ballast_duty(1, cfg))))
    inner = [sys.executable, "-m", "usn.rcsim", "_inner", "--report", str(report),
             "--config", str(CONFIG), "--duty-file", str(duty_file)]  # fmt: skip
    if not ballast:
        inner.append("--no-ballast")
    argv = scope_argv(cfg, unit, [*inner, "--", *command])
    os.sched_setaffinity(0, cfg["scope"]["harness_cpus"])  # harness outside the product CPUs
    hz = os.sysconf("SC_CLK_TCK")
    out = open(rdir / "stdout.txt", "w") if capture else None  # noqa: SIM115
    with host_lock(wait_lock):
        since = uptime_ticks() - 1
        # Harness CPU = this process only, never children time: systemd-run execs the scoped tree,
        # so the reaped child's CPU is the scope's own and would be subtracted twice.
        h0, c0, t0 = host_ticks(), time.process_time(), time.monotonic()
        proc = subprocess.Popen(argv, env={**os.environ, MARKER: run_id}, stdout=out)
        try:
            viol, live, n, running = _watch(
                proc, cfg, unit, run_id, proc_root, since, duty_file if ballast else None
            )
        finally:
            if proc.poll() is None:
                _stop_scope(proc, unit)
            if out:
                out.close()
        wall = time.monotonic() - t0
        h1, c1 = host_ticks(), time.process_time()
    return _record(cfg, lc, command, rdir, report, run_id, unit, proc, viol, live, n, wall,
                   (h0, h1), (c0, c1), hz, running)  # fmt: skip


def _stop_scope(proc: subprocess.Popen, unit: str) -> None:
    subprocess.run(["systemctl", "--user", "stop", f"{unit}.scope"], capture_output=True)
    proc.terminate()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _unit_result(unit: str, wait_s: float = 5.0) -> str:
    """systemd's `Result` of the ended scope ("oom-kill" after an OOM kill); "" if unavailable.
    Waits until systemd has seen the scope end. A failed unit stays loaded until reset."""
    deadline = time.monotonic() + wait_s
    while True:
        p = subprocess.run(
            ["systemctl", "--user", "show", f"{unit}.scope", "-p", "ActiveState", "-p", "Result"],
            capture_output=True, text=True,
        )  # fmt: skip
        props = dict(line.split("=", 1) for line in p.stdout.splitlines() if "=" in line)
        if props.get("ActiveState") in ("failed", "inactive"):
            return props.get("Result", "")
        if p.returncode != 0 or time.monotonic() >= deadline:
            return ""
        time.sleep(0.05)


def _watch(proc, cfg, unit, run_id, proc_root, since, duty_file=None):
    viol, live, n = {}, {}, 0
    recent: list[int] = []  # runnable product threads, last 3 samples
    seen = 0
    while proc.poll() is None:
        cg = cgroup_of(_read(proc_root / str(proc.pid) / "cgroup") or "")
        if in_scope(cg, unit):  # last readout survives a scope-wide OOM kill (no inner report)
            d = Path("/sys/fs/cgroup") / cg.lstrip("/")
            live = {
                "oom_kill": _kv(_read(d / "memory.events")).get(
                    "oom_kill", live.get("oom_kill", 0)
                ),
                "memory_peak": int(_read(d / "memory.peak") or live.get("memory_peak", 0)),
                "cpu_usage_s": _kv(_read(d / "cpu.stat")).get(
                    "usage_usec", live.get("cpu_usage_s", 0) * 1e6
                )
                / 1e6,
            }
        st: dict = {}
        for v in scan_scope(proc_root, proc.pid, unit, run_id, cfg["scope_check"]["launchers"],
                            os.getpid(), since, st):  # fmt: skip
            viol.setdefault((v["pid"], v["reason"]), v)
        recent = [*recent[-2:], st["running"]]
        seen += st["running"]
        if duty_file:
            tmp = duty_file.with_suffix(".tmp")
            tmp.write_text(" ".join(map(str, ballast_duty(sum(recent) / len(recent), cfg))))
            tmp.replace(duty_file)
        n += 1
        time.sleep(cfg["scope_check"]["interval_s"])
    return viol, live, n, round(seen / n, 2) if n else None


def _record(
    cfg, lc, command, rdir, report, run_id, unit, proc, viol, live, n, wall, h, c, hz, running
):
    (h0, h1), (c0, c1) = h, c
    rep = json.loads(report.read_text()) if report.exists() else {}
    # A scope-wide OOM kill takes the inner wrapper too: no report, so account the scope CPU
    # (page faulting up to the cap) from the last live cgroup readout, else it counts as non-scope.
    # The kill may fall between polls, so systemd's unit result counts as well. Both need a live
    # readout: without one the scope was never seen and a unit of this name may be an older one.
    unit_result = _unit_result(unit) if live and not rep else ""
    killed = not rep and (live.get("oom_kill", 0) >= 1 or unit_result == "oom-kill")
    scope_cpu = rep.get("cpu_usage_s") if rep else live.get("cpu_usage_s", 0.0)
    hyg = hygiene_verdict(h0, h1, wall, scope_cpu or 0.0, c1 - c0, cfg, hz)
    violations = list(viol.values())
    valid = (bool(rep) or killed) and not violations and hyg["ok"] and n > 0
    rec = {
        "run_id": run_id,
        "profile": cfg["profile"],
        "lc": lc,
        "command": command,
        "scope_unit": f"{unit}.scope",
        "quota_percent": quota_percent(cfg),
        "valid": valid,
        "exit_code": rep.get("exit_code", proc.returncode),
        "wall_s": round(wall, 3),
        "scope_samples": n,
        "violations": violations,
        "hygiene": hyg,
        "scope": rep,
        "scope_live": live,
        "unit_result": unit_result,
        "product_running_mean": running,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (rdir / "rcsim.json").write_text(json.dumps(rec, indent=2) + "\n")
    rec["run_dir"] = str(rdir)
    return rec


# ---------- KPI-11 (a)/(d) checks ----------


def _py(*args: str) -> list[str]:
    return [sys.executable, "-m", "usn.rcsim", *args]


def run_kernel(threads: int, iters: int) -> float:
    """Reference kernel: SHA-256 over a 64 KiB buffer (releases the GIL; scales with threads)."""
    buf = os.urandom(65536)

    def work():
        for _ in range(iters):
            hashlib.sha256(buf).digest()

    ts = [threading.Thread(target=work) for _ in range(threads)]
    t0 = time.perf_counter()
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return time.perf_counter() - t0


def kernel_main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="usn-rcsim _kernel")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--iters", type=int, required=True)
    a = ap.parse_args(argv)
    print(json.dumps({"wall_s": run_kernel(a.threads, a.iters), "threads": a.threads}))
    return 0


def burn_main(argv: list[str]) -> int:
    """Saturate with busy processes for N seconds, print the wall time."""
    secs, procs = float(argv[0]), int(argv[1])
    spin = f"import time;e=time.monotonic()+{secs}\nwhile time.monotonic()<e: pass"
    ps = [subprocess.Popen([sys.executable, "-c", spin]) for _ in range(procs)]
    t0 = time.monotonic()
    for p in ps:
        p.wait()
    print(json.dumps({"wall_s": time.monotonic() - t0}))
    return 0


def alloc_main(argv: list[str]) -> int:
    """Touch memory in 128 MiB steps until `argv[0]` GiB are held (OOM kill expected)."""
    held = []
    for _ in range(int(float(argv[0]) * 8)):
        held.append(bytearray(b"\1") * (128 << 20))
    print(json.dumps({"allocated_gib": len(held) / 8}))
    return 0


def _stdout_json(rec: dict) -> dict:
    try:
        return json.loads(
            (Path(rec["run_dir"]) / "stdout.txt").read_text().strip().splitlines()[-1]
        )
    except (OSError, IndexError, ValueError):
        return {}


def _unscoped_kernel(cfg: dict, threads: int) -> float:
    cpus = cpulist(cfg["scope"]["product_cpus"])
    it = cfg["fidelity"]["kernel_iters"]
    p = subprocess.run(
        ["taskset", "-c", cpus, *_py("_kernel", "--threads", str(threads), "--iters", str(it))],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    return json.loads(p.stdout)["wall_s"]


def check_a(cfg: dict, work: Path) -> dict:
    """KPI-11 (a): scope membership/hygiene, affinity, CPU quota, OOM kill."""
    f = cfg["fidelity"]
    tag = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    res = {}
    r = run(cfg, "LC-0", ["sleep", "0.5"], work, run_id=f"chk-a-pid-{tag}")
    res["pid_in_scope"] = {"ok": r["valid"], "run_id": r["run_id"], "violations": r["violations"]}
    r = run(cfg, "LC-0", _py("_burn", "3", str(cfg["scope"]["cores"] + 2)), work,
            run_id=f"chk-a-cpu-{tag}", capture=True)  # fmt: skip
    ratio = r["scope"].get("cpu_usage_s", 0) * 100 / max(r["scope"].get("product_wall_s", 1), 1e-9)
    want = quota_percent(cfg)
    res["cpu_quota"] = {
        "ok": r["valid"] and abs(ratio - want) <= want * f["quota_tolerance"],
        "measured_percent": round(ratio, 1), "expected_percent": want, "run_id": r["run_id"],
        "nr_throttled": r["scope"].get("nr_throttled"),
    }  # fmt: skip
    code = "import os,json;print(json.dumps(sorted(os.sched_getaffinity(0))))"
    r = run(
        cfg, "LC-0", [sys.executable, "-c", code], work, run_id=f"chk-a-aff-{tag}", capture=True
    )
    got = (Path(r["run_dir"]) / "stdout.txt").read_text().strip()
    res["affinity"] = {
        "ok": r["valid"] and json.loads(got or "[]") == cfg["scope"]["product_cpus"],
        "got": got, "expected": cfg["scope"]["product_cpus"], "run_id": r["run_id"],
    }  # fmt: skip
    code = (
        "import subprocess as s;"
        "print(s.run(['vulkaninfo','--summary'],capture_output=1,text=1).stdout)"
    )
    r = run(
        cfg, "LC-0", [sys.executable, "-c", code], work, run_id=f"chk-a-gpu-{tag}", capture=True
    )
    vendors = vulkan_gpus((Path(r["run_dir"]) / "stdout.txt").read_text())
    res["dgpu_absent"] = {  # node stays visible (rootless); the API hides it
        "ok": r["valid"] and _enumerate_ok(vendors, cfg["gpu"]["vendor"]),
        "vulkan_gpus": vendors, "expected": cfg["gpu"]["vendor"], "run_id": r["run_id"],
    }  # fmt: skip
    gib_cap = float(cfg["scope"]["memory_max"].rstrip("G"))
    gib = gib_cap + 1
    r = run(cfg, "LC-0", _py("_alloc", str(gib)), work, run_id=f"chk-a-oom-{tag}", ballast=False)
    kills = max(r["scope"].get("oom_kill", 0), r["scope_live"].get("oom_kill", 0))
    peak = max(r["scope"].get("memory_peak", 0), r["scope_live"].get("memory_peak", 0))
    # Functional check, no timing: host hygiene is recorded but not required, because kernel reclaim
    # (kswapd, mm_percpu_wq) outside the scope is part of enforcing MemoryMax (issue #78).
    res["oom"] = {  # scope-wide kill also takes the inner wrapper and may fall between polls
        "ok": (kills >= 1 or r["unit_result"] == "oom-kill")
        and not r["violations"]
        and 0.9 * gib_cap * 2**30 <= peak <= gib_cap * 2**30,
        "exit_code": r["exit_code"], "oom_kill": kills, "unit_result": r["unit_result"],
        "hygiene": r["hygiene"],
        "peak_gib": round(peak / 2**30, 2), "run_id": r["run_id"],
    }  # fmt: skip
    return {"ok": all(c["ok"] for c in res.values()), "checks": res}


def check_d(cfg: dict, work: Path) -> dict:
    """KPI-11 (d): single-thread kernel and multi-thread micro-benchmark vs dev PC (1/f_core)."""
    f = cfg["fidelity"]
    tag = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    want = 1 / cfg["scope"]["f_core"]
    res = {}
    for name, threads in (("single_thread", 1), ("multi_thread", cfg["scope"]["cores"])):
        ref = _unscoped_kernel(cfg, threads)
        entry = {"threads": threads, "t_ref_s": round(ref, 3), "expected_slowdown": want}
        for label, ballast in (("ballast", True), ("no_ballast", False)):
            r = run(cfg, "LC-0", _py("_kernel", "--threads", str(threads), "--iters",
                    str(f["kernel_iters"])), work, run_id=f"chk-d-{name}-{label}-{tag}",
                    ballast=ballast, capture=True)  # fmt: skip
            t = _stdout_json(r).get("wall_s", float("nan"))
            entry[label] = {"t_s": round(t, 3), "slowdown": round(t / ref, 2),
                            "valid": r["valid"], "run_id": r["run_id"]}  # fmt: skip
        b = entry["ballast"]
        entry["ok"] = b["valid"] and abs(b["slowdown"] / want - 1) <= f["slowdown_tolerance"]
        res[name] = entry
    return {"ok": all(c["ok"] for c in res.values()), "checks": res}


# ---------- CLI ----------


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    hidden = {
        "_inner": inner_main,
        "_kernel": kernel_main,
        "_burn": burn_main,
        "_alloc": alloc_main,
    }
    if argv and argv[0] in hidden:
        return hidden[argv[0]](argv[1:])
    if in_container():
        os.execvp("distrobox-host-exec", reexec_argv(argv))
    ap = argparse.ArgumentParser(prog="usn-rcsim")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="usn-rcsim run --lc LC [--no-ballast] -- COMMAND...")
    r.add_argument("--lc", required=True)
    r.add_argument("--run-id")
    r.add_argument("--no-ballast", action="store_true")
    c = sub.add_parser("check", help="usn-rcsim check --kpi11 a,d")
    c.add_argument("--kpi11", default="a,d")
    b = sub.add_parser("bcal", help="usn-rcsim bcal --version v0.1 [--lc LC] [--run-id ID]")
    b.add_argument("--version", required=True)
    b.add_argument("--lc", default="LC-0")
    b.add_argument("--run-id")
    for sp in (r, c, b):
        sp.add_argument("--wait-lock", type=float, default=WAIT_LOCK_S, metavar="SECONDS",
                        help="max wait for the host-wide RC-SIM lock (default 3600)")  # fmt: skip
    cmd: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1 :]
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
    except PathError as e:
        return fail_json(e)
    cfg = load_config()
    try:
        return _dispatch(a, ap, cmd, cfg, work)
    except LockTimeout as e:
        print(json.dumps({"ok": False, "error": str(e), "lock_timeout": True}))
        return EXIT_LOCK_TIMEOUT


def _dispatch(a, ap, cmd, cfg, work) -> int:
    if a.cmd == "run":
        if not cmd:
            ap.error("command required after --")
        try:
            rec = run(cfg, a.lc, cmd, work, run_id=a.run_id, ballast=not a.no_ballast,
                      wait_lock=a.wait_lock)  # fmt: skip
        except (ValueError, FileExistsError) as e:
            print(json.dumps({"ok": False, "error": str(e)}))
            return 1
        print(json.dumps({"ok": rec["valid"], **rec}))
        return rec["exit_code"] if rec["valid"] else EXIT_INVALID
    if a.cmd == "bcal":
        from usn import bcal

        with host_lock(a.wait_lock):
            return bcal.bcal_cmd(cfg, work, a.version, a.lc, a.run_id)
    sel = {k.strip() for k in a.kpi11.split(",")}
    if not sel <= {"a", "d"}:
        ap.error("--kpi11 accepts a,d")
    out = {"profile": cfg["profile"]}
    with host_lock(a.wait_lock):  # whole check incl. unscoped reference kernels
        if "a" in sel:
            out["a"] = check_a(cfg, work)
        if "d" in sel:
            out["d"] = check_d(cfg, work)
    out["ok"] = all(out[k]["ok"] for k in sel)
    print(json.dumps(out))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
