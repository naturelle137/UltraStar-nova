# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX04 part 1 harness (disposable spike, ADR-0022): classical live-pitch methods on DS-SYN.

  selftest                 known-answer checks of the detectors (pure tones, streaming == offline)
  gen                      render DS-SYN conditions from the DS-FIX songs into $USN_WORK_DIR/dr-ex04
  eval [--run-id ID]       TL-K4.S / TL-K3.S per candidate x mode x condition (usn.metrics)
  at02 [--run-id ID]       streaming path through the AT-02 virtual microphone (host PipeWire)
  cpu --method M           CPU workload for `usn-rcsim run --lc LC-1` (process CPU per audio second)
  p2-capture|p2-eval|p2-bench|p2-report   part 2: DS-SYN + DS-REC-R v1 through AT-02 (part2.py)

Run with: uv run --project tools --with numpy==2.3.4 [--with librosa==1.0.1] python dr_ex04.py ...
Songs are the synthetic DS-FIX fixtures (no corpus); everything written stays under USN_WORK_DIR.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

for _v in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMBA_NUM_THREADS",
):
    os.environ.setdefault(
        _v, "1"
    )  # single-thread numbers (one audio thread in the product)

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import detectors as dt
from usn import audio, fixtures, metrics, paths

SEED = 1
FRAME_S = 0.010
CONDITIONS = {  # name -> (synth kwargs, SNR dB or None)
    "clean-harm": ({"timbre": "harmonic"}, None),
    "clean-pure": ({"timbre": "pure"}, None),
    "vibrato-80": ({"timbre": "harmonic", "vibrato_cents": 80.0}, None),
    "low-oct": ({"timbre": "harmonic", "transpose": -12}, None),
    "high-oct": ({"timbre": "harmonic", "transpose": 12}, None),
    "noise-20dB": ({"timbre": "harmonic"}, 20.0),
    "noise-10dB": ({"timbre": "harmonic"}, 10.0),
}
CANDIDATES = {
    "acf": ("offline", "stream"),
    "yin": ("offline", "stream"),
    "mpm": ("offline", "stream"),
    "pyin": ("offline",),
}
HEADLINE = ("clean-harm", "clean-pure", "vibrato-80")
ONSET_GAP_FRAMES = 3
ONSET_JUMP_CENTS = 100.0


def work_dir() -> Path:
    return paths.resolve("USN_WORK_DIR")


def data_dir() -> Path:
    d = work_dir() / "dr-ex04"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- DS-SYN inputs
def song_models() -> list[tuple[str, dict]]:
    """Valid, single-voice DS-FIX songs (seed 1, `usn-fixtures generate --set ds-fix-txt`) with
    distinct note sequences; duets and overlapping notes are excluded (polyphonic truth)."""
    from usn import codec

    root = work_dir() / "fixtxt"
    seen, out = set(), []
    for p in sorted(root.glob("*/*.txt")):
        res = codec.parse(p.read_bytes())
        m = res.model
        if m is None or res.status != "ok" or len(m["voices"]) != 1:
            continue
        sig = tuple(
            (n["start_s"], n["duration_s"], n["pitch"], n["kind"])
            for line in m["voices"][0]["lines"]
            for n in line["notes"]
        )
        if sig in seen or not any(s[3] in fixtures.PITCHED_KINDS for s in sig):
            continue
        seen.add(sig)
        out.append((p.parent.name, m))
    return out


def build_truth(
    notes: list[dict],
    vib_cents: float,
    t_first: float = 0.0,
    t_last: float | None = None,
) -> dict:
    """Reference per 10 ms frame: the exact instantaneous f0 of the synthesiser (nominal pitch
    times the 5.5 Hz vibrato with its 150 ms fade-in, tools/src/usn/fixtures.py `_add_note`);
    `onset_f0_hz` is the pitch at each onset."""
    sung = sorted(
        (n for n in notes if n["sung"] and n["pitched"]), key=lambda n: n["start_s"]
    )
    end = t_last if t_last is not None else max(n["end_s"] for n in sung) + 0.3
    frames = []
    k = round(t_first / FRAME_S)
    while k * FRAME_S <= end + 1e-9:
        t = k * FRAME_S
        f0 = None
        for n in sung:
            if n["start_s"] - 1e-9 <= t < n["end_s"] - 1e-9:
                tau = t - n["start_s"]
                vib = vib_cents * min(1.0, tau / 0.15) * np.sin(2 * np.pi * 5.5 * tau)
                f0 = n["f0_hz"] * 2 ** (vib / 1200)
                break
        frames.append({"t_s": round(t, 6), "f0_hz": f0})
        k += 1
    return {
        "frames": frames,
        "onsets_s": [n["start_s"] for n in sung],
        "onset_f0_hz": [n["f0_hz"] for n in sung],
        "boundaries_s": sorted(
            {n["start_s"] for n in sung} | {n["end_s"] for n in sung}
        ),
    }


def render(model: dict, cond: str, tag: str) -> tuple[np.ndarray, dict]:
    kw, snr = CONDITIONS[cond]
    buf, truth = fixtures.synth(model, "perfect", None, seed=SEED, **kw)
    x = np.asarray(buf, dtype=np.float64)
    if snr is not None:
        sig = x[np.abs(x) > 1e-9]
        rng = np.random.default_rng(
            int(hashlib.sha256(f"{tag}|{cond}".encode()).hexdigest()[:8], 16)
        )
        x = x + rng.normal(0.0, np.sqrt(np.mean(sig**2)) * 10 ** (-snr / 20), len(x))
    return x.astype(np.float32), build_truth(
        truth["notes"], kw.get("vibrato_cents", 20.0), 0.0, len(x) / dt.SR
    )


def cmd_gen(_a) -> int:
    d = data_dir()
    songs = song_models()
    meta = {"songs": [], "conditions": list(CONDITIONS)}
    for i, (name, model) in enumerate(songs, 1):
        tag = f"S{i}"
        meta["songs"].append({"id": tag, "fixture": name})
        for cond in CONDITIONS:
            x, truth = render(model, cond, tag)
            np.save(d / f"{tag}.{cond}.npy", x)
            (d / f"{tag}.{cond}.truth.json").write_text(json.dumps(truth))
    (d / "meta.json").write_text(json.dumps(meta, indent=1))
    print(
        json.dumps(
            {
                "ok": True,
                "songs": len(songs),
                "conditions": len(CONDITIONS),
                "dir": str(d),
            }
        )
    )
    return 0


def load_set(conds=None):
    d = data_dir()
    meta = json.loads((d / "meta.json").read_text())
    for s in meta["songs"]:
        for c in conds or meta["conditions"]:
            yield (
                s["id"],
                c,
                np.load(d / f"{s['id']}.{c}.npy"),
                json.loads((d / f"{s['id']}.{c}.truth.json").read_text()),
            )


# ---------------------------------------------------------------- tracking to DR-IF07 frames
def cents(a: float, b: float) -> float:
    return 1200 * np.log2(a / b)


def flag_onsets(f0: np.ndarray) -> np.ndarray:
    """Shared onset rule (same for every candidate): a voiced frame starts a note if the two
    next frames confirm it (voiced, within 50 cents of each other) and either >= 3 unvoiced
    frames precede it or it jumps >= 100 cents from the median of the up to 3 voiced frames
    before. The flag sits on the first frame; it is known one hop later."""
    v = ~np.isnan(f0)
    out = np.zeros(len(f0), dtype=bool)
    for i in range(len(f0) - 1):
        if not (v[i] and v[i + 1] and abs(cents(f0[i + 1], f0[i])) <= 50):
            continue
        lo = max(0, i - ONSET_GAP_FRAMES)
        if (
            i > 0 and v[i - 1]
        ):  # inside a voiced run: pitch jump against the recent median
            out[i] = (
                abs(cents(f0[i], float(np.median(f0[lo:i][v[lo:i]]))))
                >= ONSET_JUMP_CENTS
            )
        else:  # after unvoiced frames: new note only if the gap is long enough
            out[i] = not v[lo:i].any()
    return out


def frames_of(t: np.ndarray, f0: np.ndarray, conf: np.ndarray) -> list[dict]:
    on = flag_onsets(f0)
    return [
        {
            "t_s": float(t[i]),
            "f0_hz": None if np.isnan(f0[i]) else float(f0[i]),
            "confidence": float(conf[i]),
            "onset": bool(on[i]),
        }
        for i in range(len(t))
    ]


def pyin_track(x: np.ndarray):
    import librosa

    f0, _, prob = librosa.pyin(
        x.astype(np.float32),
        fmin=dt.FMIN,
        fmax=dt.FMAX,
        sr=dt.SR,
        frame_length=dt.WINDOW,
        hop_length=dt.HOP,
        center=True,
    )
    rms = np.array(
        [np.sqrt(np.mean(x[i : i + dt.WINDOW] ** 2)) for i in range(0, len(x), dt.HOP)]
    )
    n = min(len(f0), len(rms))
    f0, prob = f0[:n].copy(), np.nan_to_num(prob[:n])
    f0[rms[:n] < dt.RMS_GATE] = np.nan
    return np.arange(n) * dt.HOP / dt.SR, f0, prob


def track(x: np.ndarray, method: str, mode: str):
    """-> (t_s, f0, conf). offline: window centre; stream: arrival time of the window end,
    fed in HOP-sized blocks through the ring buffer (the real incremental path)."""
    if method == "pyin":
        return pyin_track(x)
    if mode == "offline":
        return dt.offline(x, method)
    st = dt.Streaming(method)
    rows = []
    for lo in range(0, len(x), dt.HOP):
        rows += st.push(x[lo : lo + dt.HOP])
    arr = np.array(rows)
    return arr[:, 0], arr[:, 1], arr[:, 2]


# ---------------------------------------------------------------- evaluation
def detector_latency(truth: dict, t: np.ndarray, f0: np.ndarray, base_s: float = 0.0):
    """KPI-01.FB detector part (indicative; no render path): for every true onset preceded by
    >= 100 ms of reference silence, the time from the onset to the arrival of the first output
    frame within 50 cents of the reference pitch (`t` = arrival time, `base_s` = injection
    offset). Seconds, None = not within 500 ms."""
    tf = truth["frames"]
    out = []
    for on, f_ref in zip(truth["onsets_s"], truth["onset_f0_hz"], strict=True):
        if any(f["f0_hz"] is not None for f in tf if on - 0.1 - 1e-9 <= f["t_s"] < on):
            continue
        hit = None
        for ti, fi in zip(t, f0, strict=True):
            s = ti - base_s
            if s < on - 1e-9:
                continue
            if s > on + 0.5:
                break
            if not np.isnan(fi) and abs(cents(fi, f_ref)) <= metrics.TLK4S_CENTS:
                hit = s - on
                break
        out.append(hit)
    return out


def summarise_latency(vals: list) -> dict:
    ok = [v * 1000 for v in vals if v is not None]
    ci = None
    if ok:  # percentile bootstrap of the median over onsets (2000 resamples, seed 1)
        rng = np.random.default_rng(SEED)
        meds = np.sort([np.median(rng.choice(ok, len(ok))) for _ in range(2000)])
        ci = [float(meds[50]), float(meds[1949])]
    return {
        "n_onsets": len(vals),
        "n_missed": len(vals) - len(ok),
        "median_ms": float(np.median(ok)) if ok else None,
        "median_ci95_ms": ci,
        "p95_ms": metrics._percentile(ok, 0.95) if ok else None,
        "max_ms": max(ok) if ok else None,
    }


def interior_rpa(ps: list, lat_s: float, margin_s: float = 0.040) -> dict:
    """Diagnostic: RPA over reference frames at least `margin_s` away from every note boundary
    (the window straddling a pitch change is ambiguous by construction); macro with CI."""
    vals = []
    for p in ps:
        tr = p["truth"]
        near = np.array(tr["boundaries_s"])
        keep = [f for f in tr["frames"] if np.min(np.abs(near - f["t_s"])) >= margin_s]
        vals.append(metrics.tl_k4s_perf({"frames": keep}, p["frames"], lat_s)["rpa"])
    return metrics.macro(vals)


def evaluate(cond_filter=None, progress=True) -> dict:
    """-> {key: {"k4s": ..., "k3s": ..., "latency": ..., "cpu_s": ...}} per candidate/mode/comp."""
    perfs: dict = {}
    lat: dict = {}
    for song, cond, x, truth in load_set(cond_filter):
        for method, modes in CANDIDATES.items():
            for mode in modes:
                t0 = time.process_time()
                t, f0, conf = track(x, method, mode)
                dur = time.process_time() - t0
                key = f"{method}/{mode}"
                perfs.setdefault(key, {}).setdefault(cond, []).append(
                    {
                        "song": song,
                        "truth": truth,
                        "frames": frames_of(t, f0, conf),
                        "cpu_s": dur,
                        "audio_s": len(x) / dt.SR,
                    }
                )
                if mode == "stream" and cond == "clean-harm":
                    lat.setdefault(method, []).extend(detector_latency(truth, t, f0))
        if progress:
            print(f"# {song} {cond}", file=sys.stderr, flush=True)
    res = {}
    half = dt.WINDOW / 2 / dt.SR
    for key, by_cond in perfs.items():
        mode = key.split("/")[1]
        variants = {"": 0.0} if mode == "offline" else {"raw": 0.0, "comp": half}
        for vname, lat_s in variants.items():
            k4, k3 = {}, {}
            for cond, items in by_cond.items():
                ps = [
                    {
                        "id": f"{it['song']}.{cond}",
                        "group": cond,
                        "truth": it["truth"],
                        "frames": it["frames"],
                    }
                    for it in items
                ]
                k4[cond] = metrics.tl_k4s(ps, latency_s=lat_s)["per_group"][cond]
                k4[cond]["rpa_interior"] = interior_rpa(ps, lat_s)
                k3[cond] = metrics.tl_k3s(
                    [
                        {
                            "id": p["id"],
                            "song": it["song"],
                            **{k: p[k] for k in ("truth", "frames")},
                        }
                        for p, it in zip(ps, items, strict=True)
                    ],
                    latency_s=lat_s,
                )
                k3[cond].pop("per_performance")
            res[f"{key}{'/' + vname if vname else ''}"] = {
                "latency_compensation_s": lat_s,
                "k4s": k4,
                "k3s": k3,
                "py_cpu_s_per_audio_s": {
                    c: sum(i["cpu_s"] for i in v) / sum(i["audio_s"] for i in v)
                    for c, v in by_cond.items()
                },
            }
    res["detector_latency_clean-harm"] = {
        m: summarise_latency(v) for m, v in lat.items()
    }
    return res


def new_run(run_id: str, cmd: str) -> Path:
    r = work_dir() / "runs" / run_id
    r.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    ).stdout
    (r / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "command": cmd,
                "git_commit": commit.strip(),
                "params": dt.PARAMS,
                "seed": SEED,
                "conditions": CONDITIONS,
                "stamps": {
                    "tl_k4": metrics.stamp("TL-K4", sub="S"),
                    "tl_k3": metrics.stamp("TL-K3", sub="S"),
                },
            },
            indent=1,
        )
    )
    return r


def cmd_eval(a) -> int:
    run = new_run(a.run_id, "dr_ex04.py eval")
    res = evaluate()
    (run / "eval.json").write_text(json.dumps(res, indent=1))
    print(
        json.dumps(
            {
                "ok": True,
                "run": a.run_id,
                "keys": len(res),
                "out": str(run / "eval.json"),
            }
        )
    )
    return 0


# ---------------------------------------------------------------- selftest
def cmd_selftest(_a) -> int:
    bad = []
    n = dt.WINDOW + 20 * dt.HOP
    tt = np.arange(n) / dt.SR
    for f in (82.4, 110.0, 196.0, 261.63, 440.0, 659.3, 880.0):
        x = 0.3 * (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(4 * np.pi * f * tt))
        for m in dt.METHODS:
            _, f0, _ = dt.offline(x, m)
            mid = f0[len(f0) // 2]
            err = None if np.isnan(mid) else cents(mid, f)
            if (
                m == "acf"
            ):  # plain ACF picks multiples of the period: only "voiced" is asserted
                err = 0.0 if err is not None else None
            if err is None or abs(err) > 10:
                bad.append(f"{m} {f} Hz: {mid}")
    x = 0.3 * np.sin(2 * np.pi * 220 * tt)
    for m in dt.METHODS:
        if not np.all(np.isnan(dt.offline(np.zeros(n), m)[1])):
            bad.append(f"{m}: silence voiced")
        _, fs, _ = track(
            x, m, "stream"
        )  # streaming frame k == estimate of x[k*HOP : k*HOP+W]
        for k in (0, 5, 12):
            ref = dt.estimate(x[k * dt.HOP : k * dt.HOP + dt.WINDOW][None], m)[0][0]
            if not (fs[k] == ref or (np.isnan(fs[k]) and np.isnan(ref))):
                bad.append(f"{m}: streaming frame {k} differs from the window estimate")
    import part2

    bad += part2.selftest()
    ok = not bad
    print(json.dumps({"ok": ok, "failures": bad}))
    return 0 if ok else 1


# ---------------------------------------------------------------- AT-02 streaming
def cmd_at02(a) -> int:
    lead, tail = 1.0, 0.5
    click_s = 0.25
    run = new_run(a.run_id, "dr_ex04.py at02")
    songs = list(load_set(["clean-harm"]))
    perfs: dict = {m: [] for m in ("acf", "yin", "mpm")}
    offsets = []
    res = {"ok": True} if a.reuse else audio.setup()
    if not res["ok"]:
        print(json.dumps(res))
        return 1
    try:
        for song, cond, x, truth in songs:
            peak = float(np.max(np.abs(x))) or 1.0
            xs = (0.5 / peak) * x.astype(np.float64)
            stim = np.zeros(int((lead + len(x) / dt.SR + tail) * dt.SR))
            c = int(click_s * dt.SR)
            stim[c : c + 3] = [0.9, -0.9, 0.9]
            stim[int(lead * dt.SR) : int(lead * dt.SR) + len(xs)] = xs
            wav_in, wav_out = run / f"{song}.in.wav", run / f"{song}.cap.wav"
            dur = len(stim) / dt.SR
            if not (
                a.reuse and wav_out.exists()
            ):  # --reuse: re-analyse stored captures
                audio.write_wav(wav_in, [stim.tolist()])
                rec = audio.record(wav_out, dur + 1.0)
                time.sleep(0.5)
                audio.inject(wav_in).wait(timeout=dur + 30)
                rec.wait(timeout=30)
            cap = np.asarray(audio.read_wav(wav_out)[0][0])
            hit = np.nonzero(np.abs(cap) >= 0.3)[0]
            if not len(hit):
                print(json.dumps({"ok": False, "error": f"{song}: click not captured"}))
                return 1
            offset = hit[0] / dt.SR - click_s
            offsets.append(offset)
            shifted = {
                "frames": [
                    {"t_s": round(f["t_s"] + lead, 6), "f0_hz": f["f0_hz"]}
                    for f in truth["frames"]
                ],
                "onsets_s": [o + lead for o in truth["onsets_s"]],
                "onset_f0_hz": truth["onset_f0_hz"],
                "boundaries_s": [b + lead for b in truth["boundaries_s"]],
            }
            keep = [f for f in shifted["frames"] if f["t_s"] >= lead - 0.4]
            shifted["frames"] = keep
            for m in perfs:
                t, f0, conf = track(cap.astype(np.float32), m, "stream")
                t = (
                    t - offset
                )  # per-capture click calibration: arrival time -> injected time
                perfs[m].append((song, shifted, frames_of(t, f0, conf), t, f0))
            print(
                f"# {song} offset {offset * 1000:.1f} ms", file=sys.stderr, flush=True
            )
    finally:
        if not a.reuse:
            audio.teardown()
    half = dt.WINDOW / 2 / dt.SR
    off = float(np.median(offsets))
    out = {
        "loopback_offset_ms": {
            "median": off * 1000,
            "min": min(offsets) * 1000,
            "max": max(offsets) * 1000,
            "n": len(offsets),
            "note": "includes the 500 ms recorder lead; jitter = PipeWire quantum steps",
        },
        "candidates": {},
    }
    for m, items in perfs.items():
        ps = [
            {"id": f"{s}.at02", "group": "clean-harm-at02", "truth": tr, "frames": fr}
            for s, tr, fr, *_ in items
        ]
        entry = {}
        for vname, lat_s in (("raw", 0.0), ("comp", half)):
            k4 = metrics.tl_k4s(ps, latency_s=lat_s)["per_group"]["clean-harm-at02"]
            k3 = metrics.tl_k3s(
                [
                    {
                        "id": p["id"],
                        "song": p["id"],
                        "truth": p["truth"],
                        "frames": p["frames"],
                    }
                    for p in ps
                ],
                latency_s=lat_s,
            )
            k3.pop("per_performance")
            entry[vname] = {"k4s": k4, "k3s": k3}
        lat = []
        for _s, tr, _fr, t, f0 in items:
            lat += detector_latency(tr, t, f0)
        entry["detector_latency"] = summarise_latency(lat)
        out["candidates"][m] = entry
    (run / "at02.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({"ok": True, "run": a.run_id, "out": str(run / "at02.json")}))
    return 0


# ---------------------------------------------------------------- CPU workload (RC-SIM)
def cmd_cpu(a) -> int:
    xs = [x for _s, c, x, _t in load_set(["clean-harm"])]
    x = np.concatenate(xs)
    x = np.tile(x, int(np.ceil(a.audio_s * dt.SR / len(x))))[: int(a.audio_s * dt.SR)]
    if a.method == "pyin":
        import librosa  # noqa: F401  (import cost stays outside the measured loop)
    t0w, t0c = time.perf_counter(), time.process_time()
    frames = 0
    if a.method == "noop":
        for lo in range(0, len(x), dt.HOP):
            frames += len(x[lo : lo + dt.HOP]) // dt.HOP
    elif a.method == "pyin":
        frames = len(pyin_track(x)[0])
    else:
        st = dt.Streaming(a.method)
        for lo in range(0, len(x), dt.HOP):
            frames += len(st.push(x[lo : lo + dt.HOP]))
    cpu, wall = time.process_time() - t0c, time.perf_counter() - t0w
    audio_s = len(x) / dt.SR
    result = json.dumps(
        {
            "method": a.method,
            "mode": "offline" if a.method == "pyin" else "stream",
            "audio_s": audio_s,
            "frames": frames,
            "loop_cpu_s": cpu,
            "loop_wall_s": wall,
            "cpu_share_one_core_pct": 100 * cpu / audio_s,
            "realtime_factor": wall / audio_s,
            "numpy": np.__version__,
        }
    )
    if run_id := os.environ.get("USN_RCSIM_RUN"):
        # usn-rcsim does not store stdout: keep the value with the run record
        run = paths.resolve("USN_WORK_DIR") / "runs" / run_id
        (run / "cpu.json").write_text(result + "\n")
    print(result)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest").set_defaults(fn=cmd_selftest)
    sub.add_parser("gen").set_defaults(fn=cmd_gen)
    for name, fn in (("eval", cmd_eval), ("at02", cmd_at02)):
        s = sub.add_parser(name)
        s.add_argument("--run-id", required=True)
        if name == "at02":
            s.add_argument(
                "--reuse", action="store_true", help="re-analyse captures of RUN_ID"
            )
        s.set_defaults(fn=fn)
    s = sub.add_parser("cpu")
    s.add_argument(
        "--method", required=True, choices=("noop", "acf", "yin", "mpm", "pyin")
    )
    s.add_argument("--audio-s", type=float, default=60.0)
    s.set_defaults(fn=cmd_cpu)
    import part2

    part2.register(sub)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except paths.PathError as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2


if __name__ == "__main__":
    sys.modules["dr_ex04"] = sys.modules[__name__]  # part2 imports this module by name
    sys.exit(main())
