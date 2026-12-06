# Performance Engineering Policy

## Objective

Umbrella optimizes the device under real workloads, not benchmark peaks in isolation. A "powerful and smart" kernel means predictable interactive latency, sustainable throughput, memory and I/O behavior under pressure, and lower energy cost without bypassing hardware protections.

## Authority boundaries

- The kernel owns scheduling, memory management, reclaim/compaction, compression, I/O, network, driver, and thermal mechanisms.
- Userspace policy may discover capabilities and choose among supported controls, but must use bounded changes, verify read-back, attribute outcomes, and revert regressions.
- Thermal, battery, charging, voltage, AVB, dm-verity, and vendor module trust protections are not performance knobs.
- Missing, malformed, or unsupported controls must fail closed. Never infer a writable path from a device codename or from another ROM region.
- No fixed CPU/GPU overclock, voltage undervolt, thermal-limit bypass, or permanent frequency lock is accepted as a generic performance improvement.

## Workload model

Evaluate at least these operating classes independently:

| Workload | Primary objective | Guardrail |
|---|---|---|
| Interactive / app launch | wake-up and launch tail latency | no idle drain or thermal spike |
| Sustained gaming | stable frame pacing and low frame-time variance | no thermal-limit bypass; maintain long-run performance |
| Multitasking / memory pressure | low PSI full time, fewer direct-reclaim stalls | no OOM or foreground starvation |
| Storage-heavy work | low cold-read/write and random-I/O tail latency | preserve filesystem integrity and vendor UFS tuning |
| Background / idle | low energy use and prompt wake-up | do not impair alarms, networking or suspend |
| Charging / thermal load | predictable thermal behavior | charging and thermal controls remain authoritative |

## Measurement contract

Every optimization proposal must declare its target metric, expected mechanism, affected subsystem, possible regressions, rollback path, and a baseline before modifying code or configuration.

Record these where available:

- **Responsiveness:** app launch distribution, scheduler wake-up/runqueue delay, FrameTimeline frame-time p50/p95/p99. Average FPS alone is insufficient.
- **CPU pressure:** PSI some/full, context switches, scheduler delay, frequency residency and thermal cap state.
- **Memory:** PSI memory some/full, \`allocstall\`, \`pgscan_direct\`, \`pgsteal_direct\`, kswapd activity, \`compact_stall\`, zram original/compressed size and writeback.
- **Storage:** cache-controlled cold read, sequential write with fsync, random 4 KiB latency p50/p95/p99, queue state, and vendor cpq configuration.
- **Power/thermal:** battery current/energy over a fixed workload, battery and SoC temperatures, thermal throttling, CPU/GPU frequency residency.
- **Reliability:** kernel warnings/oops, watchdog, module load state, radio/camera/storage/charging behavior, suspend/resume and recovery.

Per-frame p99 must come from FrameTimeline or an equivalent frame-level source; do not substitute an average SDE measured-FPS node.

## A/B protocol

1. Use the same device, firmware, kernel source baseline, workload, app/data state, and instrumentation.
2. Match starting battery range, ambient/device temperature, and relevant CPU/bus clock conditions. Record unavoidable differences.
3. Separate cold-cache and warm-cache runs; never compare one against the other.
4. Perform repeated paired runs (minimum five where practical), alternate A/B order, and report every run plus median and spread.
5. Treat a result as an improvement only when it exceeds observed run-to-run noise and no critical metric regresses.
6. Test sustained workloads long enough to expose thermal equilibrium; short bursts cannot establish sustained gaming performance.
7. Keep one subsystem change per iteration. Reject or revert changes that compromise boot, module ABI, stability, thermal behavior, battery life, or other workloads.

## Current candidate strategy

The current F3 series targets memory and storage-tail behavior with narrow upstream-derived changes: memcg statistics flush rate limiting, compaction target-order selection, and zsmalloc handle-size-aware class lookup. They remain separate, reviewable patches. Do not stack speculative scheduler, RCU, LRU, or frequency changes merely because they sound faster; add them only after a hypothesis, source-level review, and matched hardware data exist.

The latest candidate must pass the 36 MiB ABL image bound, stock module ABI checks, source provenance, patch application tests, and device-specific bring-up before promotion. CI proves build/test gates only; it does not prove hardware behavior.
