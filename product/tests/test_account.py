# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The USDB account entry in Settings (#612, PFS-51): enter user and password (masked), store,
replace and forget by keyboard and controller events; the status is shown, also without a Secret
Service or a worker; the password goes to the worker on standard input only and is in no settings
file, event log or output. The worker is a stand-in script that keeps the account in a file; no
network, no real account (the live USDB login stays unchecked, the parser is fixture-tested).
"""

import json
import os
import stat
import subprocess

from test_headless import PROJECT, built, godot  # noqa: F401  (built = fixture)

PROBE = PROJECT.parent / "tests" / "account_probe.gd"
STAND_IN = """#!/bin/sh
# stand-in for `usn-prep usdb-account`: the account lives in $ACCOUNT_STORE, argv goes to $ACCOUNT_ARGV
echo "$@" >> "$ACCOUNT_ARGV"
[ "$1" = usdb-account ] || exit 3
case "$2" in
  set) { echo "$3"; cat; } > "$ACCOUNT_STORE" ;;
  status) if [ -n "$NO_SERVICE" ]; then echo "no secret service";
          elif [ -f "$ACCOUNT_STORE" ]; then echo "store: $(head -n1 "$ACCOUNT_STORE")"; else echo "no account"; fi ;;
  forget) rm -f "$ACCOUNT_STORE" ;;
  *) exit 2 ;;
esac
"""


def probe(tmp_path, *extra, worker=True, no_service=False, window=False):
    script = tmp_path / "usn-prep"
    script.write_text(STAND_IN)
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    env = dict(os.environ, ACCOUNT_STORE=str(tmp_path / "account"), ACCOUNT_ARGV=str(tmp_path / "argv"))
    env.pop("USN_USDB_USER", None)
    env["USN_PREP_CMD"] = str(script) if worker else str(tmp_path / "missing" / "usn-prep")
    if no_service:
        env["NO_SERVICE"] = "1"
    args = [godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}", *extra]
    if not window:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=180, env=env)
    line = next((x for x in r.stdout.splitlines() if x.startswith("ACCOUNT ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[8:]), r.stdout + r.stderr


def test_entry_store_replace_and_forget_with_the_password_on_stdin_only(tmp_path):
    out, text = probe(tmp_path)
    en, de = out["en"], out["de"]
    assert (en["row"], de["row"]) == ("not stored", "nicht gespeichert")
    # the dialog replaces the settings column, and says where the account stands
    assert en["opened"]["visible"] and not en["opened"]["column_visible"]
    assert en["opened"]["status"] == "Not stored: USDB is skipped"
    assert en["opened"]["rows"][:2] == ["User: ", "Password: "]
    # typed keys fill the user; the password is masked, only the character in hand shows
    assert en["typing_user"]["editing"] == 0 and en["typing_user"]["rows"][0] == "User: me_"
    assert en["typing_password"]["editing"] == 1 and en["typing_password"]["rows"][1] == "Password: •?_"
    assert en["typing_user"]["hints"] != en["opened"]["hints"]
    # store: shown as stored; the password field is emptied, the worker got it on stdin
    assert en["saved"]["result"] == "Stored" and en["saved"]["status"] == "Stored in the Secret Service for me"
    assert en["saved"]["rows"][1] == "Password: "
    argv = (tmp_path / "argv").read_text()
    assert "usdb-account set me" in argv and "b?" not in argv  # never on a command line
    # replace with another user and password, forget, and an empty store attempt is refused visibly
    assert en["replaced"]["status"] == "Stored in the Secret Service for me2"
    assert en["forgotten"]["result"] == "Removed" and en["forgotten"]["status"] == "Not stored: USDB is skipped"
    assert not (tmp_path / "account").exists()
    assert en["incomplete"]["result"] == "Enter user and password"
    assert en["closed"]["visible"] is False and en["closed"]["column_visible"] and en["closed"]["row_value"] == "not stored"
    assert de["opened"]["status"] == "Nicht gespeichert: USDB wird übersprungen"
    assert de["saved"]["result"] == "Gespeichert" and de["forgotten"]["result"] == "Entfernt"
    # the password is in no file the game wrote and in no output
    for secret in ("b?", "newpw"):
        assert secret not in text
        for f in (tmp_path / "cfg").rglob("*"):
            if f.is_file():
                assert secret not in f.read_text(errors="ignore"), f
    assert "b?" not in (tmp_path / "events.jsonl").read_text()


def test_dialog_fits_the_window_at_1280x720_in_both_languages(tmp_path):
    out, _ = probe(tmp_path)
    for loc in ("de", "en"):
        for step in ("opened", "typing_password", "saved", "forgotten", "incomplete"):
            s = out[loc][step]
            assert s["bottom"] <= s["window"] and s["right"] <= s["window_w"], (loc, step, s)
            assert s["status_w"] <= 1240, (loc, step)  # the longest status fits the dialog width


def test_no_secret_service_and_no_worker_are_visible_not_silent(tmp_path):
    out, _ = probe(tmp_path, no_service=True)
    assert out["en"]["row"] == "no Secret Service, skipped"
    assert out["en"]["opened"]["status"] == "No Secret Service: USDB is skipped"
    assert out["de"]["opened"]["status"] == "Kein Secret Service: USDB wird übersprungen"
    out, _ = probe(tmp_path, worker=False)
    assert out["en"]["row"] == "unknown"
    assert out["en"]["opened"]["status"] == "Preparation worker not found: status unknown"
    assert out["en"]["saved"]["result"].startswith("Not stored")  # refused loudly
    assert out["de"]["saved"]["result"].startswith("Nicht gespeichert")
