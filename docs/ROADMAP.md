# Roadmap

Status terakhir diperbarui: **6 Desember 2026**. Status membedakan kesiapan code/CI dari bukti boot dan performa di perangkat.

## F0 — Foundation — complete

- Identitas repository, struktur source, provenance, dan arsitektur terdokumentasi.
- Gate CI fail-closed untuk device manifest, source pins, region policy, dan kontrak integrasi.
- Foundation validation tidak mengklaim kompilasi atau validasi kernel.

## F1 — Stock-equivalent kernel baseline — hardware evidence recorded

- Device reference: Redmi Note 15 5G `kunzite` / `parrot`, HyperOS 4 China `OS4.0.2.0.XPQCNXM`.
- GKI source, Kleaf inputs, toolchain, KMI generation, dan page size dipin.
- Audit ABI baseline merekam 13.828 dari 13.828 symbol cocok.
- Snapshot hardware lama tetap menjadi referensi; bukan bukti otomatis untuk kandidat kernel atau firmware baru.

## F2 — Reliability and measurement baseline — evidence recorded

- Snapshot benchmark/telemetri F1–F3 tersimpan di `docs/baselines/`.
- Eksperimen A/B menggunakan clock yang dicocokkan untuk mengevaluasi writeback throttling.
- Gerbang deployment tetap membutuhkan boot, module trust, AVB/rollback, dan validasi subsystem pada firmware target.

## F3 — Measured kernel improvements — active

Perubahan dilakukan satu subsistem per iterasi, dengan provenance patch, review KMI/ABI, build gates, baseline before/after, dan jalur revert.

- **Iterasi 4:** tuning writeback diuji A/B pada clock yang sama. Snapshot mencatat penurunan waktu sequential write 5,37%, read 9,39%, dan random-4K p95 15,44% pada kondisi pengujian tersebut. Hasil ini bukan jaminan peningkatan untuk semua workload.
- **Iterasi 5:** backport ratelimited memcg statistics flush pada reclaim.
- **Iterasi 6:** backport compaction target-order limit.
- **Iterasi 7 (`v0.5.0`):** backport zsmalloc handle-size-aware class lookup untuk menyelaraskan lookup class dengan ukuran alokasi aktual; hardware-verified boot (450 modul, 0 error dmesg, seluruh 17 key CoreFlow aktif).
- **Iterasi 8 (`v0.5.1`):** backport KMI-safe `.c`-only `sched/fair` asymmetric-capacity load balance dan `mm/filemap` folio lock wakeup fix + paket AnyKernel3 ZIP; hardware-verified 11j41m daily uptime (450 modul, 0 Oops/BUG/panic/OOM, ZRAM `3.02x`, matched-clock `1.9008 GHz`: read `-5.27%`, rand4k p95 `-15.38%` vs Iterasi 7).

## F4 — Optional CoreFlow integration — contract/code present, hardware acceptance pending

- Read-only `/sys/kernel/umbrella/{version,capabilities}` patch dan schema version 1 tersedia sebagai kontrak opsional.
- Capability keys diuji agar sinkron dengan nilai yang diemit patch.
- Kontrak fail-closed; `hardware_boot_tested=false` dan `flash_approved=false` sampai bukti target terbaru tersedia.
- Kernel harus tetap berfungsi penuh ketika CoreFlow tidak tersedia.

## Next engineering gates

1. Bangun kandidat main terbaru dan simpan artifact hashes, `hdr_image_size`, IKCONFIG, Module.symvers, serta laporan ABI.
2. Jalankan uji `fastboot boot` (bukan flash permanen) di firmware China yang tepat dengan recovery image siap.
3. Validasi boot, 5G/radio, Wi-Fi, Bluetooth, camera, display, touchscreen, UFS, zram, charging, thermal, suspend/resume, dan semua modul stok.
4. Jalankan benchmark berulang pada kondisi baterai, suhu awal, dan clock yang dicocokkan; bandingkan median serta tail latency dengan baseline.
5. Promosikan patch hanya bila peningkatan melampaui variasi pengukuran dan tidak menimbulkan regresi stabilitas, temperatur, daya, atau kompatibilitas.

**Release rule:** CI success bukan hardware boot verification. Jangan menyebut artifact production-ready atau safe-to-flash sebelum seluruh gate hardware dan rollback lulus.
