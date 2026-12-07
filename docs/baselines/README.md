# Kunzite Hardware Baselines & F1–F3 Benchmark History

Snapshots in this directory were collected on **Redmi Note 15 5G** (`25098RA98G`, `kunzite`, board `parrot`, HyperOS 4 China `OS4.0.2.0.XPQCNXM`) using `tools/benchmark_baseline.py` and compared with `tools/compare_baselines.py`.

## Recorded snapshots

| File | Milestone / iteration | Kernel / configuration | Main observation |
|---|---|---|---|
| `kunzite-china-f1-baseline.json` | F1 stock-equivalent baseline | `6.6.118-android15-8` | Initial stock reference snapshot |
| `kunzite-china-6.6.144-baseline.json` | F3 Iteration 2 | `6.6.144-Umbrella-Mystivara`, BBR/FQ, WBT_MQ, KSU | Thermal cap observed at 1.6512 GHz |
| `kunzite-china-f3-iter3-v3-root.json` | F3 Iteration 3 | `6.6.144`, BBR/FQ, WQ_PE, RCU_NOCB/LAZY | Runtime tunables captured; MGLRU remained disabled by vendor init |
| `kunzite-china-f3-cold-read-baseline.json` | F3 Iteration 3 cold-read | WBT_MQ enabled in that recorded kernel | Cold-cache reference; not directly comparable with warm-read snapshots |
| `kunzite-china-f3-iter4-ab-wbt2000.json` | F3 Iteration 4 A/B before | matched-clock test, WBT latency 2000 | Before measurement |
| `kunzite-china-f3-iter4-ab-wbt0.json` | F3 Iteration 4 A/B after | matched-clock test, WBT latency 0 | At recorded test conditions: write -5.37%, read -9.39%, random-4K p95 -15.44% |
| `kunzite-china-f3-iter5-baseline.json` | F3 Iteration 5 | memcg reclaim flush backport | Snapshot at 2.0544 GHz; use thermal/clock metadata when comparing |
| `kunzite-china-f3-iter7-baseline.json` | F3 Iteration 7 (Karasu `v0.5.0`) | `6.6.144-Karasu-烏.perfx` (memcg + compaction + zsmalloc, `wbt_mq=0`, BBR/FQ, KSU-Next v3.4.2) | Hardware-verified boot (450 modules, 0 dmesg errors, all 17 CoreFlow keys active); snapshot at `1.9008 GHz` / `46.0°C` (`cpu16m=13.96 ms`, `write=44.07 ms`, `read=28.82 ms`, `rand4k p99=0.184 ms`) |
| `kunzite-china-f3-iter8-baseline.json` | F3 Iteration 8 (Karasu `v0.5.1`) | `6.6.144-Karasu-烏.perfx` (+ `sched/fair` big.LITTLE + `mm/filemap` 6.6.164 backports, AnyKernel3 ZIP) | Hardware-verified 11h41m daily uptime (450 modules, 0 Oops/BUG/panic/OOM, ZRAM `3.02x`); matched-clock (`1.9008 GHz` / `46.1°C`) vs Iter 7: `read -5.27%`, `rand4k p95 -15.38%`, 0 regressions |

These results describe recorded device runs, not universal expected gains. The A/B comparison is workload- and condition-specific.

## Hardware-verified Karasu candidate

`kunzite-china-f3-iter7-baseline.json` (`v0.5.0`) and `kunzite-china-f3-iter8-baseline.json` (`v0.5.1`) record on-device boot, daily-driver stability, and matched-clock (`1900800 kHz`, `46.0–46.1°C`) telemetry for `6.6.144-Karasu-烏.perfx`. Collect a cool-state (`< 40°C`, `2054400 kHz`) snapshot when performing a matched-clock comparison against `kunzite-china-f3-iter5-baseline.json`.

## Reproduce a paired comparison

```sh
python3 tools/compare_baselines.py \
  --before docs/baselines/kunzite-china-f3-iter4-ab-wbt2000.json \
  --after docs/baselines/kunzite-china-f3-iter4-ab-wbt0.json
```

For new experiments, record cold and warm runs separately, match starting thermal/clock state, repeat A/B pairs, and retain raw snapshots plus artifact/source hashes.
