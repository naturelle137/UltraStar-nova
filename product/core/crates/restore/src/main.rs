// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-restore score|monitor IN.wav OUT.wav`: run a restoration front over a recording (offline
//! A/B files, evaluation on recorded takes). OUT is 32-bit float mono, aligned with IN (the
//! look-ahead is removed). One-line JSON with the statistics on stdout. Exit 0 ok, 2 usage/input.

use std::process::ExitCode;

fn fail(msg: &str) -> ExitCode {
    eprintln!("usn-restore: {msg}");
    ExitCode::from(2)
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [mode, input, output] = args.as_slice() else {
        return fail("usage: usn-restore score|monitor IN.wav OUT.wav");
    };
    let wav = match std::fs::read(input).map_err(|e| e.to_string()).and_then(|b| usn_pitch::wav::parse(&b)) {
        Ok(w) => w,
        Err(e) => return fail(&e),
    };
    let rate = wav.sample_rate;
    let mut x = wav.samples;
    let (delay, extra) = match mode.as_str() {
        "score" => {
            let mut f = usn_restore::ScoreFront::new(rate);
            let d = f.delay();
            x.extend(std::iter::repeat_n(0.0, d));
            f.process(&mut x);
            let s = f.stats();
            (d, format!("\"repaired\":{},\"extrapolated\":{},\"too_long\":{},\"samples\":{},\"active_share\":{:.4}", s.repaired, s.extrapolated, s.too_long, s.samples, s.active_samples as f64 / s.total_samples.max(1) as f64))
        }
        "monitor" => {
            let mut f = usn_restore::MonitorFront::new(rate);
            let d = f.delay();
            x.extend(std::iter::repeat_n(0.0, d));
            x.iter_mut().for_each(|v| *v = f.run(*v));
            let (s, l) = (f.declip_stats(), f.low.stats);
            (
                d,
                format!(
                    "\"repaired\":{},\"extrapolated\":{},\"too_long\":{},\"samples\":{},\"active_share\":{:.4},\"burst_share\":{:.4},\"prox_db_end\":{:.2}",
                    s.repaired,
                    s.extrapolated,
                    s.too_long,
                    s.samples,
                    s.active_samples as f64 / s.total_samples.max(1) as f64,
                    l.burst_samples as f64 / l.total_samples.max(1) as f64,
                    l.prox_db
                ),
            )
        }
        _ => return fail("mode must be score or monitor"),
    };
    let y = &x[delay..];
    if let Err(e) = std::fs::write(output, usn_restore::wav::write_f32(y, rate)) {
        return fail(&e.to_string());
    }
    println!("{{\"mode\":\"{mode}\",\"rate\":{rate},\"delay\":{delay},{extra}}}");
    ExitCode::SUCCESS
}
