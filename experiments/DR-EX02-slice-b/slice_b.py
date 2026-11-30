# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX02 slice B harness (WP-M1-35), disposable spike code (ADR-0022).

Run with the tools env: uv run --project tools python experiments/DR-EX02-slice-b/slice_b.py CMD

host-check   host-runnability of the Godot dev build and the nested-Gamescope prerequisites
run          one nested-Gamescope session (ui | play | probe) -> JSON on stdout, details under
             $USN_WORK_DIR/runs/ID/
sweep        DR-EX03 quantum sweep (forced PipeWire clock.force-quantum) over `play` runs
Everything is read from environment variables: USN_WORK_DIR (outputs), USN_GODOT (binary,
default ~/.local/share/usn-godot/Godot_v4.7.2-stable_linux.x86_64).
"""

import argparse
import contextlib
import fcntl
import json
import math
import os
import queue
import re
import signal
import statistics
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

from usn import audio, rcsim
from usn.paths import resolve

HERE = Path(__file__).resolve().parent
PROJECT = HERE / "godot"
GODOT_VERSION = "4.7.2-stable"
GODOT = Path(
    os.environ.get(
        "USN_GODOT",
        Path.home() / ".local/share/usn-godot" / f"Godot_v{GODOT_VERSION}_linux.x86_64",
    )
)
SOURCE = "usn_at02_mic.monitor"
SINK = "usn_at02_mic"
SONG = "version-modern"  # DS-FIX song, usn-fixtures generate --set ds-fix-audio


def out(obj: dict) -> int:
    print(json.dumps(obj, sort_keys=True))
    return 0 if obj.get("ok", True) else 1


# ---------------------------------------------------------------- virtual gamepad (uinput)

_EV_SYN, _EV_KEY, _EV_ABS = 0, 1, 3
_BTN = {
    "a": 0x130,
    "b": 0x131,
    "x": 0x133,
    "y": 0x134,
    "lb": 0x136,
    "rb": 0x137,
    "back": 0x13A,
    "start": 0x13B,
    "guide": 0x13C,
    "ls": 0x13D,
    "rs": 0x13E,
}
_ABS_X, _ABS_Y, _ABS_HAT0X, _ABS_HAT0Y = 0x00, 0x01, 0x10, 0x11


def _ioc(n: int, size: int = 4, w: bool = True) -> int:
    return ((1 if w else 0) << 30) | (size << 16) | (0x55 << 8) | n


class VirtualPad:
    """Xbox-360-like gamepad (USB 045e:028e) through /dev/uinput (stdlib only)."""

    def __init__(self) -> None:
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, _ioc(100), _EV_KEY)  # UI_SET_EVBIT
        fcntl.ioctl(self.fd, _ioc(100), _EV_ABS)
        for code in _BTN.values():
            fcntl.ioctl(self.fd, _ioc(101), code)  # UI_SET_KEYBIT
        absmin, absmax = [0] * 64, [0] * 64
        for code in (_ABS_X, _ABS_Y):
            fcntl.ioctl(self.fd, _ioc(103), code)  # UI_SET_ABSBIT
            absmin[code], absmax[code] = -32768, 32767
        for code in (_ABS_HAT0X, _ABS_HAT0Y):
            fcntl.ioctl(self.fd, _ioc(103), code)
            absmin[code], absmax[code] = -1, 1
        dev = struct.pack("80sHHHHI", b"usn slice pad", 3, 0x045E, 0x028E, 0x0114, 0)
        dev += (
            struct.pack("64i", *absmax)
            + struct.pack("64i", *absmin)
            + bytes(64 * 4 * 2)
        )
        os.write(self.fd, dev)
        fcntl.ioctl(self.fd, _ioc(1, 0, False))  # UI_DEV_CREATE

    def _emit(self, typ: int, code: int, val: int) -> None:
        os.write(self.fd, struct.pack("qqHHi", 0, 0, typ, code, val))

    def _sync(self) -> None:
        self._emit(_EV_SYN, 0, 0)

    def press(self, name: str, hold: float = 0.08) -> None:
        if name in _BTN:
            self._emit(_EV_KEY, _BTN[name], 1)
            self._sync()
            time.sleep(hold)
            self._emit(_EV_KEY, _BTN[name], 0)
        else:
            axis, val = {
                "up": (_ABS_HAT0Y, -1),
                "down": (_ABS_HAT0Y, 1),
                "left": (_ABS_HAT0X, -1),
                "right": (_ABS_HAT0X, 1),
            }[name]
            self._emit(_EV_ABS, axis, val)
            self._sync()
            time.sleep(hold)
            self._emit(_EV_ABS, axis, 0)
        self._sync()

    def close(self) -> None:
        with contextlib.suppress(OSError):
            fcntl.ioctl(self.fd, _ioc(2, 0, False))  # UI_DEV_DESTROY
        os.close(self.fd)


# ---------------------------------------------------------------- host-check


def host_check(_a) -> int:
    res: dict = {"godot_binary": str(GODOT), "godot_exists": GODOT.exists()}
    res["in_container"] = (
        Path("/run/.containerenv").exists() or Path("/.dockerenv").exists()
    )
    res["distrobox_env"] = bool(
        os.environ.get("DISTROBOX_ENTER_PATH") or os.environ.get("CONTAINER_ID")
    )
    if GODOT.exists():
        v = subprocess.run(
            [str(GODOT), "--headless", "--version"], capture_output=True, text=True
        )
        res["godot_version"] = v.stdout.strip()
        ldd = subprocess.run(["ldd", str(GODOT)], capture_output=True, text=True).stdout
        res["missing_libs"] = [
            ln.split()[0] for ln in ldd.splitlines() if "not found" in ln
        ]
    g = subprocess.run(["gamescope", "--version"], capture_output=True, text=True)
    res["gamescope"] = (
        re.sub(r"\x1b\[[0-9;]*m", "", (g.stdout + g.stderr)).strip().splitlines()[-1]
        if g.returncode == 0
        else None
    )
    pw = subprocess.run(["pw-cli", "info", "0"], capture_output=True, text=True)
    res["pipewire"] = pw.returncode == 0
    res["uinput_writable"] = os.access("/dev/uinput", os.W_OK)
    res["build_toolchain_needed"] = False
    res["ok"] = bool(
        res["godot_exists"]
        and not res.get("missing_libs")
        and not res["in_container"]
        and res["gamescope"]
        and res["pipewire"]
    )
    return out(res)


# ---------------------------------------------------------------- session


def pw_quantum(q: int) -> None:
    subprocess.run(
        ["pw-metadata", "-n", "settings", "0", "clock.force-quantum", str(q)],
        check=False,
        capture_output=True,
    )


def pw_top_errors(seconds: int = 3) -> list[str]:
    """Raw pw-top lines of the running slice nodes and the AT-02 sink (ERR column = xruns counted by PipeWire)."""
    p = subprocess.run(
        ["pw-top", "-b", "-n", str(seconds)], capture_output=True, text=True, timeout=30
    )
    return [
        ln
        for ln in p.stdout.splitlines()
        if re.search(r"^R\s.*(usn-slice-b|usn_at02_mic)\s*$", ln)
    ]


def find_godot() -> int:
    """PID of the engine process (argv[0] is the binary; the shell wrappers only mention it)."""
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            with contextlib.suppress(OSError):
                if (d / "cmdline").read_bytes().split(b"\0")[0] == str(GODOT).encode():
                    return int(d.name)
    raise RuntimeError("engine process not found")


def run_session(a, run_dir: Path) -> dict:
    work = resolve("USN_WORK_DIR")
    fx = work / "fixtures"
    if not (fx / f"{SONG}.wav").exists():
        subprocess.run(
            ["usn-fixtures", "generate", "--set", "ds-fix-audio"],
            check=True,
            capture_output=True,
        )
    run_dir.mkdir(parents=True, exist_ok=True)
    audio.setup()
    song, notes = fx / f"{SONG}.wav", fx / f"{SONG}.notes.json"
    if (
        a.mode == "probe"
    ):  # steady tone: capture-discontinuity method (DR-EX03 fallback)
        song, notes = run_dir / "tone.wav", None
        audio.write_wav(song, [audio.tone(4.0)])
    result_json = run_dir / "godot.json"
    result_json.unlink(missing_ok=True)
    if not (PROJECT / ".godot").exists():
        subprocess.run(
            [str(GODOT), "--headless", "--import", "--path", str(PROJECT)],
            check=True,
            capture_output=True,
            timeout=300,
        )
    args = [
        f"--song={song}",
        f"--out={result_json}",
        f"--duration={a.duration}",
        f"--shots={run_dir}",
    ]
    if notes:
        args.append(f"--notes={notes}")
    if a.mode != "ui":
        args.append("--autoplay")
    env = dict(os.environ, PULSE_SINK=SINK, PULSE_SOURCE=SOURCE)
    if a.igpu:  # same selection variables RC-SIM exports to the product
        env.update(
            rcsim.igpu_env(rcsim.drm_enumerate(), rcsim.load_config()["gpu"]["vendor"])
        )
    # The exported variables alone do not move Gamescope's compositor off the dGPU (measured:
    # cross-GPU copies, ~40 fps); it needs its own device flag.
    prefer = (
        ["--prefer-vk-device", env["MESA_VK_DEVICE_SELECT"].rstrip("!")]
        if "MESA_VK_DEVICE_SELECT" in env
        else []
    )
    cmd = [
        "gamescope",
        "--backend",
        a.backend,
        *prefer,
        "-W",
        "1920",
        "-H",
        "1080",
        "-w",
        "1920",
        "-h",
        "1080",
        "-r",
        "60",
        "--",
        str(GODOT),
        "--path",
        str(PROJECT),
        "--display-driver",
        "x11",
        "--audio-driver",
        "PulseAudio",
        *(
            ["--audio-output-latency", str(a.output_latency)]
            if getattr(a, "output_latency", None)
            else []
        ),
        "--",
    ] + args
    lines: queue.Queue[str] = queue.Queue()
    log = (run_dir / "godot.log").open("w")
    proc = subprocess.Popen(
        cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )

    def pump() -> None:
        for ln in proc.stdout:
            log.write(ln)
            lines.put(ln)

    threading.Thread(target=pump, daemon=True).start()
    rec = None
    if a.mode == "probe":
        rec = audio.record(run_dir / "monitor.wav", a.duration + 30, channels=1)
    nav: list[dict] = []
    pad = None
    try:
        if a.mode == "ui":
            pad = VirtualPad()
            nav = drive_ui(pad, lines)
        pwtop: list[str] = []
        if a.mode != "ui":
            t_end = time.time() + a.duration * 0.5
            while time.time() < t_end and proc.poll() is None:
                time.sleep(0.2)
            if getattr(
                a, "induce_xrun", False
            ):  # freeze the engine 200 ms: one deliberate xrun
                pid = find_godot()
                os.kill(pid, signal.SIGSTOP)
                time.sleep(0.2)
                os.kill(pid, signal.SIGCONT)
                time.sleep(1.0)
            pwtop = pw_top_errors(3)
        if a.mode == "ui" and not all(n["ok"] for n in nav):
            proc.kill()  # flow failed: the menu never ends by itself
        proc.wait(timeout=a.duration + 60)
    finally:
        if rec:
            rec.terminate()
            rec.wait()
        if pad:
            pad.close()
        if proc.poll() is None:
            proc.kill()
        log.close()
    res: dict = {
        "gamescope_exit": proc.returncode,
        "nav": nav,
        "pw_top": pwtop if a.mode != "ui" else [],
    }
    if result_json.exists():
        res["godot"] = json.loads(result_json.read_text())
    if rec and (run_dir / "monitor.wav").exists():
        cap, rate = audio.read_wav(run_dir / "monitor.wav")
        loud = [i for i, v in enumerate(cap[0]) if abs(v) > 0.1]
        # steady part only: drop 1 s after the first and before the last tone sample
        res["discontinuity"] = (
            audio.discontinuities(
                cap[0][loud[0] + rate : loud[-1] - rate], audio.TONE_HZ, rate
            )
            if loud
            else {"ok": False, "error": "no tone captured"}
        )
    return res


def wait_event(lines: "queue.Queue[str]", pred, timeout: float = 30.0) -> dict | None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            ln = lines.get(timeout=0.5)
        except queue.Empty:
            continue
        if ln.startswith('{"'):
            with contextlib.suppress(ValueError):
                ev = json.loads(ln)
                if pred(ev):
                    return ev
    return None


def drive_ui(pad: VirtualPad, lines) -> list[dict]:
    """Controller flow: focus Play -> Down -> Language -> A (de) -> A (en) -> Up -> Play -> A."""
    steps = [
        ("wait", None, lambda e: e["ev"] == "focus" and e["button"] == "play"),
        (
            "down",
            "language focused",
            lambda e: e["ev"] == "focus" and e["button"] == "language",
        ),
        ("a", "locale de", lambda e: e["ev"] == "locale" and e["locale"] == "de"),
        ("a", "locale en", lambda e: e["ev"] == "locale" and e["locale"] == "en"),
        ("up", "play focused", lambda e: e["ev"] == "focus" and e["button"] == "play"),
        ("a", "play started", lambda e: e["ev"] == "play"),
    ]
    got = []
    for button, label, pred in steps:
        if button == "wait":
            ok = wait_event(lines, pred, 60) is not None
            label = "menu ready"
            time.sleep(1.0)  # let the pad device appear to the engine
        else:
            pad.press(button)
            ev = wait_event(lines, pred, 10)
            ok = ev is not None
            if ev and ev["ev"] == "locale":
                label += f" ({ev['play']} / {ev['language']})"
        got.append({"step": label, "button": button, "ok": ok})
        if not ok:
            break
    return got


# ---------------------------------------------------------------- analysis


def analyze_pitch(g: dict, notes_path: Path) -> dict:
    """Diagnostic only (ML-E1/E2 not credited): apparent chain delay and live-pitch agreement.

    Detection time stamps are song positions (heard-position estimate) at the moment a frame was
    handed to the main thread, minus its age; the delay found here is that chain's offset to the
    truth (capture path + 16 ms half window + estimation error), not a calibrated latency."""
    truth = json.loads(notes_path.read_text())["notes"]
    length = g["pitch"]["song_len_s"]
    series = [s for s in g["pitch"]["series"] if s[0] >= 0]

    def note_at(t: float):
        t %= length
        return next((n for n in truth if n["start_s"] <= t < n["end_s"]), None)

    best = (-1.0, 0.0)
    for lag_ms in range(0, 400, 5):
        agree = sum(
            (s[1] > 0) == (note_at(s[0] - lag_ms / 1000) is not None) for s in series
        ) / max(len(series), 1)
        best = max(best, (agree, float(lag_ms)))
    lag = best[1] / 1000
    errs, octave, inside = [], 0, 0
    for t, f0, _c in series:
        n = note_at(t - lag)
        tt = (t - lag) % length
        if n and n["start_s"] + 0.06 < tt < n["end_s"] - 0.06:
            inside += 1
            if f0 > 0:
                cents = 1200 * math.log2(f0 / n["f0_hz"])
                errs.append(cents)
                octave += abs(abs(cents) - 1200) < 100
    abserr = [abs(c) for c in errs]
    return {
        "apparent_delay_ms": best[1],
        "voiced_agreement": round(best[0], 3),
        "frames_inside_notes": inside,
        "voiced_inside_notes": len(errs),
        "within_50_cents": round(sum(e <= 50 for e in abserr) / max(inside, 1), 3),
        "median_abs_cents": round(statistics.median(abserr), 1) if abserr else None,
        "octave_errors": octave,
    }


def summarise(res: dict, mode: str) -> dict:
    g = res.get("godot")
    s: dict = {"gamescope_exit": res["gamescope_exit"]}
    if g:
        s.update(
            adapter=g["adapter"],
            rendering=g["rendering_method"],
            display=g["display_driver"],
            window=g["window_size"],
            frames=g["frames"],
            capture=g["capture"],
            rss_peak_mb=round(g["rss_peak_kb"] / 1024, 1),
            cpu_s=round(g["cpu_s"], 2),
            detect_us=[g["pitch"]["detect_us_p50"], g["pitch"]["detect_us_max"]],
        )
        audio_ev = next(e for e in g["events"] if e["ev"] == "audio")
        s["audio"] = {
            k: audio_ev[k]
            for k in ("driver", "mix_rate", "output_latency_s", "overrun_underrun_api")
        }
        if mode == "play":
            s["pitch"] = analyze_pitch(
                g, resolve("USN_WORK_DIR") / "fixtures" / f"{SONG}.notes.json"
            )
        joy = [e for e in g["events"] if e["ev"] in ("joy_button", "joy_axis")]
        s["joy_events"] = len(joy)
        s["locale_events"] = [
            (e["locale"], e["play"]) for e in g["events"] if e["ev"] == "locale"
        ]
        s["focus_events"] = [e["button"] for e in g["events"] if e["ev"] == "focus"]
    if res["nav"]:
        s["nav"] = res["nav"]
    if res["pw_top"]:
        # QUANT of the running nodes: graph driver (null sink), engine playback and capture streams
        quant = {}
        for ln in res["pw_top"]:
            f = ln.split()
            if f[0] == "R" and f[-1] == "usn_at02_mic":
                quant["graph"] = int(f[2])
            elif f[0] == "R" and "S16LE" in f:
                quant[
                    "engine_out" if f[f.index("S16LE") + 1] == "2" else "engine_in"
                ] = int(f[2])
        s["quant"] = quant
        err: dict[
            str, int
        ] = {}  # ERR is cumulative per node; keep the last (largest) reading
        for ln in res["pw_top"]:
            f = ln.split()
            err[f[1]] = max(err.get(f[1], 0), int(f[8]))
        s["pw_top_err"] = sum(err.values())
        s["pw_top"] = res["pw_top"]
    if "discontinuity" in res:
        d = res["discontinuity"]
        ev = d.get("events", [])
        s["discontinuity"] = {k: d[k] for k in d if k != "events"} | {
            "dropouts": [
                (round(e["start_s"], 2), e["samples"])
                for e in ev
                if e["kind"] == "dropout"
            ],
            "phase_events": sum(e["kind"] == "phase" for e in ev),
        }
    return s


def cmd_run(a) -> int:
    rid = a.run_id or f"slice-b-{a.mode}-{int(time.time())}"
    run_dir = resolve("USN_WORK_DIR") / "runs" / rid
    res = run_session(a, run_dir)
    summary = summarise(res, a.mode) | {
        "run_id": rid,
        "mode": a.mode,
        "backend": a.backend,
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=1))
    ok = (
        res["gamescope_exit"] == 0
        and "godot" in res
        and (a.mode != "ui" or all(n["ok"] for n in res["nav"]))
    )
    return out({"ok": ok, **summary})


def cmd_sweep(a) -> int:
    rows = []
    # graph quantum sweep at the engine's default output latency, then engine output-latency
    # sweep at the 256-sample graph quantum
    grid = [(q, None) for q in a.quanta] + [(256, ms) for ms in a.latencies]
    try:
        for q, lat in grid:
            pw_quantum(q)
            time.sleep(1.0)
            for mode in ("play", "probe"):
                rid = f"slice-b-q{q}-l{lat or 'def'}-{mode}-{int(time.time())}"
                ns = argparse.Namespace(
                    mode=mode,
                    duration=a.duration,
                    backend=a.backend,
                    igpu=a.igpu,
                    run_id=rid,
                    output_latency=lat,
                )
                res = run_session(ns, resolve("USN_WORK_DIR") / "runs" / rid)
                rows.append(
                    {
                        "quantum": q,
                        "output_latency_ms": lat,
                        "mode": mode,
                        "run_id": rid,
                        **summarise(res, mode),
                    }
                )
    finally:
        pw_quantum(0)
    p = resolve("USN_WORK_DIR") / "runs" / f"slice-b-sweep-{int(time.time())}.json"
    p.write_text(json.dumps(rows, indent=1))
    return out({"ok": True, "sweep": str(p), "rows": len(rows)})


def main() -> int:
    ap = argparse.ArgumentParser(prog="slice_b")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("host-check")
    r = sub.add_parser("run")
    r.add_argument("--mode", choices=["ui", "play", "probe"], default="play")
    r.add_argument("--duration", type=float, default=20)
    r.add_argument(
        "--backend", choices=["headless", "wayland", "sdl"], default="headless"
    )
    r.add_argument("--run-id")
    r.add_argument(
        "--induce-xrun",
        action="store_true",
        help="SIGSTOP the engine 200 ms mid-run (observability check)",
    )
    r.add_argument(
        "--output-latency", type=int, help="Godot --audio-output-latency (ms)"
    )
    r.add_argument(
        "--igpu", action="store_true", help="select the Intel iGPU (as RC-SIM does)"
    )
    s = sub.add_parser("sweep")
    s.add_argument("--quanta", type=int, nargs="+", default=[128, 256, 512, 1024, 2048])
    s.add_argument(
        "--latencies",
        type=int,
        nargs="*",
        default=[5, 10, 20, 40],
        help="Godot --audio-output-latency (ms)",
    )
    s.add_argument("--duration", type=float, default=15)
    s.add_argument("--igpu", action="store_true")
    s.add_argument(
        "--backend", choices=["headless", "wayland", "sdl"], default="headless"
    )
    a = ap.parse_args()
    return {"host-check": host_check, "run": cmd_run, "sweep": cmd_sweep}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
