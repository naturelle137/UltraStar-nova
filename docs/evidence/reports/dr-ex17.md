---
id: dr-ex17-report
status: draft
traces: [WP-M2-06, DR-EX17, DR-TE16, DR-TV05, KPI-08, KPI-15, R-28]
---

# DR-EX17: platform automation feasibility

## Executive summary

Ein früherer Host-Probelauf öffnete `/dev/uinput` und startete Gamescope headless. Ein gehosteter Test wurde nicht gestartet: CEO-Direktive 11 untersagt CI-Änderungen. Die Fähigkeiten des gehosteten Runners sind daher unbekannt. Der lokale Ersatz ist als Skript vorbereitet; sein Ergebnis und seine Eignung für KPI-08/KPI-15 müssen durch einen vollständigen Lauf belegt werden. Empfehlung: DR-TE16 vorläufig auf den lokalen Pfad ausrichten und `ci-ok` unverändert lassen.

## Evidence and limits

| Mechanism | Hosted runner | Local host diagnostic, 2026-11-30 |
|---|---|---|
| Headless Gamescope | Not attempted: directive 11 reserves CI changes to the CEO and approved maintainers. No runner log establishes availability or absence. | Gamescope 3.17.0-ogc1+, Linux 7.3.4-ogc10.1.fc45.x86_64, AMD Radeon RX 6900 XT: headless backend started and `/bin/true` exited 0. A rendered frame was not checked. |
| uinput controller | Not attempted for the same reason; availability is unknown. | `/dev/uinput` opened for writing. This diagnostic did not create a virtual controller or send an event. |
| Cost | No hosted attempt or usage measured; no paid runner used. | No paid service used. |

The [Gamescope source](https://github.com/ValveSoftware/gamescope/blob/master/src/main.cpp) identifies `headless` as a backend without a window or DRM output, not as proof that no Vulkan device is required. The [kernel uinput documentation](https://docs.kernel.org/input/uinput.html) describes virtual-device creation and event emission. GitHub documents [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing), including separately priced GPU runners.

The local full run was deferred because the host was running RC-SIM measurements for issue #16. The definition is unverified; no local controller-delivery result is claimed.

## Decision input

- **DR-TE16:** recommend the local scripted path as the operational fallback until a permitted hosted run demonstrates both mechanisms. A policy-prevented attempt is not evidence that hosted support is absent. No maturity credit or KPI coverage is claimed.
- **DR-TV05:** for planning, use the dev-PC branch of the conditional row until a positive hosted result; this recommendation does not change the proposal into a decision. R-28 remains open.
- [Local job](../../../experiments/DR-EX17-ci-automation/README.md) creates a virtual gamepad and runs an SDL fixture inside headless Gamescope; the fixture must independently record receipt of the button. The job retains its exit verdict and log. This is a mechanism test, not the still-unavailable product's KPI-08 controller-only flows or KPI-15 state and error paths. Those flows and DR-IF10 instrumentation must be added before claiming ML-E5-equivalent product evidence.
