# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Two separate microphones are two singers (#903).

Both microphones are injected devices (`--usn-devices`) with synthetic voices; no real device is
opened. The six-minute timing of two device clocks is the Rust test
`two_devices_with_their_own_clocks_stay_in_time_over_six_minutes` (usn-core `capture.rs`), on the
same code path as the drifting injected device used here.
"""

import array
import json
import math
import time
import wave

import pytest

from usn import fixtures

from test_devices import finish, plug, state, wait
from test_headless import MIC_SONG, built, send, start  # noqa: F401  (built = fixture)

NAMES = {"builtin": "Built-in Microphone", "usb": "USB Karaoke Microphone"}
# the other singer's voice as a microphone across the room hears it: below the two-singer gate
CROSSTALK = 0.05
LONG_SONG = "#VERSION:1.0.0\n#TITLE:Long\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n" + "".join(
    f": {i * 16} 8 {i % 5} la\n" for i in range(12)
)


def write(path, channels, rate=48_000):
    """A WAV of the given channels (lists of -1..1 samples)."""
    n = max(len(c) for c in channels)
    data = array.array("h")
    for i in range(n):
        data.extend(round(max(-1.0, min(1.0, c[i] if i < len(c) else 0.0)) * 32767) for c in channels)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(len(channels))
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return str(path)


def tone(seconds, hz=330.0, rate=48_000, gain=0.3, start_s=0.0):
    return [0.0] * int(start_s * rate) + [gain * math.sin(math.tau * hz * i / rate) for i in range(int(seconds * rate))]


def voice(tmp_path, song=MIC_SONG):
    """The song sung perfectly, as samples."""
    (tmp_path / "song.txt").write_text(song)
    fixtures.write_audio_set(tmp_path)
    model = fixtures.load_model(tmp_path / "song.txt")
    made = fixtures.write_synth(tmp_path, "sung", model, "perfect", None, timbre="pure", vibrato_cents=0.0)
    with wave.open(made["wav"]) as w:
        data = array.array("h", w.readframes(w.getnframes()))
        return [x / 32767 for x in data[:: w.getnchannels()]], w.getframerate()


def device(ident, wav, **extra):
    return {"id": ident, "name": NAMES.get(ident, ident), "default": ident == "builtin", "wav": wav, **extra}


def two_players(tmp_path):
    (tmp_path / "cfg").mkdir(exist_ok=True)
    players = [{"name": n, "colour": c, "avatar": "comet"} for n, c in (("Anna", "turquoise"), ("Ben", "red"))]
    (tmp_path / "cfg" / "players.json").write_text(json.dumps({"version": 1, "mode": "players", "players": players}))


def launch(tmp_path, *extra):
    (tmp_path / "events.jsonl").unlink(missing_ok=True)
    return start(tmp_path, f"--usn-devices={tmp_path / 'devices.json'}", *extra)


def sing_to_the_end(p):
    """Start the loaded song; the highest level each singer's bar showed."""
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    bars = [0.0, 0.0]
    deadline = time.time() + 60
    while (st := state(p))["playing"]:
        for m in st["mics"]:
            bars[m["singer"]] = max(bars[m["singer"]], m["level"])
        assert time.time() < deadline, st
        time.sleep(0.05)
    return bars, st


@pytest.mark.parametrize("singing", [0, 1])
def test_each_voice_alone_moves_only_its_own_bar_and_scores_only_its_singer(tmp_path, singing):
    two_players(tmp_path)
    sung, rate = voice(tmp_path)
    heard = [sung, [x * CROSSTALK for x in sung]]
    if singing == 1:
        heard.reverse()
    wavs = [write(tmp_path / f"{i}.wav", [h], rate) for i, h in enumerate(heard)]
    plug(tmp_path, [device("builtin", wavs[0]), device("usb", wavs[1])])
    p, log = launch(tmp_path, f"--usn-song={tmp_path / 'song.txt'}")
    assert send(p, cmd="setting", key="microphone-2", value="usb") == {"ok": True}
    assert [(m["name"], m["device"]) for m in state(p)["mics"]] == [("Anna", NAMES["builtin"]), ("Ben", NAMES["usb"])]
    bars, st = sing_to_the_end(p)
    points = [st["score"]["points"], st["duet"]["score2"]["points"]]
    assert bars[singing] > 0.3 and bars[1 - singing] == 0.0, bars
    assert points[singing] > 3000 and points[1 - singing] == 0, points
    finish(p, log)


def test_a_list_that_names_no_default_never_puts_both_singers_on_one_microphone(tmp_path):
    two_players(tmp_path)
    sung, rate = voice(tmp_path)
    wav = write(tmp_path / "v.wav", [sung], rate)
    quiet = write(tmp_path / "q.wav", [[0.0] * len(sung)], rate)
    plug(tmp_path, [device("usb", wav), {**device("builtin", quiet), "default": False}])
    p, log = launch(tmp_path, f"--usn-song={tmp_path / 'song.txt'}")
    # only the second singer is chosen: the first one is fixed to the other device
    assert send(p, cmd="setting", key="microphone-2", value="usb") == {"ok": True}
    assert [m["device"] for m in state(p)["mics"]] == [NAMES["builtin"], NAMES["usb"]]
    bars, st = sing_to_the_end(p)
    points = [st["score"]["points"], st["duet"]["score2"]["points"]]
    assert bars[0] == 0.0 and points[0] == 0 and points[1] > 3000, (bars, points)
    finish(p, log)


def test_each_device_has_its_own_input_delay(tmp_path):
    two_players(tmp_path)
    wav = write(tmp_path / "quiet.wav", [[0.0] * 4800])
    plug(tmp_path, [device("builtin", wav), device("usb", wav)])
    cfg = tmp_path / "cfg"
    ref = lambda i: {"id": i, "name": NAMES[i]}  # noqa: E731
    (cfg / "settings.json").write_text(
        json.dumps({"version": 1, "device": "builtin", "calibration": {"device": "builtin", "offset_ms": 25.0}, "language": "de", "difficulty": "normal"})
    )
    (cfg / "audio-devices.json").write_text(
        json.dumps({"version": 1, "input": ref("builtin"), "output": None, "input2": ref("usb"), "delays": {"usb": 40.0}})
    )
    p, log = launch(tmp_path)
    assert state(p)["delays_ms"] == [25.0, 40.0]
    assert send(p, cmd="setting", key="microphone-2", value="none") == {"ok": True}
    assert state(p)["delays_ms"][0] == 25.0
    finish(p, log)


def test_unplugging_singer_one_who_was_never_chosen_pauses_and_names_them(tmp_path):
    two_players(tmp_path)
    (tmp_path / "song.txt").write_text(LONG_SONG)
    fixtures.write_audio_set(tmp_path)
    anna = device("builtin", write(tmp_path / "a.wav", [tone(30, 220.0)]))
    ben = device("usb", write(tmp_path / "b.wav", [tone(30, 440.0)]))
    plug(tmp_path, [anna, ben])
    p, log = launch(tmp_path, f"--usn-song={tmp_path / 'song.txt'}")
    assert send(p, cmd="setting", key="microphone-2", value="usb")["ok"]
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    wait(p, lambda s: s["mic"] and min(s["mic"]["frames"], s["mic"]["frames2"]) >= 100)
    plug(tmp_path, [{**ben, "default": True}])  # the system's default moves on to Ben's
    st = wait(p, lambda s: s["session"] == "PAUSED")
    assert [(m["name"], m["present"]) for m in st["mics"]] == [("Anna", False), ("Ben", True)]
    assert send(p, cmd="abort")["ok"]
    finish(p, log)


def test_an_unplugged_microphone_pauses_names_its_singer_and_continues_when_back(tmp_path):
    two_players(tmp_path)
    (tmp_path / "song.txt").write_text(LONG_SONG)
    fixtures.write_audio_set(tmp_path)
    anna = device("builtin", write(tmp_path / "a.wav", [tone(30, 220.0)]))
    # a second device with its own rate and clock
    ben = device("usb", write(tmp_path / "b.wav", [tone(30, 440.0, 44_100)], 44_100), ppm=100)
    plug(tmp_path, [anna, ben])
    pitch = tmp_path / "pitch.json"
    p, log = launch(tmp_path, f"--usn-song={tmp_path / 'song.txt'}", f"--usn-pitch-log={pitch}")
    assert send(p, cmd="setting", key="microphone-2", value="usb")["ok"]
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    wait(p, lambda s: s["mic"] and min(s["mic"]["frames"], s["mic"]["frames2"]) >= 100)
    plug(tmp_path, [anna])
    st = wait(p, lambda s: s["session"] == "PAUSED")
    assert [(m["name"], m["present"]) for m in st["mics"]] == [("Anna", True), ("Ben", False)]
    before = st["mic"]["frames2"]
    time.sleep(0.6)
    assert state(p)["session"] == "PAUSED", "it waits for the microphone"
    plug(tmp_path, [anna, ben])
    st = wait(p, lambda s: s["playing"] and all(m["present"] for m in s["mics"]))
    wait(p, lambda s: s["mic"]["frames2"] >= before + 100 and s["mic"]["frames"] >= before + 100)
    assert send(p, cmd="abort")["ok"]
    ready = finish(p, log)
    assert "audio.mic-lost" in ready and "audio.mic-back" in ready and "audio.input-replaced" not in ready
    frames = json.loads(pitch.read_text())["frames"]
    assert {round(b["t_s"] - a["t_s"], 6) for a, b in zip(frames, frames[1:])} == {0.01}
    assert {round(f["f0_hz"] / 10) * 10 for f in frames if f["voiced"]} == {220}, "Anna's microphone was not disturbed"


def settings_audio(p):
    for c in ["down", None, "down", "down", None]:  # menu: settings; topic audio; its column
        assert send(p, **({"cmd": "navigate", "dir": c} if c else {"cmd": "select"}))["ok"]


def test_sing_into_your_microphone_assigns_both_without_a_list(tmp_path):
    two_players(tmp_path)
    usb = device("usb", write(tmp_path / "u.wav", [tone(2.5)]))
    builtin = device("builtin", write(tmp_path / "b.wav", [tone(2.5, start_s=3.5)]))
    plug(tmp_path, [builtin, usb])
    p, log = launch(tmp_path)
    settings_audio(p)
    for c in ["down", "down", None]:  # the row "sing into your microphone"
        assert send(p, **({"cmd": "navigate", "dir": c} if c else {"cmd": "select"}))["ok"]
    assert state(p)["mic_assign"] == 0
    st = wait(p, lambda s: s["mic_assign"] == 1)
    assert [m["device"] for m in st["mics"]] == [NAMES["usb"]]
    st = wait(p, lambda s: s["mic_assign"] is None)
    assert [(m["name"], m["device"]) for m in st["mics"]] == [("Anna", NAMES["usb"]), ("Ben", NAMES["builtin"])]
    stored = json.loads((tmp_path / "cfg" / "audio-devices.json").read_text())
    assert (stored["input"]["id"], stored["input2"]["id"]) == ("usb", "builtin")
    finish(p, log)


def test_the_level_bars_of_the_settings_show_who_is_on_which_microphone(tmp_path):
    two_players(tmp_path)
    plug(tmp_path, [device("builtin", write(tmp_path / "a.wav", [tone(30)])), device("usb", write(tmp_path / "s.wav", [[0.0]]))])
    p, log = launch(tmp_path)
    assert send(p, cmd="setting", key="microphone-2", value="usb")["ok"]
    settings_audio(p)
    st = wait(p, lambda s: s["mics"][0]["level"] > 0.3)
    assert st["mics"][1]["level"] == 0.0 and st["mic"] is None, "bars, no song capture"
    assert send(p, cmd="abort")["ok"] and send(p, cmd="abort")["ok"]
    assert state(p)["screen"] == "menu"
    assert state(p)["mics"][0]["level"] == 0.0, "the microphones are closed outside the settings"
    finish(p, log)


def test_old_split_microphone_settings_work_unchanged_and_a_silent_channel_scores_nothing(tmp_path):
    two_players(tmp_path)
    sung, rate = voice(tmp_path)
    plug(tmp_path, [device("builtin", write(tmp_path / "stereo.wav", [sung, [0.0] * len(sung)], rate), channels=2)])
    cfg = tmp_path / "cfg"
    (cfg / "settings.json").write_text(json.dumps({"version": 1, "device": None, "calibration": None, "language": "de", "difficulty": "normal", "audio.mic_left": 1, "audio.mic_right": 2}))
    old = json.dumps({"version": 1, "input": {"id": "builtin", "name": NAMES["builtin"]}, "output": None})
    (cfg / "audio-devices.json").write_text(old)
    p, log = launch(tmp_path, f"--usn-song={tmp_path / 'song.txt'}")
    assert [(m["name"], m["channel"]) for m in state(p)["mics"]] == [("Anna", 1), ("Ben", 2)]
    bars, st = sing_to_the_end(p)
    assert st["score"]["points"] > 3000 and st["duet"]["score2"]["points"] == 0, st["score"]
    assert bars[1] == 0.0
    assert (cfg / "audio-devices.json").read_text() == old
    finish(p, log)
