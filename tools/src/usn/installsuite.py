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
import shutil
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
BASES = ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME")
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
    }
    for key in BASES:
        Path(env[key]).mkdir(parents=True, exist_ok=True)
    return env


def songs_dir(env):
    return Path(env["XDG_DATA_HOME"]) / APP / "songs"


def app_dir(env, key):
    return Path(env[key]) / APP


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
        for key in BASES:
            app = app_dir(env, key)
            for path in sorted(app.rglob("*"), reverse=True):
                if keep in (path, *path.parents) and self.fault != "uninstall_deletes_songs":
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


def outside_xdg(env, before):
    allowed = [app_dir(env, key) for key in BASES]
    return sorted(
        str(p.relative_to(env["HOME"]))
        for p in files(env["HOME"]) - before
        if not any(a in p.parents for a in allowed)
    )


def song_bytes(env):
    return {p.name: p.read_bytes() for p in songs_dir(env).glob("*.txt")}


def unchanged(env, expected):
    now = song_bytes(env)
    return all(now.get(name) == data for name, data in expected.items())


def check_install(adapter, timeout=TIMEOUT_S):
    """Full install procedure in a temporary HOME; returns (findings, manifest)."""
    findings = []

    def run(name, fn):
        value, found = step(name, fn, timeout)
        if found:
            findings.append(found)
        return value, found is None

    with tempfile.TemporaryDirectory(prefix="usn-install-") as tmp:
        env = make_env(tmp)
        songs_dir(env).mkdir(parents=True)
        (songs_dir(env) / "user.txt").write_bytes(USER_SONG)
        song = Path(tmp) / "fixture.txt"
        song.write_bytes(SONG)
        before = files(env["HOME"])

        if not run("install", lambda: adapter.install(env))[1]:
            return findings, {}
        manifest = step("manifest", lambda: adapter.manifest(env), timeout)[0] or {}
        if run("launch", lambda: adapter.launch(env))[1]:
            run("import", lambda: adapter.import_song(env, song))
            if song_bytes(env).get("fixture.txt") != SONG:
                findings.append(finding("import-missing", "imported song absent or altered"))
            played, ok = run("play", lambda: adapter.play(env, PLAY_S))
            if ok and not (isinstance(played, (int, float)) and played >= PLAY_S):
                findings.append(finding("play-too-short", f"reported {played} s of {PLAY_S} s"))
        leaked = outside_xdg(env, before)
        if leaked:
            findings.append(finding("file-outside-xdg", ", ".join(leaked)))

        expected = song_bytes(env)
        if run("reinstall", lambda: adapter.install(env))[1] and not unchanged(env, expected):
            findings.append(finding("reinstall-damaged-songs", "songs changed by reinstall"))
        if run("uninstall", lambda: adapter.uninstall(env))[1] and not unchanged(env, expected):
            findings.append(finding("songs-changed-by-uninstall", "songs not byte-identical"))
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
    args = parser.parse_args()
    report = check_pair(FakeAdapter(args.fault, "a"), FakeAdapter(build_id="b"), args.timeout)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
