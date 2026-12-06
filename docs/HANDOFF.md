# Umbrella / Karasu — Handoff (2026-12-06)

Tempel file ini di awal obrolan baru agar AI punya konteks penuh.

## Proyek
- Repo: `mystivara-creator/Umbrella-Project` (branch `main`).
- Kernel GKI independen `android15-6.6` (KMI gen 8, 4 KiB) untuk Redmi Note 15 5G (`kunzite`, board `parrot`, HyperOS 4 China `OS4.0.2.0.XPQCNXM`).
- Identitas rilis: **`6.6.144-Karasu-烏.perfx`**, host **`Karasu@Mystivara`**. Nama repo, dokumen, dan `/sys/kernel/umbrella` sengaja tetap Umbrella.
- Sumber: `common@79b0613b1469034890f89c55eca1f22691874e5b` (android15-6.6.144).

## Batas keras
- `hdr_image_size < 36 MiB` (limit ABL Qualcomm).
- ABI stock `13.828/13.828` (`tools/audit_stock_module_abi.py --gki-only`).
- Strategi `gki_boot_only`: `# CONFIG_MODULE_SIG_PROTECT is not set`, 0 driver di-trim, KernelSU-Next v3.4.2 built-in.
- Perubahan harus KMI-safe: hanya `.c`, tanpa delta header/struct/export. Satu subsistem per iterasi.
- Jangan tulis token `CONFIG_*` di komentar `.fragment` (Kleaf mem-parse komentar).
- Tes: `python3 -m unittest discover -s tests -p 'test_*.py'`. Fixture sintetis di `tests/test_kernel_tree_import.py` harus diperbarui tiap patch baru menyentuh berkas baru.

## Riwayat penting (main)
- Iter4 `3eeb328`: hapus `BLK_WBT_MQ` (terbukti lebih lambat di A/B hardware).
- Iter5 `7dfee0e`: patch 0003 ratelimited memcg flush (6.12 `90a6f2a8f442`). Terverifikasi hardware ~10 jam.
- Iter6 `960118c`: patch 0004 compaction target order (6.12 `1883e8ac96dd`), arsip baseline di `docs/baselines/`.
- `32aa9fd`: rename ke Karasu. CI run `47599253639` sukses (karakter 烏 aman).
- Iter7 `70d8021`: patch 0005 zsmalloc handle-size (stable 6.6.163 `310bde7082ad`). CI belum dikonfirmasi saat catatan ini ditulis.

## Yang sudah gagal (jangan diulang)
- `MODULE_SIG_PROTECT=y` + trimming driver: image 36,31 MiB dan hang di logo.
- Full LTO: runner GitHub OOM.
- ThinLTO + machine outliner: 36,81 MiB.
- ThinLTO + `KALLSYMS_ALL=n`: muat tapi gagal boot (branch `f3-iter5-thinlto-kallsyms`, tidak di-merge).

## Temuan
- MGLRU runtime `0`: HyperOS `init.rc` menulisnya 0 (modul `mi_mem_engine` dll). Jangan paksa aktif; optimalkan LRU/reclaim/compaction/zsmalloc biasa.
- Ukuran `vmlinux` 35,75 MiB: `.text` 16,75, `.rodata` 11,97 (BTF 5,89), `.init` 4,12.
- `common@79b0613b1469` sudah memuat banyak backport 6.12; selalu `git apply --check` terhadap sumber asli sebelum membuat patch.

## Kandidat backport stable 6.6.144→6.6.163
Apply bersih ke common: `6f74596ac56e` (page_alloc, tapi menyentuh `mm/internal.h` dan berisiko untuk GFP_NOWAIT, ditahan), `465e222815c8` (rmap barrier), f2fs `0645fa4d48e9` dan `4dd9b48ee2eb`.
Konflik (perlu port manual): `24ebd1c7cb54` (vmscan), `a07119a62267` (schedutil), `54b23f108a50` (rcu nocb), `58ca9f064804` (f2fs node).
Dilewati: semua commit MGLRU, `3167b620815c` (SMT).

## Langkah berikut
1. Cek CI `70d8021`: ukuran <36 MiB dan ABI 13.828/13.828.
2. Flash dan uji di perangkat sebelum menyebut Iter7 terverifikasi.
3. Iterasi berikutnya: `mm/rmap.c` atau f2fs.

## Tentang pengguna
Bahasa Indonesia. Hanya punya HP + Termux, tanpa PC. Ingin belajar: jelaskan alasan tiap perubahan, mulai dari membaca patch `0005` (`cat patches/common_kernel/0005*.patch`). Jangan klaim hasil hardware tanpa data dari perangkat.
