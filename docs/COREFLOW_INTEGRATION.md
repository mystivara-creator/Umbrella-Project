# Umbrella Kernel × CoreFlow Engine (`v6.1.3+`) Integration

This document records the KMI-safe, fail-closed integration design between **Umbrella Kernel** (`kunzite` / `SM6475` / GKI `6.6.118-android15-8`) and **CoreFlow Engine (`v6.1.3+`)**.

## 1. Read-Only Capability Contract (`v1`)

- Contract specification: [`interfaces/coreflow-capabilities.v1.json`](../interfaces/coreflow-capabilities.v1.json)
- GKI kernel patch: [`patches/common_kernel/0002-umbrella-coreflow-capabilities-sysfs.patch`](../patches/common_kernel/0002-umbrella-coreflow-capabilities-sysfs.patch)
- Validator: `python3 tools/validate_coreflow_contract.py`

When booted on Umbrella Kernel, CoreFlow can optionally probe:
- `/sys/kernel/umbrella/version` (`0444`) → `1`
- `/sys/kernel/umbrella/capabilities` (`0444`) → newline-delimited `key=value` pairs reporting actual compiled GKI features (`uclamp_task`, `uclamp_task_group`, `schedstats`, `psi`, `lru_gen`, `tcp_bbr`, `ufs_hcd`, `zram_writeback`) and explicit fail-closed flags (`kmi_safe=1`, `bypass_charging_gki=0`, `frame_p99_native_gki=0`, `memory_bus_devfreq_gki=0`).

### KMI-Safety Invariants
- **Zero `gki_defconfig` changes**: upstream ACK `e56cf6b09cca` already enables `CONFIG_UCLAMP_TASK=y`, `CONFIG_UCLAMP_TASK_GROUP=y`, `CONFIG_SCHEDSTATS=y`, `CONFIG_PSI=y`, `CONFIG_LRU_GEN=y`, `CONFIG_LRU_GEN_ENABLED=y`, `CONFIG_TCP_CONG_BBR=y`, `CONFIG_SCSI_UFSHCD=y`, `CONFIG_ZRAM_WRITEBACK=y`, and `CONFIG_ZRAM_MULTI_COMP=y`.
- **Zero header/struct changes and zero `EXPORT_SYMBOL*` additions**: preserves all 23,385 GKI core symbol CRCs and stock `MODULE_SIG_PROTECT` trust (`0001-retain-kunzite-stock-module-trust.patch`).
- **Strictly read-only (`0444`)**: Umbrella does not expose unguarded privileged write endpoints; CoreFlow remains optional and neither project requires the other to operate.

## 2. Root-Cause Findings from `kunzite` Field Diagnostics (`CoreFlow v6.1.3`)

Auditing `MiCode/Xiaomi_Kernel_OpenSource@2d446f1cf9e3` (`kunzite-v-oss`) against CoreFlow `v6.1.3` explains the stock limitations observed on-device:

1. **Bypass Charging (`bypassSupported: false`)**:
   - CoreFlow `v6.1.3` (`src/kernel/hardware_longevity.cpp`) probes `/sys/class/power_supply/*/{input_suspend,charging_enabled}`.
   - On `kunzite`, `drivers/power/supply/qti_battery_charger.c` registers `CLASS_ATTR_RW(input_suspend)`, `CLASS_ATTR_RW(charge_control_en)`, and `CLASS_ATTR_RW(night_charging)` under **`/sys/class/qcom-battery/`** (`bcdev->battery_class.name = "qcom-battery"`).
   - **Recommended next step (zero KMI risk)**: Add `/sys/class/qcom-battery/input_suspend` (read-back verified) to CoreFlow's runtime discovery rather than patching vendor PMIC drivers in GKI.
2. **Memory Bus Devfreq (`memoryBusNodes: 0`)**:
   - CoreFlow `v6.1.3` (`src/v5/hardware_probe.cpp`) scans `/sys/class/devfreq/*`.
   - On Qualcomm `SM6475` (`parrot`), DDR/LLCC scaling is implemented by `drivers/soc/qcom/dcvs/dcvs.c` under **`/sys/devices/system/cpu/bus_dcvs/{DDR,LLCC}`**.
   - **Recommended next step**: Add `bus_dcvs` read/probe support in CoreFlow for Qualcomm `SM6475` while respecting `perfd`/`mi_thermald` contention boundaries.
3. **Frame Pacing (`sde-crtc-0/measured_fps` average only)**:
   - `sde-crtc-0` belongs to the vendor display module (`msm_drm`), not GKI `common_kernel`. Adding per-frame `p99` hooks inside GKI would risk KMI/DRM ABI breaks.
   - CoreFlow should continue using its C0-continuous `measured_fps` + runqueue delay estimator or SurfaceFlinger/FrameTimeline telemetry when available.
4. **Sysfs Contention (`perfd` / `mi_thermald`)**:
   - Kernel thermal safety remains authoritative. CoreFlow should treat locked/contested WALT/KGSL/VM nodes as OEM-owned (via its `oem_collaboration_map`) rather than fighting `mi_thermald`.
