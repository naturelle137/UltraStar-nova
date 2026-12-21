# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Online lyrics (#612): source order, alignment to our audio, rejection, offline mode.

No network: `online.fetch` is replaced by a stand-in; the recogniser by fixed words.
"""

import argparse
import json
import urllib.error

import pytest

from test_prep import melody, write_wav
from usn_prep import asr, online, worker

# what the stand-in recogniser hears: six words, two phrases (see test_prep.MELODY)
WORDS = [(0.5, 1.0, "one", 0), (1.1, 1.6, "two", 0), (1.7, 2.4, "three", 0),
         (3.4, 3.9, "four", 1), (4.0, 4.5, "five", 1), (4.6, 5.4, "six", 1)]  # fmt: skip
# a different mix: five seconds of intro more, nothing else changed
OTHER_MIX = {
    "duration": 211,
    "plainLyrics": "one two three\nfour five six",
    "syncedLyrics": "[00:05.50] one two three\n[00:08.40] four five six\n",
}


def run(tmp_path, monkeypatch, fetch, online_lyrics=True, lrc=None, words=WORDS):
    src = tmp_path / "Nobody - Test Tune.mp3"
    src.write_bytes(b"not audio")
    if lrc:
        src.with_suffix(".lrc").write_text(lrc, encoding="utf-8")
    write_wav(tmp_path / "in.wav", melody())
    if words is None:
        monkeypatch.setattr(asr, "installed", lambda _d: "model_missing")
    else:
        monkeypatch.setattr(asr, "installed", lambda _d: None)
        monkeypatch.setattr(asr, "transcribe", lambda *_a: ("en", words))
    monkeypatch.setattr(online, "fetch", fetch)
    rec = worker.run(argparse.Namespace(
        wav=tmp_path / "in.wav", source=src, out=tmp_path / "out", source_rate=None,
        model_dir=tmp_path / "models", threads=1, online_lyrics=online_lyrics))  # fmt: skip
    txt = (tmp_path / "out" / "song.txt").read_text()
    sung = "".join(ln.split(" ", 4)[4] for ln in txt.splitlines() if ln.startswith(":"))
    return rec, sung.replace("~", "").split()


def no_network(*_a):
    raise AssertionError("the network must not be used")


def test_off_by_default_no_request(tmp_path, monkeypatch):
    rec, sung = run(tmp_path, monkeypatch, no_network, online_lyrics=False)
    assert rec["stages"]["lyrics"]["source"] == "asr" and "online" not in rec["stages"]["lyrics"]
    assert sung == ["one", "two", "three", "four", "five", "six"]


def test_tag_and_lrc_come_before_online(tmp_path, monkeypatch):
    rec, sung = run(
        tmp_path, monkeypatch, no_network, lrc="[00:00.40]one two three\n[00:03.30]a b c\n"
    )
    assert rec["stages"]["lyrics"]["source"] == "lrc"
    assert sung == ["one", "two", "three", "a", "b", "c"]


def test_lrclib_text_from_another_mix_is_aligned_to_our_audio(tmp_path, monkeypatch):
    seen = {}

    def fetch(artist, title, duration):
        seen.update(artist=artist, title=title, duration=duration)
        return [OTHER_MIX]

    rec, sung = run(tmp_path, monkeypatch, fetch)
    assert seen["artist"] == "Nobody" and seen["title"] == "Test Tune"
    lyr = rec["stages"]["lyrics"]
    assert lyr["source"] == "online:lrclib" and rec["flags"] == []
    assert lyr["online"]["verified"] is True and lyr["online"]["aligned"].startswith("stamps")
    assert "offset -5.00 s" in lyr["online"]["aligned"]  # the 5 s intro of the other mix
    assert rec["stages"]["pair"]["text_kept"] is True
    assert sung == ["one", "two", "three", "four", "five", "six"]


def test_plain_text_is_timed_by_the_words_we_hear(tmp_path, monkeypatch):
    plain = {"duration": 215, "plainLyrics": "one two three\nfour five six"}
    rec, sung = run(tmp_path, monkeypatch, lambda *_a: [plain])
    assert rec["stages"]["lyrics"]["online"]["aligned"] == "anchors"
    assert sung == ["one", "two", "three", "four", "five", "six"]


def test_text_that_is_not_sung_is_rejected_and_the_words_are_used(tmp_path, monkeypatch):
    other = {
        "duration": 210,
        "syncedLyrics": "[00:01.00] red green blue\n[00:04.00] cat dog fish\n",
    }
    rec, sung = run(tmp_path, monkeypatch, lambda *_a: [other])
    lyr = rec["stages"]["lyrics"]
    assert lyr["source"] == "asr"
    assert lyr["online"]["reasons"] == ["text_differs"] and lyr["online"]["fallback"] == "rejected"
    assert sung == ["one", "two", "three", "four", "five", "six"]


def test_next_candidate_is_tried_after_a_rejection(tmp_path, monkeypatch):
    wrong = {"duration": 210, "plainLyrics": "red green blue\ncat dog fish"}
    rec, _ = run(tmp_path, monkeypatch, lambda *_a: [wrong, OTHER_MIX])
    assert rec["stages"]["lyrics"]["source"] == "online:lrclib"


@pytest.mark.parametrize("error", [urllib.error.URLError("offline"), TimeoutError(), ValueError()])
def test_offline_falls_back_to_recognised_words(tmp_path, monkeypatch, error):
    def fetch(*_a):
        raise error

    rec, sung = run(tmp_path, monkeypatch, fetch)
    assert rec["stages"]["lyrics"]["source"] == "asr"
    assert rec["stages"]["lyrics"]["online"]["fallback"] == "unreachable"
    assert sung == ["one", "two", "three", "four", "five", "six"]


def test_song_not_found_online_uses_recognised_words(tmp_path, monkeypatch):
    rec, _ = run(tmp_path, monkeypatch, lambda *_a: [])
    assert rec["stages"]["lyrics"]["source"] == "asr"
    assert rec["stages"]["lyrics"]["online"] == {"fallback": "not_found"}


def test_without_recogniser_only_a_fitting_duration_is_taken(tmp_path, monkeypatch):
    fits = {
        **OTHER_MIX,
        "duration": 6,
        "syncedLyrics": "[00:00.50] one two three\n[00:03.40] four five six",
    }
    rec, sung = run(tmp_path, monkeypatch, lambda *_a: [fits], words=None)
    lyr = rec["stages"]["lyrics"]
    assert lyr["source"] == "online:lrclib" and lyr["online"]["verified"] is False
    assert sung == ["one", "two", "three", "four", "five", "six"]
    (tmp_path / "out").rename(tmp_path / "out1")
    rec, _ = run(tmp_path, monkeypatch, lambda *_a: [OTHER_MIX], words=None)
    assert rec["stages"]["lyrics"]["online"]["reasons"] == ["duration"]
    assert rec["flags"] == ["lyrics-free"]


def test_tempo_difference_is_fitted():
    # the other release runs 4 % faster than ours; lines are 30 s apart
    words = [
        (10.0 + 31.2 * i, 10.4 + 31.2 * i, w, i)
        for i, w in enumerate(["alpha", "bravo", "charlie"])
    ]
    rec = {
        "duration": 100,
        "syncedLyrics": "[00:05.00] alpha\n[00:35.00] bravo\n[01:05.00] charlie",
    }
    match, _ = online.align(rec, 100.0, words)
    assert match
    assert match.starts == pytest.approx([10.0, 41.2, 72.4], abs=0.3)


def test_decoy_without_artist_makes_no_request(tmp_path, monkeypatch):
    found, stamp = online.find(None, "Test Tune", 6.0, WORDS, fetcher=no_network)
    assert found is None and stamp == {"fallback": "no_artist"}


def test_fetch_asks_get_then_search_and_prefers_the_closest_duration():
    urls = []

    def opener(req, timeout):
        urls.append(req.full_url)
        assert (
            req.get_header("User-agent").startswith("UltraStar-nova")
            and timeout == online.TIMEOUT_S
        )
        if "/get?" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 404, "nf", {}, None)

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return json.dumps(
                    [
                        {"duration": 300, "plainLyrics": "far"},
                        {"duration": 212, "plainLyrics": "near"},
                        {"duration": 211, "instrumental": True},
                        {"duration": 210, "plainLyrics": ""},
                    ]
                ).encode()

        return R()

    got = online.fetch("A B", "T&x", 210.0, opener)
    assert [r["plainLyrics"] for r in got] == ["near", "far"]
    assert "/get?artist_name=A+B&track_name=T%26x&duration=210" in urls[0]
    assert "/search?" in urls[1] and all(u.startswith("https://lrclib.net/api/") for u in urls)


def test_same_length_candidate_passes_with_a_lower_sung_share_a_different_length_does_not():
    """Live check (#612): ad-libs in the recognised words lower the sung share of the right text."""
    lines = [f"alpha{i} beta{i} gamma{i} delta{i}" for i in range(6)]
    words = [
        (float(i), float(i) + 0.4, w) for i, w in enumerate(w for t in lines for w in t.split())
    ]
    noise = [
        (30.0 + i, 30.4 + i, f"eh{i}") for i in range(int(len(words) * 1.3))
    ]  # sung share 0.44
    rec = {"plainLyrics": "\n".join(lines), "duration": 100}
    ok, facts = online.align(rec, 101.0, words + noise)
    assert ok and 0.4 <= facts["sung_share"] < online.MIN_SUNG_SHARE
    none, facts = online.align(rec, 130.0, words + noise)
    assert none is None and facts["rejected"] == "text_differs"


def test_worker_uses_passed_identity_for_both_online_sources(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setenv("USN_LOOKUP_ARTIST", "Fixture Artist")
    monkeypatch.setenv("USN_LOOKUP_TITLE", "Fixture Song")
    monkeypatch.setattr(worker.secrets, "load", lambda: (None, None))
    monkeypatch.setattr(
        worker.usdb, "find", lambda artist, title, *_: (seen.append((artist, title)) or None, {})
    )

    def fetch(artist, title, _duration):
        seen.append((artist, title))
        return []

    run(tmp_path, monkeypatch, fetch)
    assert seen == [("Fixture Artist", "Fixture Song"), ("Fixture Artist", "Fixture Song")]
