# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from test_pipeline import LYRICS, SONG, _stereo
from usn import audio, autoplay, pipeline, prepverdict
from usn import readiness as rdy

THETA = 0.1
PLAIN = LYRICS.replace("-", "").encode()  # prepare() syllabifies again; words stay


class Kill(BaseException):
    """Simulated process kill."""


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    return tmp_path


@pytest.fixture(scope="module")
def wav(tmp_path_factory):
    p = tmp_path_factory.mktemp("song") / "fix.wav"
    _stereo(SONG, p)
    return p


def prep(env, name="s.json", theta=THETA, hook=None):
    return prepverdict.Prep(env / name, variant="centre", theta=theta, hook=hook)


def lyrics_for(wav):
    """Lyrics the pipeline fixture accepts: the syllabified plain text must keep line count."""
    return "\n".join(ln.replace("- ", "") for ln in LYRICS.strip().splitlines()).encode()


def test_good_song_reaches_playable_and_valid_record(env, wav):
    p = prep(env)
    p.submit("fix", wav, lyrics_for(wav), "de")
    assert p.drain() == ["fix"]
    s = p.summary("fix")
    assert s["state"] == rdy.PLAYABLE and s["reason"] is None, s
    assert s["facts"] == {"complete": True, "decodable": True, "lyrics_present": True}
    assert s["segments"] and p.queue.view("fix").playable
    rec = p.record("fix", tl_variant="V1", stratum="s")
    text = json.dumps(rec) + "\n"
    assert autoplay.parse(text)[0]["verdict"] == "playable"
    assert rec["artefacts_complete"] is True
    assert autoplay.compute(text)["variants"]["V1"]["all"]["total"]["k"] == 0  # oracle values null


def test_threshold_is_explicit_and_low_confidence_falls_back(env, wav):
    with pytest.raises(TypeError):
        prepverdict.Prep(env / "x.json", variant="centre")  # type: ignore[call-arg]
    p = prep(env, theta=1.0)
    p.submit("fix", wav, lyrics_for(wav), "de")
    p.drain()
    low = min(p.runner.facts["fix"]["segments"])
    assert low < 1.0  # fixture precondition: a real stage confidence below theta
    s = p.summary("fix")
    assert (s["state"], s["reason"]) == (rdy.FALLBACK, "LOW_CONFIDENCE")
    assert s["offers"] == ["CLASSIC", "RETRY", "CONTOUR", "EDIT_REIMPORT"]
    assert p.record("fix", tl_variant="V1", stratum="s")["verdict"] == "fallback"


def test_missing_lyrics_is_reduced_lyrics_free(env, wav):
    p = prep(env)
    p.submit("fix", wav, None, "de")
    p.drain()
    s = p.summary("fix")
    assert (s["state"], s["reason"], s["flags"]) == (rdy.REDUCED, "MISSING_LYRICS", ["lyrics-free"])
    assert s["offers"] == ["CLASSIC", "RETRY", "SUPPLY_LYRICS"]  # RDY-38
    assert {st.id for st in p.queue.orch.stages.chain if st.ran} == {
        "vocalcut",
        "contour",
        "beatgrid",
    }
    assert p.record("fix", tl_variant="V0", stratum="s")["verdict"] == "playable-reduced"


def test_undecodable_audio_fails_decode(env, tmp_path):
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not a wav")
    p = prep(env)
    p.submit("bad", bad, b"la la\n", "de")
    p.drain()
    s = p.summary("bad")
    assert (s["state"], s["reason"], s["offers"]) == (rdy.FAILED, "DECODE", ["CLASSIC", "RETRY"])
    rec = p.record("bad", tl_variant="V1", stratum="s")
    assert (rec["verdict"], rec["artefacts_complete"]) == ("failed", False)
    autoplay.parse(json.dumps(rec) + "\n")


def test_undecodable_accompaniment_is_incomplete(env, wav, monkeypatch):
    real = audio.read_wav

    def read(path):
        if path.name == "accompaniment.wav":
            raise ValueError("garbled")
        return real(path)

    monkeypatch.setattr(audio, "read_wav", read)
    p = prep(env)
    p.submit("fix", wav, lyrics_for(wav), "de")
    p.drain()
    s = p.summary("fix")
    assert (s["state"], s["reason"]) == (rdy.FAILED, "INCOMPLETE")
    assert s["facts"]["complete"] is False and s["facts"]["decodable"] is False


def test_truncated_stem_is_not_complete(env, wav, monkeypatch):
    real = audio.read_wav

    def read(path):
        chans, rate = real(path)
        return (
            ([c[: len(c) // 2] for c in chans], rate)
            if path.name == "accompaniment.wav"
            else (chans, rate)
        )

    monkeypatch.setattr(audio, "read_wav", read)
    p = prep(env)
    p.submit("fix", wav, lyrics_for(wav), "de")
    p.drain()
    assert p.summary("fix")["state"] == rdy.FAILED and p.summary("fix")["reason"] == "INCOMPLETE"


def test_stage_crash_is_fallback_offered(env, wav, monkeypatch):
    def boom(self, inputs):
        raise RuntimeError("crash")

    monkeypatch.setattr(pipeline.ContourStage, "run", boom)
    p = prep(env)
    p.submit("fix", wav, lyrics_for(wav), "de")
    p.drain()
    s = p.summary("fix")
    assert (s["state"], s["reason"]) == (rdy.FALLBACK, "STAGE_CRASH")
    assert s["offers"][:2] == ["CLASSIC", "RETRY"] and "SUPPLY_INSTRUMENTAL" in s["offers"]
    assert p.record("fix", tl_variant="V1", stratum="s")["verdict"] == "fallback"


def test_no_confidence_is_never_invented(env, wav):
    p = prep(env)
    p.submit("fix", wav, None, "de")
    p.drain()
    facts = p.runner.facts["fix"]
    assert facts["verdict"]["min_confidence"] == min(facts["segments"])
    verdict = prepverdict.verdict
    with pytest.raises(ValueError):  # threshold has no default and no invented value
        verdict.decide([0.9], complete=True, decodable=True, theta=None)
    with pytest.raises(ValueError):
        verdict.decide([None], complete=True, decodable=True, theta=0.5)
    assert verdict.decide([], complete=True, decodable=True, theta=0.5)["reason"] == "INCOMPLETE"


@pytest.mark.parametrize("kill_at", [1, 2, 3, 5, 8])
def test_kill_and_restart_reaches_playable_from_cache(env, wav, kill_at):
    count = [0]

    def hook(when):
        if when == "before":
            count[0] += 1
            if count[0] == kill_at:
                raise Kill

    p = prep(env, hook=hook)
    try:
        p.submit("fix", wav, lyrics_for(wav), "de")
        p.drain()
    except Kill:
        pass
    p2 = prep(env)  # new process: queue recovers from the store, inputs from the sidecar
    p2.submit("fix", wav, lyrics_for(wav), "de")  # client re-submits; idempotent
    p2.drain()
    assert p2.summary("fix")["state"] == rdy.PLAYABLE


def test_second_run_is_served_from_cache(env, wav):
    p = prep(env)
    p.submit("fix", wav, lyrics_for(wav), "de")
    p.drain()
    chain = p.queue.orch.stages.chain
    assert [st.id for st in chain if st.ran] == [st.id for st in chain]
    for st in chain:
        st.ran = False
    p.queue.invalidate("fix")
    assert p.queue.state("fix") == rdy.NOT_PREPARED
    p.submit("fix", wav, lyrics_for(wav), "de")
    p.drain()
    assert p.summary("fix")["state"] == rdy.PLAYABLE
    assert not any(st.ran for st in chain)  # every stage result came from the cache


def test_cli_writes_records_and_summary(env, wav, tmp_path, capsys):
    lyr = tmp_path / "lyr"
    lyr.mkdir()
    (lyr / "fix.txt").write_bytes(lyrics_for(wav))
    out = env / "work" / "out"
    args = [
        "--theta",
        str(THETA),
        "--variant",
        "centre",
        "--lang",
        "de",
        "--tl-variant",
        "V1",
        "--stratum",
        "s",
        "--out",
        str(out),
        "--lyrics-dir",
        str(lyr),
        str(wav),
    ]
    assert prepverdict.main(args) == 0
    recs = autoplay.parse((out / "records.jsonl").read_text())
    assert [r["verdict"] for r in recs] == ["playable"]
    summary = json.loads((out / "prepverdict.json").read_text())
    assert summary["fix"]["state"] == "playable"
    assert "ba" not in json.dumps(summary)  # no lyrics in the summary
    assert prepverdict.main([*args[:-5], "--out", str(tmp_path / "elsewhere"), str(wav)]) == 2
