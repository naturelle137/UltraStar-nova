# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Corpus-scale import and rescan in RC-SIM LC-U (WP-M3-06, AC-P2 row 6). Host only, owner corpus,
not part of check.sh (the name keeps pytest from collecting it).

  with-corpus bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --die-with-parent -- \
      uv run --project tools --locked python -I product/tests/measure_import.py --run-id ID

Every step runs in `usn-rcsim run --lc LC-U` (rcsim.run) and counts only if that run is valid; an
invalid one is discarded whole and repeated (ADR-0018). Steps: `library` (initial import with cold
page cache, restart, rescan; product in a nested headless Gamescope), `smoke-N` (KPI-02 playback in
chunks, headless), `kpi04-*` (measure_search.py), `kpi03` (library fault suite). `--step audio-only` (WP-M4-11, RC-DEV,
no scope) runs the plain-audio part of KPI-03 on links to the corpus audio files. A run continues
with the same --run-id; `--max-runs N` bounds one call to N RC-SIM runs, so a long measurement
fits into short calls. Per-song data stays under USN_WORK_DIR/runs/ID; summary.json holds counts,
ids, reason codes and numbers only (M1-R1).
"""

import argparse
import collections
import json
import os
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import corpus_smoke  # noqa: E402
import measure_search  # noqa: E402
from usn import libindex, rcsim  # noqa: E402
from usn.corpus import load_manifest  # noqa: E402
from usn.paths import REPO_ROOT, resolve  # noqa: E402

LC = "LC-U"
ATTEMPTS = 20  # invalid runs of one step before giving up (resume with the same --run-id)
EXIT_MORE = 5  # --max-runs reached: continue with the same --run-id


class Budget:
    left: float = float("inf")  # RC-SIM runs this call may still start


def jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def row_key(rows: list[dict]) -> list[tuple]:
    return [(r["path"], r["valid"], r["reasons"]) for r in rows]


# ---------- inside the scope ----------


def library_step(root: Path, run: Path, display: str) -> None:
    """Initial import on a fresh configuration, restart on the index, rescan on request."""
    work = run / "library"
    out = {"display": display}

    def opened(app) -> dict:
        t0, wall0 = measure_search.now_ms(), time.monotonic()
        state = app.open_songs(root)
        start = app.wait_event("screen.songs", t0)["t_ms"]
        end = app.wait_event("songs.ready", start)["t_ms"]
        return {"s": (end - start) / 1000, "command_to_ready_s": round(time.monotonic() - wall0, 3),
                "parsed": state["parsed"], "songs": state["total"], "index_error": state["index_error"]}

    app = measure_search.App(work, display)
    try:
        out["import"] = opened(app)
        time.sleep(2.0)  # covers and the first frames of the list
        f0, w0 = app.state()["frames"], time.monotonic()
        time.sleep(3.0)
        out["fps"] = round((app.state()["frames"] - f0) / (time.monotonic() - w0), 1)
        if display != "headless" and out["fps"] < measure_search.MIN_FPS:
            raise corpus_smoke.Dead(f"the window presents {out['fps']} frames/s")
        rows = app.rows()
    finally:
        out["exit_codes"] = [app.close()]
    out["renderer"] = [x for x in app.banner if "Using Device" in x or x.startswith("Godot Engine")]
    app = measure_search.App(work, display)
    try:
        out["restart"] = opened(app)
        out["restart"]["rows_identical"] = app.rows() == rows
        asked = measure_search.now_ms()
        app.ok(cmd="rescan")
        end = app.wait_event("songs.ready", asked)["t_ms"]
        state = app.wait_scan()
        out["rescan"] = {"s": (end - asked) / 1000, "parsed": state["parsed"],
                         "rows_identical": row_key(app.rows()) == row_key(rows)}
    finally:
        out["exit_codes"].append(app.close())
    out["index_bytes"] = sum(p.stat().st_size for p in (work / "cfg").rglob("*") if p.is_file())
    (run / "rows.json").write_text(json.dumps(rows))
    (run / "library.json").write_text(json.dumps(out, indent=1) + "\n")


def smoke_step(root: Path, run: Path, recs: list[dict], chunk: Path, batch: int, workers: int) -> None:
    """KPI-02 playback of the next `batch` songs without a record, into `chunk`."""
    by_folder = {Path(r["txt"]).parent.as_posix(): r for r in recs}
    done = {r["id"] for r in jsonl(run / "results.jsonl")}
    rows = json.loads((run / "rows.json").read_text())
    todo = [(r["path"], by_folder[r["path"]]) for r in rows
            if r["path"] in by_folder and by_folder[r["path"]]["id"] not in done][:batch]
    chunk.mkdir(parents=True)
    results, lock, events = chunk / "results.jsonl", threading.Lock(), []
    threads = [threading.Thread(target=corpus_smoke.worker,
                                args=(k, todo[k::workers], root, chunk, results, lock, events))
               for k in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    (chunk / "events.json").write_text(json.dumps(events))
    if len(jsonl(results)) != len(todo):
        raise RuntimeError(f"{len(jsonl(results))} of {len(todo)} songs have a record")


# ---------- plain audio entries of the corpus (WP-M4-11, KPI-03 corpus part at ML-C6 L2:auto) ----------
# Offline on RC-DEV, outside the RC-SIM scope: `--step audio-only` builds a folder of links to the
# corpus audio files without their .txt, imports it with the product, rescans, restarts and checks
# every file against the manifest. Nothing is copied; the folder lies under USN_WORK_DIR. The product
# does not write song files here (`library.write_song_files` off): a prepared file alone in its folder
# would otherwise be listed as the classic song folder it generated (PFS-45, WP-M4-08).

AUDIO_EXT = (".mp3", ".wav", ".flac", ".m4a")  # what the product lists as an audio file (PFS-16)
PREPARED = 3  # entries prepared by a stub worker to see the state survive rescan and restart
STUB_WORKER = """import json, sys, wave
from pathlib import Path
a = sys.argv
wav, out = a[a.index("--wav") + 1], Path(a[a.index("--out") + 1])
with wave.open(wav) as w:
    duration = round(w.getnframes() / w.getframerate(), 3)  # the stored result must match the decoded audio
beats = max(4, int(duration / 0.05) - 2)  # one note over the whole song: the notes reach the audio's end
out.mkdir(parents=True, exist_ok=True)
with open({runs!r}, "a") as f:
    f.write("run\\n")
(out / "song.txt").write_text(f"#TITLE:t\\n#ARTIST:a\\n#AUDIO:x.flac\\n#BPM:300\\n#GAP:0\\n: 0 {{beats}} 0 la \\nE\\n")
(out / "contour.json").write_text('{{"schema":"usn.contour-ref/0","frames":[[0.0,261.626,null],[0.2,null,null]]}}')
(out / "prep.json").write_text(json.dumps({{"pipeline": "usn-prep/8-contour", "contour": {{"file": "contour.json"}},
    "duration_s": duration, "note_coverage": [[0, beats]], "flags": [], "reason": None}}))
print('{{"event":"done"}}')
"""


def nfc(path: str) -> str:
    return unicodedata.normalize("NFC", path)


def build_links(root: Path, lib: Path, recs: list[dict]) -> dict:
    """One folder per manifest song with a link to its audio file under the corpus. Nothing is
    copied. Returns the expectation per song id, derived from the manifest and the file name only."""
    work = resolve("USN_WORK_DIR").resolve()
    lib = lib.resolve()
    if not lib.is_relative_to(work) or lib.is_relative_to(REPO_ROOT.resolve()) or lib.is_relative_to(root.resolve()):
        raise SystemExit("the link folder must lie under USN_WORK_DIR, outside the repository and the corpus")
    expected = {}
    for r in recs:
        audio = r.get("audio")
        if not audio:
            expected[r["id"]] = {"listed": False, "cause": "manifest-audio-missing"}
            continue
        source = root / audio
        if not source.is_file():
            expected[r["id"]] = {"listed": False, "cause": "file-absent"}
            continue
        folder = lib / r["id"][:16]
        folder.mkdir(parents=True)
        (folder / source.name).symlink_to(source.resolve())
        listed = source.suffix.lower() in AUDIO_EXT
        expected[r["id"]] = {"listed": listed, "path": f"{r['id'][:16]}/{source.name}", "cause": None if listed else "extension"}
    return expected


def audio_rows(app) -> list[dict]:
    return [r for r in app.rows() if r["audio_only"]]


def classify(expected: dict, rows: list[dict]) -> dict:
    """Failures of a product row set against the expectation, by class, as song ids (a row of no
    manifest song: its folder name)."""
    by_path = collections.defaultdict(list)
    for r in rows:
        by_path[nfc(r["path"])].append(r)
    want = {nfc(e["path"]): i for i, e in expected.items() if e["listed"]}
    unexpected = {i[:16]: i for i, e in expected.items() if not e["listed"]}
    classes = {
        "missing-row": sorted(i for p, i in want.items() if p not in by_path),
        "listed-twice": sorted(want[p] for p, v in by_path.items() if len(v) > 1 and p in want),
        "row-without-listed-file": sorted(unexpected.get(p.split("/")[0], p.split("/")[0]) for p in by_path if p not in want),
        "audio-row-with-reason": sorted(want[p] for p, v in by_path.items() if p in want and v[0]["reasons"]),
    }
    return {k: v for k, v in classes.items() if v}


def wait_prepared(app, timeout: float = 300.0) -> dict:
    deadline = time.monotonic() + timeout
    while (r := app.state()["songs"]["readiness"])["state"] in ("preparing", "queued"):
        if time.monotonic() > deadline:
            raise corpus_smoke.Dead(f"preparation did not finish: {r['state']}")
        time.sleep(0.2)
    return r


def states(rows: list[dict]) -> dict:
    return {nfc(r["path"]): r["state"] for r in rows}


def changed(folders: dict, a: dict, b: dict) -> list[str]:
    return sorted(folders.get(p.split("/")[0], "?") for p in set(a) | set(b) if a.get(p) != b.get(p))


def change_detail(folders: dict, a: dict, b: dict) -> dict:
    """Song id -> [state before, state after] of the entries whose readiness state differs."""
    return {folders.get(p.split("/")[0], "?"): [a.get(p), b.get(p)] for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p)}


def audio_only_step(root: Path, run: Path, recs: list[dict], manifest_sha: str) -> dict:
    work = run / "audio-only"
    if work.exists():
        raise SystemExit(f"{work} exists: use a new --run-id")
    lib = work / "library"
    lib.mkdir(parents=True)
    expected = build_links(root, lib, recs)
    folders = {r["id"][:16]: r["id"] for r in recs}
    listed_ids = sorted(i for i, e in expected.items() if e["listed"])
    runs_file = work / "worker-runs"
    runs_file.write_text("")
    script = work / "worker.py"
    script.write_text(STUB_WORKER.format(runs=str(runs_file)))
    os.environ["USN_PREP_CMD"] = f"{sys.executable} -I {script}"
    os.environ.pop("USN_MODEL_DIR", None)  # the stub worker needs no model
    links = [p for p in lib.rglob("*") if p.is_file() or p.is_symlink()]
    out: dict = {
        "manifest_songs": len(recs), "manifest_sha256": manifest_sha, "links": len(links),
        "links_are_symlinks": all(p.is_symlink() for p in links),
        "bytes_copied": sum(p.lstat().st_size for p in links if not p.is_symlink()),
        "expected_listed": len(listed_ids),
        "not_listed_by_cause": dict(collections.Counter(e["cause"] for e in expected.values() if not e["listed"])),
        "not_listed_ids": sorted(i for i, e in expected.items() if not e["listed"]),
        "extensions": dict(collections.Counter(Path(e["path"]).suffix.lower() for e in expected.values() if e["listed"])),
    }
    by_sha = collections.defaultdict(list)
    for r in recs:
        if r.get("audio_sha256") and expected[r["id"]]["listed"]:
            by_sha[r["audio_sha256"]].append(r["id"])
    out["manifest_duplicate_audio_groups"] = sorted(sorted(v) for v in by_sha.values() if len(v) > 1)

    ref = libindex.scan(lib, False)  # the reference scanner on the same folder
    ref_paths = collections.Counter(nfc(r["path"]) for r in ref["audio_only"])
    want_paths = {nfc(e["path"]) for e in expected.values() if e["listed"]}
    out["reference"] = {
        "entries": len(ref["audio_only"]), "song_entries": len(ref["entries"]), "errors": len(ref["errors"]),
        "differences": sorted(folders.get(p.split("/")[0], "?") for p in set(ref_paths) ^ want_paths),
        "listed_twice": sorted(folders[p.split("/")[0]] for p, n in ref_paths.items() if n > 1),
    }

    steps: dict = {}
    exit_codes = []
    # a prepared file alone in its folder would become the classic song folder the product writes
    # (PFS-45); this step watches the plain entries, so the product writes nothing into the links
    app = measure_search.App(work / "product", "headless")
    try:
        app.ok(cmd="setting", key="write-song-files", value="off")  # kept in the configuration for the restart
        t0 = time.monotonic()
        state = app.open_songs(lib)
        rows = audio_rows(app)
        steps["import"] = {
            "s": round(time.monotonic() - t0, 3), "songs": state["total"], "rows": len(rows), "index_error": state["index_error"],
            "failures": classify(expected, rows), "states": dict(collections.Counter(r["state"] for r in rows)),
            "named_by_tag": sum(r["tagged"] for r in rows), "named_by_file": sum(not r["tagged"] for r in rows),
        }
        # prepare the shortest listed songs with a stub worker (the product decodes the audio itself)
        order = sorted(listed_ids, key=lambda i: next(r["audio_duration_s"] or 1e9 for r in recs if r["id"] == i))
        done = []
        for i in order[:PREPARED]:
            paths = [r["path"] for r in app.rows()]
            app.focus(next(n for n, q in enumerate(paths) if nfc(q) == expected[i]["path"]))
            app.ok(cmd="select")
            app.ok(cmd="navigate", dir="down")  # the choice (#828): "prepare"
            app.ok(cmd="select")
            r = wait_prepared(app)
            done.append(r["state"] if not r["reason"] else f"{r['state']}:{r['reason']}")
            app.ok(cmd="search", query="")
        steps["prepared"] = {"requested": PREPARED, "states": sorted(done), "worker_runs": len(runs_file.read_text().splitlines())}
        before = states(audio_rows(app))
        asked = measure_search.now_ms()
        app.ok(cmd="rescan")
        state = app.wait_scan()
        rows = audio_rows(app)
        after = states(rows)
        steps["rescan"] = {
            "s": round((measure_search.now_ms() - asked) / 1000, 3), "rows": len(rows), "failures": classify(expected, rows),
            "state_changes": changed(folders, before, after), "index_error": state["index_error"],
        }
    finally:
        exit_codes.append(app.close())
    app = measure_search.App(work / "product", "headless")
    try:
        t0 = time.monotonic()
        state = app.open_songs(lib)
        rows = audio_rows(app)
        again = states(rows)
        steps["restart"] = {
            "s": round(time.monotonic() - t0, 3), "rows": len(rows), "failures": classify(expected, rows),
            "state_changes": changed(folders, after, again), "index_error": state["index_error"],
            "prepared_rows": sum(s in ("playable", "playable-reduced") for s in again.values()),
        }
        app.ok(cmd="rescan")
        app.wait_scan()
        rows = audio_rows(app)
        steps["restart"]["rescan_failures"] = classify(expected, rows)
        steps["restart"]["rescan_state_changes"] = changed(folders, again, states(rows))
        steps["restart"]["rescan_state_change_detail"] = change_detail(folders, again, states(rows))
    finally:
        exit_codes.append(app.close())
    steps["worker_runs_after"] = len(runs_file.read_text().splitlines())
    out["product"] = steps
    out["exit_codes"] = exit_codes
    out["crashes"] = sum(c not in (0, None) for c in exit_codes)
    out["corpus_files_changed"] = corpus_smoke.corpus_changed(root, recs)
    classes = ("missing-row", "listed-twice", "row-without-listed-file", "audio-row-with-reason")
    out["failures_by_class"] = {
        k: sorted({i for blk in (steps["import"]["failures"], steps["rescan"]["failures"], steps["restart"]["failures"], steps["restart"]["rescan_failures"]) for i in blk.get(k, [])})
        for k in classes
    }
    out["state_losses"] = sorted({*steps["rescan"]["state_changes"], *steps["restart"]["state_changes"], *steps["restart"]["rescan_state_changes"]})
    out["failures"] = sum(len(v) for v in out["failures_by_class"].values()) + len(out["state_losses"]) + len(out["reference"]["differences"]) + out["crashes"]
    (run / "audio-only.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return out


# ---------- outside the scope ----------


def evict(root: Path) -> None:
    """Drop the corpus from the page cache: the import reads cold and its pages count in the scope."""
    for p in root.rglob("*"):
        if p.is_file():
            fd = os.open(p, os.O_RDONLY)
            try:
                os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            finally:
                os.close(fd)


def scoped(run: Path, run_id: str, step: str, command: list[str], accept=None, before=None) -> None:
    """Run `command` in RC-SIM until one run is valid; `accept(attempt_dir)` keeps its output.
    A valid run whose command failed is a result, not noise: it stops the measurement."""
    ledger = run / "runs.jsonl"
    if any(r["step"] == step and r["valid"] and not r["exit_code"] and not r["oom_kill"] for r in jsonl(ledger)):
        return
    cfg, work = rcsim.load_config(), resolve("USN_WORK_DIR")
    attempt = 0
    for _ in range(ATTEMPTS):
        # a run killed from outside left its directory but no record: take the next free number
        while (work / "runs" / f"{run_id}-{step}-{attempt}").exists():
            attempt += 1
        if Budget.left <= 0:
            raise SystemExit(EXIT_MORE)
        Budget.left -= 1
        with rcsim.host_lock(6 * 3600):
            measure_search.wait_quiet(10, 600)  # start on a quiet host; the run's hygiene judges it
            if before:
                before()
            rec = rcsim.run(cfg, LC, command_of(command, attempt), work, run_id=f"{run_id}-{step}-{attempt}",
                            capture=True, wait_lock=6 * 3600)
        scope = rec["scope"]
        entry = {
            "step": step, "attempt": attempt, "run_id": rec["run_id"], "profile": rec["profile"], "lc": rec["lc"],
            "valid": rec["valid"], "exit_code": rec["exit_code"], "wall_s": rec["wall_s"],
            "memory_peak": max(scope.get("memory_peak", 0), rec["scope_live"].get("memory_peak", 0)),
            "oom_kill": max(scope.get("oom_kill", 0), rec["scope_live"].get("oom_kill", 0),
                            int(rec["unit_result"] == "oom-kill")),
            "cpu_s": round(scope.get("cpu_usage_s", 0) - scope.get("ballast_cpu_s", 0), 1),
            "host_nonscope_pct": rec["hygiene"]["host_nonscope_pct"],
            "group_nonscope_pct": rec["hygiene"]["group_nonscope_pct"],
        }
        with ledger.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        print(json.dumps(entry), flush=True)
        if entry["oom_kill"] or (rec["valid"] and rec["exit_code"]):
            raise SystemExit(f"{step}: command failed in {rec['run_id']} (see its stdout.txt)")
        if rec["valid"]:
            if accept:
                accept(attempt)
            return
    raise SystemExit(f"{step}: no valid run in {ATTEMPTS} attempts")


def command_of(command: list[str], attempt: int) -> list[str]:
    return [a.replace("{attempt}", str(attempt)) for a in command]


def report(root: Path, run: Path, recs: list[dict], manifest_sha: str, commit: str) -> dict:
    rows = json.loads((run / "rows.json").read_text())
    library = corpus_smoke.library_check(root, run, recs, rows)
    runs = jsonl(run / "runs.jsonl")
    valid = [r for r in runs if r["valid"] and not r["exit_code"]]
    limit = int(rcsim.load_config()["scope"]["memory_max"].rstrip("G")) * 2**30
    peak = max(r["memory_peak"] for r in runs)
    out = {
        "schema": "usn.measure-import/0", "product_commit": commit, "manifest_sha256": manifest_sha,
        "manifest_songs": len(recs),
        "corpus_txt_files": sum(1 for p in root.rglob("*") if p.suffix.lower() == ".txt"),
        "corpus_files_changed": corpus_smoke.corpus_changed(root, recs),
        "library_run": json.loads((run / "library.json").read_text()),
        "library_check": library,
        "kpi02": corpus_smoke.summarize(run, recs, run / "results.jsonl", library),
        "process_events": [e for p in sorted(run.glob("chunk-*/events.json")) for e in json.loads(p.read_text())
                           if not e.get("worker", -1) >= 0 or e.get("exit") != 0],
        "tl_k8": {"memory_max_bytes": limit, "memory_peak_bytes": peak, "peak_share": round(peak / limit, 4),
                  "oom_kills": sum(r["oom_kill"] for r in runs)},
        "runs": {"counted": len(valid), "not_counted": len(runs) - len(valid), "records": runs},  # invalid or failed
    }
    for name in ("kpi04-corpus", "kpi04-5000"):
        step = next((r for r in valid if r["step"] == name), None)
        if step:
            out[name] = json.loads((resolve("USN_WORK_DIR") / "runs" / f"{step['run_id']}-m" / "summary-kpi04.json")
                                   .read_text())
    (run / "summary.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus-v2.jsonl")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--batch", type=int, default=48, help="songs per smoke run (about 8 min with 4 workers)")
    ap.add_argument("--display", choices=("gamescope", "headless"), default="gamescope",
                    help="library step; headless is for the harness test only")
    ap.add_argument("--max-runs", type=int, help="stop with exit 5 after this many RC-SIM runs")
    ap.add_argument("--step", choices=("library", "smoke", "audio-only"), help=argparse.SUPPRESS)  # in the scope; audio-only on RC-DEV
    ap.add_argument("--chunk", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args()
    Budget.left = a.max_runs or Budget.left
    root, work = resolve("USN_CORPUS_DIR"), resolve("USN_WORK_DIR")
    run = work / "runs" / a.run_id
    run.mkdir(parents=True, exist_ok=True)
    manifest = a.manifest or work / "manifests" / "corpus-v2.jsonl"
    recs, manifest_sha = load_manifest(manifest)
    if a.step == "library":
        library_step(root, run, a.display)
        return 0
    if a.step == "smoke":
        smoke_step(root, run, recs, a.chunk, a.batch, a.workers)
        return 0
    if a.step == "audio-only":
        out = audio_only_step(root, run, recs, manifest_sha)
        print(json.dumps({k: out[k] for k in ("expected_listed", "failures", "crashes", "failures_by_class")}))
        return 0
    commit = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    me = [sys.executable, "-I", __file__, "--run-id", a.run_id, "--manifest", str(manifest),
          "--workers", str(a.workers), "--batch", str(a.batch), "--display", a.display]

    scoped(run, a.run_id, "library", [*me, "--step", "library"], before=lambda: evict(root))
    rows = json.loads((run / "rows.json").read_text())
    listed = {r["path"] for r in rows}
    wanted = {r["id"] for r in recs if Path(r["txt"]).parent.as_posix() in listed}
    n = 0
    while wanted - {r["id"] for r in jsonl(run / "results.jsonl")}:
        step = f"smoke-{n}"
        chunk = run / f"chunk-{n}-{{attempt}}"

        def accept(attempt: int, n=n) -> None:
            with (run / "results.jsonl").open("a") as f:
                f.write((run / f"chunk-{n}-{attempt}" / "results.jsonl").read_text())

        scoped(run, a.run_id, step, [*me, "--step", "smoke", "--chunk", str(chunk)], accept)
        n += 1
        print(f"smoke: {len(jsonl(run / 'results.jsonl'))}/{len(wanted)}", flush=True)

    for name, size, extra in (("kpi04-corpus", "corpus", []), ("kpi04-5000", "5000", ["--files", "1"])):
        # the run id of measure_search is the rcsim run id plus "-m": one directory per attempt
        scoped(run, a.run_id, name, [
            sys.executable, "-I", str(HERE / "measure_search.py"), "--run-id", f"{a.run_id}-{name}-{{attempt}}-m",
            "--set", size, "--phase", "kpi04", "--display", "gamescope", "--bg", "200", *extra])
    scoped(run, a.run_id, "kpi03", [
        sys.executable, "-I", "-m", "pytest", str(HERE / "test_library_faults.py"), "-q", "-p", "no:cacheprovider",
        "--basetemp", str(run / "kpi03-{attempt}")])
    out = report(root, run, recs, manifest_sha, commit)
    print(json.dumps({"kpi02": {k: out["kpi02"][k] for k in ("denominator", "measured", "playable")},
                      "tl_k8": out["tl_k8"], "runs": {k: out["runs"][k] for k in ("counted", "not_counted")}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
