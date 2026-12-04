# Umbrella Project

Kernel Android independen untuk **Redmi Note 15 5G (`kunzite` / board `parrot`)**.

Proyek ini aku bangun di bawah **Mystivara** sebagai kernel berbasis GKI (`android15-6.6`, KMI gen `8`, 4 KiB) yang fokus ke stabilitas, responsivitas yang benar-benar bisa diukur, dan efisiensi daya — tanpa mengorbankan kompatibilitas modul stok Xiaomi/Qualcomm. Nantinya juga akan mendukung integrasi opsional dengan [CoreFlow Engine](https://github.com/mystivara-creator/CoreFlow-Engine), tapi keduanya tetap bisa berdiri sendiri.

## Status Saat Ini

- **Target aktif terverifikasi (Milestone F1 & F2 selesai):**
  - **Device:** Redmi Note 15 5G (`25098RA98G`, `kunzite`, board `parrot`)
  - **ROM:** HyperOS 4 China (`OS4.0.2.0.XPQCNXM`, Android 17 / `CP2A.260605.016`)
  - **Kernel:** `6.6.118-android15-8-gc4127a25dcf3-ab15863337-4k` (GKI `boot.img` v4, Kleaf mixed-build workspace)
  - **Bukti verifikasi hardware:**
    - Audit ABI GKI (`--gki-only`) terhadap 268 modul `/vendor_dlkm` stok: **13.828 / 13.828 symbol `vmlinux` cocok (100%, 0 mismatch)**.
    - Berhasil boot langsung di perangkat asli via `fastboot boot` dengan **451–452 modul termuat bersih** (5G, Wi-Fi, Bluetooth, kamera, touchscreen, charging, thermal, dan 96 modul `system_dlkm` aktif).
    - Baseline performa & telemetri F2 sudah direkam di [kunzite-china-f1-baseline.json](docs/baselines/kunzite-china-f1-baseline.json).
- **Region lain (`MIXM`, `IDXM`, dll.):** masih `reference_only` / `planned` sampai diuji langsung di hardware (mengikuti kebijakan fail-closed di [MULTI_REGION_POLICY.md](docs/MULTI_REGION_POLICY.md)).
- **Tahap berikutnya:** **Milestone F3** (identitas resmi `(Umbrella@Mystivara)` + optimasi kernel KMI-safe satu per satu dengan perbandingan benchmark terhadap baseline F2) dan **F4** (integrasi opsional CoreFlow).

## Cara Kerja & Struktur Repositori

```text
Umbrella-Project/
├── config/
│   ├── devices/          Manifest identitas perangkat (kunzite-china, kunzite-global)
│   ├── sources/          Pin SHA-1 sumber GKI AOSP & MiCode Kleaf
│   └── compatibility/    Matriks status region (fail-closed)
├── docs/                 Arsitektur, roadmap, checkpoint F1, dan baseline F2
├── interfaces/           Kontrak kemampuan opsional Umbrella <-> CoreFlow
├── tools/                Script audit sumber, ekstraksi ABI stok, repack boot v4, dan benchmark F2
├── tests/                Unit test untuk pipeline, manifest region, ABI audit, dan boot repacker
└── .github/workflows/    CI validasi metadata dan build Kleaf ARM64
```

Untuk saat ini Umbrella menggunakan strategi **GKI boot-only** (mengganti `Image` di `boot.img` v4 sambil mempertahankan `vendor_dlkm`, `vendor_boot`, `init_boot`, `system_dlkm`, dan `dtbo` stok) supaya seluruh driver proprietary Qualcomm/Xiaomi tetap 100% stabil.

## Roadmap Singkat

- [x] **F0 — Foundation:** struktur repo, manifest perangkat, kebijakan multi-region, dan gate CI.
- [x] **F1 — Stock-equivalent baseline:** pin sumber Kleaf, build reproducible, audit ABI `13.828/13.828`, dan uji boot sukses di HyperOS 4 China.
- [x] **F2 — Observability & baseline:** backup partisi stok, jalur rollback, dan snapshot benchmark hardware asli.
- [ ] **F3 — Measured improvements:** identitas Umbrella Kernel + optimasi terukur (satu subsistem per iterasi, wajib lulus ABI gate & benchmark).
- [ ] **F4 — Optional CoreFlow integration:** antarmuka kapabilitas terversi yang ditemukan saat runtime.

Detail lengkap ada di [CHECKPOINT_F1_CHINA.md](docs/CHECKPOINT_F1_CHINA.md), [ARCHITECTURE.md](docs/ARCHITECTURE.md), [ROADMAP.md](docs/ROADMAP.md), dan [SOURCE_POLICY.md](docs/SOURCE_POLICY.md).

## Validasi Lokal

```sh
python3 tools/validate_foundation.py
python3 tools/validate_device_baseline.py
python3 tools/source_audit.py
python3 tools/validate_regions.py
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

## Catatan Keamanan & Lisensi

Selalu backup partisi stok (`boot`, `init_boot`, `vendor_boot`, `dtbo`) dan uji dulu lewat `fastboot boot` sebelum mem-flash permanen. Semua kode upstream tetap mengikuti lisensi dan atribusi aslinya.

Umbrella Project adalah proyek independen dan tidak berafiliasi dengan Xiaomi, Capcom, ataupun Umbrella Corporation dari Resident Evil.
