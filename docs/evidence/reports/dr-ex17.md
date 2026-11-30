---
id: dr-ex17-report
status: draft
traces: [WP-M2-06, DR-EX17, DR-TE16, DR-TV05, KPI-08, KPI-15, R-28]
---

# DR-EX17: platform automation feasibility

## Executive summary

Ein lokaler Host-Probelauf öffnete `/dev/uinput` und startete Gamescope mit Headless-Backend. Der geforderte Lauf auf einem gehosteten Runner und ein vollständiger Controller-Ablauf fehlen; die CI-Eignung ist daher nicht entschieden. Empfehlung: DR-TE16 offen halten und den Runner-Versuch sowie den lokalen Ende-zu-Ende-Ersatz nachholen; `ci-ok` unverändert lassen.

## Evidence and limits

| Mechanism | Hosted runner | Local host diagnostic, 2026-11-30 |
|---|---|---|
| Headless Gamescope | Not attempted. The existing CI executes only its configured checks; the job is not permitted to change CI or introduce another automation worker. No runner log establishes availability or absence. | Gamescope 3.17.0-ogc1+, Linux 7.3.4-ogc10.1.fc45.x86_64, AMD Radeon RX 6900 XT: `Creating headless backend`, `Starting headless backend`, `Primary child shut down!`, exit 0 for `/bin/true`. No rendered frame or nested desktop was checked. |
| uinput controller | Not attempted; no runner evidence of availability or absence. | `/dev/uinput` opened for writing as the user. No virtual controller was created, and no event was sent or received. |
| Cost | Public repository; actual hosted attempt and usage were not measured. GPU-powered larger runners have separately published rates; no paid runner was used. | No paid service used. |

Reproduce the diagnostic with [probe.sh](../../../experiments/DR-EX17-ci-automation/probe.sh) on the host; it is not an acceptance test. The Gamescope [upstream source](https://github.com/ValveSoftware/gamescope/blob/master/src/main.cpp) identifies `headless` as a backend without a window or DRM output; that does not prove the absence of a Vulkan-device requirement. The [Linux kernel uinput documentation](https://docs.kernel.org/input/uinput.html) describes virtual-device creation and event emission, beyond opening the device. GitHub documents [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing), including separately priced GPU runners.

## Decision input and remaining work

- **DR-TE16:** no positive or negative hosted result; defer a CI-versus-local recommendation until the experiment is run. No claim of KPI-08/KPI-15 coverage or ML-E5 equivalence follows from this probe.
- **DR-TV05:** its conditional CI-or-dev-PC location remains unresolved. R-28 remains open. A negative hosted result requires a runnable local nested Gamescope job that creates a virtual controller, sends events, checks receipt and drives the actual fixture flows with retained pass/fail evidence. The present diagnostic does not meet that requirement.
- The product flow and its DR-IF10 instrumentation are not yet available in this increment; eventual KPI evidence must include the catalogued controller-only flows and KPI-15 state and error paths, not just device availability.
