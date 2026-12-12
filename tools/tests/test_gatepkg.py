# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import hashlib
import json
import re
import stat
import tarfile
import wave
from pathlib import Path

import pytest

from usn import codec, fetch, gatepkg
from usn.paths import REPO_ROOT

METRICS = REPO_ROOT / "docs/strategy/metrics.md"
CHECKLIST = REPO_ROOT / "docs/gate/ml-p2/checklist.md"
SHA = "b416451a7344e1864cee2af5ba118c1d9d3d3456"
TARBALL = b"not a real tarball\n"


def oa_rows(column: int = 3):
    """(id, covers, marks) of the OA table in metrics.md §8; marks = P2, P4, P5, P6."""
    rows = {}
    for line in METRICS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (OA-\d\d) \|(.*)\|$", line)
        if m:
            cells = [c.strip() for c in m.group(2).split("|")]
            rows[m.group(1)] = {"covers": cells[2], "p2": cells[3]}
    return rows


def sections():
    out = {}
    parts = re.split(r"^## (OA-\d\d) ", CHECKLIST.read_text(encoding="utf-8"), flags=re.M)
    for oid, body in zip(parts[1::2], parts[2::2], strict=True):
        out.setdefault(oid, []).append(body)
    return out


def test_checklist_has_every_p2_item_once_plus_optional_oa19():
    rows = oa_rows()
    want = {i for i, r in rows.items() if r["p2"] == "●"} | {"OA-19"}
    assert len(want) == 12  # OA-01..OA-10, OA-12, OA-19
    got = sections()
    assert set(got) == want
    assert all(len(v) == 1 for v in got.values())
    assert rows["OA-19"]["p2"] == "○"


def test_every_item_names_its_traces_and_fields():
    rows = oa_rows()
    for oid, (body,) in sections().items():
        bezug = re.search(r"^Bezug: (.*)$", body, flags=re.M).group(1)
        for ref in re.split(r",\s*", rows[oid]["covers"]):
            assert re.sub(r" \(.*\)", "", ref) in bezug, (oid, ref)
        assert "Aufgabe:" in body and "Notizen:" in body
        if oid != "OA-19":
            assert "Bestanden, wenn:" in body
        # pass/fail items carry a result field, rated ones a note field
        assert ("Ergebnis:" in body) or ("Note (1–5)" in body), oid


def test_timed_and_counted_items_have_a_field():
    got = {k: v[0] for k, v in sections().items()}
    assert "Zeit bis zum Start" in got["OA-04"]
    assert "Anzahl gespielter ganzer Lieder" in got["OA-07"]
    assert "Punkte schlechte Runde" in got["OA-09"]


def test_strip_front_removes_front_matter_and_licence_comment():
    text = "---\nid: x\n---\n\n<!--\nSPDX\n-->\n\n# Titel\n---\nrest\n"
    assert gatepkg.strip_front(text) == "# Titel\n---\nrest\n"


def test_strip_front_keeps_only_text_of_repository_links():
    text = "see [ADR](../decisions/0037.md), [web](https://x.y/z) and [here](#a)\n"
    assert gatepkg.strip_front(text) == "see ADR, [web](https://x.y/z) and [here](#a)\n"


def fake_gh(
    tmp: Path, *, branch="main", conclusion="success", sha_ok=True, artefacts=("usn-nova-v0",)
):
    """A gh stand-in answering `run view`, `api` and `run download` from files it writes."""
    good = hashlib.sha256(TARBALL).hexdigest()
    info = {
        "databaseId": 7,
        "headSha": SHA,
        "headBranch": branch,
        "conclusion": conclusion,
        "workflowName": "Artefact",
        "url": "https://github.com/x/y/actions/runs/7",
    }
    script = tmp / "gh"
    script.write_text(
        f"""#!/usr/bin/env bash
set -e
case "$1 $2" in
  "run view") echo '{json.dumps(info)}' ;;
  "api repos/x/y/actions/runs/7/artifacts") printf '%s\\n' {" ".join(artefacts)} ;;
  "run download")
    while [ $# -gt 0 ]; do [ "$1" = --dir ] && d="$2"; shift; done
    mkdir -p "$d"; printf 'not a real tarball\\n' > "$d/usn-nova.tar.xz"
    echo "{good if sha_ok else "0" * 64}  usn-nova.tar.xz" > "$d/usn-nova.tar.xz.sha256"
    echo '#!/bin/sh' > "$d/install.sh" ;;
  *) echo "unexpected: $*" >&2; exit 9 ;;
esac
"""
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return str(script)


def fake_ffmpeg(tmp: Path):
    script = tmp / "ffmpeg"
    script.write_text('#!/usr/bin/env bash\nfor a; do last="$a"; done\ncp "$FAKE_SRC" "$last"\n')
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return str(script)


@pytest.fixture
def env(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    src = tmp_path / "src.ogg"
    src.write_bytes(b"OggS fake vorbis")
    monkeypatch.setenv("FAKE_SRC", str(src))

    def fetcher(w, ids=None):
        return [
            {"id": i, "path": str(src)}
            for i in fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))
        ]

    return work, fetcher, tmp_path


def build(env, **gh_args):
    work, fetcher, tmp = env
    return gatepkg.build(
        "7", work, gh=fake_gh(tmp, **gh_args), repo="x/y", ffmpeg=fake_ffmpeg(tmp), fetcher=fetcher
    )


def test_build_lists_artefact_commit_and_sha256(env):
    res = build(env)
    pkg = Path(res["dir"])
    assert pkg.name == "gate-package-b416451"
    text = (pkg / "PACKAGE.txt").read_text()
    assert "Artefakt: usn-nova-v0" in text
    assert f"Commit:   {SHA}" in text
    assert hashlib.sha256(TARBALL).hexdigest() in text
    assert res["artefact_sha256"] == hashlib.sha256(TARBALL).hexdigest()
    assert (pkg / "game/usn-nova.tar.xz").read_bytes() == TARBALL


def test_build_contains_docs_songs_and_sums(env):
    pkg = Path(build(env)["dir"])
    for name in ("README.md", "CHECKLIST.md", "INSTALL.md", "LIZENZEN-LIEDER.md", "SHA256SUMS"):
        assert (pkg / name).is_file()
    assert not (pkg / "CHECKLIST.md").read_text().startswith("---")
    songs = sorted(p.name for p in (pkg / "songs").iterdir())
    manifest = fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))
    assert len(songs) == len(manifest) + len(gatepkg.SYNTHETIC)
    for name in gatepkg.SYNTHETIC:
        assert (pkg / "songs" / name / f"{name}.txt").is_file()
        assert (pkg / "songs" / name / f"{name}.wav").is_file()
    for sid, s in manifest.items():
        assert any(n.startswith(sid) for n in songs)
        assert s["page"] in (pkg / "LIZENZEN-LIEDER.md").read_text()
    for line in (pkg / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        assert fetch.sha256_file(pkg / name) == digest


@pytest.mark.parametrize("index", range(3))
def test_synthetic_song_is_a_valid_full_length_classic_song(tmp_path, index):
    name = gatepkg.SYNTHETIC[index]
    gatepkg.write_synthetic_song(tmp_path / name, name, index)
    res = codec.parse((tmp_path / name / f"{name}.txt").read_bytes())
    assert res.status == "ok", res.reasons
    with wave.open(str(tmp_path / name / f"{name}.wav")) as w:
        assert w.getnframes() / w.getframerate() >= 60
    txt = (tmp_path / name / f"{name}.txt").read_text()
    assert txt.count("\n: ") >= 60 and f"#AUDIO:{name}.wav" in txt


def test_tar_holds_the_package_and_only_the_package(env):
    res = build(env)
    with tarfile.open(res["tar"]) as t:
        names = t.getnames()
    assert all(n.split("/")[0] == "gate-package-b416451" for n in names)
    assert "gate-package-b416451/PACKAGE.txt" in names
    assert res["tar_sha256"] == fetch.sha256_file(Path(res["tar"]))


def test_package_has_no_media_beyond_songs_and_no_corpus(env):
    pkg = Path(build(env)["dir"])
    media = {p.relative_to(pkg).parts[0] for p in pkg.rglob("*") if p.suffix in (".flac", ".wav")}
    assert media == {"songs"}
    assert not any("corpus" in str(p).lower() for p in pkg.rglob("*"))


@pytest.mark.parametrize(
    ("kw", "msg"),
    [
        ({"branch": "feature"}, "not main"),
        ({"conclusion": "failure"}, "did not succeed"),
        ({"sha_ok": False}, "checksum mismatch"),
        ({"artefacts": ("a", "b")}, "expected exactly one"),
    ],
)
def test_refuses_and_leaves_nothing(env, kw, msg):
    with pytest.raises(gatepkg.PackageError, match=msg):
        build(env, **kw)
    base = env[0] / "gate-package"
    assert not base.exists() or list(base.iterdir()) == []


def test_rebuild_replaces_the_old_package(env):
    first = build(env)
    second = build(env)
    assert first["dir"] == second["dir"]
    assert [p.name for p in Path(second["dir"]).parent.iterdir() if p.name.startswith(".")] == []


def test_main_needs_work_dir(monkeypatch, capsys):
    monkeypatch.delenv("USN_WORK_DIR", raising=False)
    assert gatepkg.main(["--run", "7"]) != 0
    assert "USN_WORK_DIR" in capsys.readouterr().out
