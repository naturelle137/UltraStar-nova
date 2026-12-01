// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! DR-IF07 stream JSON (`usn.pitch-frames/0`) written from detector frames.

use crate::detector::{Frame, DELAY_S, RATE_HZ};
use crate::json::float;

pub const SCHEMA: &str = "usn.pitch-frames/0";

pub fn to_json(frames: &[Frame]) -> String {
    let mut o = format!(
        "{{\"schema\":\"{SCHEMA}\",\"frame_rate_hz\":{RATE_HZ},\"algorithmic_delay_s\":{},\"frames\":[",
        float(DELAY_S)
    );
    for (i, f) in frames.iter().enumerate() {
        if i > 0 {
            o.push(',');
        }
        let f0 = f.f0_hz.map_or("null".to_string(), float);
        o.push_str(&format!(
            "{{\"t_s\":{},\"voiced\":{},\"f0_hz\":{f0},\"confidence\":{},\"onset\":{}}}",
            float(f.t_s),
            f.voiced,
            float(f.confidence),
            f.onset
        ));
    }
    o.push_str("]}");
    o
}
