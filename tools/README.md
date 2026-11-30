# tools/ — UltraStar nova Python tooling

One uv project (DR-DX03, ADR-0020). CPython 3.13 pinned in `.python-version`: newest series with wheels for the indicative F3 candidates (TCN-05..10, to be re-verified by their WPs); bump with `uv lock` in the same PR. Host uv only, no system packages (ADR-0021). Commands: non-interactive, exit code + one-line JSON on stdout (DR-DX08).

| Command | Purpose |
|---|---|
| `uv sync --project tools` | create env from `uv.lock` |
| `uv run --project tools usn-version` | one-line JSON tool/Python version |
| `uv run --project tools usn-licence-check` | fail on NC/ND/unknown/proprietary licence in `uv.lock`; exceptions in `licence-allowlist.toml` (reason required, ADR-0027 (b)) |
| `uv run --project tools ruff check tools` / `ruff format --check tools` | lint / format |
| `uv run --project tools pytest` | tests (no network) |
| `scripts/check.sh` | full gate incl. step (f) tools |

`licence-fixtures/` holds a negative test lockfile (fake NC package), not a dependency.
