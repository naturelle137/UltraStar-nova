Screenshots of the Settings screen (1920x1080, synthetic devices): `product/tests/settings_probe.gd --usn-shots` under `gamescope --backend headless`.
- `settings-topics-*`, `settings-column-*`: topic list with the new topic "Own voice" and the Audio column with the new row "Output offset".
- `settings-own-voice-*`: the Playback topic with "Own voice" (slider step at song start) and "Voice sound" (preset).
Layout fit at 1280x800 and 1920x1080, de/en: `product/tests/test_settings.py::test_settings_fit_the_real_containers_at_both_window_sizes_and_locales`.
