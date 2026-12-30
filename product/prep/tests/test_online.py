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


def test_of_several_fitting_texts_the_one_we_hear_best_is_taken(tmp_path, monkeypatch):
    short = {"duration": 210, "plainLyrics": "one two three\nfour five other"}
    full = {"duration": 250, "plainLyrics": "one two three\nfour five six"}
    rec, sung = run(tmp_path, monkeypatch, lambda *_a: [short, full])
    online_stamp = rec["stages"]["lyrics"]["online"]
    assert sung == ["one", "two", "three", "four", "five", "six"]
    assert online_stamp["duration_s"] == 250 and online_stamp["of_candidates"] == 2
    assert 0.9 < online_stamp["score"] <= 1.0


def test_equal_texts_are_told_apart_by_duration():
    near = {"duration": 211, "plainLyrics": "one two three\nfour five six"}
    far = {**near, "duration": 260}
    match, stamp = online.find("A", "T", 210.0, WORDS, fetcher=lambda *_a: [far, near])
    assert match and stamp["duration_s"] == 211


def test_search_fails_after_a_synced_get_hit_keeps_that_hit_and_one_text_counts_once():
    urls = []

    def opener(req, timeout):
        urls.append(req.full_url)
        if "/search?" in req.full_url and len(urls) == 2:
            raise TimeoutError

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                hit = {"duration": 210, "syncedLyrics": SYNCED}
                body = hit if "/get?" in req.full_url else [hit, {**hit, "duration": 212}]
                return json.dumps(body).encode()

        return R()

    assert [r["duration"] for r in online.fetch("A", "T", 210.0, opener)] == [210]
    assert len(urls) == 2
    assert [r["duration"] for r in online.fetch("A", "T", 210.0, opener)] == [210]
    urls.clear()
    online.fetch("A", "T", 210.0, opener, every=False)
    assert len(urls) == 1  # the light lookup has its synced text already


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
        worker.usdb,
        "cached_charts",
        lambda _cache, artist, title, *_: (seen.append((artist, title)) or [], {}),
    )

    def fetch(artist, title, _duration):
        seen.append((artist, title))
        return []

    run(tmp_path, monkeypatch, fetch)
    assert seen == [("Fixture Artist", "Fixture Song"), ("Fixture Artist", "Fixture Song")]


SYNCED = "[00:01.00] first line\n[00:05.50] second line\n[00:09.00] third line\n"


def test_light_lookup_takes_the_closest_synced_candidate_and_gives_line_starts_in_ms():
    recs = [
        {"duration": 300, "syncedLyrics": SYNCED},
        {"duration": 211, "plainLyrics": "no stamps"},
        {"duration": 212, "syncedLyrics": SYNCED},
    ]
    lines, stamp = online.lookup_synced("A", "T", 210.0, fetcher=lambda *_: recs)
    assert [(x["start_ms"], x["text"]) for x in lines] == [
        (1000, "first line"),
        (5500, "second line"),
        (9000, "third line"),
    ]
    assert stamp["source"] == "online:lrclib"


def test_light_lookup_without_a_fitting_candidate_or_network_gives_no_lines():
    far = [{"duration": 300, "syncedLyrics": SYNCED}]
    assert online.lookup_synced("A", "T", 210.0, fetcher=lambda *_: far)[0] == []
    assert online.lookup_synced("A", "T", 210.0, fetcher=lambda *_: [])[1] == {
        "fallback": "not_found"
    }
    assert online.lookup_synced("", "T", 210.0, fetcher=no_network)[1] == {"fallback": "no_artist"}

    def down(*_):
        raise TimeoutError

    assert online.lookup_synced("A", "T", 210.0, fetcher=down) == (
        [],
        {"fallback": "unreachable", "detail": "TimeoutError"},
    )


def test_light_lookup_splits_its_budget_between_the_two_requests(monkeypatch):
    seen = []
    monkeypatch.setattr(online, "_get", lambda url, opener, timeout=0: seen.append(timeout) or [])
    online.lookup_synced("A", "T", 210.0, timeout=4.0)
    assert seen and set(seen) == {2.0}


def test_lyrics_lookup_command_prints_one_json_object(monkeypatch, capsys):
    from usn_prep import worker

    monkeypatch.setattr(online, "lookup_synced", lambda *a: ([{"start_ms": 1, "text": "x"}], {}))
    assert worker.main(["lyrics-lookup", "--artist", "A", "--title", "T", "--duration", "3"]) == 0
    assert json.loads(capsys.readouterr().out)["lines"] == [{"start_ms": 1, "text": "x"}]


def test_clean_identity_drops_version_suffixes_feat_and_typographic_quotes():
    assert online.clean_identity("Robbie Williams", "She’s The One (Album Version)") == (
        "Robbie Williams",
        "She's The One",
    )
    assert online.clean_identity("A feat. B", "Song (Live) [Remastered 2011]") == ("A", "Song")
    assert online.clean_identity("A", "(Everything I Do) I Do It For You") == (
        "A",
        "(Everything I Do) I Do It For You",
    )


def test_fetch_also_searches_when_the_exact_hit_has_no_synced_text():
    urls = []

    def opener(req, timeout):
        urls.append(req.full_url)

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                if "/get?" in req.full_url:
                    return json.dumps({"duration": 210, "plainLyrics": "plain only"}).encode()
                return json.dumps([{"duration": 210, "syncedLyrics": SYNCED}]).encode()

        return R()

    got = online.fetch("A", "T", 210.0, opener)
    assert len(urls) == 2 and any(r.get("syncedLyrics") for r in got)


def test_preparation_asks_lrclib_with_the_cleaned_identity():
    seen = []

    def fetch(artist, title, _duration):
        seen.append((artist, title))
        return [OTHER_MIX]

    online.find(
        "Fixture Artist feat. Guest", "Fixture\u2019s Song (Album Version)", 211, WORDS, fetch
    )
    assert seen == [("Fixture Artist", "Fixture's Song")]


def test_a_sung_span_the_text_lacks_repeats_the_matching_block():
    text = ["one two three four five six", "a b c d e f", "g h i j k l", "m n o p q r",
            "seven eight nine ten eleven twelve"]  # fmt: skip
    rec = {"plainLyrics": "\n".join(text), "duration": 60}
    heard = [(i * 0.5, i * 0.5 + 0.4, w, 0) for i, w in enumerate(" ".join(text).split())]
    chorus = [(20.0 + i * 0.5, 20.4 + i * 0.5, w, 1) for i, w in enumerate(text[-1].split())]
    ad_lib = [(40.0 + i * 0.5, 40.4 + i * 0.5, w, 2) for i, w in enumerate(["hey", "yeah", "what"])]
    notes = [{"onset_s": w[0], "offset_s": w[0] + 0.4} for w in heard + chorus + ad_lib]
    match, facts = online.align(rec, 60.0, heard + chorus + ad_lib, notes=notes)
    assert match.lines == [*text, text[-1]]  # the ad-lib matches no block: nothing is made up
    assert match.starts == sorted(match.starts) and match.starts[-1] == 20.0
    assert match.stamp["repeated_lines"] == 1
    # the same words off our sung notes (instrumental, live crowd) add nothing
    off, _ = online.align(rec, 60.0, heard + chorus, notes=notes[: len(heard)])
    assert off.lines == text
    # a recogniser that agrees with the text only half of the time is not trusted for spans
    noise = [(50.0 + i, 50.4 + i, f"zz{i}", 3) for i in range(30)]
    sure, _ = online.align(
        rec,
        60.0,
        heard + chorus + noise,
        notes=[*notes, *({"onset_s": w[0], "offset_s": w[1]} for w in noise)],
    )
    assert sure.lines == text
