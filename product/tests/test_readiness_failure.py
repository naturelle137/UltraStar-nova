# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Readiness under failure injection on the product's preparation path (KPI-07, VM-12, WP-M4-03).

Every VM-12 scenario (RDY-27..39) is injected into the running app through the worker launcher
(`USN_PREP_CMD`, stub workers) or into its input and store, and the verdict is read from the control
interface. The expected end state, reason and offers are not the product's: they are the last
observation of the conformance case of the same RDY row (`tests/conformance/readiness/cases`,
hand-derived from readiness-semantics.md). Where the product differs, `DIFFS` states the product's
verdict next to the specified one; the test then pins the product to that verdict, so a fix (or a
new regression) fails here until the table and docs/evidence/reports/kpi-07-product.md are updated.
Synthetic audio only; no models, no corpus. States are measured, no timing.
"""

import json
import re
import time

import pytest
from test_headless import PROJECT, send, start
from test_prepare import jobs, library, queue_file, readiness, tune_wav
from test_songlist import open_songs, quit_clean, wait_ready
from usn import paths

CASES = paths.REPO_ROOT / "tests" / "conformance" / "readiness" / "cases"
REPORT = paths.REPO_ROOT / "docs" / "evidence" / "reports" / "kpi-07-product.md"
LAUNCHER = PROJECT / "bin" / "usn-prep"
PIPELINE = re.search(r'PIPELINE = "([^"]+)"', (PROJECT.parent / "prep" / "src" / "usn_prep" / "__init__.py").read_text())[1]
SONG = "Testers - Plain Tune.wav"
KEYS = ("state", "reason", "offers", "flags")


def spec(case_id, op, last=False):
    """(state, reason, offers, flags) the conformance case expects after its first (or last) `op`
    event: from the RDY rows, not from the product."""
    events = json.loads((CASES / f"{case_id}.json").read_text())["events"]
    hits = [e["expect"] for e in events if e["op"] == op and "state" in e.get("expect", {})]
    exp = hits[-1 if last else 0]
    return exp["state"], exp.get("reason"), sorted(exp.get("offers", [])), sorted(exp.get("flags", []))


def view(p):
    """The verdict as the conformance cases state it. `SCORING_CONTOUR` marks the scoring mode of
    every song prepared from plain audio (RDY-10, ADR-0034); it is no reduction a scenario injects,
    so a verdict that carries only it reads as `playable`. Its own case: rdy10-scoring-contour-reduced."""
    r = readiness(p)
    flags = sorted(f for f in r["flags"] if f != "SCORING_CONTOUR")
    plain = r["state"] == "playable-reduced" and not flags and r["reason"] is None
    return ("playable", None, [], []) if plain else (r["state"], r["reason"], sorted(r["offers"]), flags)


@pytest.fixture(autouse=True)
def hermetic(monkeypatch):
    monkeypatch.delenv("USN_PREP_CMD", raising=False)
    monkeypatch.delenv("USN_MODEL_DIR", raising=False)
    assert LAUNCHER.is_file(), "build.sh installs the worker launcher"


# --- stub workers: one shell script each, the real worker's protocol (usn.prep-event/0) ---------

HEAD = 'while [ $# -gt 0 ]; do case "$1" in --out) out="$2";; --wav) wav="$2";; esac; shift; done\n'
PROGRESS = """echo '{"event":"progress","stage":"separate","progress":0.3}'\n"""


def done(flags='"lyrics-free"', reason='"MISSING_LYRICS"', duration="7.5", extra=""):
    """A worker that publishes a complete song (the stand-in for a successful attempt)."""
    return (
        PROGRESS + 'mkdir -p "$out"\n'
        "printf '#TITLE:t\\n#ARTIST:a\\n#AUDIO:x.wav\\n#BPM:300\\n#GAP:0\\n: 0 4 0 la \\nE\\n' > \"$out/song.txt\"\n"
        """echo '{"schema":"usn.contour-ref/0","frames":[]}' > "$out/contour.json"\n"""
        f"""echo '{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":{duration},"note_coverage":[[0,4]],"flags":[{flags}],"reason":{reason}}}' > "$out/prep.json"\n"""
        + extra
        + f"""echo '{{"event":"done","flags":[{flags}],"reason":{reason}}}'\n"""
    )


def failed(reason, code=1):
    return PROGRESS + f"""echo '{{"event":"failed","reason":"{reason}"}}'\nexit {code}\n"""


def use_worker(monkeypatch, tmp_path, body):
    script = tmp_path / "stub.sh"
    script.write_text(HEAD + body)
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")


def boot(tmp_path, root):
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    return p, log


def settle(p, timeout=60):
    """The verdict once the attempt has ended."""
    deadline = time.time() + timeout
    while readiness(p)["state"] in ("preparing", "queued"):
        assert time.time() < deadline, readiness(p)
        time.sleep(0.1)
    return view(p)


def prepare(p):
    assert send(p, cmd="select")["ok"]
    return settle(p)


def store(tmp_path):
    return tmp_path / "cfg" / "prepared"


def stored(tmp_path):
    return sorted(d.name for d in store(tmp_path).iterdir() if d.is_dir() and not d.name.startswith(".job-"))


# --- scenarios: each returns the observed (state, reason, offers, flags) and the case id ---------


def s_decode(tmp_path, monkeypatch):  # RDY-27
    root = tmp_path / "songs"
    root.mkdir()
    (root / SONG).write_bytes(b"this is not audio")
    use_worker(monkeypatch, tmp_path, done())  # a worker that would succeed: decoding fails before it
    p, _ = boot(tmp_path, root)
    out = prepare(p)
    assert stored(tmp_path) == [] and jobs(tmp_path / "cfg") == []
    quit_clean(p)
    return out


def s_crash(tmp_path, monkeypatch):  # RDY-28
    use_worker(monkeypatch, tmp_path, PROGRESS + "exit 1\n")
    p, _ = boot(tmp_path, library(tmp_path))
    out = prepare(p)
    assert stored(tmp_path) == [] and jobs(tmp_path / "cfg") == []
    quit_clean(p)
    return out


def s_oom_kill(tmp_path, monkeypatch):  # RDY-30, the system ends the worker
    use_worker(monkeypatch, tmp_path, PROGRESS + "kill -9 $$\n")
    p, _ = boot(tmp_path, library(tmp_path))
    out = prepare(p)
    quit_clean(p)
    return out


def s_oom_real(tmp_path, monkeypatch):  # RDY-30, the installed worker ended by SIGKILL (the OOM killer's signal)
    script = tmp_path / "killed.sh"
    script.write_text(f"( sleep 0.5; kill -9 $$ ) &\nexec '{LAUNCHER}' \"$@\"\n")
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    p, _ = boot(tmp_path, library(tmp_path))
    out = prepare(p)
    assert stored(tmp_path) == [] and jobs(tmp_path / "cfg") == []
    quit_clean(p)
    return out


def s_fail_with(reason):  # RDY-31, RDY-32: a worker that reports a failure the product has no code for
    def run(tmp_path, monkeypatch):
        use_worker(monkeypatch, tmp_path, failed(reason))
        p, _ = boot(tmp_path, library(tmp_path))
        out = prepare(p)
        quit_clean(p)
        return out

    return run


def gated(tmp_path, monkeypatch, body):
    """A worker that waits while `hold` exists, then runs `body`; returns hold."""
    hold = tmp_path / "hold"
    hold.touch()
    script = tmp_path / "gate.sh"
    script.write_text(HEAD + f"while [ -e '{hold}' ]; do sleep 0.05; done\n" + body)
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    return hold


def s_cancel_preparing(tmp_path, monkeypatch):  # RDY-33: a late completion after the cancel
    marker = tmp_path / "ran"
    # the worker would publish a complete song a moment after the cancel (it is ended first)
    use_worker(monkeypatch, tmp_path, PROGRESS + "sleep 2\n" + f"touch '{marker}'\n" + done())
    p, _ = boot(tmp_path, library(tmp_path))
    assert send(p, cmd="select")["ok"]
    while (readiness(p)["preparation"] or {}).get("stage") != "separate":
        time.sleep(0.05)
    assert send(p, cmd="cancel")["ok"]
    out = view(p)
    time.sleep(3)  # longer than the worker would have needed
    assert view(p) == out and not marker.exists() and stored(tmp_path) == []
    assert queue_file(tmp_path) == []
    quit_clean(p)
    return out


def s_cancel_queued(tmp_path, monkeypatch):  # RDY-33: the second song waits behind a running worker
    use_worker(monkeypatch, tmp_path, PROGRESS + "sleep 60\n")
    root = tmp_path / "songs"
    root.mkdir()
    for n in ("Testers - One.wav", "Testers - Two.wav"):
        tune_wav(root / n)
    p, _ = boot(tmp_path, root)
    assert send(p, cmd="select")["ok"]
    assert send(p, cmd="navigate", dir="down")["ok"] and send(p, cmd="select")["ok"]
    assert readiness(p)["state"] == "queued"
    assert send(p, cmd="cancel")["ok"]
    out = view(p)
    assert [r[0] for r in queue_file(tmp_path)] == ["Testers - One.wav"]
    assert send(p, cmd="navigate", dir="up")["ok"] and send(p, cmd="cancel")["ok"]
    quit_clean(p)
    return out


def s_restart(which):  # RDY-34: killed during preparation, the worker then succeeds
    def run(tmp_path, monkeypatch):
        hold = gated(tmp_path, monkeypatch, done(flags="", reason="null"))
        root = library(tmp_path)
        p, _ = boot(tmp_path, root)
        assert send(p, cmd="select")["ok"]
        assert readiness(p)["state"] == "preparing"
        p.kill()
        p.wait(timeout=10)
        p, _ = boot(tmp_path, root)
        during = view(p)
        hold.unlink()
        out = settle(p)
        assert stored(tmp_path) and jobs(tmp_path / "cfg") == []
        quit_clean(p)
        return during if which == "during" else out

    return run


def s_cache_corrupt(damage):  # RDY-35: a stored result damaged between runs
    def run(tmp_path, monkeypatch):
        use_worker(monkeypatch, tmp_path, done(flags="", reason="null"))
        root = library(tmp_path)
        p, _ = boot(tmp_path, root)
        assert prepare(p)[0] == "playable"
        quit_clean(p)
        (entry,) = [d for d in store(tmp_path).iterdir() if d.is_dir()]
        damage(entry)
        p, _ = boot(tmp_path, root)
        out = view(p)
        quit_clean(p)
        return out

    return run


def s_published(body):  # RDY-36: what the worker publishes is not the whole song
    def run(tmp_path, monkeypatch):
        use_worker(monkeypatch, tmp_path, body)
        p, _ = boot(tmp_path, library(tmp_path))
        out = prepare(p)
        quit_clean(p)
        return out

    return run


def s_pipeline_change(tmp_path, monkeypatch):  # RDY-37: the pipeline version differs after a restart
    hold = gated(tmp_path, monkeypatch, done(flags="", reason="null"))
    root = library(tmp_path)
    p, _ = boot(tmp_path, root)
    assert send(p, cmd="select")["ok"]
    p.kill()
    p.wait(timeout=10)
    q = store(tmp_path) / "queue.json"
    data = json.loads(q.read_text())
    for s in data["songs"]:
        s["pipeline"] = "usn-prep/0-old"
    q.write_text(json.dumps(data))
    p, _ = boot(tmp_path, root)
    out = view(p)
    hold.unlink()
    settle(p)
    quit_clean(p)
    return out


def s_lyrics_free(tmp_path, monkeypatch):  # RDY-38
    use_worker(monkeypatch, tmp_path, done())
    p, _ = boot(tmp_path, library(tmp_path))
    out = prepare(p)
    quit_clean(p)
    return out


def truncate_json(entry):
    (entry / "prep.json").write_text('{"pipeline": "' + PIPELINE + '", "dur')


def drop_txt(entry):
    (entry / "song.txt").unlink()


def empty_txt(entry):
    (entry / "song.txt").write_text("")


NO_TXT = PROGRESS + 'mkdir -p "$out"\necho \'{"event":"done"}\'\n'
SHORT = done(flags="", reason="null", duration="0.5")
STEM = done(flags="", reason="null", extra="""printf 'garbage' > "$out/inst.flac"\n""").replace(
    '"reason":null}\' > "$out/prep.json"', '"reason":null,"stems":{"instrumental":"inst.flac"}}\' > "$out/prep.json"'
)
assert '"stems"' in STEM

# name -> (conformance case, event whose observation is expected, last occurrence?, injection)
SCENARIOS = {
    "RDY-27": ("rdy27-decode", "fail", False, s_decode),
    "RDY-28": ("rdy28-separation-crash", "fail", False, s_crash),
    "RDY-30": ("rdy30-worker-oom", "fail", False, s_oom_kill),
    "RDY-30-installed": ("rdy30-worker-oom", "fail", False, s_oom_real),
    "RDY-31": ("rdy31-missing-lyrics", "fail", False, s_fail_with("MISSING_LYRICS")),
    "RDY-32": ("rdy32-low-confidence", "fail", False, s_fail_with("LOW_CONFIDENCE")),
    "RDY-33": ("rdy22-cancel-preparing-late-completion", "cancel", False, s_cancel_preparing),
    "RDY-33-queued": ("rdy22-cancel-queued", "cancel", False, s_cancel_queued),
    "RDY-34-restart": ("rdy24-restart-preparing-repeated", "restart", False, s_restart("during")),
    "RDY-34": ("rdy24-restart-preparing-repeated", "complete", True, s_restart("end")),
    "RDY-35-json": ("rdy35-cache-corrupt-no-valid-stored", "fail", False, s_cache_corrupt(truncate_json)),
    "RDY-35-txt-missing": ("rdy35-cache-corrupt-no-valid-stored", "fail", False, s_cache_corrupt(drop_txt)),
    "RDY-35-txt-empty": ("rdy35-cache-corrupt-no-valid-stored", "fail", False, s_cache_corrupt(empty_txt)),
    "RDY-36-no-txt": ("rdy36-missing-data", "complete", False, s_published(NO_TXT)),
    "RDY-36-short": ("rdy36-truncated", "complete", False, s_published(SHORT)),
    "RDY-36-accompaniment": ("rdy36-undecodable-accompaniment", "complete", False, s_published(STEM)),
    "RDY-37": ("rdy37-pipeline-change-across-restart", "restart", False, s_pipeline_change),
    "RDY-38": ("rdy38-lyrics-free-reduced", "complete", False, s_lyrics_free),
}

BASE = ["CLASSIC", "RETRY"]
# Where the product's verdict differs from the specified one: name -> (the product's verdict, why).
# "DEFECT #n": an issue tracks it. "OPEN": the draft leaves the choice to DR-AD09 (RDY-41), no defect.
DIFFS = {
    "RDY-28": (("failed", "STAGE_CRASH", BASE, []), "OPEN: no same-song recovery exists, so no conditional offer applies (RDY-13, RDY-21)"),
    "RDY-30": (("failed", "WORKER_OOM", BASE, []), "OPEN: PRECOMPUTE is not a capability of the product (RDY-13)"),
    "RDY-30-installed": (("failed", "WORKER_OOM", BASE, []), "OPEN: PRECOMPUTE is not a capability of the product (RDY-13)"),
    "RDY-31": (("failed", "MISSING_LYRICS", BASE, []), "OPEN: no same-song recovery exists, so no conditional offer applies (RDY-13, RDY-21)"),
    "RDY-32": (("failed", "LOW_CONFIDENCE", BASE, []), "OPEN: no same-song recovery exists, so no conditional offer applies (RDY-13, RDY-21)"),
    "RDY-37": (("preparing", None, [], []), "OPEN: the queue keeps the request and runs it under the new version (RDY-41 precedence)"),
}  # fmt: skip


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario(name, tmp_path, monkeypatch):
    case, op, last, run = SCENARIOS[name]
    want, got = spec(case, op, last), run(tmp_path, monkeypatch)
    if name in DIFFS:  # pinned: a fix or a new regression changes the verdict and fails here
        assert got != want and got == DIFFS[name][0], (name, got, want)
    else:
        assert got == want, (name, got, want)


def test_report_lists_every_scenario_with_its_status():
    """docs/evidence/reports/kpi-07-product.md carries one row per scenario, with the same status."""
    rows = dict(re.findall(r"^\| (RDY-[\w-]+) \|.*\| (conforms|DEFECT #\d+|OPEN) \|$", REPORT.read_text(), re.MULTILINE))
    want = {n: ("conforms" if n not in DIFFS else DIFFS[n][1].split(":")[0]) for n in SCENARIOS}
    assert rows == want
