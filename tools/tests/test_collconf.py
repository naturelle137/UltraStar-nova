# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import io
import json
import shutil
import subprocess
import sys

import pytest

from usn import collconf as cc
from usn import collect as co


@pytest.fixture(autouse=True)
def work(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    monkeypatch.setattr("os.fsync", lambda fd: None)  # in-process mutant runs only; speed


def mutant(**patch):
    return in_proc(type("Mutant", (co.FakeStore,), patch))


def in_proc(cls):
    return lambda: cc.run(None, runner=cc.in_process_runner(cls))


def failed(report, group=None):
    return {f["id"] for f in report["failures"] if group in (None, f["group"])}


def test_cases_are_wellformed_and_cover_reasons_and_both_bases():
    cases = cc.load_cases()
    assert cc.covered_reasons(cases) == set(co.REASONS)
    assert {c["basis"] for c in cases} == {"spec", "assumption"}
    assert {c["group"] for c in cases} == set(cc.GROUPS)
    kinds = {c["ops"][0]["kind"] for c in cases if c["ops"][0]["op"] == "create"}
    assert kinds <= set(co.KINDS)
    ops = {op["op"] for c in cases for op in c["ops"]}
    assert ops >= {"reorder", "rescan", "filter", "group", "reopen", "remove_at"}
    assert all(c["source"] for c in cases)


def test_reference_adapter_passes_every_case_via_cli():
    p = subprocess.run(
        [sys.executable, "-m", "usn.collconf", "run"], capture_output=True, text=True, timeout=120
    )
    assert p.returncode == 0, p.stdout
    r = json.loads(p.stdout)
    assert r["ok"] and r["spec"]["cases"] > 0 and r["assumption"]["cases"] > 0
    assert r["spec"]["passed"] == r["spec"]["cases"]
    assert r["assumption"]["passed"] == r["assumption"]["cases"]


def test_report_and_case_output_are_deterministic():
    run = in_proc(co.FakeStore)
    assert run() == run()
    case = cc.load_cases()[0]
    outs = []
    for _ in range(2):
        buf = io.StringIO()
        cc.adapter_main(io.StringIO(cc.stdin_of(case)), buf)
        outs.append(buf.getvalue())
    assert outs[0] == outs[1]


def test_failure_kinds_are_distinct():
    py = [sys.executable, "-c"]
    cases = shutil.copytree(cc.CASES_DIR, cc.resolve("USN_WORK_DIR") / "cases")
    for p in sorted(cases.glob("*.json"))[1:]:
        p.unlink()  # one case is enough
    cases = cc.load_cases(cases)
    case = cases[0]

    def kind(script, timeout=30):
        return cc.execute([*py, script], case, timeout)[0]

    assert kind("import sys; sys.exit(3)") == "crash"
    assert kind("raise SystemExit('boom')") == "crash"
    assert kind("import time; time.sleep(5)", timeout=0.3) == "timeout"
    assert kind("print('not json')") == "invalid-json"
    assert kind("print('{\"results\": []}')") == "invalid-json"
    assert kind("print('{\"results\": [1]}')") == "invalid-json"
    n = len(case["ops"])
    empty = json.dumps({"results": [{"ok": None}] * n})
    assert kind(f"print({empty!r})") == "wrong-output"
    assert cc.execute(["/nonexistent/impl"], case)[0] == "crash"
    r = cc.run(["/nonexistent/impl"], cc.CASES_DIR)
    assert not r["ok"] and {f["kind"] for f in r["failures"]} == {"crash"}
    assert len(r["failures"]) == r["spec"]["cases"] + r["assumption"]["cases"]


def test_cases_directory_is_confined(tmp_path):
    d = tmp_path / "cases"
    d.mkdir()
    outside = tmp_path / "x.json"
    outside.write_text("{}")
    (d / "x.json").symlink_to(outside)
    with pytest.raises(cc.CaseError):
        cc.load_cases(d)
    (d / "x.json").unlink()
    (d / "a.json").write_text(json.dumps({"id": "b"}))
    with pytest.raises(cc.CaseError):
        cc.load_cases(d)


def test_empty_case_directory_is_not_ok(tmp_path):
    assert not cc.run(None, tmp_path, runner=lambda c: None)["ok"]


# ---- one mutation per rule group: the suite must fail on a broken implementation -----------


def test_mutant_lists_collection_keeps_insertion_order():
    def members(self, cid):
        lst = self._list(self.state, cid)
        return [{"id": i, "missing": self.state["songs"][i]["missing"]} for i in lst["items"]]

    r = mutant(members=members)()
    assert "lists-collection-order" in failed(r, "lists")


def test_mutant_lists_names_not_folded():
    def _name(self, st, name, own=None):
        name = str(name).strip()
        self._need("NAME_EMPTY", bool(name))
        self._need("NAME_TAKEN", all(v["name"] != name for c, v in st["lists"].items() if c != own))
        return name

    assert "lists-names" in failed(mutant(_name=_name)(), "lists")


def test_mutant_order_reorder_inserts_at_wrong_index():
    def reorder(self, cid, src, dst):
        def op(st):
            lst = self._list(st, cid)
            self._need("KIND_MISMATCH", lst["kind"] == "evening")
            n = len(lst["items"])
            self._need("BAD_POSITION", all(isinstance(p, int) and 0 <= p < n for p in (src, dst)))
            lst["items"].insert(src, lst["items"].pop(dst))

        return self._apply(op)

    assert "order-reorder" in failed(mutant(reorder=reorder)(), "order")


def test_mutant_order_remove_takes_last_occurrence():
    def remove(self, cid, song_id):
        def op(st):
            lst = self._list(st, cid)
            self._need("NOT_MEMBER", song_id in lst["items"])
            i = len(lst["items"]) - 1 - lst["items"][::-1].index(song_id)
            del lst["items"][i]

        return self._apply(op)

    assert "order-remove" in failed(mutant(remove=remove)(), "order")


def test_mutant_rescan_forgets_missing():
    def rescan(self, songs):
        def op(st):
            for s in songs:
                st["songs"][s["id"]] = {"meta": dict(s), "missing": False}

        return self._apply(op)

    assert "rescan-missing-return" in failed(mutant(rescan=rescan)(), "rescan")


def test_mutant_rescan_drops_list_membership_of_missing_songs():
    def rescan(self, songs):
        def op(st):
            seen = {s["id"] for s in songs}
            for lst in st["lists"].values():
                lst["items"] = [i for i in lst["items"] if i in seen]
            for sid, rec in st["songs"].items():
                rec["missing"] = sid not in seen
            for s in songs:
                st["songs"][s["id"]] = {"meta": dict(s), "missing": False}

        return self._apply(op)

    assert "rescan-missing-return" in failed(mutant(rescan=rescan)(), "rescan")


def test_mutant_filter_unions_facets():
    def filter_(self, **facets):
        self._need("BAD_FACET", all(f in co.FACETS for f in facets))
        idx = self._idx()
        sets = [idx[f].get(co._norm(f, v), set()) for f, v in facets.items()]
        if not sets:
            return sorted(i for i, r in self.state["songs"].items() if not r["missing"])
        return sorted(set.union(*sets))

    assert "filter-combined" in failed(mutant(filter=filter_)(), "filter")


def test_mutant_group_puts_missing_values_nowhere():
    def group(self, by):
        self._need("BAD_FACET", by in co.FACETS)
        return {k: sorted(v) for k, v in self._idx()[by].items() if k is not None}

    assert "group-missing" in failed(mutant(group=group)(), "filter")


def test_mutant_persist_never_writes():
    def _commit(self, state):
        pass

    assert "persist-reopen" in failed(mutant(_commit=_commit)(), "persist")


@pytest.mark.parametrize("code", sorted(co.REASONS))
def test_mutant_reasons_one_check_removed(code):
    def _need(self, c, ok):
        if c != code:
            co.FakeStore._need(self, c, ok)

    r = mutant(_need=_need)()
    assert f"reason-{code}" in failed(r, "reasons"), code
