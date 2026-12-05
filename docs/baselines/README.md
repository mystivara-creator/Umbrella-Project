# Kunzite Hardware Baselines & F1–F3 Benchmark History

Seluruh snapshot telemetri dan microbenchmark di direktori ini direkam langsung pada **Redmi Note 15 5G (`25098RA98G`, `kunzite`, board `parrot`, HyperOS 4 China `OS4.0.2.0.XPQCNXM`)** menggunakan [`tools/benchmark_baseline.py`](../../tools/benchmark_baseline.py) dan dibandingkan menggunakan [`tools/compare_baselines.py`](../../tools/compare_baselines.py).

## Riwayat Snapshot

| File | Milestone / Iterasi | Kernel / Konfigurasi | `big_cap` / Suhu | Catatan Utama & Temuan |
| :--- | :--- | :--- | :--- | :--- |
| [`kunzite-china-f1-baseline.json`](kunzite-china-f1-baseline.json) | **F1** (Stock-equivalent) | `6.6.118-android15-8` | `1900800 kHz` / `44–46°C` | Baseline awal stok (schema v1, warm-read). |
| [`kunzite-china-6.6.144-baseline.json`](kunzite-china-6.6.144-baseline.json) | **F3 Iterasi 2** | `6.6.144-Umbrella-Mystivara` (`BBR+FQ`, `WBT_MQ=y`, `KSU`) | `1651200 kHz` / `45–47°C` | Terkena thermal cap `1651200 kHz` (schema v1). |
| [`kunzite-china-f3-iter3-v3-root.json`](kunzite-china-f3-iter3-v3-root.json) | **F3 Iterasi 3** (`root`) | `6.6.144` (`BBR+FQ`, `WBT_MQ=y`, `WQ_PE`, `RCU_NOCB+LAZY`) | `1900800 kHz` / `48.7°C` | Schema v3 root: konfirmasi semua tunable F3 aktif, `lru_gen=0x0000` (dimatikan `init.rc` untuk `mi_mem_engine`), ZRAM `13.13x`. |
| [`kunzite-china-f3-cold-read-baseline.json`](kunzite-china-f3-cold-read-baseline.json) | **F3 Iterasi 3** (`cold-read`) | `6.6.144` (`WBT_MQ=y`, `a3676bf` pre-check) | `1900800 kHz` / `45–46°C` | Referensi cold-read (`POSIX_FADV_DONTNEED`): `cpu16m=13.96 ms`, `rand4k p99=0.152 ms`. |
| [`kunzite-china-f3-iter4-ab-wbt2000.json`](kunzite-china-f3-iter4-ab-wbt2000.json) | **F3 Iterasi 4 A/B (Before)** | `6.6.144` (`64a4afd`, `wbt_lat_usec=2000`) | `1900800 kHz` / `45.0°C` | Uji A/B matched-clock: `write=45.04 ms`, `read=29.49 ms`, `rand4k p95=0.149 ms`. |
| [`kunzite-china-f3-iter4-ab-wbt0.json`](kunzite-china-f3-iter4-ab-wbt0.json) | **F3 Iterasi 4 A/B (After)** | `6.6.144` (`64a4afd`, `wbt_lat_usec=0`) | `1900800 kHz` / `46.1°C` | **Menang telak di clock sama:** `write -5.37%`, `read -9.39%`, `rand4k p95 -15.44%`, `p99 -3.09%` → dasar pencabutan `CONFIG_BLK_WBT_MQ` (`3eeb328`). |
| [`kunzite-china-f3-iter5-baseline.json`](kunzite-china-f3-iter5-baseline.json) | **F3 Iterasi 5** | `6.6.144` (`7dfee0e`, tanpa `WBT_MQ` + ratelimited memcg stats flush) | `2054400 kHz` / `45.3°C` | Full boost `2.05 GHz`: `cpu16m=12.91 ms`, `write=40.88 ms`, `read=27.67 ms`, `rand4k p50=0.116 ms`, `sda_wbt_lat_usec=None`, `451` modul aktif. |

## Cara Membandingkan

```sh
python3 tools/compare_baselines.py \
  --before docs/baselines/kunzite-china-f3-iter4-ab-wbt2000.json \
  --after docs/baselines/kunzite-china-f3-iter4-ab-wbt0.json
```
