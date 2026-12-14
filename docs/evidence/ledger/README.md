# docs/evidence/ledger/

See [../README.md](../README.md). Lyric-free content only; reference run ids from `USN_WORK_DIR/runs/` to protect them from `usn-work gc`.

Held-out ledger (KPI-G40, KPI-G41): `held-out.jsonl`, append-only, one JSON object per line, written by `usn-eval` (tools/README.md).

| `kind` | Fields |
|---|---|
| `entry` | `id` (HO-nnnn), `date`, `kpi`, `strand`, `milestone`, `method` (`name@version`), `purpose`, `metrics_md_version`, `split_version`, `approval` (null; cto note + reviewer approval reference for the 3rd and later entry per strand and milestone) |
| `run` | `entry`, `run_id` (one per entry; written when a `usn-eval run --split ho` starts) |
| `declaration` | `date`, `kpi`, `purpose` (use of DS-HO songs declared as no tuning use), `ref`, `split_version`; not an evaluation, not counted against the KPI-G41 cap |

An entry is committed before its run; a run without a matching unused entry is refused.
