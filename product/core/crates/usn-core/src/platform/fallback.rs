// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
use super::ProcessStats;
use std::path::PathBuf;

pub fn monotonic_ns() -> u64 {
    static EPOCH: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
    EPOCH.get_or_init(std::time::Instant::now).elapsed().as_nanos() as u64
}

pub fn tolerate_realtime_budget() {}

pub fn thread_cpu_ns() -> u64 {
    0
}

pub fn state_dir() -> PathBuf {
    std::env::temp_dir().join("usn")
}

pub fn config_dir() -> PathBuf {
    std::env::temp_dir().join("usn-config")
}

pub fn data_dir() -> PathBuf {
    std::env::temp_dir().join("usn-data")
}

pub fn spawn_background(cmd: &mut std::process::Command) -> std::io::Result<std::process::Child> {
    cmd.spawn()
}

pub fn cpus_of(_pid: u32) -> Option<Vec<usize>> {
    None
}

pub fn set_cpus_of(_pid: u32, _cpus: &[usize]) -> bool {
    false
}

pub fn thread_cpus_of(_pid: u32) -> Vec<Vec<usize>> {
    Vec::new()
}

pub fn lower_thread_priority() {}

pub fn killed(_status: &std::process::ExitStatus) -> bool {
    false
}

pub fn process_stats() -> Option<ProcessStats> {
    None
}

pub fn thread_sched() -> super::ThreadSched {
    super::ThreadSched::default()
}

#[cfg(feature = "device")]
pub fn default_source_node() -> Option<String> {
    None
}
