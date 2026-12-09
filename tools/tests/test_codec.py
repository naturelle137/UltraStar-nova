# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.codec reference parser: behaviour beyond the conformance cases."""

import json

from usn import codec, songmodel

HEAD = "#TITLE:T\n#ARTIST:A\n#AUDIO:a.wav\n#BPM:120\n#GAP:1000\n"


def p(text: str | bytes) -> codec.Result:
    return codec.parse(text if isinstance(text, bytes) else text.encode())


def notes(res: codec.Result, voice: int = 0) -> list[dict]:
    return [n for ln in res.model["voices"][voice]["lines"] for n in ln["notes"]]


def test_times_from_bpm_and_gap_and_pitch_offset():
    r = p(HEAD + ": 4 2 3 la\nE\n")
    assert r.status == "ok"
    n = notes(r)[0]  # 120 BPM -> 0.125 s per beat
    assert (n["start_s"], n["duration_s"], n["pitch"]) == (1.5, 0.25, 63)
    assert r.model["timing"]["beat_s"] == 0.125 and r.model["timing"]["gap_s"] == 1.0
    assert songmodel.verify_model(r.model) == []


def test_text_is_nfc_normalised():
    decomposed_title, decomposed_text = "Cafe\u0301", "u\u0308 "
    r = p("#VERSION:1.0.0\n" + HEAD.replace("T\n", decomposed_title + "\n", 1)
          + f": 0 1 0 {decomposed_text}\nE\n")  # fmt: skip
    assert r.model["metadata"]["title"] == "Caf\u00e9"
    assert notes(r)[0]["text"] == "\u00fc "
    assert songmodel.check_invariants(r.model) == []


def test_relative_mode_offsets_reset_per_voice():
    body = "P1\n: 0 2 0 a\n- 2 10\n: 0 2 0 b\nP2\n: 0 2 0 c\nE\n"
    r = p(HEAD + "#RELATIVE:YES\n" + body)
    assert [n["start_beat"] for n in notes(r, 0)] == [0, 10]
    assert [n["start_beat"] for n in notes(r, 1)] == [0]
    assert [v["id"] for v in r.model["voices"]] == ["P1", "P2"]


def test_relative_line_break_needs_two_numbers():
    r = p(HEAD + "#RELATIVE:YES\n: 0 2 0 a\n- 2\n: 0 2 0 b\nE\n")
    assert "RC-TXT-NOTE-MALFORMED" in [x.code for x in r.reasons] and r.status == "fatal"


def test_legacy_encoding_tag_and_default():
    body = HEAD + ": 0 1 0 \xe4\nE\n"
    assert notes(p(("#ENCODING:CP1250\n" + body).encode("cp1250")))[0]["text"] == "ä"
    r = p(body.encode("cp1252"))
    assert notes(r)[0]["text"] == "ä" and r.model["provenance"]["source"]["encoding"] == "cp1252"


def test_modern_version_forces_utf8():
    r = p(b"#VERSION:1.0.0\n" + HEAD.encode() + b": 0 1 0 \xe4\nE\n")
    assert [x.code for x in r.reasons] == ["RC-TXT-ENC-INVALID-UTF8"]


def test_cr_only_line_endings_and_trailing_text_after_end_ignored():
    r = p((HEAD + ": 0 1 0 a\nE\n#COMMENT:x\n").replace("\n", "\r"))
    assert r.status == "ok" and len(notes(r)) == 1


def test_overlap_fully_covering_same_start_drops_previous_note():
    r = p(HEAD + ": 0 4 0 a\n: 0 2 0 b\nE\n")
    assert [x.code for x in r.reasons] == ["RC-TXT-NOTE-OVERLAP"]
    assert [n["text"] for n in notes(r)] == ["b"]


def test_start_end_medley_values():
    extra = "#START:1,5\n#END:9000\n#PREVIEWSTART:2.5\n#MEDLEYSTARTBEAT:8\n#MEDLEYENDBEAT:16\n"
    t = p(HEAD + extra + ": 0 1 0 a\nE\n").model["timing"]
    assert (t["start_s"], t["end_s"], t["preview_start_s"]) == (1.5, 9.0, 2.5)
    assert t["medley"] == {"start_s": 2.0, "end_s": 3.0}


def test_stray_body_line_is_never_silent():
    r = p(HEAD + ": 0 1 0 a\n#COMMENT:x\nE\n")
    assert r.status == "fatal" and r.reasons[0].code == "RC-TXT-NOTE-MALFORMED"


def test_whitespace_only_is_empty():
    assert [x.code for x in p(b"\n \n").reasons] == ["RC-TXT-FILE-EMPTY"]


def test_cli_verdict_and_exit_codes(tmp_path, capsys):
    ok = tmp_path / "a.txt"
    ok.write_text(HEAD + ": 0 1 0 a\nE\n")
    assert codec.main(["parse", str(ok)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    bad = tmp_path / "b.txt"
    bad.write_text("")
    assert codec.main(["parse", str(bad)]) == 1
    assert json.loads(capsys.readouterr().out)["model"] is None
    assert codec.main(["parse", str(tmp_path / "missing.txt")]) == 2


def test_undeclared_encoding_prefers_strict_utf8():
    head = HEAD.replace("a.wav", "Käse-Übung.mp3").replace("T\n", "Müller\n", 1)
    r = p(head + ": 0 1 0 ä\nE\n")  # no #VERSION, no #ENCODING, valid UTF-8
    assert r.status == "ok" and r.model["provenance"]["source"]["encoding"] == "utf-8"
    assert r.model["metadata"]["title"] == "Müller"
    assert r.model["media"]["audio"] == "Käse-Übung.mp3"
    assert notes(r)[0]["text"] == "ä"


def test_undeclared_non_utf8_falls_back_to_cp1252_filename():
    r = p((HEAD.replace("a.wav", "Käse.mp3") + ": 0 1 0 ä\nE\n").encode("cp1252"))
    assert r.model["provenance"]["source"]["encoding"] == "cp1252"
    assert r.model["media"]["audio"] == "Käse.mp3" and notes(r)[0]["text"] == "ä"


def test_declared_encoding_wins_over_utf8_probe():
    # bytes valid as UTF-8 but declared CP1252: mojibake is the declared reading
    r = p("#ENCODING:CP1252\n" + HEAD + ": 0 1 0 ä\nE\n")
    assert notes(r)[0]["text"] == "Ã¤" and r.model["provenance"]["source"]["encoding"] == "cp1252"


def test_back_to_back_notes_stay_free_of_overlap_after_microsecond_rounding():
    """Start and duration rounded apart read as 1.000000005 us overlap at this tempo, and the
    product refused the song as model-invalid although the parse was `ok`."""
    head = "#TITLE:T\n#ARTIST:A\n#AUDIO:a.wav\n#BPM:174.974280293\n#GAP:4133.569101035\n"
    r = p(head + ": 325 4 0 la\n: 329 4 0 la\nE\n")
    assert r.status == "ok"
    assert songmodel.verify_model(r.model) == []


def test_application_header_of_a_written_song_folder_txt_is_ignored_by_the_reader():
    """PFS-45 (KPI-16): the written application header lines change nothing for the reader."""
    plain = (
        b"#VERSION:1.1.0\n#TITLE:Tune\n#ARTIST:Band\n#AUDIO:tune.wav\n"
        b"#BPM:300\n#GAP:0\n: 0 4 0 la\nE\n"
    )
    stamped = plain.replace(
        b"#VERSION:1.1.0\n",
        b"#VERSION:1.1.0\n#PROVIDEDBY:UltraStar nova\n#USNOVA-GENERATED:usn-prep/1\n",
    )
    a, b = codec.parse(plain), codec.parse(stamped)
    assert b.reasons == a.reasons == []
    assert b.model["metadata"]["provided_by"] == "UltraStar nova"
    assert b.model["voices"] == a.model["voices"] and b.model["media"]["audio"] == "tune.wav"
    assert codec.parse(codec.write(b.model)).model == b.model
