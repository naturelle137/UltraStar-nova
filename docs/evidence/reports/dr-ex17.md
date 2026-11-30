---
id: dr-ex17-report
status: draft
traces: [WP-M2-06, DR-EX17, DR-TE16, DR-TV05, KPI-08, KPI-15, R-28]
---

# DR-EX17: platform automation feasibility

## Outcome

The hosted attempt was not permitted by CEO directive 11; hosted capabilities and cost are unknown. The local Gamescope/uinput job passes on the dev PC: 3 of 3 consecutive runs delivered `BTN_SOUTH` to the SDL fixture inside headless Gamescope (exit 0, 2026-11-30T08:46:49Z to 08:46:53Z). No KPI or maturity credit is claimed.

| Mechanism | Hosted runner | Local host, 2026-11-30 |
|---|---|---|
| Headless Gamescope | Not attempted; availability unknown. | Works: Gamescope 3.17.0-ogc1+ headless backend runs the fixture and exits cleanly. |
| uinput controller | Not attempted; availability unknown. | Works with an unmapped device ID (`1209:0001`); the button event arrives. |
| Cost | Not measured; no paid runner used. | No paid service used. |

Both earlier failures stay in the complete redacted [fixture logs](dr-ex17-host-logs.md). Cause of the first: the device lacked `ID_INPUT_JOYSTICK` and read access. Cause of the second: the corrected device used USB ID `045e:028e`, for which SDL reports `Xbox 360 Controller` instead of the uinput name, so the fixture's name comparison could never match; enumeration itself worked (observed with a debug print). The fix uses a pid.codes test ID that SDL does not map.

The two failing runs ran in RC-SIM v0.1 (non-scope host/group CPU 75.27%/78.13% and 12.62%/28.23%, limit 10%) and are not performance evidence. The passing runs are functional, outside RC-SIM, on a loaded host and on the default Vulkan device (AMD RX 6900 XT, not the iGPU); they carry no timing or performance claim.

The [Gamescope source](https://github.com/ValveSoftware/gamescope/blob/master/src/main.cpp) describes the headless backend; the [kernel uinput documentation](https://docs.kernel.org/input/uinput.html) describes virtual devices. GitHub documents [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).

## Decision input

- **DR-TE16:** use the local scripted path; its mechanisms are proven on the dev PC. A policy-prevented hosted attempt is not evidence of missing hosted support. Keep `ci-ok` unchanged.
- **DR-TV05:** provisionally use the dev-PC branch of the conditional row for planning; this recommendation is not a decision. R-28 remains open.
- **Limits:** the mechanism fixture does not exercise KPI-08/KPI-15 product flows or DR-IF10 instrumentation; those remain necessary for ML-E5-equivalent product evidence. A virtual pad for product tests must not rely on the uinput name when it uses a known USB ID.
