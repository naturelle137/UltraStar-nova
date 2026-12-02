# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from test_pipeline import LYRICS, SONG, _stereo
from usn import autoloop, highscores
from usn import readiness as rdy

THETA = 0.1


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    (tmp_path / "work").mkdir()
    return tmp_path / "work"


@pytest.fixture(scope="module")
def wav(tmp_path_factory):
    p = tmp_path_factory.mktemp("song") / "fix.wav"
    _stereo(SONG, p)
    return p


LYR = "\n".join(ln.replace("- ", "") for ln in LYRICS.strip().splitlines()).encode()


def loop(env, name="o", theta=THETA):
    (env / name).mkdir(exist_ok=True)
    return autoloop.Loop(env / name, variant="centre", theta=theta, player="Ann")


def store(lp):
    return highscores.HighscoreStore(lp.scores_path)


def test_perfect_take_is_scored_and_submitted(env, wav):
    lp = loop(env)
    lp.prepare(wav, LYR, "de")
    r = lp.play("fix", "perfect")
    assert r["state"] == rdy.PLAYABLE and r["played"] and r["contour"] is None
    assert r["rules"]["version"] == "0" and r["score"]["scorable"]
    assert r["score"]["total"] >= 9000
    assert r["submitted"] == {"ok": True, "code": "STORED", "rule_version": "0"}
    (e,) = store(lp).entries.values()
    assert (e.score, e.rule_version, e.player) == (r["score"]["total"], "0", "Ann")
    assert "text" not in json.dumps(r)  # lyric-free record


def test_repeat_is_duplicate_and_detuned_and_silent_rank_below(env, wav):
    lp = loop(env)
    lp.prepare(wav, LYR, "de")
    best = lp.play("fix", "perfect")["score"]["total"]
    assert lp.play("fix", "perfect")["submitted"]["code"] == "DUPLICATE"
    det = lp.play("fix", "detune", 100)
    sil = lp.play("fix", "silence")
    assert det["submitted"]["code"] == sil["submitted"]["code"] == "STORED"
    assert det["score"]["total"] < 1000 and sil["score"]["total"] == 0 < best
    assert len(store(lp).entries) == 3


def test_reduced_take_reports_contour_separately(env, wav):
    lp = loop(env)
    lp.prepare(wav, None, "de")
    r = lp.play("fix", "perfect")
    assert (r["state"], r["flags"]) == (rdy.REDUCED, ["lyrics-free"])
    assert r["played"] and r["score"]["scorable"] is False and r["score"]["total"] == 0
    assert r["contour"]["rules"]["id"] == "usn.contour-scoring-prototype/0"
    assert r["contour"]["agreement"] > 0.5
    assert r["submitted"] is None and not lp.scores_path.exists()
    bad = lp.play("fix", "detune", 100)
    assert bad["contour"]["agreement"] < r["contour"]["agreement"]


def test_unprepared_and_failed_song_are_refused(env, wav, tmp_path):
    lp = loop(env)
    r = lp.play("never-seen", "perfect")
    assert (r["played"], r["state"]) == (False, rdy.NOT_PREPARED)
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not a wav")
    lp.prepare(bad, b"la\n", "de")
    f = lp.play("bad", "perfect")
    assert (f["played"], f["state"], f["reason"]) == (False, rdy.FAILED, "DECODE")
    assert f["offers"] == ["CLASSIC", "RETRY"]
    lp.prepare(wav, LYR, "de")
    low = loop(env, "o2", theta=1.0)
    low.prepare(wav, LYR, "de")
    g = low.play("fix", "perfect")
    assert (g["played"], g["state"], g["reason"]) == (False, rdy.FALLBACK, "LOW_CONFIDENCE")
    assert "CONTOUR" in g["offers"]
    assert not lp.scores_path.exists() and not low.scores_path.exists()


def test_cli_record_is_deterministic(env, wav):
    outs = []
    for name in ("a", "b"):
        out = env / name
        args = ["--theta", "0.1", "--variant", "centre", "--lang", "de", "--player", "Ann",
                "--family", "perfect", "--out", str(out), str(wav)]  # fmt: skip
        p = subprocess.run(
            [sys.executable, "-m", "usn.autoloop", *args],
            capture_output=True,
            text=True,
            check=False,
        )
        assert p.returncode == 0, p.stdout + p.stderr
        outs.append((out / "autoloop.json").read_bytes())
    assert outs[0] == outs[1]
    cmd = [sys.executable, "-m", "usn.autoloop", *args[:-3], "/nonexistent/x", str(wav)]
    p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert p.returncode == 2
