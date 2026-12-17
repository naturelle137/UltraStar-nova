# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import wave
from pathlib import Path

import numpy as np
import pytest

from usn import dsreci

R = dsreci.RATE


def voice(seconds=14.0, seed=1, f0=220.0):
    rng = np.random.default_rng(seed)
    t = np.arange(round(seconds * R)) / R
    f = f0 * (1 + 0.05 * np.sin(2 * np.pi * 0.7 * t + seed))
    ph = 2 * np.pi * np.cumsum(f) / R
    x = sum(np.sin(k * ph) / k for k in range(1, 8)) * (
        0.5 + 0.5 * np.sin(2 * np.pi * 0.3 * t) ** 2
    )
    return (0.3 * x / np.abs(x).max() + 0.002 * rng.standard_normal(t.size)).astype(np.float32)


def song(seconds=16.0):
    rng = np.random.default_rng(99)
    x = rng.standard_normal(round(seconds * R)).astype(np.float32)
    k = np.ones(4) / 4  # dull noise plus a pulse train: broadband like a mix
    x = np.convolve(x, k, mode="same") * 0.2
    x[:: R // 4] += 0.5
    return x


def make_work(tmp_path, with_audio=True):
    work, corpus_root = tmp_path / "work" / "ds-rec-i", tmp_path / "corpus"
    corpus_root.mkdir()
    rows = []
    for no in (1, 2):
        sid = f"{no:064x}"
        if with_audio:
            dsreci.write_wav(corpus_root / f"{no}.wav", song())
        rows.append(
            {
                "no": no,
                "id": sid,
                "audio": f"{no}.wav",
                "ho": no == 1,
                "register": "low",
                "language": "english",
                "duration_s": 16.0,
                "artist": "A",
                "title": "T",
            }
        )
    work.mkdir(parents=True)
    (work / "songs.json").write_text(json.dumps({"songs": rows}))
    return work, corpus_root, rows


def add_take(work, singer, row, kind, n, x, start=2.0):
    rel = f"takes/{singer}/{row['no']:02d}-{kind}{n}.wav"
    (work / rel).parent.mkdir(parents=True, exist_ok=True)
    dsreci.write_wav(work / rel, x)
    doc = dsreci.load_takes(work)
    doc["takes"].append(
        {
            "file": rel,
            "sha256": dsreci._sha256(work / rel),
            "singer": singer,
            "song_id": row["id"],
            "kind": kind,
            "take": n,
            "song_start_s": start,
        }
    )
    dsreci._write_json(work / "takes.json", doc)


def full_set(work, rows):
    dsreci.record_consent(work, "S1")
    for row in rows:
        for n in (1, 2):
            add_take(work, "S1", row, "normal", n, voice(seed=n + row["no"]))
    for n in range(4):
        add_take(work, "S1", rows[0], "poor", n + 1, voice(seed=7 + n, f0=180))


def codes(rep):
    return {p["code"] for p in rep["problems"]}


def test_valid_set_passes(tmp_path):
    work, root, rows = make_work(tmp_path)
    full_set(work, rows)
    rep = dsreci.validate(work, root)
    assert rep["ok"], rep
    assert (rep["takes"], rep["poor_takes"], rep["songs"], rep["songs_ho"]) == (8, 4, 2, 1)
    assert not rep["target_songs_met"]  # 2 < 20 songs: reported, not an error of a take


def test_wrong_format_rejected(tmp_path):
    work, root, rows = make_work(tmp_path)
    full_set(work, rows)
    bad = work / "takes/S1/01-normal1.wav"
    with wave.open(str(bad), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\0\0" * 1000)
    doc = dsreci.load_takes(work)
    doc["takes"][0]["sha256"] = dsreci._sha256(bad)
    dsreci._write_json(work / "takes.json", doc)
    assert "RC-REC-FORMAT" in codes(dsreci.validate(work, root))


def test_clipping_and_silence_rejected(tmp_path):
    work, root, rows = make_work(tmp_path)
    full_set(work, rows)
    add_take(work, "S1", rows[0], "normal", 3, np.clip(voice() * 8, -1, 1))
    add_take(work, "S1", rows[1], "normal", 3, np.zeros(R * 14, dtype=np.float32))
    assert {"RC-REC-CLIPPING", "RC-REC-SILENT"} <= codes(dsreci.validate(work, root))


def test_missing_or_wrong_consent_rejected(tmp_path):
    work, root, rows = make_work(tmp_path)
    full_set(work, rows)
    doc = dsreci.load_takes(work)
    doc["consent"].clear()
    dsreci._write_json(work / "takes.json", doc)
    assert "RC-REC-CONSENT" in codes(dsreci.validate(work, root))
    doc["consent"]["S1"] = {
        "given": True,
        "scope": "publication",
        "text_sha256": dsreci.CONSENT_SHA256,
    }
    dsreci._write_json(work / "takes.json", doc)
    assert "RC-REC-CONSENT" in codes(dsreci.validate(work, root))
    dsreci.record_consent(work, "S1", text="anderer Text")
    assert "RC-REC-CONSENT-TEXT" in codes(dsreci.validate(work, root))


def test_take_counts(tmp_path):
    work, root, rows = make_work(tmp_path)
    dsreci.record_consent(work, "S1")
    add_take(work, "S1", rows[0], "normal", 1, voice())
    for n in range(3):
        add_take(work, "S1", rows[0], "poor", n + 1, voice(seed=5 + n))
    assert {"RC-REC-TAKES", "RC-REC-POOR"} <= codes(dsreci.validate(work, root))


def test_changed_file_and_missing_file(tmp_path):
    work, root, rows = make_work(tmp_path)
    full_set(work, rows)
    dsreci.write_wav(work / "takes/S1/01-normal1.wav", voice(seed=40))
    (work / "takes/S1/02-normal2.wav").unlink()
    assert {"RC-REC-HASH", "RC-REC-FILE-MISSING"} <= codes(dsreci.validate(work, root))


def test_bleed_rejected_voice_alone_accepted(tmp_path):
    work, root, rows = make_work(tmp_path)
    full_set(work, rows)
    s = song()
    leak = voice(seed=3).copy()
    shift = round((2.0 + 0.12) * R)  # leaked song, 120 ms later than the nominal start
    n = min(leak.size - shift, s.size)
    leak[shift : shift + n] += 0.3 * s[:n]
    add_take(work, "S1", rows[0], "normal", 3, leak)
    rep = dsreci.validate(work, root)
    bleed = [p for p in rep["warnings"] if p["code"] == "RC-REC-BLEED"]
    assert [p["file"] for p in bleed] == ["takes/S1/01-normal3.wav"]
    assert rep["ok"]  # a suspicion only: kept and flagged, not a failure


def test_bleed_unchecked_without_song_audio_fails_closed(tmp_path):
    work, root, rows = make_work(tmp_path, with_audio=False)
    full_set(work, rows)
    assert "RC-REC-BLEED-UNCHECKED" in codes(dsreci.validate(work, root))
    assert "RC-REC-BLEED-UNCHECKED" in codes(dsreci.validate(work, None))


def test_count_in_precedes_song_in_stream(tmp_path, monkeypatch):
    c = dsreci.count_in()
    assert c.size == round(dsreci.COUNT_IN_S * R)
    for k in range(dsreci.COUNT_IN_BEATS):
        a = round(k * dsreci.BEAT_S * R)
        assert np.abs(c[a : a + 480]).max() > 0.3
        assert np.abs(c[a + 960 : a + 12000]).max() < 0.01  # clicks are short, not a tone
    monkeypatch.setattr(
        dsreci.refscreen, "_decode_ffmpeg", lambda p, r: (np.full(R, 0.5, np.float32), r)
    )
    out = dsreci.build_stream(tmp_path / "x.ogg", tmp_path / "stream.wav")
    x, reasons = dsreci.read_take(out)
    assert not reasons and x.size == c.size + R
    assert np.allclose(x[c.size :], 0.5, atol=1e-3)  # song time zero = COUNT_IN_S


def fake_capture(delay=0.31, x=None):
    def cap(stream, out):
        dsreci.write_wav(
            out, voice(seed=int(out.stat().st_size) if out.exists() else 5) if x is None else x
        )
        return delay

    return cap


def test_session_consent_resume_and_reject(tmp_path, monkeypatch):
    work, root, rows = make_work(tmp_path)
    monkeypatch.setattr(dsreci.refscreen, "_decode_ffmpeg", lambda p, r: (song()[: R * 3], r))
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return "ja" if "Einverstanden" in prompt else ("q" if len(asked) > 6 else "")

    out = dsreci.session(work, root, "S1", 1, None, ask=ask, cap=fake_capture())
    doc = dsreci.load_takes(work)
    assert doc["consent"]["S1"]["scope"] == dsreci.SCOPE
    assert out["recorded"] == len(doc["takes"]) >= 1
    t = doc["takes"][0]
    assert t["song_start_s"] == pytest.approx(dsreci.COUNT_IN_S + 0.31) and len(t["sha256"]) == 64
    # a second run continues where the first stopped and never overwrites
    before = {t["file"] for t in doc["takes"]}
    dsreci.session(work, root, "S1", 1, None, ask=lambda p: "q", cap=fake_capture())
    assert {t["file"] for t in dsreci.load_takes(work)["takes"]} == before
    # a clipped take is dropped and not registered
    ok, why = dsreci.record_one(
        work, root, "S1", rows[1], "normal", fake_capture(x=np.ones(R * 3, np.float32))
    )
    assert not ok and "RC-REC-CLIPPING" in why
    assert {t["file"] for t in dsreci.load_takes(work)["takes"]} == before
    assert len(list((work / "takes/S1").glob("*.wav"))) == len(before)
    # ... but kept for listening
    assert len(list((work / "takes/S1" / dsreci.REJECTED_DIR).glob("02-normal*.wav"))) == 1


def test_bleed_suspect_take_is_kept_and_flagged(tmp_path, monkeypatch):
    work, root, rows = make_work(tmp_path)
    monkeypatch.setattr(dsreci.refscreen, "_decode_ffmpeg", lambda p, r: (song()[: R * 3], r))
    monkeypatch.setattr(dsreci, "check_take", lambda *a: ["RC-REC-BLEED"])
    dsreci.record_consent(work, "S1")
    ok, why = dsreci.record_one(work, root, "S1", rows[0], "normal", fake_capture())
    t = dsreci.load_takes(work)["takes"]
    assert ok and why == ["RC-REC-BLEED"] and t[0]["bleed_suspect"] is True
    assert (work / t[0]["file"]).is_file()


def fake_game(start=0.42, clean=True, issues=(), x=None, abort=False):
    """The game stand-in: writes the take and its usn.record/1 sidecar (`--usn-record-wav`)."""
    seen = []

    def play(txt, audio, out, duration_s):
        seen.append((txt, audio, duration_s))
        if abort:
            return None
        dsreci.write_wav(out, voice(seed=3) if x is None else x)
        side = {
            "schema": "usn.record/1",
            "rate": R,
            "song_start_s": start,
            "clean": clean,
            "issues": list(issues),
        }
        Path(f"{out}.json").write_text(json.dumps(side))
        return side

    play.seen = seen
    return play


def test_gui_take_is_registered_like_a_terminal_take(tmp_path):
    work, root, rows = make_work(tmp_path)
    dsreci.record_consent(work, "S1")
    rows[0]["txt"] = "1.txt"
    play = fake_game()
    ok, why = dsreci.record_one_gui(work, root, "S1", rows[0], "poor", play)
    assert ok and why == []
    (t,) = dsreci.load_takes(work)["takes"]
    assert (t["file"], t["kind"], t["take"], t["rate"]) == ("takes/S1/01-poor1.wav", "poor", 1, R)
    assert t["song_start_s"] == 0.42 and t["source"] == "game" and len(t["sha256"]) == 64
    assert play.seen == [(root / "1.txt", root / "1.wav", 16.0)]  # .txt only to display
    assert not (work / "gui-tmp").exists()
    # the next take of the same kind is numbered on and nothing is overwritten
    ok, _ = dsreci.record_one_gui(work, root, "S1", rows[0], "poor", play)
    assert ok and [x["take"] for x in dsreci.load_takes(work)["takes"]] == [1, 2]


def test_gui_take_needs_consent_and_a_txt(tmp_path):
    work, root, rows = make_work(tmp_path)
    dsreci.record_consent(work, "S1")
    with pytest.raises(dsreci.DsreciError, match="consent"):
        dsreci.record_one_gui(work, root, "S9", rows[0], "normal", fake_game())
    with pytest.raises(dsreci.DsreciError, match="songs"):
        dsreci.record_one_gui(work, root, "S1", rows[0], "normal", fake_game())  # no txt
    assert dsreci.record_one_gui(
        work, root, "S1", rows[0], "normal", fake_game(), txt_of={rows[0]["id"]: "x.txt"}
    )[0]
    assert dsreci.load_takes(work)["takes"][0]["song_id"] == rows[0]["id"]


@pytest.mark.parametrize(
    ("kw", "code"),
    [
        ({"clean": False, "issues": ["paused"]}, "RC-REC-INTERRUPTED"),
        ({"clean": False, "issues": ["overrun", "stalled"]}, "RC-REC-INTERRUPTED"),
        ({"abort": True}, "RC-REC-ABORTED"),
        ({"x": np.ones(R * 3, np.float32)}, "RC-REC-CLIPPING"),
        ({"x": np.zeros(R * 3, np.float32)}, "RC-REC-SILENT"),
    ],
)
def test_gui_take_that_is_not_one_clean_take_is_dropped(tmp_path, kw, code):
    work, root, rows = make_work(tmp_path)
    dsreci.record_consent(work, "S1")
    rows[0]["txt"] = "1.txt"
    ok, why = dsreci.record_one_gui(work, root, "S1", rows[0], "normal", fake_game(**kw))
    assert not ok and code in why
    assert dsreci.load_takes(work)["takes"] == []
    assert not list((work / "takes/S1").glob("*.wav")) and not (work / "gui-tmp").exists()
    # a take the game wrote but the check rejected stays for listening
    kept = list((work / "takes/S1" / dsreci.REJECTED_DIR).glob("01-normal1-*.wav"))
    assert len(kept) == (1 if code in {"RC-REC-CLIPPING", "RC-REC-SILENT"} else 0)


def test_gui_take_with_the_song_in_the_microphone_is_kept_and_flagged(tmp_path):
    work, root, rows = make_work(tmp_path)
    dsreci.record_consent(work, "S1")
    rows[0]["txt"] = "1.txt"
    ok, why = dsreci.record_one_gui(
        work,
        root,
        "S1",
        rows[0],
        "normal",
        fake_game(start=1.0, x=np.concatenate([np.zeros(R), song()])),
    )
    (t,) = dsreci.load_takes(work)["takes"]
    assert ok and "RC-REC-BLEED" in why and t["bleed_suspect"] is True
    assert (work / t["file"]).is_file()


def test_session_gui_asks_per_take_and_resumes(tmp_path):
    work, root, rows = make_work(tmp_path)
    dsreci.record_consent(work, "S1")
    for r in rows:
        r["txt"] = f"{r['no']}.txt"
    (work / "songs.json").write_text(json.dumps({"songs": rows}))
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return "ja" if "Einverstanden" in prompt else ("q" if len(prompts) > 4 else "")

    play = fake_game()
    out = dsreci.session(work, root, "S1", 1, None, ask=ask, play=play)
    assert out["recorded"] == len(dsreci.load_takes(work)["takes"]) == 4
    assert "Spiel öffnen" in prompts[0] and len(play.seen) == 4
    assert {t["source"] for t in dsreci.load_takes(work)["takes"]} == {"game"}


def test_session_without_consent_records_nothing(tmp_path):
    work, root, rows = make_work(tmp_path)
    with pytest.raises(dsreci.DsreciError):
        dsreci.session(work, root, "S1", 4, None, ask=lambda p: "nein", cap=fake_capture())
    with pytest.raises(dsreci.DsreciError):
        dsreci.record_one(work, root, "S9", rows[0], "normal", fake_capture())
    assert dsreci.load_takes(work)["takes"] == []


def rec(i, **kw):
    r = {
        "id": f"{i:064x}",
        "txt": f"{i}.txt",
        "audio": f"{i}.ogg",
        "status": "ok",
        "voices": 1,
        "language": "english",
        "year": 1990,
        "genre": None,
        "bpm": 120.0,
        "rap_share": 0.0,
        "median_pitch": 60,
        "audio_duration_s": 200.0,
        "notes_end_s": 190.0,
        "audio_sha256": "a",
        "txt_sha256": "b",
        "reasons": [],
    }
    return r | kw


def test_pick_songs_mixes_and_states_ho():
    recs = []
    for i in range(1, 61):
        recs.append(
            rec(i, language="german" if i % 3 == 0 else "english", median_pitch=72 if i % 2 else 55)
        )
    recs += [
        rec(100, voices=2),
        rec(101, audio=None),
        rec(102, rap_share=0.5),
        rec(103, status="fatal"),
        rec(104, audio_duration_s=900.0),
    ]
    ho = {r["id"] for r in recs[:30]}
    got = dsreci.pick_songs(recs, ho, 20)
    assert len(got) == 20 and len({r["id"] for r in got}) == 20
    assert all(r["ho"] == (r["id"] in ho) for r in got) and all(r["ho"] for r in got)
    assert {r["language"] for r in got} == {"german", "english"}
    assert {dsreci.corpus.register_class(r) for r in got} == {"low", "high"}
    assert not {f"{n:064x}" for n in (100, 101, 102, 103, 104)} & {r["id"] for r in got}
    with pytest.raises(dsreci.DsreciError):
        dsreci.pick_songs(recs[:10], ho, 20)


def test_pick_songs_fills_with_dev_after_ho():
    recs = [rec(i) for i in range(1, 31)]
    got = dsreci.pick_songs(recs, {recs[0]["id"], recs[1]["id"]}, 20)
    assert [r["ho"] for r in got].count(True) == 2 and got[0]["ho"] and got[1]["ho"]


def test_pick_songs_keeps_only_the_singers_languages():
    langs = ("german", "english", "chinese (romanized)")
    recs = [rec(i, language=langs[i % 3], median_pitch=72 if i % 2 else 55) for i in range(1, 91)]
    got = dsreci.pick_songs(recs, set(), 20, {"german", "english"})
    assert len(got) == 20 and {r["language"] for r in got} == {"german", "english"}
    with pytest.raises(dsreci.DsreciError):
        dsreci.pick_songs(recs, set(), 20, {"italian"})


def test_pick_songs_rejects_a_manifest_without_note_statistics():
    old = [
        {k: v for k, v in rec(i).items() if k not in ("rap_share", "median_pitch")}
        for i in range(1, 30)
    ]
    with pytest.raises(dsreci.DsreciError, match="corpus-v2"):
        dsreci.pick_songs(old, set(), 20)


def test_songs_command_writes_only_to_work_dir(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    recs = []
    for i in range(1, 25):
        d = root / f"a{i}"
        d.mkdir()
        (d / "s.txt").write_text("#TITLE:T\n#ARTIST:A\n#BPM:120\n: 0 4 5 la\nE\n", encoding="utf-8")
        recs.append(rec(i, txt=f"a{i}/s.txt", audio=f"a{i}/s.ogg"))
    man = tmp_path / "m.jsonl"
    man.write_text(dsreci.corpus.manifest_lines(recs), encoding="utf-8")
    split = tmp_path / "split.json"
    split.write_text(json.dumps({"version": "v9", "ho_ids": [recs[0]["id"]]}))
    work = tmp_path / "work" / "ds-rec-i"
    out = dsreci.cmd_songs(man, root, split, 20, work)
    assert out["songs"] == 20 and out["ho"] == 1
    assert {p.name for p in work.iterdir()} == {"songs.json", "songs.txt"}
    rows = json.loads((work / "songs.json").read_text())["songs"]
    assert all(r["txt"].endswith("/s.txt") for r in rows)  # the game shows it (session --gui)
    assert "T" in (work / "songs.txt").read_text()
    assert "T" not in json.dumps(out)  # the CLI summary is lyric- and title-free


def test_german_page_carries_the_consent_text_and_facts():
    page = (dsreci.REPO_ROOT / "docs/gate/ds-rec-i/README.md").read_text(encoding="utf-8")
    assert dsreci.CONSENT_TEXT in page
    for needle in (
        "3 h",
        "40 Takes",
        "usn-dsreci session",
        "nur lokale Auswertung",
        "USN_WORK_DIR",
    ):
        assert needle in page


def test_lyrics_text_paragraphs_at_long_pauses():
    def line(start, *words):
        return {
            "notes": [
                {"start_s": start + i, "duration_s": 0.5, "text": w} for i, w in enumerate(words)
            ]
        }

    starts = [10, 13, 16, 19, 22, 25, 60, 63, 66, 69, 72, 75]
    lines = [line(s, "La ", "~", "la") for s in starts[:-1]] + [line(75, "End")]
    text = dsreci.lyrics_text({"voices": [{"lines": lines}]})
    paras = text.split("\n\n")
    assert (
        len(paras) == 2 and paras[0].startswith("[0:10]\nLa la") and paras[1].startswith("[1:00]")
    )
    assert paras[1].endswith("End")
    assert dsreci.lyrics_text({"voices": []}) == ""


def tonal(seconds=26.0, seed=0, jitter_s=0.0, notes_seed=5, gain=0.3):
    """Harmonic tones on a note sequence (a tonal song, or a singer following its pitches)."""
    rng = np.random.default_rng(notes_seed)
    pitches = 150 * 2 ** (rng.integers(0, 12, int(seconds / 0.4) + 1) / 12)
    jr = np.random.default_rng(seed)
    x = np.zeros(round(seconds * R), np.float32)
    for i, f in enumerate(pitches):
        a = round((i * 0.4 + (jr.uniform(-jitter_s, jitter_s) if jitter_s else 0)) * R)
        a, b = max(a, 0), min(a + round(0.4 * R), x.size)
        t = np.arange(b - a) / R
        ph = jr.uniform(0, 2 * np.pi) if jitter_s else 0.0
        env = np.sin(np.pi * np.arange(b - a) / max(b - a, 1))
        x[a:b] += gain * env * sum(np.sin(2 * np.pi * k * f * t + ph * k) / k for k in range(1, 6))
    return x


@pytest.mark.parametrize("notes", [5, 6])
@pytest.mark.parametrize("seed", range(5))
def test_in_tune_singer_of_tonal_song_is_not_bleed_but_leakage_is(notes, seed):
    s = tonal(seconds=60, notes_seed=notes)
    singer = tonal(seconds=60, notes_seed=notes, seed=seed, jitter_s=0.04)
    assert not dsreci.is_bleed(singer, s, 0.0)
    leak = singer.copy()
    shift = round(0.12 * R)  # one fixed device delay
    leak[shift:] += 0.3 * s[: s.size - shift]
    assert dsreci.is_bleed(leak, s, 0.0)


def test_rejudge_clears_false_bleed_flag_and_keeps_leakage(tmp_path):
    work, root, rows = make_work(tmp_path)
    full_set(work, rows)
    s = song()
    leak = voice(seed=3).copy()
    shift = round((2.0 + 0.12) * R)
    n = min(leak.size - shift, s.size)
    leak[shift : shift + n] += 0.3 * s[:n]
    add_take(work, "S1", rows[0], "normal", 3, leak)
    add_take(work, "S1", rows[0], "normal", 4, voice(seed=8))
    doc = dsreci.load_takes(work)
    for t in doc["takes"][-2:]:
        t["bleed_suspect"] = True
    dsreci._write_json(work / "takes.json", doc)
    rep = dsreci.rejudge(work, root)
    assert rep["still_suspect"] == ["takes/S1/01-normal3.wav"]
    assert rep["cleared"] == ["takes/S1/01-normal4.wav"]
    flags = {t["file"]: t.get("bleed_suspect") for t in dsreci.load_takes(work)["takes"]}
    assert flags["takes/S1/01-normal3.wav"] is True and not flags["takes/S1/01-normal4.wav"]
    assert dsreci.rejudge(work, None)["unchecked"] == ["takes/S1/01-normal3.wav"]
