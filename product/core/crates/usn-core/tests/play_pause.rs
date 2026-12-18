// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Arm `pause-in-product` of DR-EX14-process (WP-M5-10): with `USN_EXPERIMENT_PLAY_PAUSE=1` the
//! queue starts no job while a song plays, a running worker is stopped (SIGSTOP) for the play and
//! continued after it. One test, own process: the switch and the play state are process-wide.

use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};
use usn_core::prepare::{self, PIPELINE, RATE};
use usn_core::queue::Queue;
use usn_core::wav;

fn wait(what: &str, mut ok: impl FnMut() -> bool) {
    let t = Instant::now();
    while !ok() {
        assert!(t.elapsed() < Duration::from_secs(20), "timeout: {what}");
        std::thread::sleep(Duration::from_millis(20));
    }
}

fn state_of(pid: u32) -> char {
    let out = std::process::Command::new("ps").args(["-o", "stat=", "-p", &pid.to_string()]).output().unwrap();
    String::from_utf8_lossy(&out.stdout).trim().chars().next().unwrap_or('?')
}

fn write_worker(dir: &Path) -> PathBuf {
    let body = format!(
        r#"#!/bin/sh
while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo $$ > '{dir}/pid'
echo '{{"event":"progress","stage":"separate","progress":0.1}}'
while [ -e '{dir}/hold' ]; do sleep 0.02; done
mkdir -p "$out"; printf '#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n: 0 2 0 la \nE\n' > "$out/song.txt"
echo '{{"schema":"usn.contour-ref/0","frames":[]}}' > "$out/contour.json"
echo '{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":0.1,"note_coverage":[[0,2]],"flags":[],"reason":null}}' > "$out/prep.json"
echo '{{"event":"done","flags":[],"reason":null}}'
"#,
        dir = dir.display()
    );
    let path = dir.join("worker.sh");
    std::fs::write(&path, body).unwrap();
    path
}

#[test]
fn a_song_in_play_holds_the_queue_and_stops_the_worker() {
    std::env::set_var("USN_EXPERIMENT_PLAY_PAUSE", "1");
    let d = std::env::temp_dir().join(format!("usn-play-pause-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&d);
    std::fs::create_dir_all(&d).unwrap();
    let tone: Vec<i16> = (0..4410).map(|i| ((i as f64 * 0.06).sin() * 8000.0) as i16).collect();
    std::fs::write(d.join("a"), wav::encode(RATE, 1, &tone)).unwrap();
    std::fs::write(d.join("hold"), "").unwrap();
    let cmd = vec!["sh".to_string(), write_worker(&d).display().to_string()];
    let mut q = Queue::open(d.join("store"), Some(cmd));

    // play first: the song waits, nothing starts
    prepare::set_play_active(true);
    q.add(&d.join("a")).unwrap();
    for _ in 0..15 {
        q.poll();
        std::thread::sleep(Duration::from_millis(20));
    }
    assert!(q.running().is_none() && q.waiting() == 1 && !d.join("pid").exists());

    // the play ends: the worker starts
    prepare::set_play_active(false);
    wait("worker started", || {
        q.poll();
        d.join("pid").exists()
    });
    let pid: u32 = std::fs::read_to_string(d.join("pid")).unwrap().trim().parse().unwrap();
    assert_ne!(state_of(pid), 'T');

    // the next play stops it: it cannot finish although nothing holds it any more
    prepare::set_play_active(true);
    wait("worker stopped", || state_of(pid) == 'T');
    std::fs::remove_file(d.join("hold")).unwrap();
    for _ in 0..25 {
        assert!(q.poll().is_none());
        std::thread::sleep(Duration::from_millis(20));
    }
    assert_eq!(state_of(pid), 'T');

    // and the end of the play lets it finish
    prepare::set_play_active(false);
    let mut done = None;
    wait("worker finished", || {
        done = q.poll();
        done.is_some()
    });
    assert!(done.unwrap().prepared.is_some());
    let _ = std::fs::remove_dir_all(&d);
}
