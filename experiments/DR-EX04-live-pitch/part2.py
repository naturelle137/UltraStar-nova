# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX04 part 2 (disposable spike, ADR-0022): DS-SYN and DS-REC-R v1 through AT-02, the
walking-skeleton method from the product pitch log, the part 1 prototypes from the stored capture.
Rules: README.md P2.1-P2.4 (pre-registered). Subcommands are registered by dr_ex04.py."""

import json
import math
import os
import shutil
import subprocess
import sys
import time
import wave
from itertools import combinations
from pathlib import Path

import detectors as dt
import dr_ex04 as p1
import numpy as np
from usn import audio, eventlog, metrics, productrun, rcsim, replay, stats
from usn.paths import REPO_ROOT

SR = dt.SR
HOP50 = SR // 100  # product frame hop (samples; native MPM, ADR-0031: 100 frames/s)
WIN50 = 2048  # product window (samples)
PAD_BLOCK = -(-WIN50 // HOP50) * HOP50  # window block padded to whole frames
DELAY_S = WIN50 / 2 / SR  # algorithmic delay: half a window (usn_pitch::mpm::DELAY_S)
STIM_PAD = 960  # stimulus length multiple (unchanged since part 2)
REC = "runs/ds-rec-r-v1"
LEAD_S = 0.5  # silence before every DS-SYN segment
EDGE_S = 0.040  # reading B
RUN_GAP_S = 0.015
QUANTUM = 1024
RESIDUAL_RMS = 0.03
ATTEMPTS = 3
PROTOTYPES = ("yin", "mpm", "acf")
LIVE = ("usn-pitch", *PROTOTYPES)
TUNED = {
    "yin-vmax0.3": ("yin", "voiced_max", 0.3),
    "yin-vmax0.5": ("yin", "voiced_max", 0.5),
    "mpm-vmin0.6": ("mpm", "voiced_min", 0.6),
    "mpm-vmin0.4": ("mpm", "voiced_min", 0.4),
}
F = {"ds-syn": 0.98, "ds-rec-r": 0.90}  # TL-K4.S F (metrics.md)
JUDGED_SYN = "clean-pure"
KEYS = ("rpa", "rpa_folded", "octave_error", "voicing_recall", "voicing_false_alarm")
CRATE = REPO_ROOT / "product"
PITCH_BIN = Path(os.environ.get("USN_MPM_WAV", "")) if os.environ.get("USN_MPM_WAV") else None  # native MPM on a WAV (mpm_wav.rs, built by p2-bench)


# ---------------------------------------------------------------- audio helpers
def read_mono(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2 or w.getframerate() != SR:
            raise ValueError("need 48 kHz 16-bit PCM")
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        return pcm[:: w.getnchannels()].astype(np.float32) / 32768


def write_exact(path: Path, x: np.ndarray) -> None:
    """16-bit WAV that gives back `read_mono` samples bit for bit (scale 32768, not 32767)."""
    pcm = np.clip(np.round(x * 32768.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def native(x: np.ndarray, tmp: Path) -> list[dict]:
    """Frames of the native MPM (`usn_pitch::mpm::analyze`, tool mpm_wav) on samples x."""
    write_exact(tmp, x)
    out = subprocess.run(
        [str(PITCH_BIN), str(tmp)], capture_output=True, text=True, check=True
    )
    tmp.unlink()
    return json.loads(out.stdout)["frames"]


def align_offset(capture: np.ndarray, ref: np.ndarray) -> int:
    """Sample offset of ref inside capture: maximum cross-correlation (rule of usn.replay)."""
    n = 1 << math.ceil(math.log2(len(capture) + len(ref)))
    c = np.fft.irfft(np.fft.rfft(capture, n) * np.conj(np.fft.rfft(ref, n)), n)
    return int(np.argmax(c[: len(capture) - len(ref) + 1]))


def capture_check(capture: np.ndarray, ref: np.ndarray, offset: int) -> dict:
    got = capture[offset : offset + len(ref)].astype(np.float64)
    ref = ref.astype(np.float64)
    err = got - ref
    blocks = sum(
        float(np.sqrt(np.mean(err[i : i + QUANTUM] ** 2))) > RESIDUAL_RMS
        for i in range(0, len(ref), QUANTUM)
    )
    return {
        "offset_samples": offset,
        "gain": float(np.dot(got, ref) / np.dot(ref, ref)),
        "max_abs_residual": float(np.max(np.abs(err))),
        "bad_blocks": int(blocks),
    }


# ---------------------------------------------------------------- product frames -> WAV time
def product_offset(product: list[dict], wav: np.ndarray, tmp: Path) -> dict:
    """Capture sample offset K of WAV sample 0 in the product's frame grid, from the product's
    own frames against the native detector on the WAV (no reference truth). Product frame i ends
    at capture sample (i + 1) * HOP50, i.e. WAV sample (i + 1) * HOP50 - K."""
    nat = native(wav, tmp)
    pv = np.array([f["f0_hz"] or np.nan for f in product])
    nv = np.array([f["f0_hz"] or np.nan for f in nat])
    voiced = np.flatnonzero(~np.isnan(nv))
    sel = voiced[:: max(1, len(voiced) // 600)]
    scores = []
    for j in range(max(1, len(pv) - sel[-1])):
        with np.errstate(invalid="ignore"):
            scores.append(np.sum(np.abs(1200 * np.log2(pv[sel + j] / nv[sel])) < 30))
    j = int(np.argmax(scores))
    candidates = np.arange(j * HOP50 - 2 * HOP50, j * HOP50 + 2 * HOP50 + 1)
    probes = [
        int(i + j)
        for i in voiced[:: max(1, len(voiced) // 60)]
        if not np.isnan(pv[i + j])
    ]
    errors = {int(k): [] for k in candidates}
    alive = list(errors)
    for m in probes:
        windows = []
        for k in alive:
            end = (m + 1) * HOP50 - k
            w = np.zeros(PAD_BLOCK, dtype=np.float32)
            lo = max(0, end - WIN50)
            if end > 0:  # samples outside the WAV are silence
                part = wav[lo:end]
                at = PAD_BLOCK - (end - lo)
                w[at : at + len(part)] = part
            windows.append(w)
        n_hop = PAD_BLOCK // HOP50
        got = native(np.concatenate(windows), tmp)[
            n_hop - 1 :: n_hop
        ]  # frame (k+1)*n_hop-1 = window k in full
        for k, f in zip(alive, got, strict=True):
            f0 = f["f0_hz"]
            errors[k].append(1e9 if f0 is None else abs(metrics.cents(f0, pv[m])))
        best = min(np.median(errors[k]) for k in alive)
        alive = [k for k in alive if np.median(errors[k]) <= best + 0.5]
        if len(alive) == 1 and len(errors[alive[0]]) >= 10:
            break
    k = min(alive, key=lambda k: (np.median(errors[k]), np.mean(errors[k])))
    # verification over every product frame inside the WAV
    shift, lead = divmod(k, HOP50)
    full = native(np.concatenate([np.zeros(lead, dtype=np.float32), wav]), tmp)
    pairs = [
        (product[i + shift], f)
        for i, f in enumerate(full)
        if 0 <= i + shift < len(product)
    ]
    same = sum(a["f0_hz"] == b["f0_hz"] for a, b in pairs)
    return {
        "k_samples": int(k),
        "frames_compared": len(pairs),
        "frames_identical_share": same / len(pairs),
    }


def to_wav_time(frames: list[dict], k: int, duration_s: float) -> list[dict]:
    """Frame i is stamped at the centre of its window, which ends at capture sample (i + 1) * HOP;
    the stamp origin cancels (t0 = stamp of frame 0)."""
    t0 = frames[0]["t_s"]
    out = []
    for f in frames:
        t = f["t_s"] - t0 + (HOP50 / SR - DELAY_S) - k / SR
        if -0.02 <= t <= duration_s:
            out.append({"t_s": round(t, 6), "f0_hz": f["f0_hz"], "onset": f["onset"]})
    return out


# ---------------------------------------------------------------- stimuli
def syn_stimulus(cond: str, out: Path) -> list[dict]:
    parts, segments, pos = [], [], 0
    for song, _c, x, _t in p1.load_set([cond]):
        peak = float(np.max(np.abs(x))) or 1.0
        seg = np.concatenate(
            [np.zeros(round(LEAD_S * SR)), (0.5 / peak) * x.astype(np.float64)]
        )
        seg = np.concatenate([seg, np.zeros(-len(seg) % STIM_PAD)])
        segments.append(
            {"song": song, "start": pos + round(LEAD_S * SR), "samples": len(x)}
        )
        parts.append(seg)
        pos += len(seg)
    productrun.write_wav(out, np.concatenate([*parts, np.zeros(SR // 2)]))
    return segments


def stimuli(cap: Path, work: Path) -> list[dict]:
    out = []
    for cond in p1.CONDITIONS:
        wav = cap / f"syn-{cond}.wav"
        segments = syn_stimulus(cond, wav)
        out.append(
            {
                "id": f"syn-{cond}",
                "set": "ds-syn",
                "wav": str(wav),
                "segments": segments,
            }
        )
    manifests = sorted((work / REC).glob("*.manifest.json"))
    if len(manifests) != 15:
        raise ValueError(f"DS-REC-R v1 needs 15 manifests, found {len(manifests)}")
    for m in manifests:
        data, wav = replay.validate(m, work)
        take = m.name.removesuffix(".manifest.json")
        out.append(
            {
                "id": take,
                "set": "ds-rec-r",
                "wav": str(wav),
                "truth": str(work / data["truth"]),
            }
        )
    return out


# ---------------------------------------------------------------- AT-02 + product
def silent_song(d: Path, seconds: float) -> Path:
    beats = int(seconds / 0.0625)  # 240 BPM
    (d / "silent.txt").write_text(
        "#VERSION:1.0.0\n#TITLE:capture\n#ARTIST:usn\n#AUDIO:silent.wav\n#BPM:240\n#GAP:0\n"
        f": 0 {beats} 0 la\nE\n"
    )
    productrun.write_wav(d / "silent.wav", np.zeros(round((seconds + 0.5) * SR)))
    return d / "silent.txt"


def capture_one(d: Path, wav: Path) -> dict:
    """Play `wav` into a private mono null sink while the product sings from it and a recorder
    stores the same monitor."""
    d.mkdir(parents=True)
    x = read_mono(wav)
    seconds = len(x) / SR
    txt = silent_song(d, seconds + 6.0)
    cap_wav, log = d / "capture.wav", d / "pitch.json"
    procs = []
    with productrun.NullSink("out") as out:
        mic = f"usn_ex04_mic_{os.getpid()}_{int(time.time())}"
        module, err = audio._load(mic, 1)
        if module is None:
            raise RuntimeError(err)
        try:
            flags = [
                f"--usn-song={txt}",
                f"--usn-mic=device:{mic}",
                f"--usn-pitch-log={log}",
            ]
            with productrun.Product(d / "product", "headless", out.name, flags) as p:
                p.do(cmd="select")
                p.do(cmd="start")
                st = p.state()
                if st["audio_backend"] != "cpal" or st["mic"] is None:
                    raise RuntimeError(
                        "product has no device output and device microphone"
                    )
                rec = audio.record(cap_wav, seconds + 3.0, channels=1, name=mic)
                procs.append(rec)
                time.sleep(1.0)
                player = audio.inject(wav, mic)
                procs.append(player)
                if player.wait(timeout=seconds + 30) != 0:
                    raise RuntimeError("AT-02 playback failed")
                rec.wait(timeout=30)
                p.wait(lambda s: not s["playing"], 60)
        finally:
            for proc in procs:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
            audio._run(["pactl", "unload-module", module])
    capture = read_mono(cap_wav)
    check = capture_check(capture, x, align_offset(capture, x))
    frames = json.loads(log.read_text())["frames"]
    align = product_offset(frames, x, d / "tmp.wav")
    events, errors = eventlog.read((d / "product" / "events.jsonl").read_text())
    check |= align
    check["capture_xruns"] = sum(
        e.get("event") == "xrun" and e.get("source") == "capture" for e in events
    )
    check["event_log_errors"] = len(errors)
    return check


def cmd_capture(a) -> int:
    work = p1.work_dir()
    cap = work / "runs" / a.run_id
    p1.new_run(a.run_id, "dr_ex04.py p2-capture")
    index = cap / "index.json"
    done = json.loads(index.read_text()) if index.exists() else {}
    for s in stimuli(cap, work):
        if s["id"] in done and done[s["id"]]["ok"]:
            continue
        failed = []
        for attempt in range(1, ATTEMPTS + 1):
            d = cap / f"{s['id']}.{int(time.time())}"
            with rcsim.host_lock():  # never beside an RC-SIM measured run
                try:
                    check = capture_one(d, Path(s["wav"]))
                except (
                    RuntimeError,
                    productrun.RunError,
                    ValueError,
                    OSError,
                    subprocess.SubprocessError,
                ) as e:
                    check = {"error": f"{type(e).__name__}: {e}"}
            ok = check.get("bad_blocks") == 0 and "k_samples" in check
            print(
                f"# {s['id']} attempt {attempt}: {check}", file=sys.stderr, flush=True
            )
            if ok:
                break
            failed.append(check)
        done[s["id"]] = s | {
            "ok": ok,
            "dir": str(d),
            "check": check,
            "failed_attempts": failed,
        }
        index.write_text(json.dumps(done, indent=1))
    bad = [k for k, v in done.items() if not v["ok"]]
    print(json.dumps({"ok": not bad, "stimuli": len(done), "failed": bad}))
    return 1 if bad else 0


# ---------------------------------------------------------------- evaluation
def prototype_frames(x: np.ndarray, method: str) -> list[dict]:
    """Part 1 prototype on the aligned capture, times in WAV time (streaming: W/2 compensated)."""
    if method == "pyin":
        t, f0, conf = p1.pyin_track(x)
    else:
        t, f0, conf = p1.track(x, method, "stream")
        t = t - dt.WINDOW / 2 / SR
    return p1.frames_of(t, f0, conf)


def all_frames(x: np.ndarray, product: list[dict]) -> dict[str, list[dict]]:
    out = {"usn-pitch": product}
    for m in (*PROTOTYPES, "pyin"):
        out[m] = prototype_frames(x, m)
    for name, (method, key, value) in TUNED.items():
        old = dt.PARAMS[method][key]
        dt.PARAMS[method][key] = value
        try:
            out[name] = prototype_frames(x, method)
        finally:
            dt.PARAMS[method][key] = old
    return out


def trim_edges(frames: list[dict], edge_s: float = EDGE_S) -> list[dict]:
    """Reading B: drop reference frames closer than edge_s to the first or last frame of their
    voiced run."""
    runs: list[list[dict]] = []
    for f in frames:
        if not runs or f["t_s"] - runs[-1][-1]["t_s"] > RUN_GAP_S:
            runs.append([])
        runs[-1].append(f)
    return [
        f
        for r in runs
        for f in r
        if f["t_s"] - r[0]["t_s"] >= edge_s - 1e-6
        and r[-1]["t_s"] - f["t_s"] >= edge_s - 1e-6
    ]


def readings(ref: dict, synth: dict) -> dict:
    """Reference readings A (judged), B (edge trim), C (generator truth)."""
    gen = [
        {"t_s": i / 100, "f0_hz": f or None} for i, f in enumerate(synth["f0_100hz"])
    ]
    onsets = [n["start_s"] for n in synth["notes"]]
    return {
        "A": ref,
        "B": {"frames": trim_edges(ref["frames"]), "onsets_s": ref["onsets_s"]},
        "C": {"frames": gen, "onsets_s": onsets},
    }


def perf(truth: dict, frames: list[dict]) -> dict:
    return {
        "k4s": metrics.tl_k4s_perf(truth, frames),
        "k3s": metrics.tl_k3s_perf(truth, frames),
    }


def by_song(rows: list[dict], key: str) -> dict[str, float]:
    songs: dict[str, list[float]] = {}
    for r in rows:
        if r["k4s"][key] is not None:
            songs.setdefault(r["song"], []).append(r["k4s"][key])
    return {s: sum(v) / len(v) for s, v in songs.items()}


def aggregate(rows: list[dict]) -> dict:
    """KPI-G08: per-song means, macro over songs with song-level bootstrap; pooled onset errors."""
    out = {k: metrics.macro(list(by_song(rows, k).values())) for k in KEYS}
    errors = [e for r in rows for e in r["k3s"]["errors_ms"]]
    n_true = sum(r["k3s"]["n_true"] for r in rows)
    n_det = sum(r["k3s"]["n_detected"] for r in rows)
    out["tl_k3s"] = {
        "n_matched": len(errors),
        "median_e_ms": float(np.median(errors)) if errors else None,
        "p95_abs_e_ms": metrics._percentile([abs(e) for e in errors], 0.95),
        "recall": len(errors) / n_true if n_true else None,
        "precision": len(errors) / n_det if n_det else None,
    }
    return out


def paired_diff(x: dict[str, float], y: dict[str, float]) -> dict:
    ids = sorted(set(x) & set(y))
    diffs = [x[i] - y[i] for i in ids]
    b = stats.bootstrap([[d] for d in diffs], stats.mean, p1.SEED)
    return {"n": len(ids), "mean": stats.mean(diffs), "ci95": [b["lower"], b["upper"]]}


def compare(rows: dict[str, list[dict]]) -> dict:
    """Ranking inputs on DS-REC-R reading A: X - Y per recording and per song mean."""
    out = {}
    for x, y in combinations(LIVE, 2):
        entry = {}
        for key in ("rpa", "octave_error"):
            entry[key] = {
                "per_recording": paired_diff(
                    {r["id"]: r["k4s"][key] for r in rows[x]},
                    {r["id"]: r["k4s"][key] for r in rows[y]},
                ),
                "per_song": paired_diff(by_song(rows[x], key), by_song(rows[y], key)),
            }
        out[f"{x} - {y}"] = entry
    return out


def established(entry: dict, higher_is_better: bool) -> int:
    """+1 if X is better than Y on both pairings, -1 if worse on both, else 0."""
    signs = set()
    for e in entry.values():
        lo, hi = e["ci95"]
        signs.add(1 if lo > 0 else -1 if hi < 0 else 0)
    if len(signs) != 1:
        return 0
    return signs.pop() * (1 if higher_is_better else -1)


def verdicts(summary: dict) -> dict:
    out = {}
    for m, s in summary.items():
        if m in TUNED:
            continue
        v = {
            "ds-syn": s["ds-syn"][JUDGED_SYN]["rpa"]["mean"] >= F["ds-syn"],
            "ds-rec-r": s["ds-rec-r"]["A"]["rpa"]["mean"] >= F["ds-rec-r"],
        }
        out[m] = v | {"qualifies": all(v.values()) and m in LIVE}
    return out


def latency_part(methods) -> dict:
    """KPI-01.FB detector part on DS-SYN clean-harm, direct streaming (part 1 §3.5)."""
    lat: dict[str, list] = {m: [] for m in methods}
    tmp = p1.data_dir() / "p2-latency.wav"
    for _s, _c, x, truth in p1.load_set(["clean-harm"]):
        for m in methods:
            if m == "usn-pitch":
                fr = native(x, tmp)
                t = np.array([f["t_s"] + DELAY_S for f in fr])
                f0 = np.array([f["f0_hz"] or np.nan for f in fr])
            else:
                t, f0, _ = p1.track(x, m, "stream")
            lat[m] += p1.detector_latency(truth, t, f0)
    return {m: p1.summarise_latency(v) for m, v in lat.items()}


def cmd_eval(a) -> int:
    work = p1.work_dir()
    run = p1.new_run(a.run_id, f"dr_ex04.py p2-eval --capture {a.capture}")
    index = json.loads((work / "runs" / a.capture / "index.json").read_text())
    if len(index) != len(p1.CONDITIONS) + 15 or not all(
        v["ok"] for v in index.values()
    ):
        raise SystemExit("capture run incomplete")
    syn_truth = {(s, c): t for s, c, _x, t in p1.load_set()}
    rec: dict = {}  # method -> reading -> rows
    syn: dict = {}  # method -> condition -> rows
    for sid, s in index.items():
        d = Path(s["dir"])
        x = read_mono(Path(s["wav"]))
        # alignment is recomputed from the stored product log, so eval depends on this code only
        product = json.loads((d / "pitch.json").read_text())["frames"]
        s["check"] |= product_offset(product, x, d / "tmp.wav")
        product = to_wav_time(product, s["check"]["k_samples"], len(x) / SR)
        offset = s["check"]["offset_samples"]
        cap = read_mono(d / "capture.wav")[offset : offset + len(x)]
        frames = all_frames(cap, product)
        if s["set"] == "ds-rec-r":
            ref = json.loads(Path(s["truth"]).read_text())
            synth = json.loads((work / REC / f"{sid}.synth.json").read_text())
            song = sid.split(".")[0]
            for m, fr in frames.items():
                for name, truth in readings(ref, synth).items():
                    rec.setdefault(m, {}).setdefault(name, []).append(
                        {"id": sid, "song": song, "family": sid.split(".")[1]}
                        | perf(truth, fr)
                    )
        else:
            cond = sid.removeprefix("syn-")
            for seg in s["segments"]:
                t0, dur = seg["start"] / SR, seg["samples"] / SR
                for m, fr in frames.items():
                    part = [
                        f | {"t_s": f["t_s"] - t0}
                        for f in fr
                        if -0.02 <= f["t_s"] - t0 <= dur + 0.02
                    ]
                    syn.setdefault(m, {}).setdefault(cond, []).append(
                        {"id": f"{seg['song']}.{cond}", "song": seg["song"]}
                        | perf(syn_truth[(seg["song"], cond)], part)
                    )
        print(f"# {sid}", file=sys.stderr, flush=True)
    summary = {
        m: {
            "ds-syn": {c: aggregate(rows) for c, rows in syn[m].items()},
            "ds-rec-r": {r: aggregate(rows) for r, rows in rec[m].items()},
            "ds-rec-r-by-family": {
                fam: aggregate([r for r in rec[m]["A"] if r["family"] == fam])
                for fam in ("perfect", "deviating", "poor")
            },
        }
        for m in rec
    }
    comparisons = compare({m: rec[m]["A"] for m in LIVE})
    res = {
        "capture_run": a.capture,
        "summary": summary,
        "verdicts": verdicts(summary),
        "paired_ds_rec_r_A": comparisons,
        "ranking_established": {
            k: {
                "rpa": established(v["rpa"], True),
                "octave_error": established(v["octave_error"], False),
            }
            for k, v in comparisons.items()
        },
        "kpi01_fb_detector_part": latency_part(LIVE),
        "per_recording_A": {
            m: {r["id"]: {k: r["k4s"][k] for k in KEYS} for r in rec[m]["A"]}
            for m in rec
        },
        "capture": {
            sid: s["check"] | {"failed_attempts": len(s["failed_attempts"])}
            for sid, s in index.items()
        },
        "stamps": {
            "tl_k4": metrics.stamp("TL-K4", sub="S"),
            "tl_k3": metrics.stamp("TL-K3", sub="S"),
        },
        "numpy": np.__version__,
    }
    (run / "eval.json").write_text(json.dumps(res, indent=1))
    print(
        json.dumps(
            {"ok": True, "out": str(run / "eval.json"), "verdicts": res["verdicts"]}
        )
    )
    return 0


# ---------------------------------------------------------------- native CPU workload
def cmd_bench(a) -> int:
    """Build bench.rs against the release rlib of the product's pitch crate and write its input."""
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    xs = np.concatenate([x for _s, _c, x, _t in p1.load_set(["clean-harm"])])
    x = np.tile(xs, math.ceil(120 * SR / len(xs)))[: 120 * SR]
    productrun.write_wav(out / "in.wav", x)
    for src, name in (("bench.rs", "bench"), ("mpm_wav.rs", "mpm_wav")):
        cmd = [
            "rustc",
            "-C",
            "opt-level=3",
            "--edition",
            "2021",
            str(Path(__file__).with_name(src)),
            "--extern",
            f"usn_pitch={CRATE / 'target/release/libusn_pitch.rlib'}",
            "-o",
            str(out / name),
        ]
        if shutil.which("rustc") is None:
            cmd = ["distrobox", "enter", "usn-dev", "--", *cmd]
        subprocess.run(cmd, check=True)
    print(
        json.dumps(
            {"ok": True, "bench": str(out / "bench"), "wav": str(out / "in.wav")}
        )
    )
    return 0


def cpu_record(work: Path, run_id: str) -> dict:
    d = work / "runs" / run_id
    rec = json.loads((d / "rcsim.json").read_text())
    return {
        "run_id": run_id,
        "valid": rec["valid"],
        "profile": rec.get("profile"),
        "hygiene": rec.get("hygiene"),
        "violations": rec.get("violations"),
        "result": json.loads((d / "cpu.json").read_text())
        if (d / "cpu.json").exists()
        else None,
    }


def cmd_report(a) -> int:
    work = p1.work_dir()
    res = json.loads((work / "runs" / a.eval / "eval.json").read_text())
    res.pop("per_recording_A", None)
    res.pop("capture", None)
    for comparison in res["paired_ds_rec_r_A"].values():
        for metric in comparison.values():
            for level in ("per_recording", "per_song"):
                for name, value in metric.pop(level).items():
                    metric[f"{level.removeprefix('per_')}_{name}"] = value
    res = {"schema": "usn.dr-ex04-part2/1", "eval_run": a.eval} | res
    res["cpu_runs_rcsim_lc1"] = [cpu_record(work, r) for r in a.cpu]
    manifest = json.loads((work / "runs" / a.eval / "manifest.json").read_text())
    res["eval_commit"] = manifest["git_commit"]
    a.out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({"ok": True, "out": str(a.out)}))
    return 0


# ---------------------------------------------------------------- selftest
def selftest() -> list[str]:
    bad = []
    run = [{"t_s": i / 100, "f0_hz": 200.0} for i in range(20)]
    kept = [
        round(f["t_s"], 2) for f in trim_edges(run + [{"t_s": 1.0, "f0_hz": 200.0}])
    ]
    if kept != [i / 100 for i in range(4, 16)]:
        bad.append(f"trim_edges: {kept}")
    rng = np.random.default_rng(1)
    t = np.arange(3 * SR) / SR
    x = (0.3 * np.sin(2 * np.pi * np.cumsum(180 + 60 * t) / SR)).astype(np.float32)
    x = np.round(x * 32767).astype(np.float32) / 32768
    x[SR : SR + 4000] = 0
    k = 12345
    capture = np.concatenate([np.zeros(k, np.float32), x, np.zeros(SR, np.float32)])
    if align_offset(capture + rng.normal(0, 1e-4, len(capture)), x) != k:
        bad.append("align_offset")
    if PITCH_BIN is not None and PITCH_BIN.exists():
        tmp = p1.data_dir() / "p2-selftest.wav"
        write_exact(tmp, x)
        if not np.array_equal(read_mono(tmp), x):
            bad.append("write_exact")
        product = native(capture, tmp)
        for f in product:
            f["t_s"] += 0.123  # an arbitrary song time of capture sample 0
        got = product_offset(product, x, tmp)
        if got["k_samples"] != k or got["frames_identical_share"] < 0.99:
            bad.append(f"product_offset: {got}")
    else:
        bad.append("native MPM tool not built (set USN_MPM_WAV)")
    low = {"a": {"ci95": [0.1, 0.2]}, "b": {"ci95": [0.01, 0.3]}}
    mixed = {"a": {"ci95": [0.1, 0.2]}, "b": {"ci95": [-0.1, 0.3]}}
    if (established(low, True), established(low, False), established(mixed, True)) != (
        1,
        -1,
        0,
    ):
        bad.append("established")
    return bad


def register(sub) -> None:
    s = sub.add_parser("p2-capture")
    s.add_argument("--run-id", required=True)
    s.set_defaults(fn=cmd_capture)
    s = sub.add_parser("p2-eval")
    s.add_argument("--run-id", required=True)
    s.add_argument("--capture", required=True)
    s.set_defaults(fn=cmd_eval)
    s = sub.add_parser("p2-bench")
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(fn=cmd_bench)
    s = sub.add_parser("p2-report")
    s.add_argument("--eval", required=True)
    s.add_argument("--cpu", nargs="+", required=True)
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(fn=cmd_report)
