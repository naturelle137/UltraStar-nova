# DR-EX17: hosted platform automation probe

| Field | Definition |
|---|---|
| Served capability | KPI-08/KPI-15 automation, DR-TE16. |
| Hypothesis | A hosted GitHub runner supports headless Gamescope and a uinput virtual controller. |
| Metric | Each mechanism succeeds on a hosted runner, with a log. |
| Decision rule | Both work: propose CI; otherwise define a local scripted run. |
| Timebox | One S research job; at most one CTO extension. |
| Stop | Runner lacks uinput or DRM. |
| Fallback | Scripted local dev-PC run, R-28. |

`./experiments/DR-EX17-ci-automation/probe.sh` records device access and attempts a headless Gamescope launch. It is a diagnostic, not a controller integration test: opening uinput does not create a device, and a zero Gamescope exit does not establish rendering or input delivery. Run only on an explicitly provisioned runner with Gamescope and Python 3; no privilege or permission changes are made. See the [report](../../docs/evidence/reports/dr-ex17.md) for the attempt and remaining work.
