# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Run every conformance suite against the Rust core with one command (ADR-0020, DR-TV02,
DR-TV03, R-27, ADR-0028). Standard library only.

  python product/core/conformance.py [--skip-build]

Builds every crate that has a suite with ``cargo build --locked`` into ``$USN_WORK_DIR`` (one
shared target directory; the suite crates of a workspace root ``product/Cargo.toml`` in one
build, otherwise each crate through its own manifest and lock file), writes a ``usn.confall`` config next to it
(library suite: generated DS-LIB-SCALE input, 500 songs, synthetic, no corpus) and prints the
report of ``python -m usn.confall run``. A suite without a crate is ``missing`` and named by
the report; a crate that does not build makes its suite ``crash``, never stopping the others.
Exit code: that of ``usn.confall run`` (0 all pass, 1 failing, 2 missing or unusable); 2 when the
environment (USN_WORK_DIR, cargo) is unusable. No measured run, no maturity credit.

A new crate is picked up by one ``SUITE_CRATES`` entry.
"""

import argparse
import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRODUCT_DIR = REPO_ROOT / "product"
CRATES_DIR = PRODUCT_DIR / "core" / "crates"
WORK_SUBDIR = "rust-conformance"
LIBRARY_SIZE = 500
TIMEOUT_S = 1800

# suite name (usn.confall.SUITES) -> (crate directory, arguments after the binary).
# The binary is ``usn-<crate directory>`` (Cargo [[bin]] name).
SUITE_CRATES: dict[str, tuple[str, tuple[str, ...]]] = {
    "assembly": ("assembly", ()),
    "audio-trace": ("audiotrace", ()),
    "browse": ("browse", ()),
    "codec": ("codec", ()),
    "collections": ("collections", ()),
    "corrections": ("corrections", ()),
    "eventlog-cases": ("eventlog", ()),
    "frames-cases": ("pitch", ("--ops",)),
    "highscores": ("highscores", ()),
    "i18n-format": ("i18n", ()),
    "latcal": ("latcal", ()),
    "library": ("library", ()),
    "present-trace": ("presenttrace", ()),
    "readiness": ("readiness", ()),
    "scoring": ("scoring", ("--rules", "0")),
    "scoring-v1": ("scoring", ("--rules", "1")),
    "song-model-cases": ("songmodel", ()),
}


def work_dir(env: dict[str, str] | None = None) -> Path:
    raw = (os.environ if env is None else env).get("USN_WORK_DIR", "").strip()
    p = Path(raw).expanduser()
    if not raw or not p.is_absolute():
        raise ValueError("USN_WORK_DIR must be set to an absolute path")
    p = p.resolve()
    if p.is_relative_to(REPO_ROOT) or ".hq-worktrees" in p.parts:
        raise ValueError("USN_WORK_DIR must lie outside the repository")
    return p


def crates(crates_dir: Path = CRATES_DIR) -> dict[str, str]:
    """Suites whose crate exists: {suite: crate directory name}."""
    return {
        s: c
        for s, (c, _) in SUITE_CRATES.items()
        if (crates_dir / c / "Cargo.toml").is_file()
    }


def build(
    target: Path, crates_dir: Path = CRATES_DIR, product: Path = PRODUCT_DIR
) -> dict[str, str]:
    """Build all crates with a suite; return {crate: error tail} for the ones that failed."""
    env = {**os.environ, "CARGO_TARGET_DIR": str(target)}
    failed: dict[str, str] = {}
    if (product / "Cargo.toml").is_file():
        # Workspace root: one build of the suite crates only. usn-gdext needs system audio
        # libraries that the conformance run does not use.
        names = sorted(set(crates(crates_dir).values()))
        packages = [a for c in names for a in ("-p", f"usn-{c}")]
        p = _cargo([*packages, "--manifest-path", str(product / "Cargo.toml")], env)
        if p.returncode:
            failed = dict.fromkeys(names, p.stderr[-500:])
        return failed
    for crate in sorted(set(crates(crates_dir).values())):
        p = _cargo(["--manifest-path", str(crates_dir / crate / "Cargo.toml")], env)
        if p.returncode:
            failed[crate] = p.stderr[-500:]
    return failed


def _cargo(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["cargo", "build", "--locked", *args],
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def make_config(
    target: Path, scale: Path, queries: Path, present: dict[str, str] | None = None
) -> dict:
    """The ``usn.confall`` config: one command per suite that has a crate (no cargo needed)."""
    present = crates() if present is None else present
    suites: dict[str, object] = {}
    for suite, crate in sorted(present.items()):
        argv = [str(target / "debug" / f"usn-{crate}"), *SUITE_CRATES[suite][1]]
        impl = " ".join(shlex.quote(a) for a in argv)
        if suite == "library":
            suites[suite] = {
                "impl": impl,
                "args": ["--library", str(scale), "--queries", str(queries)],
            }
        else:
            suites[suite] = impl
    return {"suites": suites, "timeout_s": TIMEOUT_S}


def tools_python() -> list[str]:
    """Interpreter command that can import ``usn`` (current one, else through uv)."""
    if importlib.util.find_spec("usn") is not None:
        return [sys.executable]
    if shutil.which("uv"):
        return ["uv", "run", "--project", str(REPO_ROOT / "tools"), "python"]
    return [sys.executable]  # PYTHONPATH fallback set by the caller


def _tools_env() -> dict[str, str]:
    env = dict(os.environ)
    if importlib.util.find_spec("usn") is None and not shutil.which("uv"):
        env["PYTHONPATH"] = os.pathsep.join(
            [str(REPO_ROOT / "tools" / "src"), env.get("PYTHONPATH", "")]
        ).rstrip(os.pathsep)
    return env


def generate_library_input(out: Path) -> tuple[Path, Path]:
    """DS-LIB-SCALE library and DS-Q query set under ``out`` (synthetic; reused if present)."""
    scale, queries = out / "scale", out / "queries.json"
    if not (scale / "library.json").is_file() or not queries.is_file():
        shutil.rmtree(scale, ignore_errors=True)
        py = tools_python()
        for args in (
            ["library-scale", "--size", str(LIBRARY_SIZE), "--out", str(scale)],
            ["queries", "--library", str(scale), "--out", str(queries)],
        ):
            subprocess.run(
                [*py, "-m", "usn.fixtures", *args],
                check=True,
                stdout=subprocess.DEVNULL,
                env=_tools_env(),
            )
    return scale, queries


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="conformance.py", description=__doc__.split("\n")[0]
    )
    ap.add_argument(
        "--skip-build", action="store_true", help="reuse the binaries of the last build"
    )
    a = ap.parse_args(argv)
    try:
        out = work_dir() / WORK_SUBDIR
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not a.skip_build and not shutil.which("cargo"):
        print(
            "error: cargo not found (run inside the toolbox usn-dev)", file=sys.stderr
        )
        return 2
    out.mkdir(parents=True, exist_ok=True)
    target = out / "target"
    failed = {} if a.skip_build else build(target)
    for crate, tail in sorted(failed.items()):
        print(f"build failed: {crate}\n{tail}", file=sys.stderr)
    try:
        scale, queries = generate_library_input(out)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"error: cannot generate the library input: {e}", file=sys.stderr)
        return 2
    config = out / "confall.json"
    config.write_text(json.dumps(make_config(target, scale, queries), indent=2) + "\n")
    p = subprocess.run(
        [*tools_python(), "-m", "usn.confall", "run", "--config", str(config)],
        check=False,
        env=_tools_env(),
    )
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
