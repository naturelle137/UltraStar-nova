---
id: kpi-09-en
status: evidence
---

# KPI-09 English: every screen fits and reads in both locales (WP-M5-05)

Offline on RC-DEV; no RC-SIM claim. ML-C22 L5:en is not credited (owner acceptance OA-11, M5-C04).

## Method

- `product/tests/test_screens.py` runs the real main scene through `product/tests/screens_probe.gd` in `de` and `en` at 1280x800 and 1920x1080 (real containers, no size override) with synthetic songs, one of them with a 100-character title and a 70-character artist.
- At each stop every text drawn through `Komet.draw` and every `Label` is checked: cut off by its width or line count, outside the window, smallest font size. Pass: fits, minimum >= 22 px (the Settings probe minimum).
- The same walk at 640x400 real pixels must report cut texts (the check is shown to fail).
- Scores, percentages, dates and durations on the screens equal the `tests/conformance/i18n-format` reference in both locales (`usn.i18nconf`).
- `product/tests/test_catalogue.py`: equal key sets, no untranslated key, no German word (list generated from the German values) in the English catalogue.
- Screenshots: `product/tests/screens_shots.py OUTDIR` (gamescope headless), one PNG per stop, locale and size.

## Screen table

| Screen | de 1280x800 | de 1920x1080 | en 1280x800 | en 1920x1080 |
|---|---|---|---|---|
| start | fits 28 px | fits 28 px | fits 28 px | fits 28 px |
| menu | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| settings | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| settings-general | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| settings-songs | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| folder-picker | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| usdb-account | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| storage-free-space | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| settings-audio | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| calibration | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-running | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-proposed | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-failed-too_few | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-failed-ambiguous_period | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-failed-clock_jump | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-failed-too_scattered | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-failed-no-microphone | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-failed-no-audio | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| calibration-failed-out-of-range | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| settings-playback | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| settings-display | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| players | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| songs | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| row-preparing | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| row-queued | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| row-invalid | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| row-invalid-long | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| row-auto | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| row-auto-reduced | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| row-auto-wordless | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| sweep-row-reasons | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| sweep-notices | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| sweep-list-states | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| filter-facets | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| filter-values | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| filter-value-on | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| songs-filtered | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| songs-no-match-filter | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| songs-no-match-search | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| play | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| pause | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| result | fits 22 px | fits 22 px | fits 22 px | fits 22 px |
| players-open-mic | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| result-name-entry | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| result-name-typed | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| party-setup | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| party-next | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| party-setup-resume | fits 23 px | fits 23 px | fits 23 px | fits 23 px |
| party-standings | fits 22 px | fits 22 px | fits 23 px | fits 23 px |
| party-podium | fits 23 px | fits 23 px | fits 23 px | fits 23 px |

## Defects found and fixed

| Screen | Defect | Fix |
|---|---|---|
| play, pause | "Title · Artist" of a long song cut off at half the width | `Komet.fit_lines`: shrinks to 22 px, then wraps upward onto a second line above the singer badge |
| result, result-name-entry, result-name-typed | Long artist cut off; long title drawn past the card edge without a width (not recorded by the probe before) | Title up to three lines, artist up to two, both down to 22 px; caption, score and tiles move down by the extra lines |
| all screens | Numbers, dates and durations formatted without the locale | `ui/fmt.gd` used by every screen that shows them |
| catalogue | Wording of the English keys of WP-M4-06..08 and the readiness catalogue (DR-IF15) reviewed once as a whole | Corrections in `i18n/en.po` and `i18n/de.po`; key sets unchanged |

## Screens not reached by a script (owner check OA-11)

1. Boot error screen when `libusn_gdext.so` cannot be loaded.
2. USDB account results that need a Secret Service: stored, removed, refused.
3. Device notices: chosen microphone or sound output not available at start.
4. Highscore file damaged (copy kept) and not replaceable.
5. Free-space dialog with a removal plan and its result (the walk reaches the dialog with nothing to remove).
6. Correction path export result (exported, export not possible).
7. Video format not supported notice on the song list.

## Residuals

- None open from the walk. Strings that WP-M5-02..04 add are covered by the same gate when they land.
