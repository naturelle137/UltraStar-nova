# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Search correctness (KPI-06) and library responsiveness (KPI-04) measured with the product
(WP-M2-18, VM-02). Host only, not part of check.sh (the name keeps pytest from collecting it).

  uv run --project tools --locked python -I product/tests/measure_search.py --run-id ID \
      --set 5000 --phase kpi06
  with-corpus uv run ... measure_search.py --run-id ID --set corpus --phase kpi04

`--set` is a DS-LIB-SCALE size (generated for the run) or `corpus` (USN_CORPUS_DIR, read-only).
kpi06: every DS-Q query through the control interface of a headless product; the oracle comes from
the generator or, for the corpus, from the reference scanner and codec. kpi04: a product in a
window; IMP, SRCH, NAV and (generated libraries) BG and LIST from the product event log, converted to
`usn.response` input. Queries, paths, config and logs stay under USN_WORK_DIR/runs/ID; the
printed summary holds counts, numbers and query ids only (M1-R1).

`--rcsim` (WP-M3-07) starts the product, with its Gamescope, through `usn-rcsim run --lc LC-U`; the
harness stays outside the scope. A drawing run fails unless the renderer is the iGPU. A run that
RC-SIM rejects is repeated (`--attempts`); every attempt is listed in the summary. A second call
with the same run id and commit keeps the valid KPI-04 repetitions and measures the missing ones.
"""

import argparse
import bisect
import contextlib
import json
import os
import random
import select
import shutil
import statistics
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus_smoke import Dead, Product  # noqa: E402
from test_headless import PROJECT, godot  # noqa: E402
from usn import codec, libindex, libscale, rcsim, response, stats  # noqa: E402
from usn.paths import REPO_ROOT, resolve  # noqa: E402

LIB_SEED = 7
TOP = 10
REFRESH_HZ = 60
MIN_FPS = 0.9 * REFRESH_HZ  # a window that is not presented (no active output) draws about once a second
QUERY_MAX = 40  # usn_core::songlist::QUERY_MAX
QUIET_PCT = 10.0  # host busy outside a run (ADR-0018 non-scope figure)
BUSY_RUN_PCT = 20.0  # host busy during a run, product and harness included
QUIET_WINDOW_S = 10.0
TYPED_MAX = 12  # characters typed per query
LIST_WATCH_S = 60.0  # wait for an unprompted listing before the first rescan
REPLY_TIMEOUT_S = 120.0


def now_ms() -> int:
    return time.clock_gettime_ns(time.CLOCK_MONOTONIC) // 1_000_000  # the event log's clock


def rcsim_record(stdout: str) -> dict:
    """The run record `usn-rcsim run` prints after the product has ended."""
    for line in reversed(stdout.splitlines()):
        if line.startswith("{") and '"run_id"' in line:
            r = json.loads(line)
            scope = r.get("scope") or {}
            return {"run_id": r["run_id"], "profile": r["profile"], "lc": r["lc"], "valid": r["valid"],
                    "host_nonscope_pct": r["hygiene"]["host_nonscope_pct"],
                    "group_nonscope_pct": r["hygiene"]["group_nonscope_pct"],
                    "violations": len(r["violations"]), "ballast_ok": r["ballast_ok"],
                    "memory_peak": scope.get("memory_peak"), "oom_kill": scope.get("oom_kill")}
    raise Dead("usn-rcsim printed no run record")


def igpu_renderer(banner: list[str]) -> list[str]:
    """The engine and device lines of the start banner; fails unless every device is the iGPU."""
    lines = [x for x in banner if "Using Device" in x or x.startswith("Godot Engine")]
    devices = [x for x in lines if "Using Device" in x]
    if not devices or any("Intel" not in x for x in devices):
        raise Dead(f"not rendered on the iGPU: {devices}")
    return lines


class App(Product):
    """The product under control; remembers send and reply time of every command."""

    def __init__(self, work: Path, display: str, scoped: bool = False):
        self.scoped, self.record = scoped, None
        work.mkdir(parents=True, exist_ok=True)
        self.log, self.err = work / "events.jsonl", work / "stderr.log"
        self.banner: list[str] = []
        args = [godot(), "--path", str(PROJECT)]
        if display == "headless":
            args.append("--headless")
        else:
            args += ["--resolution", "1920x1080"]
        if display == "gamescope":
            args = ["gamescope", "--backend", "headless", "-W", "1920", "-H", "1080", "-r", str(REFRESH_HZ),
                    "--", *args, "--display-driver", "x11"]
        args += ["--", "--usn-audio=null", "--usn-control", "--usn-skip-start",
                 f"--usn-event-log={self.log}", f"--usn-config-dir={work / 'cfg'}"]
        if scoped:
            args = [sys.executable, "-m", "usn.rcsim", "run", "--lc", "LC-U", "--", *args]
        # Godot's own logs may name song files: keep them in the run directory
        env = dict(os.environ, XDG_DATA_HOME=str(work / "data"), XDG_STATE_HOME=str(work / "state"))
        with self.err.open("a") as err:
            self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=env)
        self.buf = b""
        self.sent: tuple[int, int] = (0, 0)

    def send(self, **cmd) -> dict:
        t0 = now_ms()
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
                    self.sent = (t0, now_ms())
                    return json.loads(line)
                self.banner.append(line.decode(errors="replace"))
                continue
            if not select.select([self.p.stdout], [], [], max(0.0, deadline - time.monotonic()))[0]:
                raise Dead("no reply")
            chunk = os.read(self.p.stdout.fileno(), 1 << 16)
            if not chunk:
                raise Dead(f"process ended with {self.p.wait()}")
            self.buf += chunk

    def close(self) -> int | None:
        if not self.scoped:
            return super().close()
        try:
            self.ok(cmd="quit")
            out = self.p.communicate(timeout=60)[0]
        except (Dead, RuntimeError, subprocess.TimeoutExpired):
            self.p.terminate()  # usn-rcsim stops its scope and frees the lock on SIGTERM
            self.p.wait()
            return None
        self.record = rcsim_record((self.buf + out).decode(errors="replace"))
        return self.p.returncode

    def events(self) -> list[dict]:
        text = self.log.read_text()
        return [json.loads(x) for x in text[: text.rfind("\n") + 1].splitlines()]

    def wait_event(self, state: str, after_ms: int, timeout_s: float = 600) -> dict:
        deadline = time.monotonic() + timeout_s
        while True:
            for e in self.events():
                if e["kind"] == "readiness" and e["state"] == state and e["t_ms"] >= after_ms:
                    return e
            if time.monotonic() > deadline:
                raise Dead(f"no {state} event")
            time.sleep(0.2)


def presentations(events: list[dict], commands: list[dict]) -> list[dict]:
    """Join every command to the `ui_presented` whose input time lies between its send and its
    reply. Commands are serial, so a window holds the input time of its own command only; a missing
    or second one (a real key press, a window that does not draw) fails the run. Times are
    truncated to ms on both sides."""
    shown = sorted((e for e in events if e["kind"] == "ui_presented"), key=lambda e: e["input_t_ms"])
    inputs = [e["input_t_ms"] for e in shown]
    out = []
    for c in commands:
        lo, hi = c["sent_ms"], c["reply_ms"]
        i = next((k for k in range(bisect.bisect_left(inputs, lo), len(inputs)) if inputs[k] <= hi), None)
        if i is None or (i + 1 < len(inputs) and inputs[i + 1] < hi):
            raise ValueError(f"command {c['id']}: no unique presentation in [{lo}, {hi}] ms")
        out.append({**c, "input_ms": inputs[i], "shown_ms": shown[i]["t_ms"]})
    return out


# ---------- libraries ----------


def corpus_entries(root: Path) -> list[dict]:
    """Title and artist of every song folder the reference scanner lists, read from its `.txt`
    through the reference codec (raw header where the codec rejects the file)."""
    out = []
    for e in libindex.scan(root, False)["entries"]:
        folder = root / e["path"]
        txt = sorted(n for n in os.listdir(folder) if n.lower().endswith(".txt"))[0]
        data = (folder / txt).read_bytes()
        res = codec.parse(data)
        meta = (res.model or {}).get("metadata") or {}
        tags = libindex._header(data) if res.status == "fatal" else {}
        out.append({"id": e["path"], "title": meta.get("title") or tags.get("TITLE") or "",
                    "artist": meta.get("artist") or tags.get("ARTIST") or ""})
    return out


def library(a, run: Path) -> tuple[Path, list[dict]]:
    if a.set == "corpus":
        root = resolve("USN_CORPUS_DIR")
        return root, corpus_entries(root)
    root = run / f"lib-{a.set}"
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    return root, libscale.write_library(root, int(a.set), LIB_SEED)["songs"]


def seed_lists(work: Path, entries: list[dict], n: int) -> None:
    """WP-M5-01: a configuration that already holds `n` collections and evening lists of ten
    songs each (the store file of the product, `collections.json`), so a run measures the
    product with the lists loaded."""
    if not n:
        return
    ids = sorted(e["id"] for e in entries)
    text = lambda v: str(v).strip() or None  # noqa: E731
    songs = {e["id"]: {"artist": text(e["artist"]), "decade": int(e["year"]) // 10 * 10, "genre": text(e["genre"]),
                       "language": text(e["language"]), "missing": False} for e in entries}
    lists = {f"L{i + 1:04}": {"items": [ids[(i * 97 + k * 13) % len(ids)] for k in range(10)],
                               "kind": "evening" if i % 2 else "collection", "name": f"List {i:02}"} for i in range(n)}
    (work / "cfg").mkdir(parents=True, exist_ok=True)
    (work / "cfg" / "collections.json").write_text(json.dumps(
        {"lists": lists, "next": n + 1, "schema": "usn.collections/0", "songs": songs}, ensure_ascii=False))


def queries(entries: list[dict], per_class: int) -> list[dict]:
    return libscale.make_queries({"songs": entries, "size": len(entries), "seed": LIB_SEED}, per_class)["queries"]


# ---------- KPI-06 ----------


def top_hits(app: App, query: str) -> tuple[dict, list[str]]:
    app.ok(cmd="search", query=query)
    s = app.state()["songs"]
    while s["first"]:
        app.ok(cmd="page", dir="up")
        s = app.state()["songs"]
    return s, [unicodedata.normalize("NFC", r["path"]) for r in s["rows"][:TOP]]


def kpi06(a, run: Path, root: Path, entries: list[dict]) -> dict:
    qs = queries(entries, a.per_class)
    seed_lists(run / "kpi06", entries, a.lists)
    app = App(run / "kpi06", a.display if a.rcsim else "headless", a.rcsim)
    records = []
    try:
        listed = app.open_songs(root)["total"]
        renderer = igpu_renderer(app.banner) if a.rcsim and a.display != "headless" else None
        organised = organise(app, entries, a.per_class) if a.set != "corpus" else None  # the corpus has no facets
        for q in qs:
            s, hits = top_hits(app, q["query"])
            oracle = {unicodedata.normalize("NFC", x) for x in q["oracle"]}
            records.append({
                "id": q["id"], "class": q["class"], "query": q["query"], "oracle": sorted(oracle),
                "top": hits, "total": s["total"], "pass": bool(oracle & set(hits)),
                "cut": len(q["query"]) > QUERY_MAX, "sort": s["sort"],
            })
    finally:
        exit_code = app.close()
    with (run / "kpi06" / "queries.jsonl").open("w") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    classes = {}
    for cls in libscale.CLASSES:
        rs = [r for r in records if r["class"] == cls]
        classes[cls] = {
            "n": len(rs), "pass": sum(r["pass"] for r in rs),
            "judged": cls in libscale.DETERMINISTIC,
            "over_query_max": sum(r["cut"] for r in rs),
            "missed": [r["id"] for r in rs if not r["pass"]][:20],
        }
    judged = [c for c in classes.values() if c["judged"]] + list((organised or {}).values())
    return {
        "listed": listed, "entries": len(entries), "per_class": a.per_class, "seed": LIB_SEED,
        "classes": classes, "organise": organised, "exit_code": exit_code,
        "green": all(c["n"] and c["pass"] == c["n"] for c in judged),
        "display": a.display if a.rcsim else "headless", "renderer": renderer, "rcsim": app.record,
    }


# ---------- WP-M5-04: grouping and the artist filter ----------

GROUPS = ("artist", "genre", "language", "decade")


def group_key(e: dict, by: str):
    """Group of a generated entry: folded text, the decade, or None for the missing value."""
    if by == "decade":
        return None if e["year"] in (None, "") else int(e["year"]) // 10 * 10
    v = str(e[by]).strip()
    return libscale.fold(v) if v else None


def group_oracle(entries: list[dict], by: str) -> list[str]:
    """Every song once: ascending group key, the missing value last, then the artist, title and id order."""
    def order(e):
        k = group_key(e, by)
        return (k is None, k if k is not None else "", libscale.fold(e["artist"]), libscale.fold(e["title"]), e["id"])
    return [unicodedata.normalize("NFC", e["id"]) for e in sorted(entries, key=order)]


def walk(app: App) -> list[str]:
    """All rows of the shown list in order, ten per page; the focus ends where the walk began."""
    total = app.state()["songs"]["total"]
    for _ in range(total - app.state()["songs"]["focus"] if total else 0):
        app.ok(cmd="navigate", dir="down")  # wraps to the first song
    out: list[str] = []
    while len(out) < total:
        rows = app.state()["songs"]["rows"]
        out += [unicodedata.normalize("NFC", r["path"]) for r in rows]
        for _ in rows:
            app.ok(cmd="navigate", dir="down")
    return out


def organise(app: App, entries: list[dict], per_class: int) -> dict:
    """Grouping (every song once, in the order of the group operation: ascending folded key, the missing
    value last, sizes and positions of the groups as reported) and the artist filter (its songs, with a
    query and with a genre facet equal to the intersection) on the library the product lists."""
    out: dict[str, dict] = {}
    for by in GROUPS:
        app.ok(cmd="group", by=by)
        want = group_oracle(entries, by)
        got = walk(app)
        sizes: dict = {}
        for e in entries:
            sizes[group_key(e, by)] = sizes.get(group_key(e, by), 0) + 1
        g = app.state()["songs"]["group"]
        out[f"group-{by}"] = {"n": 1, "pass": int(got == want and g["by"] == by and g["groups"] == len(sizes)),
                              "songs": len(got), "groups": g["groups"]}
        # the jump visits every group start once, in order
        starts = []
        for _ in range(g["groups"]):
            app.ok(cmd="page", dir="down")
            sg = app.state()["songs"]["group"]
            starts.append((sg["index"], sg["at"], sg["count"]))
        ok = [i for i, _, _ in starts] == [(k + 1) % g["groups"] for k in range(g["groups"])] and all(a == 0 for _, a, _ in starts)
        ok = ok and sum(c for _, _, c in starts) == len(entries)
        out[f"group-jump-{by}"] = {"n": 1, "pass": int(ok), "groups": g["groups"]}
    app.ok(cmd="group", by="none")
    rng = random.Random(LIB_SEED)
    artists = sorted({e["artist"] for e in entries if str(e["artist"]).strip()}, key=libscale.fold)
    picked = rng.sample(artists, min(per_class, len(artists)))
    res = {"artist": [], "artist+query": [], "artist+genre": []}
    ids = lambda es: {unicodedata.normalize("NFC", e["id"]) for e in es}  # noqa: E731
    for name in picked:
        mine = [e for e in entries if libscale.fold(e["artist"]) == libscale.fold(name)]
        app.ok(cmd="filter", artist=[name.upper()])  # folded
        res["artist"].append(set(walk(app)) == ids(mine))
        word = mine[0]["title"].split()[0]
        app.ok(cmd="filter")
        app.ok(cmd="search", query=word)
        hits = set(walk(app))
        app.ok(cmd="filter", artist=[name])
        res["artist+query"].append(set(walk(app)) == hits & ids(mine))
        app.ok(cmd="search", query="")
        genre = mine[0]["genre"]
        app.ok(cmd="filter", artist=[name], genre=[genre])
        res["artist+genre"].append(set(walk(app)) == ids(e for e in mine if libscale.fold(e["genre"]) == libscale.fold(genre)))
        app.ok(cmd="filter")
    for k, v in res.items():
        out[f"artist-filter {k}"] = {"n": len(v), "pass": sum(v)}
    assert app.state()["songs"]["total"] == len(entries)
    return out


# ---------- KPI-05 (WP-M5-09): metadata through the product index ----------

FIELDS05 = ("title", "artist", "language", "decade", "genre")
FACETS05 = ("artist", "language", "decade", "genre")  # the product shows these as filter facets; title as the row text


def source_tags(root: Path) -> dict[str, dict]:
    """Per song folder the five fields as the `.txt` header carries them (reference codec; raw header where
    the codec rejects the file). Empty is absent; the decade is the year's."""
    out = {}
    for e in libindex.scan(root, False)["entries"]:
        folder = root / e["path"]
        txt = sorted(n for n in os.listdir(folder) if n.lower().endswith(".txt"))[0]
        data = (folder / txt).read_bytes()
        res = codec.parse(data)
        meta = (res.model or {}).get("metadata") or {}
        raw = libindex._header(data) if res.status == "fatal" else {}
        text = lambda k, h: str(meta.get(k) or raw.get(h) or "").strip() or None  # noqa: E731
        year = meta.get("year")
        if year is None and str(raw.get("YEAR", "")).strip().isdigit():
            year = int(raw["YEAR"])
        out[unicodedata.normalize("NFC", e["path"])] = {
            "title": text("title", "TITLE"), "artist": text("artist", "ARTIST"), "genre": text("genre", "GENRE"),
            "language": text("language", "LANGUAGE"), "decade": year // 10 * 10 if year else None}
    return out


def walk_rows(app: App) -> list[dict]:
    """Like `walk`, with the rows (path, artist, title) instead of the paths."""
    total = app.state()["songs"]["total"]
    for _ in range(total - app.state()["songs"]["focus"] if total else 0):
        app.ok(cmd="navigate", dir="down")
    out: list[dict] = []
    while len(out) < total:
        rows = app.state()["songs"]["rows"]
        out += rows
        for _ in rows:
            app.ok(cmd="navigate", dir="down")
    return out


def items(v) -> list:
    """The product's reading of a tag: genre and language are comma lists (`a, b ,,c` -> a, b, c)."""
    return [x for x in (t.strip() for t in str(v).split(",")) if x] if v is not None else []


def miss_class(want: str, got: set) -> str | None:
    """None when the source item is among the surfaced values; else why not (never the values themselves)."""
    if want in got:
        return None
    if any(libscale.fold(g) == libscale.fold(want) for g in got):
        return "case-or-diacritics"  # listed, under another spelling of the same value
    return "absent" if not got else "other"


def kpi05(a, run: Path, root: Path) -> dict:
    """KPI-05 through the product index: every field the source tags carry is surfaced as the source says
    (F); per-field coverage (source-available, surfaced, derived). A field is surfaced when the song's row
    text (title, artist) or the filter facet values it is listed under (artist, language, decade, genre)
    show it; genre and language are comma lists, a song lists under each item. Aggregates and miss classes
    only: no title, path or tag value leaves the run directory."""
    src = source_tags(root)
    app = App(run / "kpi05", "headless")
    shown: dict[str, dict[str, set]] = {}
    try:
        listed = app.open_songs(root)["total"]
        for r in walk_rows(app):
            shown.setdefault(unicodedata.normalize("NFC", r["path"]), {}).update(
                title={r["title"]} if r["title"] else set(), row_artist={r["artist"]} if r["artist"] else set())
        facets = app.state()["songs"]["facets"]
        for field in FACETS05:
            for value in facets[field]:
                app.ok(cmd="filter", **{field: [value]})
                for path in walk(app):
                    shown.setdefault(path, {}).setdefault(field, set()).add(value)
            app.ok(cmd="filter")
        exit_code = app.close()
    except BaseException:
        app.close()
        raise
    fields = {}
    for f in FIELDS05:
        want = {p: items(t[f]) if f in ("genre", "language") else [t[f]] if t[f] is not None else [] for p, t in src.items()}
        got = {p: shown.get(p, {}).get(f, set()) for p in src}
        avail = [p for p in src if want[p]]
        surfaced = [p for p in src if got[p]]
        exact, folded, classes = 0, 0, {}
        for p in avail:
            cs = [miss_class(w, got[p]) for w in want[p]]
            exact += all(c is None for c in cs)
            folded += all(c in (None, "case-or-diacritics") for c in cs)
            for c in cs:
                if c:
                    classes[c] = classes.get(c, 0) + 1
        extra = [p for p in surfaced if not want[p]]  # surfaced without a source value: derived by the product
        # a surfaced value that no source item gives (a facet value of another song) is a wrong value
        wrong = sum(1 for p in surfaced if want[p] and any(g not in want[p] and not any(libscale.fold(g) == libscale.fold(w) for w in want[p]) for g in got[p]))
        fields[f] = {"source_available": len(avail), "surfaced": len(surfaced), "derived": len(extra),
                     "preserved_exact": exact, "preserved_folded": folded, "surplus_values": wrong,
                     "miss_classes_items": dict(sorted(classes.items())),
                     "coverage": round(len(surfaced) / len(src), 4),
                     "preservation": round(exact / len(avail), 4) if avail else None}
    unknown = sorted(set(shown) - set(src))
    return {"songs": len(src), "listed": listed, "not_in_product_list": len(set(src) - set(shown)), "unknown_to_source": len(unknown),
            "fields": fields, "preservation_ok": all(v["preserved_exact"] == v["source_available"] and not v["surplus_values"] for v in fields.values()),
            "exit_code": exit_code}


# ---------- KPI-04 ----------


def busy_pct(start: dict, end: dict, wall_s: float) -> float:
    n = len(end) - 1
    return (end["cpu"] - start["cpu"]) / os.sysconf("SC_CLK_TCK") / (n * wall_s) * 100


def idle_window(seconds: float) -> float:
    h0, t0 = rcsim.host_ticks(), time.monotonic()
    time.sleep(seconds)
    return busy_pct(h0, rcsim.host_ticks(), time.monotonic() - t0)


def gpu_busy() -> dict:
    out = {}
    for p in sorted(Path("/sys/class/drm").glob("card[0-9]/device/gpu_busy_percent")):
        with contextlib.suppress(OSError, ValueError):
            out[p.parts[-3]] = int(p.read_text())
    return out


def wait_quiet(window_s: float, wait_s: float) -> tuple[float, float]:
    """(host busy % of the last window, seconds waited); gives up after wait_s."""
    t0 = time.monotonic()
    while (pct := idle_window(window_s)) > QUIET_PCT and time.monotonic() - t0 < wait_s:
        print(f"host busy {pct:.1f} %, waiting", file=sys.stderr, flush=True)
        time.sleep(window_s)
    return pct, time.monotonic() - t0


class Session:
    """Commands of one run with their kind, for the join with the event log."""

    def __init__(self, app: App, seed: int):
        self.app, self.rng, self.commands = app, random.Random(seed), []

    def act(self, kind: str, **cmd) -> dict:
        time.sleep(self.rng.uniform(0.03, 0.08))  # inputs arrive at any phase of a frame
        self.app.ok(**cmd)
        c = {"id": f"c{len(self.commands)}", "kind": kind, "op": cmd["cmd"],
             "sent_ms": self.app.sent[0], "reply_ms": self.app.sent[1]}
        self.commands.append(c)
        return c


def bg(s: Session, root_size: int, n: int, timeout_s: float = 600, touch: tuple[Path, ...] = ()) -> list[tuple]:
    """KPI-04.BG: type, erase and move in the list while a requested rescan runs. Returns the rescan intervals;
    `usn.response` attributes an input to BG when it falls inside one. Ends after `n` such inputs. The files in
    `touch` are touched before every rescan, so that it reads those songs again (an import beside the list)."""
    intervals, inside, deadline = [], 0, time.monotonic() + timeout_s
    while inside < n:
        if time.monotonic() > deadline:
            raise Dead(f"only {inside} inputs fell into a rescan")
        for p in touch:
            os.utime(p)
        asked = now_ms()
        s.app.ok(cmd="rescan")
        first = len(s.commands)
        # the pause of `act` keeps two inputs out of one frame
        s.act("SRCH", cmd="search", op="type", char="a")
        s.act("SRCH", cmd="search", op="erase")
        # there and back, never against an end of the list (that would change nothing visible)
        pair = ("up", "down") if s.app.state()["songs"]["focus"] else ("down", "up")
        for d in pair:
            s.act("NAV", cmd="navigate", dir=d)
        end = s.app.wait_event("songs.ready", asked)["t_ms"]
        inside += sum(c["reply_ms"] < end for c in s.commands[first:])
        intervals.append((f"bg{len(intervals)}", asked, end, root_size))
    return intervals


def srch(s: Session, qs: list[dict], n: int) -> None:
    """Type queries key by key and erase them again; every key is one sample."""
    pool = [q["query"][:TYPED_MAX] for q in qs if q["deterministic"]]
    s.rng.shuffle(pool)
    count = 0
    while count < n:
        for q in pool:
            for ch in q:
                s.act("SRCH", cmd="search", op="type", char=ch)
            for _ in q:
                s.act("SRCH", cmd="search", op="erase")
            count += 2 * len(q)
            if count >= n:
                break
    assert s.app.state()["songs"]["query"] == ""


def collection_ids(lists: int) -> list[str]:
    """Ids of the collections (not the evening lists) `seed_lists` stores."""
    return [f"L{i + 1:04}" for i in range(0, lists, 2)]


def nav(s: Session, n: int, colls: list[str] = ()) -> None:
    """KPI-04.NAV: moves, and in every ten inputs a change of collection shown (set, then cleared; WP-M5-03,
    WP-M5-09), a change of grouping (set, then removed) and a change of the artist filter (set, then cleared;
    WP-M5-04). A change of any of these always changes the list on show."""
    moves = [("navigate", "down")] * 3 + [("navigate", "up"), ("page", "down"), ("page", "down"), ("page", "up")]
    artists = s.app.state()["songs"]["facets"]["artist"]
    for i in range(n):
        if i % 10 == 2 and colls:
            s.act("NAV", cmd="show-collection", list=colls[(i // 10) % len(colls)])
            continue
        if i % 10 == 3 and colls:
            s.act("NAV", cmd="show-collection")
            continue
        if i % 10 == 4 and artists:
            s.act("NAV", cmd="group", by=GROUPS[(i // 10) % len(GROUPS)])
            continue
        if i % 10 == 5 and artists:
            s.act("NAV", cmd="group", by="none")
            continue
        if i % 10 == 8 and len(artists) > 1:
            s.act("NAV", cmd="filter", artist=[s.rng.choice(artists)])
            continue
        if i % 10 == 9 and len(artists) > 1:
            s.act("NAV", cmd="filter")
            continue
        songs = s.app.state()["songs"]
        focus, total = songs["focus"], songs["total"]
        cmd, d = s.rng.choice(moves)
        # a move against the end of the list changes nothing visible: turn round
        if focus == 0:
            d = "down"
        elif focus == total - 1:
            d = "up"
        s.act("NAV", cmd=cmd, dir=d)
    s.app.ok(cmd="show-collection")  # whatever the last input left
    s.app.ok(cmd="group", by="none")
    s.app.ok(cmd="filter")


def nav_ops(shown: list[dict]) -> dict:
    """Input to presentation (ms) per kind of NAV input, so that a group change, a collection switch and
    a filter change are each seen on their own; counts and percentiles only."""
    out: dict[str, list[float]] = {}
    for c in shown:
        if c["kind"] == "NAV":
            out.setdefault({"group": "group", "show-collection": "collection", "filter": "filter"}.get(c["op"], "move"),
                           []).append(c["shown_ms"] - c["input_ms"])
    return {k: {"n": len(v), "median": statistics.median(v), "p95": pct(v, 95), "max": max(v)} for k, v in sorted(out.items())}


def lists_kept(app: App, n: int) -> dict:
    """After the rescans: every list is still there, with its members (a collection shows its ten songs)."""
    got = app.send(cmd="lists")["result"]
    colls = [x for x in got if x["kind"] == "collection"]
    app.ok(cmd="show-collection", list=colls[0]["id"]) if colls else None
    total = app.state()["songs"]["total"] if colls else None
    app.ok(cmd="show-collection")
    return {"lists": len(got), "expected": n, "first_collection_songs": total, "ok": len(got) == n and total == 10}


def new_song(staging: Path, n: int) -> tuple[Path, str]:
    title = f"Qzx Listprobe {n:03d}"
    e = {"id": f"ZZ{n:03d}", "artist": "Listprobe", "title": title, "genre": "Pop", "language": "English", "year": 2000}
    d = staging / e["id"]
    d.mkdir(parents=True)
    (d / "song.txt").write_bytes(libscale._txt(e, LIB_SEED))
    return d, title


def listing(s: Session, root: Path, run: Path, n: int, watch_s: float) -> dict:
    """KPI-04.LIST. The first file is watched without a command: seconds until the product lists it
    by itself (polled every 0.2 s). Every later one gets a rescan as soon as it is there: file in
    place -> next `songs.ready` (the requested-rescan path, diagnostic; these are the LIST samples)."""
    staging = run / "staging"
    shutil.rmtree(staging, ignore_errors=True)
    samples, watched, added = [], None, []
    stub = next(root.glob("*/song.wav")).read_bytes()
    try:
        for i in range(n):
            d, title = new_song(staging, i)
            (d / "song.wav").write_bytes(stub)
            before = s.app.state()["songs"]["total"]
            appeared = now_ms()
            d.rename(root / d.name)
            added.append(root / d.name)
            if watched is None:
                t0 = time.monotonic()
                while not (listed := s.app.state()["songs"]["total"] > before) and time.monotonic() - t0 < watch_s:
                    time.sleep(0.2)
                watched = {"seconds": watch_s, "listed_without_rescan": listed,
                           "listed_after_s": round(time.monotonic() - t0, 1) if listed else None}
                appeared = None  # the watch window is not a sample
                asked = now_ms()
            else:
                asked = appeared
            s.app.ok(cmd="rescan")
            ready = s.app.wait_event("songs.ready", asked)
            s.app.ok(cmd="search", query=title)
            st = s.app.state()["songs"]
            assert d.name in [r["path"] for r in st["rows"]], f"the new song is not listed: {st}"
            s.app.ok(cmd="search", query="")
            if appeared is not None:
                samples.append((f"f{i}", appeared, ready["t_ms"]))
    finally:
        for d in added:
            shutil.rmtree(d, ignore_errors=True)
    return {"watch": watched, "samples": samples}


def response_log(size: int, shown: list[dict], imports: list[tuple], files: list[tuple]) -> str:
    """`usn.response` input from the joined commands, import intervals and file samples."""
    rows = []
    for c in shown:
        rows.append({"kind": "input", "t_ms": c["input_ms"], "size": size, "id": c["id"], "action": c["kind"]})
        rows.append({"kind": "presentation", "t_ms": c["shown_ms"], "size": size, "id": c["id"]})
    for i, start, end, songs in imports:
        rows.append({"kind": "import_start", "t_ms": start, "size": size, "id": i})
        rows.append({"kind": "import_end", "t_ms": end, "size": size, "id": i, "songs": songs, "success": True})
    for i, start, end in files:
        rows.append({"kind": "file_appeared", "t_ms": start, "size": size, "id": i})
        rows.append({"kind": "entry_listed", "t_ms": end, "size": size, "id": i})
    rows.sort(key=lambda r: r["t_ms"])  # stable: a start stays before its end at equal times
    return "".join(json.dumps(r) + "\n" for r in rows)


def pct(values: list[float], q: int) -> float | None:
    return stats.percentile(values, q)[0] if values else None


def kpi04_run(a, run: Path, root: Path, qs: list[dict], rep: int, entries: list[dict] | None = None) -> dict:
    work = run / f"kpi04-r{rep}"
    shutil.rmtree(work, ignore_errors=True)  # a fresh configuration: the import is the initial one
    work.mkdir(parents=True)
    seed_lists(work, entries or [], a.lists)
    # Inside an RC-SIM scope the ballast alone is above the quiet limit; the scope's own host
    # hygiene judges the run (metrics.md 2.2).
    scoped = rcsim.MARKER in os.environ
    with rcsim.host_lock():  # no RC-SIM run of another job beside this one
        before, waited = (0.0, 0.0) if scoped else wait_quiet(a.quiet_window, a.wait_quiet)
        gpu_before = gpu_busy()
        h0, t0 = rcsim.host_ticks(), time.monotonic()
        app = App(work, a.display, a.rcsim)
        try:
            app.ok(cmd="folder", path=str(root))
            for c in ({"cmd": "navigate", "dir": "down"}, {"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, {"cmd": "select"}):
                app.ok(**c)
            start = app.wait_event("screen.songs", 0)["t_ms"]
            end = app.wait_event("songs.ready", start)["t_ms"]
            time.sleep(2.0)  # covers and the first frames of the list
            st = app.state()
            size = st["songs"]["total"]
            f0, w0 = st["frames"], time.monotonic()
            time.sleep(3.0)
            fps = (app.state()["frames"] - f0) / (time.monotonic() - w0)
            if a.display != "headless" and fps < MIN_FPS:
                raise Dead(f"the window presents {fps:.1f} frames/s: no valid presentation timestamps")
            if a.rcsim and a.display != "headless":
                igpu_renderer(app.banner)
            s = Session(app, LIB_SEED + rep)
            srch(s, qs, a.samples)
            nav(s, a.samples, collection_ids(a.lists))
            files = listing(s, root, run, a.files, a.watch) if a.set != "corpus" and a.files else None
            time.sleep(0.5)
            shown = presentations(app.events(), s.commands)
            behind = None
            if a.bg:
                during_rescan = Session(app, LIB_SEED + rep)
                touch = () if a.set == "corpus" else tuple(root.glob("*/song.txt"))  # the corpus is read-only
                intervals = bg(during_rescan, size, a.bg, touch=touch)
                time.sleep(0.5)
                behind = (intervals, presentations(app.events(), during_rescan.commands))
            kept = lists_kept(app, a.lists) if a.lists else None
        finally:
            exit_code = app.close()
        wall = time.monotonic() - t0
        during = busy_pct(h0, rcsim.host_ticks(), wall)
        after = 0.0 if scoped else idle_window(a.quiet_window)
    log = response_log(size, shown, [(f"imp{rep}", start, end, size)], files["samples"] if files else [])
    (work / "response.jsonl").write_text(log)
    report = response.compute(log)["sizes"][str(size)]
    if behind:  # a log of its own: rescans are no initial imports (IMP)
        bg_log = response_log(size, behind[1], behind[0], [])
        (work / "response-bg.jsonl").write_text(bg_log)
        behind_report = response.compute(bg_log)["sizes"][str(size)]
        report |= {k: behind_report[k] for k in ("BG.SRCH", "BG.NAV")}
        report["bg_rescan_s"] = [(end - start) / 1000 for _, start, end, _ in behind[0]]
    queued = {k: [c["shown_ms"] - c["sent_ms"] for c in shown if c["kind"] == k] for k in ("SRCH", "NAV")}
    return {
        "rep": rep, "size": size, "fps": round(fps, 1), "display": a.display,
        # with --rcsim the profile's own hygiene rule decides; the host figures include product and ballast
        "quiet": app.record["valid"] if a.rcsim else None if scoped else
                 before <= QUIET_PCT and after <= QUIET_PCT and during <= BUSY_RUN_PCT,
        "rcsim": app.record,
        "host_busy_pct": None if scoped else {"before": round(before, 1), "during_incl_product": round(during, 1),
                                              "after": round(after, 1), "waited_s": round(waited)},
        "gpu_busy_pct": {"before": gpu_before, "after": gpu_busy()},
        "response": report,
        "max_ms": {k: max((c["shown_ms"] - c["input_ms"] for c in shown if c["kind"] == k), default=None)
                   for k in ("SRCH", "NAV")},
        "nav_ops_ms": nav_ops(shown),
        "lists_kept": kept,
        "send_to_presented_ms": {k: {"median": statistics.median(v), "p95": pct(v, 95)} for k, v in queued.items() if v},
        "list_watch": files["watch"] if files else None,
        "renderer": [x for x in app.banner if "Using Device" in x or x.startswith("Godot Engine")],
        "exit_code": exit_code,
    }


def repetition(measure, cache: Path, commit: str, attempts: int) -> tuple[dict, list[dict]]:
    """(result to count, discarded attempts) of one KPI-04 repetition. `measure()` returns a result
    with `quiet`; a stored valid result of the same commit is kept."""
    if cache.exists():
        old = json.loads(cache.read_text())
        if old["result"]["commit"] == commit:
            return old["result"], old["discarded"]
    discarded = []
    for _ in range(attempts):
        result = {**measure(), "commit": commit}
        if result["quiet"]:
            cache.write_text(json.dumps({"result": result, "discarded": discarded}))
            return result, discarded
        discarded.append(result)
        print(f"run discarded: {result['rcsim']}", file=sys.stderr, flush=True)
    raise Dead(f"no valid run in {attempts} attempts")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--set", required=True, help="DS-LIB-SCALE size or 'corpus'")
    ap.add_argument("--phase", choices=("kpi06", "kpi04", "kpi05"), required=True)
    ap.add_argument("--per-class", type=int, default=100, help="DS-Q queries per class")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--samples", type=int, default=300, help="SRCH and NAV inputs per run")
    ap.add_argument("--bg", type=int, default=0, help="inputs wanted while a rescan runs (KPI-04.BG), per run")
    ap.add_argument("--lists", type=int, default=0, help="collections and evening lists in the configuration (WP-M5-01)")
    ap.add_argument("--files", type=int, default=11, help="files added per run (the first one is watched)")
    ap.add_argument("--watch", type=float, default=LIST_WATCH_S)
    ap.add_argument("--wait-quiet", type=float, default=1800, help="longest wait for a quiet host per run, s")
    ap.add_argument("--quiet-window", type=float, default=QUIET_WINDOW_S)
    ap.add_argument("--display", choices=("window", "gamescope", "headless"), default="window",
                    help="kpi04 (and kpi06 with --rcsim): desktop window, nested headless Gamescope 1080p60, or no drawing (harness test only)")
    ap.add_argument("--rcsim", action="store_true", help="product inside RC-SIM, LC-U")
    ap.add_argument("--attempts", type=int, default=4, help="--rcsim: runs per kpi04 repetition (and of kpi06) until one is valid")
    a = ap.parse_args(argv)
    if a.rcsim:
        os.sched_setaffinity(0, rcsim.load_config()["scope"]["harness_cpus"])
    run = resolve("USN_WORK_DIR") / "runs" / a.run_id
    run.mkdir(parents=True, exist_ok=True)
    os.environ["USN_WORK_DIR"] = str(run)  # the reference scanner's index stays with the run
    root, entries = library(a, run)
    commit = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    # a changed tree must not pass as that commit
    if subprocess.run(["git", "-C", str(REPO_ROOT), "status", "--porcelain", "--", "product", "tools"],
                      capture_output=True, text=True).stdout.strip():
        commit += "-dirty"
    out = {"schema": "usn.measure-search/0", "set": a.set, "phase": a.phase, "commit": commit,
           "date": time.strftime("%Y-%m-%d"), "rcsim": a.rcsim, "lists": a.lists}
    if a.phase == "kpi05":
        if a.set != "corpus":
            raise SystemExit("kpi05 reads the corpus: --set corpus")
        out["kpi05"] = kpi05(a, run, root)
    elif a.phase == "kpi06":
        out["discarded"] = []
        with rcsim.host_lock() if a.rcsim else contextlib.nullcontext():  # no reply timeout while waiting
            for _ in range(a.attempts if a.rcsim else 1):
                shutil.rmtree(run / "kpi06", ignore_errors=True)
                out["kpi06"] = kpi06(a, run, root, entries)
                if not a.rcsim or out["kpi06"]["rcsim"]["valid"]:
                    break
                out["discarded"].append(out["kpi06"]["rcsim"])
                print(f"run discarded: {out['discarded'][-1]}", file=sys.stderr, flush=True)
            else:
                raise Dead(f"no valid run in {a.attempts} attempts")
    else:
        qs = queries(entries, a.per_class)
        out["runs"], out["discarded"] = [], []
        logs, bg_logs = [], []
        for rep in range(1, a.reps + 1):
            if a.rcsim:
                result, discarded = repetition(lambda rep=rep: kpi04_run(a, run, root, qs, rep, entries),
                                               run / f"kpi04-r{rep}.json", commit, a.attempts)
                out["runs"].append(result)
                out["discarded"] += discarded
            else:
                out["runs"].append(kpi04_run(a, run, root, qs, rep, entries))
            logs.append((run / f"kpi04-r{rep}" / "response.jsonl").read_text())
            bg_log = run / f"kpi04-r{rep}" / "response-bg.jsonl"
            if bg_log.exists():
                bg_logs.append(bg_log.read_text())
            print(json.dumps(out["runs"][-1]), file=sys.stderr, flush=True)
        out["pooled"] = pooled(logs)
        if bg_logs:
            for size, r in pooled(bg_logs).items():
                out["pooled"][size] |= {k: r[k] for k in ("BG.SRCH", "BG.NAV")}
    if a.set != "corpus":
        shutil.rmtree(root, ignore_errors=True)
    (run / f"summary-{a.phase}.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0


def pooled(logs: list[str]) -> dict:
    """One `usn.response` report over all runs: ids made unique, clocks shifted one after another."""
    rows, offset = [], 0
    for n, text in enumerate(logs):
        part = [json.loads(x) for x in text.splitlines()]
        base = part[0]["t_ms"]
        for r in part:
            r["t_ms"] += offset - base
            r["id"] = f"r{n}.{r['id']}"
        rows += part
        offset = rows[-1]["t_ms"] + 1
    return response.compute("".join(json.dumps(r) + "\n" for r in rows))["sizes"]


if __name__ == "__main__":
    sys.exit(main())
