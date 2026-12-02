# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_pipeline import LYRICS, SONG, _stereo
from usn import codec, eventlog, eventloop, fixtures

LYR = "\n".join(ln.replace("- ", "") for ln in LYRICS.strip().splitlines()).encode()
AUTO = {"variant": "centre", "theta": 0.1, "player": "Ann", "family": "perfect"}


@pytest.fixture
def work(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    (tmp_path / "work").mkdir()
    return tmp_path / "work"


@pytest.fixture(scope="module")
def wav(tmp_path_factory):
    p = tmp_path_factory.mktemp("song") / "fix.wav"
    _stereo(SONG, p)
    return p


def log_of(work, mode):
    text = (work / "eventloop" / mode / "events.jsonl").read_text()
    events, errors = eventlog.read(text)
    assert errors == []
    return text, events


def test_classic_log_reads_clean_and_tl_k2_is_the_simulated_chain(work):
    rep = eventloop.run_classic(work, rep=3)
    text, events = log_of(work, "classic")
    assert [e["kind"] for e in events] == ["log_start", "t_sel", "t_play", "line_shown"]
    assert [e["t_ms"] for e in events] == [0, 0, 400, 400]  # hand-computed from LOAD_MS
    model = codec.parse(fixtures.txt_fixtures(fixtures.DEFAULT_SEED)["version-modern"][0]).model
    first = round(model["voices"][0]["lines"][0]["notes"][0]["start_s"] * 1000)
    assert events[3]["first_note_ms"] == first > 0
    k2 = rep["tl_k2"]
    assert (k2["tl_k2_ms"], k2["tl_k2_raw_ms"], k2["rep"]) == (400, 400 + first, 3)
    assert rep["played"] and "readiness" in rep["not_emitted"]
    assert set(rep["not_emitted"]) <= eventlog.kinds()
    # no lyrics, titles or paths in the log
    notes = [n for ln in model["voices"][0]["lines"] for n in ln["notes"]]
    assert not any(n["text"].strip() in text for n in notes if len(n["text"].strip()) > 2)
    assert model["metadata"]["title"] not in text and str(work) not in text


def test_classic_failures_give_reason_codes_not_numbers(work):
    rep = eventloop.run_classic(work, song="nope")
    assert not rep["played"] and rep["code"] == "UNKNOWN_SONG"
    assert rep["tl_k2"]["tl_k2_ms"] is None
    assert rep["tl_k2"]["reason"] == eventlog.REASON_NO_T_PLAY


def test_classic_invalid_song_id_keeps_previous_log(work):
    eventloop.run_classic(work)
    path = work / "eventloop" / "classic" / "events.jsonl"
    before = path.read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        eventloop.run_classic(work, song="private/path")
    assert path.read_text(encoding="utf-8") == before
    assert not eventlog.read(before)[1]


def test_auto_playable_and_reduced(work, wav):
    rep = eventloop.run_auto(work, wav, LYR, "de", **AUTO)
    text, events = log_of(work, "auto")
    assert [e["kind"] for e in events] == [
        "log_start", "t_sel", "readiness", "t_play", "line_shown"]  # fmt: skip
    assert [e["t_ms"] for e in events] == [0, 0, 50, 450, 450]
    assert events[2]["state"] == "playable"
    assert rep["tl_k2"]["tl_k2_ms"] == 450 and rep["played"]
    assert "readiness" not in rep["not_emitted"]
    assert not any(f'"{w}"' in text for w in LYR.decode().split())
    assert str(wav.parent) not in text
    (work / "r").mkdir()  # the preparation queue is per work dir
    red = eventloop.run_auto(work / "r", wav, None, "de", **AUTO)
    _, events = log_of(work / "r", "auto")
    assert events[2]["state"] == "playable-reduced" and red["tl_k2"]["tl_k2_ms"] == 450


def test_refused_auto_song_has_missing_event_reason(work, wav):
    rep = eventloop.run_auto(work, wav, LYR, "de", **{**AUTO, "theta": 1.0})
    _, events = log_of(work, "auto")
    assert [e["kind"] for e in events] == ["log_start", "t_sel", "readiness"]
    assert events[2]["state"] == "fallback-offered"
    assert not rep["played"] and rep["reason"] == "LOW_CONFIDENCE"
    assert rep["tl_k2"]["tl_k2_ms"] is None
    assert rep["tl_k2"]["reason"] == eventlog.REASON_NO_T_PLAY


def test_clock_is_injected_and_never_the_wall_clock(work):
    clock = eventloop.SimClock(1000)
    eventloop.run_classic(work, clock=clock, load_ms=123)
    _, events = log_of(work, "classic")
    assert [e["t_ms"] for e in events] == [1000, 1000, 1123, 1123]
    assert clock.t_ms == 1123
    with pytest.raises(ValueError):
        clock.advance(-1)
    src = Path(eventloop.__file__).read_text()
    assert "import time" not in src and "datetime" not in src


def test_cli_logs_are_byte_identical(work, wav):
    outs = []
    for _ in range(2):
        p = subprocess.run([sys.executable, "-m", "usn.eventloop", "classic"],
                           capture_output=True, text=True, check=False)  # fmt: skip
        assert p.returncode == 0, p.stdout + p.stderr
        assert json.loads(p.stdout)["tl_k2"]["tl_k2_ms"] == 400
        outs.append((work / "eventloop" / "classic" / "events.jsonl").read_bytes())
    assert outs[0] == outs[1]
    args = ["auto", "--theta", "0.1", "--variant", "centre", "--lang", "de", "--player", "Ann",
            "--family", "perfect", str(wav)]  # fmt: skip
    p = subprocess.run([sys.executable, "-m", "usn.eventloop", *args],
                       capture_output=True, text=True, check=False)  # fmt: skip
    assert p.returncode == 0, p.stdout + p.stderr
    p = subprocess.run([sys.executable, "-m", "usn.eventloop", "classic"],
                       capture_output=True, text=True, check=False, env={"PATH": ""})  # fmt: skip
    assert p.returncode == 2
