# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn import flow, settings

FAKE = [sys.executable, "-m", "usn.flow", "--fake"]


def test_suite_passes():
    assert flow.run(FAKE)["ok"]


@pytest.mark.parametrize("fault", ["stuck_screen", "lost_input", "crash", "wrong_state", "hang"])
def test_faults_fail_named_cases(fault):
    report = flow.run([*FAKE, "--fault", fault], timeout=0.2 if fault == "hang" else 5)
    assert not report["ok"]
    assert "select-sing-result-next" in report["failures"]
    if fault == "hang":
        assert set(report["failures"].values()) == {"timeout"}


def test_unsupported_command_is_reported():
    p = subprocess.run(
        FAKE,
        input=json.dumps(flow.request("teleport")) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    response = json.loads(p.stdout)
    assert response["ok"] is False and "unsupported" in response["error"]


def test_runner_rejects_unsupported_command():
    report = flow.run(
        [
            sys.executable,
            "-c",
            'import sys,json; [print(json.dumps({"version":"0","ok":False,'
            '"error":"unsupported"})) for line in sys.stdin]',
        ]
    )
    assert not report["ok"] and "unsupported" in report["failures"]["select-sing-result-next"]


def test_suite_sets_only_settings_of_the_contract(tmp_path):
    changes = [
        {req["key"]: req["value"]}
        for steps in flow.cases().values()
        for req, _ in steps
        if req["op"] == "settings"
    ]
    assert changes
    for change in changes:
        assert set(change) <= set(settings.DEFAULTS)
        assert settings.SettingsStore(tmp_path / "settings.json").save(change) == "OK"
