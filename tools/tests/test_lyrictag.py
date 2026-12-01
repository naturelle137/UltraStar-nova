# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import random

import pytest

from usn import lyricprep, lyrictag


def syn(n):
    return bytes((n >> s) & 127 for s in (21, 14, 7, 0))


def frame(kind, payload, version=3, flags=0):
    size = len(payload).to_bytes(4, "big") if version == 3 else syn(len(payload))
    return kind + size + bytes([0, flags]) + payload


def id3(*frames, version=3, flags=0):
    data = b"".join(frames)
    return b"ID3" + bytes([version, 0, flags]) + syn(len(data)) + data


def flac(*comments):
    def field(b):
        return len(b).to_bytes(4, "little") + b

    data = field(b"vendor") + len(comments).to_bytes(4, "little") + b"".join(map(field, comments))
    return b"fLaC\x84" + len(data).to_bytes(3, "big") + data


def read(tmp_path, data):
    path = tmp_path / "audio"
    path.write_bytes(data)
    result = lyrictag.inspect(path)
    assert path.read_bytes() == data
    return result


@pytest.mark.parametrize("version", [3, 4])
@pytest.mark.parametrize(
    ("encoding", "codec", "sep"),
    [(0, "latin-1", b"\0"), (1, "utf-16", b"\0\0"), (2, "utf-16-be", b"\0\0"), (3, "utf-8", b"\0")],
)
def test_uslt_encodings(tmp_path, version, encoding, codec, sep):
    payload = (
        bytes([encoding]) + b"deu" + "description".encode(codec) + sep + "Hällo Welt".encode(codec)
    )
    lyrics, report = read(tmp_path, id3(frame(b"USLT", payload, version), version=version))
    assert lyricprep.normalise(lyrics) == ["Hällo Welt"]
    assert report["selected"] == {"kind": "USLT", "language": "deu"}
    assert "Hällo" not in json.dumps(report)


def test_unsync_and_multiple(tmp_path):
    payload = b"\0eng\0a\xff\x00\xe1"
    data = id3(
        frame(b"SYLT", b"x", 4),
        frame(b"USLT", payload, 4, 2),
        frame(b"USLT", b"\0deu\0second", 4),
        version=4,
    )
    lyrics, report = read(tmp_path, data)
    assert lyrics.decode() == "aÿá"
    assert [t["kind"] for t in report["tags"]] == ["SYLT", "USLT", "USLT"]
    assert report["selected"]["language"] == "eng"
    data = id3(b"USLT" + (8).to_bytes(4, "big") + b"\0\0" + b"\0eng\0a\xff\x00\xe1", flags=0x80)
    assert read(tmp_path, data)[0].decode() == "aÿá"


def test_flac_lrc_and_selection(tmp_path):
    lyrics, report = read(tmp_path, flac(b"lyrics=[00:12.34]timed", b"UNSYNCEDLYRICS=Hello world"))
    assert lyrics == b"Hello world"
    assert report["tags"][0]["synchronised"]
    assert report["selected"] == {"kind": "UNSYNCEDLYRICS", "language": None}


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"other", "unsupported_container"),
        (id3(), "no_tag"),
        (id3(frame(b"USLT", b"\0eng\0")), "empty_tag"),
        (id3(frame(b"USLT", b"\x03eng\0\xff")), "undecodable_text"),
        (b"ID3\x03\0\0" + syn(20) + b"short", "truncated_frame"),
        (b"ID3\x03\0\0" + syn(lyrictag.LIMIT + 1), "oversized_frame"),
    ],
)
def test_reasons(tmp_path, data, reason):
    lyrics, report = read(tmp_path, data)
    assert lyrics is None and report["reason"] == reason


def test_mutated_bytes(tmp_path):
    rng = random.Random(206)
    seeds = [id3(frame(b"USLT", b"\x03eng\0Hello")), flac(b"LYRICS=Hello")]
    for _ in range(500):
        data = bytearray(rng.choice(seeds))
        for _ in range(rng.randrange(1, 5)):
            data[rng.randrange(len(data))] = rng.randrange(256)
        read(tmp_path, data)


def test_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    source = tmp_path / "audio"
    source.write_bytes(flac(b"LYRICS=Hello world"))
    out = tmp_path / "work" / "out"
    assert lyrictag.main(["--out", str(out), str(source)]) == 0
    assert (out / "lyrics.txt").read_bytes() == b"Hello world"
    assert "Hello" not in (out / "report.json").read_text()
    assert lyrictag.main(["--out", str(out), str(source)]) == 2
    assert (out / "lyrics.txt").read_bytes() == b"Hello world"
