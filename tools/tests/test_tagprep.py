# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from test_lyrictag import flac, frame, id3
from test_pipeline import LYRICS, SONG, _stereo
from usn import autoplay, tagprep
from usn import readiness as rdy

THETA = 0.1
PLAIN = "\n".join(ln.replace("- ", "") for ln in LYRICS.strip().splitlines()).encode()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    return tmp_path


@pytest.fixture(scope="module")
def wav_bytes(tmp_path_factory):
    p = tmp_path_factory.mktemp("song") / "fix.wav"
    _stereo(SONG, p)
    return p.read_bytes()


def uslt(text: bytes, version=3):
    return frame(b"USLT", b"\x03deu\x00" + text, version)


def put(env, wav_bytes, name, tag=b""):
    p = env / f"{name}.mp3"
    p.write_bytes(tag + wav_bytes)
    return p


def tp(env, name="s.json"):
    return tagprep.TagPrep(env / name, variant="centre", theta=THETA)


def run(t, stem, path, user=None):
    key = t.submit(stem, path, "de", user)
    t.drain()
    return key, t.summary(key)


def test_tag_to_playable_v1_record(env, wav_bytes):
    path = put(env, wav_bytes, "fix", id3(uslt(PLAIN)))
    before = path.read_bytes()
    t = tp(env)
    key, s = run(t, "fix", path)
    assert (s["state"], s["lyrics_source"], s["tl_variant"]) == (rdy.PLAYABLE, "tag", "V1")
    assert s["facts"]["lyrics_present"] and s["tag_reason"] is None
    rec = t.record(key, stratum="s")
    text = json.dumps(rec) + "\n"
    assert autoplay.parse(text)[0]["variant"] == "V1" and rec["song"] == "fix"
    assert rec["verdict"] == "playable" and rec["artefacts_complete"] is True
    blob = text + json.dumps(s)
    assert "ba ko" not in blob and str(env) not in blob  # no lyrics, no paths
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    ("tag", "reason"),
    [
        (id3(frame(b"TIT2", b"\x03x")), "no_tag"),
        (id3(uslt(b" \n ")), "empty_tag"),
        (id3(frame(b"USLT", b"\x03deu\x00abc")[:-2]), "truncated_frame"),
        (id3(uslt(b"\xff\xfe")), "undecodable_text"),
        (b"", "unsupported_container"),  # plain WAV
        (id3(uslt(b"[00:01.00]ba ko")), "no_tag"),  # synchronised: never selected
        (id3(uslt(b"[Chorus]")), "unpreparable_lyrics"),  # section marker only
    ],
)
def test_broken_or_missing_tag_falls_back_with_reason(env, wav_bytes, tag, reason):
    path = put(env, wav_bytes, "fix", tag)
    t = tp(env)
    key, s = run(t, "fix", path)
    assert s["tag_reason"] == reason, s
    assert (s["state"], s["reason"]) == (rdy.REDUCED, "MISSING_LYRICS")
    assert s["lyrics_source"] == "none" and s["tl_variant"] == "V1"
    assert t.record(key, stratum="s")["variant"] == "V1"


def test_flac_tag_without_decoder_fails_decode_not_crash(env):
    path = env / "x.flac"
    path.write_bytes(flac(b"LYRICS=ba ko lu mi"))
    t = tp(env)
    _, s = run(t, "x", path)
    assert (s["state"], s["reason"]) == (rdy.FAILED, "DECODE")
    assert s["lyrics_source"] == "tag"


def test_unreadable_file_fails_decode(env):
    t = tp(env)
    _, s = run(t, "gone", env / "missing.mp3")
    assert (s["state"], s["reason"]) == (rdy.FAILED, "DECODE")
    assert s["tag_reason"] == "unreadable_file"


def test_user_file_wins_and_v1_v2_stay_separate(env, wav_bytes):
    path = put(env, wav_bytes, "fix", id3(uslt(PLAIN)))
    t = tp(env)
    k1, s1 = run(t, "fix", path)
    k2, s2 = run(t, "fix", path, PLAIN)
    assert (k1, k2) == ("fix.V1", "fix.V2")
    assert (s2["lyrics_source"], s2["tl_variant"]) == ("user_file", "V2")
    recs = [t.record(k1, stratum="s"), t.record(k2, stratum="s")]
    parsed = autoplay.parse("".join(json.dumps(r) + "\n" for r in recs))
    assert [r["variant"] for r in parsed] == ["V1", "V2"] and {r["song"] for r in parsed} == {"fix"}
    # a broken user file does not fall through to the tag
    _, s3 = run(t, "fix", path, b" ")
    assert s3["lyrics_source"] == "none" and s3["tag_reason"] == "unpreparable_lyrics"


def test_tag_edit_without_sample_change_is_a_new_attempt(env, wav_bytes):
    path = put(env, wav_bytes, "fix", id3(uslt(PLAIN)))
    t = tp(env)
    key, s = run(t, "fix", path)
    assert s["state"] == rdy.PLAYABLE
    assert t.submit("fix", path, "de") == key  # unchanged: nothing restarts
    assert t.prep.queue.state(key) == rdy.PLAYABLE
    # edit tag to empty text, same audio samples; a restarted process (new TagPrep) sees it
    put(env, wav_bytes, "fix", id3(uslt(b" ")))
    t2 = tp(env)
    key2 = t2.submit("fix", path, "de")
    assert key2 == key and t2.prep.queue.state(key) != rdy.PLAYABLE  # old result not published
    t2.drain()
    s2 = t2.summary(key)
    assert (s2["state"], s2["reason"]) == (rdy.REDUCED, "MISSING_LYRICS")
    # new valid text: sidecar carries the new text before it runs
    edited = PLAIN.replace(b"so", b"su")
    put(env, wav_bytes, "fix", id3(uslt(edited)))
    t2.submit("fix", path, "de")
    assert t2.prep.queue.state(key) == rdy.QUEUED
    assert "su" in t2.prep.runner.sidecar(key)["lyrics"]


def test_cli_writes_valid_records(env, wav_bytes, capsys):
    a = put(env, wav_bytes, "a", id3(uslt(PLAIN)))
    b = put(env, wav_bytes, "b")
    out = env / "work" / "out"
    argv = ["--theta", str(THETA), "--variant", "centre", "--lang", "de", "--stratum", "s"]
    assert tagprep.main([*argv, "--out", str(out), str(a), str(b)]) == 0
    recs = autoplay.parse((out / "records.jsonl").read_text())
    assert [(r["song"], r["variant"]) for r in recs] == [("a", "V1"), ("b", "V1")]
    summary = json.loads((out / "tagprep.json").read_text())
    assert summary["a.V1"]["state"] == rdy.PLAYABLE and summary["b.V1"]["state"] == rdy.REDUCED
    assert tagprep.main([*argv, "--out", str(env / "elsewhere"), str(a)]) == 2
