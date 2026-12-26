// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Platform layer (DR-IF16, DR-AP07): the only place with OS-specific code (paths, /proc,
//! environment conventions). The rest of the product calls these functions. Linux is the only
//! implemented target (SYS-25); other targets get a std-only fallback so the core still builds.
//! A source scan in product/tests enforces that no `cfg(target_os` or `/proc` appears elsewhere.

use std::path::PathBuf;

#[cfg(target_os = "linux")]
mod linux;
#[cfg(target_os = "linux")]
use linux as imp;
#[cfg(all(target_os = "linux", feature = "device"))]
mod pw_default;
#[cfg(not(target_os = "linux"))]
mod fallback;
#[cfg(not(target_os = "linux"))]
use fallback as imp;

/// Node name of the default source of the audio system (PipeWire); none where it cannot be asked.
/// The caller keeps a cpal PipeWire host alive.
#[cfg(feature = "device")]
pub(crate) fn default_source_node() -> Option<String> {
    imp::default_source_node()
}

/// Monotonic nanoseconds. On Linux the system's `CLOCK_MONOTONIC`: the clock of PipeWire's
/// stream timestamps and of external measurement tooling (`usn-productrun`), so product times
/// compare with theirs. Other targets count from the first call in this process.
pub fn monotonic_ns() -> u64 {
    imp::monotonic_ns()
}

/// CPU time of the calling thread (ns): time it was preempted is not counted. For benchmarks and
/// the audio trace; 0 on targets without such a clock.
pub(crate) fn thread_cpu_ns() -> u64 {
    imp::thread_cpu_ns()
}

/// Scheduling state of the calling thread, for the audio trace. Zeros where the platform has none.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct ThreadSched {
    pub tid: u64,
    /// Scheduling policy (Linux: 0 other, 1 FIFO, 2 round robin), without flags.
    pub policy: i32,
    pub minor_faults: u64,
    pub major_faults: u64,
    pub preemptions: u64,
}

impl ThreadSched {
    /// A realtime policy: the thread is not held back by ordinary load.
    pub fn realtime(&self) -> bool {
        matches!(self.policy, 1 | 2)
    }
}

/// Cheap system calls only: callable from the audio callback.
pub fn thread_sched() -> ThreadSched {
    imp::thread_sched()
}

/// Monotonic milliseconds, the `t_ms` of the event log.
pub fn monotonic_ms() -> u64 {
    monotonic_ns() / 1_000_000
}

/// Per-user state directory for event logs (XDG state home on Linux).
pub fn state_dir() -> PathBuf {
    imp::state_dir()
}

/// Per-user configuration directory for preferences (XDG config home on Linux).
pub fn config_dir() -> PathBuf {
    imp::config_dir()
}

/// Per-user data directory for prepared songs and models (XDG data home on Linux).
pub fn data_dir() -> PathBuf {
    imp::data_dir()
}

/// Start a background helper process (song preparation, ADR-0032): lowest CPU priority. On Linux
/// it is started without `fork` (#749), and the worker (`usn-prep`) ends itself with the game.
pub fn spawn_background(cmd: &mut std::process::Command) -> std::io::Result<std::process::Child> {
    imp::spawn_background(cmd)
}

/// CPUs a process may run on; `None` where the platform has no such mask.
pub fn cpus_of(pid: u32) -> Option<Vec<usize>> {
    imp::cpus_of(pid)
}

/// Restrict all threads of a process to the given CPUs (TL-K5: one core for the worker while a
/// song plays); false when the platform cannot or a thread refused.
pub fn set_cpus_of(pid: u32, cpus: &[usize]) -> bool {
    imp::set_cpus_of(pid, cpus)
}

/// CPUs each thread of a process may run on (tests of the worker limit).
pub fn thread_cpus_of(pid: u32) -> Vec<Vec<usize>> {
    imp::thread_cpus_of(pid)
}

/// Give the calling thread the lowest CPU priority: the in-process part of a background
/// preparation (decode) must not compete with the audio and game threads (TL-K5, DR-HW04).
/// On Linux the nice value is per thread; a helper process started from this thread inherits it.
pub fn lower_thread_priority() {
    imp::lower_thread_priority()
}

/// The system ended the process (on Linux: SIGKILL, as the out-of-memory killer sends it).
pub fn killed(status: &std::process::ExitStatus) -> bool {
    imp::killed(status)
}

/// Resource use of this process.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct ProcessStats {
    pub rss_kib: u64,
    pub peak_rss_kib: u64,
    /// User + system CPU time in milliseconds.
    pub cpu_ms: u64,
}

pub fn process_stats() -> Option<ProcessStats> {
    imp::process_stats()
}

/// Realtime promotion of the audio threads gives the process a CPU budget per uninterrupted run
/// (as little as one buffer); the default action of the signal at that budget ends the game.
/// Ignore it: the hard limit (200 ms) still stops a runaway realtime thread.
pub fn tolerate_realtime_budget() {
    imp::tolerate_realtime_budget()
}
