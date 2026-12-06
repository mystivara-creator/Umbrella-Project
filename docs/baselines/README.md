# Kunzite Hardware Baselines & F1–F3 Benchmark History

Snapshots in this directory were collected on **Redmi Note 15 5G** (\`25098RA98G\`, \`kunzite\`, board \`parrot\`, HyperOS 4 China \`OS4.0.2.0.XPQCNXM\`) using \`tools/benchmark_baseline.py\` and compared with \`tools/compare_baselines.py\`.

## Recorded snapshots

| File | Milestone / iteration | Kernel / configuration | Main observation |
|---|---|---|---|
| \`kunzite-china-f1-baseline.json\` | F1 stock-equivalent baseline | \`6.6.118-android15-8\` | Initial stock reference snapshot |
| \`kunzite-china-6.6.144-baseline.json\` | F3 Iteration 2 | \`6.6.144-Umbrella-Mystivara\`, BBR/FQ, WBT_MQ, KSU | Thermal cap observed at 1.6512 GHz |
| \`kunzite-china-f3-iter3-v3-root.json\` | F3 Iteration 3 | \`6.6.144\`, BBR/FQ, WQ_PE, RCU_NOCB/LAZY | Runtime tunables captured; MGLRU remained disabled by vendor init |
| \`kunzite-china-f3-cold-read-baseline.json\` | F3 Iteration 3 cold-read | WBT_MQ enabled in that recorded kernel | Cold-cache reference; not directly comparable with warm-read snapshots |
| \`kunzite-china-f3-iter4-ab-wbt2000.json\` | F3 Iteration 4 A/B before | matched-clock test, WBT latency 2000 | Before measurement |
| \`kunzite-china-f3-iter4-ab-wbt0.json\` | F3 Iteration 4 A/B after | matched-clock test, WBT latency 0 | At recorded test conditions: write -5.37%, read -9.39%, random-4K p95 -15.44% |
| \`kunzite-china-f3-iter5-baseline.json\` | F3 Iteration 5 | memcg reclaim flush backport | Snapshot at 2.0544 GHz; use thermal/clock metadata when comparing |

These results describe recorded device runs, not universal expected gains. The A/B comparison is workload- and condition-specific.

## Latest source candidate is not a hardware snapshot

The current source branch contains the F3 Iteration 5–7 patch stack. Iteration 7's zsmalloc change built successfully in [Kernel Build #63](https://github.com/mystivara-creator/Umbrella-Project/actions/runs/47602470053), but this directory does not yet contain a hardware baseline for the \`6.6.144-Karasu-烏.perfx\` candidate with that patch. Do not present older \`6.6.144-Umbrella-Mystivara\` snapshots as proof that the new candidate booted or improved performance.

## Reproduce a paired comparison

\`\`\`sh
python3 tools/compare_baselines.py \\
  --before docs/baselines/kunzite-china-f3-iter4-ab-wbt2000.json \\
  --after docs/baselines/kunzite-china-f3-iter4-ab-wbt0.json
\`\`\`

For new experiments, record cold and warm runs separately, match starting thermal/clock state, repeat A/B pairs, and retain raw snapshots plus artifact/source hashes.
