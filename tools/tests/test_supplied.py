# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from test_pipeline import LYRICS, SONG, _stereo
from usn import audio, stages, supplied, vocalcut
from usn import readiness as rdy

THETA = 0.1
SR = 48000


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    return tmp_path


@pytest.fixture(scope="module")
def wav(tmp_path_factory):
    p = tmp_path_factory.mktemp("song") / "fix.wav"
    _stereo(SONG, p)
    return p


@pytest.fixture(scope="module")
def instrumental(wav, tmp_path_factory):
    """The antiphase pulse of the fixture: mix minus instrumental leaves the centre vocals."""
    (left, right), rate = audio.read_wav(wav)
    pulse = [(a - b) / 2 for a, b in zip(left, right, strict=True)]
    p = tmp_path_factory.mktemp("inst") / "inst.wav"
    audio.write_wav(p, [pulse, [-v for v in pulse]], rate)
    return p


def lyrics():
    return "\n".join(ln.replace("- ", "") for ln in LYRICS.strip().splitlines()).encode()


def crashed(env, wav, monkeypatch, name="s.json"):
    """A song in fallback-offered STAGE_CRASH: the separation stage crashes."""
    with monkeypatch.context() as m:
        m.setattr(vocalcut, "separate", lambda *a: 1 / 0)
        p = supplied.Prep(env / name, variant="centre", theta=THETA)
        p.submit("fix", wav, lyrics(), "de")
        p.drain()
    v = p.queue.view("fix")
    assert (v.state, v.reason) == (rdy.FALLBACK, "STAGE_CRASH")
    assert {"SUPPLY_INSTRUMENTAL", "REDUCED_MIX"} <= set(v.offers)
    return p


def snapshot(p):
    r = p.queue.orch.songs["fix"]
    return (p.queue.view("fix"), r["attempt"], list(r["history"]), p.queue.pending())


def make(path, chans, rate):
    audio.write_wav(path, chans, rate)
    return path


@pytest.mark.parametrize(
    ("reason", "chans", "rate"),
    [
        ("rate_mismatch", 2, 44100),
        ("channel_mismatch", 1, SR),
        ("duration_mismatch", 2, SR),
    ],
)
def test_mismatch_reason_codes(env, wav, reason, chans, rate):
    n = SR // 2 if reason == "duration_mismatch" else 1000
    path = make(env / "i.wav", [[0.0] * n] * chans, rate)
    with pytest.raises(supplied.SuppliedError) as e:
        supplied.check_instrumental(wav, path)
    assert e.value.reason == reason


def test_unreadable_and_song_unreadable(env, wav, instrumental):
    bad = env / "bad.wav"
    bad.write_bytes(b"not a wav")
    for path, song, reason in (
        (bad, wav, "unreadable"),
        (env / "absent.wav", wav, "unreadable"),
        (instrumental, bad, "song_unreadable"),
    ):
        with pytest.raises(supplied.SuppliedError) as e:
            supplied.check_instrumental(song, path)
        assert e.value.reason == reason
    supplied.check_instrumental(wav, instrumental)  # fits: no error


@pytest.mark.parametrize(
    ("gain", "reason"),
    [
        (None, "gain_missing"),
        (0, "gain_invalid"),
        (1.5, "gain_invalid"),
        (float("nan"), "gain_invalid"),
        (True, "gain_invalid"),
        ("0.5", "gain_invalid"),
        (-0.1, "gain_invalid"),
    ],
)
def test_gain_reason_codes(gain, reason):
    with pytest.raises(supplied.SuppliedError) as e:
        supplied.check_gain(gain)
    assert e.value.reason == reason
    assert supplied.check_gain(0.5) == 0.5 and supplied.check_gain(1) == 1.0


def test_supplied_instrumental_new_attempt_and_manual(env, wav, instrumental, monkeypatch):
    p = crashed(env, wav, monkeypatch)
    before = snapshot(p)
    with pytest.raises(supplied.SuppliedError) as e:  # offer without its input: no attempt
        p.start("fix", "SUPPLY_INSTRUMENTAL")
    assert e.value.reason == "input_missing"
    p.supply_instrumental("fix", instrumental)  # supplying alone changes nothing (RDY-25)
    assert snapshot(p) == before
    attempt = before[1]
    p.start("fix", "SUPPLY_INSTRUMENTAL")
    assert (
        p.queue.state("fix") == rdy.QUEUED and p.queue.orch.songs["fix"]["attempt"] == attempt + 1
    )
    assert p.drain() == ["fix"]
    assert p.queue.view("fix").state == rdy.PLAYABLE
    rec = p.record("fix", tl_variant="V1", stratum="s")
    assert rec["manual_intervention"] is True and rec["verdict"] == "playable"
    assert rec["artefacts_complete"] is True
    res = stages.run(*_alt_run(p, "fix", wav))
    assert res.stamp["origin"] == "supplied" and "separat" not in res.stamp["method"]
    assert res.artefacts["accompaniment.wav"] == instrumental.read_bytes()


def _alt_run(p, song, wav):
    acc = p.runner.sidecar(song)["accompaniment"]
    inputs = stages.Inputs(wav, {}, acc, 0, {}, stages.CancelToken())
    return supplied.ALT[acc["origin"]](), inputs


def test_reduced_mix_attempt_is_not_manual(env, wav, monkeypatch):
    p = crashed(env, wav, monkeypatch)
    before = snapshot(p)
    for gain, reason in ((None, "gain_missing"), (2, "gain_invalid")):
        with pytest.raises(supplied.SuppliedError) as e:
            p.start("fix", "REDUCED_MIX", gain=gain)
        assert e.value.reason == reason
    assert snapshot(p) == before
    p.start("fix", "REDUCED_MIX", gain=0.5)
    assert p.drain() == ["fix"]
    assert p.queue.view("fix").state == rdy.PLAYABLE
    rec = p.record("fix", tl_variant="V1", stratum="s")
    assert rec["manual_intervention"] is False and rec["verdict"] == "playable"
    res = stages.run(*_alt_run(p, "fix", wav))
    assert res.stamp["origin"] == "original-mix" and res.stamp["gain"] == 0.5
    mix, _ = vocalcut.read_stereo(wav)
    out, rate = audio.read_wav(_write(env, res.artefacts["accompaniment.wav"]))
    assert rate == SR and max(abs(a) for a in out[0]) == pytest.approx(
        0.5 * float(abs(mix[0]).max()), abs=1e-3
    )


def _write(env, data):
    path = env / "acc.wav"
    path.write_bytes(data)
    return path


def test_offer_not_available_starts_nothing(env, wav, instrumental, monkeypatch):
    p = supplied.Prep(env / "s.json", variant="centre", theta=THETA)
    p.submit("fix", wav, lyrics(), "de")
    p.drain()
    assert p.queue.state("fix") == rdy.PLAYABLE
    p.pending["fix"] = {"origin": "supplied"}
    for offer in ("SUPPLY_INSTRUMENTAL", "REDUCED_MIX", "RETRY"):
        with pytest.raises(rdy.TransitionError):
            p.start("fix", offer, gain=0.5)
    assert p.record("fix", tl_variant="V1", stratum="s")["manual_intervention"] is False


def test_mismatching_input_rejected_without_state_change(env, wav, monkeypatch):
    p = crashed(env, wav, monkeypatch)
    before = snapshot(p)
    short = make(env / "short.wav", [[0.0] * SR] * 2, 44100)
    with pytest.raises(supplied.SuppliedError) as e:
        p.supply_instrumental("fix", short)
    assert e.value.reason == "rate_mismatch" and "fix" not in p.pending
    assert snapshot(p) == before


def test_input_changed_before_run_fails_incomplete(env, wav, instrumental, monkeypatch):
    p = crashed(env, wav, monkeypatch)
    copy = env / "copy.wav"
    copy.write_bytes(instrumental.read_bytes())
    p.supply_instrumental("fix", copy)
    p.start("fix", "SUPPLY_INSTRUMENTAL")
    make(copy, [[0.1] * 10, [0.1] * 10], SR)  # replaced before the worker runs
    p.drain()
    v = p.queue.view("fix")
    assert (v.state, v.reason) == (rdy.FAILED, "INCOMPLETE")
    assert p.runner.reasons["fix"] == "input_changed"
    assert p.record("fix", tl_variant="V1", stratum="s")["manual_intervention"] is True


def test_cache_key_changes_with_origin_content_and_gain(env, wav, instrumental):
    def key(stage, params):
        return stages.run(
            stage, stages.Inputs(wav, {}, params, 0, {}, stages.CancelToken())
        ).cache_key

    sha = supplied._sha(instrumental.read_bytes())
    inst = {"path": str(instrumental), "sha256": sha}
    other = env / "other.wav"
    (left, right), rate = audio.read_wav(instrumental)
    audio.write_wav(other, [[v * 0.99 for v in left], right], rate)
    inst2 = {"path": str(other), "sha256": supplied._sha(other.read_bytes())}
    keys = {
        key(supplied.SuppliedInstrumental(), inst),
        key(supplied.SuppliedInstrumental(), inst2),
        key(supplied.OriginalMix(), {"gain": 0.5}),
        key(supplied.OriginalMix(), {"gain": 0.6}),
        key(vocalcut.VocalCut(), {"variant": "centre"}),
    }
    assert len(keys) == 5
    assert key(supplied.OriginalMix(), {"gain": 0.5}) in keys  # cache hit keeps its key


def test_stage_contract_and_results_valid(env, wav, instrumental):
    for stage, params in (
        (
            supplied.SuppliedInstrumental(),
            {"path": str(instrumental), "sha256": supplied._sha(instrumental.read_bytes())},
        ),
        (supplied.OriginalMix(), {"gain": 1}),
    ):
        stages.check_contract(stage, stages.Inputs(wav, {}, params, 0, {}, stages.CancelToken()))


def test_self_check_runs(env, capsys):
    assert supplied.main() == 0
    assert "self-check: ok" in capsys.readouterr().out
    assert json.dumps(supplied.REASONS)
