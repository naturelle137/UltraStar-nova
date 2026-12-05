# docs/evidence/reports/

See [../README.md](../README.md). Lyric-free content only; reference run ids from `USN_WORK_DIR/runs/` to protect them from `usn-work gc`.

## RC-SIM records with double-subtracted scope CPU

Affects `rcsim.json` written by a `usn-rcsim` checkout without the #384 fix: harness CPU included the scope tree, so `hygiene.host_nonscope_pct` reads too low by up to the scope share `s = 100 × scope.cpu_usage_s / (hygiene.host_cpus × wall_s)` (≤ about 10 points at quota 200 % on 20 CPUs). `group_nonscope_pct` is unaffected; the limit (metrics.md §2.2) is unchanged.

Re-check of a preserved record: recorded > 0 → true figure = recorded + `s`; recorded 0.0 → true figure in [0, `s`]. A `valid` record stays valid only if the true figure is ≤ 10 %. Without the record `s` is unknown, so a `valid` verdict is unconfirmed and the run must be re-measured.

| Report | Use of the host figure | Status |
|---|---|---|
| [rc-sim-v0.1-sanity](rc-sim-v0.1-sanity.md) | counted valid runs, KPI-11 (a) and (d) | **re-check**: records of the cited 06:54 run ids are not preserved. Preserved earlier records include tool-valid `chk-a-pid-20261130T053210` (corrected 10.9 %) and `chk-d-single_thread-ballast-20261130T053218` (10.3 %), both over the limit; the report does not say whether they are counted. KPI-11 (a), (d) of profile 0.1.2: [rc-sim-v0.1-reproducibility](rc-sim-v0.1-reproducibility.md) §8 |
| [rc-sim-v0.1.1-ballast](rc-sim-v0.1.1-ballast.md) | counted valid runs, KPI-11 (d); highest recorded host figure 9.4 % | **re-check**: records unavailable, re-measure |
| [dr-ex04-part1](dr-ex04-part1.md) | CPU-share results rest on `v6` runs (with the fix); tool-valid `-v1-*` (3), `-v2-*` (15) and `-v4-*` (15) runs; invalid runs | results unaffected. `v1`: unconfirmed (records not preserved), not used. `v2`, `v4`: verdicts hold (corrected host figure ≤ 9.95 %). Invalid runs: verdicts hold |
| [wp-m1-52-integration](wp-m1-52-integration.md) | invalid runs of §3.2 (correction applied there) and §3.4; §3.1 and §3.3 records carry the fix | verdicts hold |
| [dr-ex02-slice-a](dr-ex02-slice-a.md), [dr-ex02-slice-b](dr-ex02-slice-b.md), [dr-ex17](dr-ex17.md), [rc-sim-v0.1-reproducibility](rc-sim-v0.1-reproducibility.md) §5 | invalid runs only | verdicts hold (recorded host figures are lower bounds) |
