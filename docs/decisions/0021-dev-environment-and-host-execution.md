---
id: ADR-0021
title: Dev environment (distrobox usn-dev, uv), data directories by env var, host execution of measured runs
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-14, CEO-60, ADR-0006, ADR-0009, ADR-0018, SYS-05, SYS-32, ML-C19, ML-C21, DR-05, DR-DX01..DR-DX05, DR-AP05, R-24, R-25]
supersedes: []
superseded_by: null
---

## Context
- Host is Bazzite-DX (immutable Fedora atomic); HQ convention: one distrobox per project, `<name>-dev`, from `registry.fedoraproject.org/fedora-toolbox:44`, recorded in agent-hq `org/environment.md`. Host has uv, just, gamescope, PipeWire tools.
- Observation 2026-11-29: a process started via `distrobox enter` under a host `systemd-run --user --scope` runs in the container's cgroup, not in the scope (`/proc/self/cgroup` = container root); `systemd-run` is absent inside fedora-toolbox. RC-SIM (ADR-0018) therefore cannot constrain container-exec'd processes.
- ADR-0006 requires corpus and per-song outputs outside the repo (`USN_CORPUS_DIR`, `USN_WORK_DIR`). Model weights must never enter git. The dev PC disk is shared with other HQ projects (80 % used on 2026-11-29); HQ worktrees are deleted after jobs.

## Decision
- Build and develop inside distrobox `usn-dev` (fedora-toolbox:44), created idempotently by `scripts/dev/setup-distrobox.sh`.
- Run every RC-SIM-measured process on the host: tooling through host `uv` (uv-managed CPython); stack slices and product dev builds as host-runnable artefacts (bundled/relocatable libraries or a host-side user toolchain), checked per stack bundle in DR-EX02. Agents call `systemd-run` on the host, directly or via `distrobox-host-exec`. Backstop: a measured run with any measured PID outside the scope cgroup is invalid (KPI-11 (a)).
- Locate data only through environment variables: `USN_CORPUS_DIR` (owner corpus, read-only), `USN_WORK_DIR` (per-song outputs, caches, runs, scratch), `USN_MODEL_DIR` (downloaded weights, shared across worktrees). All three point outside the repository and outside HQ worktrees. Tools fail fast if a needed variable is unset. `.env.example` documents a layout (sibling data directory per HQ convention); `.env` stays gitignored.

## Alternatives considered
| Option | Why not |
|---|---|
| Measure inside the container with podman resource flags | `--cpuset-cpus` needs cpuset delegation (not delegated, ADR-0018); diverges from ADR-0018 mechanism; measures a dev environment, not the shipped artefact (SYS-32). |
| Develop directly on the host | Immutable host lacks compilers/dev libraries; layering packages on the host affects other projects. |
| Default data paths inside the repo (ignored dirs) | Lost with HQ worktree deletion; risk of committing media (R-01); duplicate model downloads per worktree. |
| Silent default paths when variables are unset | Hidden writes to unexpected disks (R-24); corpus jobs on wrong data. |

## Consequences
- RC-SIM wrapper (DR-N07a) implements the PID-in-scope check; slice and product builds must be host-runnable (gate in DR-EX02, DR-AD01). Sandboxed packaging can escape the scope too: Flatpak launches apps into a transient `app-flatpak-*` scope, so DR-TE13 has the gate "RC-SIM-measurable" and DR-EX18 checks PID membership per format (R-25).
- An HQ docs job adds `usn-dev` to agent-hq `org/environment.md`.
- Revisit if the product is only runnable inside a container/sandbox format whose processes can be placed in the scope by another verified mechanism, or if cpuset delegation becomes available.
