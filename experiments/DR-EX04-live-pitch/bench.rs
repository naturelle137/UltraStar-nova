// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! DR-EX04 part 2 CPU workload of the native MPM, the product live detector (disposable spike, ADR-0022):
//! `bench <in.wav> detect|noop` pushes 10 ms blocks through `usn_pitch::mpm::Detector` on one thread
//! and prints the CPU and wall time of that loop. Built by `dr_ex04.py p2-bench`.

use std::time::Instant;
use usn_pitch::mpm::Detector;

/// CPU time of this thread in seconds (first field of schedstat, ns).
fn cpu_s() -> f64 {
    let text = std::fs::read_to_string("/proc/thread-self/schedstat").expect("schedstat");
    text.split_whitespace().next().and_then(|v| v.parse::<f64>().ok()).expect("schedstat value") / 1e9
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [path, mode] = args.as_slice() else {
        eprintln!("usage: bench <in.wav> detect|noop");
        std::process::exit(2);
    };
    assert!(mode == "detect" || mode == "noop", "unknown mode");
    let wav = usn_pitch::wav::parse(&std::fs::read(path).expect("read wav")).expect("wav");
    let mut det = Detector::new(wav.sample_rate).expect("detector");
    let block = wav.sample_rate as usize / 100;
    let (wall, cpu) = (Instant::now(), cpu_s());
    let (mut frames, mut voiced) = (0u64, 0u64);
    for chunk in wav.samples.chunks(block) {
        if mode == "noop" {
            std::hint::black_box(chunk);
            continue;
        }
        det.push(chunk);
        while let Some(f) = det.pull() {
            frames += 1;
            voiced += u64::from(f.voiced);
        }
    }
    let (cpu, wall) = (cpu_s() - cpu, wall.elapsed().as_secs_f64());
    let audio = wav.samples.len() as f64 / f64::from(wav.sample_rate);
    let out = format!(
        "{{\"method\":\"{}\",\"audio_s\":{audio},\"frames\":{frames},\"voiced\":{voiced},\"loop_cpu_s\":{cpu},\"loop_wall_s\":{wall},\"cpu_share_one_core_pct\":{},\"wall_share_pct\":{}}}",
        if mode == "noop" { "noop" } else { "usn-pitch-mpm" },
        100.0 * cpu / audio,
        100.0 * wall / audio,
    );
    if let (Ok(run), Ok(work)) = (std::env::var("USN_RCSIM_RUN"), std::env::var("USN_WORK_DIR")) {
        // usn-rcsim does not store stdout: keep the value with the run record
        std::fs::write(format!("{work}/runs/{run}/cpu.json"), format!("{out}\n")).expect("cpu.json");
    }
    println!("{out}");
}
