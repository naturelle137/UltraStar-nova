# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-14 install and build reproducibility suite prototype v0 (DR-IF17 tooling part).

Run `python -m usn.installsuite` to check the fake artefact pair (two builds of one commit);
`--fault NAME` runs a mutated fake that must fail with a named reason code. Exit code 1 on
any finding. Nothing is installed on the host: every run uses a fresh temporary HOME with
temporary XDG directories. No packaging format is chosen (DR-AD10, DR-TE13) and no product
stack either (DR-AD01); this is tooling, not maturity evidence.

Adapter (product-neutral). Every method receives `env`, a dict with `HOME`,
`XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`, and must touch only those locations:
`install(env)`, `launch(env)`, `import_song(env, song_path)`, `play(env, seconds)` ->
seconds actually played as reported by the adapter, `uninstall(env)`, `manifest(env)` ->
{relative path: sha256} of the installed artefact files. Raising `Failure` reports a failed
step; any other exception is a crash.

`check_install(adapter)` returns (findings, manifest); a finding is (id, message), no
findings means pass. Finding ids: install-failed, launch-failed, import-failed,
play-failed, reinstall-failed, uninstall-failed (adapter raised `Failure`), adapter-crashed,
adapter-timeout (step in the message), file-outside-xdg, import-missing, play-too-short,
reinstall-damaged-songs, songs-changed-by-uninstall.

`check_pair(a, b)` runs the suite on two artefacts of the same commit: `ok` requires both to
pass (KPI-14). Differing file manifests are reported under `manifest_diff` as information,
never as a failure.

`ArtefactAdapter` is the real adapter for the CI artefact (WP-M3-11): `--artefact DIR_A DIR_B`
runs the suite on two builds with their own `install.sh`, the packaged game headless and the
DS-FIX sync song; adapter attributes `app`, `allowed`, `kept`, `song`, `play_s`, `tmp_base`
override the prototype assumptions below.
Result of the first run: docs/evidence/reports/kpi-14.md.

Prototype assumptions (provisional): the application directory below each XDG base
directory is `ultrastar-nova`; user songs live in `$XDG_DATA_HOME/ultrastar-nova/songs` and
imported songs are copied there; any file created under HOME outside the three XDG
application directories counts as outside; the suite plants one user song before the first
install and requires it and the imported song byte-identical after reinstall and after
uninstall; the smoke steps are launch, import of the DS-FIX stand-in `SONG` (synthetic, one
line) and play for `PLAY_S` = 10 s as reported by the adapter; a step that does not return
within `TIMEOUT_S` is a timeout (the stuck call is abandoned in a daemon thread, so a
hanging adapter cannot hang the suite); the fake manifest depends on the build id.
"""

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

APP = "ultrastar-nova"
PLAY_S = 10.0
TIMEOUT_S = 5.0
SONG = b"#TITLE:Fixture\n#ARTIST:usn\n: 0 4 0 ba\nE\n"  # stand-in, not a corpus song
USER_SONG = b"#TITLE:User\n#ARTIST:me\n: 0 4 0 la\nE\n"
INSTALL_LOCK = ".local/opt/.ultrastar-nova.lock"  # product/install.sh serialises on it
BASES = ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME")
SETTINGS = b'{"difficulty": "hard", "language": "en", "version": 1}\n'  # planted user settings
FAULTS = (
    "install_crash",
    "hang",
    "home_dotdir",
    "no_import",
    "short_play",
    "uninstall_deletes_songs",
    "uninstall_alters_songs",
    "reinstall_fails",
    "reinstall_damages_songs",
    "uninstall_deletes_settings",
    "reinstall_damages_settings",
)


class Failure(Exception):
    pass


def finding(fid, message):
    return {"id": fid, "message": message}


def make_env(home):
    home = Path(home)
    env = {
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / "xdg" / "config"),
        "XDG_DATA_HOME": str(home / "xdg" / "data"),
        "XDG_CACHE_HOME": str(home / "xdg" / "cache"),
        "XDG_STATE_HOME": str(home / "xdg" / "state"),
    }
    for key in BASES:
        Path(env[key]).mkdir(parents=True, exist_ok=True)
    return env


def songs_dir(env, app=APP):
    return Path(env["XDG_DATA_HOME"]) / app / "songs"


def app_dir(env, key, app=APP):
    return Path(env[key]) / app


class FakeAdapter:
    """Fake artefact writing into the app directories; `fault` mutates one violation."""

    def __init__(self, fault=None, build_id="a"):
        self.fault = fault
        self.build_id = build_id
        self.installs = 0

    def install(self, env):
        self.installs += 1
        if self.fault == "install_crash":
            raise RuntimeError("installer exploded")
        if self.fault == "reinstall_fails" and self.installs > 1:
            raise Failure("already installed")
        data = app_dir(env, "XDG_DATA_HOME")
        data.mkdir(parents=True, exist_ok=True)
        (data / "app.bin").write_bytes(b"binary-" + self.build_id.encode())
        (data / "VERSION").write_text("commit-0\n")
        (data / "build-id").write_text(self.build_id)
        if self.fault == "reinstall_damages_songs" and self.installs > 1:
            for song in songs_dir(env).glob("*.txt"):
                song.write_bytes(b"")
        if self.fault == "reinstall_damages_settings" and self.installs > 1:
            (app_dir(env, "XDG_CONFIG_HOME") / "settings.json").write_bytes(b"{}")

    def launch(self, env):
        if self.fault == "hang":
            time.sleep(60)
        config, cache = app_dir(env, "XDG_CONFIG_HOME"), app_dir(env, "XDG_CACHE_HOME")
        config.mkdir(parents=True, exist_ok=True)
        cache.mkdir(parents=True, exist_ok=True)
        (config / "settings.toml").write_text("lang = 'de'\n")
        (cache / "launch.cache").write_text("ok")
        if self.fault == "home_dotdir":
            dot = Path(env["HOME"]) / f".{APP}"
            dot.mkdir(exist_ok=True)
            (dot / "state").write_text("x")

    def import_song(self, env, song_path):
        if self.fault == "no_import":
            return
        songs_dir(env).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(song_path, songs_dir(env) / Path(song_path).name)

    def play(self, env, seconds):
        return 3.0 if self.fault == "short_play" else float(seconds)

    def uninstall(self, env):
        keep = songs_dir(env)
        settings = app_dir(env, "XDG_CONFIG_HOME") / "settings.json"
        for key in BASES:
            app = app_dir(env, key)
            for path in sorted(app.rglob("*"), reverse=True):
                if keep in (path, *path.parents) and self.fault != "uninstall_deletes_songs":
                    continue
                if path == settings and self.fault != "uninstall_deletes_settings":
                    continue
                if path.is_file():
                    path.unlink()
                elif not any(path.iterdir()):
                    path.rmdir()
        if self.fault == "uninstall_alters_songs":
            for song in keep.glob("*.txt"):
                song.write_bytes(song.read_bytes() + b"\n")

    def manifest(self, env):
        root = app_dir(env, "XDG_DATA_HOME")
        return {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*"))
            if p.is_file() and songs_dir(env) not in p.parents
        }


class ArtefactAdapter:
    """The real CI artefact (tarball, checksum, install.sh) installed with its own install script.

    Everything runs in the temporary HOME of the suite: install.sh with the default prefix
    `~/.local` (so the install lands in `$HOME/.local/{opt,bin,share}`, listed in `allowed`), the
    game headless with the dummy audio driver. `wrapper` is a command prefix that runs every
    command somewhere else (a container with another distribution: `podman exec CTR`); the
    environment then travels as `env VAR=value`, never in the process environment. The smoke
    song is the synthetic DS-FIX sync song (about 9.4 s); `play` drives the control interface
    like a player (select, start), waits for the result screen and reports the song clock.
    """

    app = "usn"
    # the engine keeps its own log folder below the XDG data home
    # (`godot/app_userdata/<project>/logs`): inside XDG, outside the game's `usn` folders, and it
    # survives uninstall (reported, not a failure)
    allowed = (".local/opt", ".local/bin", ".local/share/applications", ".local/share/icons")
    kept = ("xdg/data/godot",)
    play_s = 9.0

    def __init__(self, artefact, wrapper=(), tmp_base=None, step_timeout=120.0):
        from usn import (
            fixtures,
        )  # tooling sibling; kept local so the fake suite has no extra import

        self.dir = Path(artefact).resolve()
        self.wrapper = list(wrapper)
        self.tmp_base = tmp_base
        self.step_timeout = step_timeout
        self.timings = {}
        self.footprint = {}
        self.log = []
        self._audio = Path(tempfile.mkdtemp(prefix="usn-fixture-", dir=tmp_base))
        fixtures.write_audio_set(self._audio)
        self.song = (
            Path(__file__).resolve().parents[3] / "tests/fixtures/txt/sync-song/input.txt"
        ).read_bytes()

    def _cmd(self, env, *cmd):
        keep = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", **env}
        return [*self.wrapper, "env", "-i", *[f"{k}={v}" for k, v in keep.items()], *cmd]

    def _run(self, env, *cmd, stdin=None, timeout=None):
        started = time.monotonic()
        done = subprocess.run(
            self._cmd(env, *cmd),
            input=stdin,
            capture_output=True,
            text=True,
            timeout=timeout or self.step_timeout,
            cwd=self.dir,
        )
        self.log.append(
            {
                "cmd": [Path(cmd[0]).name, *cmd[1:3]],
                "rc": done.returncode,
                "s": round(time.monotonic() - started, 2),
            }
        )
        return done

    def _game(self, env):
        return str(Path(env["HOME"]) / ".local/bin/usn-nova")

    def install(self, env):
        # install.sh names the version folder by the second: two installs in a second collide (#663)
        while int(time.time()) == getattr(self, "_last_install", 0):
            time.sleep(0.1)
        self._last_install = int(time.time())
        started = time.monotonic()
        done = self._run(
            env, "bash", str(self.dir / "install.sh"), str(self.dir / "usn-nova.tar.xz")
        )
        self.timings.setdefault("install_s", round(time.monotonic() - started, 2))
        if done.returncode:
            raise Failure(f"install.sh exit {done.returncode}: {done.stderr.strip()[-300:]}")
        if not os.access(self._game(env), os.X_OK):
            raise Failure("no launcher at ~/.local/bin/usn-nova after install")
        opt = Path(env["HOME"]) / ".local/opt/ultrastar-nova"
        self.footprint.setdefault("installed_bytes", tree_bytes(opt))
        self.footprint.setdefault("tarball_bytes", (self.dir / "usn-nova.tar.xz").stat().st_size)

    def _headless(self, env, *extra):
        return [
            self._game(env),
            "--headless",
            "--audio-driver",
            "Dummy",
            "--",
            "--usn-audio=null",
            "--usn-control",
            "--usn-skip-start",
            *extra,
        ]

    def launch(self, env):
        started = time.monotonic()
        done = self._run(env, *self._headless(env), stdin='{"cmd":"state"}\n{"cmd":"quit"}\n')
        self.timings.setdefault("start_to_quit_s", round(time.monotonic() - started, 2))
        replies = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
        if done.returncode or not replies or replies[0].get("state", {}).get("screen") != "menu":
            raise Failure(
                f"start: exit {done.returncode}, {done.stderr.strip()[-300:] or done.stdout[-200:]}"
            )
        if "ERROR" in done.stderr:
            raise Failure(f"start printed errors: {done.stderr.strip()[-300:]}")

    def import_song(self, env, song_path):
        folder = songs_dir(env, self.app)
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(song_path, folder / Path(song_path).name)
        shutil.copyfile(self._audio / "sync-song.wav", folder / "sync-song.wav")

    def play(self, env, seconds):
        txt = songs_dir(env, self.app) / "fixture.txt"
        started = time.monotonic()
        proc = subprocess.Popen(
            self._cmd(env, *self._headless(env, f"--usn-song={txt}")),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:

            def ask(cmd):
                proc.stdin.write(json.dumps({"cmd": cmd}) + "\n")
                proc.stdin.flush()
                while True:
                    line = proc.stdout.readline()
                    if not line:
                        raise Failure("the game ended before it replied")
                    if line.startswith("{"):
                        return json.loads(line)

            if not (ask("select").get("ok") and ask("start").get("ok")):
                raise Failure("the song did not start")
            state = ask("state")["state"]
            while state["playing"]:
                if time.monotonic() - started > self.step_timeout:
                    raise Failure("the song did not end")
                time.sleep(0.25)
                state = ask("state")["state"]
            ask("quit")
            err = proc.communicate(timeout=30)[1]
        finally:
            if proc.poll() is None:
                proc.kill()
        if proc.returncode or state["screen"] != "result" or "ERROR" in err:
            raise Failure(f"screen {state['screen']}, exit {proc.returncode}, {err.strip()[-300:]}")
        self.timings.setdefault("play_wall_s", round(time.monotonic() - started, 2))
        return state["clock_ms"] / 1000

    def uninstall(self, env):
        done = self._run(env, "bash", str(self.dir / "install.sh"), "--uninstall")
        if done.returncode:
            raise Failure(
                f"install.sh --uninstall exit {done.returncode}: {done.stderr.strip()[-300:]}"
            )

    def manifest(self, env):
        root = Path(env["HOME"]) / ".local/opt/ultrastar-nova/current"
        return {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*"))
            if p.is_file() and not p.is_symlink()
        }


def tree_bytes(root):
    return sum(
        p.stat().st_size for p in Path(root).rglob("*") if p.is_file() and not p.is_symlink()
    )


def step(name, fn, timeout):
    """Run fn in a daemon thread; return (value, finding or None)."""
    box = {}

    def target():
        try:
            box["value"] = fn()
        except Exception as exc:  # every adapter failure becomes a reason code
            box["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        return None, finding("adapter-timeout", f"{name} did not return within {timeout} s")
    if "error" in box:
        code = f"{name}-failed" if isinstance(box["error"], Failure) else "adapter-crashed"
        return None, finding(code, f"{name}: {box['error']!r}")
    return box.get("value"), None


def files(root):
    return {p for p in Path(root).rglob("*") if p.is_file()}


def outside_xdg(env, before, app=APP, extra=()):
    allowed = [app_dir(env, key, app) for key in BASES] + [Path(env["HOME"]) / e for e in extra]
    return sorted(
        str(p.relative_to(env["HOME"]))
        for p in files(env["HOME"]) - before
        if not any(a in p.parents for a in allowed)
    )


def song_bytes(env, app=APP):
    return {p.name: p.read_bytes() for p in songs_dir(env, app).glob("*.txt")}


def unchanged(env, expected, app=APP):
    now = song_bytes(env, app)
    return all(now.get(name) == data for name, data in expected.items())


def settings_path(env, app=APP):
    return app_dir(env, "XDG_CONFIG_HOME", app) / "settings.json"


def settings_unchanged(env, app=APP):
    path = settings_path(env, app)
    return path.is_file() and path.read_bytes() == SETTINGS


def check_install(adapter, timeout=TIMEOUT_S):
    """Full install procedure in a temporary HOME; returns (findings, manifest)."""
    findings = []

    def run(name, fn):
        value, found = step(name, fn, timeout)
        if found:
            findings.append(found)
        return value, found is None

    app = getattr(adapter, "app", APP)
    kept = getattr(adapter, "kept", ())
    extra = (*getattr(adapter, "allowed", ()), *kept)
    with tempfile.TemporaryDirectory(
        prefix="usn-install-", dir=getattr(adapter, "tmp_base", None)
    ) as tmp:
        env = make_env(tmp)
        songs_dir(env, app).mkdir(parents=True)
        (songs_dir(env, app) / "user.txt").write_bytes(USER_SONG)
        settings_path(env, app).parent.mkdir(parents=True)
        settings_path(env, app).write_bytes(SETTINGS)
        song = Path(tmp) / "fixture.txt"
        song.write_bytes(getattr(adapter, "song", SONG))
        before = files(env["HOME"])

        if not run("install", lambda: adapter.install(env))[1]:
            return findings, {}
        manifest = step("manifest", lambda: adapter.manifest(env), timeout)[0] or {}
        if run("launch", lambda: adapter.launch(env))[1]:
            run("import", lambda: adapter.import_song(env, song))
            if song_bytes(env, app).get("fixture.txt") != getattr(adapter, "song", SONG):
                findings.append(finding("import-missing", "imported song absent or altered"))
            need = getattr(adapter, "play_s", PLAY_S)
            played, ok = run("play", lambda: adapter.play(env, need))
            if ok and not (isinstance(played, (int, float)) and played >= need):
                findings.append(finding("play-too-short", f"reported {played} s of {need} s"))
        leaked = outside_xdg(env, before, app, extra)
        if leaked:
            findings.append(finding("file-outside-xdg", ", ".join(leaked)))

        expected = song_bytes(env, app)
        if run("reinstall", lambda: adapter.install(env))[1]:
            if not unchanged(env, expected, app):
                findings.append(finding("reinstall-damaged-songs", "songs changed by reinstall"))
            if not settings_unchanged(env, app):
                findings.append(
                    finding("reinstall-damaged-settings", "settings changed by reinstall")
                )
        if run("uninstall", lambda: adapter.uninstall(env))[1]:
            if not unchanged(env, expected, app):
                findings.append(finding("songs-changed-by-uninstall", "songs not byte-identical"))
            if not settings_unchanged(env, app):
                findings.append(
                    finding("settings-changed-by-uninstall", "settings not byte-identical")
                )
            left = sorted(
                str(p.relative_to(env["HOME"]))
                for p in files(env["HOME"]) - before
                # install.sh keeps its lock file (flock needs one, #665): not game content
                if p != Path(env["HOME"]) / INSTALL_LOCK
                and not any(
                    a in p.parents
                    for a in [app_dir(env, k, app) for k in BASES]
                    + [Path(env["HOME"]) / e for e in kept]
                )
            )
            if left:
                findings.append(finding("uninstall-left-files", ", ".join(left)))
    return findings, manifest


def check_pair(a, b, timeout=TIMEOUT_S):
    """Two artefacts of the same commit: both must pass; manifest differences are information."""
    (fa, ma), (fb, mb) = check_install(a, timeout), check_install(b, timeout)
    paths = sorted(set(ma) | set(mb))
    diff = {
        "only_a": [p for p in paths if p not in mb],
        "only_b": [p for p in paths if p not in ma],
        "changed": [p for p in paths if p in ma and p in mb and ma[p] != mb[p]],
    }
    return {
        "ok": not fa and not fb,
        "a": fa,
        "b": fb,
        "manifest_diff": diff,
        "manifest_identical": not any(diff.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault", choices=FAULTS)
    parser.add_argument("--timeout", type=float, default=TIMEOUT_S)
    parser.add_argument(
        "--artefact",
        nargs=2,
        metavar=("DIR_A", "DIR_B"),
        help="folders of two builds of one commit (usn-nova.tar.xz, .sha256, install.sh)",
    )
    parser.add_argument(
        "--wrapper",
        default="",
        help="command prefix for every command (shell words), e.g. 'podman exec CTR'",
    )
    parser.add_argument(
        "--tmp-base", help="folder for the temporary HOMEs (must be visible to the wrapper)"
    )
    args = parser.parse_args()
    if args.artefact:
        adapters = [
            ArtefactAdapter(d, shlex.split(args.wrapper), args.tmp_base, step_timeout=args.timeout)
            for d in args.artefact
        ]
        report = check_pair(*adapters, timeout=args.timeout)
        report["timings"] = [a.timings for a in adapters]
        report["footprint"] = [a.footprint for a in adapters]
        report["steps"] = [a.log for a in adapters]
    else:
        report = check_pair(FakeAdapter(args.fault, "a"), FakeAdapter(build_id="b"), args.timeout)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
