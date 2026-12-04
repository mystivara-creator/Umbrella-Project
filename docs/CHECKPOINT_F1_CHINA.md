# Checkpoint F1 — Verified Stock-Equivalent GKI Boot (`kunzite` / HyperOS 4 China)

**Date:** 2026-12-04  
**Milestone:** F1 — Stock-equivalent kernel baseline (**VERIFIED ON HARDWARE**)  
**CI Build Run:** `47353008830` (commit `c4b1605`, branch `fix/stock-module-abi-gate`)

## Verified Hardware & Firmware

- **Device:** Redmi Note 15 5G (`25098RA98G`, codename `kunzite`, board `parrot`, slot `_b`)
- **ROM:** HyperOS 4 China (`OS4.0.2.0.XPQCNXM`), Android 17 (`CP2A.260605.016`)
- **Stock Kernel:** `6.6.118-android15-8-gc4127a25dcf3-ab15863337-4k` (`android15-6.6`, KMI gen `8`, 4 KiB page size)
- **Stock Config SHA-256:** `b4bdfa788a4f501ff39d3ed8a6729d728aa4cea8e9fb651ab816383eb8e805e1` (7,755 lines — bit-for-bit identical to Global HyperOS 3 reference)

## Source & Build Provenance

- **GKI Core (`//common:kernel_aarch64`):** `android.googlesource.com/kernel/common` @ `c4127a25dcf3c8923daffa62632816f6acf0e135`
- **Vendor Tree (`//msm-kernel:kunzite_perf`):** `MiCode/Xiaomi_Kernel_OpenSource` (`kunzite-v-oss`) @ `2d446f1cf9e3a18c30af43ebeb6e5a443636d647`
- **Kleaf Stamp & Compatibility Flags:**
  - `--config=stamp` + `--extra_git_project=common` + `BUILD_NUMBER=15863337` → exact `uname -r` match for `/system_dlkm/lib/modules/6.6.118-android15-8-gc4127a25dcf3-ab15863337-4k/`
  - `--defconfig_fragment=//umbrella_config:gki_stock_compat.fragment` (`# CONFIG_MODULE_SIG_PROTECT is not set`) → allows stock Google-signed `system_dlkm` GKI modules (96 modules) to load cleanly on boot-only Umbrella images

## ABI & Hardware Boot Evidence

1. **GKI `vmlinux` ABI Audit (`tools/audit_stock_module_abi.py --gki-only`):**
   - Stock baseline: 268 `/vendor_dlkm/lib/modules/*.ko` modules, 15,768 total symbol imports (0 extraction errors).
   - `vmlinux` GKI symbol imports: **13,828 / 13,828 matched (100.0%), 0 mismatch, 0 ambiguous**.
   - Strategy confirmed: **GKI boot-only (`Image` repacked into Android Boot Image v4 via `tools/repack_gki_boot_v4.py`)** while keeping stock `vendor_dlkm`, `vendor_boot`, `init_boot`, `system_dlkm`, and `dtbo` untouched.
2. **On-Device Boot Test (`fastboot boot umbrella-test-boot-v2.img`):**
   - Booted cleanly to Android 17 / HyperOS 4 homescreen.
   - Confirmed running Umbrella Kernel build via `/proc/config.gz`: `# CONFIG_MODULE_SIG_PROTECT is not set` (stock is `=y`).
   - **452 kernel modules loaded** cleanly (`lsmod`), including:
     - `system_dlkm`: `bluetooth`, `btqca`, `btbcm`, `btsdio`, `hci_uart`, `rfkill`
     - `vendor_dlkm`: `camera`, `camcc_parrot`, `camcc_sm4450`, `wlan_firmware_service`, `icnss2`, `rmnet_wlan`, `rmnet_core`, `xiaomi_tp`, `ft3683g_spi`, `gt9916k_spi`, `panel_event_notifier`, `mi_thermal_interface`, `qti_battery_charger`, `msm_drm`, `msm_kgsl`.
   - 5G radio, touchscreen, display, and root (`su`) confirmed operational.

## Rollback Path

- Stock partitions backed up prior to testing: `boot_b.img` (96 MiB), `init_boot_b.img` (8 MiB), `vendor_boot_b.img` (96 MiB), `dtbo_b.img` (24 MiB).
- Recovery command if ever needed: `fastboot flash boot_b boot_b.img`.

## Next Milestones

- **F2 (Observability & Baseline):** Capture repeatable baseline metrics via `tools/benchmark_baseline.py` (CPUfreq, PSI, ZRAM, I/O scheduler, thermals, micro-benchmarks).
- **F3 (Measured Improvements & Umbrella Identity):** Add Umbrella build identity (`KBUILD_BUILD_USER=Umbrella`, `KBUILD_BUILD_HOST=Mystivara`) and introduce single-subsystem, benchmark-verified kernel optimizations.
- **F4 (Optional CoreFlow Integration):** Versioned runtime-discovered capability interface.
