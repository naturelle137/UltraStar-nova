# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import sys
import textwrap

import pytest

from usn import confall
from usn.confall import SCHEMA_ONLY, SUITES, Suite


def test_every_directory_is_registered_or_schema_only():
    assert confall.unregistered() == []
    dirs = set(confall.discover())
    assert {s.directory for s in SUITES.values()} <= dirs
    assert set(SCHEMA_ONLY) <= dirs
    assert not {s.directory for s in SUITES.values()} & set(SCHEMA_ONLY)
    assert all(reason.strip() for reason in SCHEMA_ONLY.values())


def test_unregistered_directory_is_found(tmp_path):
    (tmp_path / "codec").mkdir()
    (tmp_path / "newsuite").mkdir()
    (tmp_path / "file.md").write_text("x")
    assert confall.unregistered(tmp_path) == ["newsuite"]


def test_readme_names_every_suite():
    text = (confall.CONF_DIR / "README.md").read_text(encoding="utf-8")
    for name, s in SUITES.items():
        line = next((ln for ln in text.splitlines() if f"`{s.directory}/`" in ln), "")
        assert s.contract in line, name
        assert "usn." in line, name


def test_list(capsys):
    assert confall.main(["list"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert set(out["suites"]) == set(SUITES)
    assert out["unregistered"] == []
    assert out["suites"]["library"]["reference"] is False


def test_reference_passes_every_suite(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    assert confall.main(["reference"]) == 0
    out = json.loads(capsys.readouterr().out)
    status = {n: r["status"] for n, r in out["suites"].items()}
    assert status.pop("library") == "skipped"
    assert set(status.values()) == {"pass"}
    assert out["failing"] == [] and out["missing"] == []
    assert list(tmp_path.iterdir()) == []


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """Replace the registry by suites whose runner is a tiny script."""

    def make(name, body):
        script = tmp_path / f"{name}.py"
        script.write_text(textwrap.dedent(body))
        return Suite(name, (sys.executable, str(script)), None)

    suites = {
        "ok": make("ok", "import sys\nsys.exit(0)"),
        "fail": make("fail", "import sys\nprint('{\"ok\": false}')\nsys.exit(1)"),
        "crash": make("crash", "raise SystemExit(2)"),
        "trace": make("trace", "raise RuntimeError('x')"),
        "hang": make("hang", "import time\ntime.sleep(60)"),
        "gone": Suite("gone", (str(tmp_path / "does-not-exist"),), None),
        "late": make("late", "import sys\nsys.exit(0)"),
    }
    monkeypatch.setattr(confall, "SUITES", suites)
    return tmp_path


def write_config(path, suites, **extra):
    cfg = path / "cfg.json"
    cfg.write_text(json.dumps({"suites": suites, **extra}))
    return cfg


def test_isolation_and_status(fake, capsys):
    cfg = write_config(
        fake,
        {n: "cmd" for n in ("ok", "fail", "crash", "trace", "hang", "gone")},
        timeout_s=1,
    )
    assert confall.main(["run", "--config", str(cfg)]) == 1
    out = json.loads(capsys.readouterr().out)
    status = {n: r["status"] for n, r in out["suites"].items()}
    assert status == {
        "ok": "pass",
        "fail": "fail",
        "crash": "crash",
        "trace": "crash",
        "hang": "timeout",
        "gone": "crash",
        "late": "missing",
    }
    assert out["suites"]["fail"]["report"] == {"ok": False}
    assert out["implemented"] == ["fail", "ok"]
    assert out["missing"] == ["late"]
    assert out["failing"] == ["crash", "fail", "gone", "hang", "trace"]


def test_missing_only_exits_2_and_all_present_exits_0(fake, capsys):
    cfg = write_config(fake, {"ok": "cmd"})
    assert confall.main(["run", "--config", str(cfg)]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["failing"] == [] and "late" in out["missing"]
    cfg = write_config(fake, {"ok": "c", "late": {"impl": "c", "args": ["--x"]}})
    for s in ("fail", "crash", "trace", "hang", "gone"):
        confall.SUITES.pop(s)
    assert confall.main(["run", "--config", str(cfg)]) == 0


def test_run_passes_impl_and_args(tmp_path, monkeypatch, capsys):
    script = tmp_path / "echo.py"
    script.write_text(
        "import sys\nsys.exit(0 if sys.argv[1:] == ['--impl', 'a b', '--lib', 'L'] else 1)"
    )
    monkeypatch.setattr(confall, "SUITES", {"s": Suite("s", (sys.executable, str(script)), None)})
    cfg = write_config(tmp_path, {"s": {"impl": "a b", "args": ["--lib", "L"]}})
    assert confall.main(["run", "--config", str(cfg)]) == 0


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "[]",
        '{"suites": {"nope": "cmd"}}',
        '{"suites": {"codec": ""}}',
        '{"suites": {"codec": {"impl": "c", "args": [1]}}}',
        '{"suites": {}, "timeout_s": 0}',
    ],
)
def test_bad_config_exits_2(tmp_path, capsys, content):
    cfg = tmp_path / "c.json"
    cfg.write_text(content)
    assert confall.main(["run", "--config", str(cfg)]) == 2
    assert "error" in json.loads(capsys.readouterr().out)
    assert confall.main(["run", "--config", str(tmp_path / "none.json")]) == 2


def test_real_codec_reference_through_config(tmp_path, capsys):
    cfg = write_config(tmp_path, {"codec": f"{sys.executable} -m usn.codec"})
    assert confall.main(["run", "--config", str(cfg)]) == 2  # others missing, codec passes
    out = json.loads(capsys.readouterr().out)
    assert out["suites"]["codec"]["status"] == "pass"
    assert out["failing"] == []
