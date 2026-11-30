# DR-EX17: platform automation probe

| Field | Definition |
|---|---|
| Served capability | KPI-08/KPI-15 automation, DR-TE16. |
| Hypothesis | A hosted GitHub runner supports headless Gamescope and a uinput virtual controller. |
| Metric | Each mechanism succeeds on a hosted runner, with a log. |
| Decision rule | Both work: propose CI; otherwise define a local scripted run. |
| Timebox | One S research job; at most one CTO extension. |
| Stop | Runner lacks uinput or DRM. |
| Fallback | Scripted local dev-PC run, R-28. |

Run on the host with Python 3, Gamescope, SDL2 and write access to `/dev/uinput` and read access to the newly created event device. Do not modify device permissions or run concurrently with measured slice runs. Set `USN_WORK_DIR` to an existing writable directory outside the repository, then run `./experiments/DR-EX17-ci-automation/local-job.sh`. It creates a unique evidence directory there with `run.log` and a fixture result. The job starts Gamescope headless with an SDL window and virtual gamepad, sends a button and requires the fixture's receipt marker as well as a successful process exit. A timeout, missing device, absent receipt or process error fails the job; no privileges are changed. `probe.sh` is only a preliminary device/backend diagnostic. See the [report](../../docs/evidence/reports/dr-ex17.md) for evidence and limits.
