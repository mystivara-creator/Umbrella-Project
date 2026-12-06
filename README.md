# Karasu (烏)

Independent Android GKI kernel for **Redmi Note 15 5G (`kunzite` / board `parrot`)**, developed under **Mystivara**.

Karasu is built on **AOSP `android15-6.6` LTS** (`6.6.144`, KMI generation `8`, 4 KiB page size) with a focus on measurable responsiveness, memory-reclaim efficiency, and power balance — while preserving 100% compatibility with stock Xiaomi/Qualcomm vendor modules. It also exposes an optional read-only sysfs capability interface for [CoreFlow Engine](https://github.com/mystivara-creator/CoreFlow-Engine), while remaining completely standalone.

---

## Overview & Status

- **Target Device:** Redmi Note 15 5G (`25098RA98G`, `kunzite`, board `parrot`)
- **Verified ROM:** HyperOS 4 China (`OS4.0.2.0.XPQCNXM`, Android 17 / `CP2A.260605.016`)
- **Kernel Release:** `6.6.144-Karasu-烏.perfx` (`Karasu@Mystivara`, AOSP `android15-6.6` LTS @ `79b0613b1469`)
- **CI Build Variants (`root_variant`):**
  - `ksu_next` *(default)*: **KernelSU-Next `v3.4.2`** built-in (GKI2)
  - `vanilla`: pure non-root GKI build
- **Hardware & ABI Verification:**
  - **Stock Module ABI (`--gki-only`):** **13,828 / 13,828 `vmlinux` symbols matched (100%, 0 mismatches)** across 268 stock `/vendor_dlkm` modules.
  - **Qualcomm ABL Size Gate:** `hdr_image_size = 35.75 MiB` (`< 36 MiB` limit), with `dm-verity` kept `enforcing` (stock `system_dlkm`, `vendor_dlkm`, `vendor_boot`, `init_boot`, and `vbmeta` untouched).
  - **On-Device Verification:** booted cleanly on hardware with **450 modules loaded**, `bbr` + `fq` active, `wbt_mq=0`, `wq_power_efficient=1`, `rcu_lazy=1`, `ksu_builtin=1`, and `/sys/kernel/umbrella/{version,capabilities}` active.
- **Other Regions (`MIXM`, `IDXM`, etc.):** remain `reference_only` / `planned` until hardware-verified (fail-closed policy in [MULTI_REGION_POLICY.md](docs/MULTI_REGION_POLICY.md)).

---

## Stock `6.6.118` vs Karasu `6.6.144`

| Aspect | Stock (`6.6.118-android15-8`) | Karasu (`6.6.144-Karasu-烏.perfx`) |
| :--- | :--- | :--- |
| **Linux Base** | `6.6.118` (GKI `android15-6.6`, KMI gen `8`, 4 KiB) | `6.6.144` LTS (AOSP `android15-6.6` @ `79b0613b1469`, KMI gen `8`, 4 KiB) |
| **Build Identity** | Stock Xiaomi / Google build | `Karasu@Mystivara` (`gki_boot_only`) |
| **Stock Module ABI** | Baseline (`13,828` symbols) | **13,828 / 13,828 matched (100%, 0 mismatches)** |
| **Module Trust & Verity** | Stock `CONFIG_MODULE_SIG_PROTECT` | Retains stock signing cert + `# CONFIG_MODULE_SIG_PROTECT is not set` (`dm-verity` enforcing) |
| **Root Integration** | None | **KernelSU-Next `v3.4.2` built-in** (`ksu_next` default) or `vanilla` |
| **TCP & Qdisc** | Stock default (`cubic`) | **`bbr`** + **`fq`** default |
| **UFS Writeback Throttling** | `CONFIG_BLK_WBT_MQ` enabled | **Disabled (`wbt_mq=0`)** — vendor `cpq` handles UFS QoS (`-5.37%` write, `-9.39%` read, `-15.44%` rand4k p95 in matched-clock A/B) |
| **Power & RCU** | Stock defaults | `WQ_POWER_EFFICIENT_DEFAULT=y`, `RCU_NOCB_CPU_DEFAULT_ALL=y`, `RCU_LAZY` active |
| **Memory Management** | Stock `6.6.118` MM | KMI-safe `.c`-only backports: ratelimited `memcg` stats flush in reclaim, `compaction` target-order limit, `zsmalloc` handle-size class lookup |
| **Runtime Telemetry** | None | Read-only `/sys/kernel/umbrella/{version,capabilities}` (CoreFlow v1 contract) |

---

## Repository Structure

```text
Umbrella-Project/
├── config/
│   ├── backports/        Stable MM backport target matrix (6.6.y, 6.12.y, 6.18.y)
│   ├── compatibility/    Stock module ABI baseline & fail-closed region matrix
│   ├── devices/          Device identity manifests (kunzite-china, kunzite-global)
│   ├── kernel/           GKI defconfig fragment (umbrella-gki.fragment)
│   └── sources/          SHA-1 pinned AOSP GKI & MiCode Kleaf sources
├── docs/                 Architecture, roadmap, benchmarks, and policy records
├── interfaces/           Optional Karasu <-> CoreFlow capability contract
├── patches/              KMI-safe common_kernel & stable linux-6.6.y patch series
├── tools/                Source audit, ABI verifier, boot v4 repacker, and benchmark tools
├── tests/                Unit tests for pipeline, manifests, ABI audit, and boot repacker
└── .github/workflows/    CI metadata validation, stable backport verification, and Kleaf ARM64 build
```

Karasu uses a **GKI boot-only** strategy (replacing only the `Image` inside `boot.img` v4 while keeping stock `vendor_dlkm`, `vendor_boot`, `init_boot`, `system_dlkm`, and `dtbo` untouched) so all proprietary Qualcomm/Xiaomi drivers remain intact.

---

## Local Validation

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

Full documentation, release notes, and ecosystem guides are available on the official **Mystivara** website.

<p align="left">
  <a href="https://mystivara-creator.github.io/"><img src="https://img.shields.io/badge/Website-Mystivara-111827?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Mystivara Website"></a>
  <a href="https://t.me/VaraProjects"><img src="https://img.shields.io/badge/Telegram-Channel-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Channel"></a>
  <a href="https://t.me/VaraProjectsDiscussion"><img src="https://img.shields.io/badge/Telegram-Group-229ED9?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Group"></a>
  <a href="https://sociabuzz.com/hylentzzbroo"><img src="https://img.shields.io/badge/Support-SociaBuzz-16A34A?style=for-the-badge&logo=buymeacoffee&logoColor=white" alt="SociaBuzz"></a>
</p>
<p align="left">
  <a href="https://github.com/mystivara-creator"><img src="https://img.shields.io/badge/GitHub-mystivara--creator-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"></a>
  <a href="https://youtube.com/@mystivara1"><img src="https://img.shields.io/badge/YouTube-@mystivara1-FF0000?style=for-the-badge&logo=youtube&logoColor=white" alt="YouTube @mystivara1"></a>
  <a href="https://youtube.com/@hylentzz"><img src="https://img.shields.io/badge/YouTube-@hylentzz-CC0000?style=for-the-badge&logo=youtube&logoColor=white" alt="YouTube @hylentzz"></a>
  <a href="https://instagram.com/mystivara"><img src="https://img.shields.io/badge/Instagram-@mystivara-E4405F?style=for-the-badge&logo=instagram&logoColor=white" alt="Instagram"></a>
  <a href="https://threads.net/@mystivara"><img src="https://img.shields.io/badge/Threads-@mystivara-000000?style=for-the-badge&logo=threads&logoColor=white" alt="Threads"></a>
</p>

---

## Safety & Licensing

Always back up stock partitions (`boot`, `init_boot`, `vendor_boot`, `dtbo`) and test via `fastboot boot` before flashing permanently. All upstream code retains its original licenses and attribution.

Karasu (烏) by Mystivara is an independent project and is not affiliated with Xiaomi or Google.
