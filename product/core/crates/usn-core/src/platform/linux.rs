// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
use super::ProcessStats;
use std::path::PathBuf;

pub fn monotonic_ns() -> u64 {
    let mut ts = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    // SAFETY: `ts` is a valid, writable timespec; CLOCK_MONOTONIC always exists on Linux.
    unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut ts) };
    ts.tv_sec as u64 * 1_000_000_000 + ts.tv_nsec as u64
}

pub fn thread_sched() -> super::ThreadSched {
    // SAFETY: an all-zero rusage is a valid value of the plain struct.
    let mut u: libc::rusage = unsafe { std::mem::zeroed() };
    // SAFETY: `u` is valid and writable; the two other calls take no pointers.
    let (policy, tid) = unsafe {
        libc::getrusage(libc::RUSAGE_THREAD, &mut u);
        (libc::sched_getscheduler(0), libc::syscall(libc::SYS_gettid))
    };
    super::ThreadSched {
        tid: tid as u64,
        policy: policy & !libc::SCHED_RESET_ON_FORK,
        minor_faults: u.ru_minflt as u64,
        major_faults: u.ru_majflt as u64,
        preemptions: u.ru_nivcsw as u64,
    }
}

pub fn thread_cpu_ns() -> u64 {
    let mut ts = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    // SAFETY: `ts` is a valid, writable timespec; CLOCK_THREAD_CPUTIME_ID always exists on Linux.
    unsafe { libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut ts) };
    ts.tv_sec as u64 * 1_000_000_000 + ts.tv_nsec as u64
}

/// XDG Base Directory: `$XDG_STATE_HOME` or `~/.local/state`, below `usn/`.
pub fn tolerate_realtime_budget() {
    // SAFETY: setting a signal to SIG_IGN installs no handler code.
    unsafe { libc::signal(libc::SIGXCPU, libc::SIG_IGN) };
}

pub fn state_dir() -> PathBuf {
    let base = std::env::var_os("XDG_STATE_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local/state")))
        .unwrap_or_else(std::env::temp_dir);
    base.join("usn")
}

/// XDG Base Directory: `$XDG_CONFIG_HOME` or `~/.config`, below `usn/`.
pub fn config_dir() -> PathBuf {
    let base = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".config")))
        .unwrap_or_else(std::env::temp_dir);
    base.join("usn")
}

/// XDG Base Directory: `$XDG_DATA_HOME` or `~/.local/share`, below `usn/`.
pub fn data_dir() -> PathBuf {
    let base = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local/share")))
        .unwrap_or_else(std::env::temp_dir);
    base.join("usn")
}

/// Priority of the preparation worker process. `Nice19` is shipped; the other two are arms of
/// experiment DR-EX14-priority (WP-M5-08), selected only by `USN_EXPERIMENT_WORKER_POLICY`
/// (`batch`: SCHED_BATCH plus nice 19; `cgroup`: nice 19 as inherited from the spawning thread,
/// moved into the cgroup directory named by `USN_EXPERIMENT_WORKER_CGROUP`). Unset or anything
/// else: `Nice19`.
#[derive(Debug, PartialEq, Eq)]
enum WorkerPolicy {
    Nice19,
    Batch,
    Cgroup(std::ffi::CString),
}

fn worker_policy(policy: Option<&str>, cgroup: Option<&str>) -> WorkerPolicy {
    match (policy, cgroup) {
        (Some("batch"), _) => WorkerPolicy::Batch,
        (Some("cgroup"), Some(dir)) => std::ffi::CString::new(format!("{dir}/cgroup.procs"))
            .map_or(WorkerPolicy::Nice19, WorkerPolicy::Cgroup),
        _ => WorkerPolicy::Nice19,
    }
}

pub fn spawn_background(cmd: &mut std::process::Command) -> std::io::Result<std::process::Child> {
    use std::os::unix::process::CommandExt;
    // read before the fork: the closure below may only make async-signal-safe calls
    let policy = worker_policy(
        std::env::var("USN_EXPERIMENT_WORKER_POLICY").ok().as_deref(),
        std::env::var("USN_EXPERIMENT_WORKER_CGROUP").ok().as_deref(),
    );
    // SAFETY: only async-signal-safe calls between fork and exec (nice, sched_setscheduler,
    // open, write, close, prctl); nothing allocates.
    unsafe {
        cmd.pre_exec(move || {
            match &policy {
                WorkerPolicy::Nice19 => {
                    libc::nice(19);
                }
                WorkerPolicy::Batch => {
                    let param = libc::sched_param { sched_priority: 0 };
                    libc::sched_setscheduler(0, libc::SCHED_BATCH, &param);
                    libc::nice(19);
                }
                WorkerPolicy::Cgroup(procs) => {
                    // "0" moves the writing process itself; a failure leaves the worker in the
                    // product's cgroup, which the experiment records (`worker_cgroups`)
                    let fd = libc::open(procs.as_ptr(), libc::O_WRONLY);
                    if fd >= 0 {
                        libc::write(fd, b"0".as_ptr().cast(), 1);
                        libc::close(fd);
                    }
                }
            }
            if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL as libc::c_ulong, 0, 0, 0) != 0 {
                return Err(std::io::Error::last_os_error());
            }
            Ok(())
        });
    }
    cmd.spawn()
}

/// Stop (`stop`) or continue a process (SIGSTOP / SIGCONT); arm `pause-in-product` of
/// DR-EX14-process. False when the signal could not be sent.
pub fn signal_process(pid: u32, stop: bool) -> bool {
    let sig = if stop { libc::SIGSTOP } else { libc::SIGCONT };
    // SAFETY: plain syscall; a pid that ended meanwhile gives ESRCH.
    unsafe { libc::kill(pid as libc::pid_t, sig) == 0 }
}

/// CPUs a process may run on (`sched_getaffinity` of its main thread).
pub fn cpus_of(pid: u32) -> Option<Vec<usize>> {
    // SAFETY: cpu_set_t is plain data; the kernel fills at most its size.
    unsafe {
        let mut set: libc::cpu_set_t = std::mem::zeroed();
        if libc::sched_getaffinity(pid as libc::pid_t, std::mem::size_of_val(&set), &mut set) != 0 {
            return None;
        }
        let cpus: Vec<usize> = (0..libc::CPU_SETSIZE as usize).filter(|&c| libc::CPU_ISSET(c, &set)).collect();
        (!cpus.is_empty()).then_some(cpus)
    }
}

/// Restrict every thread of a process to `cpus`. Threads the process starts later inherit the
/// mask of their creator; returns whether every existing thread took it.
pub fn set_cpus_of(pid: u32, cpus: &[usize]) -> bool {
    // SAFETY: cpu_set_t is plain data; CPU_SET stays inside the set (indices below CPU_SETSIZE).
    let set = unsafe {
        let mut set: libc::cpu_set_t = std::mem::zeroed();
        for &c in cpus.iter().filter(|&&c| c < libc::CPU_SETSIZE as usize) {
            libc::CPU_SET(c, &mut set);
        }
        set
    };
    let Ok(dir) = std::fs::read_dir(format!("/proc/{pid}/task")) else { return false };
    let mut all = true;
    for tid in dir.flatten().filter_map(|e| e.file_name().to_str()?.parse::<libc::pid_t>().ok()) {
        // SAFETY: plain syscall on a thread id; a thread that ended meanwhile gives ESRCH.
        let ok = unsafe { libc::sched_setaffinity(tid, std::mem::size_of_val(&set), &set) } == 0;
        all &= ok || !std::path::Path::new(&format!("/proc/{pid}/task/{tid}")).exists();
    }
    all
}

/// CPUs each thread of a process may run on (tests of the worker limit).
pub fn thread_cpus_of(pid: u32) -> Vec<Vec<usize>> {
    let Ok(dir) = std::fs::read_dir(format!("/proc/{pid}/task")) else { return Vec::new() };
    dir.flatten()
        .filter_map(|e| e.file_name().to_str()?.parse::<u32>().ok())
        .filter_map(cpus_of)
        .collect()
}

pub fn lower_thread_priority() {
    // SAFETY: plain syscalls; PRIO_PROCESS with a thread id addresses that thread only.
    unsafe {
        let tid = libc::syscall(libc::SYS_gettid) as libc::id_t;
        libc::setpriority(libc::PRIO_PROCESS, tid, 19);
    }
}

/// Nice value of the calling thread (tests).
#[cfg(test)]
pub fn thread_nice() -> i32 {
    unsafe {
        let tid = libc::syscall(libc::SYS_gettid) as libc::id_t;
        libc::getpriority(libc::PRIO_PROCESS, tid)
    }
}

pub fn killed(status: &std::process::ExitStatus) -> bool {
    std::os::unix::process::ExitStatusExt::signal(status) == Some(libc::SIGKILL)
}

fn status_kib(status: &str, key: &str) -> Option<u64> {
    status.lines().find_map(|l| l.strip_prefix(key)?.trim().strip_suffix("kB")?.trim().parse().ok())
}

fn cpu_ms_from_stat(stat: &str, ticks_per_s: u64) -> Option<u64> {
    // fields after the last ')' : state is field 3; utime/stime are fields 14/15
    let rest = stat.rsplit_once(')')?.1;
    let f: Vec<&str> = rest.split_whitespace().collect();
    let ut: u64 = f.get(11)?.parse().ok()?;
    let st: u64 = f.get(12)?.parse().ok()?;
    Some((ut + st) * 1000 / ticks_per_s)
}

pub fn process_stats() -> Option<ProcessStats> {
    let status = std::fs::read_to_string("/proc/self/status").ok()?;
    let stat = std::fs::read_to_string("/proc/self/stat").ok()?;
    Some(ProcessStats {
        rss_kib: status_kib(&status, "VmRSS:")?,
        peak_rss_kib: status_kib(&status, "VmHWM:")?,
        cpu_ms: cpu_ms_from_stat(&stat, 100)?, // USER_HZ is 100 on Linux
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_proc_formats() {
        assert_eq!(status_kib("Name:\tx\nVmHWM:\t  1234 kB\nVmRSS:\t 99 kB\n", "VmHWM:"), Some(1234));
        let stat = "1 (a b) c) S 0 0 0 0 0 0 0 0 0 0 250 50 0 0 0";
        assert_eq!(cpu_ms_from_stat(stat, 100), Some(3000));
    }

    #[test]
    fn own_process_stats_are_available() {
        let s = process_stats().expect("/proc readable");
        assert!(s.rss_kib > 0 && s.peak_rss_kib >= s.rss_kib);
    }

    #[test]
    fn state_dir_honours_xdg() {
        // read-only check on whatever the environment gives; always ends with usn
        assert!(state_dir().ends_with("usn"));
    }

    #[test]
    fn worker_policy_defaults_to_the_shipped_one() {
        assert_eq!(worker_policy(None, None), WorkerPolicy::Nice19);
        assert_eq!(worker_policy(Some("other"), Some("/x")), WorkerPolicy::Nice19);
        assert_eq!(worker_policy(Some("cgroup"), None), WorkerPolicy::Nice19);
        assert_eq!(worker_policy(Some("batch"), None), WorkerPolicy::Batch);
        assert_eq!(
            worker_policy(Some("cgroup"), Some("/c")),
            WorkerPolicy::Cgroup(std::ffi::CString::new("/c/cgroup.procs").unwrap())
        );
    }

    /// (nice, scheduling policy) of a child spawned the way the preparation worker is.
    fn spawned_with(policy: &str) -> (String, String) {
        static LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());
        let _g = LOCK.lock().unwrap_or_else(|e| e.into_inner());
        std::env::set_var("USN_EXPERIMENT_WORKER_POLICY", policy);
        let mut cmd = std::process::Command::new("sh");
        cmd.args(["-c", "cut -d' ' -f19 /proc/$$/stat; chrt -p $$ | head -1"]);
        cmd.stdout(std::process::Stdio::piped());
        let child = super::spawn_background(&mut cmd).unwrap();
        std::env::remove_var("USN_EXPERIMENT_WORKER_POLICY");
        let out = child.wait_with_output().unwrap();
        let text = String::from_utf8_lossy(&out.stdout).to_string();
        let mut lines = text.lines();
        (lines.next().unwrap_or("").into(), lines.next().unwrap_or("").into())
    }

    #[test]
    fn spawned_worker_has_the_policy_of_the_switch() {
        let (nice, policy) = spawned_with("");
        assert_eq!(nice, "19");
        assert!(policy.contains("SCHED_OTHER"), "{policy}");
        let (nice, policy) = spawned_with("batch");
        assert_eq!(nice, "19");
        assert!(policy.contains("SCHED_BATCH"), "{policy}");
    }

    #[test]
    fn lowering_one_thread_leaves_the_others_alone() {
        let before = super::thread_nice();
        let lowered = std::thread::spawn(|| {
            super::lower_thread_priority();
            super::thread_nice()
        })
        .join()
        .unwrap();
        assert_eq!(lowered, 19);
        assert_eq!(super::thread_nice(), before);
    }
}
