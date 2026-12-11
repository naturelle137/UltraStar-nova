---
id: kpi-08-gamescope
status: draft
traces: [WP-M3-08, DR-M12, KPI-08, KPI-15, ML-C17, ML-C7, ML-C4, ML-D25, DR-EX17, DR-TE16, R-18, R-28]
---

# KPI-08: controller-only operation in nested Gamescope

## Outcome

All 17 catalogued flows pass full-screen at 1920x1080 with real uinput events, nested in a Wayland session (`--backend wayland`) and with the headless backend, at commit `ece2be5` (2026-12-10). Dev PC (SYS-02..06), Bazzite, kernel 7.3.5-ogc3.1.fc45, Gamescope 3.17.0-ogc1+, Godot 4.7.2. Functional evidence outside RC-SIM: no timing or performance claim; not the NUC, not gaming mode.

Job (DR-TE16; command and prerequisites: [product/README.md](../../../product/README.md) §Controller operation): `uv run --project tools --locked python product/tests/kpi08.py [--headless]`. Input is only the virtual pad (Xbox 360 USB id and layout); the control interface reads state and never acts; songs, microphone, device list and home folder are generated. `scripts/check.sh` needs no uinput: it runs `product/tests/test_controller.py` and the existing joypad probes headless.

## Flows

| Flow | Controller path checked | Result |
|---|---|---|
| start | start screen → menu | pass |
| setup | mode, player count, name wheel, continue, LT back to setup, L3 next singer | pass |
| library | first run: choose the song folder; move, page, sort, rescan | pass |
| search | on-screen keyboard: open, type, close, clear | pass |
| filter | R3: set and remove a filter | pass |
| sing | song to result and back; duet voice choice and cancel | pass |
| pause | Start and B pause and resume; restart | pass |
| abort | abort from the pause menu, sing again | pass |
| result | leave by item and by cancel; next song | pass |
| name-entry | type and store a name (Open Mic) | pass |
| highscores | stored list shown after a game restart | pass |
| settings | every entry; open and cancel the folder choice | pass |
| calibration | propose and accept (120 ms synthetic delay); fail, retry, cancel | pass |
| devices | choose microphone and output (injected list) | pass |
| disconnect | pad removed while singing → pause; new pad resumes and aborts | pass |
| errors | missing audio, invalid song, unavailable microphone: stay on the list or dismiss the message | pass |
| exit | menu → quit, exit code 0 | pass |

## First run (unchanged product)

All 17 flows failed: the window stayed 1600x900 (GS-01). With only the full-screen check relaxed all 17 failed again: confirm did nothing (CT-01), because the flight pedals of the dev PC hold joypad device 0.

## Issue catalogue

| ID | Origin | Issue | State |
|---|---|---|---|
| GS-01 | Gamescope | The windowed game (1600x900) does not cover the output. | fixed: full-screen mode when `GAMESCOPE_WAYLAND_DISPLAY` is set |
| GS-02 | Gamescope | No full-screen window state is reported back (the window mode stays windowed). | open, harmless: the suite checks window size = screen size = 1920x1080 |
| GS-03 | Gamescope (by inspection, not run) | The song folder was chosen in a desktop file dialog: no controller operation, no desktop under Gamescope (OA-02). | fixed: in-game folder choice |
| CT-01 | product | Added button actions (confirm, cancel, search, pause and others) listened to joypad device 0 only. | fixed: every device |
| CT-02 | product (by inspection) | A lost controller did not pause the song. | fixed: pause; any controller resumes |

Limits: a physical controller, Steam Input, hotplug of real USB/Bluetooth pads and the NUC's gaming mode are not exercised (owner checks OA-02..OA-04). R-28 stays open: the job is local, not CI.

## Proposed levels (credit under GOV-RV3)

| Level | Evidence | Proposal |
|---|---|---|
| ML-C17 L1 | Full-screen in nested Gamescope with controller input: this report. | credit |
| ML-C17 L2 | Scripted checklist over every flow (§Flows); Gamescope issues catalogued. | credit |
| ML-C17 L3 | Input mapping and full-screen integrated; CI input-mapping tests (`test_controller.py`, joypad probes). The launch entry is missing (WP-M3-10). | credit when WP-M3-10 delivers the launch entry |
| ML-C7 L3 | Find and start a song in the game flow with controller-navigable lists (library, search, filter). | evidence recorded; credit only after ML-C7 L1 and L2 (WP-M3-07, ML-R1) |
| ML-C4 L3:full | Select → sing → result with German strings, persisted highscores, pause and abort (flows above); CI UI tests `test_gameflow.py`, `test_highscores.py`, `test_pause.py`. | credit |
