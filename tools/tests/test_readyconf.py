# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Readiness conformance suite (DR-IF03, RDY-15..39): cases, runner contract, mutations."""

import json
import sys

import pytest

from usn import readiness as rd
from usn import readyconf as rc

CASES = rc.load_cases()
BY_ID = {c["id"]: c for c in CASES}


@pytest.fixture(autouse=True)
def work_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))


def run_with(orch_cls, strict=True):
    return rc.run_suite(rc.adapter_call(rc.RefAdapter(orch_cls)), CASES, strict)


def failed(report):
    return set(report["spec"]["failed"]) | set(report["assumption"]["failed"])


def test_reference_adapter_passes_every_case():
    report = run_with(rd.Orchestrator)
    assert report["ok"], report
    assert report["cases"] == len(CASES) > 0
    assert report["spec"]["cases"] + report["assumption"]["cases"] == len(CASES)


def test_every_transition_and_failure_row_is_covered():
    cov = rc.coverage(CASES)
    need = [f"RDY-{n}" for n in (*range(15, 26), *range(27, 40))]
    assert [r for r in need if r not in cov] == []
    assert "RDY-41" not in cov  # open questions are not decided
    assert "RDY-26" in cov


def test_cases_name_source_and_assumption():
    for c in CASES:
        assert c["source"].strip(), c["id"]
        assert (c["kind"] == "assumption") == ("assumption" in c), c["id"]
    assert {c["assumption"] for c in CASES if c["kind"] == "assumption"} == {"A-1", "A-2", "A-3"}


def test_every_event_expects_something_hand_written():
    # Each event carries an expectation (accepted/state/...); an empty list would test nothing.
    for c in CASES:
        assert any("expect" in e for e in c["events"]), c["id"]
        assert not any("expect" in e for e in rc.request_of(c)["events"])


def test_output_is_deterministic():
    assert run_with(rd.Orchestrator) == run_with(rd.Orchestrator)


def test_case_paths_stay_inside_case_dir(tmp_path):
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps(CASES[0]), encoding="utf-8")
    d = tmp_path / "cases"
    d.mkdir()
    (d / CASES[0]["id"]).with_suffix(".json").symlink_to(outside)
    with pytest.raises(rc.CaseError, match="outside"):
        rc.load_cases(d)


def test_malformed_case_rejected(tmp_path):
    bad = dict(CASES[0], rdy=["RDY-41"])
    (tmp_path / f"{bad['id']}.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(rc.CaseError):
        rc.load_cases(tmp_path)


# --- runner contract: distinct failure kinds, exit 1 -----------------------------------------


def impl_script(tmp_path, body):
    f = tmp_path / "impl.py"
    f.write_text(body, encoding="utf-8")
    return f"{sys.executable} {f}"


def run_cli(capsys, impl, *extra):
    code = rc.main(["run", "--impl", impl, *extra])
    return code, json.loads(capsys.readouterr().out)


def kinds(report):
    return {v["kind"] for g in ("spec", "assumption") for v in report[g]["failed"].values()}


def test_cli_reference_default_passes(capsys):
    code = rc.main(["run"])
    assert code == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_cli_ref_adapter_over_stdin(monkeypatch, capsys):
    import io

    req = rc.request_of(BY_ID["rdy27-decode"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(req)))
    assert rc.main(["ref"]) == 0
    obs = json.loads(capsys.readouterr().out)["observations"]
    assert obs[-1]["state"] == "failed" and obs[-1]["reason"] == "DECODE"


def test_crash_is_distinct(tmp_path, capsys):
    code, rep = run_cli(capsys, impl_script(tmp_path, "import sys; sys.exit(3)"))
    assert code == 1 and kinds(rep) == {"crash"}
    code, rep = run_cli(capsys, str(tmp_path / "does-not-exist"))
    assert code == 1 and kinds(rep) == {"crash"}


def test_timeout_is_distinct(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(rc, "TIMEOUT_S", 0.5)
    code, rep = run_cli(capsys, impl_script(tmp_path, "import time; time.sleep(30)"))
    assert code == 1 and kinds(rep) == {"timeout"}


def test_invalid_json_is_distinct(tmp_path, capsys):
    code, rep = run_cli(capsys, impl_script(tmp_path, "print('not json')"))
    assert code == 1 and kinds(rep) == {"invalid-json"}
    code, rep = run_cli(capsys, impl_script(tmp_path, "print('{\"observations\": []}')"))
    assert code == 1 and kinds(rep) == {"invalid-json"}


def test_wrong_output_is_distinct(tmp_path, capsys):
    body = (
        "import json, sys\n"
        "n = len(json.load(sys.stdin)['events'])\n"
        "o = dict(accepted=True, state='playable', reason=None, offers=[], flags=[],"
        " playable=True, history=[])\n"
        "print(json.dumps({'observations': [o] * n}))\n"
    )
    code, rep = run_cli(capsys, impl_script(tmp_path, body), "--strict")
    assert code == 1 and kinds(rep) == {"wrong-output"}


def test_assumption_disagreement_fails_only_in_strict_mode():
    class Other(rd.Orchestrator):
        def select_offer(self, song, offer, background=False):
            r = self.songs[song]
            if r["state"] == rd.FAILED and offer not in r["offers"]:  # A-1 read the other way
                return self.request(song, background)
            return super().select_offer(song, offer, background)

    assert run_with(Other, strict=False)["ok"] is True
    strict = run_with(Other, strict=True)
    assert strict["ok"] is False
    assert set(strict["assumption"]["failed"]) == {"rdy25-unoffered-selection-rejected"}
    assert strict["spec"]["failed"] == {}


# --- mutation tests: one broken implementation per rule group --------------------------------


def assert_caught(report, *expected):
    assert report["ok"] is False
    assert set(expected) <= failed(report), failed(report)


def test_mutation_discovery_rdy15_16_39():
    class M(rd.Orchestrator):
        def discover_classic(self, song, valid):
            self._commit(song, rd.CLASSIC_VALID)  # invalid entries accepted as valid
            return self.view(song)

    assert_caught(run_with(M), "rdy15-classic-invalid", "rdy39-invalid-classic")


def test_mutation_attempt_start_rdy17_18_25():
    class M(rd.Orchestrator):
        def request(self, song, background=False):
            return super().request(song, False)  # background requests skip `queued`

    assert_caught(run_with(M), "rdy18-background-claim-duplicates", "rdy25-retry-background")


def test_mutation_progress_and_publication_rdy19_20_36():
    class M(rd.Orchestrator):
        def complete(self, t, art):
            if not self._live(t):
                return False
            self._commit(t.song, rd.PLAYABLE)  # no completeness gate
            return True

    assert_caught(run_with(M), "rdy36-truncated", "rdy36-undecodable-accompaniment")


def test_mutation_failure_reasons_and_offers_rdy21_27_35():
    class M(rd.Orchestrator):
        conditional = rd.ALL_CONDITIONAL  # offers a capability the contract does not publish (v1)

    assert_caught(run_with(M), "rdy28-separation-crash", "rdy29-timeout", "rdy31-missing-lyrics")

    class N(rd.Orchestrator):
        def fail(self, t, reason, extras=None):
            return super().fail(t, reason, ("PRECOMPUTE",))  # an offer no capability supplies

    assert_caught(run_with(N), "rdy27-decode", "rdy36-truncated")


def test_mutation_cancel_rdy22_33():
    class M(rd.Orchestrator):
        def cancel(self, song):
            if self.songs[song]["state"] in (rd.QUEUED, rd.PREPARING):
                self._commit(song, rd.NOT_PREPARED, "INTERRUPTED", ("CLASSIC",))
            return self.view(song)

    assert_caught(run_with(M), "rdy22-cancel-queued", "rdy22-cancel-preparing-late-completion")


def test_mutation_fencing_rdy26():
    class M(rd.Orchestrator):
        def _live(self, t):  # attempt number ignored: stale workers are accepted
            r = self.songs.get(t.song)
            return bool(r and r["state"] == rd.PREPARING)

    assert_caught(run_with(M), "rdy26-newer-attempt-fences-older", "rdy19-progress-current-only")


def test_mutation_invalidation_rdy23_37():
    class M(rd.Orchestrator):
        def set_pipeline(self, version):
            self.pipeline = version  # results are not invalidated

    assert_caught(
        run_with(M), "rdy23-invalidate-failed", "rdy37-pipeline-change-during-preparation"
    )


def test_mutation_restart_rdy24_34():
    class M(rd.Orchestrator):
        def _restart(self, song, resume):
            super()._restart(song, resume)
            self.songs[song]["attempt"] -= 1  # lost worker no longer fenced

    assert_caught(run_with(M), "rdy24-restart-preparing-repeated")


def test_mutation_reduced_publication_rdy38():
    class M(rd.Orchestrator):
        def complete(self, t, art):
            return super().complete(t, rd.Artefacts(art.duration_s, art.covered_s))  # flags lost

    assert_caught(run_with(M), "rdy38-lyrics-free-reduced")
