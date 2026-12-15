// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Readiness state machine of one song (DR-IF03, RDY-15..39; contract v1: ADR-0041).
//!
//! Pure: no I/O, no clock, no threads. Callers drive it with events; every state change goes through
//! `commit`, which checks the transition table (RDY-15..25) and records state, reason, offers and
//! flags together. A ticket fences one attempt: completion, failure or progress of a stale ticket
//! is rejected and changes nothing (RDY-26). "Persistence" is the value itself; a process restart
//! is `Readiness::restart` over the surviving value (RDY-24).

pub mod contract;
pub mod json;

/// State set of contract v1 (RDY-04..12, ADR-0041); an unknown state is non-playable (RDY-26).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum State {
    ClassicValid,
    ClassicInvalid,
    NotPrepared,
    Queued,
    Preparing,
    Playable,
    PlayableReduced,
    FallbackOffered,
    Failed,
}

impl State {
    pub fn as_str(self) -> &'static str {
        match self {
            State::ClassicValid => "classic-valid",
            State::ClassicInvalid => "classic-invalid",
            State::NotPrepared => "not-prepared",
            State::Queued => "queued",
            State::Preparing => "preparing",
            State::Playable => "playable",
            State::PlayableReduced => "playable-reduced",
            State::FallbackOffered => "fallback-offered",
            State::Failed => "failed",
        }
    }

    /// Results of the automatic pipeline (invalidated by RDY-23).
    fn is_auto(self) -> bool {
        !matches!(self, State::ClassicValid | State::ClassicInvalid)
    }

    /// Playable only in `playable` and `playable-reduced` (RDY-26).
    pub fn is_playable(self) -> bool {
        matches!(self, State::Playable | State::PlayableReduced)
    }
}

const BASE_OFFERS: [&str; 2] = ["CLASSIC", "RETRY"];
/// Reduced modes the product publishes (RDY-10): `lyrics-free` (RDY-38) and `SCORING_CONTOUR`, the
/// song is scored in contour mode (a song prepared from plain audio, ADR-0034).
const SUPPORTED_FLAGS: [&str; 2] = ["lyrics-free", "SCORING_CONTOUR"];

/// Contract v1 publishes no conditional same-song offer (ADR-0041 item 1): the product has no
/// recovery capability behind SP-F2..F10, so every verdict carries `CLASSIC`, `RETRY` only. A
/// capability that exists adds its offers through `applicable` of `fail`; the verdict is then
/// `fallback-offered` (RDY-21).
fn is_fallback_reason(reason: &str) -> bool {
    matches!(reason, "STAGE_CRASH" | "MISSING_LYRICS" | "LOW_CONFIDENCE" | "CACHE_CORRUPT")
}

fn base_plus<S: AsRef<str>>(extras: &[S]) -> Vec<String> {
    BASE_OFFERS.iter().map(|s| s.to_string()).chain(extras.iter().map(|s| s.as_ref().to_string())).collect()
}

/// RDY-15..25: every allowed (from, to); `None` = discovery. Anything else is rejected.
fn allowed(from: Option<State>, to: State) -> bool {
    use State::*;
    let prep = |s: State| matches!(s, NotPrepared | Failed | FallbackOffered | Playable | PlayableReduced);
    match from {
        None => matches!(to, ClassicValid | ClassicInvalid | NotPrepared),
        Some(f) => {
            let classic = |s: State| matches!(s, ClassicValid | ClassicInvalid);
            (classic(f) && classic(to))
                || (prep(f) && matches!(to, Preparing | Queued)) // 17, 18, 25
                || matches!((f, to), (Queued, Preparing) | (Preparing, Preparing)) // 18, 19
                || (f == Preparing && matches!(to, Playable | PlayableReduced | FallbackOffered | Failed)) // 20, 21
                || (f == Queued && matches!(to, FallbackOffered | Failed)) // 21 via recovery (24)
                || (f.is_auto() && to == NotPrepared) // 22, 23
                || (matches!(f, Queued | Preparing) && to == Queued) // 24
        }
    }
}

/// Fence token of one attempt (RDY-26).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ticket {
    pub generation: u64,
    pub attempt: u64,
}

/// What a worker publishes; completeness is checked at `complete` (RDY-20).
#[derive(Debug, Clone, PartialEq)]
pub struct Artefacts {
    pub duration_s: f64,
    pub covered_s: f64,
    pub accompaniment_decodable: bool,
    pub flags: Vec<String>,
    /// Triggering condition of a reduced verdict (RDY-38).
    pub reason: Option<String>,
}

/// Current verdict of the song.
#[derive(Debug, Clone, PartialEq)]
pub struct View {
    pub state: State,
    pub reason: Option<String>,
    pub offers: Vec<String>,
    pub flags: Vec<String>,
}

#[derive(Debug, Clone)]
struct Record {
    view: View,
    generation: u64,
    attempt: u64,
    stage: Option<String>,
    progress: Option<f64>,
    /// Reasons of recorded attempt outcomes (RDY-34).
    history: Vec<String>,
}

/// Readiness of one song under one pipeline version.
#[derive(Debug, Clone)]
pub struct Readiness {
    pipeline: String,
    rec: Option<Record>,
}

impl Readiness {
    pub fn new(pipeline: &str) -> Self {
        Readiness { pipeline: pipeline.to_string(), rec: None }
    }

    /// `None` before discovery.
    pub fn view(&self) -> Option<&View> {
        self.rec.as_ref().map(|r| &r.view)
    }

    pub fn history(&self) -> &[String] {
        self.rec.as_ref().map_or(&[], |r| &r.history)
    }

    pub fn state(&self) -> Option<State> {
        self.view().map(|v| v.state)
    }

    pub fn pipeline(&self) -> &str {
        &self.pipeline
    }

    /// Ticket of the attempt currently preparing, if any.
    pub fn live_ticket(&self) -> Option<Ticket> {
        (self.state() == Some(State::Preparing)).then(|| self.ticket())
    }

    pub fn progress(&self) -> Option<(&str, f64)> {
        let r = self.rec.as_ref()?;
        Some((r.stage.as_deref()?, r.progress?))
    }

    /// The only place where state changes (RDY-26): guard the transition, then replace state,
    /// reason, offers and flags together. Returns false and changes nothing if not allowed.
    fn commit(&mut self, new: State, reason: Option<&str>, offers: Vec<String>, flags: Vec<String>) -> bool {
        if !allowed(self.state(), new) {
            return false;
        }
        let r = self.rec.get_or_insert_with(|| Record {
            view: View { state: new, reason: None, offers: vec![], flags: vec![] },
            generation: 0,
            attempt: 0,
            stage: None,
            progress: None,
            history: vec![],
        });
        r.view = View { state: new, reason: reason.map(str::to_string), offers, flags };
        if !matches!(new, State::Preparing | State::Queued) {
            r.stage = None;
            r.progress = None;
        }
        if let (Some(reason), false) = (reason, new == State::Preparing) {
            r.history.push(reason.to_string());
        }
        true
    }

    fn rec(&mut self) -> Option<&mut Record> {
        self.rec.as_mut()
    }

    fn ticket(&self) -> Ticket {
        let r = self.rec.as_ref().expect("record exists after a commit");
        Ticket { generation: r.generation, attempt: r.attempt }
    }

    // -- discovery (RDY-15, 16) -------------------------------------------------------------
    pub fn discover_classic(&mut self, valid: bool) -> bool {
        if valid {
            self.commit(State::ClassicValid, None, vec![], vec![])
        } else {
            self.commit(State::ClassicInvalid, Some("INVALID_CLASSIC"), vec!["CLASSIC".to_string()], vec![])
        }
    }

    pub fn discover_audio(&mut self) -> bool {
        self.commit(State::NotPrepared, None, vec![], vec![])
    }

    // -- attempts (RDY-17, 18, 25) ----------------------------------------------------------
    /// On-demand start / retry -> `Preparing` with a ticket, or background -> `Queued` (no ticket).
    /// `Err(())`: no effect (duplicate while queued/preparing, or a transition outside RDY-15..25).
    pub fn request(&mut self, background: bool) -> Result<Option<Ticket>, ()> {
        let to = if background { State::Queued } else { State::Preparing };
        let from = self.state();
        if !allowed(from, to) || matches!(from, Some(State::Queued | State::Preparing)) {
            return Err(());
        }
        let attempt = self.rec().map_or(0, |r| r.attempt).saturating_add(1);
        self.commit(to, None, vec![], vec![]);
        let r = self.rec().expect("committed");
        r.attempt = attempt;
        if background {
            return Ok(None);
        }
        r.stage = None;
        r.progress = Some(0.0);
        Ok(Some(self.ticket()))
    }

    /// Worker claims the queued attempt (RDY-18).
    pub fn claim(&mut self) -> Option<Ticket> {
        let v = self.view().filter(|v| v.state == State::Queued)?.clone();
        self.commit(State::Preparing, v.reason.as_deref(), v.offers, vec![]);
        self.rec().expect("committed").progress = Some(0.0);
        Some(self.ticket())
    }

    /// RDY-25: choosing an offer starts a new attempt; supplied inputs alone are no verdict.
    /// `CLASSIC` selects another song and starts no attempt.
    pub fn select_offer(&mut self, offer: &str, background: bool) -> Result<Option<Ticket>, ()> {
        let v = self.view().ok_or(())?;
        if !matches!(v.state, State::FallbackOffered | State::Failed) || offer == "CLASSIC" || !v.offers.iter().any(|o| o == offer) {
            return Err(());
        }
        self.request(background)
    }

    fn live(&self, t: Ticket) -> bool {
        self.rec.as_ref().is_some_and(|r| {
            r.view.state == State::Preparing && r.generation == t.generation && r.attempt == t.attempt
        })
    }

    /// RDY-19: only for the current attempt; a stale ticket is rejected (false).
    pub fn report_progress(&mut self, t: Ticket, stage: &str, fraction: f64) -> bool {
        if !self.live(t) {
            return false;
        }
        let v = self.view().expect("live").clone();
        self.commit(State::Preparing, v.reason.as_deref(), v.offers, v.flags);
        let r = self.rec().expect("committed");
        r.stage = Some(stage.to_string());
        r.progress = Some(fraction);
        true
    }

    /// RDY-20: publish only validated whole-song decodable artefacts of the current attempt.
    pub fn complete(&mut self, t: Ticket, art: &Artefacts) -> bool {
        if !self.live(t) {
            return false;
        }
        let ok = art.duration_s > 0.0
            && art.covered_s >= art.duration_s
            && art.accompaniment_decodable
            && art.flags.iter().all(|f| SUPPORTED_FLAGS.contains(&f.as_str()));
        if !ok {
            return self.fail(t, "INCOMPLETE", Some(&[]));
        }
        if art.flags.is_empty() {
            return self.commit(State::Playable, None, vec![], vec![]);
        }
        self.commit(State::PlayableReduced, art.reason.as_deref(), base_plus::<&str>(&[]), art.flags.clone())
    }

    /// RDY-21: `failed` or `fallback-offered` with reason and offers; `applicable` = the conditional
    /// offers that apply (None = none: v1 has no capability that supplies one, RDY-13). False if stale.
    pub fn fail(&mut self, t: Ticket, reason: &str, applicable: Option<&[String]>) -> bool {
        if !self.live(t) {
            return false;
        }
        let offers = match applicable {
            Some(a) => base_plus(a),
            None => base_plus::<&str>(&[]),
        };
        let state = if is_fallback_reason(reason) && (offers.len() > 2 || reason == "CACHE_CORRUPT") { State::FallbackOffered } else { State::Failed };
        self.commit(state, Some(reason), offers, vec![])
    }

    // -- cancel / invalidate / restart (RDY-22, 23, 24) -------------------------------------
    pub fn cancel(&mut self) -> bool {
        let active = matches!(self.state(), Some(State::Queued | State::Preparing));
        active && self.commit(State::NotPrepared, Some("CANCELLED"), base_plus::<&str>(&[]), vec![])
    }

    fn invalidate(&mut self) {
        let r = self.rec().expect("auto state has a record");
        r.generation = r.generation.saturating_add(1);
        self.commit(State::NotPrepared, Some("INVALIDATED"), base_plus::<&str>(&[]), vec![]);
    }

    /// RDY-23: a pipeline version change invalidates the automatic result.
    pub fn set_pipeline(&mut self, version: &str) {
        self.pipeline = version.to_string();
        if self.state().is_some_and(State::is_auto) {
            self.invalidate();
        }
    }

    /// RDY-22: the source changed; false if there is no automatic result.
    pub fn invalidate_source(&mut self) -> bool {
        let auto = self.state().is_some_and(State::is_auto);
        if auto {
            self.invalidate();
        }
        auto
    }

    /// Process restart over the surviving value (RDY-24). A stored pipeline differing from
    /// `pipeline` invalidates the automatic result (RDY-23, `INVALIDATED` in the history); a
    /// queued/preparing request is an intent, not a result, so it stands: it is queued again as a
    /// new attempt of the new generation (claimed if `resume`; RDY-37, ADR-0041 item 5). Otherwise
    /// a queued/preparing attempt restarts from the beginning under a new attempt number, which
    /// fences the lost worker. `resume` false = the restart cannot proceed, RDY-21 applies (A-3).
    pub fn restart(&mut self, resume: bool, pipeline: &str) {
        let stale = self.pipeline != pipeline;
        self.pipeline = pipeline.to_string();
        match self.state() {
            Some(s) if stale && s.is_auto() => {
                self.invalidate();
                if matches!(s, State::Queued | State::Preparing) && self.request(true).is_ok() && resume {
                    self.claim();
                }
            }
            Some(State::Queued | State::Preparing) => {
                let r = self.rec().expect("active has a record");
                r.attempt = r.attempt.saturating_add(1);
                self.commit(State::Queued, Some("INTERRUPTED"), base_plus::<&str>(&[]), vec![]);
                if resume {
                    self.claim();
                } else {
                    self.commit(State::Failed, Some("INTERRUPTED"), base_plus::<&str>(&[]), vec![]);
                }
            }
            _ => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn art(covered: f64) -> Artefacts {
        Artefacts { duration_s: 100.0, covered_s: covered, accompaniment_decodable: true, flags: vec![], reason: None }
    }

    fn preparing() -> (Readiness, Ticket) {
        let mut m = Readiness::new("p1");
        assert!(m.discover_audio());
        let t = m.request(false).unwrap().unwrap();
        (m, t)
    }

    #[test]
    fn completes_to_playable() {
        let (mut m, t) = preparing();
        assert!(m.complete(t, &art(100.0)));
        assert_eq!(m.state(), Some(State::Playable));
        assert!(m.view().unwrap().state.is_playable());
    }

    #[test]
    fn truncated_artefacts_fail_incomplete() {
        let (mut m, t) = preparing();
        assert!(m.complete(t, &art(99.0)));
        let v = m.view().unwrap();
        assert_eq!((v.state, v.reason.as_deref()), (State::Failed, Some("INCOMPLETE")));
        assert_eq!(v.offers, ["CLASSIC", "RETRY"]);
    }

    #[test]
    fn late_completion_of_fenced_attempt_changes_nothing() {
        let (mut m, t1) = preparing();
        assert!(m.cancel());
        assert!(!m.complete(t1, &art(100.0)));
        let t2 = m.request(false).unwrap().unwrap();
        assert!(!m.complete(t1, &art(100.0)));
        assert!(!m.fail(t1, "STAGE_CRASH", None));
        assert!(!m.report_progress(t1, "decode", 0.5));
        assert_eq!(m.state(), Some(State::Preparing));
        assert!(m.complete(t2, &art(100.0)));
        assert!(!m.complete(t2, &art(100.0)), "completed ticket is spent");
    }

    #[test]
    fn restart_fences_old_worker() {
        let (mut m, t) = preparing();
        m.restart(true, "p1");
        assert_eq!(m.state(), Some(State::Preparing));
        assert!(!m.complete(t, &art(100.0)));
        assert_eq!(m.history(), ["INTERRUPTED"]);
    }

    #[test]
    fn pipeline_change_invalidates_and_fences() {
        let (mut m, t) = preparing();
        m.set_pipeline("p2");
        assert!(!m.complete(t, &art(100.0)));
        assert_eq!(m.view().unwrap().reason.as_deref(), Some("INVALIDATED"));
    }

    /// RDY-37, ADR-0041 item 5: a request survives a version change as a new attempt, a result does not.
    #[test]
    fn version_change_across_a_restart_keeps_the_request_and_drops_the_result() {
        let (mut m, t) = preparing();
        m.restart(true, "p2");
        let v = m.view().unwrap();
        assert_eq!((v.state, v.reason.as_deref(), v.offers.len()), (State::Preparing, None, 0));
        assert_eq!(m.history(), ["INVALIDATED"]);
        assert!(!m.complete(t, &art(100.0)), "the old attempt is fenced");
        let t2 = m.live_ticket().unwrap();
        assert!(m.complete(t2, &art(100.0)));
        m.restart(true, "p3");
        let v = m.view().unwrap();
        assert_eq!((v.state, v.reason.as_deref()), (State::NotPrepared, Some("INVALIDATED")));
    }

    #[test]
    fn rejected_transitions_have_no_effect() {
        let mut m = Readiness::new("p1");
        assert_eq!(m.request(false), Err(()));
        assert!(m.discover_classic(true));
        assert_eq!(m.request(true), Err(()));
        assert!(!m.discover_audio());
        assert_eq!(m.state(), Some(State::ClassicValid));
        assert!(!m.cancel() && !m.invalidate_source());
        assert_eq!(m.claim(), None);
    }

    #[test]
    fn extreme_inputs_do_not_panic() {
        let (mut m, t) = preparing();
        let bad = Artefacts { duration_s: f64::NAN, covered_s: f64::INFINITY, ..art(0.0) };
        assert!(m.complete(t, &bad));
        assert_eq!(m.state(), Some(State::Failed));
    }
}
