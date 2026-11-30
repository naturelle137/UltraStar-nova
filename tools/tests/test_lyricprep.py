# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from test_pipeline import LYRICS, SONG, _stereo
from usn import codec, lyricprep, pipeline


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    return tmp_path


@pytest.fixture(scope="module")
def song_wav(tmp_path_factory):
    p = tmp_path_factory.mktemp("song") / "fix.wav"
    _stereo(SONG, p)
    return p


def test_normalise_bom_crlf_blank_sections():
    raw = b"\xef\xbb\xbf[Verse 1]\r\nHello  world\r\n\r\n   \r\n[Chorus]\rsecond line\n"
    assert lyricprep.normalise(raw) == ["Hello world", "second line"]
    assert lyricprep.normalise(b"keep [this] mark\n") == ["keep [this] mark"]


@pytest.mark.parametrize(("raw", "reason"), [
    (b"\xff\xfe\x00bad", "lyrics_undecodable"), (b"", "lyrics_empty"),
    (b"\xef\xbb\xbf\r\n[Intro]\r\n \n", "lyrics_empty"),
])  # fmt: skip
def test_reasons(raw, reason):
    with pytest.raises(lyricprep.LyricError) as e:
        lyricprep.prepare(raw, "en")
    assert e.value.reason == reason


def test_no_word_lost_or_changed():
    text = "Wunderbar, schöne Straße! well-known don't 3x\n"
    marked, fact = lyricprep.prepare(text.encode(), "de")
    got = " ".join("".join(pipeline.parse_lyrics(marked)[0]).split())
    assert got == " ".join(text.split())
    assert fact["lines"] == 1 and fact["syllables"] > 7 and fact["flags"] == []


def test_trailing_hyphen_word_is_rejected():
    with pytest.raises(lyricprep.LyricError) as e:
        lyricprep.prepare(b"ok word-\n", "en")
    assert e.value.reason == "text_changed"


def test_unsupported_language_unsplit():
    marked, fact = lyricprep.prepare(b"Bonjour le monde\n", "fr")
    assert marked == "Bonjour le monde\n"
    assert fact["flags"] == ["unsupported_language"] and fact["syllables"] == 3
    assert fact["input"] == "plain"


def test_end_to_end_plain_lyrics(env, song_wav):
    # Plain text of the fixture song; the rules split it exactly as the fixture's marks do.
    plain = b"\xef\xbb\xbf[Verse]\r\nbako lumi\r\n\r\nnera so\r\n"
    assert lyricprep.prepare(plain, "de")[0] == LYRICS.replace("lu mi", "lu- mi")
    out = env / "work" / "out"
    rep = lyricprep.run(song_wav, plain, "de", variant="centre", outdir=out)
    assert rep["status"] == "ok", rep
    assert rep["lyrics"] == {"input": "plain", "lang": "de", "lines": 2, "syllables": 7,
                             "flags": []}  # fmt: skip
    assert rep["reimport"]["ok"]  # KPI-16
    parsed = codec.parse((out / "song.txt").read_bytes())
    assert parsed.status == "ok", parsed.reasons
    words = "".join(n["text"] for v in parsed.model["voices"] for ln in v["lines"]
                    for n in ln["notes"]).split()  # fmt: skip
    assert words == ["bako", "lumi", "nera", "so"]


def test_cli_report_and_failure(env, song_wav, capsys):
    lyr = env / "work" / "in.txt"
    lyr.parent.mkdir(parents=True)
    lyr.write_bytes(b"\xff\xfe")
    out = env / "work" / "o"
    rc = lyricprep.main(["--lang", "en", "--variant", "centre", "--lyrics", str(lyr),
                         "--out", str(out), str(song_wav)])  # fmt: skip
    assert rc == 1
    rep = json.loads((out / "report.json").read_text())
    assert (rep["status"], rep["stage"], rep["reason"]) == (
        "failed",
        "lyrics",
        "lyrics_undecodable",
    )
