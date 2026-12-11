# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-02 and the corpus part of KPI-03 measured with the product (WP-M2-10, VM-02). Host only,
owner corpus, not part of check.sh (the name keeps pytest from collecting it).

  with-corpus uv run --project tools --locked python -I product/tests/corpus_smoke.py \
      --run-id ID [--manifest FILE] [--workers N] [--limit N]

1. Corpus check: every file the manifest pins (`.txt`, audio) still has the manifest hash.
2. Library: the product imports USN_CORPUS_DIR; its rows are compared with the reference scanner
   (usn.libindex), with an own file-existence and duplicate check, and with a second start from
   the persisted index.
3. Smoke playback per song through the control interface: choose it in the song list and play
   from the start until 10 s after the first note of the first line (or the song's end).

Everything with paths stays under USN_WORK_DIR/runs/ID; the printed summary and summary.json hold
counts, ids and reason codes only (M1-R1). Per-song results are appended to results.jsonl, so an
interrupted run continues with the same --run-id.
"""

import argparse
import collections
import hashlib
import json
import os
import select
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_headless import PROJECT, godot  # noqa: E402
from usn import codec, libindex  # noqa: E402
from usn.corpus import load_manifest  # noqa: E402
from usn.paths import REPO_ROOT, resolve  # noqa: E402

SMOKE_S = 10.0
LOAD_TIMEOUT_S = 180.0
REPLY_TIMEOUT_S = 60.0
SHORT_AUDIO_S = 1.0  # decoded length this much below the declared (container) duration fails
NOTES_TOLERANCE_S = 0.25  # screen-v1.toml [duration]
RATE = 48000
MISSING = ("LIB-AUDIO-MISSING", "LIB-AUDIO-EMPTY", "LIB-FILE-UNREADABLE", "LIB-REF-MISSING")


class Dead(Exception):
    """The product process ended or stopped answering."""


class Product:
    """One product process (headless unless `window`) with its own configuration, driven over
    stdin/stdout; `window` is the command prefix and display arguments of a windowed start."""

    def __init__(self, work: Path, window: tuple[list[str], list[str]] | None = None, audio: str = "null", extra: tuple[str, ...] = ()):
        work.mkdir(parents=True, exist_ok=True)
        self.log, self.trace = work / "events.jsonl", work / "trace.jsonl"
        self.err = work / "stderr.log"
        prefix, display = window or ([], ["--headless"])
        args = [*prefix, godot(), *display, "--path", str(PROJECT), "--", f"--usn-audio={audio}", "--usn-control"]
        args += ["--usn-skip-start", f"--usn-event-log={self.log}", f"--usn-config-dir={work / 'cfg'}"]
        args.append(f"--usn-present-trace={self.trace}")
        args += extra
        with self.err.open("a") as err:
            self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)
        self.buf = b""

    def send(self, **cmd) -> dict:
        try:
            self.p.stdin.write((json.dumps(cmd) + "\n").encode())
            self.p.stdin.flush()
        except OSError as e:
            raise Dead(str(e)) from None
        deadline = time.monotonic() + REPLY_TIMEOUT_S
        while True:
            line, sep, rest = self.buf.partition(b"\n")
            if sep:
                self.buf = rest
                if line.startswith(b"{"):
                    return json.loads(line)
                continue
            if not select.select([self.p.stdout], [], [], max(0.0, deadline - time.monotonic()))[0]:
                raise Dead("no reply")
            chunk = os.read(self.p.stdout.fileno(), 1 << 16)
            if not chunk:
                raise Dead(f"process ended with {self.p.wait()}")
            self.buf += chunk

    def ok(self, **cmd) -> None:
        r = self.send(**cmd)
        if not r.get("ok"):
            raise RuntimeError(f"{cmd['cmd']}: {r.get('error')}")

    def state(self) -> dict:
        return self.send(cmd="state")["state"]

    def open_songs(self, folder: Path) -> dict:
        """Set the song folder, walk menu -> player setup -> songs and wait for the finished scan."""
        self.ok(cmd="folder", path=str(folder))
        for c in ({"cmd": "navigate", "dir": "down"}, {"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, {"cmd": "select"}):
            self.ok(**c)
        return self.wait_scan()

    def wait_scan(self) -> dict:
        deadline = time.monotonic() + 600
        while (s := self.state()["songs"])["status"] == "scanning" or s["rescanning"]:
            if time.monotonic() > deadline:
                raise Dead("scan did not finish")
            time.sleep(0.1)
        if s["status"] != "ready":
            raise RuntimeError(f"songs: {s['status']} {s['reason']}")
        return s

    def rows(self) -> list[dict]:
        s = self.state()["songs"]
        while s["first"]:
            self.ok(cmd="page", dir="up")
            s = self.state()["songs"]
        rows = list(s["rows"])
        while len(rows) < s["total"]:
            self.ok(cmd="page", dir="down")
            s = self.state()["songs"]
            rows += s["rows"][len(rows) - s["first"] :]
        return rows

    def focus(self, index: int) -> dict:
        s = self.state()["songs"]
        while s["focus"] != index:
            gap = index - s["focus"]
            if abs(gap) >= 10:
                self.ok(cmd="page", dir="down" if gap > 0 else "up")
            else:
                self.ok(cmd="navigate", dir="down" if gap > 0 else "up")
            s = self.state()["songs"]
        return next(r for r in s["rows"] if r["focus"])

    def close(self) -> int | None:
        try:
            self.ok(cmd="quit")
            return self.p.wait(timeout=30)
        except (Dead, RuntimeError, subprocess.TimeoutExpired):
            self.p.kill()
            self.p.wait()
            return None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def groups(keys: dict) -> list[list]:
    """Members of every key shared by at least two of `keys` (member -> key)."""
    by = collections.defaultdict(list)
    for member, key in keys.items():
        if key is not None:
            by[key].append(member)
    return [sorted(v) for v in by.values() if len(v) > 1]


def exact_name(folder: Path, name: str) -> bool:
    return name in os.listdir(folder)


def library_check(root: Path, run: Path, recs: list[dict], rows: list[dict]) -> dict:
    """KPI-03 corpus part: duplicates and missing files of the product rows against independent
    checks of the same files and against the manifest."""
    by_folder = {Path(r["txt"]).parent.as_posix(): r for r in recs}
    songs = {r["path"]: r for r in rows if not r["audio_only"]}
    ids = {p: by_folder[p]["id"] if p in by_folder else None for p in songs}

    # reference scanner of tools/ (usn.codec verdicts, same library reason codes)
    reference = {e["path"]: e for e in libindex.scan(root, False)["entries"]}
    verdict_diff, reason_diff = [], []
    for path in sorted(set(songs) | set(reference)):
        got, want = songs.get(path), reference.get(path)
        if got is None or want is None:
            verdict_diff.append({"id": ids.get(path), "product": got is not None, "reference": want is not None})
            continue
        if got["valid"] != (want["verdict"] == "valid"):
            verdict_diff.append({"id": ids[path], "product": got["valid"], "reference": want["verdict"]})
        a = set(got["reasons"]) - {"LIB-DUPLICATE"}
        b = set(want["reasons"]) - {"LIB-DUPLICATE"}
        if a != b:
            reason_diff.append({"id": ids[path], "product_only": sorted(a - b), "reference_only": sorted(b - a)})

    # duplicates: the oracle rule "same song" = same folded artist and title, first path canonical
    keys, expected = {}, set()
    for path, rec in by_folder.items():
        res = codec.parse((root / rec["txt"]).read_bytes())
        meta = (res.model or {}).get("metadata", {})
        if res.status != "fatal" and meta.get("title"):
            keys[path] = (libindex._fold(meta.get("artist") or ""), libindex._fold(meta["title"]))
    for g in groups(keys):
        expected.update(g[1:])
    flagged = {p for p, r in songs.items() if "LIB-DUPLICATE" in r["reasons"]}

    def pairs(field):
        found = groups({p: r[field] for p, r in by_folder.items()})
        return [{"ids": sorted(by_folder[p]["id"] for p in g), "product_flagged": len(flagged & set(g)),
                 "same_artist_title": len({keys.get(p) for p in g}) == 1} for g in found]

    # missing files: every header reference looked up on disk, independent of the product
    missing, case_only = collections.Counter(), []
    missing_ids = collections.defaultdict(set)
    refs = collections.Counter()
    for path, rec in by_folder.items():
        folder = root / path
        tags = libindex._header((root / rec["txt"]).read_bytes())
        wanted = [("AUDIO", tags.get("AUDIO") or tags.get("MP3"), True)]
        wanted += [(t, tags.get(t), False) for t in ("VIDEO", "COVER", "INSTRUMENTAL")]
        expect = set()
        for tag, name, audio in wanted:
            if not name:
                continue
            refs[tag] += 1
            if code := libindex._ref_problem(folder, name, audio):
                expect.add(code)
                missing[f"{tag}:{code}"] += 1
            elif "/" not in name and not exact_name(folder, name):
                case_only.append({"id": rec["id"], "tag": tag})
        got = set(songs.get(path, {}).get("reasons", ())) & set(MISSING)
        if got != expect:
            missing_ids["mismatch"].add(rec["id"])
        for code in got:
            missing_ids[code].add(rec["id"])

    manifest_codes = collections.Counter(c["code"] for r in recs for c in r["reasons"])
    return {
        "product_song_rows": len(songs),
        "product_audio_only_rows": len(rows) - len(songs),
        "manifest_songs_without_row": sorted(r["id"] for p, r in by_folder.items() if p not in songs),
        "rows_without_manifest_song": sum(p not in by_folder for p in songs),
        "product_valid": sum(r["valid"] for r in songs.values()),
        "product_reason_counts": dict(sorted(collections.Counter(c for r in songs.values() for c in r["reasons"]).items())),
        "manifest_reason_counts": dict(sorted(manifest_codes.items())),
        "reference_scanner": {"entries": len(reference), "verdict_differences": verdict_diff,
                              "reason_differences_without_duplicate": reason_diff},
        "duplicates": {
            "expected_by_artist_title": len(expected),
            "product_flagged": len(flagged),
            "expected_not_flagged": sorted(ids[p] for p in expected - flagged),
            "flagged_not_expected": sorted(ids[p] for p in flagged - expected),
            "flagged_ids": sorted(ids[p] for p in flagged),
            "manifest_same_id": len(groups({p: r["id"] for p, r in by_folder.items()})),
            "manifest_same_txt_sha256": pairs("txt_sha256"),
            "manifest_same_audio_sha256": pairs("audio_sha256"),
        },
        "missing_files": {
            "references_checked": dict(refs),
            "independent_counts": dict(sorted(missing.items())),
            "product_ids_by_code": {c: sorted(v) for c, v in missing_ids.items() if c != "mismatch"},
            "songs_with_mismatch": sorted(missing_ids["mismatch"]),
            "manifest_audio_missing": manifest_codes.get("RC-MAN-AUDIO-MISSING", 0),
            "references_resolving_only_case_insensitively": case_only,
        },
    }


def first_note_s(model: dict) -> float:
    """First note of the first line of the voice the smoke run sings (P1, else the only voice)."""
    voices = model["voices"]
    voice = next((v for v in voices if v.get("id") == "P1"), voices[0])
    return voice["lines"][0]["notes"][0]["start_s"]


def song_ends(p: Product) -> int:
    """Normal song ends so far, from the product event log."""
    return p.log.read_text().count('"song.end"') if p.log.exists() else 0


def smoke(p: Product, index: int, path: str, rec: dict, root: Path, seconds: float = SMOKE_S) -> dict:
    """Play one listed song and return its record; `failures` holds reason codes."""
    out = {"id": rec["id"], "failures": []}
    row = p.focus(index)
    if row["path"] != path:
        raise RuntimeError("list order changed")
    if not row["valid"]:
        # only the fatal codes explain it; warnings are not failure reasons
        out["failures"] = [c for c in row["reasons"] if c in libindex.FATAL or codec.SEVERITY.get(c) == "fatal"] or ["smoke-invalid-without-reason"]
        out["listed"] = "invalid"
        return out
    ends = song_ends(p)
    t0 = time.monotonic()
    p.ok(cmd="select")
    voiced = False
    while True:
        st = p.state()
        if st["load_error"]:
            out["failures"] = [st["load_error"]]
            return out
        if st["screen"] == "voice" and not voiced:
            p.ok(cmd="voice", voice="P1" if st["focus"] == "voice-p1" else "P2")
            voiced = out["duet"] = True
        elif st["playing"] and st["screen"] == "play":
            break
        if time.monotonic() - t0 > LOAD_TIMEOUT_S:
            out["failures"] = ["smoke-load-timeout"]
            p.send(cmd="abort")
            return out
        time.sleep(0.05)
    out["load_s"] = round(time.monotonic() - t0, 2)
    decoded = st["song"]["audio_frames"] / RATE
    out["decoded_s"] = round(decoded, 3)
    declared = rec["audio_duration_s"]
    out["declared_s"] = declared
    if declared is None or decoded < declared - SHORT_AUDIO_S:
        out["failures"].append("smoke-audio-short")
    if rec["notes_end_s"] is not None and rec["notes_end_s"] > decoded + NOTES_TOLERANCE_S:
        out["failures"].append("RC-SCR-DURATION-LONGER")
    first = first_note_s(codec.parse((root / rec["txt"]).read_bytes()).model)
    target_ms = (first + seconds) * 1000
    out["first_note_s"] = round(first, 3)
    t1 = time.monotonic()
    clock = 0.0
    while True:
        st = p.state()
        if st["playing"] and st["screen"] == "play":
            clock = st["clock_ms"]
            out["xruns"] = st["xruns"]
            if clock >= target_ms:
                break
        else:
            # the song may end inside the window; anything earlier or an error is a failure
            out["ended_at_ms"] = round(clock)
            if st["load_error"] or song_ends(p) == ends:
                out["failures"].append("smoke-playback-stopped")
            break
        if time.monotonic() - t1 > first + seconds + 60:
            out["failures"].append("smoke-clock-stalled")
            break
        time.sleep(min(0.5, max(0.05, (target_ms - clock) / 1000)))
    out["clock_ms"] = round(clock)
    for _ in range(3):  # leave play or result screen; the trace is written when playback stops
        if p.state()["screen"] == "songs":
            break
        p.send(cmd="abort")
    if p.state()["screen"] != "songs":
        raise RuntimeError("did not return to the song list")
    lines = [json.loads(ln) for ln in p.trace.read_text().splitlines()]
    shown = [e for e in lines if e["kind"] == "line_start" and e["line"] == 0]
    notes = [e["song_ms"] for e in lines if e["kind"] == "note_start"]
    out["first_line_presented"] = bool(shown)
    out["notes_presented"] = len(notes)
    if not shown or abs(shown[0]["song_ms"] - first * 1000) > 1.0:
        out["failures"].append("smoke-first-line-not-presented")
    p.trace.unlink()
    return out


def worker(k: int, todo: list, root: Path, run: Path, results: Path, lock: threading.Lock, crashes: list) -> None:
    p = None
    for path, rec in todo:
        for attempt in (1, 2):
            try:
                if p is None:
                    p = Product(run / f"worker-{k}")
                    p.open_songs(root)
                    order = [r["path"] for r in p.rows()]
                    p.focus(0)
                out = smoke(p, order.index(path), path, rec, root)
            except (Dead, RuntimeError, OSError) as e:
                crashes.append({"id": rec["id"], "attempt": attempt, "error": type(e).__name__})
                with (run / f"worker-{k}" / "harness.log").open("a") as f:
                    f.write(f"{rec['id']} attempt {attempt}: {e}\n")
                if p is not None:
                    p.close()
                    p = None
                if attempt == 1:
                    continue
                out = {"id": rec["id"], "failures": ["smoke-crash" if isinstance(e, Dead) else "smoke-harness"]}
            if attempt == 2:
                out["retried"] = True
            break
        with lock, results.open("a") as f:
            f.write(json.dumps(out, sort_keys=True) + "\n")
    if p is not None:
        crashes.append({"worker": k, "exit": p.close()})


def corpus_changed(root: Path, recs: list[dict]) -> list[str]:
    """Ids of the manifest songs whose pinned `.txt` or audio no longer has the manifest hash."""
    return [r["id"] for r in recs
            if sha256(root / r["txt"]) != r["txt_sha256"] or (r["audio"] and sha256(root / r["audio"]) != r["audio_sha256"])]


def summarize(run: Path, recs: list[dict], results: Path, library: dict) -> dict:
    """KPI-02 aggregate of the per-song records (counts, ids and reason codes only)."""
    songs = {r["id"]: r for r in map(json.loads, results.read_text().splitlines())}
    for sid in library["manifest_songs_without_row"]:
        songs[sid] = {"id": sid, "failures": ["smoke-not-listed"]}
    wanted = {r["id"] for r in recs}
    measured = [songs[i] for i in sorted(wanted & set(songs))]
    failed = [s for s in measured if s["failures"]]
    played = [s for s in measured if "clock_ms" in s]
    errors = collections.Counter()
    for log in run.rglob("stderr.log"):
        errors.update(ln.split(":")[0] for ln in log.read_text(errors="replace").splitlines() if "ERROR" in ln or "WARNING" in ln)
    stat = lambda key: [s[key] for s in played if s.get(key) is not None]  # noqa: E731
    return {
        "denominator": len(recs), "measured": len(measured), "playable": len(measured) - len(failed),
        "failures": [{"id": s["id"], "reasons": s["failures"]} for s in failed],
        "failures_by_reason": dict(sorted(collections.Counter(c for s in failed for c in s["failures"]).items())),
        "played": len(played), "ended_inside_window": sum("ended_at_ms" in s for s in played),
        "duets_played": sum(bool(s.get("duet")) for s in played),
        "first_note_s_max": max(stat("first_note_s"), default=None),
        "decoded_s_min_max": [min(stat("decoded_s"), default=None), max(stat("decoded_s"), default=None)],
        "decoded_minus_declared_s_min_max": [
            round(f(s["decoded_s"] - s["declared_s"] for s in played if s["declared_s"] is not None), 3)
            for f in (min, max)] if played else None,
        "songs_with_xruns": sum(bool(s.get("xruns")) for s in played),
        "retried": sorted(s["id"] for s in measured if s.get("retried")),
        "stderr_error_warning_lines": dict(errors),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus-v2.jsonl")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, help="smoke only the first N songs (trial run; not a measurement)")
    a = ap.parse_args()
    root, work = resolve("USN_CORPUS_DIR"), resolve("USN_WORK_DIR")
    run = work / "runs" / a.run_id
    run.mkdir(parents=True, exist_ok=True)
    recs, manifest_sha = load_manifest(a.manifest or work / "manifests" / "corpus-v2.jsonl")
    commit = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()

    changed = corpus_changed(root, recs)
    txts = sum(1 for p in root.rglob("*") if p.suffix.lower() == ".txt")
    print(f"corpus: {len(recs)} manifest songs, {txts} .txt files, {len(changed)} changed", flush=True)

    p = Product(run / "library")
    first = p.open_songs(root)
    rows = p.rows()
    p.close()
    again = Product(run / "library")
    second = again.open_songs(root)
    same = again.rows() == rows
    again.ok(cmd="rescan")
    third = again.wait_scan()
    same_rescan = [(r["path"], r["valid"], r["reasons"]) for r in again.rows()] == [(r["path"], r["valid"], r["reasons"]) for r in rows]
    again.close()
    library = library_check(root, run, recs, rows)
    library |= {"first_scan_parsed": first["parsed"], "restart_parsed": second["parsed"], "rescan_parsed": third["parsed"],
                "restart_rows_identical": same, "rescan_rows_identical": same_rescan,
                "index_error": first["index_error"]}
    print(f"library: {library['product_song_rows']} song rows, {library['product_valid']} valid", flush=True)

    by_folder = {Path(r["txt"]).parent.as_posix(): r for r in recs}
    results = run / "results.jsonl"
    done = {json.loads(ln)["id"] for ln in results.read_text().splitlines()} if results.exists() else set()
    todo = [(r["path"], by_folder[r["path"]]) for r in rows if r["path"] in by_folder]
    todo = [t for t in todo[: a.limit] if t[1]["id"] not in done]
    lock, crashes = threading.Lock(), []
    threads = [threading.Thread(target=worker, args=(k, todo[k :: a.workers], root, run, results, lock, crashes))
               for k in range(a.workers)]
    for t in threads:
        t.start()
    while running := [t for t in threads if t.is_alive()]:
        running[0].join(60)
        n = len(results.read_text().splitlines()) if results.exists() else 0
        print(f"smoke: {n} done", flush=True)

    summary = {
        "schema": "usn.kpi02-product/0", "run_id": a.run_id, "product_commit": commit,
        "manifest_sha256": manifest_sha, "manifest_songs": len(recs), "corpus_txt_files": txts,
        "corpus_files_changed": changed, "workers": a.workers, "limit": a.limit,
        "process_events": crashes, "library": library, **summarize(run, recs, results, library),
    }
    (run / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: summary[k] for k in ("denominator", "measured", "playable", "failures_by_reason")}))
    return 0 if summary["measured"] == len(recs) else 1


if __name__ == "__main__":
    sys.exit(main())
