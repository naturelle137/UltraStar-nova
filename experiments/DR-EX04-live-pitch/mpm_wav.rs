// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! DR-EX04 / WP-M2-27 measurement helper (disposable spike, ADR-0022): `mpm_wav <in.wav>` prints the
//! DR-IF07 frame stream of the native MPM (`usn_pitch::mpm::analyze`, the product detector) on
//! stdout. The product's `usn-pitch` command still runs the walking-skeleton YIN.

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [path] = args.as_slice() else {
        eprintln!("usage: mpm_wav <in.wav>");
        std::process::exit(2);
    };
    let wav = usn_pitch::wav::parse(&std::fs::read(path).expect("read wav")).expect("wav");
    let frames = usn_pitch::mpm::analyze(&wav.samples, wav.sample_rate).expect("analyze");
    println!(
        "{}",
        usn_pitch::stream::with_timing(&frames, usn_pitch::mpm::RATE_HZ, usn_pitch::mpm::DELAY_S)
    );
}
