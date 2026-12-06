# Umbrella Project

Kernel Android independen untuk **Redmi Note 15 5G (`kunzite` / board `parrot`)**.

Proyek ini aku bangun di bawah **Mystivara** sebagai kernel berbasis GKI (`android15-6.6`, KMI gen `8`, 4 KiB) yang fokus ke stabilitas, responsivitas yang benar-benar bisa diukur, dan efisiensi daya — tanpa mengorbankan kompatibilitas modul stok Xiaomi/Qualcomm. Nantinya juga akan mendukung integrasi opsional dengan [CoreFlow Engine](https://github.com/mystivara-creator/CoreFlow-Engine), tapi keduanya tetap bisa berdiri sendiri.

## Status Engineering (6 Desember 2026)

### Baseline yang sudah diuji di perangkat

- **Perangkat referensi:** Redmi Note 15 5G (`25098RA98G`, `kunzite`, board `parrot`), HyperOS 4 China `OS4.0.2.0.XPQCNXM`.
- **Kernel pada snapshot hardware terakhir:** `6.6.144-Umbrella-Mystivara` (F3 Iterasi 4), bukan identitas kandidat terbaru.
- **Bukti yang direkam:** audit ABI GKI mencatat `13.828/13.828` symbol cocok pada baseline; snapshot F3 merekam 450 modul aktif. Snapshot F1 dan F3 tersedia di `docs/baselines/`.
- **Batas deployment:** hasil ini hanya berlaku pada firmware China yang diuji. Region Global/Indonesia tetap `reference_only` atau `planned` sampai diuji langsung.

### Kandidat terbaru pada branch `main`

- **Identitas kandidat:** `6.6.144-Karasu-烏.perfx` (`CONFIG_LOCALVERSION`), strategi GKI boot-only.
- **F3 patch stack:** iterasi 5 (ratelimited memcg statistics flush), iterasi 6 (compaction target-order limit), iterasi 7 (zsmalloc class lookup memperhitungkan handle size).
- **CI:** build pada commit `70d8021` lulus melalui [Umbrella Kernel Build #63](https://github.com/mystivara-creator/Umbrella-Project/actions/runs/47602470053). HEAD `main` setelahnya hanya menghapus dokumen handoff.
- **Status hardware:** kandidat `Karasu` / F3 Iterasi 7 **belum boleh dianggap boot-verified**. CI membuktikan pipeline build dan artifact gates, bukan boot, stabilitas harian, atau peningkatan performa di perangkat.

Jangan menyamakan snapshot kernel hardware lama dengan kandidat terbaru hanya karena keduanya berasal dari perangkat dan source baseline yang sama. Perubahan release identity atau patch kernel memerlukan uji ulang.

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

Untuk saat ini Umbrella menggunakan strategi **GKI boot-only** (mengganti `Image` di `boot.img` v4 sambil mempertahankan `vendor_dlkm`, `vendor_boot`, `init_boot`, `system_dlkm`, dan `dtbo` stok) untuk menjaga kompatibilitas dengan driver proprietary Qualcomm/Xiaomi.

## Roadmap Singkat

- [x] **F0 — Foundation:** struktur repo, manifest perangkat, kebijakan multi-region, dan gate CI.
- [x] **F1 — Stock-equivalent baseline:** pin sumber Kleaf, build reproducible, audit ABI `13.828/13.828`, dan uji boot sukses di HyperOS 4 China.
- [x] **F2 — Observability & baseline:** backup partisi stok, jalur rollback, dan snapshot benchmark hardware asli.
- [ ] **F3 — Measured improvements:** identitas Umbrella Kernel + optimasi terukur (satu subsistem per iterasi, wajib lulus ABI gate & benchmark).
- [ ] **F4 — Optional CoreFlow integration:** antarmuka kapabilitas terversi yang ditemukan saat runtime.

Detail lengkap ada di [CHECKPOINT_F1_CHINA.md](docs/CHECKPOINT_F1_CHINA.md), [ARCHITECTURE.md](docs/ARCHITECTURE.md), [ROADMAP.md](docs/ROADMAP.md), [PERFORMANCE_ENGINEERING.md](docs/PERFORMANCE_ENGINEERING.md), dan [SOURCE_POLICY.md](docs/SOURCE_POLICY.md).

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
