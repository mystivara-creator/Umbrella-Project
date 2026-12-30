<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/karasu-logo-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/karasu-logo-light.svg" />
  <img src="docs/assets/karasu-logo-dark.svg" alt="Karasu (烏)" width="128" />
</picture>

# Karasu (烏)

**Independent Android GKI Kernel for Redmi Note 15 5G (`kunzite` / `parrot`)**
Built under **Mystivara** — focused on measurable responsiveness, clean memory reclaim, and 100% stock vendor-module compatibility.

<p>
  <img src="https://img.shields.io/badge/Kernel-6.6.144--Karasu--%E7%83%8F.perfx-111827?style=flat-square&logo=linux&logoColor=white" alt="Kernel Release">
  <img src="https://img.shields.io/badge/GKI-android15--6.6%20%7C%20KMI%20Gen%208-2563EB?style=flat-square&logo=android&logoColor=white" alt="GKI KMI Gen 8">
  <img src="https://img.shields.io/badge/Stock%20ABI-13%2C828%2F13%2C828%20(100%25)-16A34A?style=flat-square" alt="Stock ABI 100%">
  <img src="https://img.shields.io/badge/ABL%20Size-35.75%20MiB%20%3C%2036%20MiB-0EA5E9?style=flat-square" alt="ABL Image Size">
  <img src="https://img.shields.io/badge/Root-KernelSU--Next%20v3.4.2%20%7C%20Vanilla-7C3AED?style=flat-square" alt="KernelSU-Next or Vanilla">
</p>

</div>

---

## About

**Karasu (烏)** is a GKI **boot-only** Android kernel built from pinned **AOSP `android15-6.6` LTS** sources (`6.6.144` @ `79b0613b1469`, 4 KiB page size). By replacing only the ARM64 `Image` inside `boot.img` v4 — while leaving stock `vendor_dlkm`, `system_dlkm`, `vendor_boot`, `init_boot`, `dtbo`, and `vbmeta` untouched — Karasu keeps all proprietary Qualcomm and Xiaomi drivers intact with `dm-verity` enforcing.

It also provides an optional, strictly read-only sysfs interface (`/sys/kernel/umbrella/{version,capabilities}`) for runtime discovery by [CoreFlow Engine](https://github.com/mystivara-creator/CoreFlow-Engine), while remaining completely standalone.

---

## Verified Hardware & Build Status

| Field | Details |
| :--- | :--- |
| **Device** | Redmi Note 15 5G (`25098RA98G`, codename `kunzite`, board `parrot`) |
| **Verified ROM** | HyperOS 4 China (`OS4.0.2.0.XPQCNXM`, Android 17 / `CP2A.260605.016`) |
| **Kernel Release** | `6.6.144-Karasu-烏.perfx` (`Karasu@Mystivara`) |
| **CI Build Variants** | `ksu_next` *(default — KernelSU-Next `v3.4.2` built-in, GKI2)* · `vanilla` *(non-root)* |
| **ABI Compatibility** | **13,828 / 13,828** stock `/vendor_dlkm` `vmlinux` symbols matched (**100%**, 0 mismatches) |
| **Boot Verification** | Hardware-booted cleanly with **450 modules loaded**, `hdr_image_size = 35.75 MiB < 36 MiB`, `dm-verity` enforcing |
| **Other Regions** | `MIXM`, `IDXM`, `EUXM`, `INXM`, `TWXM`, `RUXM` remain `reference_only` / `planned` until hardware-verified ([MULTI_REGION_POLICY.md](docs/MULTI_REGION_POLICY.md)) |

---

## Stock `6.6.118` vs Karasu `6.6.144`

| Aspect | Stock (`6.6.118-android15-8`) | Karasu (`6.6.144-Karasu-烏.perfx`) |
| :--- | :--- | :--- |
| **Linux LTS Base** | `6.6.118` (`android15-6.6`, KMI gen `8`, 4 KiB) | `6.6.144` LTS (`android15-6.6` @ `79b0613b1469`, KMI gen `8`, 4 KiB) |
| **Build Identity** | Stock Xiaomi / Google | `Karasu@Mystivara` (`gki_boot_only`, `lto=none`) |
| **Stock Module ABI** | Stock baseline (`13,828` symbols) | **13,828 / 13,828 matched (100%, 0 mismatches)** |
| **Module Trust & Verity** | Stock `CONFIG_MODULE_SIG_PROTECT` | Retains stock signing certificate + `# CONFIG_MODULE_SIG_PROTECT is not set` (`dm-verity` enforcing) |
| **Root Support** | None | **KernelSU-Next `v3.4.2` built-in** (`ksu_next`) or `vanilla` |
| **Network Stack** | Default `cubic` | **`bbr`** congestion control + **`fq`** default qdisc |
| **UFS Writeback Throttling** | `CONFIG_BLK_WBT_MQ` enabled | **Disabled (`wbt_mq=0`)** — lets vendor `cpq` handle UFS QoS (`-5.37%` write, `-9.39%` read, `-15.44%` rand4k p95 in matched-clock A/B) |
| **Power & RCU** | Stock defaults | `WQ_POWER_EFFICIENT_DEFAULT=y`, `RCU_NOCB_CPU_DEFAULT_ALL=y`, `RCU_LAZY` active |
| **Memory & Scheduler** | Stock `6.6.118` MM/Sched | KMI-safe `.c`-only backports: ratelimited `memcg` stats flush, `compaction` target-order limit, `zsmalloc` handle-size lookup, `sched/fair` big.LITTLE capacity balance, and `mm/filemap` folio lock wakeup fix |
| **CoreFlow Telemetry** | None | Read-only `/sys/kernel/umbrella/{version,capabilities}` (v1 contract) |

---

## Safe Device Testing

Always back up your stock `boot` partition first and test via `fastboot boot` before flashing permanently:

```sh
# 1. Repack stock boot.img (v4) with the verified ARM64 Image from CI
python3 tools/repack_gki_boot_v4.py \
  --stock-boot boot_stock.img \
  --kernel-image Image \
  --output boot-karasu.img

# 2. Boot temporarily (hard-reboot restores stock boot if anything goes wrong)
adb reboot bootloader
fastboot boot boot-karasu.img
```

---

## Repository Structure & Validation

```text
├── config/               Device manifests, SHA-1 source pins, GKI fragment, ABI & region matrices
├── docs/                 Architecture, roadmap, ThinLTO record, stable backports, and baselines
├── interfaces/           Read-only Karasu <-> CoreFlow v1 capability contract
├── patches/              KMI-safe common_kernel & upstream stable linux-6.6.y patch series
├── tools/                Source audit, ABI verifier, boot v4 repacker, and benchmark scripts
├── tests/                Regression test suite (pipeline, ABI, contract, backports, boot repacker)
└── .github/workflows/    Scoped CI gates and reproducible Kleaf ARM64 build pipeline
```

Run all local validation gates and unit tests:

```sh
python3 tools/validate_foundation.py
python3 tools/validate_device_baseline.py
python3 tools/validate_coreflow_contract.py
python3 tools/source_audit.py
python3 tools/validate_regions.py
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

---

## Documentation, Community & Support

Complete documentation, release notes, and ecosystem guides are hosted on the official **Mystivara** website.

<p align="center">
  <a href="https://mystivara-creator.github.io/"><img src="https://img.shields.io/badge/Website-Mystivara-111827?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Mystivara Website"></a>
  <a href="https://t.me/VaraProjects"><img src="https://img.shields.io/badge/Telegram-Channel-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Channel"></a>
  <a href="https://t.me/VaraProjectsDiscussion"><img src="https://img.shields.io/badge/Telegram-Group-229ED9?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Group"></a>
  <a href="https://sociabuzz.com/hylentzzbroo"><img src="https://img.shields.io/badge/Support-SociaBuzz-16A34A?style=for-the-badge&logo=buymeacoffee&logoColor=white" alt="SociaBuzz"></a>
</p>
<p align="center">
  <a href="https://github.com/mystivara-creator"><img src="https://img.shields.io/badge/GitHub-mystivara--creator-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"></a>
  <a href="https://youtube.com/@mystivara1"><img src="https://img.shields.io/badge/YouTube-@mystivara1-FF0000?style=for-the-badge&logo=youtube&logoColor=white" alt="YouTube @mystivara1"></a>
  <a href="https://youtube.com/@hylentzz"><img src="https://img.shields.io/badge/YouTube-@hylentzz-CC0000?style=for-the-badge&logo=youtube&logoColor=white" alt="YouTube @hylentzz"></a>
  <a href="https://instagram.com/mystivara"><img src="https://img.shields.io/badge/Instagram-@mystivara-E4405F?style=for-the-badge&logo=instagram&logoColor=white" alt="Instagram"></a>
  <a href="https://threads.net/@mystivara"><img src="https://img.shields.io/badge/Threads-@mystivara-000000?style=for-the-badge&logo=threads&logoColor=white" alt="Threads"></a>
</p>

---

## Disclaimer & Licensing

Always back up stock partitions (`boot`, `init_boot`, `vendor_boot`, `dtbo`) before testing. All upstream kernel and tooling code retains its original licenses and attribution.

**Karasu (烏)** by **Mystivara** is an independent, non-commercial project and is not affiliated with Xiaomi Corp. or Google LLC.
