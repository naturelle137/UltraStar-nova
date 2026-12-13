# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Gate package for the owner session (VM-06, WP-M3-15): CI artefact, guide, checklist, songs.

`usn-gate-package --run RUN_ID` (wrapper `scripts/gate-package.sh`) downloads the artefact of one
successful run of the workflow "Artefact" on `main`, verifies its checksum, fetches the freely
licensed songs of tools/fixtures/free-songs.yaml (hash-pinned, converted to FLAC because the
product decodes no Vorbis), adds one synthetic classic song (DS-FIX, own data) and the owner
documents, and writes `$USN_WORK_DIR/gate-package/gate-package-<commit>/` plus a `.tar` of it.
No corpus song, no lyrics of a real song and no secret is read or written; the package goes to the
owner only and is never committed or published (docs/legal/third-party.md).
"""

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

from usn import fetch
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

REPO = "naturelle137/UltraStar-nova"
WORKFLOW = "Artefact"
ARTEFACT_FILES = ("usn-nova.tar.xz", "usn-nova.tar.xz.sha256", "install.sh")
DOCS = (  # source in the repository -> name in the package
    ("docs/gate/ml-p2/README.md", "README.md"),
    ("docs/gate/ml-p2/checklist.md", "CHECKLIST.md"),
    ("docs/development/install.md", "INSTALL.md"),
)
SYNTHETIC = ("Testlied 1", "Testlied 2", "Testlied 3")  # generated, invented syllables, own data
SYNTH_BPM = 120  # classic beat = 60 / (4 * BPM) s = 0.125 s: notes of 0.25 to 1 s, easy to sing
SYNTH_GAP_MS = 1500
SYNTH_SECONDS = 70
SYNTH_RATE = 22050
SYLLABLES = ("la", "lu", "na", "mi", "so", "ra", "ko", "ti", "pa", "nu")


class PackageError(Exception):
    """A precondition of the package failed; nothing is left in the output directory."""


def _run(cmd: list[str]) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except OSError as e:
        raise PackageError(f"cannot run {cmd[0]}: {e}") from e
    if p.returncode != 0:
        raise PackageError(f"{' '.join(cmd[:3])} failed ({p.returncode}): {p.stderr.strip()[:300]}")
    return p.stdout


def run_info(run: str, gh: str, repo: str) -> dict:
    """Run metadata; the run must be a finished success of the artefact workflow on main."""
    f = "databaseId,headSha,headBranch,conclusion,workflowName,url"
    info = json.loads(_run([gh, "run", "view", run, "--repo", repo, "--json", f]))
    if info["headBranch"] != "main":
        raise PackageError(f"run {run} is on branch {info['headBranch']}, not main")
    if info["workflowName"] != WORKFLOW:
        raise PackageError(f"run {run} is workflow {info['workflowName']!r}, not {WORKFLOW!r}")
    if info["conclusion"] != "success":
        raise PackageError(f"run {run} did not succeed (conclusion {info['conclusion']!r})")
    return info


def download_artefact(run: str, dest: Path, gh: str, repo: str) -> str:
    """Download the single artefact of the run into `dest`; return its name."""
    names = _run(
        [gh, "api", f"repos/{repo}/actions/runs/{run}/artifacts", "--jq", ".artifacts[].name"]
    )
    names = names.split()
    if len(names) != 1:
        raise PackageError(f"run {run} has {len(names)} artefacts, expected exactly one")
    _run([gh, "run", "download", run, "--repo", repo, "--name", names[0], "--dir", str(dest)])
    for f in ARTEFACT_FILES:
        if not (dest / f).is_file():
            raise PackageError(f"artefact {names[0]} lacks {f}")
    return names[0]


def verify_artefact(d: Path) -> str:
    """Return the SHA-256 of the tarball after comparing it with the shipped checksum file."""
    want = (d / "usn-nova.tar.xz.sha256").read_text().split()[0]
    got = fetch.sha256_file(d / "usn-nova.tar.xz")
    if got != want:
        raise PackageError(f"checksum mismatch: file {got}, checksum file {want}")
    return got


def strip_front(text: str) -> str:
    """Drop front matter and REUSE comment of a doc and its repository-relative links."""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S)
    text = re.sub(r"\A\s*<!--.*?-->\s*", "", text, count=1, flags=re.S).lstrip("\n")
    # links into the repository lead nowhere in the package: keep the link text only
    return re.sub(r"\[([^\]]+)\]\((?!https?:|#)[^)]*\)", r"\1", text)


def safe_name(s: str) -> str:
    return re.sub(r"[^\w .()+-]", "_", s).strip()


def to_flac(src: Path, dest: Path, ffmpeg: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(src),
            "-map_metadata",
            "-1",
            "-c:a",
            "flac",
            str(dest),
        ]
    )


def add_free_songs(out: Path, work: Path, ffmpeg: str, fetcher=fetch.fetch_songs) -> list[dict]:
    """One folder per licensed song with a bare FLAC (prepared on demand by the game)."""
    songs = fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))
    got = {r["id"]: Path(r["path"]) for r in fetcher(work)}
    rows = []
    for sid, s in songs.items():
        name = safe_name(s["title"])
        flac = out / "songs" / f"{sid} {name}" / f"{name}.flac"
        to_flac(got[sid], flac, ffmpeg)
        rows.append(
            {
                **s,
                "package_file": str(flac.relative_to(out)),
                "flac_sha256": fetch.sha256_file(flac),
            }
        )
    return rows


def synth_notes(index: int) -> list[tuple[int, int, int, str, bool]]:
    """(start beat, length, pitch, syllable, line break before) of one song; pitch 0 = C4."""
    out, beat, pitch, k = [], 0, 3 + 2 * index, 0
    while beat * 60 / (4 * SYNTH_BPM) < SYNTH_SECONDS - 4:
        for n in range(6):
            length = (4, 2, 4, 8, 2, 4)[(n + k) % 6]
            pitch += (0, 2, -1, 3, -2, -3, 1)[(n * 3 + k + index) % 7]
            pitch = max(-1, min(9, pitch))  # C4 to A4 and a step below: fits most voices
            syl = SYLLABLES[(n + k + index) % 10] + (" " if n % 2 else "")  # two syllables a word
            out.append((beat, length, pitch, syl, n == 0 and k > 0))
            beat += length + 1
        beat += 6
        k += 1
    return out


def write_synthetic_song(folder: Path, name: str, index: int) -> None:
    """A classic song (.txt + WAV with the melody as a guide tone) of invented syllables."""
    folder.mkdir(parents=True)
    spb = 60 / (4 * SYNTH_BPM)
    lines = [
        "#VERSION:1.0.0",
        f"#TITLE:{name}",
        "#ARTIST:UltraStar nova Testgenerator",
        f"#AUDIO:{name}.wav",
        f"#BPM:{SYNTH_BPM}",
        f"#GAP:{SYNTH_GAP_MS}",
    ]
    pcm = array("h", bytes(2 * SYNTH_SECONDS * SYNTH_RATE))
    for start, length, pitch, syl, brk in synth_notes(index):
        if brk:
            lines.append(f"- {start - 3}")
        lines.append(f": {start} {length} {pitch} {syl}")
        t0 = SYNTH_GAP_MS / 1000 + start * spb
        a, b = int(t0 * SYNTH_RATE), min(len(pcm), int((t0 + length * spb) * SYNTH_RATE))
        hz = 261.63 * 2 ** (pitch / 12)
        for i in range(a, b):
            env = min(1.0, (i - a) / 400, (b - i) / 400)
            pcm[i] = int(9000 * env * math.sin(2 * math.pi * hz * (i - a) / SYNTH_RATE))
    lines.append("E")
    (folder / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with wave.open(str(folder / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SYNTH_RATE)
        w.writeframes(pcm.tobytes())


def add_synthetic_songs(out: Path) -> None:
    for i, name in enumerate(SYNTHETIC):
        write_synthetic_song(out / "songs" / name, name, i)


def licences_text(rows: list[dict]) -> str:
    lines = [
        "# Lizenzen und Quellen der Lieder im Ordner songs/",
        "",
        "Die Lieder gehen nur an die Testperson dieses Pakets und werden nicht veröffentlicht.",
        "Änderung gegenüber dem Original: das Audio wurde von Ogg Vorbis in FLAC umgewandelt",
        "(das Spiel spielt kein Vorbis ab), die Metadaten wurden entfernt.",
        "Abgeleitete Dateien stehen unter derselben Lizenz wie das Original.",
        "",
    ]
    for r in rows:
        lines += [
            f"- {r['title']}",
            f"  - Urheber: {r['author']}",
            f"  - Lizenz: {r['licence']}",
            f"  - Quelle: {r['page']}",
            f"  - Paketdatei: {r['package_file']}",
        ]
    lines += [
        f"- {', '.join(SYNTHETIC)}: vom Testgenerator erzeugt (Silben und Melodie erfunden), "
        "kein Fremdmaterial.",
        "",
    ]
    return "\n".join(lines)


def package_text(info: dict, artefact: str, sha: str, rows: list[dict]) -> str:
    return "\n".join(
        [
            "UltraStar nova – Paket für die Abnahme (ML-P2)",
            f"Artefakt: {artefact}",
            f"Lauf:     {info['url']}",
            f"Commit:   {info['headSha']}",
            f"SHA256 game/usn-nova.tar.xz: {sha}",
            "Lieder:   " + ", ".join(r["id"] for r in rows) + ", " + ", ".join(SYNTHETIC),
            "Prüfsummen aller Dateien: SHA256SUMS (im Paketordner: sha256sum -c SHA256SUMS)",
            "",
        ]
    )


def write_sums(out: Path) -> None:
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (out / "SHA256SUMS").write_text(
        "".join(f"{fetch.sha256_file(p)}  {p.relative_to(out)}\n" for p in files)
    )


def build(
    run: str, work: Path, *, gh="gh", repo=REPO, ffmpeg="ffmpeg", fetcher=fetch.fetch_songs
) -> dict:
    info = run_info(run, gh, repo)
    base = work / "gate-package"
    final = base / f"gate-package-{info['headSha'][:7]}"
    base.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".stage-", dir=base))
    try:
        out = stage / final.name
        game = out / "game"
        game.mkdir(parents=True)
        artefact = download_artefact(run, game, gh, repo)
        sha = verify_artefact(game)
        rows = add_free_songs(out, work, ffmpeg, fetcher)
        add_synthetic_songs(out)
        for src, name in DOCS:
            (out / name).write_text(
                strip_front((REPO_ROOT / src).read_text(encoding="utf-8")), encoding="utf-8"
            )
        (out / "LIZENZEN-LIEDER.md").write_text(licences_text(rows), encoding="utf-8")
        (out / "PACKAGE.txt").write_text(package_text(info, artefact, sha, rows), encoding="utf-8")
        write_sums(out)
        tar = stage / f"{final.name}.tar"
        _run(["tar", "-C", str(stage), "-cf", str(tar), final.name])
        shutil.rmtree(final, ignore_errors=True)
        final.with_suffix(".tar").unlink(missing_ok=True)
        out.rename(final)
        tar.rename(final.with_suffix(".tar"))
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    tar = final.with_suffix(".tar")
    return {
        "ok": True,
        "dir": str(final),
        "tar": str(tar),
        "tar_sha256": fetch.sha256_file(tar),
        "artefact": artefact,
        "commit": info["headSha"],
        "artefact_sha256": sha,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-gate-package", description=__doc__.split("\n")[0])
    ap.add_argument(
        "--run", required=True, help="id of a successful run of the workflow Artefact on main"
    )
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--gh", default="gh")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    a = ap.parse_args(argv)
    try:
        res = build(a.run, resolve("USN_WORK_DIR"), gh=a.gh, repo=a.repo, ffmpeg=a.ffmpeg)
    except PathError as e:
        return fail_json(e)
    except (PackageError, fetch.FetchError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
