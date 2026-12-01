# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import contextlib
import io
import json
import subprocess
import sys

import pytest

from usn import highscores, hsconf


def in_process(factory):
    def execute(store, stdin):
        out = io.StringIO()
        hsconf.adapter_main([str(store)], io.StringIO(stdin), out, factory)
        return 0, out.getvalue()

    return execute


def failures(factory, tmp_path):
    report = hsconf.run_suite(in_process(factory), workdir=tmp_path)
    return report, {f["id"] for f in report["failures"]}


def test_reference_adapter_passes_every_case_via_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    impl = f"{sys.executable} -m usn.hsconf adapter"
    assert hsconf.main(["run", "--impl", impl]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] and report["failures"] == []
    assert report["spec"]["total"] >= 4 and report["assumption"]["total"] >= 20
    assert report["spec"]["passed"] == report["spec"]["total"]


def test_cases_cover_every_reason_code_and_group():
    cases = hsconf.load_cases()
    codes = {r.get("code") for c in cases for r in c["expect"]}
    assert codes >= {
        "STORED", "DUPLICATE", "ABORTED", "UNKNOWN_RULE_VERSION", "INVALID_SCORE",
        "INVALID_FIELD", "ID_CONFLICT", "STORE_DAMAGED", "WRITE_FAILED",
    }  # fmt: skip
    groups = {c["group"] for c in cases}
    assert groups == {
        "reason-codes", "aborted", "idempotency", "rule-versions", "order", "personal-best",
        "partial", "persistence", "damaged-store",
    }  # fmt: skip
    assert any(c["kind"] == "spec" for c in cases)


def test_report_is_deterministic(tmp_path):
    a = hsconf.run_suite(in_process(highscores.HighscoreStore), workdir=tmp_path)
    b = hsconf.run_suite(in_process(highscores.HighscoreStore), workdir=tmp_path)
    assert a == b
    assert list(tmp_path.iterdir()) == []  # every case lives in a directory that is removed


# ---- mutation tests: one broken store per rule group ----


class NoIdempotency(highscores.HighscoreStore):
    def submit(self, **kw):
        r = super().submit(**kw)
        return highscores.Result(True, "STORED") if r.code == "DUPLICATE" else r


class OverwritingConflict(highscores.HighscoreStore):
    def submit(self, **kw):
        r = super().submit(**kw)
        if r.code == "ID_CONFLICT":
            self.entries.pop(kw["performance_id"])
            return super().submit(**kw)
        return r


class MixedRuleVersions(highscores.HighscoreStore):
    def _group(self, song_hash, rule_version):
        if self.damage is not None:
            raise highscores.StoreError("STORE_DAMAGED", self.damage)
        return sorted(
            (e for e in self.entries.values() if e.song_hash == song_hash),
            key=lambda e: e.order_key,
        )


class AcceptsAnyRule(highscores.HighscoreStore):
    def submit(self, **kw):
        self.known_rules = self.known_rules | {kw.get("rule_version")}
        return super().submit(**kw)


class AscendingScore(highscores.HighscoreStore):
    def _group(self, song_hash, rule_version):
        return sorted(super()._group(song_hash, rule_version), key=lambda e: e.score)


class TieByIdFirst(highscores.HighscoreStore):
    def _group(self, song_hash, rule_version):
        g = super()._group(song_hash, rule_version)
        return sorted(g, key=lambda e: (-e.score, e.performance_id, e.timestamp))


class LastScoreIsBest(highscores.HighscoreStore):
    def personal_best(self, song_hash, player, rule_version):
        mine = [e for e in self._group(song_hash, rule_version) if e.player == player]
        return max(mine, key=lambda e: e.timestamp, default=None)


class StoresAborted(highscores.HighscoreStore):
    def submit(self, *, aborted=False, **kw):
        return super().submit(aborted=False, **kw)


class PartialIgnored(highscores.HighscoreStore):
    def _group(self, song_hash, rule_version):
        return [
            highscores.Entry(**{**e.__dict__, "excluded_share": 0})
            for e in super()._group(song_hash, rule_version)
        ]


class ForgetsOnReopen(highscores.HighscoreStore):
    def _load(self):
        self.entries, self.damage = {}, None


class OverwritesDamaged(highscores.HighscoreStore):
    def submit(self, **kw):
        if self.damage is not None:
            self.path.write_text("{}")
            self.damage = None
        return super().submit(**kw)


class SwallowsDamage(highscores.HighscoreStore):
    def _load(self):
        super()._load()
        self.damage = None


class LenientValidation(highscores.HighscoreStore):
    def submit(self, **kw):
        if isinstance(kw.get("score"), float):
            kw["score"] = int(kw["score"])
        return super().submit(**kw)


class SilentWriteFailure(highscores.HighscoreStore):
    def _commit(self, entries):
        with contextlib.suppress(OSError):
            super()._commit(entries)


MUTANTS = {
    "idempotency": (NoIdempotency, "idempotent-duplicate"),
    "id-conflict": (OverwritingConflict, "idempotent-id-conflict"),
    "rule-version-separation": (MixedRuleVersions, "rules-never-ranked-together"),
    "known-rules": (AcceptsAnyRule, "reason-unknown-rule-version"),
    "order-score": (AscendingScore, "order-score-descending"),
    "order-ties": (TieByIdFirst, "order-ties-by-timestamp-then-id"),
    "personal-best": (LastScoreIsBest, "personal-best-rules"),
    "aborted": (StoresAborted, "reason-aborted"),
    "partial": (PartialIgnored, "partial-scores-marked"),
    "persistence": (ForgetsOnReopen, "reopen-keeps-entries"),
    "damaged-overwritten": (OverwritesDamaged, "damaged-truncated"),
    "damaged-ignored": (SwallowsDamage, "damaged-unknown-schema"),
    "validation": (LenientValidation, "reason-invalid-score"),
    "write-failure": (SilentWriteFailure, "write-failure-keeps-state"),
}


@pytest.mark.parametrize("name", MUTANTS)
def test_mutant_is_caught(name, tmp_path):
    factory, case_id = MUTANTS[name]
    report, failed = failures(factory, tmp_path)
    assert not report["ok"]
    assert case_id in failed
    assert all(f["failure"] == "wrong-output" for f in report["failures"])


# ---- distinct case failures ----


def run_impl(code, tmp_path, timeout=hsconf.TIMEOUT_S):
    impl = [sys.executable, "-c", code]
    return hsconf.run_suite(hsconf.command_execute(impl, timeout), workdir=tmp_path)


@pytest.mark.parametrize(
    ("code", "kind"),
    [
        ("import sys; sys.exit(3)", "crash"),
        ("import sys; sys.stdin.read(); print('not json')", "invalid-json"),
        ("import sys; sys.stdin.read(); print('{\"results\": 5}')", "invalid-json"),
        ("import sys; sys.stdin.read(); print('{\"results\": []}')", "wrong-output"),
    ],
)
def test_failure_kinds(code, kind, tmp_path):
    report = run_impl(code, tmp_path)
    assert not report["ok"]
    assert {f["failure"] for f in report["failures"]} == {kind}
    assert len(report["failures"]) == report["spec"]["total"] + report["assumption"]["total"]


def test_timeout_and_unstartable_command(tmp_path):
    report = run_impl("import time; time.sleep(30)", tmp_path, timeout=0.2)
    assert {f["failure"] for f in report["failures"]} == {"timeout"}
    missing = hsconf.command_execute(["/nonexistent/impl"])
    report = hsconf.run_suite(missing, workdir=tmp_path)
    assert {f["failure"] for f in report["failures"]} == {"crash"}


def test_cli_exit_code_one_on_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    p = subprocess.run(
        [sys.executable, "-m", "usn.hsconf", "run", "--impl", "false"],
        capture_output=True,
        text=True,
    )
    assert p.returncode == 1
    assert json.loads(p.stdout)["ok"] is False


def test_bad_case_files_are_rejected(tmp_path):
    (tmp_path / "x.json").write_text(json.dumps({"id": "y"}))
    with pytest.raises(ValueError, match="id must equal"):
        hsconf.load_cases(tmp_path)
    with pytest.raises(ValueError, match="no cases"):
        hsconf.load_cases(tmp_path / "none")
