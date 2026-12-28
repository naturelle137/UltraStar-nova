# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-08 suite: every UI flow by controller alone, full-screen in a nested Gamescope session.

A virtual gamepad (uinput, Xbox 360 layout) is the only input. The control interface is used to
read the state (`{"cmd": "state"}`), never to act. Songs, microphone, devices and home folder are
generated; no corpus, media or real lyrics. Each flow runs in its own game process, so one failing
flow does not hide the others.

Local job (DR-TE16), not part of scripts/check.sh: needs gamescope, write access to /dev/uinput
and a built product (product/build.sh).

    uv run --project tools --locked python product/tests/kpi08.py [--out DIR] [--headless] [--only FLOW ...]

Default backend: nested in the running Wayland session; `--headless` opens no window.
Close Steam first: it takes over game controllers. Exit 0 only when every flow passes.
"""

import argparse
import fcntl
import json
import os
import queue
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_song  # noqa: E402
from test_calibration import delayed_beeps  # noqa: E402
from test_devices import mics, plug  # noqa: E402
from test_gameflow import make_library  # noqa: E402
from test_headless import PROJECT, godot  # noqa: E402

RES = (1920, 1080)
EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BUTTONS = {"a": 0x130, "b": 0x131, "x": 0x133, "y": 0x134, "lb": 0x136, "rb": 0x137,
           "select": 0x13A, "start": 0x13B, "guide": 0x13C, "l3": 0x13D, "r3": 0x13E}
# axis: (minimum, maximum) of an Xbox 360 pad as the xpad driver reports it
AXES = {0: (-32768, 32767), 1: (-32768, 32767), 2: (0, 255), 3: (-32768, 32767), 4: (-32768, 32767),
        5: (0, 255), 16: (-1, 1), 17: (-1, 1)}
DPAD = {"up": (17, -1), "down": (17, 1), "left": (16, -1), "right": (16, 1)}
TRIGGERS = {"lt": 2, "rt": 5}


class Pad:
    """A uinput gamepad. The USB id is the Xbox 360 pad's, so SDL maps it like a player's pad."""

    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, 0x40045564, EV_KEY)  # UI_SET_EVBIT
        for code in BUTTONS.values():
            fcntl.ioctl(self.fd, 0x40045565, code)  # UI_SET_KEYBIT
        fcntl.ioctl(self.fd, 0x40045564, EV_ABS)
        for axis, (low, high) in AXES.items():
            fcntl.ioctl(self.fd, 0x40045567, axis)  # UI_SET_ABSBIT
            fcntl.ioctl(self.fd, 0x401C5504, struct.pack("H2xiiiiii", axis, 0, low, high, 0, 0, 0))  # UI_ABS_SETUP
        setup = struct.pack("HHHH80sI", 3, 0x045E, 0x028E, 0x0110, b"USN KPI-08 pad", 0)
        fcntl.ioctl(self.fd, 0x405C5503, setup)  # UI_DEV_SETUP
        fcntl.ioctl(self.fd, 0x5501)  # UI_DEV_CREATE

    def _emit(self, kind, code, value):
        os.write(self.fd, struct.pack("@llHHi", 0, 0, kind, code, value))
        os.write(self.fd, struct.pack("@llHHi", 0, 0, EV_SYN, 0, 0))

    def press(self, name):
        if name in DPAD:
            axis, value = DPAD[name]
            kind, code, on = EV_ABS, axis, value
        elif name in TRIGGERS:
            kind, code, on = EV_ABS, TRIGGERS[name], 255
        else:
            kind, code, on = EV_KEY, BUTTONS[name], 1
        self._emit(kind, code, on)
        time.sleep(0.08)
        self._emit(kind, code, 0)
        time.sleep(0.22)

    def close(self):
        if self.fd is not None:
            fcntl.ioctl(self.fd, 0x5502)  # UI_DEV_DESTROY
            os.close(self.fd)
            self.fd = None


class Failure(Exception):
    pass


def check(condition, message):
    if not condition:
        raise Failure(message)


SETTINGS_TOPICS = [("general", ["locale", "difficulty", "song-wishes"]), ("songs", ["folder", "write-files", "online-lyrics", "online-genre", "usdb-account", "storage-budget", "free-space", "stems"]),
                   ("audio", ["microphone", "microphone-2", "mic-sing", "output", "calibration", "mic-sensitivity", "output-offset"]), ("playback", ["song-vocals", "voice-level", "voice-preset", "preview-volume"]),
                   ("display", ["render-scale", "glow", "video"])]  # as product/tests/test_settings.py TOPICS (#628)


class Game:
    """One game process in its own Gamescope, with its own pad, home and configuration."""

    def __init__(self, work, out, headless, *flags, config=None):
        self.work, self.out = work, out
        for sub in ("cfg", "probe", "home"):
            (work / sub).mkdir(parents=True, exist_ok=True)
        for name, value in (config or {}).items():
            (work / "cfg" / name).write_text(json.dumps(value))
        self.pad = Pad()
        time.sleep(0.5)  # udev gives the new device its access rights
        game = [godot(), "--path", str(PROJECT), "--script", str(HERE / "kpi08_probe.gd"), "--",
                "--usn-audio=null", "--usn-control", f"--usn-config-dir={work / 'cfg'}",
                f"--usn-event-log={work / 'events.jsonl'}", f"--usn-kpi08={work / 'probe'}", *flags]
        backend = ["--backend", "headless" if headless else "wayland"]
        size = [x for flag, v in (("-W", RES[0]), ("-H", RES[1]), ("-w", RES[0]), ("-h", RES[1])) for x in (flag, str(v))]
        self.log = (work / "gamescope.log").open("w")
        (work / "probe" / "window.json").unlink(missing_ok=True)
        self.proc = subprocess.Popen(["gamescope", *backend, *size, "--", *game], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=self.log, text=True, start_new_session=True,
                                     env={**os.environ, "HOME": str(work / "home")})
        self.replies = queue.Queue()
        self.output = []
        threading.Thread(target=self._read, daemon=True).start()
        try:
            self.wait(lambda s: True, "the game did not start", 60)
            self.wait_window()
        except BaseException:
            self.close()  # no game, no pad left behind
            raise

    def _read(self):
        for line in self.proc.stdout:
            self.output.append(line)
            if line.startswith('{"'):
                self.replies.put(line)

    def state(self, timeout=20):
        self.proc.stdin.write('{"cmd":"state"}\n')
        self.proc.stdin.flush()
        try:
            return json.loads(self.replies.get(timeout=timeout))["state"]
        except queue.Empty:
            raise Failure("the game does not answer") from None

    def wait(self, predicate, message, timeout=15):
        deadline = time.monotonic() + timeout
        while True:
            check(self.proc.poll() is None, f"{message}: the game ended")
            state = self.state(timeout)
            if predicate(state):
                return state
            if time.monotonic() > deadline:
                songs = state["songs"]
                raise Failure(f"{message} (screen {state['screen']}, focus {state['focus']}, session {state['session']},"
                              f" song row {songs['focus']}/{songs['total']})")
            time.sleep(0.1)

    def wait_window(self):
        path = self.work / "probe" / "window.json"
        deadline = time.monotonic() + 20
        while True:
            try:
                window = json.loads(path.read_text())
                # gamescope reports no fullscreen window state back: the covered output is the evidence
                if tuple(window["size"]) == RES == tuple(window["screen"]):
                    break
            except (OSError, ValueError):
                window = None
            check(time.monotonic() < deadline, f"not full-screen at {RES[0]}x{RES[1]}: {window}")
            time.sleep(0.2)
        check(any("Xbox" in p or "X360" in p or "KPI-08" in p for p in window["pads"]), f"pad not seen: {window}")

    def press(self, *names):
        for name in names:
            self.pad.press(name)

    def screen(self, screen, message=None, timeout=15):
        return self.wait(lambda s: s["screen"] == screen, message or f"screen {screen} not reached", timeout)

    def focus(self, item):
        """Move the focus of the current list to `item` with the directional pad."""
        for _ in range(16):
            if self.state()["focus"] == item:
                return
            self.press("down")
        raise Failure(f"focus never reaches {item}")

    def choose(self, item):
        self.focus(item)
        self.press("a")

    def leave_column(self):
        """Settings: B closes an open topic column and keeps the screen."""
        if (self.state().get("settings") or {}).get("column"):
            self.press("b")
            self.wait(lambda s: not s["settings"]["column"], "B does not close the topic column")

    def focus_row(self, item):
        """Settings: focus the row `item` (down to its topic, A opens the column, down to the row)."""
        topic = next(t for t, rows in SETTINGS_TOPICS if item in rows)
        self.leave_column()
        for step in ("down", "up"):  # the topic may lie above the current one
            for _ in range(8):
                if self.state()["focus"] == topic:
                    break
                self.press(step)
            else:
                continue
            break
        check(self.state()["focus"] == topic, f"focus never reaches the topic {topic}")
        self.press("a")
        self.wait(lambda s: s["settings"]["column"], f"A does not open the topic {topic}")
        self.focus(item)

    def choose_row(self, item):
        self.focus_row(item)
        self.press("a")

    def leave_settings(self):
        """Settings -> menu: close a column, then the Back topic."""
        self.leave_column()
        self.choose("back")
        self.screen("menu")

    def songs(self):
        """Menu -> player setup -> song list."""
        self.screen("menu")
        self.choose("songs")
        self.screen("players")
        self.press("a")
        return self.wait(lambda s: s["screen"] == "songs" and s["songs"]["status"] == "ready", "song list not ready", 60)

    def sing(self):
        self.press("a")
        return self.wait(lambda s: s["screen"] == "play" and s["playing"], "the song does not start", 30)

    def result(self):
        return self.wait(lambda s: s["screen"] == "result", "no result at the end of the song", 90)

    def shot(self, name):
        if self.out is None:
            return
        time.sleep(0.8)  # the focus animation settles
        (self.work / "probe" / "shot.req").write_text(name)
        png = self.work / "probe" / f"{name}.png"
        deadline = time.monotonic() + 10
        while not png.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        time.sleep(0.3)
        if png.exists():
            shutil.copy(png, self.out / f"{name}.png")

    def close(self):
        self.pad.close()
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=10)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait()
        self.log.close()
        errors = [x for x in (self.work / "gamescope.log").read_text(errors="replace").splitlines() if "SCRIPT ERROR" in x]
        if errors:
            raise Failure(errors[0])


# -- fixtures --------------------------------------------------------------------------------

class Library:
    """Three short songs with two genres, a duet, and copies enough for two pages."""

    def __init__(self, root):
        self.base = root
        self._free = None
        self.root, self.mic = make_library(root)
        for letter, genre in zip("ABC", ("Pop", "Pop", "Rock")):
            txt = self.root / letter / "song.txt"
            txt.write_text(f"#GENRE:{genre}\n" + txt.read_text())
        for i in range(10):
            copy = shutil.copytree(self.root / "C", self.root / f"D{i}")
            txt = copy / "song.txt"
            txt.write_text(txt.read_text().replace("Mic Song C", f"Mic Song D{i:02}"))
        self.duet = root / "duet-library"
        song = self.duet / "duet"
        song.mkdir(parents=True)
        shutil.copy(root / "sync-song.wav", song / "sync-song.wav")
        (song / "song.txt").write_text("#VERSION:1.0.0\n#TITLE:Duet\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
                                       "P1\n: 0 4 0 ba\nP2\n: 8 8 7 du\nE\n")


    def free(self):
        """(song folder with the dropped free song, source file) of the free-song flow; fetched once."""
        if self._free is None:
            try:
                source = free_song.fetch_song(self.base / "work")
            except free_song.Unavailable as e:
                raise Failure(str(e)) from e
            folder = self.base / "free-song"
            free_song.drop_song(folder, source)
            self._free = (folder, source)
        return self._free


def settings(folder):
    return {"song-folder.json": {"version": 1, "folder": str(folder)}}


# -- flows -----------------------------------------------------------------------------------

def flow_start(game, lib):
    g = game()
    g.screen("start")
    g.shot("start")
    g.press("a")
    g.screen("menu")


def flow_setup(game, lib):
    g = game("--usn-skip-start", folder=lib.root)
    g.screen("menu")
    g.choose("songs")
    g.screen("players")
    row = lambda r, i=0: g.wait(lambda s: (s["players"]["row"], s["players"]["index"]) == (r, i), f"setup row {r} {i} not reached")
    g.press("down")  # continue -> mode
    row("mode")
    g.press("right")
    g.wait(lambda s: s["players"]["mode"] == "open-mic", "mode does not change")
    g.press("left", "down")
    row("count")
    g.press("right")
    g.wait(lambda s: len(s["players"]["players"]) == 2, "player count does not change")
    g.press("down", "a")
    g.wait(lambda s: s["players"]["wheel"] is not None, "the name wheel does not open")
    g.press("a")
    g.wait(lambda s: s["players"]["wheel"] and s["players"]["wheel"]["name"], "the wheel types nothing")
    g.shot("players-name")
    g.press("b")
    g.wait(lambda s: s["players"]["wheel"] is None, "cancel does not close the wheel")
    g.press("down", "down", "a")
    g.screen("songs")
    g.press("lt")
    g.screen("players", "left trigger does not return to the setup")
    g.press("a")
    g.screen("songs")
    turn = g.state()["players"]["turn"]
    g.press("l3")
    g.wait(lambda s: s["players"]["turn"] != turn, "L3 does not pass the turn")
    g.press("b")
    g.screen("menu")


def flow_library(game, lib):
    """First run without a song folder: choose one, then browse the list."""
    g = game("--usn-skip-start")
    music = g.work / "home" / "Music"
    shutil.copytree(lib.root, music / "Karaoke", dirs_exist_ok=True)
    g.screen("menu")
    g.choose("settings")
    g.screen("settings")
    g.choose_row("folder")
    g.shot("folder-picker")
    # home: [use this folder, up, Music]; Music: [use, up, Karaoke]
    g.press("down", "down", "a", "down", "down", "a")
    g.shot("folder-picker-songs")
    g.press("a")  # use this folder
    g.wait(lambda s: s["folder"] == str(music / "Karaoke"), "the controller cannot choose the song folder")
    g.leave_settings()
    st = g.songs()
    total = st["songs"]["total"]
    check(total == 13, f"{total} songs listed, 13 expected")
    g.press("right")
    g.wait(lambda s: s["songs"]["focus"] == 1, "right does not move in the list")
    g.press("down")
    g.wait(lambda s: s["songs"]["focus"] == 2, "down does not move in the list")
    g.press("up", "left")
    g.wait(lambda s: s["songs"]["focus"] == 0, "left and up do not move back")
    g.press("rb")
    g.wait(lambda s: s["songs"]["focus"] > 1, "RB does not page down")
    g.press("lb")
    g.wait(lambda s: s["songs"]["focus"] == 0, "LB does not page up")
    sort = g.state()["songs"]["sort"]
    g.press("y")
    g.wait(lambda s: s["songs"]["sort"] != sort, "Y does not change the sort order")
    g.press("select")
    g.wait(lambda s: s["songs"]["status"] == "ready" and s["songs"]["total"] == 13, "Select (rescan) breaks the list")
    g.shot("songs")
    g.press("b")
    g.screen("menu")


def flow_search(game, lib):
    g = game("--usn-skip-start", folder=lib.root)
    g.songs()
    g.press("x")
    g.wait(lambda s: s["songs"]["keyboard"] is not None, "X does not open the keyboard")
    g.press("right", "down", "a")
    g.wait(lambda s: len(s["songs"]["query"]) == 1, "the keyboard types nothing")
    g.shot("search")
    g.press("b")
    g.wait(lambda s: s["songs"]["keyboard"] is None, "cancel does not close the keyboard")
    for _ in range(3):
        if g.state()["songs"]["query"] == "":
            break
        g.press("b")
    g.wait(lambda s: s["screen"] == "songs" and s["songs"]["query"] == "" and s["songs"]["total"] == 13, "the search cannot be cleared")
    g.press("b")
    g.screen("menu")


def flow_filter(game, lib):
    g = game("--usn-skip-start", folder=lib.root)
    g.songs()
    g.press("r3", "a", "a")  # open, into the first facet, take its first value
    st = g.wait(lambda s: s["songs"]["filter"] is not None, "R3 and A set no filter")
    check(0 < st["songs"]["total"] < 13, f"filter lists {st['songs']['total']} of 13")
    g.shot("filter")
    g.press("a")
    g.wait(lambda s: s["songs"]["filter"] is None and s["songs"]["total"] == 13, "the filter cannot be removed")
    g.press("b", "b", "b")  # back to the facets, close the filter choice, leave the list
    g.screen("menu")


def stored_lists(g):
    """The collections as the game stored them: name -> its members."""
    data = json.loads((g.work / "cfg" / "collections.json").read_text())
    return {l["name"]: l["items"] for l in data["lists"].values()}


def flow_collections(game, lib):
    g = game("--usn-skip-start", folder=lib.root)
    g.songs()
    # new collection "A" from the name wheel (A takes the first character, left of it is "done")
    g.press("rt", "a", "a", "left", "a")
    g.wait(lambda s: s["collections"]["lists"] == 1, "the Guide button, A and the wheel make no collection")
    g.shot("collections-actions")
    g.press("down", "a", "b", "b")  # add the focused song, leave the panel
    for _ in range(2):  # two more songs
        g.press("down", "rt", "a", "down", "a", "b", "b")
    check(sorted(stored_lists(g)) == ["A"] and len(stored_lists(g)["A"]) == 3, f"three songs expected: {stored_lists(g)}")
    # rename to "AA": third action, the wheel starts on the old name
    g.press("rt", "a", "down", "down", "down", "a", "a", "left", "a")
    check(sorted(stored_lists(g)) == ["AA"], f"rename failed: {stored_lists(g)}")
    members = stored_lists(g)["AA"]
    g.close()  # the state after a restart matches
    g = game("--usn-skip-start", folder=lib.root)
    g.songs()
    check(stored_lists(g) == {"AA": members}, "the collection differs after the restart")
    g.wait(lambda s: s["collections"]["lists"] == 1, "no collection after the restart")
    # show only it
    g.press("rt", "a", "a")
    st = g.wait(lambda s: s["songs"]["collection"] is not None and s["songs"]["total"] == 3, "the collection is not shown")
    check(st["songs"]["collection"]["name"] == "AA", "wrong collection shown")
    g.shot("collection-shown")
    # take one song out through the members, show again
    g.press("rt", "a", "down", "down", "a", "a", "b", "up", "up", "a")
    g.wait(lambda s: s["songs"]["collection"] is not None and s["songs"]["total"] == 2, "a member is not removed")
    check(len(stored_lists(g)["AA"]) == 2, "the stored collection keeps the removed song")
    # delete it: the cursor starts on "keep it"
    g.press("rt", "a", "down", "down", "down", "down", "a", "up", "a")
    g.wait(lambda s: s["collections"]["lists"] == 0 and s["songs"]["collection"] is None and s["songs"]["total"] == 13,
           "the collection cannot be deleted")
    check(stored_lists(g) == {}, "the stored collection stays after delete")
    g.press("b", "b")  # close the panel, leave the list
    g.screen("menu")


def flow_evening(game, lib):
    """The singing evening (WP-M5-03): two songs added, the second moved to the front, sung one after the
    other: the result offers the next song, confirm sings it, the end of the list returns to the song list."""
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", folder=lib.root)
    g.songs()
    g.press("guide", "down", "a", "a", "b", "b")  # the panel, the evening, add the focused song, leave the panel
    g.press("down", "guide", "down", "a", "a", "b", "b")  # the next song
    evening = [l for l in json.loads((g.work / "cfg" / "collections.json").read_text())["lists"].values() if l["kind"] == "evening"]
    check(len(evening) == 1 and len(evening[0]["items"]) == 2, f"two songs expected in the evening: {evening}")
    first_in_list = evening[0]["items"]
    # entry 2: move up (the entries follow the three actions), back out, then sing the evening
    g.press("guide", "down", "a", "down", "down", "down", "down", "a", "a", "b")
    g.shot("evening-reordered")
    moved = [l for l in json.loads((g.work / "cfg" / "collections.json").read_text())["lists"].values() if l["kind"] == "evening"][0]["items"]
    check(moved == first_in_list[::-1], f"the second song did not move to the front: {moved}")
    g.press("up", "up", "a")  # the cursor is on the first entry: two up is "sing the evening"
    st = g.wait(lambda s: s["screen"] == "play" and s["playing"], "the evening does not start", 30)
    check(st["evening"]["current"]["id"] == moved[0], "the evening does not start with its first entry")
    st = g.result()
    check(st["evening"]["offer"]["next"]["id"] == moved[1] and st["focus"] == "evening-next", f"no offer of the second song: {st['evening']}")
    g.shot("evening-next-offer")
    first_song = st["song"]["id"]
    g.press("a")  # the next song
    st = g.wait(lambda s: s["screen"] == "result" and s["song"] is not None and s["song"]["id"] != first_song, "the second song has no result", 90)
    check(st["evening"]["offer"]["next"] is None and st["focus"] == "back", f"the end of the evening is not shown: {st['evening']}")
    g.press("a")
    g.screen("songs", "the end of the evening does not return to the list")
    g.press("b")
    g.screen("menu")


def flow_sing(game, lib):
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", folder=lib.root)
    g.songs()
    g.sing()
    g.shot("play")
    g.result()
    g.press("a")  # back (players take turns: no name entry)
    g.screen("songs", "the result screen is not left")
    # duet: choose a voice; cancel goes back first
    g.close()
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", folder=lib.duet)
    g.songs()
    g.press("a")
    g.screen("voice")
    g.press("b")
    g.screen("songs", "cancel does not leave the voice choice")
    g.press("a")
    g.screen("voice")
    g.press("down", "a")
    g.wait(lambda s: s["screen"] == "play" and s["voice"] == "P2", "the second voice cannot be chosen")


def flow_free_song(game, lib):
    """AC-P3 row 7 (WP-M4-12) by controller: a freely licensed song dropped into the folder is prepared,
    sung silently (0 points) and sung in tune (points), both scored by contour. Worker: the stub of
    free_song.py, or the installed one with USN_FLOW_WORKER=installed (and USN_MODEL_DIR)."""
    folder, source = lib.free()
    if os.environ.get("USN_FLOW_WORKER") != "installed":
        os.environ["USN_PREP_CMD"] = free_song.stub_worker(lib.base, next(folder.iterdir()))
    silence = free_song.render_take({"frames": []}, lib.base / "silence.wav", "silence")
    g = game("--usn-skip-start", f"--usn-mic={silence}", folder=folder)
    st = g.songs()
    check(st["songs"]["readiness"]["state"] == "not-prepared", f"first state {st['songs']['readiness']['state']}")
    g.shot("free-song-list")
    seen = ["not-prepared"]
    g.press("a")  # confirm the offer
    deadline = time.monotonic() + 600
    while seen[-1] != "playable-reduced":
        now = g.state()["songs"]["readiness"]["state"]
        if now != seen[-1]:
            seen.append(now)
            if now == "preparing":
                g.shot("free-song-preparing")
        check(now in ("not-prepared", "preparing", "playable-reduced"), f"preparation ends in {now}")
        check(time.monotonic() < deadline, f"not prepared after 600 s: {seen}")
        time.sleep(0.2)
    check(seen == ["not-prepared", "preparing", "playable-reduced"], f"states {seen}")
    row = g.state()["songs"]["rows"][0]
    check("SCORING_CONTOUR" in row["flags"] and row["contour"], f"the song shows no contour flag: {row}")
    g.shot("free-song-prepared")
    g.sing()
    g.shot("free-song-play")
    score = g.result()["score"]
    check((score["mode"], score["points"]) == ("contour", 0), f"silence scored {score}")
    g.shot("free-song-result-silence")
    g.press("a")
    g.screen("songs", "the result screen is not left")
    g.close()
    take = free_song.render_take(free_song.prepared_contour(g.work / "cfg"), lib.base / "in-tune.wav", "in-tune")
    g = game("--usn-skip-start", f"--usn-mic={take}", folder=folder)
    st = g.songs()
    check(st["songs"]["readiness"]["state"] == "playable-reduced", "the stored result is not found after a restart")
    g.sing()
    score = g.result()["score"]
    check(score["mode"] == "contour" and score["points"] > 0, f"the in-tune take scored {score}")
    g.shot("free-song-result")
    g.press("a")
    g.screen("songs", "the result screen is not left")


def flow_pause(game, lib):
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", folder=lib.root)
    g.songs()
    g.sing()
    g.press("start")
    g.wait(lambda s: s["session"] == "PAUSED", "Start does not pause")
    g.shot("pause")
    g.press("a")
    g.wait(lambda s: s["playing"], "resume does not continue")
    g.press("b")
    g.wait(lambda s: s["session"] == "PAUSED", "B does not pause")
    g.press("b")
    g.wait(lambda s: s["playing"], "B does not resume")
    g.press("start")
    g.choose("restart")
    g.wait(lambda s: s["playing"], "restart does not play")


def flow_abort(game, lib):
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", folder=lib.root)
    g.songs()
    g.sing()
    g.press("start")
    g.choose("abort")
    g.wait(lambda s: s["screen"] == "songs" and not s["playing"], "abort does not return to the list")
    g.sing()  # the next song starts after an abort


def flow_result(game, lib):
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", folder=lib.root)
    g.songs()
    g.sing()
    st = g.result()
    check(st["score"]["points"] > 0, "no points")
    g.wait(lambda s: s["focus"] == "back", "the result has no focus")
    g.press("a")
    g.screen("songs")
    g.press("down")
    g.wait(lambda s: s["songs"]["focus"] == 1, "no next song")
    g.sing()
    g.result()
    g.press("b")  # cancel leaves the result too
    g.screen("songs", "cancel does not leave the result")


def open_mic_config(folder):
    players = [{"name": "", "colour": "turquoise", "avatar": "comet"}]
    return {**settings(folder), "players.json": {"version": 1, "mode": "open-mic", "players": players}}


def flow_name_entry(game, lib):
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", config=open_mic_config(lib.root))
    g.songs()
    g.sing()
    st = g.result()
    check(st["highscores"]["entry"] is not None, "no name entry")
    g.press("a")  # the first letter
    g.wait(lambda s: s["highscores"]["entry"]["name"] == "A", "the wheel types nothing")
    g.shot("name-entry")
    g.press("left", "a")  # "done" lies before "A"
    g.wait(lambda s: s["highscores"]["entry"] is None and s["highscores"]["top"][0]["name"] == "A", "the name is not stored")
    g.press("a")
    g.screen("songs")


def flow_highscores(game, lib):
    """The stored list is on the result screen after a restart of the game (OA-12)."""
    flags = ("--usn-skip-start", f"--usn-mic={lib.mic}")
    for run in (1, 2):
        g = game(*flags, config=open_mic_config(lib.root) if run == 1 else None)
        g.songs()
        g.sing()
        st = g.result()
        top = st["highscores"]["top"]
        if run == 1:
            g.press("a", "left", "a")
            g.wait(lambda s: s["highscores"]["entry"] is None, "the name is not stored")
        else:
            check([e["name"] for e in top][:1] == ["A"], f"stored list missing: {top}")
            g.shot("highscores")
            g.press("b")
        g.press("a")
        g.screen("songs")
        g.close()


def flow_settings(game, lib):
    g = game("--usn-skip-start", folder=lib.root)
    g.screen("menu")
    g.choose("settings")
    g.screen("settings")
    for item, key in (("locale", "locale"), ("write-files", "write_song_files"), ("difficulty", "difficulty"),
                      ("song-vocals", "song_vocals")):
        before = g.state()[key]
        g.choose_row(item)
        g.wait(lambda s: s[key] != before, f"{item} does not change")
    for item in ("render-scale", "glow", "microphone", "output"):
        g.choose_row(item)
        check(g.state()["screen"] == "settings", f"{item} leaves the settings")
    folder = g.state()["folder"]
    g.choose_row("folder")
    g.press("b")  # close the folder choice without a change
    g.wait(lambda s: s["screen"] == "settings" and s["folder"] == folder, "cancel does not close the folder choice")
    g.press("down")
    g.wait(lambda s: s["focus"] != "folder", "the focus is trapped after the folder choice")
    g.shot("settings")
    g.leave_settings()


def flow_calibration(game, lib):
    g = game("--usn-skip-start")
    cues = g.state()["calibration"]["cues_s"]
    g.close()
    beeps = g.work / "beeps.wav"
    delayed_beeps(beeps, cues, 0.12)

    def open_calibration(*flags):
        g = game("--usn-skip-start", *flags)
        g.screen("menu")
        g.choose("settings")
        g.screen("settings")
        g.choose_row("calibration")
        g.screen("calibration")
        g.choose("calibrate")
        return g

    g = open_calibration(f"--usn-mic={beeps}")
    g.wait(lambda s: s["calibration"]["phase"] == "proposed", "no proposal", 40)
    g.shot("calibration")
    g.choose("accept")
    st = g.screen("settings", "accept does not return")
    check(abs(st["calibration"]["offset_ms"] - 120) < 1, f"offset {st['calibration']['offset_ms']}")
    g.close()
    silence = g.work / "silence.wav"
    delayed_beeps(silence, [], 0.0)
    g = open_calibration(f"--usn-mic={silence}")  # no beep is heard: the run fails
    g.wait(lambda s: s["calibration"]["phase"] == "failed", "no failure without a signal", 40)
    g.choose("retry")
    g.wait(lambda s: s["calibration"]["phase"] == "running", "retry does not run")
    g.press("b")
    g.screen("settings", "cancel does not leave the calibration")


def flow_devices(game, lib):
    def devices():
        work = Path(tempfile.mkdtemp(dir=lib.root.parent))
        return plug(work, mics(work, 5).values())

    g = game("--usn-skip-start", f"--usn-devices={devices()}")
    g.screen("menu")
    g.choose("settings")
    g.screen("settings")
    for item, kind in (("microphone", "input"), ("output", "output")):
        before = g.state()["devices"][kind]["chosen"]
        g.choose_row(item)
        g.wait(lambda s: s["devices"][kind]["chosen"] != before, f"{kind} cannot be chosen")
    g.shot("devices")
    g.leave_settings()


def flow_disconnect(game, lib):
    g = game("--usn-skip-start", f"--usn-mic={lib.mic}", folder=lib.root)
    g.songs()
    g.sing()
    g.pad.close()
    g.wait(lambda s: s["session"] == "PAUSED", "the song goes on without a controller")
    g.pad = Pad()
    time.sleep(1.5)
    g.press("a")
    g.wait(lambda s: s["playing"], "the reconnected controller does not resume")
    g.press("start", "down", "down", "a")
    g.screen("songs", "the reconnected controller cannot abort")


def flow_errors(game, lib):
    """Missing audio, broken song, unplugged microphone: a message, then back to the list."""
    broken = lib.root.parent / "broken"
    for name, text in (("missing", "#TITLE:Missing\n#ARTIST:USN\n#AUDIO:none.wav\n#BPM:240\n: 0 4 0 ba\nE\n"),
                       ("invalid", "#TITLE:Invalid\n#ARTIST:USN\n#AUDIO:none.wav\nE\n")):
        (broken / name).mkdir(parents=True, exist_ok=True)
        (broken / name / "song.txt").write_text(text)
    g = game("--usn-skip-start", folder=broken)
    g.songs()
    for row in range(2):
        g.press("a")
        time.sleep(1.0)
        check(g.state()["screen"] == "songs", "a broken song leaves the list")
        g.press("down")
    g.press("b")
    g.close()
    g = game("--usn-skip-start", "--usn-mic=device:usn-kpi08-unplugged", folder=lib.root)
    g.songs()
    g.press("a")
    g.wait(lambda s: s["load_error"] == "mic-unavailable", "no message for the missing microphone")
    g.press("b")
    g.wait(lambda s: s["screen"] == "songs" and s["load_error"] is None, "the message cannot be dismissed")
    g.press("b")
    g.screen("menu")


def flow_exit(game, lib):
    g = game("--usn-skip-start", folder=lib.root)
    g.songs()
    g.press("b")
    g.screen("menu")
    g.focus("quit")
    g.press("a")
    try:
        check(g.proc.wait(timeout=20) == 0, f"exit code {g.proc.returncode}")
    except subprocess.TimeoutExpired:
        raise Failure("the game does not exit") from None


FLOWS = {name[5:].replace("_", "-"): fn for name, fn in globals().items() if name.startswith("flow_")}


def run_flow(name, lib, base, out, headless):
    games = []

    def game(*flags, folder=None, config=None):
        if folder is not None:
            config = {**settings(folder), **(config or {})}
        g = Game(base / name, out, headless, *flags, config=config)
        games.append(g)
        return g

    error = None
    try:
        FLOWS[name](game, lib)
    except Exception as e:  # noqa: BLE001  (a failing flow is a result, the others still run)
        error = f"{type(e).__name__}: {e}"
        if games and games[-1].proc.poll() is None:
            games[-1].shot(f"fail-{name}")
    finally:
        for g in games:
            try:
                g.close()
            except Failure as e:
                error = error or str(e)
    return error


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, help="screenshots and report.json")
    ap.add_argument("--headless", action="store_true", help="headless Gamescope backend, no window")
    ap.add_argument("--only", nargs="+", choices=FLOWS, default=list(FLOWS))
    a = ap.parse_args()
    headless = a.headless or not os.environ.get("WAYLAND_DISPLAY")
    if not shutil.which("gamescope") or not os.access("/dev/uinput", os.W_OK):
        ap.error("needs gamescope and write access to /dev/uinput")
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        a.out = a.out.resolve()
    results = {}
    with tempfile.TemporaryDirectory(prefix="usn-kpi08-") as tmp:
        base = Path(tmp)
        lib = Library(base / "fixtures")
        for name in a.only:
            started = time.monotonic()
            results[name] = run_flow(name, lib, base, a.out, headless)
            print(f"{'PASS' if results[name] is None else 'FAIL'} {name} ({time.monotonic() - started:.0f} s)"
                  + (f": {results[name]}" if results[name] else ""), flush=True)
    report = {"backend": "headless" if headless else "wayland", "resolution": list(RES),
              "passed": sum(r is None for r in results.values()), "total": len(results), "failures": {k: v for k, v in results.items() if v}}
    print(json.dumps(report, indent=2))
    if a.out:
        (a.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
