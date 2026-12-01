// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Latency calibration estimator (ML-C18, DR-IF06): offset from cue and response timestamps on one
//! clock. Pure computation, no audio device, no I/O. Implements the prototype assumptions P-1..P-6
//! of the tooling reference (tools/src/usn/latcal.py) as exercised by tests/conformance/latcal.

mod json;

pub use json::parse_events;

const MIN_USED: usize = 8;
const MIN_USED_FRACTION: f64 = 0.5;
const OUTLIER_K: f64 = 3.5;
const OUTLIER_FLOOR_S: f64 = 0.010;
const MIN_PERIOD_S: f64 = 0.6;
const AMBIGUITY_FRACTION: f64 = 0.4;
const CLOCK_JUMP_S: f64 = 0.050;
const MAX_SPREAD_S: f64 = 0.040;
const MIN_CONCENTRATION: f64 = 0.5;

/// Calibration result; `offset_ms`/`spread_ms` are `None` when not computable.
#[derive(Debug, Clone, PartialEq)]
pub struct Report {
    pub n_cues: usize,
    pub n_responses: usize,
    pub n_used: usize,
    pub n_rejected: usize,
    pub offset_ms: Option<f64>,
    pub spread_ms: Option<f64>,
    pub accepted: bool,
    pub reason: &'static str,
}

impl Report {
    pub fn to_json(&self) -> String {
        let num = |v: Option<f64>| v.map_or("null".to_string(), |x| format!("{x}"));
        format!(
            "{{\"n_cues\": {}, \"n_responses\": {}, \"n_used\": {}, \"n_rejected\": {}, \"offset_ms\": {}, \"spread_ms\": {}, \"accepted\": {}, \"reason\": \"{}\"}}",
            self.n_cues, self.n_responses, self.n_used, self.n_rejected,
            num(self.offset_ms), num(self.spread_ms), self.accepted, self.reason
        )
    }
}

fn sorted(v: &[f64]) -> Vec<f64> {
    let mut s = v.to_vec();
    s.sort_by(f64::total_cmp);
    s
}

fn median(v: &[f64]) -> f64 {
    let s = sorted(v);
    let m = s.len() / 2;
    if s.len() % 2 == 1 { s[m] } else { (s[m - 1] + s[m]) / 2.0 }
}

fn mean(v: &[f64]) -> f64 {
    v.iter().sum::<f64>() / v.len() as f64
}

fn sd(v: &[f64]) -> f64 {
    let m = mean(v);
    (v.iter().map(|x| (x - m) * (x - m)).sum::<f64>() / (v.len() - 1) as f64).sqrt()
}

/// Index of the cue nearest to `t` (ties go to the earlier cue); `cues` sorted, nonempty.
fn nearest(cues: &[f64], t: f64) -> usize {
    let i = cues.partition_point(|&c| c < t);
    if i == 0 {
        0
    } else if i == cues.len() {
        cues.len() - 1
    } else if cues[i] - t < t - cues[i - 1] {
        i
    } else {
        i - 1
    }
}

fn report(n_cues: usize, n_resp: usize, used: &[(f64, f64)], reason: &'static str) -> Report {
    let offs: Vec<f64> = used.iter().map(|p| p.1).collect();
    let r6 = |x: f64| (x * 1e9).round() / 1e6;
    let offset = (!offs.is_empty()).then(|| r6(median(&offs))).filter(|x| x.is_finite());
    let spread = (offs.len() > 1).then(|| r6(sd(&offs))).filter(|x| x.is_finite());
    Report {
        n_cues,
        n_responses: n_resp,
        n_used: offs.len(),
        n_rejected: n_resp - offs.len(),
        offset_ms: offset,
        spread_ms: spread,
        accepted: reason == "ok",
        reason,
    }
}

/// Robust offset, spread, counts and `accepted` or a reason code. Non-finite input is refused
/// (`too_few`, no offset).
pub fn estimate(cues_s: &[f64], responses_s: &[f64]) -> Report {
    let (nc, nr) = (cues_s.len(), responses_s.len());
    if nc < 2 || nr == 0 || !cues_s.iter().chain(responses_s).all(|x| x.is_finite()) {
        return report(nc, nr, &[], "too_few");
    }
    let (cues, resp) = (sorted(cues_s), sorted(responses_s));
    let gaps: Vec<f64> = cues.windows(2).map(|w| w[1] - w[0]).collect();
    let period = median(&gaps);
    if !(period > 0.0 && period.is_finite()) {
        return report(nc, nr, &[], "too_few");
    }
    // P-1: circular centre of the phases, then nearest-cue pairing around it
    let tau = 2.0 * std::f64::consts::PI;
    let (mut sx, mut sy) = (0.0, 0.0);
    for &r in &resp {
        let ph = tau * (r - cues[nearest(&cues, r)]) / period;
        sx += ph.cos();
        sy += ph.sin();
    }
    let concentration = sx.hypot(sy) / nr as f64;
    let centre = sy.atan2(sx) * period / tau;
    let mut best: std::collections::BTreeMap<usize, f64> = Default::default();
    for &r in &resp {
        let k = nearest(&cues, r - centre);
        let d = r - cues[k];
        if (d - centre).abs() <= period / 2.0
            && best.get(&k).is_none_or(|b| (d - centre).abs() < (b - centre).abs())
        {
            best.insert(k, d);
        }
    }
    let mut pairs: Vec<(f64, f64)> = best.into_iter().map(|(k, d)| (cues[k], d)).collect();
    // P-2: outliers
    if !pairs.is_empty() {
        let offs: Vec<f64> = pairs.iter().map(|p| p.1).collect();
        let med = median(&offs);
        let mad = median(&offs.iter().map(|d| (d - med).abs()).collect::<Vec<_>>());
        let lim = (OUTLIER_K * 1.4826 * mad).max(OUTLIER_FLOOR_S);
        pairs.retain(|p| (p.1 - med).abs() <= lim);
    }
    // P-3: too few
    if pairs.len() < MIN_USED || (pairs.len() as f64) < MIN_USED_FRACTION * nc as f64 {
        return report(nc, nr, &pairs, "too_few");
    }
    let offs: Vec<f64> = pairs.iter().map(|p| p.1).collect();
    let offset = median(&offs);
    let (a, b) = offs.split_at(offs.len() / 2);
    let reason = if period < MIN_PERIOD_S || offset.abs() >= AMBIGUITY_FRACTION * period {
        "ambiguous_period" // P-4
    } else if (median(a) - median(b)).abs() > CLOCK_JUMP_S.max(sd(a) + sd(b)) {
        "clock_jump" // P-5 (2 * mean of the half SDs)
    } else if sd(&offs) > MAX_SPREAD_S || concentration < MIN_CONCENTRATION {
        "too_scattered" // P-6
    } else {
        "ok"
    };
    report(nc, nr, &pairs, reason)
}
