---
id: ADR-0006
title: Song corpus stays outside the public repository
status: accepted
date: 2026-11-29
authority: CEO
reversibility: low
traces: [CEO-05, CEO-34, src-02 content constraints]
supersedes: []
superseded_by: null
---

## Decision
The ~500-song UltraStar corpus (audio, video, covers, .txt with lyrics) is stored locally outside the repository; tools locate it via the environment variable USN_CORPUS_DIR. Only tooling, lyric-free manifests (hashes, durations, non-lyric metadata) and aggregated metrics may be committed. Per-song outputs containing lyrics or audio stay outside the repository (e.g. under USN_WORK_DIR).

## Consequences
CI cannot run corpus-based evaluations; they run locally on the development PC and publish aggregated reports. A small synthetic or freely licensed fixture set is needed for CI tests.
