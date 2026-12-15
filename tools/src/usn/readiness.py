# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Readiness stub orchestrator (DR-EX13 stub step, DR-IF03/IF04, KPI-07, VM-12, ML-F15).

Reference of the readiness contract v1 (ADR-0041, docs/development/research/readiness-semantics.md,
RDY-04..40) on fake stages with injectable faults. Contract v1 publishes no conditional same-song
offer: `conditional` (the capabilities that supply one, RDY-13) is empty by default; a stub that
models a capability passes the offers it supplies. Tooling only: no maturity credit, no media.
State lives in one JSON file, replaced atomically on every commit (a prototype choice, RDY-02 makes
no database choice). Stub assumptions are listed in tools/README.md (P-1..P-8).
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path

FORMAT = "usn.readiness/0"

# RDY-04..12 (DR-IF03 states).
CLASSIC_VALID, CLASSIC_INVALID = "classic-valid", "classic-invalid"
NOT_PREPARED, QUEUED, PREPARING = "not-prepared", "queued", "preparing"
PLAYABLE, REDUCED = "playable", "playable-reduced"
FALLBACK, FAILED = "fallback-offered", "failed"
AUTO = {NOT_PREPARED, QUEUED, PREPARING, PLAYABLE, REDUCED, FALLBACK, FAILED}
STATES = AUTO | {CLASSIC_VALID, CLASSIC_INVALID}

# RDY-14 reason codes; RDY-13 offers.
REASONS = {
    "INVALID_CLASSIC",
    "DECODE",
    "STAGE_CRASH",
    "TIMEOUT",
    "WORKER_OOM",
    "MISSING_LYRICS",
    "LOW_CONFIDENCE",
    "CANCELLED",
    "INTERRUPTED",
    "CACHE_CORRUPT",
    "INVALIDATED",
    "INCOMPLETE",
}
BASE_OFFERS = ("CLASSIC", "RETRY")
# Conditional same-song offers a capability supplies per failure reason (RDY-13; ADR-0041 item 1:
# v1 has none, so they are published only for the capabilities an Orchestrator is given).
EXTRA_OFFERS = {
    "STAGE_CRASH": ("SUPPLY_INSTRUMENTAL", "REDUCED_MIX", "STORED_INSTRUMENTAL"),
    "TIMEOUT": ("PRECOMPUTE",),
    "WORKER_OOM": ("PRECOMPUTE",),
    "MISSING_LYRICS": ("SUPPLY_LYRICS", "LYRICS_FREE"),
    "LOW_CONFIDENCE": ("CONTOUR", "EDIT_REIMPORT"),
    "CACHE_CORRUPT": ("STORED_INSTRUMENTAL",),
}
ALL_CONDITIONAL = frozenset(
    o for offers in EXTRA_OFFERS.values() for o in offers
)  # every capability
FALLBACK_REASONS = {"STAGE_CRASH", "MISSING_LYRICS", "LOW_CONFIDENCE", "CACHE_CORRUPT"}  # P-3
# reduced modes this prototype can publish (RDY-10): lyrics-free (RDY-38), and SCORING_CONTOUR,
# a song prepared from plain audio is scored in contour mode (ADR-0034)
SUPPORTED_FLAGS = {"lyrics-free", "SCORING_CONTOUR"}

# RDY-15..25: every allowed (from, to); None = discovery. Anything else is rejected.
_PREP = {NOT_PREPARED, FAILED, FALLBACK, PLAYABLE, REDUCED}
TRANSITIONS = (
    {(None, s) for s in (CLASSIC_VALID, CLASSIC_INVALID, NOT_PREPARED)}  # 15, 16
    | {(a, b) for a in (CLASSIC_VALID, CLASSIC_INVALID) for b in (CLASSIC_VALID, CLASSIC_INVALID)}
    | {(s, PREPARING) for s in _PREP}  # 17
    | {(s, QUEUED) for s in _PREP}  # 18, 25
    | {(QUEUED, PREPARING), (PREPARING, PREPARING)}  # 18, 19
    | {(PREPARING, s) for s in (PLAYABLE, REDUCED, FALLBACK, FAILED)}  # 20, 21
    | {(QUEUED, FALLBACK), (QUEUED, FAILED)}  # 21 via recovery (24)
    | {(QUEUED, NOT_PREPARED), (PREPARING, NOT_PREPARED)}  # 22
    | {(s, NOT_PREPARED) for s in AUTO}  # 23
    | {(QUEUED, QUEUED), (PREPARING, QUEUED)}  # 24
)

STAGES = ("decode", "separate", "lyrics", "assemble")


class ReadinessError(Exception):
    """Misuse or unreadable store; never raised for a stage fault."""


class TransitionError(ReadinessError):
    """Transition outside RDY-15..25."""


@dataclass(frozen=True)
class Ticket:
    """Fence token of one current attempt (RDY-26)."""

    song: str
    generation: int
    attempt: int


@dataclass(frozen=True)
class View:
    state: str
    reason: str | None
    offers: tuple
    flags: tuple = ()

    @property
    def playable(self):  # unknown states are non-playable (RDY-26)
        return self.state in (PLAYABLE, REDUCED)


@dataclass(frozen=True)
class Artefacts:
    """What a stage run publishes; completeness is checked at publish (RDY-20, oracle (c))."""

    duration_s: float
    covered_s: float
    accompaniment_decodable: bool = True
    flags: tuple = ()
    reason: str | None = None  # triggering condition of a reduced verdict (RDY-38)


class StageFault(Exception):
    def __init__(self, reason, extras=None):
        super().__init__(reason)
        self.reason, self.extras = reason, extras


@dataclass
class Fault:
    stage: str
    reason: str | None = None  # None: stage emits bad artefacts, see StubStages
    extras: tuple | None = None  # applicable conditional offers; None = all of EXTRA_OFFERS


class StubStages:
    """Fake stages: inject faults per song; supplied inputs bypass the matching fault (P-5)."""

    def __init__(self):
        self.faults = {}  # song -> Fault
        self.inputs = {}  # song -> set of supplied inputs
        self.duration_s = 180.0
        self.lyrics_free_validated = False
        self.truncate_to = None  # covered_s override
        self.undecodable = False

    def inject(self, song, stage, reason=None, extras=None):
        self.faults[song] = Fault(stage, reason, extras)

    def clear(self, song):
        self.faults.pop(song, None)

    def run(self, song, progress):
        """Run all stages; progress(stage, fraction) may raise nothing. Returns Artefacts."""
        f = self.faults.get(song)
        have = self.inputs.get(song, set())
        for i, stage in enumerate(STAGES):
            progress(stage, i / len(STAGES))
            if f and f.stage == stage and f.reason:
                bypass = {
                    "separate": {"SUPPLY_INSTRUMENTAL", "REDUCED_MIX"},
                    "lyrics": {"SUPPLY_LYRICS"},
                }.get(stage, set())
                if f.reason == "CACHE_CORRUPT":
                    bypass = {"SUPPLY_INSTRUMENTAL"}
                if not (have & bypass):
                    if f.reason == "MISSING_LYRICS" and self.lyrics_free_validated:
                        return Artefacts(
                            self.duration_s,
                            self.duration_s,
                            flags=("lyrics-free",),
                            reason="MISSING_LYRICS",
                        )
                    raise StageFault(f.reason, f.extras)
        return Artefacts(
            self.duration_s,
            self.duration_s if self.truncate_to is None else self.truncate_to,
            accompaniment_decodable=not self.undecodable,
        )


def _offers(reason, extras=None, conditional=frozenset()):
    if extras is None:
        extras = tuple(o for o in EXTRA_OFFERS.get(reason, ()) if o in conditional)
    return BASE_OFFERS + tuple(extras)


class Orchestrator:
    conditional = frozenset()  # contract v1: no capability supplies a conditional offer (ADR-0041)

    def __init__(self, path=None, stages=None, pipeline="p1", resume=True, conditional=None):
        """`path` None keeps state in memory. On load, persisted queued/preparing attempts restart
        (RDY-24; `resume=False` simulates a restart that cannot proceed, then RDY-21 applies); a
        stored pipeline differing from `pipeline` invalidates all auto results (RDY-23), a
        queued/preparing request is queued again as a new attempt (RDY-37, ADR-0041 item 5).
        `conditional`: the conditional offers a capability supplies (default none, v1)."""
        if conditional is not None:
            self.conditional = frozenset(conditional)
        self.path = Path(path) if path else None
        self.stages = stages or StubStages()
        self.pipeline = pipeline
        self.songs = {}
        stored = None
        if self.path and self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                raise ReadinessError(f"unreadable store: {e}") from e
            if not isinstance(data, dict) or data.get("format") != FORMAT:
                raise ReadinessError("unknown store format")  # P-8
            self.songs, stored = data["songs"], data["pipeline"]
        for song, r in self.songs.items():
            if stored is not None and stored != pipeline and r["state"] in AUTO:
                active = r["state"] in (QUEUED, PREPARING)
                self._invalidate(song)
                if active and r["state"] == NOT_PREPARED:  # the request is an intent: it stands
                    self.request(song, background=True)
                    if resume:
                        self.claim(song)
            elif r["state"] in (QUEUED, PREPARING):
                self._restart(song, resume)
        if stored is not None:
            self._save()

    # -- persistence -------------------------------------------------------------------------
    def _save(self):
        if not self.path:
            return
        tmp = self.path.with_name(self.path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(
                {"format": FORMAT, "pipeline": self.pipeline, "songs": self.songs},
                fh,
                sort_keys=True,
            )
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.path)

    def _commit(self, song, new, reason=None, offers=(), flags=(), **upd):
        """The only place where state changes: guard RDY-15..25, commit state+reason+offers+
        generation+attempt together (RDY-26)."""
        r = self.songs.get(song)
        old = r["state"] if r else None
        if (old, new) not in TRANSITIONS:
            raise TransitionError(f"{old} -> {new} not allowed")
        if r is None:
            r = self.songs[song] = {"generation": 0, "attempt": 0, "history": []}
        r.update(state=new, reason=reason, offers=list(offers), flags=list(flags), **upd)
        if new not in (PREPARING, QUEUED):
            r["stage"], r["progress"] = None, None
        if reason and new != PREPARING:
            r["history"].append(
                {
                    "attempt": r["attempt"],
                    "generation": r["generation"],
                    "state": new,
                    "reason": reason,
                }
            )
        self._save()

    def view(self, song):
        r = self.songs[song]
        return View(r["state"], r["reason"], tuple(r["offers"]), tuple(r["flags"]))

    def history(self, song):
        return list(self.songs[song]["history"])

    # -- discovery (RDY-15, 16) ---------------------------------------------------------------
    def discover_classic(self, song, valid):
        if valid:
            self._commit(song, CLASSIC_VALID)
        else:
            self._commit(song, CLASSIC_INVALID, "INVALID_CLASSIC", ("CLASSIC",))
        return self.view(song)

    def discover_audio(self, song):
        self._commit(song, NOT_PREPARED)
        return self.view(song)

    # -- attempts (RDY-17, 18, 25) --------------------------------------------------------------
    def request(self, song, background=False):
        """On-demand start / retry -> preparing (ticket), or background -> queued (None).
        A duplicate while queued/preparing creates no second attempt (RDY-18)."""
        r = self.songs[song]
        if r["state"] in (QUEUED, PREPARING):
            return None
        r["attempt"] += 1
        if background:
            self._commit(song, QUEUED, attempt=r["attempt"])
            return None
        self._commit(song, PREPARING, attempt=r["attempt"], stage=None, progress=0.0)
        return Ticket(song, r["generation"], r["attempt"])

    def claim(self, song):
        """Worker claims the queued attempt (RDY-18)."""
        r = self.songs[song]
        if r["state"] != QUEUED:
            return None
        self._commit(song, PREPARING, r["reason"], r["offers"], attempt=r["attempt"], progress=0.0)
        return Ticket(song, r["generation"], r["attempt"])

    def select_offer(self, song, offer, background=False):
        """RDY-25: choosing an offer starts a new attempt; inputs alone are no verdict."""
        r = self.songs[song]
        if r["state"] not in (FALLBACK, FAILED) or offer not in r["offers"]:
            raise TransitionError(f"offer {offer} not available in {r['state']}")
        if offer == "CLASSIC":
            raise ReadinessError("CLASSIC selects another song; no attempt")
        if offer != "RETRY":
            self.stages.inputs.setdefault(song, set()).add(offer)
        return self.request(song, background)

    def _live(self, t):
        r = self.songs.get(t.song)
        return bool(
            r
            and r["state"] == PREPARING
            and r["generation"] == t.generation
            and r["attempt"] == t.attempt
        )

    def progress(self, t, stage, fraction):
        """RDY-19: only for the current attempt; stale updates are rejected (False)."""
        if not self._live(t):
            return False
        r = self.songs[t.song]
        self._commit(
            t.song, PREPARING, r["reason"], r["offers"], r["flags"], stage=stage, progress=fraction
        )
        return True

    def complete(self, t, art):
        """RDY-20: publish only validated whole-song decodable artefacts of the current attempt."""
        if not self._live(t):
            return False
        ok = (
            art.duration_s > 0
            and art.covered_s >= art.duration_s
            and art.accompaniment_decodable
            and set(art.flags) <= SUPPORTED_FLAGS
        )
        if not ok:
            return self.fail(t, "INCOMPLETE", ())
        if art.flags:
            extras = tuple(
                o
                for o in EXTRA_OFFERS.get(art.reason, ())
                if o != "LYRICS_FREE" and o in self.conditional
            )
            self._commit(t.song, REDUCED, art.reason, BASE_OFFERS + extras, art.flags)
        else:
            self._commit(t.song, PLAYABLE)
        return True

    def fail(self, t, reason, extras=None):
        """RDY-21: failed or fallback-offered with reason and offers; False if stale."""
        if not self._live(t):
            return False
        offers = _offers(reason, extras, self.conditional)
        state = (
            FALLBACK
            if reason in FALLBACK_REASONS and (len(offers) > 2 or reason == "CACHE_CORRUPT")
            else FAILED
        )
        self._commit(t.song, state, reason, offers)
        return True

    def run(self, ticket, on_stage=None):
        """Drive the stub stages for `ticket`; every fault ends in a defined state, none escapes."""

        def progress(stage, fraction):
            if on_stage:
                on_stage(stage)
            self.progress(ticket, stage, fraction)

        try:
            art = self.stages.run(ticket.song, progress)
        except StageFault as e:
            return self.fail(ticket, e.reason, e.extras)
        except Exception:  # noqa: BLE001 - a crashing stage must not reach the caller
            return self.fail(ticket, "STAGE_CRASH")
        try:
            return self.complete(ticket, art)
        except Exception:  # noqa: BLE001
            return self.fail(ticket, "INCOMPLETE", ())

    # -- cancel / invalidate / restart (RDY-22, 23, 24) -------------------------------------------
    def cancel(self, song):
        if self.songs[song]["state"] in (QUEUED, PREPARING):
            self._commit(song, NOT_PREPARED, "CANCELLED", _offers("CANCELLED"))
        return self.view(song)

    def _invalidate(self, song):
        r = self.songs[song]
        r["generation"] += 1
        self._commit(song, NOT_PREPARED, "INVALIDATED", _offers("INVALIDATED"))

    def set_pipeline(self, version):
        """RDY-23: a pipeline version change invalidates every automatic result."""
        self.pipeline = version
        for song, r in self.songs.items():
            if r["state"] in AUTO:
                self._invalidate(song)
        self._save()

    def invalidate_source(self, song):
        if self.songs[song]["state"] in AUTO:
            self._invalidate(song)
        return self.view(song)

    def _restart(self, song, resume):
        """RDY-24: restart the interrupted attempt from the beginning; nothing partial survives."""
        r = self.songs[song]
        r["attempt"] += 1  # fences any worker of the lost attempt
        self._commit(song, QUEUED, "INTERRUPTED", _offers("INTERRUPTED"), attempt=r["attempt"])
        if resume:
            self.claim(song)
        else:
            self._commit(song, FAILED, "INTERRUPTED", _offers("INTERRUPTED"))
