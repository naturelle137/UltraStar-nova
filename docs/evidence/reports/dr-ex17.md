---
id: dr-ex17-report
status: draft
traces: [WP-M2-06, DR-EX17, DR-TE16, DR-TV05, KPI-08, KPI-15, R-28]
---

# DR-EX17: platform automation feasibility

## Outcome

The hosted attempt was not permitted by CEO directive 11; hosted capabilities and cost are unknown. The local Gamescope/uinput fixture failed both before and after one targeted correction. It cannot yet provide the required local acceptance evidence. No KPI or maturity credit is claimed.

| Mechanism | Hosted runner | Local host, 2026-11-30 |
|---|---|---|
| Headless Gamescope | Not attempted; availability unknown. | Gamescope 3.17.0-ogc1+ initialized its headless backend and Intel UHD 630 Vulkan device in both runs; neither run established button delivery. |
| uinput controller | Not attempted; availability unknown. | Both runs created a device but SDL timed out finding it. The initial device lacked `ID_INPUT_JOYSTICK` and read access; the corrected device had both in a separate udev diagnostic, but the full fixture still timed out. |
| Cost | Not measured; no paid runner used. | No paid service used. |

The complete redacted [fixture logs](dr-ex17-host-logs.md) retain both failures. The runs used RC-SIM v0.1, 200% quota, 12 GiB cap, four ballast processes and Intel iGPU selection. Initial run: fixture exit 1, 23.777 s, non-scope host/group CPU 75.27%/78.13%; corrected run: exit 1, 24.029 s, 12.62%/28.23%. Both exceeded the 10% hygiene threshold, so neither is valid performance evidence. The fixture failure remains observed; CPU contention limits interpretation of the timeouts. The correction reproduces the existing slice-B gamepad capabilities and USB identifiers; its diagnostic showed `ID_INPUT_JOYSTICK=1` and a readable event device. No further correction was attempted.

The [Gamescope source](https://github.com/ValveSoftware/gamescope/blob/master/src/main.cpp) describes the headless backend; the [kernel uinput documentation](https://docs.kernel.org/input/uinput.html) describes virtual devices. GitHub documents [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).

## Decision input

- **DR-TE16:** keep the local scripted path as a provisional fallback; it is not yet proven operational. A policy-prevented hosted attempt is not evidence of missing hosted support. Keep `ci-ok` unchanged.
- **DR-TV05:** provisionally use the dev-PC branch of the conditional row for planning; this recommendation is not a decision. R-28 remains open.
- **Remaining:** diagnose SDL device enumeration inside Gamescope and rerun the [local job](../../../experiments/DR-EX17-ci-automation/README.md) with valid RC-SIM hygiene. The mechanism fixture does not exercise KPI-08/KPI-15 product flows or DR-IF10 instrumentation; those remain necessary for ML-E5-equivalent product evidence.
